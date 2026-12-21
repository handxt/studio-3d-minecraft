# Fast engine (GPU ModernGL + CPU numba) — engine render utama

Ada dua backend yang membaca **file `dump.npz` yang sama persis**:
1. **`gpu_render.py` (UTAMA untuk GPU T4 Colab)**: ModernGL OpenGL headless (EGL),
   **4× MSAA native 1080p** (tepi halus tanpa render 4K/SSAA), shadow map 3×3 PCF,
   waving foliage/water di vertex shader, pantulan cat mobil (`car_paint`), air Fresnel
   + ombak prosedural, atmospheric fog, Gaussian bloom, ACES tone mapping, lalu encode
   langsung lewat **`h264_nvenc`**.
2. **`fast_render.py` (Fallback CPU)**: custom rasterizer numba CPU-only (dipakai kalau
   tidak ada GPU / context OpenGL).

## Cara dump ke `dump.npz`
- **Untuk `scene.json` (format studio-scene v1/v2)**: pakai `dump_scene.py`
  (pure Python + numpy + Pillow, tanpa Blender sama sekali).
- **Untuk `scene.py` (script Python Blender gaya `studio_render_pkg`)**:
  Blender hanya dipakai sekali jalan buat nge-dump geometry + transform
  lewat `extract_dump.py` (tanpa rendering).

## Kenapa ini jauh lebih cepat (ada buktinya)

| Jalur | Waktu/frame @1080p | 3308 frame |
|---|---|---|
| Cycles samples 32, denoise CPU OIDN | ±48 s | ±44 jam (jangan) |
| Cycles samples 32, denoise OFF (`--denoise 0`) | 3.5 s | ±3.2 jam |
| Cycles samples 16 + denoise OPTIX | **gagal**: `Failed to create OptiX denoiser` di container Colab | — |
| EEVEE headless Colab (`xvfb-run`) | hang >5 menit di init OpenGL, 0 frame | jangan dicoba lagi |
| **Fast engine ini** (quality final: 1/π + PCF + mip per-pixel) | **0.40–0.48 s** (2 thread lokal) | **±25–30 mnt** di Colab 2-core |

Mesin lokal PC penulis cuma Intel UHD — render lokal bukan opsi.
GPU rasterizer (moderngl EGL/Vulkan + NVENC di T4) adalah kandidat
berikutnya kalau konteks headless-nya terbukti jalan (§Troubleshooting).

## Cara pakai (Colab — GPU T4 dengan `gpu_render.py`)

```text
!pip install -q moderngl numpy pillow

# 1a) Dump dari scene.json (tanpa Blender)
!python3 dump_scene.py --scene scene.json --out dump.npz
# atau 1b) Dump dari scene.py Blender
!./blender-4.2.0-linux-x64/blender -b --python extract_dump.py -- --scene scene.py --out dump.npz

# 2) Preview beberapa frame PNG (1080p, 4x MSAA)
!python3 gpu_render.py --dump dump.npz --shader complementary --only 30,1230 --preview-dir prev --resx 1920 --resy 1080 --msaa 4

# 3) Full render 1080p60 langsung ke MP4 lewat h264_nvenc
!python3 gpu_render.py --dump dump.npz --shader complementary --resx 1920 --resy 1080 --fps 60 --msaa 4 --codec auto --out video_only.mp4

# (Fallback CPU-only jika tanpa GPU): ganti gpu_render.py -> fast_render.py
```

Sedang jalan? Baca pace dari log engine: tiap 100 frame dia ngeprint
`(detik/frame)` + `eta`. Abaikan 100 frame pertama (compile kernel numba
±10 dtk). Selesai pas `DONE 3308 frames`.

Preview juga bisa per range dump: `extract_dump.py --start-frame N --end-frame M`
+ `fast_render.py --only <frame>`. Lokal (PC Windows, Blender terinstall)
tinggal ganti path blender-nya — script yang sama jalan di Blender 4.2
maupun 5.x (sudah dites produksi di 5.2 lokal).

## Ukuran file: master vs distribusi (jangan ketuker)

