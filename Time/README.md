# Time Presets

Ready-to-use **time-of-day lighting & celestial configurations** (`Time/*.json`).
Select a preset via `"time"` in `scene.json` or `--time <name>` in `gpu_render.py` —
freely combinable with any preset in [`Shader/`](../Shader/).

## Available Presets (`Time/*.json`)

| Preset | Clock / MC Tick | Mood |
|---|---|---|
| `dawn` | 06:00 (`0`) | Sunrise / dawn, low warm sun, cool pink-blue sky |
| `morning` | 07:30 (`1500`) | Bright morning, soft warm sunlight, long diagonal shadows |
| `noon` | 12:00 (`6000`) | High noon, bright overhead sunlight, vivid blue sky |
| `afternoon` | 15:30 (`9500`) | Clear golden afternoon, crisp warm diagonal light & dramatic shadows |
| `sunset` | 18:00 (`12000`) | Golden hour sunset near the western horizon |
| `dusk` | 19:00 (`13000`) | Blue hour twilight, deep purple-blue sky |
| `night` | 21:00 (`15000`) | Moonlit night, cool blue moonlight |
| `midnight` | 00:00 (`18000`) | Midnight, high moon, dark contrast highlighting glowstone & lanterns |

## Usage

1. **In `scene.json`** (read by `dump_scene.py`):
   ```json
   {
     "format": "studio-scene",
     "version": 2,
     "time": "sunset",
     "shader": "complementary"
   }
   ```
2. **Via `gpu_render.py` CLI** (override anytime at render time):
   ```bash
   python3 gpu_render.py --dump dump.npz --time sunset --shader complementary --no-fog --resx 1920 --resy 1080 --fps 60 --msaa 4 --out sunset.mp4
   ```

## Connection to `Assets/Sky/`

Each `Time/*.json` preset stores a `celestial.texture` reference pointing to the
matching vanilla texture in [`Assets/Sky/`](../Assets/Sky/) (`Assets/Sky/Sun/sun.png`
for daytime, `Assets/Sky/Moon/*.png` for nighttime phases).
