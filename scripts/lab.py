#!/usr/bin/env python3
"""Hourly self-improvement lab for the AIBrain bot.

Each run picks one small, verifiable scenario, lets the agent play it on the
survival server, checks the outcome over RCON, and records the result. The
markdown progress file is regenerated from the run log, so what happened is
always traceable.

Usage:
  python3 scripts/lab.py --status
  python3 scripts/lab.py --next
  python3 scripts/lab.py --id mine-stone-pickaxe
  python3 scripts/lab.py --list
"""
from __future__ import annotations

import argparse
import json
import math
import re
import socket
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

import mcenv
from rcon import run
from serverlock import ServerBusy, server_lock

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "state"
RUNS = STATE / "runs.jsonl"
SERVER_DIR = mcenv.server_dir()
BOT = "AIBrain"
# Needed already while the scenario list is built: a check may read the log.
LOG = mcenv.log_path()


# --- rcon helpers ---------------------------------------------------------

def cmd(command: str, timeout: float = 15.0) -> str:
    try:
        _, port, password = mcenv.rcon_settings()
    except SystemExit as error:
        # No .env: `--status` and the unit tests must still work (OPS-6 AC2).
        return f"RCON error: {error}"
    try:
        return run("127.0.0.1", port, password, command, timeout)
    except Exception as error:  # noqa: BLE001
        return f"RCON error: {error}"


def online() -> bool:
    return "RCON error" not in cmd("list", timeout=5.0)


def inventory() -> dict[str, int]:
    raw = cmd(f"data get entity {BOT} Inventory")
    items: dict[str, int] = {}
    start = raw.find("[")
    end = raw.rfind("]")
    if start < 0 or end <= start:
        return items
    # Split the top-level list into brace-balanced entries: items with
    # components (damaged tools) contain nested braces, so a flat regex
    # would silently hide them and make checks report false failures.
    depth = 0
    entry: list[str] = []
    for char in raw[start + 1:end]:
        if char == "{":
            depth += 1
        if depth > 0:
            entry.append(char)
        if char == "}":
            depth -= 1
            if depth == 0:
                fragment = "".join(entry)
                entry = []
                match = re.search(r'id: "([^"]+)"', fragment)
                if match:
                    count = re.search(r"\bcount: (\d+)", fragment)
                    items[match.group(1)] = items.get(match.group(1), 0) + (
                        int(count.group(1)) if count else 1)
    return items


def position() -> tuple[float, float, float] | None:
    raw = cmd(f"data get entity {BOT} Pos")
    match = re.search(r"\[(-?[\d.]+)d, (-?[\d.]+)d, (-?[\d.]+)d\]", raw)
    return (float(match.group(1)), float(match.group(2)), float(match.group(3))) if match else None


def bot_status() -> tuple[bool, str]:
    """Is the lab's virtual player under control right now?

    Backlog 10: after a death (or a lost entity) every inventory/block check
    answered "none of minecraft:rotten_flesh, minecraft:bone", which reads like
    a scenario verdict although the bot simply was not there. `aibrain status`
    is the authority the harness drives the bot with, so its "Kein AIBrain
    aktiv" (or an unreachable RCON) means "bot offline", never "item missing".
    """
    out = " ".join(cmd("aibrain status").split())
    if "RCON error" in out or not out:
        return False, "aibrain status unreachable"
    if "Kein AIBrain aktiv" in out:
        return False, "Kein AIBrain aktiv"
    hp = re.search(r"HP ([\d.]+)", out)
    if hp and float(hp.group(1)) <= 0:
        return False, f"bot dead (HP {hp.group(1)})"
    return True, out[:160]


def offline_detail() -> str | None:
    online_now, detail = bot_status()
    return None if online_now else detail



def entity_near(entity_type: str, radius: int) -> bool:
    return condition(f"entity @e[type={entity_type},distance=..{radius}]")


def condition(expr: str) -> bool:
    """True when a vanilla `execute if <expr>` condition holds.

    `run say` is useless here: /say broadcasts to chat and returns no RCON
    feedback, so the old helpers answered False for every query (verified on
    2026-12-06 against a known air block). `time query gametime` answers over
    RCON and changes nothing, so it is the feedback carrier.
    """
    out = cmd(f"execute if {expr} run time query gametime")
    return "game time" in out


def block_is(x: int, y: int, z: int, block: str) -> bool:
    return condition(f"block {x} {y} {z} {block}")


def block_open(x: int, y: int, z: int) -> bool:
    """Air or cave air: a cell you can see the sky through."""
    return block_is(x, y, z, "minecraft:air") or block_is(x, y, z, "minecraft:cave_air")


# --- scenario checks ------------------------------------------------------

def check_items(*wanted: tuple[str, int]):
    def run_check() -> tuple[bool, str]:
        reason = offline_detail()
        if reason is not None:
            return False, f"bot offline ({reason}) — no inventory to judge"
        inv = inventory()
        missing = [f"{name}>={count} (have {inv.get(name, 0)})" for name, count in wanted
                   if inv.get(name, 0) < count]
        return (not missing, "all present" if not missing else "missing: " + ", ".join(missing))
    return run_check


def check_any_item(*names: str, minimum: int = 1):
    def run_check() -> tuple[bool, str]:
        reason = offline_detail()
        if reason is not None:
            return False, f"bot offline ({reason}) — no inventory to judge"
        inv = inventory()
        for name in names:
            if inv.get(name, 0) >= minimum:
                return True, f"{name} x{inv[name]}"
        return False, f"none of {', '.join(names)}"
    return run_check


# The inventory the bot had when the current scenario started. Production
# checks must judge the *gain*: with a persistent inventory the bot kept
# 18 string and 3 wooden swords from earlier runs, so "has a bow / has an
# ingot" was already true before it did anything (backlog 13, false PASS
# 2026-12-07 04:00: bow crafted after 2 steps from leftover string).
_START_INV: dict[str, int] = {}
_START_HP = -1.0


def check_gained(*wanted: tuple[str, int]):
    """Every listed item must have grown by <count> compared to the start."""
    def run_check() -> tuple[bool, str]:
        reason = offline_detail()
        if reason is not None:
            return False, f"bot offline ({reason}) — no inventory to judge"
        inv = inventory()
        missing = []
        for name, count in wanted:
            before = _START_INV.get(name, 0)
            gained = inv.get(name, 0) - before
            if gained < count:
                missing.append(f"{name} +{count} (start {before}, end {inv.get(name, 0)}, gained {gained})")
        return (not missing, "all gained" if not missing else "not gained: " + ", ".join(missing))
    return run_check


def check_gained_wood(minimum: int = 1):
    """At least <minimum> blocks of any log/plank/wood variant gained.

    The first version listed oak and dark oak only. The survival world is a
    spruce forest, so a run that chopped six spruce logs and crafted ten spruce
    planks failed the "wood" check while "sticks" and "sword" passed —
    measured 2026-12-07 23:47:03. A check that enumerates concrete ids tests
    the biome, not the behaviour.
    """
    def run_check() -> tuple[bool, str]:
        reason = offline_detail()
        if reason is not None:
            return False, f"bot offline ({reason}) — no inventory to judge"
        inv = inventory()
        gained = {name: count - _START_INV.get(name, 0)
                  for name, count in inv.items()
                  if name.endswith(("_log", "_planks", "_wood"))}
        total = sum(value for value in gained.values() if value > 0)
        detail = ", ".join(f"{name} +{value}" for name, value in sorted(gained.items()) if value > 0)
        if total >= minimum:
            return True, f"wood family +{total} ({detail})"
        return False, f"no wood gained ({detail or 'no log/plank stacks'})"
    return run_check


def check_gained_any(*names: str, minimum: int = 1):
    """At least one of the listed items must have grown by <minimum>."""
    def run_check() -> tuple[bool, str]:
        reason = offline_detail()
        if reason is not None:
            return False, f"bot offline ({reason}) — no inventory to judge"
        inv = inventory()
        for name in names:
            gained = inv.get(name, 0) - _START_INV.get(name, 0)
            if gained >= minimum:
                return True, f"{name} +{gained} (had {_START_INV.get(name, 0)})"
        detail = ", ".join(
            f"{name} +{inv.get(name, 0) - _START_INV.get(name, 0)}" for name in names)
        return False, f"gained none of {', '.join(names)} ({detail})"
    return run_check