- Render pakai `--preset ultrafast --crf 12` = master near-lossless,
  tapi 55 detik 1080p60 bisa **±800MB** (±125 Mbps). Itu memang master,
  bukan file buat di-upload enteng-enteng.
- Kecilin buat distribusi/share: re-encode **veryfast crf 17** →
  ±150MB, visual sama buat konten flat. Preset `medium` di 2-core
  Colab ke-throttle (6 menit file baru 117MB padahal progress keliatannya
  macet — itu bug tampilan `\r` ffmpeg di notebook, bukan hang;
  bukti jalan = ukuran file parsial bertambah).
- Spek nggak berubah sama sekali: resolusi & fps dipertahankan ffmpeg
  (nggak ada scaling di perintahnya). Buktiin: `ffprobe` →
  `width=1920 height=1080 r_frame_rate=60/1`.

## Format dump (`dump.npz`)

Hasil `extract_dump.py` — semua numerik (nggak ada pickle), `fast_render.py`
bisa jalan tanpa Blender sama sekali:

| Key | Isi |
|---|---|
| `verts`, `tris`, `tri_uv`, `tri_mat`, `tri_obj`, `obj_range` | static geometry gabungan semua mesh object (fan-triangulated dari polygon, UV world dari loop) |
| `tex_0..tex_{n-1}`, `tex_count`, `tex_alpha_mode` (0 opaque / 1 cutout / 2 blend), `tex_emission` | texture per material slot: RGB **linear** (sRGB udah di-decode), tint MixRGB udah di-bake, alpha mentah. Flat material = texture 1×1 |
| `obj_mats` (F,O,4,4), `cam_mats` (F,4,4) | world matrix per object & kamera per frame (dari `apply(t)` + depsgraph) |
| `sky`, `amb`, `sun_energy`, `fill_energy` | lighting per frame (sky = kamera background, amb = ambient world × strength) |
| `sun_dir`, `fill_dir` (arah **ke** lampu), `sun_color`, `fill_color` | lampu konstan sepanjang timeline |
| `black_frames`, `frame_start`, `fps`, `fov_y` | flag kartu hitam, nomor frame pertama di dump, angle_y kamera (sensor fit VERTICAL) |

Catatan extractor: dia nge-exec `scene.py` yang dipotong di marker
`# --- render loop` (script scene aslinya tetap utuh & bisa render
Cycles seperti biasa). Nama global yang dipakai dari namespace scene:
`apply, cam, bg, amb, sun_data, fill_data, sun, fill, FPS, TOTAL, CARD`.

## Model shading (biar sama kayak Cycles)

Per pixel (kernel numba, strip-parallel scanline — tiap triangle cuma
ngunjungin bbox-nya sendiri, nggak ada race karena strip-nya disjoint):

- **Lambert flat per muka**, lighting dibaca dari dump:
  `out = tex × (amb + sun×(N·L_sun)×shadow/π + fill×(N·L_fill)/π) + emission`.
  Faktor ÷π itu **wajib** — itu skala BRDF diffuse Cycles (irradiance
  ÷π). Tanpa itu sun 3.2 mentah bikin highlight pecah 3× dan shadow
  terlalu kontras (bug nyata yang udah kejadian, sudah diperbaiki).
- **Shadow**: shadow map ortho dari sun. Bagian statis (blok/papan/
  pohon) di-render **sekali** dan di-cache; yang dinamis (karakter,
  props) per frame, digabung pakai max-depth. Sampling PCF 3×3 +
  normal offset 0.15 m + bias → tepi soft mirip penumbra sun disc.
  Triangle tanah datar (z<0.02, normal ke atas) dikecualikan dari
  caster (nggak perlu shadow-nya sendiri; juga ngatasi acne).
  Object yang diparkir di bawah tanah (z=-50/-60, trik sembunyiin
  karakter di `apply`) juga dikecualikan dari caster.
- **Texture**: mip per-pixel (level dari derivatif UV layar), texel
  nearest di level terpilih — tiru `interpolation='Closest'` Blender.
  Material cutout (daun/sprite) selalu level 0 biar alpha-nya crisp.
  Glass alpha-blend pass terpisah, diurutkan jauh→dekat.
