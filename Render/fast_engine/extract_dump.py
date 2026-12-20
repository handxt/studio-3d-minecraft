# extract_dump.py — ONE-TIME dump of the studio_render_pkg scene for
# fast_render.py. No rendering happens here; this only records static
# geometry/materials plus per-frame object/camera matrices and lighting.
#
# Run inside Blender (4.2 in Colab, or any recent local Blender):
#   blender -b --python extract_dump.py -- --scene scene.py --out dump.npz
# Optional: --start-frame N --end-frame M to dump a subrange (for tests).
#
# How it works: loads scene.py, cuts everything from the render-loop marker
# onward (so nothing renders), execs the scene-building half in this
# script's namespace, then walks apply(t) frame by frame reading matrices.
import os
import sys

import numpy as np
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shader_loader import TEX_WATER, classify_tex_kind

_argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def aarg(name, default):
    return type(default)(_argv[_argv.index(name) + 1]) if name in _argv else default


SCENE = aarg('--scene', 'scene.py')
OUT = aarg('--out', 'dump.npz')
F_START = aarg('--start-frame', 1)
F_END = aarg('--end-frame', 0)  # 0 = full timeline

_src = open(SCENE, encoding='utf-8').read()
_head = _src.split('# ---------------------------------------------------------------- render loop')[0]
_g = dict(globals())
_g['__file__'] = os.path.abspath(SCENE)
sys.path.insert(0, os.path.dirname(os.path.abspath(SCENE)))
exec(compile(_head, SCENE, 'exec'), _g)

# pull names built by scene.py out of the exec namespace
apply = _g['apply']
cam = _g['cam']
bg = _g['bg']
amb = _g['amb']
sun_data = _g['sun_data']
fill_data = _g['fill_data']
sun_obj = _g['sun']
fill_obj = _g['fill']
FPS = _g['FPS']
TOTAL = _g['TOTAL']
CARD = _g['CARD']


def srgb_to_linear(x):
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4).astype(np.float32)


# --------------------------------------------------------------------- materials
tex_arrays = []
tex_mode = []      # 0 opaque, 1 alpha cutout, 2 alpha blend
tex_kind = []      # 0 normal, 1 leaves, 2 plant, 3 water, 4 glass
tex_emission = []
_mat_cache = {}


def _upstream_tex_and_tint(base_sock):
    """BFS upstream from a Principled input; find TexImage and MixRGB tint."""
    seen = set()
    queue = [base_sock]
    tex_node = None
    tint = None
    while queue:
        sock = queue.pop(0)
        for link in sock.links:
            n = link.from_node
            if n.name in seen:
                continue
            seen.add(n.name)
            if n.type == 'TEX_IMAGE':
                tex_node = n
            elif n.type in ('MIX_RGB', 'MIX'):
                if getattr(n, 'blend_type', '') == 'MULTIPLY' and tint is None:
                    # tint = the UNLINKED color input (linked one is the texture):
                    # legacy MixRGB: Color2; new Mix node: B. Never by index.
                    for inp in n.inputs:
                        if inp.links:
                            continue
                        try:
                            dv = inp.default_value
                            if len(dv) >= 3 and inp.type == 'RGBA':
                                tint = tuple(dv[:3])
                                break
                        except Exception:
                            continue
                queue.extend(inp for inp in n.inputs if inp.links)
            else:
                queue.extend(inp for inp in n.inputs if inp.links)
    return tex_node, tint


