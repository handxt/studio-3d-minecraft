# Studio 3D Minecraft

An AI-assisted **Minecraft 3D cinematic & animation studio** skill repository.
Use this repository to author rich Minecraft scenes (`scene.json` or custom Python
scene dump builders), package everything into a **ready-to-render `.zip` bundle**,
and hand the bundle + Google Colab commands to the **user** so the user renders
the final 1080p60 MP4 on their GPU (`Render/fast_engine/gpu_render.py` via
ModernGL headless EGL + 4× MSAA + `h264_nvenc`).

> **CRITICAL FOR AI / AGENTS:**
> 1. **You ONLY create the scene files and deliverable `.zip` bundle for the user.**
>    **NEVER render the final video yourself** unless the user explicitly overrides
>    this rule. The **user** runs the GPU render on Google Colab (or their own GPU).
> 2. **Start by reading [`Setting/SYSTEM_PROMPT.md`](Setting/SYSTEM_PROMPT.md)**
>    and [`Setting/README.md`](Setting/README.md), plus [`Assets/INDEX.md`](Assets/INDEX.md),
>    before touching any code or `Assets/` subfolder.

## Non-Negotiable Quality Standards

- **Output format**: **1920×1080 (16:9)**, **60 FPS**, **4× MSAA**, clean image (no watermarks or subtitles unless requested).
- **Rich, non-trivial world**: Build detailed multi-layer terrain and environment spanning **at least 3–5 chunks (`48×48` to `80×80+` blocks)** with hills, roads/paths, vegetation, water, or architecture so the **empty void is never visible** from any camera angle.
- **No fog**: Keep distance fog **disabled** (`"fog_density": 0.0` in presets and `--no-fog` on `gpu_render.py`) so distant chunks remain crisp and clear.
- **Use built-in presets**: Choose lighting/atmosphere from [`Shader/`](Shader/) and sun/moon setup from [`Time/`](Time/).

## Quick Start (Deliverable Workflow)

1. **Read instructions & asset index**: [`Setting/SYSTEM_PROMPT.md`](Setting/SYSTEM_PROMPT.md), [`Setting/README.md`](Setting/README.md), [`Assets/INDEX.md`](Assets/INDEX.md).
2. **Build the scene & dump script** (optional local verification of `.json` / small `.npz` geometry dump using `Render/fast_engine/dump_scene.py`).
3. **Package the `.zip` bundle in `Output/`** containing everything needed on Colab (`dump_*.py` or `dump.npz`, `render_colab.py`, `gpu_render.py`, `shader_loader.py`, `Shader/`, `Time/`, and only the required textures/models).
4. **Deliver the `.zip` path + copy-paste Colab commands** to the user:

```bash
!unzip -q <bundle>.zip -d studio_render
%cd studio_render
!mkdir -p /usr/share/glvnd/egl_vendor.d && echo '{"file_format_version":"1.0.0","ICD":{"library_path":"libEGL_nvidia.so.0"}}' > /usr/share/glvnd/egl_vendor.d/10_nvidia.json
!V=$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -n1 | cut -d. -f1) && apt-get -qq update && apt-get -qq install -y libnvidia-gl-$V
!pip install -q moderngl numpy pillow
!python3 render_colab.py
```

## Repository Structure

```text
/Setting/   Central documentation, AI system prompt (SYSTEM_PROMPT.md), and asset tools
/Assets/    Vanilla Minecraft assets + studio models/skins/animations (indexed in Assets/INDEX.md)
/Camera/    Camera conventions and sample keyframe tracks
/Shader/    Java-style GLSL shader presets (complementary, bsl_warm, vanilla_plus, night_lantern)
/Time/      Time-of-day lighting presets (dawn, morning, noon, afternoon, sunset, dusk, night, midnight)
/Render/    Scene generator + fast_engine/ (dump_scene.py, extract_dump.py, gpu_render.py, shader_loader.py)
/Output/    Deliverable .zip bundles, exports, and user-rendered outputs (gitignored)
```

## Asset License Notice

- All vanilla textures, models, fonts, particles, and sky assets come from the repository owner's copy of Minecraft (private repository, personal owner use only) — see [`LICENSE-MOJANG.md`](LICENSE-MOJANG.md).
- Regenerate vanilla assets locally from your Minecraft jar via `powershell -ExecutionPolicy Bypass -File Setting\tools\extract_vanilla.ps1`.