- **Warna**: texture PNG sRGB → linear di extractor (matrix LUT),
  tint multiply di ruang linear, output di-encode balik sRGB (LUT 4096
  level, di kernel paralel). Sky color dari node world apa adanya.

## Beda kualitas vs Cycles (jujur)

- Nggak ada GI bounce: bawah overhang/atap & kontak tanah sedikit
  lebih flat. Edge geometry nggak ada AA supersampling (jagged ala
  Minecraft native).
- Shadow: PCF 3×3 (penumbra ±1 texel shadow map ±5 cm) vs sun disc
  Cycles yang soft sebaran — mirip di skala scene ini.
- Buat texture flat Minecraft, tiga hal di atas nyaris nggak kelihatan
  di 1080p. Tetap: **bandingkan preview 1080p lawan frame Cycles
  sebelum commit full render.**

## Troubleshooting (kepahitan nyata, jangan diulang)

- **`Failed to create OptiX denoiser`** → denoiser default Cycles itu
  OIDN CPU (±48 s/frame di 2-core Colab, yang bikin render 50 s→2 s
  kemarin). Set `'OPTIX'` pun crash di container T4 ini. Jalan keluar
  yang terbukti: `--denoise 0` (samples 32 = 3.5 s/frame) — atau pakai
  engine ini. Diagnostic: `Sample 1/N` selesai <1 dtk tapi `Finished`
  di ±48 dtk = denoiser CPU, bukan sampling lambat.
- **EEVEE headless hang** → tanpa xvfb: `EGL_BAD_MATCH`; pakai
  `xvfb-run`: mentok setelah `GPU: OPTIX` >5 menit tanpa frame.
  Container T4 nggak expose OpenGL context usable buat EEVEE.
  Software-GL (Mesa llvmpipe) belum kebuktiin lebih cepat dari engine
  ini — jangan buang waktu sebelum smoke-test singkat terpisah.
- **Daun/grass abu-abu di hasil** → tint biome hilang. Texture vanilla
  itu grayscale; tint ada di input MixRGB yang **nggak ke-link**
  (`Color2` legacy / `B` di node Mix baru). Ambil socket tint dari
  input yang links-nya kosong, jangan pakai index tetap (bug nyata:
  ketuker mata ke `Color1` default abu 0.5 → semua tinted jadi abu).
- **Alpha daun ketutup / kotak solid** → material alpha nggak
  ke-link ke Principled Alpha, atau extractor nggak nandain mode
  cutout. Di dump: `tex_alpha_mode` 1 = cutout, 2 = blend (glass).
- **ffmpeg progress keliatan macet** di notebook → status `\r`
  ketahan buffering. Bukti jalan: `ls -lh` file output bertambah.
- **File 800MB buat 55 detik** → itu `--preset ultrafast --crf 12`
  (master). Distribusi pakai veryfast crf 17 (±150MB, §atas).

## Arsitektur GPU (`gpu_render.py`)

Menggunakan `moderngl` headless (`backend='egl'` di Linux T4) membaca `dump.npz` yang sama:
- **4× MSAA native 1080p** (`RGBA16F` multisample renderbuffer + hardware resolve) — tepi halus tanpa perlu render 4K/SSAA.
- **Shadow map (`2048×2048` depth texture + 3×3 PCF)**: bagian statis di-bake sekali, objek dinamis dirender per frame di atasnya via `copy_framebuffer`.
- **Shader GLSL**: procedural sky gradient + sun glow, waving foliage/water di vertex shader, clearcoat reflection & specular cat mobil (`car_paint`), air Fresnel + ombak prosedural (depth pre-pass agar permukaan kolam bebas garis internal), atmospheric fog, 9-tap separable Gaussian bloom, dan ACES filmic tone mapping.
- **Hardware encode**: pipe raw RGB24 langsung ke `ffmpeg -c:v h264_nvenc` (auto-fallback `libx264` jika NVENC tidak tersedia).
