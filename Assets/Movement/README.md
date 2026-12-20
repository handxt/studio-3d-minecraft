# Movement

Definisi gerakan (animasi) per entity — **sumber kebenaran tunggal**
buat `Render/fast_engine/`. Isi folder ini file JSON
buatan Studio sendiri (bukan extract dari jar).

## Struktur

```
player/idle.json      implemented — ayunan lengan pelan
player/walk.json      implemented — fase 7, kaki 0.9, lengan 0.7, bob
player/punch.json     implemented — fase 5.2, lengan kanan -1.45, curve cubed
player/run.json       spec-only — turunan walk lebih cepat + lean
humanoid/zombie.json  pose khas zombie (lengan ke depan), walk/punch ikut player
movements.json        indeks semua file di atas
mobs.json             roster SEMUA grup texture mob
```

## Per mob

- **Humanoid** (zombie, husk, drowned, skeleton, stray, wither_skeleton, player):
  model di `Assets/Mob/Model/` atau `Assets/Player/Model/`, gerakannya pakai file `player/` di atas.
- **Mob lain**: texture ada di `Assets/Mob/Texture/`, model + gerakannya **pending** (`mobs.json`).
