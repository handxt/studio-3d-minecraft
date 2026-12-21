# Setting — Central Documentation Hub

Central manual and operational rules for AI agents and developers working in
**Studio 3D Minecraft**. Read this folder before authoring scenes, modifying
assets, or building render bundles.

## Documentation Index (`Setting/`)

| Document | Purpose |
|---|---|
| [`Setting/SYSTEM_PROMPT.md`](SYSTEM_PROMPT.md) | **Mandatory AI prompt & quality rules** (bundle-only rule, 1080p60, 3–5 chunk terrain, no void, no fog) |
| [`Setting/README.md`](README.md) | Repository map, low-context reading protocol, end-to-end deliverable workflow |
| [`Setting/Assets.md`](Assets.md) | `Assets/` layout, `Block` vs `Item` distinction, regeneration tools, Mojang license |
| [`Setting/Scene.md`](Scene.md) | `scene.json` v1/v2 schema, camera conventions, animations, `Time/`, `Shader/` |
| [`Setting/Render.md`](Render.md) | GPU engine (`Render/fast_engine/gpu_render.py`), CLI flags, and critical gotchas |

## Repository Map

```text
/Setting/             Central markdown docs + SYSTEM_PROMPT.md + maintenance tools (tools/)
/Assets/              Vanilla library + studio models/skins/animations (indexed in Assets/INDEX.md)
  Block/Texture/      3D block textures for terrain & architecture, sorted by category
  Block/Model/        Block models & blockstates JSON
  Font/               Bitmap glyphs (.png), PressStart2P (.ttf), font JSON definitions
  Item/               2D item sprites held/equipped by players, sorted by category
  Mob/Texture/        Mob/entity textures sorted by mob category
  Mob/Model/          Custom studio mob geometry JSONs
  Particle/           Effects/, Colormap/, Painting/
  Sky/                Sun/, Moon/ (8 phases), Environment/ (clouds, end_sky, rain, snow)
  Player/Skin/        18 default player skins (steve.png, alex.png, etc.)
  Player/Model/       Player geometry JSONs (player_steve.json, player_alex.json)
  Movement/           Animation definitions (player/, humanoid/, mobs.json)
/Camera/              Camera track conventions & demo track (demo_track.json)
/Shader/              Java-style GLSL shader presets (complementary, bsl_warm, vanilla_plus, night_lantern)
/Time/                Time-of-day presets (dawn, morning, noon, afternoon, sunset, dusk, night, midnight)
/Render/              build_demo_scene.py + fast_engine/ (dump_scene, extract_dump, gpu_render, shader_loader)
/Output/              Deliverable .zip bundles, scene exports, and rendered frames/videos (gitignored)
```

## Low-Context Reading Protocol (MANDATORY)

`Assets/` contains thousands of files. **Never recursively list or scan the
entire repository or `Assets/`** — follow this exact lookup order:

1. Read [`Assets/INDEX.md`](../Assets/INDEX.md) or `Assets/index.json` for
   folder names and file counts.
2. Drill down **only** into the exact category subfolder needed for your task
   (for example, oak textures -> `Assets/Block/Texture/Oak/`).
3. Check rosters/configs directly:
   - Mob roster: `Assets/Movement/mobs.json`
   - Player animations: `Assets/Movement/player/*.json`
   - Geometry models: `Assets/Player/Model/*.json`, `Assets/Mob/Model/*.json`

## Standard AI Deliverable Workflow

1. **Read constraints**: Review [`Setting/SYSTEM_PROMPT.md`](SYSTEM_PROMPT.md)
   and [`Setting/Scene.md`](Scene.md).
2. **Design & author the scene**:
   - Build rich terrain spanning **at least 3–5 chunks (`48×48` to `80×80+` blocks)**
     with layered height/scenery so the empty void is never visible.
   - Author `scene.json` (saved to `Output/exports/`) or a dedicated scene dump
     builder script (`dump_<project>.py`), targeting **1920×1080 @ 60 FPS**.
3. **Select presets**:
   - Choose a [`Shader/`](../Shader/) preset (all ship with zero distance fog)
     and a [`Time/`](../Time/) preset.
4. **Verify locally WITHOUT full video rendering**:
   - Syntax check Python scripts (`python -m py_compile ...`).
   - Validate JSON files and texture paths.
   - Optionally run a tiny multi-frame dump smoke test to verify `.npz` schema
     integrity — **DO NOT run full GPU video renders yourself**.
5. **Package & deliver `.zip` to user**:
   - Create `Output/<project>_colab_bundle.zip` with `render_colab.py` configured
     for `--resx 1920 --resy 1080 --fps 60 --msaa 4 --no-fog`.
   - Give the user the `.zip` path and exact Google Colab commands so **the user**
     runs the GPU render.
