# Assets — Indeks (mulai dari sini)

> **Buat AI/agent: baca file ini + `index.json` dulu. Jangan scan
> rekursif seluruh `Assets/`** — isinya ribuan file texture/model.
> Cari cuma subfolder/kategori yang dibutuhkan tugas saat ini
> (misal texture oak → `Block/Texture/Oak/`), baru baca isinya.

## Cara pakai indeks ini

1. **Tau ada apa aja** → tabel jumlah di bawah / `index.json`
   (bukan list file satu-satu).
2. **Cari texture spesifik**:
   - Block (terraform/bangunan) → `Block/Texture/<Category>/`
   - Item (yang dipegang/dipakai player) → `Item/<Category>/`
   - Mob → `Mob/Texture/<MobName>/` (roster: `Movement/mobs.json`)
   - Player → `Player/Skin/*.png`
3. **Model**: `Block/Model/`, `Mob/Model/`, `Player/Model/`.
4. **Gerakan** → `Movement/player/*.json`, `Movement/humanoid/*.json`.

Detail lengkap + lisensi ada di [`Setting/Assets.md`](../Setting/Assets.md) dan [`LICENSE-MOJANG.md`](../LICENSE-MOJANG.md).

## Jumlah file per lokasi (generate otomatis)

Jangan edit tabel ini manual — regenerasi pakai
`python Setting/tools/build_asset_index.py`.

<!-- GENERATED:COUNTS_START -->

