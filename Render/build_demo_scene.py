"""
Generator scene demo 12 detik buat fast_engine (fps/durasi bisa diubah).

Cerita:
  0-2s   Establishing shot: Steve di pulau kecil (pohon + rumah di latar),
         kamera pelan push-in.
  2-5s   Steve jalan ngikutin jalan gravel ke pohon oak.
  5-8s   Steve mukul pohon 3x; batang bawah hilang per pukulan,
         batang atas + daun roboh, satu log jatoh ke tanah (mental
         kecil lalu diam).
  8-10s  Steve jalan ke depan rumah.
  10-12s Diam di depan pintu, kamera pelan maju nutup.

Jalanin:  python Render/build_demo_scene.py   ->  Render/demo_scene.json
Lalu render pakai gpu_render.py:
  python Render/fast_engine/dump_scene.py --scene Render/demo_scene.json --out dump.npz
  python Render/fast_engine/gpu_render.py --dump dump.npz --shader complementary --out Output/renders/demo.mp4 --resx 1920 --resy 1080 --fps 60 --msaa 4

Koordinat three.js: x kanan, y atas, z ke arah kamera (selatan).
Blok 1x1x1, position = titik tengah blok.
"""

import argparse
import json
from pathlib import Path

_parser = argparse.ArgumentParser()
_parser.add_argument("--fps", type=int, default=24)
_parser.add_argument("--duration", type=float, default=12.0)
_parser.add_argument("--out", default=None)
_args = _parser.parse_args()

FPS = _args.fps
FRAMES = round(FPS * _args.duration)


def F(sec):
    return max(1, round(sec * FPS))

objects = []


def block(material, x, y, z, sx=1.0, sy=1.0, sz=1.0, keys=None):
    obj = {"type": "block", "material": material, "position": [x, y, z], "scale": [sx, sy, sz]}
    if keys:
        obj["keys"] = keys
    objects.append(obj)
    return obj


def vanish(material, x, y, z, frame, sx=1.0, sy=1.0, sz=1.0):
    """Blok yang hilang (scale -> 0) di frame tertentu."""
    tiny = [0.001, 0.001, 0.001]
    return block(material, x, y, z, sx, sy, sz, keys=[
        {"frame": frame - 1, "position": [x, y, z], "scale": [sx, sy, sz]},
        {"frame": frame, "position": [x, y, z], "scale": tiny},
    ])


# --- Jalan gravel dari spawn (z=3) ke pohon (z=-1) ---
for z in (3, 2, 1, 0, -1):
    block("gravel", 0, 0.06, z, 1.1, 0.12, 0.9)

# --- Jalan gravel bercabang ke rumah ---
for x, z in ((1.5, -1), (2.5, -1.8), (3.5, -2.6), (4.5, -3.1)):
    block("gravel", x, 0.06, z, 1.0, 0.12, 0.9)

# --- Pohon oak di (0, -2): batang 4 lapis, daun 3 lapis ---
trunk_frames = [F(6.4), F(7.6), F(8.8), F(9.0)]
for i, y in enumerate((0.5, 1.5, 2.5, 3.5)):
    vanish("oak_log", 0, y, -2, trunk_frames[i])

leaf_frame = F(9.1)
for dx, dz in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
    vanish("oak_leaves", dx, 4.5, -2 + dz, leaf_frame)
    leaf_frame += max(1, round(FPS / 24))
for dx, dz in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
    vanish("oak_leaves", dx, 5.5, -2 + dz, leaf_frame)
    leaf_frame += max(1, round(FPS / 24))
vanish("oak_leaves", 0, 6.5, -2, leaf_frame)

# --- Log hasil tebangan: jatoh dari batang, mental, diam di tanah ---
block("oak_log", 0, 2.5, -2, 0.35, 0.35, 0.35, keys=[
    {"frame": F(7.9), "position": [0, 2.5, -2], "scale": [0.35, 0.35, 0.35]},
    {"frame": F(8.3), "position": [0, 0.45, -1.3], "scale": [0.35, 0.35, 0.35]},
    {"frame": F(8.7), "position": [0, 0.62, -1.1], "scale": [0.35, 0.35, 0.35]},
    {"frame": F(9.0), "position": [0, 0.18, -1.0], "scale": [0.35, 0.35, 0.35]},
])

