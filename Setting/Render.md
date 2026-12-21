# Render (`Render/fast_engine/`)

Semua rendering menggunakan **`Render/fast_engine/`** dengan 2 backend yang membaca
**`dump.npz` yang sama**:
- **`gpu_render.py` (GPU T4 / Colab)**: ModernGL OpenGL headless (EGL), **4× MSAA native 1080p**,
  shadow map 3×3 PCF, pantulan cat mobil (`car_paint`), air Fresnel + ombak prosedural,
  kabut, Gaussian bloom, ACES tone mapping, dan encode **`h264_nvenc`**.
- **`fast_render.py` (CPU fallback)**: custom rasterizer numba CPU-only (dipakai jika tidak ada GPU OpenGL).

## 1. Jalur `scene.json` (pure Python, tanpa Blender)

```powershell
# Generate demo 12 detik (opsional)
python Render\build_demo_scene.py   # -> Render/demo_scene.json

# Konversi scene.json -> dump.npz (otomatis cari texture di Assets/Player/Skin & Assets/Block/Texture)
python Render\fast_engine\dump_scene.py --scene Render\demo_scene.json --out dump.npz

# Preview PNG beberapa frame (GPU 4x MSAA atau CPU fallback)
python Render\fast_engine\gpu_render.py --dump dump.npz --time sunset --shader complementary --only 1,150,240 --preview-dir Output\frames --resx 1920 --resy 1080 --msaa 4

# Render full ke MP4 (h264_nvenc di T4, atau auto-fallback libx264)
# --time:   dawn | morning | noon | afternoon | sunset | dusk | night | midnight
# --shader: complementary | vanilla_plus | bsl_warm | night_lantern | none
python Render\fast_engine\gpu_render.py --dump dump.npz --time afternoon --shader complementary --out Output\renders\demo.mp4 --resx 1920 --resy 1080 --fps 60 --msaa 4
```

Untuk CPU-only tanpa OpenGL/GPU, ganti `gpu_render.py` dengan `fast_render.py` (tanpa flag `--msaa`/`--codec`).

## 2. Jalur `scene.py` (script Python Blender)

Blender hanya dipakai **sekali** untuk dump geometry + transform (`extract_dump.py`, tanpa render), lalu `gpu_render.py` (atau `fast_render.py`) merender semua frame. Panduan lengkap Colab + format `dump.npz` ada di [`Render/fast_engine/README_COLAB.md`](../Render/fast_engine/README_COLAB.md).

## Gotcha Render (jangan diulang)

- **Argumen Blender setelah `--` tidak terbaca argparse**: `extract_dump.py` mem-parsing `sys.argv` setelah `--` secara manual.
- **FOV kamera**: wajib `angle_y = radians(55)` (vertical FOV).
- **Texture daun/grass vanilla itu grayscale**: wajib tint multiply di linear space (daun `(0.16, 0.8, 0.05)`, grass `(0.25, 0.5, 0.12)`) + alpha cutout (`tex_alpha_mode = 1`).
- **Tint socket MixRGB di Blender**: ambil socket yang **tidak ter-link** (`Color2` legacy / `B` di node Mix baru), jangan pakai index tetap.
- **UV skin**: di format `64x64`, top arm kanan = `[44, 16, 4, 4]`, top arm kiri = `[36, 48, 4, 4]`, top torso = `[20, 16, 8, 4]` (region `[40,16]` & `[32,48]` itu transparan/hitam).
