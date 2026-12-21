#!/usr/bin/env python3
"""
dump_scene.py — konversi scene.json (v1/v2) langsung ke dump.npz buat gpu_render.py.

Tanpa Blender sama sekali (pure Python + numpy + Pillow): membaca scene.json
dan folder textures/ (atau otomatis cari di Assets/ kalau dijalankan di repo),
lalu menghasilkan dump.npz yang sama persis formatnya dengan extract_dump.py.

Contoh pakai:
  python Render/fast_engine/dump_scene.py --scene Render/demo_scene.json --out dump.npz
  python Render/fast_engine/gpu_render.py --dump dump.npz --out Output/renders/demo.mp4 --resx 1920 --resy 1080 --fps 60 --msaa 4
"""

import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image

from shader_loader import TEX_WATER, classify_tex_kind, dir_from_angles, load_time


def srgb_to_linear(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4).astype(np.float32)


def convert(p):
    """three.js (x, y-up, z) -> engine Z-up (x, -z, y)."""
    return np.array([p[0], -p[2], p[1]], dtype=np.float32)


def euler_xyz(rx: float, ry: float, rz: float) -> np.ndarray:
    """Blender Euler XYZ rotation matrix: Rz(rz) @ Ry(ry) @ Rx(rx)."""
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    rx_m = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], dtype=np.float32)
    ry_m = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], dtype=np.float32)
    rz_m = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]], dtype=np.float32)
    return rz_m @ ry_m @ rx_m


def make_transform(loc, rot_xyz=(0.0, 0.0, 0.0), scale=(1.0, 1.0, 1.0)) -> np.ndarray:
    m = np.eye(4, dtype=np.float32)
    r = euler_xyz(rot_xyz[0], rot_xyz[1], rot_xyz[2])
    m[:3, :3] = r * np.asarray(scale, dtype=np.float32)[None, :]
    m[:3, 3] = np.asarray(loc, dtype=np.float32)
    return m


def look_at_cam_mat(pos, target) -> np.ndarray:
    """4x4 camera world matrix (columns: right, up, -forward, pos)."""
    pos = np.asarray(pos, dtype=np.float64)
    target = np.asarray(target, dtype=np.float64)
    fwd = target - pos
    fn = np.linalg.norm(fwd)
    fwd = fwd / fn if fn > 1e-9 else np.array([0.0, 1.0, 0.0])
    up_w = np.array([0.0, 0.0, 1.0])
    right = np.cross(fwd, up_w)
    rn = np.linalg.norm(right)
    if rn < 1e-6:
        right = np.array([1.0, 0.0, 0.0])
    else:
        right /= rn
    up = np.cross(right, fwd)
    m = np.eye(4, dtype=np.float32)
    m[:3, 0] = right
    m[:3, 1] = up
    m[:3, 2] = -fwd
    m[:3, 3] = pos
    return m


def smoothstep(t: float) -> float:
    return t * t * (3.0 - 2.0 * t)


def interp_keys(keys, frame, fields):
    if frame <= keys[0]["frame"]:
        return {f: keys[0][f] for f in fields}
    if frame >= keys[-1]["frame"]:
        return {f: keys[-1][f] for f in fields}
    for a, b in zip(keys, keys[1:]):
        if a["frame"] <= frame <= b["frame"]:
            span = max(b["frame"] - a["frame"], 1)
            t = smoothstep((frame - a["frame"]) / span)
            return {
                f: [a[f][i] + (b[f][i] - a[f][i]) * t for i in range(3)]
                for f in fields
            }
    return {f: keys[-1][f] for f in fields}


