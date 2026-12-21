# Output

All deliverable `.zip` bundles, scene exports, and user-rendered videos/frames
belong here. **All generated files inside `Output/` are gitignored** (`.mp4`,
`.png`, `.zip`, `Output/exports/*.json`) — only this `README.md` is tracked.

## Directory Layout

```text
Output/
  <project>_colab_bundle.zip   Self-contained zip deliverable built by AI for user GPU render
  exports/                     Authored scene.json source files
  renders/                     Final 1080p60 MP4 videos rendered by the user
  frames/                      Individual preview PNG frames
```

## Naming Conventions

- Deliverable bundle: `<project>_colab_bundle.zip`
- Scene source: `scene.json` or `scene-<project>.json`
- Final render: `<project>.mp4`
- Keep temporary intermediate artifacts cleaned up after verifying the final `.zip` deliverable.
