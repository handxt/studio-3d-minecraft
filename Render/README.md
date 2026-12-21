# Render (`fast_engine`)

Alur: **Author `scene.json` (atau `scene.py`) → Dump (`dump.npz`) → `gpu_render.py` → MP4**

Semua rendering memakai **`Render/fast_engine/gpu_render.py`** (ModernGL OpenGL headless + **4× MSAA native 1080p** + encode **`h264_nvenc`**). Teknik CPU/Cycles lama sudah dihapus total dari repo.

## 1. Dari `scene.json` (demo / authoring JSON)

```powershell
# Generate demo scene 12 detik (opsional)
python Render\build_demo_scene.py   # -> Render/demo_scene.json

# Konversi scene.json -> dump.npz (tanpa Blender)
python Render\fast_engine\dump_scene.py --scene Render\demo_scene.json --out dump.npz

# Preview PNG beberapa frame (4x MSAA 1080p)
python Render\fast_engine\gpu_render.py --dump dump.npz --time afternoon --shader complementary --only 1,150,240 --preview-dir Output\frames --resx 1920 --resy 1080 --msaa 4

# Render full 1080p60 ke MP4 (h264_nvenc di Colab T4)
python Render\fast_engine\gpu_render.py --dump dump.npz --time afternoon --shader complementary --resx 1920 --resy 1080 --fps 60 --msaa 4 --out Output\renders\demo.mp4
```

## 2. Dari `scene.py` (script Python Blender)

Pakai `Render/fast_engine/extract_dump.py` (Blender hanya dipakai
sekali untuk dump geometry + transform ke `dump.npz`, tanpa render)
lalu `gpu_render.py` — panduan lengkap di
[`fast_engine/README_COLAB.md`](fast_engine/README_COLAB.md).

## Isi folder

- `build_demo_scene.py` — generator cerita demo 12 detik (`demo_scene.json`, `demo_scene_60.json`)
- `fast_engine/dump_scene.py` — dump `scene.json` → `dump.npz` (pure Python + numpy + Pillow)
- `fast_engine/extract_dump.py` — dump `scene.py` Blender → `dump.npz`
- `fast_engine/gpu_render.py` — GPU renderer ModernGL (4× MSAA, GLSL shaders, `h264_nvenc`)
- `fast_engine/shader_loader.py` — loader `Shader/*.json` & `Time/*.json`
- `fast_engine/README_COLAB.md` — panduan lengkap Colab + format dump
