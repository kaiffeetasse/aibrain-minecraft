#!/usr/bin/env python3
"""Independent block probe over RCON (TOK-2 AC8).

Why: a skill result is an agent statement. This script asks the server itself
(``execute store result score … if block``) how many matching blocks still stand
in a box around the reported tree bases, so "floating_logs_left 0" can be
checked against the world.

Usage:
  python3 scripts/block_probe.py --logs 603,105,562 604,105,563 --height 24
  python3 scripts/block_probe.py --at 680,64,-493 674,65,-490
  python3 scripts/block_probe.py --box 674 64 -494 680 66 -488

`--at`/`--box` name a block per RCON. `data get block` cannot do that (it only
works for block entities, F-062), so the identity comes from a tag cascade:
fluid -> `#minecraft:planks`/`logs`/`base_stone_overworld`/… -> member list.
A tag that the server does not know answers "Unknown block tag" — that is
reported as `errors`, never as "no match" (a typo must not look like air).
"""
from __future__ import annotations

import argparse
import json
import socket

import rcon  # local module

PLAYER = "AIBrain"
OBJECTIVE = "aibrain_probe"

AIRS = ("air", "cave_air", "void_air")
FLUIDS = ("water", "lava")

WOODS = ("oak", "spruce", "birch", "jungle", "acacia", "dark_oak", "mangrove",
         "cherry", "pale_oak", "bamboo", "crimson", "warped")

# Ordered narrow -> wide: the first matching tag names the family, the member
# list names the exact block. Only tags verified against this server (1.21)
# are listed — a wrong tag would answer "Unknown block tag" and count as error.
TAG_CASCADE: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("planks", tuple(f"{w}_planks" for w in WOODS)),
    ("logs", tuple(f"{w}_{k}" for w in WOODS for k in ("log", "wood", "stem", "hyphae"))
             + ("stripped_oak_log",)),
    ("leaves", tuple(f"{w}_leaves" for w in WOODS) + ("azalea_leaves", "flowering_azalea_leaves")),
    ("base_stone_overworld", ("deepslate", "stone", "granite", "diorite", "andesite", "tuff")),
    ("sand", ("sand", "red_sand", "suspicious_sand")),
    ("crops", ("wheat", "carrots", "potatoes", "beetroots", "torchflower_crop",
               "pitcher_crop", "melon_stem", "pumpkin_stem")),
    ("saplings", tuple(f"{w}_sapling" for w in WOODS) + ("azalea", "flowering_azalea")),
    ("small_flowers", ("dandelion", "poppy", "blue_orchid", "allium", "azure_bluet",
                       "red_tulip", "orange_tulip", "white_tulip", "pink_tulip",
                       "oxeye_daisy", "cornflower", "lily_of_the_valley", "torchflower")),
    ("wool", ("white_wool", "orange_wool", "magenta_wool", "light_blue_wool", "yellow_wool",
              "lime_wool", "pink_wool", "gray_wool", "light_gray_wool", "cyan_wool",
              "purple_wool", "blue_wool", "brown_wool", "green_wool", "red_wool",
              "black_wool")),
    # F-126: Betten fehlten in der Kaskade — `677/64/-491` las als „unbekannt",
    # obwohl RCON dort `orange_bed` belegte. Tag zuerst, Mitglieder als Namen.
    ("beds", tuple(f"{color}_bed" for color in ("white", "orange", "magenta", "light_blue",
                                               "yellow", "lime", "pink", "gray", "light_gray",
                                               "cyan", "purple", "blue", "brown", "green",
                                               "red", "black"))),
    ("impermeable", ("glass", "glass_pane", "tinted_glass")),
    ("stairs", ("cobblestone_stairs", "stone_stairs", "oak_stairs", "jungle_stairs")),
    ("slabs", ("cobblestone_slab", "stone_slab", "oak_slab", "jungle_slab")),
    ("fences", ("oak_fence", "jungle_fence", "cobblestone_wall")),
    ("walls", ("cobblestone_wall", "stone_brick_wall", "mud_brick_wall")),
    ("doors", tuple(f"{w}_door" for w in WOODS) + ("iron_door",)),
    ("trapdoors", tuple(f"{w}_trapdoor" for w in WOODS) + ("iron_trapdoor",)),
    ("signs", tuple(f"{w}_sign" for w in WOODS)),
)

# Member lists probed directly, without a tag: the server's tags are not proof.
# Measured 12.12.: `#minecraft:dirt` is a valid tag here (no "Unknown block tag")
# but does NOT match `minecraft:grass_block`, so the tag cascade said "no match"
# and a grass block came back as `id: null` (F-068). Direct block tests are the
# only identity that holds — grass_block first because it is the common surface.
MEMBER_CASCADE: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("dirt", ("grass_block", "dirt", "coarse_dirt", "rooted_dirt", "podzol", "mycelium",
              "moss_block", "mud", "muddy_mangrove_roots")),
)

