# Scene, Camera, Movement, dan Shader

## Format `scene.json`

### v1 (dasar)
```json
{
  "format": "studio-scene",
  "version": 1,
  "character": {"skin": "steve", "animation": "walk"},
  "camera": {"position": [x, y, z], "target": [x, y, z]},
  "objects": []
}
```

### v2 (timeline animasi, dipakai `Render/build_demo_scene.py`)
- `frames`, `fps` di root
- `shader` (opsional): nama preset di `Shader/` (`"complementary"`, `"vanilla_plus"`, `"bsl_warm"`, `"night_lantern"`, atau `"none"`)
- `time` (opsional): nama preset waktu di `Time/` (`"dawn"`, `"morning"`, `"noon"`, `"afternoon"`, `"sunset"`, `"dusk"`, `"night"`, `"midnight"`)
- `character.path`: `[{"frame": 1, "position": [x, y, z]}]` (koordinat three.js: `x` kanan, `y` atas, `z` selatan; posisi = titik kaki)
- `character.segments`: `[{"from": 49, "to": 120, "animation": "walk"}]`
- `camera_track`: `[{"frame": 1, "position": [...], "target": [...]}]`
- `objects[]`: `{"type": "block", "material": "...", "position": [x,y,z], "scale": [sx,sy,sz], "keys": [{"frame": ..., "position": [...], "scale": [...]}]}`
  - `scale: [0.001, 0.001, 0.001]` dipakai untuk menyembunyikan blok yang hancur/hilang.
- Material spesial yang dikenali `dump_scene.py` + `gpu_render.py` / `fast_render.py`:
  - `grass_block` (`grass_block_top` tint hijau + `grass_block_side` + `dirt`)
  - `oak_log` (`oak_log_top` + `oak_log`)
  - `glowstone`, `sea_lantern`, `shroomlight`, `lantern`, `soul_lantern`, `lava` (emission + bloom)
  - `*_leaves` (tint hijau + alpha cutout + waving wind)
  - `water` / `water_still` / `water_flow` (semi-transparan + Fresnel sky reflection + ombak/ripples + sun specular)
  - `car_paint` (`tex_kind = 5`, clearcoat Fresnel sky reflection + sun specular di `gpu_render.py`)

## Konvensi Kamera (`Camera/`)

- Koordinat `scene.json`: three.js (`y` up); renderer mengonversi ke Z-up `(x, -z, y)`.
- FOV vertikal: **55°** (`fov_y = radians(55)`).
- Preset contoh: [`Camera/demo_track.json`](../Camera/demo_track.json) + [`Camera/README.md`](../Camera/README.md).

## Gerakan (`Assets/Movement/`)

- Sumber angka animasi ada di `Assets/Movement/player/*.json` (`idle`, `walk`, `punch` sudah implemented di `Render/fast_engine/dump_scene.py`; `run` masih `spec-only`).
- Override mob humanoid: `Assets/Movement/humanoid/zombie.json`.
- Roster mob: `Assets/Movement/mobs.json`.

## Time (`Time/`)

Preset waktu siang/sore/senja/malam siap pakai ada di `Time/` (`dawn.json`, `morning.json`, `noon.json`, `afternoon.json`, `sunset.json`, `dusk.json`, `night.json`, `midnight.json`). Mengatur sudut matahari/bulan, warna cahaya, zenith/horizon langit, ambient, dan referensi tekstur celestial di `Assets/Sky/`. Detail ada di [`Time/README.md`](../Time/README.md).

## Shader (`Shader/`)

Preset shader Java-style siap pakai ada di `Shader/` (`complementary.json`, `vanilla_plus.json`, `bsl_warm.json`, `night_lantern.json`). AI cukup pakai preset tersebut lewat `"shader"` di `scene.json` atau `--shader <nama>` di `gpu_render.py` / `fast_render.py` tanpa membuat shader baru. Detail efek ada di [`Shader/README.md`](../Shader/README.md).
