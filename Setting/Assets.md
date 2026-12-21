# Assets — Structure, Rules, and Licensing

Start with [`Assets/INDEX.md`](../Assets/INDEX.md) and `Assets/index.json`.
Never recursively scan the entire `Assets/` directory.

## Directory Layout

```text
Assets/
  Block/
    Texture/<CategoryName>/*.png   3D block textures for terrain & buildings (Oak, Stone, Earth, ...)
    Model/*.json                   Block model JSONs (+ blockstates/)
  Font/                            Glyph atlases (.png), PressStart2P (.ttf), font JSONs
  Item/<CategoryName>/*.png        2D item sprites held/worn/carried by players (Armor, Weapons, Tools, Food, ...)
  Mob/
    Texture/<CategoryName>/*.png   Mob/entity textures (Zombie, Creeper, Skeleton, ...)
    Model/*.json                   Studio-authored mob geometry JSONs
  Particle/                        Effects/, Colormap/, Painting/
  Sky/
    Sun/sun.png                    Vanilla sun texture
    Moon/*.png                     8 vanilla moon phases (full_moon, crescent, etc.)
    Environment/*.png              clouds, end_sky, end_flash, rain, snow
  Player/
    Skin/*.png                     18 default player skins (steve.png = wide, alex.png = slim, etc.)
    Model/*.json                   Studio-authored player geometry JSONs (player_steve.json, player_alex.json)
  Movement/                        Animation JSONs (player/, humanoid/, movements.json, mobs.json)
```

## `Item` vs `Block` Distinction (CRITICAL)

Never mix up or duplicate categories between `Item` and `Block`:
- **`Assets/Block/Texture/<CategoryName>/`**: 3D surface textures for **terrain, soil, water, stone, trees, and buildings** (`Earth/`, `Stone/`, `Oak/`, `Ore/`, `Glass/`, etc.).
- **`Assets/Item/<CategoryName>/`**: 2D sprites for objects **held, equipped, consumed, or carried in inventory** (`Armor/`, `Weapons/`, `Tools/`, `Food/`, `Potions/`, `Materials/`, `Dyes/`, `Books/`, `Buckets/`, `Bundles/`, `Maps/`, `MusicDiscs/`, `SpawnEggs/`, `Fireworks/`, `PotterySherds/`, `SmithingTemplates/`, `Trims/`, `Vehicles/`, `Decorations/`, `Misc/`).

## Regeneration & Maintenance

Requires a local Minecraft Java Edition installation (`%APPDATA%\.minecraft\versions\`):

```powershell
powershell -ExecutionPolicy Bypass -File Setting\tools\extract_vanilla.ps1
```

This script automatically:
1. Extracts all vanilla textures, models, fonts, particles, and sky assets into `Assets/` (without any `/minecraft` subfolder).
2. Runs `Setting/tools/sort_textures.py` to separate `Block/Texture` vs `Item` cleanly.
3. Runs `Setting/tools/build_asset_index.py` to refresh `Assets/index.json` and `Assets/INDEX.md`.

## Licensing

- **No substituted placeholder textures**: All textures and skins are genuine vanilla assets extracted from the owner's Minecraft jar (private repository, owner consumption only).
- **Mojang / Microsoft copyright** (`Block/`, `Item/`, `Mob/Texture/`, `Player/Skin/`, `Particle/`, `Sky/`, `Font/*.png|*.json`): See [`LICENSE-MOJANG.md`](../LICENSE-MOJANG.md). Never make this repository public while vanilla assets remain tracked inside it.
- **Press Start 2P** (`Assets/Font/PressStart2P-Regular.ttf`): SIL Open Font License 1.1 (`Assets/Font/OFL.txt`).
- **Original repository assets**: `Mob/Model/*.json`, `Player/Model/*.json`, and `Movement/*.json`.