class TextureResolver:
    """Resolve texture names from --textures dir and/or repo Assets/ fallback."""

    def __init__(self, textures_dir: Path | None, repo_root: Path):
        self.index: dict[str, Path] = {}
        search_dirs = []
        if textures_dir is not None and textures_dir.is_dir():
            search_dirs.append(textures_dir)
        for sub in ("Assets/Player/Skin", "Assets/Block/Texture"):
            p = repo_root / sub
            if p.is_dir():
                search_dirs.append(p)
        for d in reversed(search_dirs):
            for png in d.rglob("*.png"):
                self.index[png.stem] = png
        if "grass_block" not in self.index and "grass_block_top" in self.index:
            self.index["grass_block"] = self.index["grass_block_top"]
        if "water" not in self.index and "water_still" in self.index:
            self.index["water"] = self.index["water_still"]
        if "lava" not in self.index and "lava_still" in self.index:
            self.index["lava"] = self.index["lava_still"]

    def find(self, name: str) -> Path | None:
        return self.index.get(name)


class MaterialRegistry:
    def __init__(self, resolver: TextureResolver):
        self.resolver = resolver
        self.tex_arrays: list[np.ndarray] = []
        self.tex_mode: list[int] = []
        self.tex_kind: list[int] = []
        self.tex_emission: list[list[float]] = []
        self.cache: dict[tuple, int] = {}

    def get(self, tex_name: str, tint=None, emission: float = 0.0, force_mode: int | None = None) -> int:
        key = (tex_name, tuple(tint) if tint else None, emission, force_mode)
        if key in self.cache:
            return self.cache[key]
        kind = classify_tex_kind(tex_name)
        path = self.resolver.find(tex_name)
        if path is None:
            print(f"[warn] texture hilang: {tex_name}.png (pakai putih solid)")
            arr = np.ones((1, 1, 4), dtype=np.float32)
            mode = 0
        else:
            pil_img = Image.open(path).convert("RGBA")
            w, h = pil_img.size
            # Strip animasi vanilla (mis. water_still 16x512, lava_still 16x320): ambil 1 tile atas
            if h > w and h % w == 0:
                pil_img = pil_img.crop((0, 0, w, w))
            raw = np.asarray(pil_img, dtype=np.float32) / 255.0
            # Flip vertically so row 0 is bottom (v=0), matching Blender pixels
            raw = np.flipud(raw)
            arr = np.empty_like(raw)
            arr[:, :, :3] = srgb_to_linear(raw[:, :, :3])
            arr[:, :, 3] = raw[:, :, 3]
            if tint is not None:
                arr[:, :, :3] *= np.asarray(tint, dtype=np.float32)[None, None, :]
            if force_mode is not None:
                mode = force_mode
            elif "glass" in tex_name.lower() or kind == TEX_WATER:
                mode = 2
            elif np.any(arr[:, :, 3] < 0.5):
                mode = 1
            else:
                mode = 0
        idx = len(self.tex_arrays)
        self.tex_arrays.append(np.ascontiguousarray(arr))
        self.tex_mode.append(mode)
        self.tex_kind.append(kind)
        em = [1.0 * emission, 0.75 * emission, 0.4 * emission] if emission > 0 else [0.0, 0.0, 0.0]
        self.tex_emission.append(em)
        self.cache[key] = idx
        return idx


