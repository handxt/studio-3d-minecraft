# Shader

Preset shader siap pakai bergaya **shader Java Minecraft** untuk `Render/fast_engine/` (`gpu_render.py` & `fast_render.py`).
AI tidak perlu menulis shader dari nol — tinggal pilih nama preset lewat field
`"shader"` di `scene.json` atau flag `--shader <nama>` saat render.

## Preset tersedia (`Shader/*.json`)

| Preset | Gaya & Suasana |
|---|---|
| `complementary` | **Default disarankan**: cerah & bersih ala Complementary Java — cahaya matahari crisp, shadow sejuk, air reflektif berkilau, daun/tanaman bergoyang, bloom halus pada blok menyala |
| `vanilla_plus` | Vanilla yang diperhalus: langit gradien halus, goyangan daun ringan, air bening reflektif, tone mapping natural |
| `bsl_warm` | Golden hour ala BSL: cahaya matahari keemasan hangat, kabut atmosfer lembut, bloom dreamy |
| `night_lantern` | Suasana malam/senja: cahaya bulan biru dingin, kabut malam, glowstone/lantern bersinar hangat dengan bloom kuat |

## Efek yang otomatis aktif saat shader dipakai

1. **Procedural Sky & Sun Glow** (`sky`): gradien zenith → horizon + halo matahari sesuai arah sun.
2. **Dynamic Lighting & Shadow Tint** (`lighting`): warm sun tint, cool shadow tint, hemisphere sky fill, dan boost emission (glowstone/lantern/lava).
3. **Waving Foliage & Water** (`wind`): vertex daun (`*_leaves`), tanaman/rumput (`short_grass`, `tall_grass`, `fern`, bunga, tanaman panen), dan permukaan air bergerak halus mengikuti waktu.
4. **Aesthetic Water** (`water`): air (`water`, `water_still`, `water_flow`) dirender semi-transparan dengan normal ombak prosedural (ripples), Fresnel sky reflection, dan specular sparkle matahari.
5. **Car Paint Reflections** (`car_paint`, khusus `gpu_render.py`): clearcoat Fresnel sky reflection + specular highlight tajam untuk body kendaraan (`TEX_CAR_PAINT`).
6. **Atmospheric Distance Fog** (`atmosphere`): kabut jarak yang menyatu dengan warna horizon.
7. **Post-Processing** (`post`): bloom untuk cahaya/emissive/kilau matahari, ACES filmic tone mapping, saturasi, kontras, dan vignette halus.

## Cara pakai

1. **Di `scene.json`** (otomatis terbawa ke `dump.npz`):
   ```json
   {
     "format": "studio-scene",
     "version": 2,
     "shader": "complementary",
     ...
   }
   ```
2. **Via CLI (`gpu_render.py` GPU / `fast_render.py` CPU)** (override preset kapan saja saat render):
   ```powershell
   python Render\fast_engine\gpu_render.py --dump dump.npz --shader complementary --out Output\renders\demo.mp4
   ```
   Untuk matikan shader (mode flat mentah): `--shader none`.
