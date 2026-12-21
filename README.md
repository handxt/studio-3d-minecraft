# Studio 3D Minecraft

Studio buat bikin **video animasi gaya Minecraft**: atur scene
(karakter, gerakan, kamera) lewat `scene.json` (atau script Blender
`scene.py`), lalu render cepat pakai `Render/fast_engine/` sampai jadi MP4.

> **Untuk AI / Agent: mulai baca dari [`Setting/README.md`](Setting/README.md)**
> (daftar pustaka pusat) dan [`Assets/INDEX.md`](Assets/INDEX.md) sebelum
> menyentuh kode atau folder `Assets/`.

## Quick start

```powershell
# 1. Generate demo scene 12 detik (opsional)
python Render\build_demo_scene.py

# 2. Dump scene.json -> dump.npz (tanpa Blender)
python Render\fast_engine\dump_scene.py --scene Render\demo_scene.json --out dump.npz

# 3. Preview frame PNG (GPU 4x MSAA atau CPU fallback fast_render.py)
python Render\fast_engine\gpu_render.py --dump dump.npz --time afternoon --shader complementary --only 1,150,240 --preview-dir Output\frames --resx 1920 --resy 1080 --msaa 4

# 4. Render full MP4 (h264_nvenc di GPU T4, fallback libx264 / fast_render.py)
python Render\fast_engine\gpu_render.py --dump dump.npz --time afternoon --shader complementary --out Output\renders\demo.mp4 --resx 1920 --resy 1080 --fps 60 --msaa 4
```

## Struktur

```
/Setting/               daftar pustaka (.md) + tools maintenance (tools/)
/Assets/                library aset (Block/, Font/, Item/, Mob/, Particle/, Sky/, Player/, Movement/)
/Camera/                preset & konvensi kamera (demo_track.json)
/Shader/                preset shader Java-style (complementary, bsl_warm, vanilla_plus, night_lantern)
/Time/                  preset waktu siang/sore/senja/malam (dawn, morning, noon, afternoon, sunset, dusk, night, midnight)
/Render/                build_demo_scene.py + fast_engine/ (dump_scene, extract_dump, gpu_render, fast_render)
/Output/                hasil render MP4, frame PNG, dan export scene.json (gitignored)
```

## Lisensi aset (penting)

- **Semua texture/skin murni vanilla dari jar Minecraft pemilik** (repo privat ini, konsumsi pemilik) — lihat [`LICENSE-MOJANG.md`](LICENSE-MOJANG.md).
- Regenerasi lokal dari jar Minecraft: `powershell -ExecutionPolicy Bypass -File Setting\tools\extract_vanilla.ps1`.