class GeometryBuilder:
    def __init__(self):
        self.verts_chunks: list[np.ndarray] = []
        self.obj_range: list[int] = [0]
        self.tris: list[tuple[int, int, int]] = []
        self.tri_uv: list[tuple[tuple[float, float], tuple[float, float], tuple[float, float]]] = []
        self.tri_mat: list[int] = []
        self.tri_obj: list[int] = []

    def add_mesh(self, verts: np.ndarray, quads_with_uv_mat: list[tuple[tuple[int, int, int, int], list[tuple[float, float]], int]]) -> int:
        oi = len(self.obj_range) - 1
        base = self.obj_range[-1]
        self.verts_chunks.append(verts.astype(np.float32))
        for q, uvs, mat_id in quads_with_uv_mat:
            self.tris.append((base + q[0], base + q[1], base + q[2]))
            self.tri_uv.append((uvs[0], uvs[1], uvs[2]))
            self.tri_mat.append(mat_id)
            self.tri_obj.append(oi)

            self.tris.append((base + q[0], base + q[2], base + q[3]))
            self.tri_uv.append((uvs[0], uvs[2], uvs[3]))
            self.tri_mat.append(mat_id)
            self.tri_obj.append(oi)
        self.obj_range.append(base + len(verts))
        return oi

    def add_ground_grid(self, size: int, mat_id: int) -> int:
        half = size // 2
        verts = []
        quads = []
        uv_unit = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
        for iy in range(-half, half):
            for ix in range(-half, half):
                b = len(verts)
                verts.extend([
                    (ix, iy, 0.0),
                    (ix + 1, iy, 0.0),
                    (ix + 1, iy + 1, 0.0),
                    (ix, iy + 1, 0.0),
                ])
                quads.append(((b, b + 1, b + 2, b + 3), uv_unit, mat_id))
        return self.add_mesh(np.asarray(verts, dtype=np.float32), quads)

    def add_unit_cube(self, mat_side: int, mat_top: int, mat_bottom: int) -> int:
        # Unit cube [-0.5, 0.5]^3 with upright UVs per face
        verts = []
        quads = []
        faces = [
            # +X, -X, +Y, -Y, +Z (top), -Z (bottom)
            ([(0.5, -0.5, -0.5), (0.5, 0.5, -0.5), (0.5, 0.5, 0.5), (0.5, -0.5, 0.5)], mat_side),
            ([(-0.5, 0.5, -0.5), (-0.5, -0.5, -0.5), (-0.5, -0.5, 0.5), (-0.5, 0.5, 0.5)], mat_side),
            ([(0.5, 0.5, -0.5), (-0.5, 0.5, -0.5), (-0.5, 0.5, 0.5), (0.5, 0.5, 0.5)], mat_side),
            ([(-0.5, -0.5, -0.5), (0.5, -0.5, -0.5), (0.5, -0.5, 0.5), (-0.5, -0.5, 0.5)], mat_side),
            ([(-0.5, -0.5, 0.5), (0.5, -0.5, 0.5), (0.5, 0.5, 0.5), (-0.5, 0.5, 0.5)], mat_top),
            ([(-0.5, 0.5, -0.5), (0.5, 0.5, -0.5), (0.5, -0.5, -0.5), (-0.5, -0.5, -0.5)], mat_bottom),
        ]
        uv_unit = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
        for pts, mid in faces:
            b = len(verts)
            verts.extend(pts)
            quads.append(((b, b + 1, b + 2, b + 3), uv_unit, mid))
        return self.add_mesh(np.asarray(verts, dtype=np.float32), quads)

    def add_skin_box(self, size_px, center_px, uv_map, mat_id: int) -> int:
        """Skin pixel box (16px = 1 block) mapped to 64x64 Mojang skin UV.

        Character faces -Y (y0 = front, y1 = back, x0 = character right, x1 = character left).
        """
        w, h, d = size_px[0] / 16.0, size_px[2] / 16.0, size_px[1] / 16.0
        cx, cy, cz = center_px[0] / 16.0, -center_px[2] / 16.0, center_px[1] / 16.0
        x0, x1 = cx - w / 2, cx + w / 2
        y0, y1 = cy - h / 2, cy + h / 2
        z0, z1 = cz - d / 2, cz + d / 2
        faces = [
            # Right side of character (-X), left=y1 (back) -> right=y0 (front)
            ("px", [(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)]),
            # Left side of character (+X), left=y0 (front) -> right=y1 (back)
            ("nx", [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)]),
            # Top (+Z), bottom edge touches front (y0)
            ("py", [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]),
            # Bottom (-Z), outward winding
            ("ny", [(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)]),
            # Front (-Y), viewer facing +Y: left=x0, right=x1
            ("pz", [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)]),
            # Back (+Y), viewer facing -Y: left=x1, right=x0
            ("nz", [(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)]),
        ]
        verts = []
        quads = []
        for key, pts in faces:
            b = len(verts)
            verts.extend(pts)
            u, v, fw, fh = uv_map[key]
            u0, u1 = u / 64.0, (u + fw) / 64.0
            v0, v1 = 1.0 - (v + fh) / 64.0, 1.0 - v / 64.0
            quads.append(((b, b + 1, b + 2, b + 3), [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], mat_id))
        return self.add_mesh(np.asarray(verts, dtype=np.float32), quads)


