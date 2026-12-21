# Render (`fast_engine`)

Workflow: **Author scene (`scene.json` or `dump_*.py`) → Package `.zip` in `Output/` → User renders with `gpu_render.py` → MP4 (1080p60)**

All rendering uses **`Render/fast_engine/gpu_render.py`** (ModernGL headless EGL
+ **4× MSAA native 1080p** + **`h264_nvenc`**). All legacy CPU rendering code
has been removed from this repository.

> **AI vs User Responsibility:** AI builds and packages the scene scripts, assets,
> and `.zip` bundle in `Output/`, then hands Colab commands to the user. **The
> user executes the GPU render.**

## 1. From `scene.json` (pure Python, no Blender)

```bash
# Convert scene.json -> dump.npz
python3 Render/fast_engine/dump_scene.py --scene Output/exports/scene.json --out dump.npz --fps 60

# Full 1080p60 render (executed by user on GPU with zero distance fog)
python3 Render/fast_engine/gpu_render.py --dump dump.npz --time afternoon --shader complementary --resx 1920 --resy 1080 --fps 60 --msaa 4 --no-fog --out Output/renders/video.mp4
```

## 2. From `scene.py` (Blender script dump path)

Use `Render/fast_engine/extract_dump.py` (Blender runs **once** solely to export
geometry and transforms into `dump.npz`, with no Blender rendering), then let
`gpu_render.py` render the frames on GPU. Full Colab instructions and `.npz`
schema are in [`fast_engine/README_COLAB.md`](fast_engine/README_COLAB.md).

## Directory Contents

- `build_demo_scene.py` — Sample scene generator (`demo_scene.json`, `demo_scene_60.json`)
- `fast_engine/dump_scene.py` — Converts `scene.json` → `dump.npz` (pure Python + NumPy + Pillow)
- `fast_engine/extract_dump.py` — Exports a Blender `scene.py` → `dump.npz`
- `fast_engine/gpu_render.py` — ModernGL GPU renderer (4× MSAA, GLSL shaders, `--no-fog`, `h264_nvenc`)
- `fast_engine/shader_loader.py` — Loads presets from `Shader/*.json` and `Time/*.json`
- `fast_engine/README_COLAB.md` — Google Colab execution guide & `dump.npz` schema
