# Render (`fast_engine`)

Alur: **Author `scene.json` (atau `scene.py`) → Dump (`dump.npz`) → `gpu_render.py` / `fast_render.py` → MP4**

Semua rendering pakai `Render/fast_engine/`:
- **`gpu_render.py` (GPU T4 / Colab)**: ModernGL OpenGL headless + **4× MSAA native 1080p** + encode **`h264_nvenc`**.
- **`fast_render.py` (CPU fallback)**: custom numba rasterizer jika tanpa GPU OpenGL.

## 1. Dari `scene.json` (demo / authoring JSON)

```powershell
# Generate demo scene 12 detik (opsional)
python Render\build_demo_scene.py   # -> Render/demo_scene.json

# Konversi scene.json -> dump.npz (tanpa Blender)
python Render\fast_engine\dump_scene.py --scene Render\demo_scene.json --out dump.npz

# Render via GPU (Colab T4: 4x MSAA 1080p60 + NVENC)
python Render\fast_engine\gpu_render.py --dump dump.npz --time afternoon --shader complementary --resx 1920 --resy 1080 --fps 60 --msaa 4 --out Output\renders\demo.mp4

# Atau render via CPU fallback
python Render\fast_engine\fast_render.py --dump dump.npz --shader complementary --out Output\renders\demo.mp4 --resx 1280 --resy 720 --fps 24
```

## 2. Dari `scene.py` (script Python Blender)

Pakai `Render/fast_engine/extract_dump.py` (Blender hanya dipakai
sekali untuk dump geometry + transform ke `dump.npz`, tanpa render)
lalu `gpu_render.py` (atau `fast_render.py`) — panduan lengkap di
[`fast_engine/README_COLAB.md`](fast_engine/README_COLAB.md).

## Isi folder

- `build_demo_scene.py` — generator cerita demo 12 detik (`demo_scene.json`, `demo_scene_60.json`)
- `fast_engine/dump_scene.py` — dump `scene.json` → `dump.npz` (pure Python + numpy + Pillow)
- `fast_engine/extract_dump.py` — dump `scene.py` Blender → `dump.npz`
- `fast_engine/gpu_render.py` — GPU renderer ModernGL (4× MSAA, GLSL shaders, `h264_nvenc`)
- `fast_engine/fast_render.py` — CPU fallback rasterizer numba + pipe raw video ke ffmpeg
- `fast_engine/shader_loader.py` — loader `Shader/*.json` & `Time/*.json`
- `fast_engine/README_COLAB.md` — panduan lengkap Colab + format dump + arsitektur GPU/CPU
