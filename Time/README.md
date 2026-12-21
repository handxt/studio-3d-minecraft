# Time

Preset konfigurasi **waktu & posisi matahari/bulan** siap pakai (`Time/*.json`).
AI cukup pilih nama waktu lewat `"time"` di `scene.json` atau flag `--time <nama>` di
`gpu_render.py` / `fast_render.py` — bisa digabungkan bebas dengan preset mana pun di `Shader/`.

## Daftar Preset (`Time/*.json`)

| Preset | Jam / Tick MC | Suasana |
|---|---|---|
| `dawn` | 06:00 (`0`) | Subuh / fajar, matahari terbit rendah, langit pink-biru sejuk |
| `morning` | 07:30 (`1500`) | Pagi cerah, cahaya hangat lembut, bayangan panjang |
| `noon` | 12:00 (`6000`) | Siang terik, matahari tinggi, langit biru cerah maksimal |
| `afternoon` | 15:30 (`9500`) | Sore cerah, cahaya diagonal hangat, bayangan dramatis |
| `sunset` | 18:00 (`12000`) | Golden hour / matahari terbenam keemasan di ufuk barat |
| `dusk` | 19:00 (`13000`) | Blue hour / maghrib, langit biru-ungu senja |
| `night` | 21:00 (`15000`) | Malam dengan cahaya bulan biru sejuk |
| `midnight` | 00:00 (`18000`) | Tengah malam, bulan tinggi, kontras gelap untuk glowstone/lantern |

## Cara Pakai

1. **Di `scene.json`** (dibaca oleh `dump_scene.py`):
   ```json
   {
     "format": "studio-scene",
     "version": 2,
     "time": "sunset",
     "shader": "complementary"
   }
   ```
2. **Via CLI (`gpu_render.py` GPU / `fast_render.py` CPU)** (bisa override kapan saja):
   ```powershell
   python Render\fast_engine\gpu_render.py --dump dump.npz --time sunset --shader complementary --out Output\renders\sunset.mp4
   ```

## Hubungan dengan `Assets/Sky/`

Setiap preset `Time/*.json` menyimpan referensi `celestial.texture` ke aset vanilla di
[`Assets/Sky/`](../Assets/Sky/) (`Assets/Sky/Sun/sun.png` untuk siang/sore,
`Assets/Sky/Moon/*.png` untuk malam).