# Log window of the current run. A tool's own answer only survives there (the
# agent's prose is not evidence), so checks read the task result JSON back.
_RUN_LOG_OFFSET = 0


def task_results_since(offset: int, prefix: str) -> list[dict]:
    """Parsed JSON of every finished task whose status starts with `prefix`.

    Log lines look like
    ``Task finished: fish[5 cast(s), bobber out] -> OK {"ok":true,...}``.
    Only lines written after `offset` belong to the current run.
    """
    try:
        with LOG.open("r", encoding="utf-8", errors="replace") as handle:
            handle.seek(offset)
            text = handle.read()
    except OSError:
        return []
    results = []
    for line in text.splitlines():
        if "Task finished: " not in line:
            continue
        rest = line.split("Task finished: ", 1)[1]
        status, _, outcome = rest.partition(" -> ")
        if not status.startswith(prefix):
            continue
        start = outcome.find("{")
        if start < 0:
            continue
        try:
            payload = json.loads(outcome[start:])
        except json.JSONDecodeError:
            continue
        if isinstance(payload, dict):
            results.append(payload)
    return results


def check_fish_tool_report():
    """A successful fishing task must report its catch, not fish_caught:0.

    Measured 2026-12-07 12:33: the task answered `fish_caught:0` while the cod
    was already in the inventory, so the inventory check alone cannot catch
    that regression. 21:05:44 at the same pool the fix reported
    `fish_caught:1`; this check keeps the two in sync.
    """
    results = task_results_since(_RUN_LOG_OFFSET, "fish[")
    if not results:
        return False, "no finished fish task in this run's log window"
    successful = [result for result in results if result.get("ok")]
    counts = [int(result.get("fish_caught", 0)) for result in successful]
    detail = f"fish_caught={max(counts) if counts else 0} in {len(results)} call(s)"
    if len(successful) != len(results):
        detail += f", {len(results) - len(successful)} failed"
    return bool(counts) and max(counts) >= 1, detail


def check_planted_wheat():
    """The bot must have planted a seed, not just picked a ripe plant.

    Measured 2026-12-10 21:09: farm-wheat "passed" with wheat +1 although the
    bot harvested a crop that an earlier run had left at 577,104,577 — the
    inventory delta alone cannot tell growing from picking. The first version
    of this check looked for ``"block":"minecraft:wheat"`` on ``use_block`` and
    never matched (measured 21:22): a right-click reports the *clicked* block,
    so planting reads ``block=minecraft:farmland, changed=false`` while the
    young crop lands one block above. The proof is therefore two lines: a
    successful seed right-click on farmland *and* a later scan that shows
    ``minecraft:wheat[age=0]`` (the setup removes every wheat in ±16, so a
    young plant can only be the bot's).
    """
    def run_check() -> tuple[bool, str]:
        lines = log_lines_since(_RUN_LOG_OFFSET)
        seed_clicks = [line for line in lines
                       if "use_block ok" in line and '"block":"minecraft:farmland"' in line
                       and "minecraft:wheat_seeds" in line]
        # CMP-7: planting may now go through the farm_plot macro skill, which logs
        # `Skill farm_plot ok after 0 ms: {"ok":true,...,"planted":N,...}` (or the
        # LLM tool form `Tool farm_plot {...} -> ... "planted":N`). A positive
        # planted count is the seed-on-farmland proof of the new path.
        farm_plot = [line for line in lines
                     if "farm_plot" in line and '"planted":' in line
                     and re.search(r'"planted":\s*[1-9]', line)]
        young = [line for line in lines
                 if '"filter":"minecraft:wheat"' in line
                 and '"state":"minecraft:wheat[age=0]"' in line]
        if not seed_clicks and not farm_plot:
            return False, "no seed right-click or farm_plot planting in this run's log window"
        if not young:
            return False, (f"{len(seed_clicks)} seed right-click(s), {len(farm_plot)} farm_plot "
                           "planting(s), but no scan ever showed wheat[age=0] — nothing was planted")
        pos = young[-1].split('"pos":[', 1)[1].split("]", 1)[0] if '"pos":[' in young[-1] else "?"
        how = f"{len(farm_plot)} farm_plot" if farm_plot else f"{len(seed_clicks)} seed right-click(s)"
        return True, f"{how}, wheat[age=0] seen at {pos}"
    return run_check


def check_no_mob(entity_type: str, radius: int):
    def run_check() -> tuple[bool, str]:
        near = entity_near(entity_type, radius)
        return (not near, "none nearby" if not near else f"{entity_type} still within {radius}")
    return run_check


def check_position_moved(start: tuple[float, float, float] | None, minimum: float):
    def run_check() -> tuple[bool, str]:
        now = position()
        if now is None or start is None:
            return False, "position unknown"
        moved = ((now[0] - start[0]) ** 2 + (now[2] - start[2]) ** 2) ** 0.5
        return moved >= minimum, f"moved {moved:.1f} blocks"
    return run_check


# `aibrain status` prints "| Last OK 18:28:26 {...}": the timestamp sits between
# the word and the JSON, so a pattern without it silently never matched (the
# tall-tree run at 18:28 was correct but the check reported "no JSON").
RESULT_PATTERN = re.compile(r"\| Last (?:OK|FAIL)(?: \d{2}:\d{2}:\d{2})? (\{.*\})")


def last_skill_result() -> dict | None:
    """The skill JSON from `aibrain status` (none when the last task was an LLM run)."""
    raw = cmd("aibrain status")
    match = RESULT_PATTERN.search(raw)
    if not match:
        return None
    try:
        return json.loads(match.group(1))
    except json.JSONDecodeError:
        return None


def check_skill_report(skill: str, wanted: int):
    """AC7/AC8: the skill's own JSON says it is done without floating logs."""
    def run_check() -> tuple[bool, str]:
        payload = last_skill_result()
        if not payload or payload.get("skill") != skill:
            return False, f"no {skill} JSON in aibrain status"
        gained = int(payload.get("gained", 0))
        floating = payload.get("floating_logs_left")
        detail = (f"gained {gained}/{wanted}, ok={payload.get('ok')}, "
                  f"floating={floating}, trees={payload.get('trees_felled')} fell / "
                  f"{payload.get('trees_abandoned')} abandoned, "
                  f"columns={payload.get('columns_built')} built / {payload.get('column_left')} left")
        ok = bool(payload.get("ok")) and gained >= wanted and floating == 0
        return ok, detail
    return run_check


def check_interrupts(minimum: int = 1):
    """TOK-3 AC2: the skill JSON counted a reflex during its run."""
    def run_check() -> tuple[bool, str]:
        payload = last_skill_result()
        if not payload or payload.get("skill") != "gather_wood":
            return False, "no gather_wood JSON in aibrain status"
        interrupts = int(payload.get("interrupts", 0))
        return interrupts >= minimum, f"interrupts={interrupts}, gained={payload.get('gained')}"
    return run_check


def check_tag_gone(tag: str):
    """Independent world probe: the tagged mob is no longer alive."""
    def run_check() -> tuple[bool, str]:
        raw = cmd(f"execute if entity @e[tag={tag}]")
        gone = "Test failed" in raw or "No entity was found" in raw
        return gone, raw.strip()[:80]
    return run_check


def check_logs_cleared(x1: int, y1: int, z1: int, x2: int, y2: int, z2: int,
                       block: str = "minecraft:spruce_log"):
    """Independent world probe: count logs left in the trunk box, then clear them."""
    def run_check() -> tuple[bool, str]:
        raw = cmd(f"fill {x1} {y1} {z1} {x2} {y2} {z2} minecraft:air replace {block}")
        match = re.search(r"Successfully filled (\d+) block", raw)
        left = int(match.group(1)) if match else 0
        return left == 0, f"{left} {block} left in {x1},{y1},{z1}..{x2},{y2},{z2} ({raw.strip()[:60]})"
    return run_check


def check_alive():
    def run_check() -> tuple[bool, str]:
        online_now, detail = bot_status()
        if not online_now:
            return False, f"bot offline ({detail})"
        match = re.search(r"HP ([\d.]+)", detail)
        if not match:
            return False, "no HP in aibrain status"
        hp = float(match.group(1))
        return hp > 0, f"HP {hp:g}"
    return run_check


def zombies_within(radius: int) -> bool:
    """Any zombie within <radius> of the bot (the selector is at the bot, not
    at the RCON origin — `execute if entity` alone is evaluated elsewhere)."""
    out = cmd(f"execute at {BOT} if entity @e[type=minecraft:zombie,distance=..{radius}] "
              "run time query gametime")
    return "game time" in out


