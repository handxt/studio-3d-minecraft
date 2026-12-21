#!/usr/bin/env python3
"""
Generate Assets/index.json (+ tabel jumlah di Assets/INDEX.md)
dari isi disk sebenarnya.

Tujuannya: AI/agent tidak perlu scan rekursif ribuan file di
Assets/ buat tau isinya apa. Indeks ini cuma berisi jumlah per
subfolder/kategori + daftar kecil (skin, movement, geo) —
detail file dicari on-demand di subfolder yang dibutuhkan.

Jalanin:  python Setting/tools/build_asset_index.py
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
ASSETS = ROOT / "Assets"


def count_dir(d: Path):
    png = js = other = 0
    for f in d.rglob("*"):
        if not f.is_file():
            continue
        suf = f.suffix.lower()
        if suf == ".png":
            png += 1
        elif suf == ".json":
            js += 1
        else:
            other += 1
    return png, js, other


def main():
    sections = []

    def add_section(name, path):
        if not path.is_dir():
            return
        png, js, other = count_dir(path)
        sections.append({"path": name, "png": png, "json": js, "other": other})

    # Block: Texture/<Category> + Model
    bt = ASSETS / "Block" / "Texture"
    if bt.is_dir():
        for child in sorted(p for p in bt.iterdir() if p.is_dir()):
            add_section(f"Block/Texture/{child.name}", child)
    add_section("Block/Model", ASSETS / "Block" / "Model")

    # Item: per kategori
    im = ASSETS / "Item"
    if im.is_dir():
        for child in sorted(p for p in im.iterdir() if p.is_dir()):
            add_section(f"Item/{child.name}", child)

    # Mob: Texture (detail di Movement/mobs.json) + Model
    add_section("Mob/Texture (detail: Movement/mobs.json)", ASSETS / "Mob" / "Texture")
    add_section("Mob/Model", ASSETS / "Mob" / "Model")

    # Particle: per subfolder
    particle = ASSETS / "Particle"
    if particle.is_dir():
        for child in sorted(p for p in particle.iterdir() if p.is_dir()):
            add_section(f"Particle/{child.name}", child)

    # Sky: Sun, Moon, Environment
    sky = ASSETS / "Sky"
    if sky.is_dir():
        for child in sorted(p for p in sky.iterdir() if p.is_dir()):
            add_section(f"Sky/{child.name}", child)

    # Player: Skin + Model
    skin_dir = ASSETS / "Player" / "Skin"
    skin_files = sorted(p.name for p in skin_dir.glob("*.png")) if skin_dir.is_dir() else []
    add_section("Player/Skin", skin_dir)
    add_section("Player/Model", ASSETS / "Player" / "Model")

    # Font & Movement
    add_section("Font", ASSETS / "Font")
    add_section("Movement", ASSETS / "Movement")

    movement_files = []
    mv = ASSETS / "Movement"
    if mv.is_dir():
        movement_files = sorted(str(p.relative_to(ASSETS)).replace("\\", "/") for p in mv.rglob("*.json"))

    mob_models = sorted(p.stem for p in (ASSETS / "Mob" / "Model").glob("*.json")) if (ASSETS / "Mob" / "Model").is_dir() else []
    player_models = sorted(p.stem for p in (ASSETS / "Player" / "Model").glob("*.json")) if (ASSETS / "Player" / "Model").is_dir() else []

    index = {
        "format": "studio-asset-index",
        "version": 2,
        "generated_by": "Setting/tools/build_asset_index.py",
        "note": "Baca indeks ini dulu; drill-down cuma ke subfolder yang dibutuhkan. Jangan scan rekursif seluruh Assets/.",
        "sections": sections,
        "totals": {
            "png": sum(s["png"] for s in sections),
            "json": sum(s["json"] for s in sections),
            "other": sum(s["other"] for s in sections),
        },
        "skin_files": skin_files,
        "mob_models": mob_models,
        "player_models": player_models,
        "movement_files": movement_files,
        "pointers": {
            "block_textures": "Assets/Block/Texture/<Category>/",
            "block_models": "Assets/Block/Model/*.json (+ blockstates/)",
            "item_textures": "Assets/Item/<Category>/",
            "mob_textures": "Assets/Mob/Texture/<MobName>/ (roster: Assets/Movement/mobs.json)",
            "mob_models": "Assets/Mob/Model/<mob>.json",
            "player_skins": "Assets/Player/Skin/*.png (steve.png = wide, alex.png = slim)",
            "player_models": "Assets/Player/Model/<player>.json",
            "particles": "Assets/Particle/{Effects,Colormap,Painting}/",
            "sky": "Assets/Sky/{Sun,Moon,Environment}/",
            "fonts": "Assets/Font/ (.png, .ttf, .json)",
            "movements": "Assets/Movement/{player,humanoid}/*.json",
            "docs": "Setting/README.md",
            "licenses": "LICENSE-MOJANG.md (root repo)",
            "regenerate": "Setting/tools/extract_vanilla.ps1",
        },
    }

    (ASSETS / "index.json").write_text(json.dumps(index, indent=2), encoding="utf-8")

    md_path = ASSETS / "INDEX.md"
    md = md_path.read_text(encoding="utf-8")
    rows = ["| Lokasi | PNG | JSON | Lainnya |", "|---|---:|---:|---:|"]
    for s in sections:
        rows.append(f"| {s['path']} | {s['png']} | {s['json']} | {s['other']} |")
    rows.append(f"| **Total** | **{index['totals']['png']}** | **{index['totals']['json']}** | **{index['totals']['other']}** |")
    start = md.index("<!-- GENERATED:COUNTS_START -->") + len("<!-- GENERATED:COUNTS_START -->")
    end = md.index("<!-- GENERATED:COUNTS_END -->")
    md = md[:start] + "\n\n" + "\n".join(rows) + "\n\n" + md[end:]
    md_path.write_text(md, encoding="utf-8")

    print(f"sections={len(sections)} totals={index['totals']} skins={len(skin_files)} mob_models={len(mob_models)} player_models={len(player_models)} movements={len(movement_files)}")


if __name__ == "__main__":
    main()