def register_material(mat):
    if mat is None:
        key = 'default_white'
    else:
        key = mat.as_pointer()
    if key in _mat_cache:
        return _mat_cache[key]
    idx = len(tex_arrays)
    name = mat.name if mat else ''
    emission = np.zeros(3, dtype=np.float32)
    mode = 0
    tex_node = None
    tint = None
    base_col = (1.0, 1.0, 1.0, 1.0)
    alpha_linked = False
    if mat is not None and mat.use_nodes:
        princ = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if princ is not None:
            alpha_linked = bool(princ.inputs['Alpha'].links) if 'Alpha' in princ.inputs else False
            base_col = tuple(princ.inputs['Base Color'].default_value[:4])
            tex_node, tint = _upstream_tex_and_tint(princ.inputs['Base Color'])
            e_col = None
            for nm in ('Emission Color', 'Emission'):
                if nm in princ.inputs:
                    e_col = princ.inputs[nm].default_value
                    break
            if e_col is not None and 'Emission Strength' in princ.inputs:
                emission = (np.asarray(e_col[:3], dtype=np.float32)
                            * float(princ.inputs['Emission Strength'].default_value))
    kind = 0
    if tex_node is not None and tex_node.image is not None:
        img = tex_node.image
        kind = classify_tex_kind(f"{name} {img.name}")
        w, h = int(img.size[0]), int(img.size[1])
        raw = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
        arr = np.empty((h, w, 4), dtype=np.float32)
        arr[:, :, :3] = srgb_to_linear(raw[:, :, :3])  # Blender .pixels are sRGB 0..1
        arr[:, :, 3] = raw[:, :, 3]
        if tint is not None:
            arr[:, :, :3] *= np.asarray(tint, dtype=np.float32)[None, None, :]
        mode = 2 if kind == TEX_WATER else 0
        if alpha_linked:
            mode = 2 if ('glass' in name.lower() or kind == TEX_WATER) else 1
    else:
        kind = classify_tex_kind(name)
        arr = np.ones((1, 1, 4), dtype=np.float32)
        arr[0, 0, :3] = np.asarray(base_col[:3], dtype=np.float32)
        arr[0, 0, 3] = base_col[3]
        mode = 2 if kind == TEX_WATER else 0
    tex_arrays.append(np.ascontiguousarray(arr))
    tex_mode.append(mode)
    tex_kind.append(kind)
    tex_emission.append(emission.astype(np.float32))
    _mat_cache[key] = idx
    return idx


# --------------------------------------------------------------------- geometry
apply(0.0)
bpy.context.view_layer.update()

objects = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.data and o.data.polygons]
verts_chunks = []
obj_range = [0]
all_tris = []
tri_uv_list = []
tri_mat_list = []
tri_obj_list = []

for oi, obj in enumerate(objects):
    me = obj.data
    nv = len(me.vertices)
    flat = np.zeros(nv * 3, dtype=np.float32)
    me.vertices.foreach_get('co', flat)
    verts_chunks.append(flat.reshape(nv, 3).copy())
    base = obj_range[-1]
    uv_layer = me.uv_layers.active
    if uv_layer is not None:
        uv_flat = np.zeros(len(me.loops) * 2, dtype=np.float32)
        uv_layer.data.foreach_get('uv', uv_flat)
    else:
        uv_flat = np.zeros(len(me.loops) * 2, dtype=np.float32)
    mats = list(me.materials)
    for poly in me.polygons:
        slot = poly.material_index
        midx = register_material(mats[slot] if slot < len(mats) else None)
        loops = list(range(poly.loop_start, poly.loop_start + poly.loop_total))
        if len(loops) < 3:
            continue
        vids = [me.loops[li].vertex_index for li in loops]
        uvs = [(float(uv_flat[li * 2]), float(uv_flat[li * 2 + 1])) for li in loops]
        for i in range(1, len(loops) - 1):
            tri_idx = (0, i, i + 1)
            all_tris.append(tuple(base + vids[j] for j in tri_idx))
            tri_uv_list.append(tuple(uvs[j] for j in tri_idx))
            tri_mat_list.append(midx)
            tri_obj_list.append(oi)
    obj_range.append(base + nv)

