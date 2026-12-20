# Camera

Preset dan konvensi kamera Studio 3D.

## Konvensi

- Koordinat `scene.json` (three.js): x kanan, **y atas**, z ke selatan (arah
  kamera awal). Renderer (`Render/fast_engine/`) ngonversi ke Z-up `(x, -z, y)`.
- FOV vertikal **55°** (`fov_y = radians(55)`).
- Kamera di `scene.json`: `camera.position` + `camera.target`
  (statis) atau `camera_track` (list `{frame, position, target}`,
  diinterpolasi smoothstep per frame oleh renderer).

## File

- `demo_track.json` — `camera_track` dari demo 12 detik
  (`Render/build_demo_scene.py`), 6 keyframe: wide establishing →
  push-in ngikutin jalan → deket pohon buat adegan mukul →
  swing ke rumah → nutup medium shot di depan pintu.
