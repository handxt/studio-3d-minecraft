# Fast engine (`gpu_render.py`) — GPU ModernGL + NVENC

Engine render utama Studio 3D Minecraft berbasis **ModernGL OpenGL headless (EGL)** di GPU (Colab Tesla T4):
- **4× MSAA native 1080p** (`RGBA16F` multisample renderbuffer + hardware resolve) — tepi halus tanpa render 4K/SSAA.
- **Shadow map (`2048×2048` + 3×3 PCF)**: bagian statis di-bake sekali, objek dinamis dirender per frame via `copy_framebuffer`.
- **Shader GLSL lengkap**: procedural sky gradient + sun glow, waving foliage/water di vertex shader, clearcoat reflection & specular cat mobil (`car_paint`), air Fresnel + ombak prosedural (depth pre-pass agar kolam bebas garis internal), atmospheric distance fog, 9-tap separable Gaussian bloom, dan ACES filmic tone mapping.
- **Hardware encode**: pipe raw RGB24 langsung ke `ffmpeg -c:v h264_nvenc` (auto-fallback `libx264` jika NVENC tidak ada).

## Cara dump ke `dump.npz`

- **Untuk `scene.json` (format studio-scene v1/v2)**: pakai `dump_scene.py` (pure Python + numpy + Pillow, tanpa Blender sama sekali).
- **Untuk `scene.py` (script Python Blender)**: Blender hanya dipakai sekali jalan untuk nge-dump geometry + transform lewat `extract_dump.py` (tanpa rendering).

## Cara pakai (Colab GPU T4)

```text
!pip install -q moderngl numpy pillow

# 1a) Dump dari scene.json (tanpa Blender)
!python3 dump_scene.py --scene scene.json --out dump.npz
# atau 1b) Dump dari scene.py Blender
!./blender-4.2.0-linux-x64/blender -b --python extract_dump.py -- --scene scene.py --out dump.npz

# 2) Preview beberapa frame PNG (1080p, 4x MSAA)
!python3 gpu_render.py --dump dump.npz --time afternoon --shader complementary --only 30,1230 --preview-dir prev --resx 1920 --resy 1080 --msaa 4

# 3) Full render 1080p60 langsung ke MP4 lewat h264_nvenc
!python3 gpu_render.py --dump dump.npz --time afternoon --shader complementary --resx 1920 --resy 1080 --fps 60 --msaa 4 --codec auto --out video_only.mp4
```

## Format dump (`dump.npz`)

Semua data numerik (tanpa pickle):

| Key | Isi |
|---|---|
| `verts`, `tris`, `tri_uv`, `tri_mat`, `tri_obj`, `obj_range` | static geometry gabungan semua mesh object |
| `tex_0..tex_{n-1}`, `tex_count`, `tex_alpha_mode` (0 opaque / 1 cutout / 2 blend), `tex_kind` (0 normal / 1 leaves / 2 plant / 3 water / 4 glass / 5 car_paint), `tex_emission` | texture per material slot: RGB **linear** (sRGB udah di-decode), tint udah di-bake |
| `obj_mats` (F,O,4,4), `cam_mats` (F,4,4) | world matrix per object & kamera per frame |
| `sky`, `amb`, `sun_energy`, `fill_energy` | lighting per frame |
| `sun_dir`, `fill_dir` (arah **ke** lampu), `sun_color`, `fill_color` | arah & warna lampu |
| `black_frames`, `frame_start`, `fps`, `fov_y` | flag kartu hitam, frame awal, fps, vertical FOV (`radians(55)`) |
| `shader_name`, `time_name` | opsional default preset `Shader/` dan `Time/` |

## Gotcha penting

- **Argumen Blender setelah `--` tidak kebaca argparse** — `extract_dump.py` parsing `sys.argv` setelah `--` manual.
- **Texture daun/grass vanilla grayscale** — wajib tint multiply di linear space dan alpha cutout (`tex_alpha_mode = 1`).
- **Tint socket MixRGB di Blender** — ambil socket yang links-nya kosong (`Color2` legacy / `B` di node Mix baru), jangan pakai index tetap.
