# Shader Presets

Ready-to-use **Java-style Minecraft shader presets** for `Render/fast_engine/gpu_render.py`.
AI agents must use these presets via `"shader"` in `scene.json` or `--shader <name>`
on the CLI — do not invent custom shaders from scratch.

All presets ship with **zero distance fog (`fog_density: 0.0`)** so 3–5+ chunk
landscapes stay crisp and completely visible from foreground to horizon.

## Available Presets (`Shader/*.json`)

| Preset | Style & Mood |
|---|---|
| `complementary` | **Recommended default**: vibrant Complementary Java aesthetic — crisp sunlight, cool sky-tinted shadows, clear reflective water with ripples, waving leaves/plants, soft emissive bloom, zero fog |
| `vanilla_plus` | Refined vanilla look: smooth sky gradient, balanced daylight, gentle foliage sway, clean reflective water, natural ACES tone mapping, zero fog |
| `bsl_warm` | Golden hour BSL mood: warm amber sunlight, dreamy bloom, gentle wind sway, clear turquoise water reflections, zero fog |
| `night_lantern` | Night & twilight look: deep night sky, cool moonlight, strong warm bloom on glowstone/lanterns, crisp horizon visibility, zero fog |

## Shader Effects Included

1. **Procedural Sky & Sun Glow** (`sky`): zenith-to-horizon gradient + solar halo aligned to sun direction.
2. **Dynamic Lighting & Shadow Tint** (`lighting`): warm sun tint, cool shadow tint, sky hemisphere fill, and emissive boost (`glowstone`, `sea_lantern`, `lantern`, `lava`).
3. **Waving Foliage & Water** (`wind`): subtle vertex motion for `*_leaves`, grass/plants, and water surfaces.
4. **Aesthetic Water** (`water`): semi-transparent water (`water`, `water_still`, `water_flow`) with procedural ripples, Fresnel sky reflection, and sun specular sparkles.
5. **Car Paint Reflections** (`car_paint`): clearcoat Fresnel sky reflection + sharp sun specular highlights for vehicles (`TEX_CAR_PAINT`).
6. **Clean Distance Visibility** (`atmosphere`): `fog_density` is `0.0` across all presets (and enforced via `--no-fog`).
7. **Post-Processing** (`post`): 9-tap Gaussian bloom, ACES filmic tone mapping, color saturation/contrast grading, and subtle vignette.

## Usage

1. **In `scene.json`** (embedded automatically into `dump.npz`):
   ```json
   {
     "format": "studio-scene",
     "version": 2,
     "shader": "complementary"
   }
   ```
2. **Via `gpu_render.py` CLI** (with explicit `--no-fog` lock):
   ```bash
   python3 gpu_render.py --dump dump.npz --shader complementary --no-fog --resx 1920 --resy 1080 --fps 60 --msaa 4 --out video.mp4
   ```
   To disable shaders entirely (raw flat mode): `--shader none`.
