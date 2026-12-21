# Scene, Camera, Movement, Shader, and Time Specification

## `scene.json` Format

### v1 (static / basic)
```json
{
  "format": "studio-scene",
  "version": 1,
  "character": {"skin": "steve", "animation": "walk"},
  "camera": {"position": [x, y, z], "target": [x, y, z]},
  "objects": []
}
```

### v2 (timeline animation)
- Root fields:
  - `frames` (int), `fps` (default `60` for cinematic deliverables)
  - `shader` (optional): preset name from `Shader/` (`"complementary"`, `"vanilla_plus"`, `"bsl_warm"`, `"night_lantern"`, or `"none"`)
  - `time` (optional): preset name from `Time/` (`"dawn"`, `"morning"`, `"noon"`, `"afternoon"`, `"sunset"`, `"dusk"`, `"night"`, `"midnight"`)
- `character.path`: `[{"frame": 1, "position": [x, y, z]}]` (three.js coordinates: `+X` right, `+Y` up, `+Z` south; position is the feet anchor).
- `character.segments`: `[{"from": 49, "to": 120, "animation": "walk"}]`
- `camera_track`: `[{"frame": 1, "position": [x, y, z], "target": [x, y, z]}]`
- `objects[]`: `{"type": "block", "material": "...", "position": [x,y,z], "scale": [sx,sy,sz], "keys": [{"frame": ..., "position": [...], "scale": [...]}]}`
  - Use `scale: [0.001, 0.001, 0.001]` to hide broken or disappearing blocks on specific frames.
- Special materials handled by `dump_scene.py` + `gpu_render.py`:
  - `grass_block` (`grass_block_top` linear green tint + `grass_block_side` + `dirt`)
  - `oak_log` (`oak_log_top` + `oak_log`)
  - `glowstone`, `sea_lantern`, `shroomlight`, `lantern`, `soul_lantern`, `lava` (emission + bloom)
  - `*_leaves` (linear green tint + alpha cutout + wind sway)
  - `water` / `water_still` / `water_flow` (semi-transparent + Fresnel sky reflection + animated ripples + sun specular)
  - `car_paint` (`tex_kind = 5`, clearcoat Fresnel sky reflection + sharp sun specular in `gpu_render.py`)

## World & Terrain Authoring Rules

- **Minimum footprint**: Build terrain covering **at least 3–5 chunks (`48×48` to `80×80+` blocks)**, with elevated perimeter hills, trees, foliage, water features, or architectural framing.
- **No exposed void**: Verify every keyframe in `camera_track` so the camera never glimpses empty void past the terrain edge.
- **No fog**: Keep distance fog turned off (`fog_density = 0.0` / `--no-fog`) so the full multi-chunk world remains sharp.

## Camera Conventions (`Camera/`)

- `scene.json` uses three.js coordinates (`+Y` up); `dump_scene.py` and the renderer convert to Z-up `(x, -z, y)`.
- Vertical FOV: **55°** (`fov_y = radians(55)`).
- Track reference: [`Camera/demo_track.json`](../Camera/demo_track.json) and [`Camera/README.md`](../Camera/README.md).

## Animations (`Assets/Movement/`)

- Player animation specs live in `Assets/Movement/player/*.json` (`idle`, `walk`, `punch` are implemented in `Render/fast_engine/dump_scene.py`; `run` is `spec-only`).
- Humanoid mob overrides: `Assets/Movement/humanoid/zombie.json`.
- Mob roster: `Assets/Movement/mobs.json`.

## Time (`Time/`)

Ready-to-use time presets live in [`Time/`](../Time/) (`dawn`, `morning`, `noon`, `afternoon`, `sunset`, `dusk`, `night`, `midnight`). They configure sun/moon angles, light color/energy, sky zenith/horizon, ambient fill, and celestial texture references in `Assets/Sky/`. See [`Time/README.md`](../Time/README.md).

## Shader (`Shader/`)

Ready-to-use Java-style shader presets live in [`Shader/`](../Shader/) (`complementary`, `vanilla_plus`, `bsl_warm`, `night_lantern`). All presets ship with **zero distance fog** (`fog_density: 0.0`). Always select a preset via `"shader"` in `scene.json` or `--shader <name>` rather than writing custom GLSL. See [`Shader/README.md`](../Shader/README.md).
