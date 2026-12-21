# Camera

Camera conventions and sample tracks for **Studio 3D Minecraft**.

## Conventions

- `scene.json` coordinates use three.js axes (`+X` right, **`+Y` up**, `+Z` south / initial camera side). `dump_scene.py` and the renderer convert to Z-up `(x, -z, y)`.
- Vertical FOV: **55°** (`fov_y = radians(55)`).
- Camera configuration in `scene.json`:
  - Static shot: `camera.position` + `camera.target`
  - Animated path: `camera_track` (list of `{frame, position, target}`, smoothstep-interpolated per frame).
- **Zero-Void Framing**: Ensure every camera keyframe looks onto populated terrain (**minimum 3–5 chunks / 48×48–80×80+ blocks**) with outer hills or tree lines so the empty void below the horizon is never exposed.

## Files

- `demo_track.json` — Sample `camera_track` from `Render/build_demo_scene.py` (6 keyframes: wide establishing shot -> road push-in -> close action shot -> cabin swing -> doorway medium close-up).
