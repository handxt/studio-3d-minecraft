# Setting — Daftar Pustaka Studio 3D Minecraft

Pusat dokumentasi dan aturan kerja proyek **Studio 3D Minecraft** untuk
AI dan developer. Mulai baca dari folder ini sebelum mengubah scene,
aset, atau pipeline render.

## Daftar dokumen (`Setting/`)

| File | Isi |
|---|---|
| [`Setting/README.md`](README.md) | Peta repo, aturan baca hemat konteks, alur kerja & SOP AI |
| [`Setting/Assets.md`](Assets.md) | Struktur `Assets/`, beda `Item` vs `Block`, regenerasi & lisensi |
| [`Setting/Scene.md`](Scene.md) | Format `scene.json` v1/v2, konvensi kamera, gerakan, shader |
| [`Setting/Render.md`](Render.md) | Pipeline `Render/fast_engine/` (`dump_scene`, `extract_dump`, `fast_render`) & gotcha |

## Peta repo

```
/Setting/             pusat dokumentasi (.md) + tools maintenance (tools/)
/Assets/              library aset vanilla + model/skin/gerakan (indeks di Assets/INDEX.md)
  Block/Texture/      texture block (terraform/bangunan) per kategori
  Block/Model/        model & blockstates JSON
  Font/               .png glyph, .ttf, .json definisi font
  Item/               texture item (dipegang/dipakai player) per kategori
  Mob/Texture/        texture mob/entity per kategori
  Mob/Model/          geo JSON mob buatan studio
  Particle/           Effects/, Colormap/, Painting/
  Sky/                Sun/, Moon/ (8 fase), Environment/ (clouds, end_sky, rain, snow)
  Player/Skin/        18 skin player (steve.png, alex.png, dkk)
  Player/Model/       geo JSON player (player_steve.json, player_alex.json)
  Movement/           definisi animasi (player/, humanoid/, mobs.json)
/Camera/              preset & konvensi kamera (demo_track.json)
/Shader/              preset shader Java-style (complementary, vanilla_plus, bsl_warm, night_lantern)
/Time/                preset waktu siang/sore/senja/malam (dawn, morning, noon, afternoon, sunset, dusk, night, midnight)
/Render/              build_demo_scene.py + fast_engine/ (dump_scene, extract_dump, fast_render)
/Output/              hasil render MP4, frame PNG, scene export (gitignored)
```

## Baca repo hemat konteks (WAJIB)

`Assets/` berisi ribuan file. **Jangan scan/list rekursif seluruh
repo atau `Assets/`** — itu memboroskan token. Urutan bacanya:

1. Baca [`Assets/INDEX.md`](../Assets/INDEX.md) + `Assets/index.json`
   untuk melihat jumlah per kategori/subfolder.
2. Drill-down **hanya** ke subfolder yang dibutuhkan tugas saat ini
   (misal texture oak → `Assets/Block/Texture/Oak/`).
3. Roster mob: `Assets/Movement/mobs.json`.
   Gerakan: `Assets/Movement/player/*.json`.
   Model player/mob: `Assets/Player/Model/*.json`, `Assets/Mob/Model/*.json`.

## SOP bikin video baru (alur AI)

1. **Author scene**: tulis `scene.json` v2 sesuai [`Setting/Scene.md`](Scene.md)
   (atau pakai demo: `python Render/build_demo_scene.py` → `Render/demo_scene.json`).
   Simpan scene sumber proyek di `Output/exports/`.
2. **Dump ke `dump.npz`**:
   - Dari `scene.json`: `python Render/fast_engine/dump_scene.py --scene <scene.json> --out dump.npz`
   - Dari `scene.py` (Blender script): `blender -b --python Render/fast_engine/extract_dump.py -- --scene scene.py --out dump.npz`
3. **Preview visual dulu** (wajib cek PNG sebelum render full):
   `python Render/fast_engine/gpu_render.py --dump dump.npz --time afternoon --shader complementary --only 1,150,240 --preview-dir Output/frames --resx 1920 --resy 1080`
4. **Render full ke MP4**:
   - **GPU T4 / Colab (4× MSAA + `h264_nvenc`)**: `python Render/fast_engine/gpu_render.py --dump dump.npz --time afternoon --shader complementary --out Output/renders/<nama>.mp4 --resx 1920 --resy 1080 --fps 60`
   - **CPU fallback**: ganti `gpu_render.py` dengan `fast_render.py`.
5. **Simpan hasil**: MP4 final di `Output/renders/`, frame PNG di `Output/frames/`.