def zombie_distance_detail() -> str:
    for radius in (4, 8, 12, 16, 20, 24, 32):
        if zombies_within(radius):
            return f"nearest zombie <= {radius}"
    return "no zombie within 32"


def check_flee(ground_y: float, min_distance: float = 16.0, pillar_blocks: int = 3):
    """TOK-3 AC4: after the observation window the bot is alive and either
    every zombie is farther than <min_distance> or it stands <pillar_blocks>
    above the platform on a pillar (block under the feet is solid)."""
    def run_check() -> tuple[bool, str]:
        online_now, detail = bot_status()
        if not online_now:
            return False, f"bot offline ({detail})"
        now = position()
        if now is None:
            return False, "position unknown"
        far = not zombies_within(int(min_distance))
        height = now[1] - ground_y
        standing_on_block = not block_open(math.floor(now[0]), math.floor(now[1]) - 1,
                                           math.floor(now[2]))
        pillar = height >= pillar_blocks and standing_on_block
        hp = re.search(r"HP ([\d.]+)", detail)
        text = (f"HP {hp.group(1) if hp else '?'} · y={now[1]:.1f} ({height:+.0f} über Boden) · "
                f"{zombie_distance_detail()} · pillar={'yes' if pillar else 'no'}")
        return far or pillar, text
    return run_check


def check_hp_start(max_hp: float):
    """The setup really hurt the bot. Without this, a refused `damage` would
    leave it at 20 HP, it would kill the zombies and AC4 would pass on a run
    that never tested fleeing (measured 20:06)."""
    def run_check() -> tuple[bool, str]:
        if _START_HP < 0:
            return False, "start HP unknown"
        return _START_HP <= max_hp, f"start HP {_START_HP:g} (wanted <= {max_hp:g})"
    return run_check


def log_lines_since(offset: int) -> list[str]:
    try:
        with LOG.open("r", encoding="utf-8", errors="replace") as handle:
            handle.seek(offset)
            return handle.read().splitlines()
    except OSError:
        return []


def check_no_death():
    """A death and the auto-respawn that follows would fake a survived AC4 run:
    measured 20:27 the bot fell off the platform, respawned at 20 HP far away
    from the zombies and the "distance > 16" check passed. The server names the
    death explicitly ("Virtual player 'AIBrain' died: …")."""
    def run_check() -> tuple[bool, str]:
        deaths = [line for line in log_lines_since(_RUN_LOG_OFFSET)
                  if "died:" in line and "'AIBrain'" in line]
        if deaths:
            return False, f"{len(deaths)} death(s) in this run: {deaths[0].split('died:')[-1].strip()[:60]}"
        return True, "no death in this run"
    return run_check


# --- in-run sampling (AC5: food must never drop below 6 while working) ------
_SAMPLES: list[dict] = []
_SAMPLE_STOP = threading.Event()
# 5 samples/s: the EAT reflex reaches food 14 and eats within ~550 ms, so a
# 1 s cadence missed the crossing (measured 21:16: EAT fired, sampler min 15).
_SAMPLE_INTERVAL_S = 0.2


def _sample_survival() -> dict:
    food_raw = cmd(f"data get entity {BOT} foodLevel")
    food_match = re.search(r"data: (-?\d+)", food_raw)
    hp_raw = cmd(f"data get entity {BOT} Health")
    hp_match = re.search(r"data: ([\d.]+)f", hp_raw)
    inv = inventory()
    return {"t": time.time(),
            "food": int(food_match.group(1)) if food_match else -1,
            "hp": float(hp_match.group(1)) if hp_match else -1.0,
            "bread": inv.get("minecraft:bread", 0)}


def _monitor_loop(kind: str) -> None:
    while not _SAMPLE_STOP.is_set():
        try:
            if kind == "hunger":
                _SAMPLES.append(_sample_survival())
        except Exception as error:  # noqa: BLE001 — a monitor must never kill the run
            print(f"  … monitor error: {error}")
        _SAMPLE_STOP.wait(_SAMPLE_INTERVAL_S)


def check_hunger(min_food: int = 6, eat_food: int = 14, window_s: float = 15.0):
    """TOK-3 AC5: bread fell within <window_s> after food first reached
    <eat_food>, and food never dropped below <min_food> during the run."""
    def run_check() -> tuple[bool, str]:
        if not _SAMPLES:
            return False, "no samples taken"
        foods = [sample["food"] for sample in _SAMPLES if sample["food"] >= 0]
        low = min(foods) if foods else -1
        first_low = next((sample for sample in _SAMPLES if 0 <= sample["food"] <= eat_food), None)
        if first_low is None:
            return False, (f"food never reached {eat_food} (min {low}) — "
                           f"{len(_SAMPLES)} samples")
        base = first_low["bread"]
        ate = next((sample for sample in _SAMPLES
                    if sample["t"] >= first_low["t"] and sample["bread"] < base), None)
        if ate is None:
            return False, (f"no bread eaten after food {first_low['food']} "
                           f"(bread stayed {base}, min food {low})")
        delay = ate["t"] - first_low["t"]
        ok = delay <= window_s and low >= min_food
        return ok, (f"food {first_low['food']} at first low, bread {base}->{ate['bread']} "
                    f"after {delay:.1f}s, min food {low} in {len(_SAMPLES)} samples")
    return run_check



def check_shelter():
    """Roof closed above the head, three of four walls closed, and built above ground.

    One open side is allowed: the task asks for one entrance that can be
    closed, and a doorway does not let rain or daylight onto your head.
    The cell above the roof must be open air — otherwise the bot merely dug
    itself into a hillside, which the 07:41 run proved can satisfy a roof and
    wall check without a single block being placed.
    """
    def run_check() -> tuple[bool, str]:
        now = position()
        if now is None:
            return False, "position unknown"
        x, y, z = math.floor(now[0]), math.floor(now[1]), math.floor(now[2])
        roof = not block_open(x, y + 2, z)
        sky = block_open(x, y + 3, z)
        directions = (("W", -1, 0), ("E", 1, 0), ("N", 0, -1), ("S", 0, 1))
        closed = [name for name, dx, dz in directions if not block_open(x + dx, y + 1, z + dz)]
        ok = roof and sky and len(closed) >= 3
        return ok, (f"roof={'closed' if roof else 'open'} at {x},{y + 2},{z} · "
                    f"above roof={'open' if sky else 'buried'} · "
                    f"walls closed {len(closed)}/4 ({','.join(closed) or '-'})")
    return run_check


# --- scenarios ------------------------------------------------------------

