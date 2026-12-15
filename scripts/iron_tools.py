#!/usr/bin/env python3
"""Deterministischer Eisen-Werkzeug-Lauf (F-185c).

Baut aus der aktuellen Lage: Steinspitzhacke sicherstellen, Erz ueber eine
Treppe/einen Stollen erreichen (nie von oben in ein Loch graben), Drops
einsammeln, Ofen craften/platzieren, schmelzen, Eisenspitzhacke craften.
Jeder Schritt wird am Weltzustand/Inventar geprueft.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import toolbox as tb

HAZARD = ("water", "lava", "flowing_water", "flowing_lava")


def log(text: str) -> None:
    print(f"[iron] {text}", flush=True)


def block_id(x: int, y: int, z: int) -> str:
    return str(tb.call("/block", x=int(x), y=int(y), z=int(z)).get("id", "")).replace("minecraft:", "")


def diggable(x: int, y: int, z: int) -> bool:
    bid = block_id(x, y, z)
    return bid not in ("air", "cave_air", "") and not any(h in bid for h in HAZARD)


def safe_cell(x: int, y: int, z: int) -> bool:
    return not any(h in block_id(x, y, z) for h in HAZARD) and not any(h in block_id(x, y + 1, z) for h in HAZARD)


def solid_floor(x: int, y: int, z: int) -> bool:
    bid = block_id(x, y, z)
    return bid not in ("air", "cave_air", "") and not any(h in bid for h in HAZARD)


def clear_cell(x: int, y: int, z: int, timeout: float = 20) -> bool:
    if block_id(x, y, z) in ("air", "cave_air"):
        return True
    if not diggable(x, y, z):
        return False
    tb.mine_block_wait(x, y, z, timeout=timeout)
    return block_id(x, y, z) in ("air", "cave_air")


def wait_idle(timeout: float = 25) -> dict:
    end = time.time() + timeout
    last = tb.call("/state")
    while time.time() < end:
        last = tb.call("/state")
        detail = str(last.get("detail", ""))
        if (detail.startswith(("arrived", "stopped short", "stuck", "no path", "stopped"))
                and int(last.get("path") or 0) == 0):
            return last
        time.sleep(0.5)
    return last


def step_to(x: int, y: int, z: int) -> bool:
    """Einen Schritt in eine freie Zelle gehen (gleiche oder eine Ebene tiefer)."""
    here = tb.pos()
    if abs(here[0] - (x + 0.5)) < 0.45 and abs(here[2] - (z + 0.5)) < 0.45 and abs(here[1] - y) < 0.6:
        return True
    if not safe_cell(x, y, z) or not solid_floor(x, y - 1, z):
        return False
    if not clear_cell(x, y, z):
        return False
    if not clear_cell(x, y + 1, z):
        return False
    tb.call("/goto", x=x, y=y, z=z)
    wait_idle(20)
    here = tb.pos()
    return abs(here[0] - (x + 0.5)) < 0.8 and abs(here[2] - (z + 0.5)) < 0.8 and abs(here[1] - y) < 1.1


def move_toward(tx: int, ty: int, tz: int, stop: float = 2.6) -> bool:
    for _ in range(40):
        here = tb.pos()
        bx, by, bz = int(here[0] // 1), int(here[1] // 1), int(here[2] // 1)
        if tb.in_reach(tx, ty, tz, limit=4.2):
            return True
        dx, dy, dz = tx - bx, ty - by, tz - bz
        hdist = (dx * dx + dz * dz) ** 0.5
        if hdist <= stop and abs(dy) <= 1:
            return True
        # zuerst Hoehe anpassen (immer als Treppe, nie senkrecht)
        if by > ty:
            pair = [(dx, dz), (dx, 0), (0, dz), (1, 0), (-1, 0), (0, 1), (0, -1)]
            moved = False
            for sx, sz in pair:
                ddx = (sx > 0) - (sx < 0)
                ddz = (sz > 0) - (sz < 0)
                if ddx == 0 and ddz == 0:
                    continue
                nx, nz = bx + ddx, bz + ddz
                if step_to(nx, by - 1, nz):
                    moved = True
                    break
            if moved:
                continue
            return False
        if by < ty:
            pair = [(dx, dz), (dx, 0), (0, dz)]
            moved = False
            for sx, sz in pair:
                ddx = (sx > 0) - (sx < 0)
                ddz = (sz > 0) - (sz < 0)
                if ddx == 0 and ddz == 0:
                    continue
                nx, nz = bx + ddx, bz + ddz
                # Treppe hoch: Zielzelle eine Ebene hoeher, Kopfraum frei
                if step_to(nx, by + 1, nz):
                    moved = True
                    break
            if moved:
                continue
            return False
        # gleiche Ebene: Korridor Richtung Ziel — beide Achsen versuchen,
        # die groessere zuerst (sonst blieb der Bot an einer Wand haengen,
        # obwohl seitlich frei war).
        order: list[tuple[int, int]] = []
        if dx:
            order.append(((dx > 0) - (dx < 0), 0))
        if dz:
            order.append((0, (dz > 0) - (dz < 0)))
        order.sort(key=lambda d: -((d[0] * dx + d[1] * dz)))
        # Auch die Gegenrichtung war offen, wenn die Hauptachse zu ist.
        if dx:
            order.append((-(dx > 0) + (dx < 0), 0))
        if dz:
            order.append((0, -(dz > 0) + (dz < 0)))
        moved = False
        for ddx, ddz in order:
            if ddx == 0 and ddz == 0:
                continue
            if step_to(bx + ddx, by, bz + ddz):
                moved = True
                break
        if not moved:
            return False
    return False


def collect_drop(item: str, baseline: int, timeout: float = 12) -> int:
    """Zum liegenden Drop gehen und Inventar pruefen; gibt Zuwachs zurueck."""
    end = time.time() + timeout
    while time.time() < end:
        have = int(tb.inv().get(item, 0))
        if have > baseline:
            return have - baseline
        ents = tb.call("/entities", radius=6).get("entities", [])
        drops = [e for e in ents if e.get("item") == item]
        if not drops:
            time.sleep(0.6)
            continue
        drop = min(drops, key=lambda e: e.get("dist", 99))
        dx, dy, dz = drop["pos"]
        tb.approach(int(dx), int(dy), int(dz), tolerance=1.0, timeout=6)
        time.sleep(0.8)
    return int(tb.inv().get(item, 0)) - baseline


def ensure_pickaxe() -> bool:
    if int(tb.inv().get("minecraft:stone_pickaxe", 0)) > 0 or int(tb.inv().get("minecraft:iron_pickaxe", 0)) > 0:
        return True
    if int(tb.inv().get("minecraft:cobblestone", 0)) < 3:
        log("zu wenig Cobblestone fuer Steinspitzhacke")
        return False
    r = tb.t_craft("stone_pickaxe", 1)
    log(f"Steinspitzhacke: {r}")
    return int(tb.inv().get("minecraft:stone_pickaxe", 0)) > 0


def ensure_table_nearby() -> bool:
    tables = tb.call("/scan", block="minecraft:crafting_table", radius=3, limit=1).get("pos") or []
    if tables:
        t = tables[0]
        tb.t_use(int(t[0]), int(t[1]), int(t[2]))
        return True
    here = tb.pos()
    bx, by, bz = int(here[0] // 1), int(here[1] // 1), int(here[2] // 1)
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        x, y, z = bx + dx, by, bz + dz
        if block_id(x, y, z) in ("air", "cave_air") and solid_floor(x, y - 1, z) and block_id(x, y + 1, z) in ("air", "cave_air"):
            r = tb.t_place(x, y, z, "minecraft:crafting_table")
            if block_id(x, y, z) == "crafting_table":
                tb.t_use(x, y, z)
                log(f"Werkbank gesetzt {x},{y},{z}: {r.get('ok')}")
                return True
    log("kein Platz fuer Werkbank")
    return False


def make_iron_tools() -> dict:
    errors: list[str] = []
    if not ensure_pickaxe():
        return {"ok": False, "detail": "Steinspitzhacke fehlt", "errors": errors}
    raw_needed = 3 - int(tb.inv().get("minecraft:raw_iron", 0))
    log(f"Roh-Eisen fehlt: {max(0, raw_needed)}; Inventar: raw_iron={tb.inv().get('minecraft:raw_iron',0)} coal={tb.inv().get('minecraft:coal',0)}")
    failed_targets: set[tuple[int, int, int]] = set()
    for attempt in range(10):
        if int(tb.inv().get("minecraft:raw_iron", 0)) >= 3:
            break
        ores = tb.call("/scan", block="minecraft:iron_ore", radius=48, limit=12).get("pos") or []
        ores += tb.call("/scan", block="minecraft:deepslate_iron_ore", radius=48, limit=8).get("pos") or []
        if not ores:
            errors.append("kein Eisen-Erz im Scan")
            break
        here = tb.pos()
        ores.sort(key=lambda p: (abs(p[1] - here[1]) * 2 + abs(p[0] - here[0]) + abs(p[2] - here[2])))
        target = None
        for ore in ores:
            ox, oy, oz = int(ore[0]), int(ore[1]), int(ore[2])
            if block_id(ox, oy, oz) not in ("iron_ore", "deepslate_iron_ore"):
                continue
            if oy < int(here[1]) - 12:
                continue
            if (ox, oy, oz) in failed_targets:
                continue
            # Gefahr: Wasser direkt ueber/neben dem Erz?
            if any(h in block_id(ox + dx, oy + dy, oz + dz) for h in HAZARD
                   for dx, dy, dz in ((0, 1, 0), (1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1))):
                continue
            target = (ox, oy, oz)
            break
        if target is None:
            errors.append("kein sicheres Erz (Wasser/Hoehe)")
            break
        ox, oy, oz = target
        log(f"Erzziel {ox},{oy},{oz} von {[round(v,1) for v in tb.pos()]}")
        if not move_toward(ox, oy, oz):
            errors.append(f"nicht an Erz {ox},{oy},{oz} herangekommen (pos {[round(v,1) for v in tb.pos()]})")
            failed_targets.add((ox, oy, oz))
            continue
        if not tb.in_reach(ox, oy, oz, limit=4.5):
            errors.append(f"Erz {ox},{oy},{oz} ausser Reichweite")
            continue
        before = int(tb.inv().get("minecraft:raw_iron", 0))
        tb.call("/mine", x=ox, y=oy, z=oz)
        end = time.time() + 15
        while time.time() < end and block_id(ox, oy, oz) not in ("air", "cave_air"):
            time.sleep(0.5)
        if block_id(ox, oy, oz) not in ("air", "cave_air"):
            errors.append(f"Erz {ox},{oy},{oz} nicht abgebaut (block {block_id(ox, oy, oz)})")
            tb.call("/stop")
            continue
        got = collect_drop("minecraft:raw_iron", before, timeout=10)
        if got <= 0:
            # Drop liegt evtl. in der frisch abgebauten Zelle (gleiche Ebene): hingehen
            tb.call("/goto", x=ox, y=oy, z=oz)
            wait_idle(10)
            got = int(tb.inv().get("minecraft:raw_iron", 0)) - before
        log(f"Erz {ox},{oy},{oz} -> raw_iron +{got} (jetzt {tb.inv().get('minecraft:raw_iron',0)})")
        if got <= 0:
            errors.append(f"Drop von {ox},{oy},{oz} nicht eingesammelt")
    raw = int(tb.inv().get("minecraft:raw_iron", 0))
    if raw < 3:
        return {"ok": False, "detail": f"nur {raw}/3 raw_iron", "errors": errors[-4:], "pos": tb.pos()}

    if int(tb.inv().get("minecraft:coal", 0)) < 1:
        errors.append("keine Kohle zum Schmelzen")
        return {"ok": False, "detail": "keine Kohle", "errors": errors, "raw_iron": raw}

    if not ensure_table_nearby():
        return {"ok": False, "detail": "keine Werkbank", "errors": errors, "raw_iron": raw}
    if int(tb.inv().get("minecraft:furnace", 0)) < 1:
        r = tb.t_craft("furnace", 1)
        log(f"Ofen craften: {r}")
        if int(tb.inv().get("minecraft:furnace", 0)) < 1:
            return {"ok": False, "detail": f"Ofen nicht craftbar: {r.get('detail')}", "errors": errors, "raw_iron": raw}
    # Ofen in der Naehe platzieren
    furnace = None
    near_f = tb.call("/scan", block="minecraft:furnace", radius=4, limit=1).get("pos") or []
    if near_f:
        furnace = tuple(int(v) for v in near_f[0])
    else:
        here = tb.pos()
        bx, by, bz = int(here[0] // 1), int(here[1] // 1), int(here[2] // 1)
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            x, y, z = bx + dx, by, bz + dz
            if block_id(x, y, z) in ("air", "cave_air") and solid_floor(x, y - 1, z):
                tb.t_place(x, y, z, "minecraft:furnace")
                if block_id(x, y, z) == "furnace":
                    furnace = (x, y, z)
                    break
    if furnace is None:
        return {"ok": False, "detail": "kein Platz fuer Ofen", "errors": errors, "raw_iron": raw}
    log(f"Ofen {furnace}")
    if not tb.t_use(*furnace):
        pass
    start = tb.call("/smelt", x=furnace[0], y=furnace[1], z=furnace[2],
                    item="minecraft:raw_iron", count=3, fuel="minecraft:coal")
    log(f"schmelzen: {start}")
    end = time.time() + 120
    while time.time() < end:
        st = tb.call("/smelt/status")
        if not st.get("active"):
            break
        time.sleep(1.5)
    ingots = int(tb.inv().get("minecraft:iron_ingot", 0))
    log(f"Eisenbarren: {ingots} status={tb.call('/smelt/status')}")
    if ingots < 3:
        return {"ok": False, "detail": f"nur {ingots}/3 Eisenbarren", "errors": errors, "raw_iron": raw}
    if not ensure_table_nearby():
        return {"ok": False, "detail": "keine Werkbank fuer Spitzhacke", "errors": errors}
    craft = tb.t_craft("iron_pickaxe", 1)
    log(f"Eisenspitzhacke: {craft}")
    ok = int(tb.inv().get("minecraft:iron_pickaxe", 0)) > 0
    if ok:
        tb.call("/stop")
    return {"ok": ok, "iron_pickaxe": int(tb.inv().get("minecraft:iron_pickaxe", 0)),
            "iron_ingots": ingots, "raw_iron": raw, "errors": errors,
            "detail": "Eisenspitzhacke fertig" if ok else f"Iron-Pickaxe craften fehlgeschlagen: {craft.get('detail')}"}


if __name__ == "__main__":
    result = make_iron_tools()
    print(result)
    raise SystemExit(0 if result.get("ok") else 1)