verts = np.concatenate(verts_chunks) if verts_chunks else np.zeros((0, 3), dtype=np.float32)
tris = np.asarray(all_tris, dtype=np.int64)
tri_uv = np.asarray(tri_uv_list, dtype=np.float32)
tri_mat = np.asarray(tri_mat_list, dtype=np.int64)
tri_obj = np.asarray(tri_obj_list, dtype=np.int64)
obj_range = np.asarray(obj_range, dtype=np.int64)
print(f'DUMP geometry: objects={len(objects)} verts={verts.shape[0]} tris={tris.shape[0]} mats={len(tex_arrays)}')

# --------------------------------------------------------------------- lights
def light_dir(obj):
    q = obj.matrix_world.to_quaternion()
    d = q @ Vector((0, 0, -1))
    d.normalize()
    return d


SUN_DIR = -light_dir(sun_obj)   # direction TO the sun
FILL_DIR = -light_dir(fill_obj)
SUN_COL = np.asarray(sun_data.color[:3], dtype=np.float32)
FILL_COL = np.asarray(fill_data.color[:3], dtype=np.float32)
print('DUMP sun_dir(to sun)=', tuple(round(float(x), 3) for x in SUN_DIR),
      'fill_dir=', tuple(round(float(x), 3) for x in FILL_DIR))

# --------------------------------------------------------------------- frames
end_frame = F_END if F_END > 0 else int(TOTAL * FPS) + 1
n_frames = end_frame - F_START + 1
obj_mats = np.zeros((n_frames, len(objects), 4, 4), dtype=np.float32)
cam_mats = np.zeros((n_frames, 4, 4), dtype=np.float32)
sky = np.zeros((n_frames, 3), dtype=np.float32)
amb_arr = np.zeros((n_frames, 3), dtype=np.float32)
sun_e = np.zeros(n_frames, dtype=np.float32)
fill_e = np.zeros(n_frames, dtype=np.float32)
black = np.zeros(n_frames, dtype=bool)


def mat_to_np(m):
    return np.array([tuple(r) for r in m], dtype=np.float32)


for fi in range(n_frames):
    f = F_START + fi
    t = (f - 1) / FPS
    if CARD[0] <= t < CARD[1]:
        black[fi] = True
        cam_mats[fi] = mat_to_np(cam.matrix_world)
        continue
    apply(t)
    bpy.context.view_layer.update()
    for oi, obj in enumerate(objects):
        obj_mats[fi, oi] = mat_to_np(obj.matrix_world)
    cam_mats[fi] = mat_to_np(cam.matrix_world)
    sky[fi] = bg.inputs[0].default_value[:3]
    amb_arr[fi] = np.asarray(amb.inputs[0].default_value[:3], dtype=np.float32) * float(amb.inputs[1].default_value)
    sun_e[fi] = float(sun_data.energy)
    fill_e[fi] = float(fill_data.energy)
    if (fi + 1) % 500 == 0:
        print(f'DUMP frame {f}/{end_frame}', flush=True)

save = dict(
    verts=verts, tris=tris, tri_uv=tri_uv, tri_mat=tri_mat, tri_obj=tri_obj,
    obj_range=obj_range, obj_mats=obj_mats, cam_mats=cam_mats,
    sky=sky, amb=amb_arr, sun_energy=sun_e, fill_energy=fill_e,
    black_frames=black, frame_start=np.array(F_START), fps=np.array(FPS),
    fov_y=np.array(float(cam.data.angle_y)),
    sun_dir=np.asarray(SUN_DIR, dtype=np.float32),
    fill_dir=np.asarray(FILL_DIR, dtype=np.float32),
    sun_color=SUN_COL, fill_color=FILL_COL,
    tex_alpha_mode=np.asarray(tex_mode, dtype=np.int64),
    tex_kind=np.asarray(tex_kind, dtype=np.int64),
    tex_emission=np.asarray(tex_emission, dtype=np.float32),
    tex_count=np.array(len(tex_arrays)),
)
for i, arr in enumerate(tex_arrays):
    save[f'tex_{i}'] = arr
np.savez(OUT, **save)
print(f'DUMP saved {OUT}: frames={n_frames} ({F_START}..{end_frame}) tex={len(tex_arrays)}')