SCENARIOS: list[dict] = [
    {
        "id": "wood-to-sword",
        "title": "Stämme per Hand → Holzschwert",
        "goal": "Ohne Hilfsmittel 6 Stämme abbauen und daraus ein Holzschwert craften.",
        "task": "Play legitimately with no cheats: chop 6 logs by hand, craft planks, a crafting table, "
                "sticks and a wooden sword. Report exact inventory counts.",
        "checks": [("sticks", check_gained(("minecraft:stick", 4))),
                   ("sword", check_gained_any("minecraft:wooden_sword", "minecraft:stone_sword")),
                   ("wood", check_gained_wood())],
        "timeout": 900,
    },
    {
        "id": "wooden-pickaxe-stone",
        "title": "Holzspitzhacke → 5 Stein",
        "goal": "Holzspitzhacke craften und damit 5 Bruchstein abbauen (Werkzeugpflicht verstehen).",
        "task": "Craft a wooden pickaxe (3 planks + 2 sticks) and mine 5 stone blocks into cobblestone. "
                "If you lack wood, chop a tree first. Report the cobblestone count.",
        # Clean start: the scenario measures *gaining* a wooden pickaxe. Without
        # a reset the bot inherits a pickaxe from a previous run and mines stone
        # without crafting one, so the check fails on a mod that works fine
        # (measured 2026-12-09 04:39 on 26.4: "+0 pickaxe, cobblestone all gained").
        "start_inventory": {},
        "checks": [("pickaxe", check_gained_any("minecraft:wooden_pickaxe")),
                   ("cobblestone", check_gained(("minecraft:cobblestone", 5)))],
        "timeout": 1200,
    },
    {
        "id": "shelter-night",
        "title": "Unterschlupf bauen",
        "goal": "Eine 3×3-Hütte mit Wänden und Dach bauen und die Nacht darin überleben.",
        "task": "The ground under you is flat. Build a hollow shelter around yourself with ONE build_box call: "
                "x1={x1} y1={y1} z1={z1} x2={x2} y2={y2} z2={z2} block=minecraft:dirt hollow=true door=s. "
                "Do not dig. If it refuses, read the reason and fix it. After the shell is closed, walk in "
                "through the door and stand on the middle cell {x} {y} {z}, then stay there — the door "
                "cell itself does not count as inside.",
        "setup": ["time set night",
                  "execute at AIBrain run fill ~-4 ~-1 ~-4 ~4 ~-1 ~4 minecraft:dirt",
                  "execute at AIBrain run fill ~-4 ~ ~-4 ~4 ~3 ~4 minecraft:air"],
        "checks": [("alive", check_alive()), ("shelter", check_shelter())],
        # The shell needs 21 blocks: 34 shell cells of a 3x4x3 minus the four
        # doorway cells minus the nine floor cells that setup already fills. The
        # inventory survives runs, so without a reset the hut is built from
        # whatever the previous scenario left behind — measured 2026-12-07:
        # bow-from-spider left 24 sticks and no dirt.
        "start_inventory": {"minecraft:dirt": 64},
        "timeout": 1200,
    },
    {
        "id": "kill-zombie-drops",
        "title": "Zombie töten und Drops holen",
        "goal": "Einen Zombie im Nahkampf besiegen und den Drop einsammeln.",
        "task": "Wait for or find a hostile zombie/skeleton, kill it in melee, and collect its drop. "
                "Report the drops you carry.",
        "setup": ["gamerule spawn_monsters true", "difficulty normal", "time set night"],
        "checks": [("drops", check_gained_any("minecraft:rotten_flesh", "minecraft:bone"))],
        "timeout": 1200,
    },
    {
        "id": "torch-light",
        "title": "Kohle, Stöcke, Fackeln",
        "goal": "Kohle abbauen und daraus 4 Fackeln craften und setzen.",
        "task": "Mine coal ore (needs a pickaxe), craft 4 torches (coal + stick) and place two of them.",
        "checks": [("torch", check_gained_any("minecraft:torch", minimum=2))],
        "timeout": 1500,
    },
    {
        "id": "furnace-smelt",
        "title": "Ofen bauen und Erz schmelzen",
        "goal": "Ofen craften, Erz abbauen und zu Barren schmelzen.",
        "task": "Craft a furnace, mine iron ore with a stone pickaxe, smelt it into an iron ingot and "
                "report the ingot count.",
        "checks": [("ingot", check_gained_any("minecraft:iron_ingot"))],
        "timeout": 1800,
    },
    {
        "id": "bow-from-spider",
        "title": "Bogen aus Spinnenseide",
        "goal": "Spinnen töten, Faden sammeln und daraus einen Bogen craften.",
        "task": "Three spiders are close by. Kill them in melee with the attack tool "
                "(attack {\"target\":\"minecraft:spider\"}) until you have 3 string, then craft a bow "
                "(3 string + 3 sticks). Do not dig for spiders and do not run away. "
                "Report your bow and arrow counts.",
        # Deterministic start on the meadow (same cell as charcoal-torch): the
        # run used to inherit the previous scenario's hole (2026-12-09 05:54:
        # 596,96,596 underground) and burned 40 steps digging for spiders that
        # cannot spawn there. spawn_monsters has to be true — an interrupted
        # reflex scenario left the gamerule false on 26.4, which made every
        # run since report 0 spiders (checked 2026-12-09 07:10).
        # 2026-12-10: a crafting table is provided like in fish-with-rod — the
        # check is the bow, and without logs the table was an extra wood chain
        # (the 06:01 run burned all 40 steps digging). A fourth spider gives
        # margin because a spider drops 0-2 string and the bow needs 3.
        "setup": ["tp AIBrain 570.5 110 602.5", "gamerule spawn_monsters true", "difficulty normal", "time set night",
                  'execute at AIBrain run summon minecraft:spider ~2 ~ ~2 {Tags:["bow_spider"],PersistenceRequired:1b}',
                  'execute at AIBrain run summon minecraft:spider ~-2 ~ ~-2 {Tags:["bow_spider"],PersistenceRequired:1b}',
                  'execute at AIBrain run summon minecraft:spider ~0 ~ ~3 {Tags:["bow_spider"],PersistenceRequired:1b}',
                  'execute at AIBrain run summon minecraft:spider ~-3 ~ ~0 {Tags:["bow_spider"],PersistenceRequired:1b}'],
        "teardown": ["kill @e[tag=bow_spider]"],
        "checks": [("bow", check_gained_any("minecraft:bow"))],
        "start_inventory": {"minecraft:stick": 8, "minecraft:wooden_sword": 1,
                            "minecraft:crafting_table": 1},
        "timeout": 1800,
    },
    {
        "id": "fish-with-rod",
        "title": "Angel bauen und fischen",
        "goal": "Angelrute craften und einen Fisch fangen.",
        "task": "You stand at the edge of a small water pool and carry sticks, string and a crafting table. "
                "Place the crafting table, craft a fishing rod (3 sticks + 2 string) and catch at least one "
                "fish. If fish reports that a cast landed outside water, move one block toward the pool and "
                "call fish again. Report what you caught.",
        "checks": [("fish", check_gained_any("minecraft:cod", "minecraft:salmon",
                                             "minecraft:tropical_fish", "minecraft:pufferfish")),
                   # The inventory check passes even when the tool reported 0
                   # (backlog 23), so the task's own JSON is checked too.
                   ("fish_tool", check_fish_tool_report)],
        # Test setup (documented, no /give): the spawn area at 600,101,600 is a solid
        # mountain — no spider/cobweb within 128 blocks, no cave_air within 16, nearest
        # river biome 409 blocks away (run 2026-12-07 11:17). Water only exists in cave
        # pools; the bot cannot navigate there from the surface without digging a shaft
        # in which every cast lands on the floor (runs 11:57 and 12:26). The tp puts it
        # on a verified dry cell (619,59,590: air above solid, water at 620,59,589/588
        # and 620,58,590). Sticks/string/table replace wood and spider gathering, which
        # is covered by wood-to-sword and bow-from-spider; crafting the rod itself is
        # still part of this scenario.
        "setup": ["tp AIBrain 619.5 59 590.5"],
        "start_inventory": {"minecraft:stick": 8, "minecraft:wooden_sword": 1,
                            "minecraft:string": 2, "minecraft:crafting_table": 1},
        "timeout": 1800,
    },
    {
        "id": "farm-wheat",
        "title": "Weizen anbauen",
        "goal": "Feldfrüchte ernten, Samen pflanzen und Weizen ernten.",
        "task": "Farm the plot right next to you. A ready 2x3 field sits at y=100: grass "
                "blocks at x=601,z=599..601 and x=603,z=599..601 with a water row at "
                "x=602,z=599..601, so tilled farmland stays moist. "
                "Do it in this order: (1) earn seeds — break short grass with mine_nearest "
                "minecraft:short_grass until you hold at least 6 wheat_seeds (a patch of short "
                "grass is west of you). (2) Till and sow the whole field in one go with the "
                "farm_plot tool — it needs the wooden hoe and the wheat_seeds in your inventory. "
                "Call it once per column with these exact arguments: "
                "farm_plot x1=601 z1=599 x2=601 z2=601 crop=wheat and then "
                "farm_plot x1=603 z1=599 x2=603 z2=601 crop=wheat. It reports planted cells; if a "
                "cell is skipped it names the reason. Do not walk onto the field. (3) "
                "scan_blocks block=minecraft:wheat to confirm six young plants (age=0). "
                "(4) Wait: keep scanning until the wheat reads age=7, then harvest the six "
                "mature plants with mine_block and report how much wheat you got. If a farm_plot "
                "call reports a missing item, get that item first and call farm_plot again.",
        # Test setup (documented, no /give, no /summon): crop growth is driven by
        # random ticks. At the vanilla rate (3) a single wheat plant needs roughly
        # 7 x 30 min on dry farmland — far beyond the run timeout, and the nearest
        # open water is 409 blocks away (BACKLOG 24), so the "near water" wording
        # was removed. random_tick_speed only accelerates the *waiting*; the bot still
        # has to get seeds, clear the plant, till, plant and harvest. 26.3 renamed the
        # gamerule to snake_case: "gamerule randomTickSpeed 120" fails with
        # "Incorrect argument" and changes nothing (measured 2026-12-07 15:14).
        #
        # 2026-12-10: this speed also decays dry farmland before a second tool call
        # can plant on it — farmland at 588,105,563 turned at 21:04:32 was dirt
        # again by 21:04:35 ("use_block … block minecraft:dirt"), so the scenario
        # could never pass; its one "PASS" (21:09) harvested an old crop. Fix: a
        # 1-deep water strip three blocks east hydrates the plot (water within 4
        # blocks keeps farmland), so tilling survives random ticks like in vanilla.
        "teardown": ["gamerule random_tick_speed 3"],
        # Reproducible start (BACKLOG 7): only the tool the scenario is about.
        # The seeds must still be earned by breaking short grass, which keeps the
        # "get seeds" step in the test; before this the runs inherited whatever
        # the previous task had left in the backpack. The spawn meadow had lost
        # every short-grass cell after repeated runs (measured 2026-12-09 07:16:
        # none within 16 blocks, nearest 28 away and behind a stuck walk), so the
        # setup re-seeds the immediate area with short grass (air cells only).
        # Leftover wheat from earlier runs is removed, otherwise wheat +1 proves
        # nothing (see check_planted_wheat).
        "setup": ["tp AIBrain 600.5 101 600.5",
                  # Deterministic field (world-independent): two 1x3 grass strips either side
                  # of a central water row at y=100 — exactly the geometry the task names.
                  # The fair world-survival copy has stone/snow east of spawn, so the old
                  # "fill water where grass_block" line silently did nothing (probe 2026-12-10
                  # 23:49: grass=True at 601, stone+snow at 603). Build the field explicitly.
                  "fill 601 100 599 601 100 601 minecraft:grass_block",
                  "fill 603 100 599 603 100 601 minecraft:grass_block",
                  "fill 602 100 599 602 100 601 minecraft:water",
                  "fill 601 101 599 603 102 601 minecraft:air",
                  # A solid short-grass patch west of the bot, so seeds are still earned by
                  # breaking grass (the "get seeds" step stays part of the test).
                  "fill 594 100 596 599 100 604 minecraft:grass_block",
                  "fill 594 101 596 599 102 604 minecraft:air",
                  "fill 594 101 596 599 101 604 minecraft:short_grass",
                  "execute at AIBrain run fill ~-16 ~-4 ~-16 ~16 ~6 ~16 minecraft:air replace minecraft:wheat",
                  "gamerule random_tick_speed 120"],
        "start_inventory": {"minecraft:wooden_hoe": 1},
        "checks": [("wheat", check_gained_any("minecraft:wheat")),
                   # A ripe plant left by an earlier run must not count as farming.
                   ("planted", check_planted_wheat())],
        "timeout": 2400,
    },
    {
        "id": "bread-from-wheat",
        "title": "Brot backen",
        "goal": "Drei Weizen anbauen und daraus ein Brot craften.",
        "task": "You carry a hoe, three wheat seeds and a crafting table. Till three grass blocks "
                "with air directly above them, plant one seed on each, wait for the wheat to grow "
                "and harvest three ripe plants (scan_blocks shows age; ripe is age=7). Then place "
                "the crafting table and craft bread from the three wheat. Report the bread count.",
        # Same documented test setup as farm-wheat: growth is only accelerated in
        # time (random_tick_speed), no items are granted. Without the acceleration
        # three wheat plants need over an hour. Keep both scenarios on the same
        # mechanic so a regression in tilling shows up in either.
        # The teleport moves the bot out of the crater around the world spawn
        # (602,101,603), where the 15:39 run got stuck on a 1-block diagonal
        # (BACKLOG 18). The destination was verified per RCON before use:
        # grass blocks at 570/571,109,602 and 570,109,603 with air above.
        "setup": ["tp AIBrain 570.5 110 602.5", "gamerule random_tick_speed 120"],
        "teardown": ["gamerule random_tick_speed 3"],
        "start_inventory": {"minecraft:wooden_hoe": 1, "minecraft:wheat_seeds": 3,
                            "minecraft:crafting_table": 1},
        "checks": [("bread", check_gained_any("minecraft:bread"))],
        "timeout": 2400,
    },
    {
        "id": "charcoal-torch",
        "title": "Holzkohle und Fackeln",
        "goal": "Ofen aus Bruchstein bauen, Holz zu Holzkohle schmelzen und daraus Fackeln craften.",
        "task": "You carry 8 cobblestone, 3 oak logs and a crafting table. Do it all legitimately: "
                "craft a furnace from the 8 cobblestone, place it on a solid block next to you, open it "
                "with use_block, deposit one oak log plus fuel (craft planks from another log; planks "
                "burn as fuel), wait for the log to turn into charcoal, withdraw the charcoal, then "
                "craft sticks and 4 torches from charcoal + stick, and place two torches. Report the "
                "charcoal and torch counts.",
        # The check counts only the torches: charcoal is an intermediate that
        # the torch craft consumes, so "charcoal +1 at the end" can never hold
        # in a successful run (measured 18:35: charcoal +0, torch +2 — the bot
        # had done the whole chain). Placing two of the four crafted torches
        # leaves two in the inventory, so +2 proves both steps.
        # Test setup (documented, no /give, no /summon): the smelting chain
        # itself is the test. Mining cobblestone and chopping wood are already
        # covered by wooden-pickaxe-stone and wood-to-sword, so the raw input
        # is provided like in bread-from-wheat. The teleport uses the same
        # verified meadow cell as bread-from-wheat (grass at 570,109,602/603,
        # air above); the fills flatten a 5x5 area and clear three blocks of
        # air, because the meadow slopes into a spruce ravine where the bot
        # fell into a two-high gap and looped on an impossible step-up
        # (18:23, BACKLOG 26).
        "setup": ["tp AIBrain 570.5 110 602.5",
                  "execute at AIBrain run fill ~-2 ~-1 ~-2 ~2 ~-1 ~2 minecraft:dirt",
                  "execute at AIBrain run fill ~-2 ~ ~-2 ~2 ~2 ~2 minecraft:air"],
        "start_inventory": {"minecraft:cobblestone": 8, "minecraft:oak_log": 3,
                            "minecraft:crafting_table": 1},
        "checks": [("torch", check_gained_any("minecraft:torch", minimum=2))],
        "timeout": 1800,
    },
    {
        "id": "tall-tree",
        "title": "20-Block-Stamm fällen (Säule aus Füllmaterial)",
        "goal": "Einen 2x2-Stamm über 20 Blöcke vollständig fällen, ohne schwebende Stämme, "
                "obwohl die oberen Stämme außer Reichweite sind.",
        # Direct skill call, no LLM (TOK-2): the whole point of this scenario is
        # that the pillar is deterministic. The story's AC8 asks for
        # floating_logs_left == 0 plus an independent block probe.
        "tool": 'gather_wood {"count":10,"radius":8}',
        # Test setup (documented, no /give to the agent): a 2x2x20 spruce trunk on
        # a dirt platform in the air at 640,120,560, one natural leaf for the
        # tree test, and 64 dirt as the only filler. The platform keeps the test
        # independent of terrain; coordinates were probed as air first.
        "setup": ["fill 636 119 556 645 119 565 minecraft:dirt",
                  "fill 635 120 555 646 146 566 minecraft:air",
                  "fill 640 120 560 641 139 561 minecraft:spruce_log",
                  "setblock 643 123 563 minecraft:spruce_leaves[persistent=false]",
                  "tp AIBrain 638.5 120 560.5"],
        "start_inventory": {"minecraft:dirt": 64},
        "checks": [("skill", check_skill_report("gather_wood", 10)),
                   ("cleared", check_logs_cleared(640, 120, 560, 641, 139, 561))],
        "timeout": 1500,
    },
    {
        "id": "wood-under-attack",
        "title": "Holzfällen unter Zombie-Angriff (TOK-3 Reflex)",
        "goal": "Zwei Bäume fällen, während ein Zombie angreift: der Bot kämpft zuerst, "
                "arbeitet danach weiter und meldet interrupts >= 1.",
        # Direct skill call, no LLM (TOK-2/TOK-3 AC2): the reflex layer, not the
        # agent loop, has to answer the attack. The zombie has 60 HP and starts
        # seven blocks away, so the fight lands inside the wood run and the
        # interruption is measurable instead of ending before the skill starts.
        "tool": 'gather_wood {"count":6,"radius":8}',
        # Test setup (documented, no /give to the agent): a flat dirt platform
        # with two natural oak trees, natural mob spawning off so only the
        # tagged zombie is in play, night so it does not burn.
        # 26.3 renamed the gamerules to snake_case; the monster toggle is
        # `spawn_monsters` (measured: doMobSpawning/do_mob_spawning are rejected).
        "setup": ["gamerule spawn_monsters false", "difficulty normal", "time set midnight",
                  "fill 630 119 550 651 119 571 minecraft:dirt",
                  "fill 629 120 549 652 135 572 minecraft:air",
                  "fill 640 120 560 640 123 560 minecraft:oak_log",
                  "setblock 641 124 560 minecraft:oak_leaves[persistent=false]",
                  "fill 644 120 563 644 123 563 minecraft:oak_log",
                  "setblock 645 124 563 minecraft:oak_leaves[persistent=false]",
                  "tp AIBrain 640.5 120 560.5",
                  'summon minecraft:zombie 644.5 120 565.5 {Tags:["reflex_target"],'
                  'PersistenceRequired:1b,Attributes:[{id:"minecraft:max_health",base:60}],Health:60f}'],
        "teardown": ["kill @e[tag=reflex_target]", "gamerule spawn_monsters true",
                     "difficulty peaceful", "time set day"],
        "start_inventory": {"minecraft:stone_sword": 1},
        "checks": [("skill", check_skill_report("gather_wood", 6)),
                   ("interrupts", check_interrupts(1)),
                   ("zombie_gone", check_tag_gone("reflex_target")),
                   ("alive", check_alive())],
        "timeout": 1500,
    },
    {
        "id": "flee-low-hp",
        "title": "Flucht auf 6 HP vor drei Zombies (TOK-3 AC4)",
        "goal": "Mit 6 HP und drei Zombies bei ~5 Blöcken: fliehen oder eine Säule bauen "
                "und nach 60 s noch leben.",
        # AC4 asks for a snapshot after 60 s, not a finished skill: the task is
        # cut when the observation window ends. Direct skill call, no LLM.
        "tool": 'gather_wood {"count":10,"radius":8}',
        # Test setup (documented, no /give to the agent): a 17x17 dirt platform
        # with two trees, natural spawning off, night. The filler (32 dirt) is
        # what the story allows for the pillar fallback; the sword is what a
        # player would carry. The damage type matters: `damage … 14` (generic)
        # is refused as "Target is invulnerable", `player_attack` lands.
        # settle_s: a fresh spawn is invulnerable for a moment (measured 20:09).
        "settle_s": 3,
        "setup": ["gamerule spawn_monsters false", "difficulty normal", "time set midnight",
                  "effect clear AIBrain",
                  "fill 632 119 552 648 119 568 minecraft:dirt",
                  "fill 631 120 551 649 132 569 minecraft:air",
                  "fill 640 120 560 640 123 560 minecraft:oak_log",
                  "setblock 641 124 560 minecraft:oak_leaves[persistent=false]",
                  "fill 644 120 563 644 123 563 minecraft:oak_log",
                  "setblock 645 124 563 minecraft:oak_leaves[persistent=false]",
                  "tp AIBrain 640.5 120 560.5",
                  "damage AIBrain 14 minecraft:player_attack",
                  'summon minecraft:zombie 645.5 120 560.5 {Tags:["flee_z"],PersistenceRequired:1b}',
                  'summon minecraft:zombie 635.5 120 564.5 {Tags:["flee_z"],PersistenceRequired:1b}',
                  'summon minecraft:zombie 642.5 120 555.5 {Tags:["flee_z"],PersistenceRequired:1b}'],
        "teardown": ["kill @e[tag=flee_z]", "gamerule spawn_monsters true",
                     "fill 631 120 551 649 132 569 minecraft:air",
                     "difficulty peaceful", "time set day"],
        "start_inventory": {"minecraft:stone_sword": 1, "minecraft:dirt": 32},
        "observe_s": 60,
        "checks": [("hp_start", check_hp_start(8)),
                   ("flee", check_flee(120.0)),
                   ("no_death", check_no_death()),
                   ("alive", check_alive())],
        "timeout": 900,
    },
    {
        "id": "eat-while-working",
        "title": "Hunger beim Holzfällen (TOK-3 AC5)",
        "goal": "Mit Hungereffekt und 4 Brot isst der Bot selbstständig weiter, ohne unter "
                "6 Hunger zu fallen.",
        # Direct skill call, no LLM: the EAT reflex has to interrupt the wood
        # task and the task has to resume. Eight small oaks give the 20 logs.
        # Hunger amplifier: AC5 names `hunger 30 100`, but at amplifier 100 the
        # food drain is ~3/s (measured 20:05: bread 4->0 within 13 s, food 0 at
        # 25 s) — no 4-bread start can keep food above 6 for 30 s. Amplifier 30
        # reaches food <= 14 after ~10 s, eats within 2 s and stays above 6
        # (measured 20:23: 20->15 in 14 s, bread 4->2 at 16 s). Documented
        # deviation, see story status. Difficulty must be normal: on Peaceful
        # food never decreases (measured 20:20: exhaustion rose to 4 and the
        # level stayed 20).
        "tool": 'gather_wood {"count":20,"radius":10}',
        "setup": ["gamerule spawn_monsters false", "difficulty normal", "time set day",
                  "effect clear AIBrain",
                  "fill 632 119 552 648 119 568 minecraft:dirt",
                  "fill 631 120 551 649 132 569 minecraft:air",
                  "fill 636 120 556 636 123 556 minecraft:oak_log",
                  "setblock 636 124 556 minecraft:oak_leaves[persistent=false]",
                  "fill 640 120 556 640 123 556 minecraft:oak_log",
                  "setblock 640 124 556 minecraft:oak_leaves[persistent=false]",
                  "fill 644 120 556 644 123 556 minecraft:oak_log",
                  "setblock 644 124 556 minecraft:oak_leaves[persistent=false]",
                  "fill 636 120 560 636 123 560 minecraft:oak_log",
                  "setblock 636 124 560 minecraft:oak_leaves[persistent=false]",
                  "fill 644 120 560 644 123 560 minecraft:oak_log",
                  "setblock 644 124 560 minecraft:oak_leaves[persistent=false]",
                  "fill 636 120 564 636 123 564 minecraft:oak_log",
                  "setblock 636 124 564 minecraft:oak_leaves[persistent=false]",
                  "fill 640 120 564 640 123 564 minecraft:oak_log",
                  "setblock 640 124 564 minecraft:oak_leaves[persistent=false]",
                  "fill 644 120 564 644 123 564 minecraft:oak_log",
                  "setblock 644 124 564 minecraft:oak_leaves[persistent=false]",
                  "tp AIBrain 640.5 120 560.5",
                  "effect give AIBrain minecraft:hunger 45 30"],
        "teardown": ["effect clear AIBrain", "gamerule spawn_monsters true",
                     "fill 631 120 551 649 132 569 minecraft:air",
                     "difficulty peaceful", "time set day"],
        "start_inventory": {"minecraft:stone_axe": 1, "minecraft:bread": 4},
        "monitor": "hunger",
        "checks": [("hunger", check_hunger()),
                   ("wood", check_gained_wood(10))],
        "timeout": 1200,
    },
]