# --- Rumah kecil di x 3.5..5.5, z -5.5..-3.5 (pintu di sisi selatan) ---
for y in (0.5, 1.5, 2.5):
    for x in (3.5, 4.5, 5.5):
        for z in (-5.5, -4.5, -3.5):
            edge = x in (3.5, 5.5) or z in (-5.5, -3.5)
            if not edge:
                continue
            if x == 4.5 and z == -3.5 and y < 2.5:
                continue  # lubang pintu
            if y == 1.5 and z == -4.5 and x in (3.5, 5.5):
                block("glowstone", x, y, z)  # jendela nyala
            else:
                block("oak_planks", x, y, z)

# Pintu (slab kayu di lubang pintu)
block("oak_door_bottom", 4.5, 1.0, -3.42, 0.92, 2.0, 0.12)

# Atap datar + cerobong
for x in (3.5, 4.5, 5.5):
    for z in (-5.5, -4.5, -3.5):
        block("oak_planks", x, 3.2, z, 1.05, 0.35, 1.05)
block("cobblestone", 5.5, 3.9, -5.5, 0.6, 0.9, 0.6)
block("cobblestone", 5.5, 4.5, -5.5, 0.5, 0.4, 0.5)

# Lampu taman di samping pintu: tiang kayu + glowstone
block("oak_log", 3.1, 0.5, -3.1, 0.18, 1.0, 0.18)
block("glowstone", 3.1, 1.18, -3.1, 0.32, 0.32, 0.32)

# Batu-batu hias
block("cobblestone", 1.8, 0.25, 1.8, 0.5, 0.5, 0.5)
block("cobblestone", -2.2, 0.2, 0.5, 0.4, 0.4, 0.4)

scene = {
    "format": "studio-scene",
    "version": 2,
    "frames": FRAMES,
    "fps": FPS,
    "character": {
        "skin": "steve",
        "animation": "idle",
        "path": [
            {"frame": 1, "position": [0, 0, 3.5]},
            {"frame": F(2), "position": [0, 0, 3.5]},
            {"frame": F(5), "position": [0, 0, -0.9]},
            {"frame": F(8), "position": [0, 0, -0.9]},
            {"frame": F(10), "position": [4.5, 0, -2.2]},
            {"frame": F(12), "position": [4.5, 0, -2.2]},
        ],
        "segments": [
            {"from": F(2) + 1, "to": F(5), "animation": "walk"},
            {"from": F(5) + 1, "to": F(8), "animation": "punch"},
            {"from": F(8) + 1, "to": F(10), "animation": "walk"},
        ],
    },
    "camera_track": [
        {"frame": 1, "position": [-6.5, 3.4, 8.0], "target": [0.5, 1.0, -0.5]},
        {"frame": F(2.5), "position": [-4.2, 2.4, 6.0], "target": [0, 1.0, 1.8]},
        {"frame": F(5), "position": [2.6, 1.8, 2.6], "target": [0, 1.2, -1.2]},
        {"frame": F(8), "position": [2.0, 1.7, 1.6], "target": [0, 1.5, -1.8]},
        {"frame": F(10), "position": [6.8, 2.6, 1.8], "target": [4.2, 1.1, -2.6]},
        {"frame": F(12), "position": [5.6, 1.8, 0.6], "target": [4.5, 1.2, -3.0]},
    ],
    "objects": objects,
}

out = Path(_args.out) if _args.out else Path(__file__).resolve().parent / "demo_scene.json"
out.write_text(json.dumps(scene, indent=2))
mats = sorted({o["material"] for o in objects})
print(f"WROTE {out}")
print(f"objects={len(objects)} frames={FRAMES} fps={FPS}")
print(f"materials dipakai: {', '.join(mats)}")
