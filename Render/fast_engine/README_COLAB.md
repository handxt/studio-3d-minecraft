# Fast Engine (`gpu_render.py`) — Google Colab GPU Guide

Primary GPU renderer for **Studio 3D Minecraft** powered by **ModernGL headless OpenGL (EGL)** on GPU (e.g. Google Colab Tesla T4):
- **Native 1080p with 4× MSAA** (`RGBA16F` multisample renderbuffer + hardware resolve) — crisp edges without 4K supersampling overhead.
- **2048×2048 Shadow Map + 3×3 PCF**: Static world shadow pass is baked once; dynamic objects update per frame via `copy_framebuffer`.
- **Java-Style GLSL Shaders**: Procedural sky gradient + sun disc/glow, vertex-animated foliage & water, `car_paint` clearcoat Fresnel reflections & specular highlights, semi-transparent Fresnel water with procedural ripples and depth pre-pass, 9-tap separable Gaussian bloom, and ACES filmic tone mapping (with **distance fog disabled** for sharp multi-chunk visibility).
- **Hardware Video Encoding**: Pipes raw RGB24 directly to `ffmpeg -c:v h264_nvenc` (automatically falls back to `libx264` if NVENC is absent).

> **Note for AI Agents:** Do **not** run full video renders on your own machine.
> Package the `.zip` bundle in `Output/` and give the user the Colab commands below.

## Dumping to `dump.npz`

- **From `scene.json` (`studio-scene` v1/v2)**: Use `dump_scene.py` (pure Python + NumPy + Pillow, zero Blender dependency).
- **From custom Python builders (`dump_<project>.py`)**: Generates multi-clip `.npz` files directly with NumPy + Pillow.
- **From `scene.py` (Blender script)**: Blender runs once solely to export geometry and transforms via `extract_dump.py` (no Blender rendering).

## Google Colab Commands (Run by User on T4 GPU)

> **Important (Enable Hardware NVIDIA EGL):** Without `10_nvidia.json` and
> `libnvidia-gl`, Google Colab containers silently fall back to CPU `llvmpipe`
> (~2.5s/frame). Run the EGL setup lines once per Colab runtime and verify
> `GPU_GL:` prints `NVIDIA Tesla T4` (not `llvmpipe`).

```bash
# 0) Enable hardware NVIDIA EGL on Google Colab T4
!mkdir -p /usr/share/glvnd/egl_vendor.d
!echo '{"file_format_version":"1.0.0","ICD":{"library_path":"libEGL_nvidia.so.0"}}' > /usr/share/glvnd/egl_vendor.d/10_nvidia.json
!V=$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -n1 | cut -d. -f1) && apt-get -qq update && apt-get -qq install -y libnvidia-gl-$V
!pip install -q moderngl numpy pillow

# 1a) Dump from scene.json (pure Python)
!python3 dump_scene.py --scene scene.json --out dump.npz --fps 60
# or 1b) Dump from Blender scene.py
!./blender-4.2.0-linux-x64/blender -b --python extract_dump.py -- --scene scene.py --out dump.npz

# 2) Optional preview frames (1080p, 4x MSAA, zero fog)
!python3 gpu_render.py --dump dump.npz --time afternoon --shader complementary --only 1,180,360 --preview-dir prev --resx 1920 --resy 1080 --msaa 4 --no-fog

# 3) Full 1080p 60fps MP4 render via h264_nvenc
!python3 gpu_render.py --dump dump.npz --time afternoon --shader complementary --resx 1920 --resy 1080 --fps 60 --msaa 4 --no-fog --codec auto --preset medium --crf 16 --out video.mp4
```

## `dump.npz` Binary Format

All arrays are plain numeric/string NumPy arrays (no pickle):

| Key | Contents |
|---|---|
| `verts`, `tris`, `tri_uv`, `tri_mat`, `tri_obj`, `obj_range` | Combined static geometry for all mesh objects |
| `tex_0..tex_{n-1}`, `tex_count`, `tex_alpha_mode` (0 opaque / 1 cutout / 2 blend), `tex_kind` (0 normal / 1 leaves / 2 plant / 3 water / 4 glass / 5 car_paint), `tex_emission` | Per-material linear RGB texture data (sRGB decoded, block/foliage tints pre-baked) |
| `obj_mats` (F,O,4,4), `cam_mats` (F,4,4) | Per-frame object world matrices and camera matrices |
| `sky`, `amb`, `sun_energy`, `fill_energy` | Per-frame lighting & sky colors |
| `sun_dir`, `fill_dir` (direction **toward** the light), `sun_color`, `fill_color` | Light directions and colors |
| `black_frames`, `frame_start`, `fps`, `fov_y` | Blackout mask, start frame, FPS, vertical FOV (`radians(55)`) |
| `shader_name`, `time_name` | Optional default `Shader/` and `Time/` preset names |

## Critical Gotchas

- **Blender flags after `--`**: `extract_dump.py` parses `sys.argv` manually after `--`.
- **Grayscale vanilla leaves/grass textures**: Always apply linear-space tint multiplication and alpha cutout (`tex_alpha_mode = 1`).
- **MixRGB tint socket in Blender**: Read the unlinked color socket (`Color2` legacy / `B` in modern Mix nodes), never a fixed numeric index.