# --- runner ---------------------------------------------------------------

def ensure_server(wait_seconds: int = 120) -> bool:
    if online():
        return True
    print(f"server down, starting {SERVER_DIR.name} …")
    try:
        mcenv.start_server()
    except RuntimeError as error:
        print(f"cannot start server: {error}")
        return False
    deadline = time.time() + wait_seconds
    while time.time() < deadline:
        time.sleep(5)
        if online():
            return True
    return False


def load_runs() -> list[dict]:
    """Read state/runs.jsonl as one chronological list.

    Two machines append to this file (Linux cron and the Mac) and the merge
    driver joins both sides, so line order is not chronological and the same
    record can appear twice after a rebase. Sorting by timestamp and dropping
    repeated run_id values makes every reader see the same history.
    """
    if not RUNS.is_file():
        return []
    runs: list[tuple[dict, int]] = []
    seen: set[str] = set()
    for index, line in enumerate(RUNS.read_text(encoding="utf-8").splitlines()):
        line = line.strip()
        if not line:
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        run_id = record.get("run_id")
        if run_id:
            if run_id in seen:
                continue
            seen.add(run_id)
        runs.append((record, index))
    runs.sort(key=lambda item: (item[0].get("ts") or "", item[1]))
    return [record for record, _ in runs]


