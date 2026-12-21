# Mojang Asset License Notice (Vanilla Minecraft)

This repository **does not** publicly distribute Minecraft assets. Status of each
directory in this private workspace:

## Mojang / Microsoft Copyright (Private Owner Use Only)

The following folders contain assets extracted directly from the repository
owner's licensed copy of Minecraft Java Edition for personal/local use:

- `Assets/Block/` — block textures (`Texture/`) and block models/blockstates (`Model/`)
- `Assets/Item/` — 2D item textures sorted by category
- `Assets/Mob/Texture/` — mob/entity textures sorted by category
- `Assets/Player/Skin/` — default player skins (Steve, Alex, etc.)
- `Assets/Particle/` — particle textures, paintings, colormaps
- `Assets/Sky/` — sun, moon (8 phases), clouds, end_sky, end_flash, rain, snow
- `Assets/Font/` — vanilla font glyphs (`.png` and `.json`; `PressStart2P-Regular.ttf` / `OFL.txt` is SIL Open Font License 1.1)

These assets remain the property of Mojang/Microsoft. Use is restricted to
personal/local work derived from the owner's own Minecraft copy. Regenerate
anytime from your local jar:

```powershell
powershell -ExecutionPolicy Bypass -File Setting\tools\extract_vanilla.ps1
```

Redistributing vanilla textures or models (including making this repository
public or selling raw assets) is not permitted — refer to Mojang's Minecraft EULA
and Commercial Usage Guidelines (`minecraft.net`). Videos produced with these
assets follow standard Minecraft video content guidelines.

## Keep This Repository Private

`studio-3d-minecraft` is **private** solely so the AI skill can reference
genuine vanilla textures for the owner's projects. **Never make this repository
public** while vanilla assets remain committed.

## Original Repository Files (Non-Mojang)

Engine and generator scripts (`Render/`), documentation & prompts (`Setting/`),
presets (`Shader/`, `Time/`, `Camera/`), animation definitions (`Assets/Movement/`),
studio-authored models (`Assets/Mob/Model/`, `Assets/Player/Model/`), and demo
scenes (`Render/demo_scene.json`) belong to this project.
