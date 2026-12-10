#!/usr/bin/env python3
"""Werkzeugkette wie ein echter Spieler: Holz finden, abbauen, craften.

Alles über die Mod-API (HTTP), keine Bildschirm-/Pixel-Automatisierung:
  /scan /job /inventory /craft /use /place /hold /chat

Beispiel:  python3 scripts/toolchain.py --stone 5
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:18799"
LOG_BLOCKS = ["minecraft:oak_log", "minecraft:birch_log", "minecraft:spruce_log",
              "minecraft:acacia_log", "minecraft:jungle_log", "minecraft:dark_oak_log",
              "minecraft:mangrove_log", "minecraft:cherry_log"]


def call(path: str, **params) -> dict:
    url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
    try:
        with urllib.request.urlopen(url, timeout=20) as response:
            return json.loads(response.read().decode() or "{}")
    except Exception as error:  # noqa: BLE001
        return {"ok": False, "detail": str(error)}


def items() -> dict:
    return call("/inventory").get("items", {})


def count(item: str) -> int:
    return int(items().get(item, 0))


def state() -> dict:
    return call("/state")


def wait_idle(timeout: float = 120) -> None:
    end = time.time() + timeout
    while time.time() < end:
        status = call("/job/status")
        if not status.get("active"):
            return
        time.sleep(1)


def find_block(block_ids: list[str], radius: int = 48) -> tuple[str, list[int]] | None:
    for block in block_ids:
        found = call("/scan", block=block, radius=radius, limit=4)
        positions = found.get("pos") or []
        if positions:
            return block, positions[0]
    return None


def walk_near(x: int, z: int, timeout: float = 60, step: int = 16) -> bool:
    """Läuft in kurzen Etappen. Strategie wie ein Spieler: A* versuchen, sonst
    geradeaus mit Sprung, sonst seitlich ausweichen — nicht an einer Düne scheitern."""
    end = time.time() + timeout
    side = 1
    while time.time() < end:
        pos = state().get("pos") or [0, 64, 0]
        dx, dz = x - pos[0], z - pos[2]
        distance = (dx * dx + dz * dz) ** 0.5
        if distance <= 2.5:
            return True
        leg = min(step, distance)
        nx, nz = int(pos[0] + dx / distance * leg), int(pos[2] + dz / distance * leg)
        call("/goto", x=nx, y=int(pos[1]), z=nz)
        moved = _wait_progress(pos, 8)
        if moved < 1.5:
            # A* kommt nicht durch: geradeaus (springt über Stufen)
            call("/move", x=nx, y=int(pos[1]), z=nz)
            moved = _wait_progress(pos, 5)
        if moved < 1.5:
            # seitlich ausweichen, dann weiter
            px, pz = int(pos[0] - dz / max(distance, 0.1) * 6 * side), int(pos[2] + dx / max(distance, 0.1) * 6 * side)
            side = -side
            call("/move", x=px, y=int(pos[1]), z=pz)
            _wait_progress(pos, 4)
    return False


def _wait_progress(start_pos, seconds: float) -> float:
    end = time.time() + seconds
    best = 0.0
    while time.time() < end:
        pos = state().get("pos") or start_pos
        d = ((pos[0] - start_pos[0]) ** 2 + (pos[2] - start_pos[2]) ** 2) ** 0.5
        best = max(best, d)
        time.sleep(0.5)
    return best


def seek_wood(legs: int = 24, leg: int = 48) -> bool:
    """Wie ein Spieler: in Etappen laufen und nach Bäumen Ausschau halten."""
    directions = [(1, 0), (0, 1), (-1, 0), (0, -1)]
    for i in range(legs):
        found = find_block(LOG_BLOCKS, radius=48)
        if found:
            print(f"[wood] gefunden: {found[0]} bei {found[1]}", flush=True)
            return True
        dx, dz = directions[(i // 6) % 4]
        pos = state().get("pos") or [0, 64, 0]
        target = (int(pos[0] + dx * leg), int(pos[2] + dz * leg))
        print(f"[wood] Etappe {i + 1}/{legs}: nach {target}", flush=True)
        walk_near(target[0], target[1], timeout=70, step=leg)
    return bool(find_block(LOG_BLOCKS, radius=48))


def mine_block(block: str, wanted: int) -> bool:
    started = call("/job", block=block, count=wanted, radius=32)
    if not started.get("ok"):
        return False
    wait_idle(timeout=max(90, wanted * 12))
    return True


def craft(item: str, times: int = 1) -> bool:
    before = count(item)
    started = call("/craft", item=item, count=times)
    if not started.get("ok"):
        print(f"[craft] {item}: {started.get('detail')}", flush=True)
        return False
    end = time.time() + 40 + times * 10
    while time.time() < end:
        status = call("/craft/status")
        if not status.get("active"):
            break
        time.sleep(0.5)
    ok = count(item) > before
    print(f"[craft] {item}: {before} -> {count(item)} ({status.get('detail')})", flush=True)
    return ok


def ensure_table() -> tuple[int, int, int] | None:
    """Craftet einen Tisch und stellt ihn neben den Spieler."""
    if count("minecraft:crafting_table") == 0 and not craft("minecraft:crafting_table"):
        return None
    held = call("/hold", item="minecraft:crafting_table")
    if not held.get("ok"):
        return None
    pos = [int(v) for v in state().get("pos", [0, 64, 0])]
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        placed = call("/place", x=pos[0] + dx, y=pos[1], z=pos[2] + dz)
        if placed.get("ok"):
            time.sleep(0.8)
            nearby = call("/scan", block="minecraft:crafting_table", radius=4, limit=1)
            if nearby.get("pos"):
                spot = nearby["pos"][0]
                print(f"[table] steht bei {spot[0]},{spot[1]},{spot[2]}", flush=True)
                return spot[0], spot[1], spot[2]
    return None


def ensure_wood(needed_logs: int = 2) -> bool:
    if sum(count(block) for block in LOG_BLOCKS) >= needed_logs:
        return True
    if not find_block(LOG_BLOCKS) and not seek_wood():
        return False
    for block in LOG_BLOCKS:
        have = count(block)
        if have >= needed_logs:
            return True
        if have or find_block([block]):
            mine_block(block, needed_logs - have)
    return sum(count(block) for block in LOG_BLOCKS) >= needed_logs


def dig_shaft(depth: int = 30) -> int:
    """Senkrechter Schacht: Block unter den Füßen abbauen, ein Stück fallen, weiter.
    Stoppt bei Wasser/Lava unter sich (ein Spieler gräbt nicht blind in Lava)."""
    dug = 0
    for _ in range(depth):
        pos = [int(v) for v in state().get("pos", [0, 64, 0])]
        below = call("/block", x=pos[0], y=pos[1] - 1, z=pos[2])
        if below.get("passable"):
            time.sleep(0.5)
            continue
        if "water" in str(below.get("id", "")) or "lava" in str(below.get("id", "")):
            print("[shaft] Wasser/Lava unter mir — Stopp", flush=True)
            break
        call("/hold", item="minecraft:wooden_pickaxe")
        call("/mine", x=pos[0], y=pos[1] - 1, z=pos[2])
        for _ in range(30):
            time.sleep(0.3)
            if call("/block", x=pos[0], y=pos[1] - 1, z=pos[2]).get("passable"):
                break
        dug += 1
        time.sleep(0.3)
    print(f"[shaft] {dug} Blöcke tief, jetzt y={state().get('pos', [0,0,0])[1]}", flush=True)
    return dug


def ensure_pickaxe() -> bool:
    if count("minecraft:wooden_pickaxe") or count("minecraft:stone_pickaxe"):
        return True
    if not ensure_wood(2):
        print("[pickaxe] kein Holz gefunden", flush=True)
        return False
    # 2 Logs -> 8 Planks; 2 Planks -> Sticks; 4 Planks -> Tisch; 3 Planks + 2 Sticks -> Pickaxe
    craft("minecraft:oak_planks", 2)
    craft("minecraft:stick", 1)
    table = ensure_table()
    if not table:
        print("[pickaxe] kein Tisch", flush=True)
        return False
    call("/use", x=table[0], y=table[1], z=table[2])
    time.sleep(0.8)
    ok = craft("minecraft:wooden_pickaxe", 1)
    call("/chat", text="Ich habe jetzt eine Holzspitzhacke.")
    return ok


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stone", type=int, default=0, help="Stein sammeln (inkl. Werkzeugkette)")
    parser.add_argument("--pickaxe", action="store_true", help="nur Werkzeugkette")
    args = parser.parse_args()

    if args.pickaxe or args.stone:
        if not ensure_pickaxe():
            print("FAIL: keine Pickaxe", flush=True)
            return 1
        print("OK: Pickaxe vorhanden", flush=True)
    if args.stone:
        before = count("minecraft:cobblestone") + count("minecraft:stone")
        dig_shaft(30)
        call("/chat", text="Ich grabe nach Stein.")
        call("/job", block="minecraft:stone", count=args.stone, radius=6)
        wait_idle(timeout=180)
        after = count("minecraft:cobblestone") + count("minecraft:stone")
        print(f"Stein: {before} -> {after}", flush=True)
        call("/chat", text=f"Ich habe {after - before} Stein abgebaut.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
