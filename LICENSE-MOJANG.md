# Lisensi aset Mojang (vanilla Minecraft)

Repo ini **tidak** mendistribusikan asset Minecraft. Penjelasan
status tiap bagian supaya jelas bedanya:

## Yang copyright Mojang/Microsoft (di repo privat ini, konsumsi pemilik saja)

Berikut ini hasil extract dari jar Minecraft Java Edition
milik pemilik proyek. Repo ini **privat** dan isinya memang
ada di sini buat konsumsi pemilik sendiri:

- `Assets/Block/` — texture block (`Texture/`) dan models/blockstates (`Model/`)
- `Assets/Item/` — texture item per kategori
- `Assets/Mob/Texture/` — texture entity/mob per kategori
- `Assets/Player/Skin/` — skin default pemain (Steve, Alex, dll)
- `Assets/Particle/` — texture particle, painting, colormap
- `Assets/Sky/` — texture sun, moon (8 fase), clouds, end_sky, end_flash, rain, snow
- `Assets/Font/` — glyph font vanilla (`.png` dan `.json`; kecuali `PressStart2P-Regular.ttf` / `OFL.txt` berlisensi SIL OFL 1.1)

Asset-asset itu properti Mojang/Microsoft. Pemakaiannya di
proyek ini terbatas buat pemakaian lokal/pribadi dari salinan
game yang dimiliki pemilik. Regenerasi selalu dari jar sendiri:

```powershell
powershell -ExecutionPolicy Bypass -File Setting\tools\extract_vanilla.ps1
```

Mendistribusikan ulang texture/model vanilla (termasuk di repo
publik atau sebagai asset produk) bukan hak yang diberikan
lisensi ini — lihat Minecraft EULA dan Commercial Usage
Guidelines dari Mojang/Microsoft buat batas pastinya
(minecraft.net). Video gameplay yang dibuat dari asset ini
mengikuti aturan yang sama seperti video Minecraft pada umumnya.

## Repo ini privat — jangan dipublikasikan dengan isinya

Repo `studio-3d-minecraft` ini **privat** dan texture/model
vanilla di dalamnya memang sengaja ada buat konsumsi pemilik
sendiri, bukan distribusi publik. **Jangan ubah repo ini
jadi publik** selama file vanilla masih di dalamnya.

## Yang bukan Mojang (repo ini)

Kode aplikasi (`Render/`), dokumentasi (`Setting/`), preset (`Shader/`, `Time/`, `Camera/`), definisi gerakan
(`Assets/Movement/`, kecuali data roster yang diturunkan), model buatan
sendiri (`Assets/Mob/Model/`, `Assets/Player/Model/`), dan scene demo
(`Render/demo_scene.json`) adalah karya proyek ini.
