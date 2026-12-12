#!/usr/bin/env python3
"""Werkzeugkette wie ein echter Spieler: Holz finden, abbauen, craften.

Alles über die Mod-API (HTTP), keine Bildschirm-/Pixel-Automatisierung:
  /scan /job /inventory /craft /use /place /hold /chat

Beispiel:  python3 scripts/toolchain.py --stone 5
"""

from __future__ import annotations

import argparse
import json
import math
import os
import time
import urllib.parse
import urllib.request

BASE = f"http://127.0.0.1:{os.environ.get('AIBRAIN_PORT', '18799')}"


def set_port(port: int) -> None:
    """Ziel-Port festlegen — die Dev-Welt laeuft auf 18800 (F-103)."""
    global BASE
    BASE = f"http://127.0.0.1:{port}"
LOG_BLOCKS = ["minecraft:oak_log", "minecraft:birch_log", "minecraft:spruce_log",
              "minecraft:acacia_log", "minecraft:jungle_log", "minecraft:dark_oak_log",
              "minecraft:mangrove_log", "minecraft:cherry_log"]
PLANK_BLOCKS = [log.replace("_log", "_planks") for log in LOG_BLOCKS]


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
    status = {}
    end = time.time() + 40 + times * 10
    while time.time() < end:
        status = call("/craft/status")
        if not status.get("active"):
            break
        time.sleep(0.5)
    gained = count(item) - before
    made = int(status.get("made") or 0)
    if not status.get("active"):
        # Tisch-Menü schließen, sonst nimmt der Client keine Grabe-/Lauf-Eingaben an.
        call("/close")
    if gained <= 0 and made > 0:
        # Der Mod hat gecraftet, aber etwas anderes: meist ein falsches Rezeptmuster
        # (z.B. 2 Planks + 2 Sticks = Holz-Hacke statt Pickaxe).
        print(f"[craft] {item}: FALSCHES ERGEBNIS, {made}x etwas anderes gecraftet", flush=True)
        return False
    ok = gained > 0
    print(f"[craft] {item}: {before} -> {count(item)} ({status.get('detail')})", flush=True)
    return ok


def planks_id() -> str:
    """Planks passend zum Holz im Inventar (Eichenauftrag auf Dschungelstamm ergibt
    jungle_planks — sonst zählt kein count())."""
    best, best_have = "", 0
    for log, plank in zip(LOG_BLOCKS, PLANK_BLOCKS):
        have = count(log)
        if have > best_have:
            best, best_have = plank, have
    return best


def count_planks() -> int:
    return sum(count(plank) for plank in PLANK_BLOCKS)


def ensure_table() -> tuple[int, int, int] | None:
    """Craftet einen Tisch und stellt ihn neben den Spieler — nutzt zuerst einen Tisch in der Nähe."""
    nearby = call("/scan", block="minecraft:crafting_table", radius=8, limit=1)
    if nearby.get("pos"):
        spot = nearby["pos"][0]
        call("/use", x=spot[0], y=spot[1], z=spot[2])
        time.sleep(0.8)
        print(f"[table] nutze vorhandenen Tisch bei {spot[0]},{spot[1]},{spot[2]}", flush=True)
        return spot[0], spot[1], spot[2]
    if count("minecraft:crafting_table") == 0 and not craft("minecraft:crafting_table"):
        return None
    # F-106: /hold sieht nur die Hotbar 0..8, der gecraftete Tisch liegt aber im
    # Rucksack → /hold antwortete "item nicht im Hotbar" und der Lauf meldete
    # "kein Tisch", obwohl der Tisch im Inventar lag. Erst per /hotbar holen.
    moved = call("/hotbar", item="minecraft:crafting_table", slot=0)
    held = call("/hold", item="minecraft:crafting_table") if moved.get("ok") else moved
    if not held.get("ok"):
        print(f"[table] nicht in die Hand zu bekommen: {held.get('detail')}", flush=True)
        return None
    pos = block_pos()
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        target = [pos[0] + dx, pos[1], pos[2] + dz]
        placed = call("/place", x=target[0], y=target[1], z=target[2])
        time.sleep(0.6)
        # F-106: /place kann trotz ok:false einen Block gesetzt haben (in dieser
        # Welt eine Zelle tiefer) — der Scan ist die Wahrheit, nicht die Antwort.
        nearby = call("/scan", block="minecraft:crafting_table", radius=4, limit=1)
        if nearby.get("pos"):
            spot = nearby["pos"][0]
            print(f"[table] steht bei {spot[0]},{spot[1]},{spot[2]}"
                  f" (place ok={placed.get('ok')} target={target})", flush=True)
            return spot[0], spot[1], spot[2]
        print(f"[table] place {target}: {placed.get('detail')}", flush=True)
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


def block_pos() -> list[int]:
    """Blockkoordinate des Spielers: floor, nicht int() — int(-488.7) waere -488,
    der Block ist aber -489 (Fehler beim Schacht unter negativen Koordinaten)."""
    pos = state().get("pos") or [0, 64, 0]
    return [math.floor(pos[0]), math.floor(pos[1]), math.floor(pos[2])]


WET = ("water", "lava")


def is_wet(pos: list[int]) -> bool:
    block = call("/block", x=pos[0], y=pos[1], z=pos[2])
    return any(key in str(block.get("id", "")) for key in WET)


