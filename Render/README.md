# Render (`fast_engine`)

Alur: **Author `scene.json` (atau `scene.py`) → Dump (`dump.npz`) → `fast_render.py` → MP4**

Semua rendering pakai `Render/fast_engine/` (custom numba rasterizer).
Renderer lama berbasis Cycles sudah dihapus karena jauh lebih lambat.

## 1. Dari `scene.json` (demo / authoring JSON)

```powershell
# Generate demo scene 12 detik (opsional)
python Render\build_demo_scene.py   # -> Render/demo_scene.json

# Konversi scene.json -> dump.npz (tanpa Blender)
python Render\fast_engine\dump_scene.py --scene Render\demo_scene.json --out dump.npz

# Preview frame tertentu (PNG) pakai shader Java-style
python Render\fast_engine\fast_render.py --dump dump.npz --shader complementary --only 1,150,240 --preview-dir Output\frames --resx 1280 --resy 720

# Render full ke MP4 (preset: complementary, vanilla_plus, bsl_warm, night_lantern, atau none)
python Render\fast_engine\fast_render.py --dump dump.npz --shader complementary --out Output\renders\demo.mp4 --resx 1280 --resy 720 --fps 24
```

## 2. Dari `scene.py` (script Python Blender)

Pakai `Render/fast_engine/extract_dump.py` (Blender hanya dipakai
sekali untuk dump geometry + transform ke `dump.npz`, tanpa render)
lalu `fast_render.py` — panduan lengkap + benchmark di
[`fast_engine/README_COLAB.md`](fast_engine/README_COLAB.md).

## Isi folder

- `build_demo_scene.py` — generator cerita demo 12 detik (`demo_scene.json`, `demo_scene_60.json`)
- `fast_engine/dump_scene.py` — dump `scene.json` → `dump.npz` (pure Python + numpy + Pillow)
- `fast_engine/extract_dump.py` — dump `scene.py` Blender → `dump.npz`
- `fast_engine/fast_render.py` — rasterizer numba + pipe raw video ke ffmpeg
- `fast_engine/README_COLAB.md` — panduan lengkap Colab + model shading + troubleshooting