def run_meta() -> dict:
    """Identity every record carries: unique id, host, code version.

    Without it `state/runs.jsonl` cannot tell which machine wrote a line, and a
    unix merge that repeats a line (rebase of the same commit) is invisible.
    Old lines stay valid: readers treat a missing run_id as unique.
    """
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=ROOT, capture_output=True, text=True, timeout=10, check=False,
        ).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        commit = None
    return {"run_id": uuid.uuid4().hex, "host": socket.gethostname(), "commit": commit}


def append_run(record: dict) -> None:
    """Append one record; every record carries run_id, host and commit.

    Central place on purpose: a new caller cannot forget the identity fields,
    and `load_runs()` can drop a line that a merge repeated.
    """
    STATE.mkdir(exist_ok=True)
    for key, value in run_meta().items():
        record.setdefault(key, value)
    with RUNS.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def scenario_status(runs: list[dict]) -> dict[str, dict]:
    status: dict[str, dict] = {}
    for item in runs:
        # Infrastructure records (bot offline, no API key) say nothing about the
        # scenario and must not overwrite its state (backlog 10). The same holds
        # for measurements that were already satisfied before the run started
        # (backlog 13: a start inventory of 18 string made the bow a no-op).
        if item.get("infra") or item.get("invalid"):
            continue
        entry = status.setdefault(item["id"], {"last": None, "passed": False, "runs": 0})
        entry["last"] = item
        entry["runs"] += 1
        entry["passed"] = entry["passed"] or bool(item.get("passed"))
    return status