SKIN_UV = {
    "head":         {"px": [0, 8, 8, 8],   "nx": [16, 8, 8, 8],  "py": [8, 0, 8, 8],   "ny": [16, 0, 8, 8],  "pz": [8, 8, 8, 8],   "nz": [24, 8, 8, 8]},
    "torso":        {"px": [16, 20, 4, 12], "nx": [28, 20, 4, 12], "py": [20, 16, 8, 4], "ny": [28, 16, 8, 4], "pz": [20, 20, 8, 12], "nz": [32, 20, 8, 12]},
    "armR":         {"px": [40, 20, 4, 12], "nx": [48, 20, 4, 12], "py": [44, 16, 4, 4], "ny": [48, 16, 4, 4], "pz": [44, 20, 4, 12], "nz": [52, 20, 4, 12]},
    "armL":         {"px": [32, 52, 4, 12], "nx": [40, 52, 4, 12], "py": [36, 48, 4, 4], "ny": [40, 48, 4, 4], "pz": [36, 52, 4, 12], "nz": [44, 52, 4, 12]},
    "armR_slim":    {"px": [40, 20, 4, 12], "nx": [47, 20, 4, 12], "py": [44, 16, 3, 4], "ny": [47, 16, 3, 4], "pz": [44, 20, 3, 12], "nz": [51, 20, 3, 12]},
    "armL_slim":    {"px": [32, 52, 4, 12], "nx": [39, 52, 4, 12], "py": [36, 48, 3, 4], "ny": [39, 48, 3, 4], "pz": [36, 52, 3, 12], "nz": [43, 52, 3, 12]},
    "legR":         {"px": [0, 20, 4, 12],  "nx": [8, 20, 4, 12],  "py": [4, 16, 4, 4],  "ny": [8, 16, 4, 4],  "pz": [4, 20, 4, 12],  "nz": [12, 20, 4, 12]},
    "legL":         {"px": [16, 52, 4, 12], "nx": [24, 52, 4, 12], "py": [20, 48, 4, 4], "ny": [24, 48, 4, 4], "pz": [20, 52, 4, 12], "nz": [28, 52, 4, 12]},
    # 64x64 skin outer overlay layers
    "hat":          {"px": [32, 8, 8, 8],   "nx": [48, 8, 8, 8],  "py": [40, 0, 8, 8],  "ny": [48, 0, 8, 8],  "pz": [40, 8, 8, 8],  "nz": [56, 8, 8, 8]},
    "jacket":       {"px": [16, 36, 4, 12], "nx": [28, 36, 4, 12], "py": [20, 32, 8, 4], "ny": [28, 32, 8, 4], "pz": [20, 36, 8, 12], "nz": [32, 36, 8, 12]},
    "sleeveR":      {"px": [40, 36, 4, 12], "nx": [48, 36, 4, 12], "py": [44, 32, 4, 4], "ny": [48, 32, 4, 4], "pz": [44, 36, 4, 12], "nz": [52, 36, 4, 12]},
    "sleeveL":      {"px": [48, 52, 4, 12], "nx": [56, 52, 4, 12], "py": [52, 48, 4, 4], "ny": [56, 48, 4, 4], "pz": [52, 52, 4, 12], "nz": [60, 52, 4, 12]},
    "sleeveR_slim": {"px": [40, 36, 4, 12], "nx": [47, 36, 4, 12], "py": [44, 32, 3, 4], "ny": [47, 32, 3, 4], "pz": [44, 36, 3, 12], "nz": [51, 36, 3, 12]},
    "sleeveL_slim": {"px": [48, 52, 4, 12], "nx": [55, 52, 4, 12], "py": [52, 48, 3, 4], "ny": [55, 48, 3, 4], "pz": [52, 52, 3, 12], "nz": [59, 52, 3, 12]},
    "pantsR":       {"px": [0, 36, 4, 12],  "nx": [8, 36, 4, 12],  "py": [4, 32, 4, 4],  "ny": [8, 32, 4, 4],  "pz": [4, 36, 4, 12],  "nz": [12, 36, 4, 12]},
    "pantsL":       {"px": [0, 52, 4, 12],  "nx": [8, 52, 4, 12],  "py": [4, 48, 4, 4],  "ny": [8, 48, 4, 4],  "pz": [4, 52, 4, 12],  "nz": [12, 52, 4, 12]},
}


