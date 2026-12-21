# Movement

Entity animation definitions — the **single source of truth** consumed by
`Render/fast_engine/dump_scene.py`. All JSON files here are studio-authored
(not extracted from the Minecraft jar).

## Structure

```text
player/idle.json      implemented — gentle breathing & arm sway
player/walk.json      implemented — phase 7, leg swing 0.9, arm swing 0.7, vertical bob
player/punch.json     implemented — phase 5.2, right arm -1.45, cubed easing curve
player/run.json       spec-only — faster walk cycle + forward lean
humanoid/zombie.json  zombie pose (arms raised forward); walk/punch inherit player timings
movements.json        index of all animation definitions above
mobs.json             roster of all mob texture groups in Assets/Mob/Texture/
```

## Per-Mob Notes

- **Humanoids** (`zombie`, `husk`, `drowned`, `skeleton`, `stray`, `wither_skeleton`, `player`):
  models live in `Assets/Mob/Model/` or `Assets/Player/Model/`, using the `player/` timings above.
- **Other mobs**: textures are in `Assets/Mob/Texture/`; custom models and animations are marked `pending` in `mobs.json`.
