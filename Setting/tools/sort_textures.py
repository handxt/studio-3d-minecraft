#!/usr/bin/env python3
"""
Sorter texture vanilla per kategori (Block vs Item dipisah total).

Block:  Assets/Block/Texture/*.png  -> Assets/Block/Texture/<KategoriBlock>/
Item:   Assets/Item/*.png           -> Assets/Item/<KategoriItem>/
        (Item = barang/alat/senjata/makanan/dekorasi 2D yang dipegang
         atau dipakai player; tidak pakai nama kategori terraform/block.)

Jalanin:  python Setting/tools/sort_textures.py
Idempotent: file yang sudah di subfolder yang benar tidak dipindah.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
BLOCK_DIR = ROOT / "Assets" / "Block" / "Texture"
ITEM_DIR = ROOT / "Assets" / "Item"

WOOD_FOLDERS = [
    ("pale_oak", "PaleOak"),
    ("dark_oak", "DarkOak"),
    ("spruce", "Spruce"),
    ("birch", "Birch"),
    ("jungle", "Jungle"),
    ("acacia", "Acacia"),
    ("mangrove", "Mangrove"),
    ("cherry", "Cherry"),
    ("bamboo", "Bamboo"),
    ("crimson", "Crimson"),
    ("warped", "Warped"),
    ("poplar", "Poplar"),
    ("oak", "Oak"),
]

EARTH_EXACT = {
    "dirt", "coarse_dirt", "rooted_dirt", "grass_block", "grass_block_side",
    "grass_block_top", "podzol", "mycelium", "sand", "red_sand", "gravel",
    "clay", "mud", "mud_bricks", "packed_mud", "soul_sand", "soul_soil",
}

PLANT_WORDS = (
    "sugar_cane", "kelp", "seagrass", "vine", "glow_lichen", "hanging_roots",
    "dripleaf", "spore_blossom", "azalea", "flowering_azalea", "bush",
    "cactus", "sweet_berry_bush", "pitcher_plant", "torchflower",
    "pink_petals", "leaf_litter", "wildflowers", "cocoa", "melon_stem",
    "pumpkin_stem", "attached_melon_stem", "attached_pumpkin_stem",
    "moss_block", "moss_carpet",
)

FLOWER_NAMES = {
    "poppy", "blue_orchid", "allium", "azure_bluet", "red_tulip", "orange_tulip",
    "white_tulip", "pink_tulip", "oxeye_daisy", "cornflower", "lily_of_the_valley",
    "dandelion", "sunflower", "lilac", "rose_bush", "peony", "torchflower",
    "open_eyeblossom", "closed_eyeblossom", "wildflowers", "leaf_litter",
    "pitcher_plant", "wither_rose",
    *(f"wheat_stage{i}" for i in range(8)),
    *(f"carrots_stage{i}" for i in range(4)),
    *(f"potatoes_stage{i}" for i in range(4)),
    *(f"beetroots_stage{i}" for i in range(4)),
    *(f"cocoa_stage{i}" for i in range(3)),
    "melon", "pumpkin", "carved_pumpkin", "jack_o_lantern",
    "short_grass", "tall_grass", "fern", "large_fern", "short_dry_grass", "tall_dry_grass",
    "dead_bush", "nether_sprouts", "crimson_roots", "warped_roots",
    "red_mushroom", "brown_mushroom", "mushroom_stem", "red_mushroom_block", "brown_mushroom_block",
    "sea_pickle", "kelp", "kelp_plant", "seagrass",
}

FOOD_PREFIXES = ("cooked_", "baked_", "dried_")
FOOD_EXACT = {
    "apple", "golden_apple", "enchanted_golden_apple", "bread", "cake",
    "melon_slice", "glistering_melon_slice", "sweet_berries", "glow_berries",
    "cookie", "pumpkin_pie", "mushroom_stew", "rabbit_stew", "suspicious_stew",
    "beetroot", "beetroot_soup", "carrot", "golden_carrot", "potato",
    "poisonous_potato", "chorus_fruit", "popped_chorus_fruit", "rotten_flesh",
    "spider_eye", "honey_bottle", "sugar",
    "beef", "porkchop", "chicken", "mutton", "rabbit", "cod", "salmon",
    "tropical_fish", "pufferfish",
}


def classify_block(stem: str) -> str:
    s = stem.lower()
    for needle, folder in WOOD_FOLDERS:
        if needle in s:
            return folder
    if "_ore" in s or s.startswith("ancient_debris") or s.startswith("raw_") or s in (
        "coal_block", "iron_block", "gold_block", "diamond_block",
        "emerald_block", "lapis_block", "netherite_block",
    ):
        return "Ore"
    if s.startswith(("redstone", "repeater", "comparator", "daylight_detector", "lever")):
        return "Redstone"
    if "deepslate" in s:
        return "Deepslate"
    if (
        "blackstone" in s or "basalt" in s or "nether_brick" in s
        or s in ("netherrack", "soul_sand", "soul_soil", "glowstone", "magma_block", "shroomlight", "magma")
        or s.startswith("nether_") or s.startswith("soul_") or s.startswith("respawn_anchor")
    ):
        return "Nether"
    if s.startswith("end_") or "chorus" in s or "purpur" in s or "obsidian" in s or s == "dragon_egg":
        return "End"
    if "terracotta" in s:
        return "Terracotta"
    if "concrete" in s:
        return "Concrete"
    if "carpet" in s:
        return "Carpet"
    if "wool" in s:
        return "Wool"
    if "glass" in s:
        return "Glass"
    if "copper" in s:
        return "Copper"
    if s in EARTH_EXACT or s.startswith(("dirt", "grass_block", "podzol", "mycelium", "mud", "sandy", "farmland", "suspicious", "hay_block")):
        return "Earth"
    if s.startswith("snow") or s.endswith("_ice") or s == "ice" or "powder_snow" in s or s.startswith("frosted_ice"):
        return "IceSnow"
    if "stone" in s or "tuff" in s or "cinnabar" in s or "resin" in s or "sulfur" in s or s == "bedrock" or s.startswith(("granite", "diorite", "andesite", "calcite", "cobblestone", "mossy_cobblestone", "dripstone", "polished_")):
        return "Stone"
    if ("bed" in s and any(x in s for x in ("_head", "_foot", "_up", "bed_down"))) or s.startswith("straw_bed"):
        return "Bed"
    if "candle" in s:
        return "Candle"
    if "shulker_box" in s:
        return "Shulker"
    if "furnace" in s or s.startswith("smoker"):
        return "Furnace"
    if "rail" in s:
        return "Rail"
    if "coral" in s:
        return "Coral"
    if s.startswith(("bee_", "beehive")):
        return "Bee"
    if "amethyst" in s:
        return "Amethyst"
    if "quartz" in s:
        return "Quartz"
    if "prismarine" in s or s == "sea_lantern":
        return "Prismarine"
    if "sculk" in s:
        return "Sculk"
    if "command_block" in s:
        return "CommandBlock"
    if s == "cobweb" or s in ("flower_pot", "frogspawn"):
        return "Plants"
    if s.startswith("creaking_heart"):
        return "PaleOak"
    if s == "bricks" or s.startswith("brick_"):
        return "Brick"
    if s.startswith("cake"):
        return "Cake"
    if s.startswith(("destroy_", "debug", "test_")):
        return "DebugOverlay"
    if s.startswith("dried_ghast"):
        return "DriedGhast"
    if s.startswith("fire_"):
        return "Fire"
    if "pitcher_crop" in s or s.startswith(("lilac", "peony", "sunflower", "rose_bush", "large_fern", "tall_grass", "lily_pad", "eyeblossom", "open_eyeblossom", "pale_hanging_moss", "sniffer_egg", "turtle_egg", "red_shrub", "golden_dandelion", "pumpkin")) or "mushroom" in s or s.startswith("melon_") or "fern" in s:
        return "Plants"
    if "froglight" in s:
        return "Froglight"
    if "trial" in s or "vault" in s or s == "heavy_core":
        return "Trial"
    if s.startswith("iron_"):
        return "Iron"
    if "honey" in s:
        return "Honey"
    if "lightning_rod" in s:
        return "LightningRod"
    if s.endswith("lantern"):
        return "Lantern"
    if s.startswith(("lava_", "water_")):
        return "Fluids"
    if s.startswith((
        "barrel", "beacon", "bell", "bookshelf", "brewing_stand", "enchanting_table",
        "anvil", "crafting_table", "loom", "cartography_table", "fletching_table",
        "smithing_table", "stonecutter", "cauldron", "composter", "lectern",
        "jukebox", "note_block", "dispenser", "dropper", "hopper", "observer",
        "piston", "tnt", "grindstone", "bone_block", "campfire", "conduit", "crafter",
        "structure_block", "jigsaw", "scaffolding", "target",
    )) or "bookshelf" in s or "anvil" in s or s in ("sponge", "wet_sponge", "ladder", "item_frame", "glow_item_frame", "spawner", "slime_block") or s == "torch" or s.startswith("tripwire"):
        return "Functional"
    if s in FLOWER_NAMES or any(w in s for w in PLANT_WORDS) or s.endswith(("_leaves", "_sapling")):
        return "Plants"
    return "Misc"


def classify_item(stem: str) -> str:
    s = stem.lower()
    if s.endswith("_spawn_egg") or s in ("egg", "blue_egg", "brown_egg"):
        return "SpawnEggs"
    if s.endswith("_dye"):
        return "Dyes"
    if s == "bucket" or s.endswith("_bucket"):
        return "Buckets"
    if "bundle" in s:
        return "Bundles"
    if s == "map" or s.endswith("_map") or s.startswith("filled_map"):
        return "Maps"
    if s.startswith(("music_disc", "disc_fragment")):
        return "MusicDiscs"
    if s.endswith("_pottery_sherd"):
        return "PotterySherds"
    if s.endswith(("_smithing_template", "_banner_pattern")):
        return "SmithingTemplates"
    if s.startswith("firework"):
        return "Fireworks"
    if "potion" in s or s in ("glass_bottle", "dragon_breath", "ominous_bottle", "experience_bottle"):
        return "Potions"
    if s in ("book", "writable_book", "written_book", "enchanted_book", "paper", "knowledge_book"):
        return "Books"
    if s.endswith(("_helmet", "_chestplate", "_leggings", "_boots", "_armor")) or s.startswith("elytra") or (
        s.endswith("_overlay") and ("leather" in s or "armor" in s)
    ):
        return "Armor"
    if (
        s in ("bow", "crossbow", "trident", "mace", "shield", "arrow", "spectral_arrow", "snowball", "fire_charge", "wind_charge")
        or s.endswith(("_sword", "_arrow", "_spear", "_spear_in_hand"))
        or s.startswith(("bow_pulling", "crossbow_", "tipped_arrow"))
    ):
        return "Weapons"
    if (
        s.endswith(("_pickaxe", "_axe", "_shovel", "_hoe"))
        or s.startswith(("compass", "recovery_compass", "clock", "fishing_rod", "spyglass"))
        or s in ("brush", "shears", "flint_and_steel", "goat_horn", "lead", "name_tag", "saddle")
        or "on_a_stick" in s
        or "harness" in s
    ):
        return "Tools"
    if "boat" in s or "raft" in s or "minecart" in s:
        return "Vehicles"
    if s in FOOD_EXACT or any(s.startswith(p) for p in FOOD_PREFIXES):
        return "Food"
    if (
        s.endswith(("_ingot", "_nugget"))
        or s.startswith("raw_")
        or s in (
            "diamond", "emerald", "amethyst_shard", "lapis_lazuli", "quartz", "echo_shard",
            "coal", "charcoal", "stick", "bone", "bone_meal", "string", "feather", "leather",
            "rabbit_hide", "rabbit_foot", "flint", "clay_ball", "brick", "nether_brick",
            "glowstone_dust", "redstone", "gunpowder", "blaze_powder", "blaze_rod",
            "breeze_rod", "slime_ball", "magma_cream", "fermented_spider_eye", "ghast_tear",
            "ender_pearl", "ender_eye", "nether_star", "shulker_shell", "phantom_membrane",
            "nautilus_shell", "heart_of_the_sea", "armadillo_scute", "turtle_scute",
            "honeycomb", "glow_ink_sac", "ink_sac", "netherite_scrap",
            "prismarine_crystals", "prismarine_shard", "resin_brick", "resin_clump",
            "bowl", "wheat", "nether_wart", "cocoa_beans",
        )
    ):
        return "Materials"
    if (
        s.endswith(("_sign", "_hanging_sign", "_door", "_candle", "_lantern", "_chain", "_cushion", "_seeds"))
        or s in (
            "candle", "lantern", "soul_lantern", "flower_pot", "item_frame", "glow_item_frame",
            "painting", "armor_stand", "bell", "brewing_stand", "campfire", "soul_campfire",
            "cauldron", "hopper", "comparator", "repeater", "end_crystal", "pointed_dripstone",
            "kelp", "seagrass", "sea_pickle", "bamboo", "sugar_cane", "pitcher_pod",
            "pitcher_plant", "leaf_litter", "pink_petals", "wildflowers", "firefly_bush",
            "nether_sprouts", "turtle_egg", "mangrove_propagule",
        )
    ):
        return "Decorations"
    return "Misc"


def sort_dir(base: Path, kind: str) -> dict:
    counts = {}
    misc = []
    fn = classify_block if kind == "block" else classify_item
    for png in sorted(base.rglob("*.png")):
        rel = png.relative_to(base)
        if kind == "item" and rel.parts[0] == "Trims":
            continue
        category = fn(png.stem)
        dest = base / category / png.name
        if png.resolve() != dest.resolve():
            dest.parent.mkdir(parents=True, exist_ok=True)
            png.replace(dest)
        counts[category] = counts.get(category, 0) + 1
        if category == "Misc":
            misc.append(png.stem)
    # Remove empty category dirs left behind after re-sorting
    for d in sorted((p for p in base.iterdir() if p.is_dir()), key=lambda p: len(p.parts), reverse=True):
        try:
            if not any(d.rglob("*")):
                d.rmdir()
        except OSError:
            pass
    total = sum(counts.values())
    print(f"[{kind}] total={total}")
    for cat in sorted(counts):
        print(f"  {cat}: {counts[cat]}")
    if misc:
        print(f"  Misc stems ({len(misc)}): {', '.join(misc[:60])}")
    return counts


def main():
    for base, kind in ((BLOCK_DIR, "block"), (ITEM_DIR, "item")):
        if base.is_dir():
            sort_dir(base, kind)
        else:
            print(f"skip (tidak ada): {base}")


if __name__ == "__main__":
    main()