def build_dump(scene_path: Path, textures_dir: Path | None, out_path: Path,
               frames_override: int | None = None, fps_override: int | None = None,
               time_override: str | None = None):
    scene_data = json.loads(scene_path.read_text(encoding="utf-8"))
    repo_root = Path(__file__).resolve().parent.parent.parent
    resolver = TextureResolver(textures_dir, repo_root)
    mats = MaterialRegistry(resolver)
    geo = GeometryBuilder()

    total_frames = frames_override or int(scene_data.get("frames", 96))
    fps = fps_override or int(scene_data.get("fps", 60))

    # 1. Ground (minimum 3-5 chunks = 48x48..80x80+ by default; pass ground_size=0 to omit)
    ground_size = int(scene_data.get("ground_size", 80))
    static_transforms: dict[int, np.ndarray] = {}
    if ground_size > 0:
        grass_ground_id = mats.get("grass_block", tint=(0.25, 0.5, 0.12), force_mode=0)
        ground_oi = geo.add_ground_grid(ground_size, grass_ground_id)
        static_transforms[ground_oi] = np.eye(4, dtype=np.float32)

    # 2. Objects
    dynamic_blocks: list[tuple[int, dict]] = []
    for obj in scene_data.get("objects", []):
        if obj.get("type") != "block":
            continue
        mname = obj.get("material", "")
        if mname == "grass_block":
            mid_top = mats.get("grass_block_top", tint=(0.25, 0.5, 0.12))
            mid_side = mats.get("grass_block_side")
            mid_bot = mats.get("dirt")
        elif mname == "oak_log":
            mid_top = mats.get("oak_log_top")
            mid_side = mats.get("oak_log")
            mid_bot = mid_top
        else:
            emission = 2.0 if mname in ("glowstone", "sea_lantern", "shroomlight", "lantern", "soul_lantern") else 0.0
            if mname in ("lava", "lava_still", "lava_flow"):
                emission = 1.6
            tint = (0.16, 0.8, 0.05) if "leaves" in mname else None
            mid_side = mats.get(mname, tint=tint, emission=emission)
            mid_top = mid_side
            mid_bot = mid_side
        oi = geo.add_unit_cube(mid_side, mid_top, mid_bot)
        if obj.get("keys"):
            dynamic_blocks.append((oi, obj))
        else:
            pos = convert(obj["position"])
            sc = obj.get("scale", [1.0, 1.0, 1.0])
            static_transforms[oi] = make_transform(pos, scale=(sc[0], sc[2], sc[1]))

    # 3. Characters (single "character" or multi-character "characters" list)
    if "characters" in scene_data:
        char_specs = list(scene_data["characters"] or [])
    elif "character" in scene_data:
        char_specs = [scene_data["character"]] if scene_data["character"] is not None else []
    else:
        char_specs = [{"skin": "steve", "animation": "idle"}]

    char_actors = []
    for char_cfg in char_specs:
        skin_key = char_cfg.get("skin", "steve")
        skin_id = mats.get(skin_key, force_mode=0)
        slim = bool(char_cfg.get("slim", False)) or "slim" in skin_key.lower() or skin_key.lower() == "alex"
        arm_w = 3 if slim else 4
        arm_x = 5.5 if slim else 6.0
        arm_r_uv = SKIN_UV["armR_slim" if slim else "armR"]
        arm_l_uv = SKIN_UV["armL_slim" if slim else "armL"]

        legR_oi = geo.add_skin_box((4, 12, 4), (0, -6, 0), SKIN_UV["legR"], skin_id)
        legL_oi = geo.add_skin_box((4, 12, 4), (0, -6, 0), SKIN_UV["legL"], skin_id)
        torso_oi = geo.add_skin_box((8, 12, 4), (0, 0, 0), SKIN_UV["torso"], skin_id)
        armR_oi = geo.add_skin_box((arm_w, 12, 4), (0, -6, 0), arm_r_uv, skin_id)
        armL_oi = geo.add_skin_box((arm_w, 12, 4), (0, -6, 0), arm_l_uv, skin_id)
        head_oi = geo.add_skin_box((8, 8, 8), (0, 4, 0), SKIN_UV["head"], skin_id)

        overlays = {}
        if mats.tex_arrays[skin_id].shape[0] >= 64:
            ov_id = mats.get(skin_key, force_mode=1)
            sl_r_uv = SKIN_UV["sleeveR_slim" if slim else "sleeveR"]
            sl_l_uv = SKIN_UV["sleeveL_slim" if slim else "sleeveL"]
            overlays = {
                "legR": geo.add_skin_box((4.5, 12.5, 4.5), (0, -6, 0), SKIN_UV["pantsR"], ov_id),
                "legL": geo.add_skin_box((4.5, 12.5, 4.5), (0, -6, 0), SKIN_UV["pantsL"], ov_id),
                "torso": geo.add_skin_box((8.5, 12.5, 4.5), (0, 0, 0), SKIN_UV["jacket"], ov_id),
                "armR": geo.add_skin_box((arm_w + 0.5, 12.5, 4.5), (0, -6, 0), sl_r_uv, ov_id),
                "armL": geo.add_skin_box((arm_w + 0.5, 12.5, 4.5), (0, -6, 0), sl_l_uv, ov_id),
                "head": geo.add_skin_box((9.0, 9.0, 9.0), (0, 4, 0), SKIN_UV["hat"], ov_id),
            }

        char_actors.append({
            "cfg": char_cfg,
            "arm_x": arm_x,
            "parts": {
                "legR": legR_oi, "legL": legL_oi, "torso": torso_oi,
                "armR": armR_oi, "armL": armL_oi, "head": head_oi,
            },
            "overlays": overlays,
            "prev_pose": {"armL": 0.0, "armR": 0.0, "legL": 0.0, "legR": 0.0, "torsoX": 0.0, "torsoY": 0.0, "bob": 0.0},
        })

    n_obj = len(geo.obj_range) - 1
    obj_mats = np.zeros((total_frames, n_obj, 4, 4), dtype=np.float32)
    cam_mats = np.zeros((total_frames, 4, 4), dtype=np.float32)

    for oi, mat in static_transforms.items():
        obj_mats[:, oi] = mat

    # Dynamic block transforms per frame
    for oi, obj in dynamic_blocks:
        keys = obj["keys"]
        base_pos = obj["position"]
        base_scale = obj.get("scale", [1.0, 1.0, 1.0])
        for fi in range(total_frames):
            frame = fi + 1
            if "position" in keys[0] and "scale" in keys[0]:
                vals = interp_keys(keys, frame, ["position", "scale"])
                p, s = vals["position"], vals["scale"]
            elif "position" in keys[0]:
                p = interp_keys(keys, frame, ["position"])["position"]
                s = base_scale
            elif "scale" in keys[0]:
                p = base_pos
                s = interp_keys(keys, frame, ["scale"])["scale"]
            else:
                p, s = base_pos, base_scale
            obj_mats[fi, oi] = make_transform(convert(p), scale=(s[0], s[2], s[1]))

    # Character & Camera animation per frame
    cam_track = scene_data.get("camera_track")
    static_cam = None
    if not cam_track:
        cam_cfg = scene_data.get("camera", {"position": [0, 2, 5], "target": [0, 1, 0]})
        static_cam = look_at_cam_mat(convert(cam_cfg["position"]), convert(cam_cfg["target"]))

    for fi in range(total_frames):
        frame = fi + 1
        t = fi / fps
        for actor in char_actors:
            char_cfg = actor["cfg"]
            path = char_cfg.get("path")
            segments = char_cfg.get("segments", [])
            default_anim = char_cfg.get("animation", "idle")
            mode = default_anim
            for seg in segments:
                if seg["from"] <= frame <= seg["to"]:
                    mode = seg["animation"]
                    break

            pose = {"armL": 0.0, "armR": 0.0, "legL": 0.0, "legR": 0.0, "torsoX": 0.0, "torsoY": 0.0, "bob": 0.0}
            if mode == "walk":
                s = math.sin(t * 7.0)
                pose.update(legL=s * 0.9, legR=-s * 0.9, armL=-s * 0.7, armR=s * 0.7,
                            bob=abs(math.cos(t * 7.0)) * 0.045)
            elif mode == "run":
                s = math.sin(t * 9.5)
                pose.update(legL=s * 1.05, legR=-s * 1.05, armL=-s * 0.85, armR=s * 0.85,
                            torsoX=-0.12, bob=abs(math.cos(t * 9.5)) * 0.06)
            elif mode == "punch":
                p = max(math.sin(t * 5.2), 0.0) ** 3
                pose.update(armR=-1.45 * p, armL=0.18 * p, torsoY=0.22 * p)
            else:
                b = math.sin(t * 1.5) * 0.05
                pose.update(armL=b, armR=-b)

            prev_pose = actor["prev_pose"]
            for k in pose:
                prev_pose[k] += (pose[k] - prev_pose[k]) * 0.35

            if path:
                pos = interp_keys(path, frame, ["position"])["position"]
                nxt = interp_keys(path, min(frame + 1, total_frames), ["position"])["position"]
                root_loc = convert([pos[0], pos[1] + prev_pose["bob"], pos[2]])
                dx, dz = nxt[0] - pos[0], nxt[2] - pos[2]
                yaw = math.atan2(dx, dz) if (dx or dz) else float(char_cfg.get("yaw", 0.0))
            else:
                base_p = char_cfg.get("position", [0.0, 0.0, 0.0])
                root_loc = convert([base_p[0], base_p[1] + prev_pose["bob"], base_p[2]])
                yaw = float(char_cfg.get("yaw", 0.0))

            root_m = make_transform(root_loc, rot_xyz=(0.0, 0.0, yaw))
            ax = actor["arm_x"] / 16.0
            part_mats = {
                "legR":  root_m @ make_transform((-2 / 16, 0, 12 / 16), (prev_pose["legR"], 0, 0)),
                "legL":  root_m @ make_transform((2 / 16, 0, 12 / 16),  (prev_pose["legL"], 0, 0)),
                "torso": root_m @ make_transform((0, 0, 18 / 16),       (prev_pose["torsoX"], prev_pose["torsoY"], 0)),
                "armR":  root_m @ make_transform((-ax, 0, 24 / 16),     (prev_pose["armR"], 0, 0)),
                "armL":  root_m @ make_transform((ax, 0, 24 / 16),      (prev_pose["armL"], 0, 0)),
                "head":  root_m @ make_transform((0, 0, 24 / 16)),
            }
            for pname, oi in actor["parts"].items():
                obj_mats[fi, oi] = part_mats[pname]
            for pname, oi in actor["overlays"].items():
                obj_mats[fi, oi] = part_mats[pname]

        if cam_track:
            vals = interp_keys(cam_track, frame, ["position", "target"])
            cam_mats[fi] = look_at_cam_mat(convert(vals["position"]), convert(vals["target"]))
        else:
            cam_mats[fi] = static_cam

    # Lights (dari Time/*.json kalau diset, atau fallback sore default)
    time_spec = time_override if time_override is not None else scene_data.get("time")
    time_cfg = load_time(time_spec) if time_spec else None
    if time_cfg:
        s_cfg = time_cfg["sun"]
        f_cfg = time_cfg["fill"]
        k_cfg = time_cfg["sky"]
        sun_dir = np.asarray(dir_from_angles(s_cfg["elevation_deg"], s_cfg["azimuth_deg"]), dtype=np.float32)
        fill_dir = np.asarray(dir_from_angles(f_cfg["elevation_deg"], f_cfg["azimuth_deg"]), dtype=np.float32)
        sun_col = np.asarray(s_cfg.get("color", [1.0, 1.0, 1.0]), dtype=np.float32)
        fill_col = np.asarray(f_cfg.get("color", [1.0, 1.0, 1.0]), dtype=np.float32)
        sun_e = np.full(total_frames, float(s_cfg.get("energy", 3.0)), dtype=np.float32)
        fill_e = np.full(total_frames, float(f_cfg.get("energy", 1.2)), dtype=np.float32)
        sky_rgb = k_cfg.get("horizon", [0.3, 0.5, 0.8])
        amb_rgb = [c * float(k_cfg.get("ambient_strength", 0.8)) for c in k_cfg.get("ambient_color", sky_rgb)]
        sky = np.tile(np.asarray([sky_rgb], dtype=np.float32), (total_frames, 1))
        amb = np.tile(np.asarray([amb_rgb], dtype=np.float32), (total_frames, 1))
    else:
        sun_dir = -euler_xyz(0.9, 0.2, 0.6) @ np.array([0.0, 0.0, -1.0], dtype=np.float32)
        fill_dir = -euler_xyz(0.9, 0.2, 0.6 + math.pi) @ np.array([0.0, 0.0, -1.0], dtype=np.float32)
        sun_col = np.ones(3, dtype=np.float32)
        fill_col = np.ones(3, dtype=np.float32)
        sky = np.tile(np.array([[0.3, 0.5, 0.8]], dtype=np.float32), (total_frames, 1))
        amb = np.tile(np.array([[0.3 * 0.8, 0.5 * 0.8, 0.8 * 0.8]], dtype=np.float32), (total_frames, 1))
        sun_e = np.full(total_frames, 3.0, dtype=np.float32)
        fill_e = np.full(total_frames, 1.2, dtype=np.float32)
    black = np.zeros(total_frames, dtype=bool)

    verts = np.concatenate(geo.verts_chunks) if geo.verts_chunks else np.zeros((0, 3), dtype=np.float32)
    save = dict(
        verts=verts,
        tris=np.asarray(geo.tris, dtype=np.int64),
        tri_uv=np.asarray(geo.tri_uv, dtype=np.float32),
        tri_mat=np.asarray(geo.tri_mat, dtype=np.int64),
        tri_obj=np.asarray(geo.tri_obj, dtype=np.int64),
        obj_range=np.asarray(geo.obj_range, dtype=np.int64),
        obj_mats=obj_mats,
        cam_mats=cam_mats,
        sky=sky,
        amb=amb,
        sun_energy=sun_e,
        fill_energy=fill_e,
        black_frames=black,
        frame_start=np.array(1, dtype=np.int64),
        fps=np.array(fps, dtype=np.int64),
        fov_y=np.array(math.radians(55.0), dtype=np.float32),
        sun_dir=sun_dir.astype(np.float32),
        fill_dir=fill_dir.astype(np.float32),
        sun_color=sun_col,
        fill_color=fill_col,
        tex_alpha_mode=np.asarray(mats.tex_mode, dtype=np.int64),
        tex_kind=np.asarray(mats.tex_kind, dtype=np.int64),
        tex_emission=np.asarray(mats.tex_emission, dtype=np.float32),
        tex_count=np.array(len(mats.tex_arrays), dtype=np.int64),
        shader_name=np.array(str(scene_data.get("shader", "") or "")),
        time_name=np.array(str(time_spec or "")),
    )
    for i, arr in enumerate(mats.tex_arrays):
        save[f"tex_{i}"] = arr

    out_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(out_path, **save)
    print(f"SCENE_DUMP: {out_path} frames={total_frames} fps={fps} objects={n_obj} tris={len(geo.tris)} tex={len(mats.tex_arrays)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", default="Render/demo_scene.json")
    ap.add_argument("--textures", default=None)
    ap.add_argument("--out", default="dump.npz")
    ap.add_argument("--frames", type=int, default=None)
    ap.add_argument("--fps", type=int, default=None)
    ap.add_argument("--time", default=None)
    args = ap.parse_args()
    tex_dir = Path(args.textures) if args.textures else None
    build_dump(Path(args.scene), tex_dir, Path(args.out), args.frames, args.fps, args.time)


if __name__ == "__main__":
    main()