| Lokasi | PNG | JSON | Lainnya |
|---|---:|---:|---:|
| Block/Texture/Acacia | 13 | 0 | 0 |
| Block/Texture/Amethyst | 7 | 0 | 0 |
| Block/Texture/Bamboo | 21 | 0 | 0 |
| Block/Texture/Bed | 116 | 0 | 0 |
| Block/Texture/Bee | 9 | 0 | 0 |
| Block/Texture/Birch | 13 | 0 | 0 |
| Block/Texture/Brick | 1 | 0 | 0 |
| Block/Texture/Cake | 4 | 0 | 0 |
| Block/Texture/Candle | 34 | 0 | 0 |
| Block/Texture/Carpet | 3 | 0 | 0 |
| Block/Texture/Cherry | 13 | 0 | 0 |
| Block/Texture/CommandBlock | 12 | 0 | 0 |
| Block/Texture/Concrete | 32 | 0 | 0 |
| Block/Texture/Copper | 57 | 0 | 0 |
| Block/Texture/Coral | 30 | 0 | 0 |
| Block/Texture/Crimson | 16 | 0 | 0 |
| Block/Texture/DarkOak | 13 | 0 | 0 |
| Block/Texture/DebugOverlay | 27 | 0 | 0 |
| Block/Texture/Deepslate | 12 | 0 | 0 |
| Block/Texture/DriedGhast | 28 | 0 | 0 |
| Block/Texture/Earth | 32 | 0 | 0 |
| Block/Texture/End | 15 | 0 | 0 |
| Block/Texture/Fire | 2 | 0 | 0 |
| Block/Texture/Fluids | 5 | 0 | 0 |
| Block/Texture/Froglight | 6 | 0 | 0 |
| Block/Texture/Functional | 120 | 0 | 0 |
| Block/Texture/Furnace | 13 | 0 | 0 |
| Block/Texture/Glass | 35 | 0 | 0 |
| Block/Texture/Honey | 4 | 0 | 0 |
| Block/Texture/IceSnow | 9 | 0 | 0 |
| Block/Texture/Iron | 5 | 0 | 0 |
| Block/Texture/Jungle | 13 | 0 | 0 |
| Block/Texture/Lantern | 2 | 0 | 0 |
| Block/Texture/LightningRod | 5 | 0 | 0 |
| Block/Texture/Mangrove | 18 | 0 | 0 |
| Block/Texture/Nether | 42 | 0 | 0 |
| Block/Texture/Oak | 13 | 0 | 0 |
| Block/Texture/Ore | 30 | 0 | 0 |
| Block/Texture/PaleOak | 19 | 0 | 0 |
| Block/Texture/Plants | 179 | 0 | 0 |
| Block/Texture/Poplar | 15 | 0 | 0 |
| Block/Texture/Prismarine | 4 | 0 | 0 |
| Block/Texture/Quartz | 8 | 0 | 0 |
| Block/Texture/Rail | 8 | 0 | 0 |
| Block/Texture/Redstone | 17 | 0 | 0 |
| Block/Texture/Sculk | 19 | 0 | 0 |
| Block/Texture/Shulker | 17 | 0 | 0 |
| Block/Texture/Spruce | 13 | 0 | 0 |
| Block/Texture/Stone | 77 | 0 | 0 |
| Block/Texture/Terracotta | 33 | 0 | 0 |
| Block/Texture/Trial | 28 | 0 | 0 |
| Block/Texture/Warped | 17 | 0 | 0 |
| Block/Texture/Wool | 16 | 0 | 0 |
| Block/Model | 0 | 4171 | 0 |
| Item/Armor | 49 | 0 | 0 |
| Item/Books | 6 | 0 | 0 |
| Item/Buckets | 12 | 0 | 0 |
| Item/Bundles | 51 | 0 | 0 |
| Item/Decorations | 122 | 0 | 0 |
| Item/Dyes | 16 | 0 | 0 |
| Item/Fireworks | 3 | 0 | 0 |
| Item/Food | 43 | 0 | 0 |
| Item/Maps | 18 | 0 | 0 |
| Item/Materials | 61 | 0 | 0 |
| Item/Misc | 23 | 0 | 0 |
| Item/MusicDiscs | 23 | 0 | 0 |
| Item/Potions | 8 | 0 | 0 |
| Item/PotterySherds | 23 | 0 | 0 |
| Item/SmithingTemplates | 29 | 0 | 0 |
| Item/SpawnEggs | 91 | 0 | 0 |
| Item/Tools | 185 | 0 | 0 |
| Item/Trims | 40 | 0 | 0 |
| Item/Vehicles | 28 | 0 | 0 |
| Item/Weapons | 40 | 0 | 0 |
| Mob/Texture (detail: Movement/mobs.json) | 725 | 0 | 0 |
| Mob/Model | 0 | 6 | 0 |
| Particle/Colormap | 3 | 0 | 0 |
| Particle/Effects | 300 | 0 | 0 |
| Particle/Painting | 52 | 0 | 0 |
| Sky/Environment | 5 | 0 | 0 |
| Sky/Moon | 8 | 0 | 0 |
| Sky/Sun | 1 | 0 | 0 |
| Player/Skin | 18 | 0 | 0 |
| Player/Model | 0 | 2 | 0 |
| Font | 5 | 7 | 2 |
| Movement | 0 | 7 | 1 |
| **Total** | **3288** | **4193** | **3** |

<!-- GENERATED:COUNTS_END -->

## Peta folder (statis)

```
Block/Texture/<Category>/   texture block vanilla (Oak/, Stone/, Earth/, ...)
Block/Model/*.json          geo JSON block (+ blockstates/)
Font/                       font vanilla (.png + .json) + PressStart2P-Regular.ttf
Item/<Category>/            texture item yang dipegang/dipakai player
Mob/Texture/<MobName>/      texture entity/mob
Mob/Model/*.json            geo JSON mob buatan studio
Particle/                   Effects/, Colormap/, Painting/
Sky/                        Sun/sun.png, Moon/*.png (8 fase), Environment/ (clouds, end_sky, rain, snow)
Player/Skin/*.png           18 skin default (steve.png, alex.png, ...)
Player/Model/*.json         geo JSON player (player_steve.json, player_alex.json)
Movement/                   movements.json + player/ + humanoid/ + mobs.json
```

## Regenerasi

```powershell
powershell -ExecutionPolicy Bypass -File Setting\tools\extract_vanilla.ps1
```