def next_scenario(runs: list[dict]) -> dict | None:
    """First scenario whose most recent run did not pass.

    A single historical PASS must not skip a scenario that failed afterwards:
    that is how the invalid `shelter-night` PASS of 03:02 pushed the queue on
    to `kill-zombie-drops` while the hut was in fact torn down.
    """
    status = scenario_status(runs)
    for scenario in SCENARIOS:
        entry = status.get(scenario["id"])
        if not entry or not entry["last"].get("passed"):
            return scenario
    return None



def log_offset() -> int:
    try:
        return LOG.stat().st_size
    except OSError:
        return 0


def agent_steps_since(offset: int) -> tuple[int, int | None]:
    """Count tool calls of one run and locate the first craft call.

    The step at which the first craft happens is the measurable signal for
    backlog item 2 (wandering while the inventory is already complete).
    """
    try:
        with LOG.open("r", encoding="utf-8", errors="replace") as handle:
            handle.seek(offset)
            text = handle.read()
    except OSError:
        return 0, None
    steps = 0
    first_craft = None
    for line in text.splitlines():
        if "Tool " not in line:
            continue
        steps += 1
        name = line.split("Tool ", 1)[1].split(" ", 1)[0].strip()
        if name == "craft" and first_craft is None:
            first_craft = steps
    return steps, first_craft


def fill_placeholders(text: str, pos: tuple[float, float, float] | None) -> str:
    """Replace {x}/{y}/{z} and a 3x4x3 box around the bot.

    The agent is bad at arithmetic on its own coordinates; the harness knows
    them exactly, so the task can name concrete numbers instead.
    """
    if pos is None:
        return text
    x, y, z = int(pos[0] // 1), int(pos[1] // 1), int(pos[2] // 1)
    values = {
        "{x}": x, "{y}": y, "{z}": z,
        "{x1}": x - 1, "{y1}": y - 1, "{z1}": z - 1,
        "{x2}": x + 1, "{y2}": y + 2, "{z2}": z + 1,
    }
    result = text
    for key, value in values.items():
        result = result.replace(key, str(value))
    return result


def wait_for_agent(timeout: int) -> str:
    deadline = time.time() + timeout
    idle = 0
    while time.time() < deadline:
        time.sleep(10)
        # A vanished bot never reports "AGENT idle"; without this the loop sat
        # in its full timeout after a death (backlog 10).
        offline = offline_detail()
        if offline is not None:
            print(f"  … bot offline ({offline})")
            return f"bot offline: {offline}"
        agent = cmd("aibrain agent")
        print("  …", agent.strip()[:110])
        if "AGENT idle" in agent:
            idle += 1
            if idle >= 2:
                break
        else:
            idle = 0
    return cmd("aibrain agent")


def wait_for_task(timeout: int, skill: str | None = None) -> str:
    """Wait until the task chain is idle and the skill's own JSON is visible.

    Measured 2026-12-08 16:05: the status said "Task idle" a moment before the
    task manager stamped "Last OK {…}", so the checks ran against the previous
    (empty) result and failed although the run had finished.
    """
    deadline = time.time() + timeout
    idle_seen = 0
    last = ""
    while time.time() < deadline:
        time.sleep(2)
        offline = offline_detail()
        if offline is not None:
            print(f"  … bot offline ({offline})")
            return f"bot offline: {offline}"
        status = cmd("aibrain status")
        last = status
        print("  …", status.strip()[:110])
        if "Task idle" in status:
            idle_seen += 1
            if skill is None or f'"skill":"{skill}"' in status:
                break
            if idle_seen >= 5:  # 10 s: the tool never produced a result
                break
        else:
            idle_seen = 0
    return last


def reset_inventory(items: dict[str, int]) -> None:
    """Give the scenario a defined start inventory (backlog 13 a).

    The bot's inventory survives server restarts (`config/aibrain/AIBrain-
    inventory.json`), so a scenario that starts with 18 string from an earlier
    run cannot measure spider hunting. `aibrain remove` writes the current
    inventory to that file; overwrite it afterwards and spawn reads it.
    This is test setup, not gameplay: it is recorded in the run as
    `start_inventory_reset`.
    """
    cmd("aibrain remove")
    time.sleep(1)
    path = SERVER_DIR / "config" / "aibrain" / f"{BOT}-inventory.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"items": [{"id": name, "count": count}
                         for name, count in items.items() if count > 0]}
    path.write_text(json.dumps(payload), encoding="utf-8")