# Blocks without a useful tag — checked when no tag matched.
EXPLICIT: tuple[str, ...] = (
    "cobblestone", "mossy_cobblestone", "stone_bricks", "mossy_stone_bricks",
    "deepslate_bricks", "deepslate_tiles", "polished_deepslate", "bricks",
    "mud_bricks", "obsidian", "crying_obsidian", "bedrock", "gravel", "clay",
    "farmland", "dirt_path", "podzol", "snow_block", "ice", "packed_ice", "blue_ice",
    "crafting_table", "furnace", "blast_furnace", "smoker", "chest", "barrel",
    "torch", "wall_torch", "lantern", "campfire", "ladder", "scaffolding",
    "short_grass", "tall_grass", "fern", "large_fern", "vine", "glow_lichen",
    "mangrove_roots", "mangrove_propagule", "packed_mud", "moss_carpet", "leaf_litter",
    "cocoa", "sugar_cane", "bamboo", "cactus", "lily_pad", "seagrass",
    "dead_bush", "brown_mushroom", "red_mushroom", "coal_ore", "iron_ore",
    "copper_ore", "gold_ore", "diamond_ore", "redstone_ore", "lapis_ore",
    "coal_block", "iron_block", "copper_block", "gold_block", "diamond_block",
    "white_bed", "red_bed",
)


class Session:
    """One RCON connection, reused: 300 commands over 300 connections is slow."""

    def __init__(self, host: str, port: int, password: str, timeout: float = 10.0) -> None:
        # F-126: erst den RCON-Lock holen — zwei gleichzeitige Verbindungen haben
        # sich gegenseitig die Antworten untergeschoben (falsche `execute if block`).
        self._lock = rcon.console_lock()
        self._lock.__enter__()
        try:
            self.sock = socket.create_connection((host, port), timeout=timeout)
            self.sock.settimeout(timeout)
            self.sock.sendall(rcon._pack(1, 3, password))
            request_id, _, _ = rcon._recv(self.sock)
            if request_id == -1:
                raise PermissionError("RCON authentication failed")
        except BaseException:
            self._lock.__exit__(None, None, None)
            raise

    def cmd(self, command: str) -> str:
        self.sock.sendall(rcon._pack(2, 2, command))
        _, _, payload = rcon._recv(self.sock)
        return payload

    def close(self) -> None:
        try:
            self.sock.close()
        finally:
            self._lock.__exit__(None, None, None)


def score(session: Session, command: str) -> int:
    session.cmd(f"scoreboard players set {PLAYER} {OBJECTIVE} 0")
    session.cmd(command)
    return read_score(session)


def read_score(session: Session) -> int:
    raw = session.cmd(f"scoreboard players get {PLAYER} {OBJECTIVE}")
    digits = [part for part in raw.replace("\n", " ").split() if part.lstrip("-").isdigit()]
    return int(digits[0]) if digits else 0


def probe(session: Session, x: int, y: int, z: int, block: str) -> tuple[bool, str]:
    """True/False plus the server's complaint — one RCON round-trip per predicate.

    `execute if block … run time query gametime` answers with the time when the
    predicate matches and with an empty payload when it does not; a rejected
    predicate ("Unknown block tag …") is returned as ``error`` so a typo can
    never look like "no match"/air (F-062).
    """
    raw = session.cmd(f"execute if block {x} {y} {z} {block} run time query gametime")
    text = (raw or "").strip()
    low = text.lower()
    if "unknown" in low or "expected" in low or "error" in low or "not a" in low:
        return False, text
    return "game time" in low, ""


def has_block(session: Session, x: int, y: int, z: int, block: str) -> bool:
    matched, _ = probe(session, x, y, z, block)
    return matched


def identify(session: Session, pos: tuple[int, int, int]) -> dict:
    """Names the block at ``pos`` via tag cascade (F-062: `data get block` is useless)."""
    x, y, z = pos
    result: dict = {"pos": [x, y, z], "id": None, "family": None, "tag": None,
                    "matches": [], "uncertain": True, "errors": []}

    for name in AIRS:
        matched, err = probe(session, x, y, z, f"minecraft:{name}")
        if err:
            result["errors"].append(f"minecraft:{name}: {err}")
        if matched:
            result.update(id=name, family="air", uncertain=False)
            return result

    for fluid in FLUIDS:
        matched, err = probe(session, x, y, z, f"minecraft:{fluid}")
        if err:
            result["errors"].append(f"minecraft:{fluid}: {err}")
        if not matched:
            continue
        level = None
        for candidate in range(9):
            hit, _ = probe(session, x, y, z, f"minecraft:{fluid}[level={candidate}]")
            if hit:
                level = candidate
                break
        result.update(id=fluid, family="fluid", uncertain=False,
                      matches=[fluid], level=level)
        return result

    for tag, members in TAG_CASCADE:
        matched, err = probe(session, x, y, z, f"#minecraft:{tag}")
        if err:
            result["errors"].append(f"#minecraft:{tag}: {err}")
            continue
        if not matched:
            continue
        hits = [m for m in members
                if probe(session, x, y, z, f"minecraft:{m}")[0]]
        if not hits:
            # A tag that matches but whose members all say no means the member
            # list is incomplete — that is an error, not "unknown block".
            result["errors"].append(f"#minecraft:{tag} matched, kein Mitglied benannt")
        result.update(family=tag, tag=f"#minecraft:{tag}", matches=hits,
                      id=hits[0] if hits else None, uncertain=not hits)
        if hits:
            result["id"] = hits[0]
        return result

    for family, members in MEMBER_CASCADE:
        hits = [m for m in members
                if probe(session, x, y, z, f"minecraft:{m}")[0]]
        if hits:
            result.update(id=hits[0], family=family, tag=None, matches=hits,
                          uncertain=False)
            return result

    hits = [m for m in EXPLICIT if probe(session, x, y, z, f"minecraft:{m}")[0]]
    if hits:
        result.update(id=hits[0], family="explicit", matches=hits, uncertain=False)
    return result


