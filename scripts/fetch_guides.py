#!/usr/bin/env python3
"""Build a categorized Minecraft guide library for the AI agent.

Fetches plain-text extracts from minecraft.wiki (CC BY-NC-SA) and writes them
to guides/<category>/<slug>.md plus guides/index.json for keyword search.

Usage: python3 scripts/fetch_guides.py [--out DIR] [--limit N]
"""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://minecraft.wiki/api.php"
UA = "AIBrain-GuideBuilder/0.1 (self-hosted Minecraft agent; contact: qyp@web.de)"

# category -> [(page title, search keywords)]
CATALOG: dict[str, list[tuple[str, list[str]]]] = {
    "survival": [
        ("Tutorials/Beginner's guide", ["start", "first day", "survival", "basics"]),
        ("Tutorials/Survival", ["survive", "night", "shelter", "food"]),
        ("Hunger", ["food", "eat", "saturation", "starvation"]),
        ("Health", ["heal", "damage", "regeneration", "death"]),
        ("Crafting", ["recipe", "craft", "planks", "sticks"]),
        ("Chest", ["storage", "container", "deposit"]),
        ("Furnace", ["smelt", "fuel", "cook", "ore"]),
        ("Armor", ["protection", "helmet", "chestplate", "leggings", "boots"]),
        ("Tool", ["pickaxe", "axe", "shovel", "hoe", "durability"]),
    ],
    "combat": [
        ("Tutorials/Combat", ["fight", "attack", "pvp", "tactics"]),
        ("Bow", ["bow", "arrow", "shoot", "ranged", "charge"]),
        ("Sword", ["sword", "melee", "damage", "sweep"]),
        ("Shield", ["shield", "block", "parry"]),
        ("Damage", ["damage", "critical", "armor", "reduction"]),
        ("Crossbow", ["crossbow", "multishot", "piercing"]),
        ("Trident", ["trident", "riptide", "loyalty"]),
    ],
    "mobs": [
        ("Blaze", ["blaze", "blaze rod", "fireball", "nether"]),
        ("Skeleton", ["skeleton", "bones", "arrows", "bow"]),
        ("Zombie", ["zombie", "rotten flesh", "night"]),
        ("Creeper", ["creeper", "explosion", "gunpowder"]),
        ("Enderman", ["enderman", "ender pearl", "teleport"]),
        ("Spider", ["spider", "string", "eyes"]),
        ("Witch", ["witch", "potion", "redstone"]),
        ("Piglin", ["piglin", "barter", "gold", "nether"]),
        ("Ghast", ["ghast", "fireball", "nether"]),
    ],
    "nether": [
        ("Nether portal", ["portal", "obsidian", "flint and steel", "dimension"]),
        ("Nether fortress", ["fortress", "nether brick", "blaze spawner", "wither skeleton"]),
        ("Blaze Rod", ["blaze rod", "brewing", "powder"]),
        ("Netherite", ["netherite", "ancient debris", "upgrade"]),
        ("Tutorials/Nether survival", ["nether", "lava", "survive"]),
    ],
    "progression": [
        ("Enchanting", ["enchant", "lapis", "table", "levels"]),
        ("Anvil", ["anvil", "repair", "combine", "rename"]),
        ("Brewing", ["potion", "brewing stand", "blaze powder"]),
        ("Eye of Ender", ["stronghold", "end portal", "ender eye"]),
        ("Stronghold", ["stronghold", "end portal", "silverfish"]),
    ],
    "farming": [
        ("Farming", ["farm", "crops", "harvest", "irrigation"]),
        ("Wheat", ["wheat", "seeds", "bread"]),
        ("Carrot", ["carrot", "food", "farm"]),
        ("Iron Golem", ["iron golem", "iron farm", "village"]),
        ("Villager trading", ["trade", "emerald", "villager", "profession"]),
    ],
    "redstone": [
        ("Redstone", ["redstone", "signal", "circuit"]),
        ("Redstone circuits", ["logic", "repeater", "comparator"]),
        ("Piston", ["piston", "sticky", "door", "farm"]),
        ("Observer", ["observer", "detect", "clock"]),
    ],
    "building": [
        ("Tutorials/Building a house", ["house", "build", "shelter"]),
        ("Tutorials/Build a house", ["house", "build", "shelter", "home"]),
        ("Shelter", ["shelter", "house", "safe", "night"]),
        ("Block", ["blocks", "materials", "placement"]),
        ("Lighting", ["light", "torch", "spawn proof"]),
    ],
    "animals": [
        ("Wolf", ["wolf", "tame", "bones", "dog", "collar"]),
        ("Taming", ["tame", "animal", "horse", "wolf", "cat"]),
        ("Horse", ["horse", "ride", "saddle", "tame"]),
        ("Cat", ["cat", "tame", "ocelot", "creeper"]),
        ("Fishing", ["fish", "rod", "food", "treasure"]),
    ],
}

SLUG = re.compile(r"[^a-z0-9]+")


def slugify(title: str) -> str:
    return SLUG.sub("-", title.lower()).strip("-")


def fetch(title: str) -> str:
    query = urllib.parse.urlencode({
        "action": "query",
        "prop": "extracts",
        "explaintext": "1",
        "redirects": "1",
        "format": "json",
        "titles": title,
    })
    request = urllib.request.Request(f"{API}?{query}", headers={"User-Agent": UA})
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    pages = payload.get("query", {}).get("pages", {})
    for page in pages.values():
        extract = page.get("extract", "")
        if extract:
            return extract
    return ""


def clean(text: str) -> str:
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    return text.strip()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="guides")
    parser.add_argument("--limit", type=int, default=12000, help="max characters per guide")
    parser.add_argument("--delay", type=float, default=0.5)
    args = parser.parse_args()

    out = Path(args.out)
    index = []
    failures = []
    for category, entries in CATALOG.items():
        target = out / category
        target.mkdir(parents=True, exist_ok=True)
        for title, keywords in entries:
            try:
                extract = fetch(title)
            except Exception as error:  # noqa: BLE001 - report and continue
                failures.append((title, str(error)))
                print(f"FAIL {title}: {error}")
                continue
            if not extract:
                failures.append((title, "empty extract"))
                print(f"FAIL {title}: empty")
                continue
            body = clean(extract)[: args.limit]
            slug = slugify(title)
            summary = re.sub(r"\s+", " ", body[:240]).strip()
            path = target / f"{slug}.md"
            header = (
                f"# {title}\n\n"
                f"Category: {category}\n"
                f"Source: https://minecraft.wiki/w/{urllib.parse.quote(title.replace(' ', '_'))}\n"
                f"License: CC BY-NC-SA 3.0 (minecraft.wiki)\n\n"
            )
            path.write_text(header + body + "\n", encoding="utf-8")
            index.append({
                "id": f"{category}/{slug}",
                "title": title,
                "category": category,
                "keywords": keywords,
                "summary": summary,
                "chars": len(body),
            })
            print(f"ok   {category}/{slug} ({len(body)} chars)")
            time.sleep(args.delay)

    (out / "index.json").write_text(
        json.dumps({"generated": time.strftime("%Y-%m-%d"), "guides": index}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"\n{len(index)} guides written, {len(failures)} failures")
    return 0 if index else 1


if __name__ == "__main__":
    raise SystemExit(main())