def run_scenario(scenario: dict) -> dict:
    print(f"\n=== {scenario['id']}: {scenario['title']} ===")
    print("  goal:", scenario["goal"])
    if not ensure_server():
        record = {"id": scenario["id"], "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
                  "passed": False, "reason": "server unreachable", "checks": []}
        append_run(record)
        return record

    reset = scenario.get("start_inventory")
    if reset is not None:
        reset_inventory(reset)
        print("  start inventory (test setup):", reset)
    print(" ", cmd("aibrain spawn").strip()[:90])
    log_start = log_offset()
    global _RUN_LOG_OFFSET
    _RUN_LOG_OFFSET = log_start
    time.sleep(3)
    # A freshly spawned body is invulnerable for a moment; setup that has to
    # hurt the bot (AC4: damage 14) waits a little longer (measured 20:09:
    # `damage … player_attack` answered "Target is invulnerable" 2 s after spawn).
    settle = float(scenario.get("settle_s") or 0.0)
    if settle > 0:
        time.sleep(settle)
    # Monsters only spawn above Peaceful. Reset to Peaceful for every run (so a
    # stray zombie cannot kill the bot during a building scenario) and let a
    # mob scenario raise the difficulty itself via setup.
    cmd("difficulty peaceful")
    for command in scenario.get("setup", []):
        cmd(command)
    start = position()
    inv_start = inventory()
    global _START_INV, _START_HP
    _START_INV = dict(inv_start)
    online_hp, hp_detail = bot_status()
    hp_match = re.search(r"HP ([\d.]+)", hp_detail)
    _START_HP = float(hp_match.group(1)) if online_hp and hp_match else -1.0

    monitor = None
    if scenario.get("monitor"):
        _SAMPLES.clear()
        _SAMPLE_STOP.clear()
        monitor = threading.Thread(target=_monitor_loop, args=(scenario["monitor"],),
                                   daemon=True)
        monitor.start()

    tool = scenario.get("tool")
    observe = float(scenario.get("observe_s") or 0.0)
    if tool:
        print(" ", cmd(f"aibrain tool {tool}").strip()[:160])
        if observe > 0:
            time.sleep(observe)
            final = cmd("aibrain status")
        else:
            final = wait_for_task(scenario.get("timeout", 900),
                                  skill=tool.split()[0] if tool else None)
    else:
        task_text = fill_placeholders(scenario["task"], start)
        print(" ", cmd(f"aibrain task {task_text}").strip()[:120])
        if observe > 0:
            time.sleep(observe)
            final = cmd("aibrain status")
        else:
            final = wait_for_agent(scenario.get("timeout", 900))

    if monitor is not None:
        _SAMPLE_STOP.set()
        monitor.join(timeout=5)

    # An agent that never started says nothing about the scenario. Measured
    # 2026-12-06 20:05: a manually started server had no DEEPSEEK_API_KEY, the
    # task aborted with "no API key", yet checks still ran later and wrote a
    # scenario FAIL — and a second run produced a duplicate record. Such a run
    # is infrastructure, not a result: no record, no progress change.
    if "no API key" in final:
        print("  INFRA: agent not started (no API key) — no run recorded")
        return {"id": scenario["id"], "passed": False, "infra": "no API key", "checks": []}

    results = []
    for name, check in scenario["checks"]:
        try:
            ok, detail = check()
        except Exception as error:  # noqa: BLE001
            ok, detail = False, f"check error: {error}"
        results.append({"name": name, "ok": ok, "detail": detail})
        print(f"  [{'PASS' if ok else 'FAIL'}] {name} — {detail}")

    # The observation window only measured; the task itself is cut here so the
    # bot does not wander off into a different scenario (AC4/AC5).
    if observe > 0:
        print("  stop after observation:", cmd("aibrain stop").strip()[:80])

    # Undo documented test setup (e.g. randomTickSpeed) even when a check threw:
    # the world must look vanilla again for the next scenario.
    for command in scenario.get("teardown", []):
        print("  teardown:", cmd(command).strip()[:80])

    # A lost bot is infrastructure, not a scenario verdict (backlog 10): the
    # checks would only report "none of ..." for a body that is not there.
    # The record is written with "infra" so the history keeps the event, but
    # scenario_status/next_scenario ignore it.
    offline = offline_detail()
    if offline is not None:
        print(f"  INFRA: bot offline ({offline}) — run recorded as infrastructure")
        record = {
            "id": scenario["id"],
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "passed": False,
            "infra": f"bot offline: {offline}",
            "checks": results,
            "agent": final.strip()[-400:],
            "steps": agent_steps_since(log_start)[0],
            "start": start,
        }
        append_run(record)
        return record

    passed = all(item["ok"] for item in results)
    steps, first_craft = agent_steps_since(log_start)
    print(f"  steps: {steps} · erster craft: {first_craft if first_craft else '—'}")
    record = {
        "id": scenario["id"],
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "passed": passed,
        "checks": results,
        "agent": final.strip()[-400:],
        "inventory": inventory(),
        "inventory_start": inv_start,
        "start_inventory_reset": reset,
        "test_setup": scenario.get("setup") or None,
        "position": position(),
        "start": start,
        "steps": steps,
        "first_craft_step": first_craft,
        "hp_start": _START_HP,
    }
    if scenario.get("monitor") and _SAMPLES:
        foods = [sample["food"] for sample in _SAMPLES if sample["food"] >= 0]
        record["samples"] = {
            "n": len(_SAMPLES),
            "min_food": min(foods) if foods else -1,
            "last_food": _SAMPLES[-1]["food"],
            "first_bread_drop": next((sample["bread"] for sample in _SAMPLES
                                      if sample["bread"] < _SAMPLES[0]["bread"]), None),
        }
    if tool:
        record["skill"] = last_skill_result()
    append_run(record)
    return record


def progress_text() -> str:
    """Markdown-Uebersicht aus state/runs.jsonl; wird nur noch ausgegeben.

    F-184/Cleanup: docs/PROGRESS.md wurde am 15.12. geloescht (Doku = ROADMAP +
    HANDBUCH). Der Stand kommt weiter aus state/runs.jsonl, aber das Skript
    legt die geloeschte Datei nicht mehr neu an.
    """
    runs = load_runs()
    status = scenario_status(runs)
    # Count what the table shows: the newest run decides. The any-PASS flag
    # made the header say 5/9 while only four rows read "bestanden"
    # (2026-12-06 21:18: shelter-night had an old PASS and a fresh FAIL).
    passed = sum(
        1 for scenario in SCENARIOS
        if status.get(scenario["id"], {}).get("last", {}).get("passed")
    )
    # Deterministic header: the timestamp of the newest record, not the wall
    # clock. Two machines regenerating from the same runs.jsonl then produce
    # byte-identical files, so a merge cannot conflict on the timestamp
    # (OPS-6; before this, 20:02 and 23:54 met in a conflict).
    newest = max((record.get("ts") or "" for record in runs), default="")
    stand = newest.replace("T", " ") if newest else "–"
    lines = [
        "# Fortschritt",
        "",
        f"Stand: {stand} · {passed}/{len(SCENARIOS)} Szenarien bestanden",
        "",
        "| Szenario | Ziel | Status | Letzter Lauf | Ergebnis |",
        "|---|---|---|---|---|",
    ]
    for scenario in SCENARIOS:
        entry = status.get(scenario["id"])
        if not entry:
            state, when, detail = "offen", "–", "noch nie gelaufen"
        else:
            last = entry["last"]
            # The newest run decides the state: a single old PASS must not hide a
            # regression (see next_scenario). entry["passed"] only adds a note.
            state = "bestanden" if last.get("passed") else "offen"
            when = last.get("ts", "–").replace("T", " ")
            failed = [item["name"] for item in last.get("checks", []) if not item["ok"]]
            detail = "alle Prüfungen grün" if last.get("passed") else "zuletzt offen: " + ", ".join(failed)
            if not last.get("passed") and entry["passed"]:
                detail += " (früher bestanden)"
            if last.get("reason"):
                detail = last["reason"]
            if entry["runs"] > 1:
                detail += f" ({entry['runs']} Läufe)"
        lines.append(f"| `{scenario['id']}` | {scenario['goal']} | {state} | {when} | {detail} |")

    lines += ["", "## Letzte Läufe", ""]
    for record in runs[-10:][::-1]:
        if record.get("infra"):
            mark, detail = "INFRA", f" · {record['infra']}"
        elif record.get("invalid"):
            mark, detail = "INVALID", f" · {record['invalid']}"
        else:
            mark, detail = ("PASS" if record.get("passed") else "FAIL"), ""
        lines.append(f"- {record.get('ts', '?').replace('T', ' ')} · `{record['id']}` · {mark}{detail}"
                     f" · {', '.join(item['name'] + ('✓' if item['ok'] else '✗') for item in record.get('checks', []))}")
    return "\n".join(lines) + "\n"


def write_progress() -> None:
    print(progress_text())


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--next", action="store_true")
    parser.add_argument("--id")
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--list", action="store_true")
    args = parser.parse_args()

    runs = load_runs()
    status = scenario_status(runs)

    if args.list:
        for scenario in SCENARIOS:
            last = status.get(scenario["id"], {})
            mark = "PASS" if last.get("passed") else ("open" if last else "new")
            print(f"{mark:4} {scenario['id']:22} {scenario['title']}")
        return 0

    if args.status:
        print(progress_text()[:1200])
        return 0

    scenario = None
    if args.id:
        scenario = next((item for item in SCENARIOS if item["id"] == args.id), None)
        if scenario is None:
            print(f"unknown scenario: {args.id}", file=sys.stderr)
            return 2
    elif args.next:
        scenario = next_scenario(runs)
        if scenario is None:
            print("all scenarios passed — add a new one to scripts/lab.py")
            write_progress()
            return 0
    else:
        parser.print_help()
        return 1

    try:
        with server_lock(f"lab:{scenario['id']}"):
            record = run_scenario(scenario)
            write_progress()
    except ServerBusy as busy:
        print(f"{busy.message}; refusing to start a second run", file=sys.stderr)
        return 3
    if record.get("infra"):
        print("\nRESULT: INFRA (not counted as a scenario run) —", record["infra"])
        return 0
    if record.get("invalid"):
        print("\nRESULT: INVALID (not counted as a scenario run) —", record["invalid"])
        return 1
    print("\nRESULT:", "PASS" if record.get("passed") else "FAIL")
    return 0 if record.get("passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())