def identify_box(session: Session, low: tuple[int, int, int],
                 high: tuple[int, int, int]) -> dict:
    cells = []
    counts: dict[str, int] = {}
    for x in range(min(low[0], high[0]), max(low[0], high[0]) + 1):
        for y in range(min(low[1], high[1]), max(low[1], high[1]) + 1):
            for z in range(min(low[2], high[2]), max(low[2], high[2]) + 1):
                cell = identify(session, (x, y, z))
                cells.append(cell)
                key = cell["id"] or "unbekannt"
                counts[key] = counts.get(key, 0) + 1
    unknown = [c["pos"] for c in cells if c["id"] is None]
    errors = sorted({e for c in cells for e in c["errors"]})
    return {"box": [list(low), list(high)], "cells": len(cells), "by_block": counts,
            "unbekannt": unknown, "errors": errors}


def count_logs(session: Session, base: tuple[int, int, int], height: int,
               radius: int = 1) -> dict:
    """Counts log-family blocks around a reported tree base.

    The report names the base of the trunk; a 2x2 jungle trunk reaches one block
    sideways, so the probe looks at a (2*radius+1)^2 column from base to base+height.
    """
    x0, y0, z0 = base
    per_block: dict[str, int] = {}
    cells = []
    blocks = ["jungle_log", "oak_log", "spruce_log", "birch_log", "acacia_log",
              "dark_oak_log", "mangrove_log", "cherry_log", "pale_oak_log",
              "jungle_wood", "oak_wood", "spruce_wood", "birch_wood", "acacia_wood",
              "dark_oak_wood", "mangrove_wood", "cherry_wood", "pale_oak_wood",
              "crimson_stem", "warped_stem"]
    for dx in range(-radius, radius + 1):
        for dz in range(-radius, radius + 1):
            for dy in range(0, height + 1):
                x, y, z = x0 + dx, y0 + dy, z0 + dz
                for block in blocks:
                    if has_block(session, x, y, z, block):
                        per_block[block] = per_block.get(block, 0) + 1
                        cells.append([x, y, z])
                        break
    return {"base": list(base), "logs_left": sum(per_block.values()),
            "by_block": per_block, "cells": cells[:20]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logs", nargs="*", default=[],
                        help="tree bases as x,y,z (repeatable)")
    parser.add_argument("--at", nargs="*", default=[],
                        help="cells to identify as x,y,z (repeatable)")
    parser.add_argument("--box", nargs=6, type=int, default=None,
                        metavar=("X1", "Y1", "Z1", "X2", "Y2", "Z2"),
                        help="identify every cell in this box")
    parser.add_argument("--height", type=int, default=24)
    parser.add_argument("--radius", type=int, default=1)
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--password", default=None)
    args = parser.parse_args()

    # F-110: Host 127.0.0.1 ⇒ Dev-Port/-Passwort aus dem Repo-`.env`.
    args.host, args.port, args.password = rcon.target(args.host, args.port, args.password)

    session = Session(args.host, args.port, args.password)
    session.cmd(f"scoreboard objectives add {OBJECTIVE} dummy")

    if args.at or args.box:
        out: dict = {}
        if args.at:
            out["cells"] = [identify(session, _cell(spec)) for spec in args.at]
        if args.box:
            out["box"] = identify_box(session, tuple(args.box[:3]), tuple(args.box[3:]))
        session.close()
        print(json.dumps(out, indent=1, ensure_ascii=False))
        unknown = [c["pos"] for c in out.get("cells", []) if c["id"] is None]
        unknown += out.get("box", {}).get("unbekannt", [])
        return 2 if unknown else 0

    report = []
    for spec in args.logs:
        x, y, z = (int(part) for part in spec.split(","))
        report.append(count_logs(session, (x, y, z), args.height, args.radius))
    session.close()
    print(json.dumps({"trees": report, "logs_left_total": sum(t["logs_left"] for t in report)}, indent=1))
    return 0


def _cell(spec: str) -> tuple[int, int, int]:
    parts = [int(p) for p in spec.split(",")]
    if len(parts) != 3:
        raise SystemExit(f"Zelle muss x,y,z sein: {spec!r}")
    return parts[0], parts[1], parts[2]


def mcenv_port() -> str:
    import os
    return os.environ.get("AIBRAIN_RCON_PORT", "25575")


if __name__ == "__main__":
    raise SystemExit(main())
