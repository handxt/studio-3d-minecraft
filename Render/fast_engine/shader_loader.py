#!/usr/bin/env python3
"""
shader_loader.py — loader preset Shader/*.json & Time/*.json dan klasifikasi
material untuk Render/fast_engine/.
"""

import json
import math
from pathlib import Path

TEX_NORMAL = 0
TEX_LEAVES = 1
TEX_PLANT = 2
TEX_WATER = 3
TEX_GLASS = 4
TEX_CAR_PAINT = 5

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
    if "car_paint" in s or "paint" in s:
        return TEX_CAR_PAINT
    return TEX_NORMAL


def _load_preset(spec: str | None, folder_name: str, off_names: tuple[str, ...]) -> dict | None:
    if not spec or spec.strip().lower() in off_names:
        return None
    s = spec.strip()
    p = Path(s)
    if p.is_file():
        return json.loads(p.read_text(encoding="utf-8"))

    stem = p.stem if p.suffix.lower() == ".json" else s
    repo_root = Path(__file__).resolve().parent.parent.parent
    candidates = [
        repo_root / folder_name / f"{stem}.json",
        Path.cwd() / folder_name / f"{stem}.json",
        Path(__file__).resolve().parent / f"{stem}.json",
        Path(__file__).resolve().parent / folder_name / f"{stem}.json",
    ]
    for cand in candidates:
        if cand.is_file():
            return json.loads(cand.read_text(encoding="utf-8"))
    raise FileNotFoundError(
        f"Preset '{spec}' tidak ditemukan (dicari di {folder_name}/{stem}.json)"
    )


def load_shader(spec: str | None) -> dict | None:
    """Muat shader dari nama preset ('complementary') atau path JSON."""
    return _load_preset(spec, "Shader", ("none", "off", "flat", "raw"))


def load_time(spec: str | None) -> dict | None:
    """Muat konfigurasi waktu dari nama preset ('sunset', 'night', 'noon', ...) atau path JSON."""
    return _load_preset(spec, "Time", ("none", "off", "default"))


def dir_from_angles(elevation_deg: float, azimuth_deg: float) -> tuple[float, float, float]:
    """Konversi elevation & azimuth (derajat) ke unit vektor Z-up arah sumber cahaya."""
    el = math.radians(float(elevation_deg))
    az = math.radians(float(azimuth_deg))
    ce = math.cos(el)
    return (ce * math.cos(az), ce * math.sin(az), math.sin(el))
