# Render (`Render/fast_engine/`)

Semua rendering menggunakan **fast_engine** (custom rasterizer numba CPU +
shadow map cache + PCF 3×3 + mip per-pixel). Renderer Cycles lama sudah
dihapus total dari repo.

## 1. Jalur `scene.json` (pure Python, tanpa Blender)

```powershell
# Generate demo 12 detik (opsional)
python Render\build_demo_scene.py   # -> Render/demo_scene.json

# Konversi scene.json -> dump.npz (otomatis cari texture di Assets/Player/Skin & Assets/Block/Texture)
python Render\fast_engine\dump_scene.py --scene Render\demo_scene.json --out dump.npz

# Preview PNG beberapa frame (kombinasi preset Time + Shader)
python Render\fast_engine\fast_render.py --dump dump.npz --time sunset --shader complementary --only 1,150,240 --preview-dir Output\frames --resx 1280 --resy 720

# Render full ke MP4
# --time:   dawn | morning | noon | afternoon | sunset | dusk | night | midnight
# --shader: complementary | vanilla_plus | bsl_warm | night_lantern | none
python Render\fast_engine\fast_render.py --dump dump.npz --time afternoon --shader complementary --out Output\renders\demo.mp4 --resx 1280 --resy 720 --fps 24
```

## 2. Jalur `scene.py` (script Python Blender)

Blender hanya dipakai **sekali** untuk dump geometry + transform (`extract_dump.py`, tanpa render), lalu `fast_render.py` merender semua frame. Panduan lengkap Colab + format `dump.npz` + benchmark ada di [`Render/fast_engine/README_COLAB.md`](../Render/fast_engine/README_COLAB.md).

## Gotcha Render (jangan diulang)

- **Argumen Blender setelah `--` tidak terbaca argparse**: `extract_dump.py` mem-parsing `sys.argv` setelah `--` secara manual.
- **FOV kamera**: wajib `angle_y = radians(55)` (vertical FOV).
- **Texture daun/grass vanilla itu grayscale**: wajib tint multiply di linear space (daun `(0.16, 0.8, 0.05)`, grass `(0.25, 0.5, 0.12)`) + alpha cutout (`tex_alpha_mode = 1`).
- **Tint socket MixRGB di Blender**: ambil socket yang **tidak ter-link** (`Color2` legacy / `B` di node Mix baru), jangan pakai index tetap.
- **UV skin**: di format `64x64`, top arm kanan = `[44, 16, 4, 4]`, top arm kiri = `[36, 48, 4, 4]`, top torso = `[20, 16, 8, 4]` (region `[40,16]` & `[32,48]` itu transparan/hitam).
- **Master `ultrafast --crf 12`**: file besar (~800MB untuk 55 dtk 1080p60). Untuk distribusi re-encode pakai `veryfast --crf 17` (~150MB).
