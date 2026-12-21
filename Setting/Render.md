# Render Pipeline (`Render/fast_engine/gpu_render.py`)

All video rendering runs through **`gpu_render.py`** (ModernGL headless EGL,
**native 1080p 4× MSAA**, 3×3 PCF shadow map, `car_paint` clearcoat reflection,
Fresnel water + procedural ripples, optional fog disabled by default, 9-tap
separable Gaussian bloom, ACES filmic tone mapping, and **`h264_nvenc`** MP4
encoding). Old CPU rendering techniques have been completely removed.

> **Important Role Reminder:**
> AI agents package the `.zip` deliverable for the user and **do not execute the
> final video render locally**. The **user** runs `gpu_render.py` (or
> `render_colab.py`) on their GPU (e.g. Google Colab T4).

## Recommended Target Flags (User GPU Execution)

```bash
# Convert scene.json -> dump.npz (pure Python, no Blender required)
python3 dump_scene.py --scene scene.json --out dump.npz --fps 60

# Optional single-frame preview PNG check
python3 gpu_render.py --dump dump.npz --time afternoon --shader complementary --only 1,180,360 --preview-dir prev --resx 1920 --resy 1080 --msaa 4 --no-fog

# Full 1080p 60fps MP4 render (executed by user on GPU T4 via h264_nvenc)
# --time:   dawn | morning | noon | afternoon | sunset | dusk | night | midnight
# --shader: complementary | vanilla_plus | bsl_warm | night_lantern | none
python3 gpu_render.py --dump dump.npz --time afternoon --shader complementary --resx 1920 --resy 1080 --fps 60 --msaa 4 --no-fog --codec auto --preset medium --crf 16 --out Output/renders/video.mp4
```

## Optional Blender Script Path (`scene.py`)

If a scene originates from a Blender Python script (`scene.py`), Blender is used
**only once** to export geometry and per-frame transforms into `dump.npz` via
`Render/fast_engine/extract_dump.py` (without Blender rendering), and then the
user renders `dump.npz` with `gpu_render.py`. See
[`Render/fast_engine/README_COLAB.md`](../Render/fast_engine/README_COLAB.md)
for the full `dump.npz` schema and Colab instructions.

## Critical Render Gotchas

- **Enable hardware NVIDIA EGL in Colab instructions**: Always include the `10_nvidia.json` + `libnvidia-gl-$V` setup lines before running `gpu_render.py` on Google Colab so the container uses the NVIDIA T4 GPU instead of silently falling back to CPU `llvmpipe`.
- **Zero fog by default**: All `Shader/*.json` presets use `fog_density: 0.0`, and `--no-fog` explicitly forces fog off regardless of preset overrides.
- **Vertical camera FOV**: Always `angle_y = radians(55)`.
- **Vanilla foliage/grass textures are grayscale**: They must receive linear-space tint multiplication (leaves `(0.16, 0.8, 0.05)`, grass `(0.25, 0.5, 0.12)`) and alpha cutout (`tex_alpha_mode = 1`).
- **Blender arguments after `--`**: `extract_dump.py` parses `sys.argv` manually after `--` because Blender consumes earlier flags.
- **MixRGB tint sockets in Blender**: Always read the unlinked color socket (`Color2` legacy / `B` in modern Mix nodes), never a fixed socket index.
- **64×64 skin UV mapping**: Right arm top = `[44, 16, 4, 4]`, left arm top = `[36, 48, 4, 4]`, torso top = `[20, 16, 8, 4]` (`[40, 16]` and `[32, 48]` are empty/transparent).