def dry_stand_near(radius: int = 10) -> list[int] | None:
    """Trockene Säule in der Nähe: fester Boden, zwei freie Blöcke darüber, kein Wasser."""
    pos = block_pos()
    best = None
    for dx in range(-radius, radius + 1):
        for dz in range(-radius, radius + 1):
            x, z = pos[0] + dx, pos[2] + dz
            floor = call("/block", x=x, y=pos[1] - 1, z=z)
            if floor.get("passable") or any(k in str(floor.get("id", "")) for k in WET):
                continue
            if not call("/block", x=x, y=pos[1], z=z).get("passable"):
                continue
            if not call("/block", x=x, y=pos[1] + 1, z=z).get("passable"):
                continue
            dist = dx * dx + dz * dz
            if best is None or dist < best[0]:
                best = (dist, [x, pos[1], z])
    return best[1] if best else None


def dig_shaft(depth: int = 30) -> int:
    """Senkrechter Schacht: Block unter den Füßen abbauen, ein Stück fallen, weiter.

    Stoppt bei Wasser/Lava unter *oder neben* dem Schacht. Beleg 01:27: ein Schacht
    auf trockenem Gras (672/-490) lief voll, weil eine Wasserader seitlich angrenzte —
    unter sich trocken reicht als Prüfung nicht.
    """
    dug = 0
    call("/close")
    pos = block_pos()
    for spot in ([pos] + [s for s in [dry_stand_near()] if s]):
        if not is_wet(spot):
            break
        print(f"[shaft] stehe im Nassen ({spot}) — laufe zur trockenen Säule", flush=True)
        call("/goto", x=spot[0], y=spot[1], z=spot[2])
        _wait_progress(block_pos(), 20)
    else:
        print("[shaft] keine trockene Säule in Reichweite — Stopp", flush=True)
        return 0
    start_y = block_pos()[1]
    for _ in range(depth):
        pos = block_pos()
        if is_wet(pos) or is_wet([pos[0], pos[1] + 1, pos[2]]):
            print("[shaft] Wasser am Spieler — Stopp statt Ertrinken", flush=True)
            break
        below = call("/block", x=pos[0], y=pos[1] - 1, z=pos[2])
        if below.get("passable"):
            time.sleep(0.5)
            continue
        if any(key in str(below.get("id", "")) for key in WET):
            print("[shaft] Wasser/Lava unter mir — Stopp", flush=True)
            break
        sides = [call("/block", x=pos[0] + dx, y=pos[1] - 1, z=pos[2] + dz)
                 for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))]
        if any(key in str(side.get("id", "")) for side in sides for key in WET):
            print("[shaft] Wasser/Lava neben dem Schacht — Stopp (sonst läuft er voll)", flush=True)
            break
        call("/hold", item="minecraft:wooden_pickaxe")
        call("/mine", x=pos[0], y=pos[1] - 1, z=pos[2])
        for _ in range(30):
            time.sleep(0.3)
            if call("/block", x=pos[0], y=pos[1] - 1, z=pos[2]).get("passable"):
                break
        dug += 1
        time.sleep(0.3)
    end_y = block_pos()[1]
    print(f"[shaft] {dug} Blöcke tief, y {start_y} -> {end_y}", flush=True)
    return dug


def ensure_pickaxe() -> bool:
    if count("minecraft:wooden_pickaxe") or count("minecraft:stone_pickaxe"):
        return True
    if not ensure_wood(3):
        print("[pickaxe] kein Holz gefunden", flush=True)
        return False
    # 3 Stämme -> 12 Planks; Bedarf: 2 Sticks (2 Planks) + Tisch (4) + Pickaxe (3).
    # Mit nur 2 Stämmen (8 Planks) kommt 2 Planks + 2 Sticks = Holz-Hacke heraus.
    wood = planks_id()
    if not wood:
        print("[pickaxe] kein Stamm im Inventar", flush=True)
        return False
    logs_left = sum(count(block) for block in LOG_BLOCKS)
    while count_planks() < 12 and logs_left > 0:
        if not craft(wood, 1):
            break
        logs_left -= 1
    if count("minecraft:stick") < 2 and not craft("minecraft:stick", 1):
        print("[pickaxe] keine Sticks", flush=True)
        return False
    table = ensure_table()
    if not table:
        print("[pickaxe] kein Tisch", flush=True)
        return False
    call("/use", x=table[0], y=table[1], z=table[2])
    time.sleep(0.8)
    ok = craft("minecraft:wooden_pickaxe", 1)
    if ok:
        call("/chat", text="Ich habe jetzt eine Holzspitzhacke.")
    return ok


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stone", type=int, default=0, help="Stein sammeln (inkl. Werkzeugkette)")
    parser.add_argument("--pickaxe", action="store_true", help="nur Werkzeugkette")
    parser.add_argument("--port", type=int,
                        default=int(os.environ.get("AIBRAIN_PORT", "18799")),
                        help="Mod-Port (Default 18799 Produktion, Dev-Welt 18800)")
    args = parser.parse_args()
    set_port(args.port)

    status = state()
    if not status.get("inGame"):
        print(f"FEHLER: kein Mod auf http://127.0.0.1:{args.port} "
              f"(detail={status.get('detail')!r}) — Client laeuft? (F-103)", flush=True)
        return 3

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
