# Assets — Struktur, Aturan, dan Lisensi

Mulai dari [`Assets/INDEX.md`](../Assets/INDEX.md) / `Assets/index.json`.
Jangan scan rekursif seluruh `Assets/`.

## Struktur folder

```
Assets/
  Block/
    Texture/<CategoryName>/*.png   texture block buat terraform & bangunan (Oak, Stone, Earth, ...)
    Model/*.json                   model block JSON (+ blockstates/)
  Font/                            .png glyph atlas, .ttf (PressStart2P), .json definisi font
  Item/<CategoryName>/*.png        texture item 2D yang dipegang/dipakai player (Armor, Weapons, Tools, Food, ...)
  Mob/
    Texture/<CategoryName>/*.png   texture mob/entity (Zombie, Creeper, Skeleton, ...)
    Model/*.json                   geo JSON mob buatan studio
  Particle/                        Effects/, Colormap/, Painting/
  Sky/
    Sun/sun.png                    tekstur matahari vanilla
    Moon/*.png                     8 fase bulan vanilla (full_moon, crescent, dll)
    Environment/*.png              clouds, end_sky, end_flash, rain, snow
  Player/
    Skin/*.png                     18 skin default (steve.png = wide, alex.png = slim, dst)
    Model/*.json                   geo JSON player (player_steve.json, player_alex.json)
  Movement/                        definisi animasi (player/, humanoid/, movements.json, mobs.json)
```

## Bedain `Item` vs `Block` (PENTING)

Jangan sampai ketukar atau dobel kategori antara `Item` dan `Block`:
- **`Assets/Block/Texture/<CategoryName>/`**: material 3D untuk **terraform, tanah, pohon, bangunan** (`Earth/`, `Stone/`, `Oak/`, `Ore/`, `Glass/`, dll).
- **`Assets/Item/<CategoryName>/`**: sprite 2D untuk barang yang **dipegang, dipakai, atau ada di inventory player** (`Armor/`, `Weapons/`, `Tools/`, `Food/`, `Potions/`, `Materials/`, `Dyes/`, `Books/`, `Buckets/`, `Bundles/`, `Maps/`, `MusicDiscs/`, `SpawnEggs/`, `Fireworks/`, `PotterySherds/`, `SmithingTemplates/`, `Trims/`, `Vehicles/`, `Decorations/`, `Misc/`).

## Regenerasi & Maintenance

Butuh Minecraft Java Edition terinstall (`%APPDATA%\.minecraft\versions\`):

```powershell
powershell -ExecutionPolicy Bypass -File Setting\tools\extract_vanilla.ps1
```

Script di atas otomatis:
1. Extract semua texture/model/font/particle vanilla ke `Assets/` (tanpa subfolder `/Minecraft`).
2. Menjalankan `Setting/tools/sort_textures.py` (memisahkan klasifikasi `Block/Texture` vs `Item`).
3. Menjalankan `Setting/tools/build_asset_index.py` (memperbarui `Assets/index.json` & `Assets/INDEX.md`).

## Lisensi

- **Tidak ada asset substitusi**: semua texture/skin murni vanilla dari jar Minecraft pemilik (repo privat ini, konsumsi pemilik).
- **Vanilla Minecraft** (`Block/`, `Item/`, `Mob/Texture/`, `Player/Skin/`, `Particle/`, `Sky/`, `Font/*.png|*.json`): copyright Mojang/Microsoft — lihat [`LICENSE-MOJANG.md`](../LICENSE-MOJANG.md). Jangan ubah repo ini menjadi publik selama asset vanilla masih ada di dalamnya.
- **Press Start 2P** (`Assets/Font/PressStart2P-Regular.ttf`): SIL Open Font License 1.1 (`Assets/Font/OFL.txt`).
- **Karya repo ini**: `Mob/Model/*.json`, `Player/Model/*.json`, `Movement/*.json`.
