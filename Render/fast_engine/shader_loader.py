#!/usr/bin/env python3
"""
shader_loader.py — loader preset Shader/*.json dan klasifikasi material
untuk Render/fast_engine/ (foliage wind, water Fresnel/ripples, sky, fog, bloom).
"""

import json
from pathlib import Path

TEX_NORMAL = 0
TEX_LEAVES = 1
TEX_PLANT = 2
TEX_WATER = 3
TEX_GLASS = 4

_PLANT_NEEDLES = (
    "short_grass", "tall_grass", "fern", "large_fern", "vine", "wheat",
    "carrots_stage", "potatoes_stage", "beetroots_stage", "kelp", "seagrass",
    "sugar_cane", "sapling", "bush", "sprouts", "roots", "tulip", "poppy",
    "dandelion", "orchid", "allium", "cornflower", "oxeye_daisy", "sunflower",
    "lilac", "peony", "wither_rose", "torchflower", "pitcher_plant",
    "wildflowers", "pink_petals", "eyeblossom", "dripleaf", "azalea",
)


def classify_tex_kind(name: str) -> int:
    s = (name or "").lower()
    if "water" in s and "bucket" not in s:
        return TEX_WATER
    if "leaves" in s:
        return TEX_LEAVES
    if any(w in s for w in _PLANT_NEEDLES):
        return TEX_PLANT
    if "glass" in s or s == "ice" or s.endswith("_ice"):
        return TEX_GLASS
    return TEX_NORMAL


def load_shader(spec: str | None) -> dict | None:
    """Muat shader dari nama preset ('complementary') atau path file JSON.

    Return None jika spec None atau 'none' / 'off'.
    """
    if not spec or spec.strip().lower() in ("none", "off", "flat", "raw"):
        return None
    s = spec.strip()
    p = Path(s)
    if p.is_file():
        return json.loads(p.read_text(encoding="utf-8"))

    stem = p.stem if p.suffix.lower() == ".json" else s
    repo_root = Path(__file__).resolve().parent.parent.parent
    candidates = [
        repo_root / "Shader" / f"{stem}.json",
        Path.cwd() / "Shader" / f"{stem}.json",
        Path(__file__).resolve().parent / f"{stem}.json",
        Path(__file__).resolve().parent / "Shader" / f"{stem}.json",
    ]
    for cand in candidates:
        if cand.is_file():
            return json.loads(cand.read_text(encoding="utf-8"))
    raise FileNotFoundError(
        f"Shader preset '{spec}' tidak ditemukan (dicari di Shader/{stem}.json)"
    )
