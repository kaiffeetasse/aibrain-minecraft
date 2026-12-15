#!/usr/bin/env python3
"""toolbox — atomare Minecraft-Tools mit JSON-Schema fuer Tool-Calling.

Jedes Tool ist EINE Aktion (laufen, graben, setzen, craften, ...). Der Orchestrator
(scripts/mc_agent.py) waehlt sie per Tool-Call; hier wird nur ausgefuehrt und
das Ergebnis als JSON zurueckgegeben. Kein Regex, keine Sonderfaelle.
"""

from __future__ import annotations

import json
import math
import re
import subprocess
import sys
import time
from pathlib import Path
import urllib.parse
import urllib.request

import recherche

PORT = 18799
BASE = f"http://127.0.0.1:{PORT}"
MATERIALS = {
    "sand": "minecraft:sand", "stein": "minecraft:stone", "stone": "minecraft:stone",
    "cobblestone": "minecraft:cobblestone", "holz": "minecraft:oak_log",
    "eiche": "minecraft:oak_log", "dschungel": "minecraft:jungle_log",
    "birke": "minecraft:birch_log", "fichte": "minecraft:spruce_log",
    "erde": "minecraft:dirt", "dirt": "minecraft:dirt", "kies": "minecraft:gravel",
    "gravel": "minecraft:gravel", "kohle": "minecraft:coal_ore",
    "eisen": "minecraft:iron_ore", "iron": "minecraft:iron_ore",
}


def call(path: str, **params) -> dict:
    url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
    try:
        with urllib.request.urlopen(url, timeout=30) as response:
            return json.loads(response.read().decode() or "{}")
    except Exception as error:  # noqa: BLE001
        return {"ok": False, "detail": str(error)}


def resolve(material: str) -> str:
    material = (material or "").lower().strip()
    if material.startswith("minecraft:"):
        return material
    return MATERIALS.get(material, f"minecraft:{material}")


def pos() -> list[float]:
    return call("/state").get("pos") or [0, 0, 0]


def inv() -> dict:
    return call("/inventory").get("items", {})


# ------------------------------------------------------- Vertrag + RCON-Beweis
ENV_FILE = Path.home() / ".secrets" / "aibrain-mc.env"
_RCON = {}


def _rcon_settings() -> tuple[str, str, str]:
    if _RCON:
        return _RCON["host"], _RCON["port"], _RCON["pw"]
    host, port, pw = "100.72.111.97", "25575", ""
    try:
        for line in ENV_FILE.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                key, val = (part.strip().strip('"') for part in line.split("=", 1))
                if key == "AIBRAIN_MC_RCON_PASSWORD":
                    pw = val
                elif key == "AIBRAIN_MC_RCON_HOST":
                    host = val
                elif key == "AIBRAIN_MC_RCON_PORT":
                    port = val
    except OSError:
        pass
    _RCON.update(host=host, port=port, pw=pw)
    return host, port, pw


def rcon(command: str, timeout: int = 20) -> str:
    """RCON-Kommando ueber scripts/rcon.py; letzte Ausgabezeile oder ''."""
    host, port, pw = _rcon_settings()
    if not pw:
        return ""
    script = Path(__file__).resolve().parent / "rcon.py"
    try:
        done = subprocess.run(
            [sys.executable, str(script), "--host", host, "--port", port, "--password", pw, command],
            capture_output=True, text=True, timeout=timeout)
    except Exception:  # noqa: BLE001
        return ""
    text = (done.stdout or done.stderr or "").strip()
    return text.splitlines()[-1] if text else ""


def rcon_pos() -> list[float] | None:
    line = rcon("data get entity SuperAnii Pos")
    match = re.search(r"\[(-?[\d.]+)d?,\s*(-?[\d.]+)d?,\s*(-?[\d.]+)d?\]", line)
    if not match:
        return None
    return [float(match.group(i)) for i in (1, 2, 3)]


def wait_path_done(timeout: float = 90.0) -> dict:
    end = time.time() + timeout
    state = call("/state")
    while time.time() < end and (state.get("path") or 0) > 0:
        time.sleep(1.0)
        state = call("/state")
    return state


_ERROR_PATTERNS = (
    ("unbekanntes Tool", "unknown_tool"),
    ("falsche Argumente", "bad_args"),
    ("nicht angekommen", "not_arrived"),
    ("komme nicht", "unreachable"),
    ("keine Tür", "not_found"),
    ("kein ", "not_found"),
    ("nicht gefunden", "not_found"),
    ("timeout", "timeout"),
    ("Zeit", "timeout"),
)
_CONTRACT_KEYS = {"ok", "value", "evidence", "error", "retryable"}


def normalize(name: str, raw) -> dict:
    """Einheitlicher Tool-Vertrag: ok/value/evidence/error/retryable.

    Zusaetzliche Felder des Handlers bleiben erhalten (Rueckwaertskompatibilitaet).
    """
    if not isinstance(raw, dict):
        raw = {"ok": bool(raw), "value": raw}
    ok = bool(raw.get("ok"))
    detail = str(raw.get("detail") or "")
    err = str(raw.get("error") or "")
    if not ok and not err:
        low = detail.lower()
        err = next((code for needle, code in _ERROR_PATTERNS if needle.lower() in low), "failed")
    evidence = raw.get("evidence") or detail or f"{name}: ok={ok}"
    value = raw.get("value")
    if value is None:
        value = {k: v for k, v in raw.items() if k not in _CONTRACT_KEYS | {"detail"}} or None
    out = dict(raw)
    out.update({"ok": ok, "value": value, "evidence": evidence,
                "error": "" if ok else err, "retryable": bool(raw.get("retryable", False))})
    return out


# ---------------------------------------------------------------- Tool-Handler
def t_state() -> dict:
    state = call("/state")
    p = [round(v, 1) for v in state.get("pos", [])]
    evidence = f"/state pos={p} hp={state.get('health')} dim={state.get('dimension')}"
    return {"ok": bool(state.get("inGame", True)), "pos": p, "hp": state.get("health"),
            "dimension": state.get("dimension"), "detail": state.get("detail"),
            "evidence": evidence}


def t_inventory() -> dict:
    items = {k.split(":")[-1]: v for k, v in inv().items()}
    return {"ok": True, "items": items,
            "evidence": f"/inventory {sum(items.values())} Items in {len(items)} Stapeln"}


def t_scan(block: str, radius: int = 24, limit: int = 5) -> dict:
    result = call("/scan", block=resolve(block), radius=radius, limit=limit)
    hits = result.get("pos") or []
    result["evidence"] = f"/scan {resolve(block)} radius={radius} -> {len(hits)} Treffer"
    return result


def t_move(x: int, z: int, y: int | None = None) -> dict:
    result = call("/move", x=x, y=y if y is not None else int(pos()[1]), z=z)
    if not result.get("ok"):
        return result
    wait_path_done()
    verified = rcon_pos()
    if verified is None:
        result["evidence"] = f"/state pos={[round(v, 1) for v in pos()]} (RCON nicht verfuegbar)"
        return result
    dist = ((verified[0] - x) ** 2 + (verified[2] - z) ** 2) ** 0.5
    result["evidence"] = (f"rcon Pos=({verified[0]:.1f},{verified[1]:.1f},{verified[2]:.1f}) "
                          f"Abstand={dist:.1f} zu Ziel ({x},{z})")
    if dist > 2.5:
        result["ok"] = False
        result["error"] = "not_arrived"
        result["retryable"] = True
    return result


def t_goto(x: int, y: int, z: int) -> dict:
    return call("/goto", x=x, y=y, z=z)


def t_walk_to_player(name: str) -> dict:
    other = call("/player", name=name)
    if not other.get("ok"):
        return other
    target = other["pos"]
    end = time.time() + 120
    while time.time() < end:
        here = pos()
        dx, dz = target[0] - here[0], target[2] - here[2]
        dist = (dx * dx + dz * dz) ** 0.5
        if dist <= 3:
            return {"ok": True, "detail": "angekommen"}
        leg = min(16, dist)
        call("/goto", x=int(here[0] + dx / dist * leg), y=int(here[1]), z=int(here[2] + dz / dist * leg))
        time.sleep(2)
    return {"ok": False, "detail": "nicht angekommen"}


def t_walk_to_house() -> dict:
    """Zum Haus laufen: ueber die Haustuer (Hausmitte kann verbaut sein), 5er-Etappen."""
    door = None
    for kind in ("minecraft:jungle_door", "minecraft:oak_door", "minecraft:spruce_door"):
        spot = (call("/scan", block=kind, radius=16, limit=1).get("pos") or [None])[0]
        if spot and abs(spot[0] - 677) <= 6 and abs(spot[2] + 491) <= 6:
            door = spot
            break
    goal_x, goal_z = (door[0], door[2]) if door else (677, -491)
    goal_y = int(door[1]) if door else 64
    end = time.time() + 600
    while time.time() < end:
        here = pos()
        dx, dz = goal_x - here[0], goal_z - here[2]
        dist = (dx * dx + dz * dz) ** 0.5
        house_dist = ((677 - here[0]) ** 2 + (-491 - here[2]) ** 2) ** 0.5
        dy = goal_y - here[1]
        # F-184b: Hoehe mit pruefen — auf dem Dach (y68) galt "am Haus" schon.
        if (dist <= 2.5 or house_dist <= 3) and abs(dy) <= 2:
            return {"ok": True, "detail": "am Haus"}
        leg = min(5.0, max(dist, 0.5))
        tx, tz = int(here[0] + dx / dist * leg), int(here[2] + dz / dist * leg)
        # F-184b: Hoehe mitnehmen. Vorher blieb y=int(here[1]) — aus dem Stollen
        # (y57) lief der Bot 300 s waagerecht unter dem Haus her statt die Treppe hoch.
        ty = int(round(here[1] + dy * (leg / dist)))
        call("/goto", x=tx, y=ty, z=tz)
        time.sleep(2.5)
        for _ in range(4):
            st = call("/state")
            if not str(st.get("detail", "")).startswith("path"):
                break
            time.sleep(1.0)
    here = pos()
    dist = ((677 - here[0]) ** 2 + (-491 - here[2]) ** 2) ** 0.5
    return {"ok": False, "detail": f"nicht angekommen ({dist:.0f} Bloecke)"}


WOOD_BLOCKS = ("minecraft:oak_log", "minecraft:jungle_log", "minecraft:birch_log",
               "minecraft:spruce_log", "minecraft:acacia_log", "minecraft:dark_oak_log",
               "minecraft:mangrove_log", "minecraft:cherry_log")


def ensure_wood() -> dict:
    """Kein Baum in Sicht: Raster ablaufen, bis ein Stamm im Scan auftaucht."""
    for step in range(4):
        for species in WOOD_BLOCKS:
            if call("/scan", block=species, radius=32, limit=1).get("pos"):
                return {"ok": True, "found": species, "step": step}
        direction = ("north", "east", "south", "west")[step % 4]
        steps = {"north": (0, -32), "east": (32, 0), "south": (0, 32), "west": (-32, 0)}
        dx, dz = steps[direction]
        here = pos()
        approach(here[0] + dx, here[1], here[2] + dz, tolerance=4, timeout=70)
    for species in WOOD_BLOCKS:
        if call("/scan", block=species, radius=32, limit=1).get("pos"):
            return {"ok": True, "found": species}
    return {"ok": False, "detail": "kein Baum nach 4 Richtungen"}


def dig_down(levels: int = 4) -> dict:
    """Treppe nach unten: 3 Bloecke pro Stufe, danach ein Schritt tiefer."""
    here = pos()
    for _ in range(levels):
        x, y, z = int(here[0]), int(here[1]), int(here[2])
        for dy in (0, -1, -2):
            call("/mine", x=x + 1, y=y + dy, z=z)
        call("/move", x=x + 1, y=y - 1, z=z)
        time.sleep(0.5)
        here = pos()
    return {"ok": True, "at": [round(v, 1) for v in pos()]}


def t_mine(block: str, count: int = 1, radius: int = 32) -> dict:
    block_id = resolve(block)
    before = inv().get(block_id, 0)
    woodland = block_id in WOOD_BLOCKS
    directions = (("north", 0, -32), ("east", 32, 0), ("south", 0, 32), ("west", -32, 0))
    detail = "kein Ziel"
    for attempt in range(5):
        found = call("/scan", block=block_id, radius=radius, limit=1).get("pos")
        if not found and woodland:
            for species in WOOD_BLOCKS:
                if call("/scan", block=species, radius=radius, limit=1).get("pos"):
                    block_id = species
                    found = True
                    break
        if not found and "coal" in block_id and pos()[1] > 54:
            dig_down(4)
            found = call("/scan", block=block_id, radius=radius, limit=1).get("pos")
        if found:
            started = call("/job", block=block_id, count=count, radius=radius)
            if started.get("ok"):
                end = time.time() + 240
                while time.time() < end:
                    status = call("/job/status")
                    if not status.get("active"):
                        break
                    time.sleep(2)
                detail = status.get("detail", detail)
                gained = inv().get(block_id, 0) - before
                if gained >= count:
                    return {"ok": True, "gained": gained, "wanted": count, "block": block_id,
                            "evidence": f"inventory {block_id}: {before} -> {inv().get(block_id, 0)}"}
                if "Standplatz" not in str(status.get("lastError", "")) and "kein " not in str(detail):
                    break  # abgebrochen aus anderem Grund (Hazard/HP)
            else:
                detail = started.get("detail", "Job nicht gestartet")
        # Nichts erreichbares hier: 32 Bloecke weiter suchen, beim 3. Versuch
        # zielgerichtet zum naechsten Wald (RCON-locate: 932,66,-652).
        if woodland and attempt == 2:
            approach(932, 66, -652, tolerance=10, timeout=180)
            continue
        _, dx, dz = directions[attempt % 4]
        here = pos()
        approach(here[0] + dx, here[1], here[2] + dz, tolerance=4, timeout=60)
    return {"ok": False, "gained": inv().get(block_id, 0) - before, "wanted": count,
            "block": block_id, "detail": detail,
            "evidence": f"inventory {block_id}: {before} -> {inv().get(block_id, 0)}; detail={detail}"}


def t_mine_block_at(x: int, y: int, z: int) -> dict:
    return call("/mine", x=x, y=y, z=z)


def t_place(x: int, y: int, z: int, item: str | None = None) -> dict:
    """/place braucht das Item in der Hotbar; bei 'laeuft hin' (pending) warten und erneut setzen."""
    if item:
        item = resolve(item)
        call("/hotbar", item=item)
    opts = {"item": item} if item else {}
    result = call("/place", x=x, y=y, z=z, **opts)
    for _ in range(4):
        if result.get("ok") or not result.get("pending"):
            break
        wait_path_done(timeout=45)
        result = call("/place", x=x, y=y, z=z, **opts)
    if not result.get("ok") and item and "hotbar" in str(result.get("detail", "")):
        call("/hotbar", item=item)
        result = call("/place", x=x, y=y, z=z, **opts)
    return result


def ensure_table_here() -> bool:
    """Tisch in Reichweite sicherstellen: finden, sonst craften (inkl. Bretter), sonst platzieren.

    "kein Tisch verfuegbar" ist kein gueltiger Fehler: fehlt der Tisch, wird er
    deterministisch aus Brettern (und die aus Stammen) gecraftet und abgelegt.
    """
    near = call("/scan", block="minecraft:crafting_table", radius=3, limit=1)
    if near.get("pos"):
        return True
    # 1) Tisch-Item sicherstellen: fehlt es, Bretter -> Tisch craften
    if not inv().get("minecraft:crafting_table"):
        planks = available_planks()
        if inv().get(planks, 0) < 4:
            # Bretter aus Staemmen craften, bis 4 da sind (available_planks hat schon Sorte gewaehlt)
            call("/craft", item=planks, count=2)
        made = call("/craft", item="minecraft:crafting_table", count=1)
        if not made.get("ok") and str(made.get("detail", "")).strip() == "fehlt: planks":
            call("/craft", item=planks, count=1)
            made = call("/craft", item="minecraft:crafting_table", count=1)
        if not made.get("ok") or not inv().get("minecraft:crafting_table"):
            return False
    # 2) Platzieren: freie Zelle mit fester Unterlage in Armlaenge, t_place holt Item in die Hotbar
    here = pos()
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
        x, y, z = int(here[0]) + dx, int(here[1]), int(here[2]) + dz
        if not call("/block", x=x, y=y, z=z).get("passable"):
            continue
        if call("/block", x=x, y=y - 1, z=z).get("passable"):
            continue  # keine feste Unterlage
        res = t_place(x, y, z, "minecraft:crafting_table")
        if res.get("ok") or res.get("pending"):
            wait_path_done(timeout=45)
            if call("/block", x=x, y=y, z=z).get("id") == "minecraft:crafting_table":
                t_use(x, y, z)
                return True
    # 3) Etwas weiter suchen/gehen: vorhandenen Tisch in 12 Bloecken anlaufen
    far = (call("/scan", block="minecraft:crafting_table", radius=12, limit=1).get("pos") or [None])[0]
    if far and approach(far[0], far[1], far[2], tolerance=3.0, timeout=30):
        return True
    return False


LOGS = ("oak_log", "spruce_log", "birch_log", "jungle_log", "acacia_log", "dark_oak_log", "mangrove_log", "cherry_log")


def available_planks() -> str:
    """Bretter-Sorte, die wir gerade wirklich craften koennen (nicht fest 'oak')."""
    stock = inv()
    for log in LOGS:
        if stock.get("minecraft:" + log):
            return "minecraft:" + log.replace("_log", "_planks")
    for log in LOGS:
        if stock.get("minecraft:" + log.replace("_log", "_planks")):
            return "minecraft:" + log.replace("_log", "_planks")
    return "minecraft:oak_planks"


def t_craft(item: str, count: int = 1) -> dict:
    item = resolve(item)
    if item == "minecraft:oak_planks":
        # Nur auf eine vorhandene Stamm-Sorte umbiegen; sonst meldet der Mod korrekt
        # "fehlt: oak_log" statt eine Sorte ohne Stamm zu waehlen (mangrove_planks-Bug).
        log = next((l for l in LOGS if inv().get("minecraft:" + l)), None)
        if log:
            item = "minecraft:" + log.replace("_log", "_planks")
    before = inv().get(item, 0)
    result: dict = {}
    table_opens = 0
    # Fehlende Vorstufen (Tisch, Bretter, Staebe) rekursiv beschaffen und neu versuchen.
    for _ in range(6):
        result = call("/craft", item=item, count=count)
        detail = str(result.get("detail", "")).strip()
        if detail == "crafting_table_noetig":
            if table_opens >= 3 or not ensure_table_here():
                return {"ok": False, "detail": "kein Tisch verfügbar", "evidence": result.get("detail", "")}
            # Der Mod schliesst das Menue nach jedem Fehlversuch — Tisch jedes Mal neu oeffnen.
            spot = (call("/scan", block="minecraft:crafting_table", radius=4, limit=1).get("pos") or [None])[0]
            if spot:
                t_use(spot[0], spot[1], spot[2])
                time.sleep(0.8)
            table_opens += 1
            continue
        if detail.startswith("fehlt:"):
            missing = detail.split(":", 1)[1].strip()
            if missing in ("stick", "sticks"):
                if item not in ("minecraft:stick",) and t_craft("stick", 1).get("ok"):
                    continue
            elif missing == "planks":
                planks = available_planks()
                has_source = any(inv().get("minecraft:" + log) for log in LOGS) or inv().get(planks, 0) >= 2
                # Nicht in Bretter -> Bretter -> Bretter rekursieren (Endlosschleife offline).
                if item != planks and has_source and t_craft(planks, 2).get("ok"):
                    continue
            elif missing == "crafting_table":
                if ensure_table_here() and call("/scan", block="minecraft:crafting_table", radius=4, limit=1).get("pos"):
                    continue
        break
    after = inv().get(item, 0)
    result["evidence"] = f"inventory {item}: {before} -> {after} (Zuwachs {after - before})"
    if result.get("ok") and after - before < count:
        result["ok"] = False
        result["error"] = "inventory_unchanged"
        result["retryable"] = True
    return result


def approach(x: int, y: int, z: int, tolerance: float = 3.0, timeout: float = 60,
             allow_door: bool = True) -> bool:
    """In Reichweite laufen: kurze Etappen, sonst geradeaus."""
    end = time.time() + timeout
    while time.time() < end:
        here = pos()
        dx, dz = x - here[0], z - here[2]
        dist = (dx * dx + dz * dz) ** 0.5
        if dist <= tolerance:
            return True
        leg = min(12, dist - tolerance + 1)
        call("/goto", x=int(here[0] + dx / dist * leg), y=int(here[1]), z=int(here[2] + dz / dist * leg))
        time.sleep(1.5)
        after = pos()
        if abs(after[0] - here[0]) < 0.8 and abs(after[2] - here[2]) < 0.8:
            if allow_door:
                t_door("open")  # Hindernis ist oft die geschlossene Haustuer
            call("/move", x=int(here[0] + dx / dist * leg), y=int(here[1]), z=int(here[2] + dz / dist * leg))
            time.sleep(1.5)
    return False


def in_reach(x: int, y: int, z: int, limit: float = 4.5) -> bool:
    """Block wirklich in Griffweite (3D, Augenhöhe) — horizontale Naehe reicht nicht."""
    here = pos()
    dx, dy, dz = x + 0.5 - here[0], y + 0.5 - (here[1] + 1.6), z + 0.5 - here[2]
    return (dx * dx + dy * dy + dz * dz) ** 0.5 <= limit


def t_use(x: int, y: int, z: int) -> dict:
    if not approach(x, y, z):
        return {"ok": False, "detail": "komme nicht an den Block heran"}
    call("/goto", x=x, y=y, z=z)
    time.sleep(0.6)
    return call("/use", x=x, y=y, z=z)


def t_hold(item: str) -> dict:
    return call("/hold", item=item)


def t_attack(seconds: int = 10) -> dict:
    return call("/fight", seconds=seconds)


def t_chat(text: str) -> dict:
    return call("/chat", text=text[:220])


def t_stop() -> dict:
    return call("/stop")


def t_wait(seconds: float = 1) -> dict:
    time.sleep(float(seconds))
    return {"ok": True}


def t_door(mode: str = "close") -> dict:
    want_open = mode == "open"
    for door in ("minecraft:jungle_door", "minecraft:oak_door", "minecraft:spruce_door"):
        found = call("/scan", block=door, radius=12, limit=1)
        spot = (found.get("pos") or [None])[0]
        if not spot:
            continue
        x, y, z = int(spot[0]), int(spot[1]), int(spot[2])
        if bool(call("/block", x=x, y=y, z=z).get("passable")) == want_open:
            return {"ok": True, "detail": f"Tür schon {'offen' if want_open else 'zu'}", "pos": spot}
        # Erst rangehen — /use ausserhalb der Griffweite toggelt nicht.
        if not approach(x, y, z, tolerance=3.0, timeout=12, allow_door=False) or not in_reach(x, y, z):
            return {"ok": False, "detail": "komme nicht an die Tür", "pos": spot}
        call("/use", x=x, y=y, z=z)
        time.sleep(0.3)
        ok = bool(call("/block", x=x, y=y, z=z).get("passable")) == want_open
        return {"ok": ok, "detail": f"Tür {mode}" if ok else "Tür hat nicht geschaltet", "pos": spot}
    return {"ok": False, "detail": "keine Tür in der Nähe"}


def t_eat(item: str = "") -> dict:
    """Nahrung essen: Item in die Hand legen (Hotbar + hold) und /eat ausloesen."""
    stock = inv()
    foods = [resolve(item)] if item else ["minecraft:bread", "minecraft:cooked_beef", "minecraft:cooked_porkchop",
                                          "minecraft:cooked_chicken", "minecraft:baked_potato", "minecraft:apple",
                                          "minecraft:carrot", "minecraft:beef", "minecraft:porkchop"]
    chosen = next((f for f in foods if stock.get(f, 0) > 0), None)
    if not chosen:
        return {"ok": False, "detail": "kein Essen im Inventar"}
    before_items = stock.get(chosen, 0)
    before_food = call("/state").get("food")
    call("/hotbar", item=chosen)
    call("/hold", item=chosen)
    result = call("/eat")
    after = inv().get(chosen, 0)
    after_food = call("/state").get("food")
    ok = bool(result.get("ok")) and (after < before_items or (after_food or 0) > (before_food or 0))
    return {"ok": ok, "item": chosen, "before": before_food, "after": after_food,
            "detail": result.get("detail", "") or f"{chosen} gegessen"}


def t_check_area_safety(x: int, y: int, z: int, radius: int = 4) -> dict:
    """Lava/Feuer/Abgrund/Feinde um einen Punkt pruefen (Pflicht vor Grab-Tools)."""
    hazards = []
    for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
        block = call("/block", x=x + dx, y=y + dy, z=z + dz).get("id", "")
        if "lava" in block:
            hazards.append(f"lava@{dx},{dy},{dz}")
        if block in ("minecraft:fire", "minecraft:soul_fire"):
            hazards.append(f"fire@{dx},{dy},{dz}")
    drop = 0
    for depth in range(1, 5):
        block = call("/block", x=x, y=y - depth, z=z)
        if block.get("passable"):
            drop = depth
        else:
            break
    if drop >= 3:
        hazards.append(f"fall>{drop}")
    mobs = [e for e in call("/entities", radius=radius).get("entities", [])
            if any(k in e.get("type", "") for k in ("zombie", "skeleton", "spider", "creeper", "witch", "husk", "drowned", "enderman"))]
    if mobs:
        hazards.append("mobs:" + ",".join(sorted({m["type"].split(":")[-1] for m in mobs})))
    return {"ok": len(hazards) == 0, "safe": not hazards, "hazards": hazards,
            "drop": drop, "detail": "sicher" if not hazards else "; ".join(hazards)}


def t_obtain_flint(max_cycles: int = 25) -> dict:
    """Kies abbauen bis mindestens 1 Flint im Inventar ist (Drops sammelt die Job-Engine)."""
    before = inv().get("minecraft:flint", 0)
    for cycle in range(max_cycles):
        if inv().get("minecraft:flint", 0) > before:
            return {"ok": True, "flint": inv().get("minecraft:flint", 0), "cycles": cycle}
        spot = call("/scan", block="minecraft:gravel", radius=24, limit=1).get("pos")
        if not spot:
            break
        started = call("/job", block="minecraft:gravel", count=1, radius=24)
        if not started.get("ok"):
            break
        end = time.time() + 60
        while time.time() < end and call("/job/status").get("active"):
            time.sleep(1.5)
        time.sleep(0.8)
    got = inv().get("minecraft:flint", 0)
    return {"ok": got > before, "flint": got, "before": before,
            "detail": f"flint {before}->{got}"}


def t_ensure_workstation(station: str = "crafting_table") -> dict:
    """Werkstation in Reichweite sicherstellen: finden, platzieren oder craften."""
    station = resolve(station) if station.startswith(("crafting", "furnace")) else f"minecraft:{station}"
    spot = call("/scan", block=station, radius=6, limit=1).get("pos")
    if spot:
        return {"ok": True, "pos": spot[0], "detail": f"{station} vorhanden"}
    if not inv().get(station):
        made = t_craft(station, 1)
        if not made.get("ok"):
            return {"ok": False, "detail": f"{station} nicht craftbar: {made.get('detail')}"}
    here = pos()
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1)):
        x, y, z = int(here[0]) + dx, int(here[1]), int(here[2]) + dz
        if call("/block", x=x, y=y, z=z).get("passable") and t_place(x, y, z, station).get("ok"):
            return {"ok": True, "pos": [x, y, z], "detail": f"{station} platziert"}
    return {"ok": False, "detail": "kein Platz fuer " + station}


def t_deposit(item: str, count: int = 64, x: int | None = None, y: int | None = None, z: int | None = None) -> dict:
    """Items in die nächste Kiste legen (oder in die Kiste an x/y/z)."""
    if x is None or y is None or z is None:
        chests = call("/scan", block="minecraft:chest", radius=32, limit=1)
        spot = (chests.get("pos") or [None])[0]
        if not spot:
            return {"ok": False, "detail": "keine Kiste in der Nähe"}
        x, y, z = spot
    if not approach(x, y, z):
        return {"ok": False, "detail": "komme nicht an die Kiste heran"}
    started = call("/deposit", item=resolve(item), count=count, x=x, y=y, z=z)
    if not started.get("ok"):
        return started
    end = time.time() + 30
    while time.time() < end:
        status = call("/deposit/status")
        if not status.get("active"):
            return status
        time.sleep(0.5)
    return {"ok": False, "detail": "Kiste reagiert nicht"}


HOME = (677, 64, -491)


def resolve_target(target) -> tuple[float, float, float] | None:
    """Generisches Ziel: "x,y,z" | Spielername | "home"."""
    text = str(target or "").strip()
    if text.lower() in ("home", "haus", "house"):
        return float(HOME[0]), float(HOME[1]), float(HOME[2])
    if "," in text:
        parts = [p.strip() for p in text.split(",")]
        if len(parts) >= 3 and all(p.lstrip("-").isdigit() for p in parts[:3]):
            return float(parts[0]), float(parts[1]), float(parts[2])
    other = call("/player", name=text)
    if other.get("ok"):
        spot = other["pos"]
        return spot[0], spot[1], spot[2]
    return None


def t_move_to(target: str) -> dict:
    """Ein Tool fuer alle Ziele: Koordinaten, Spieler oder 'home'."""
    spot = resolve_target(target)
    if spot is None:
        return {"ok": False, "detail": f"Ziel nicht gefunden: {target}"}
    ok = approach(int(spot[0]), int(spot[1]), int(spot[2]), tolerance=3.0, timeout=150)
    here = pos()
    return {"ok": ok, "at": [round(v, 1) for v in here], "target": [round(v, 1) for v in spot]}


def t_inventory_move(item: str, to: str = "hotbar", count: int | None = None,
                     x: int | None = None, y: int | None = None, z: int | None = None) -> dict:
    """Ein Tool fuer Inventarbewegungen: hotbar | chest | drop."""
    to = (to or "hotbar").lower()
    if to in ("hotbar", "hand"):
        return call("/hotbar", item=resolve(item))
    if to in ("chest", "kiste", "container"):
        if x is None:
            chests = call("/scan", block="minecraft:chest", radius=32, limit=1)
            spot = (chests.get("pos") or [None])[0]
            if not spot:
                return {"ok": False, "detail": "keine Kiste in der Nähe"}
            x, y, z = spot
        if not approach(x, y if y is not None else int(pos()[1]), z):
            return {"ok": False, "detail": "komme nicht an die Kiste"}
        return call("/deposit", item=resolve(item), count=count or inv().get(resolve(item), 0), x=x, y=y, z=z)
    return {"ok": False, "detail": f"Ziel {to} nicht gebaut"}


# ------------------------------------------------- Perception & Entitaeten
def t_inspect_block(x: int, y: int, z: int) -> dict:
    data = call("/block", x=x, y=y, z=z)
    return {"ok": "id" in data or "block" in data, **data}


def t_scan_entities(radius: int = 16) -> dict:
    return call("/entities", radius=radius)


def t_follow_entity(name: str, distance: float = 3) -> dict:
    end = time.time() + 60
    while time.time() < end:
        found = [e for e in call("/entities", radius=32).get("entities", [])
                 if name.lower() in e.get("type", "").lower() or name.lower() in e.get("item", "")]
        if not found:
            return {"ok": False, "detail": f"{name} nicht in Sicht"}
        target = found[0]
        if target["dist"] <= distance + 1:
            return {"ok": True, "dist": target["dist"]}
        approach(target["pos"][0], target["pos"][1], target["pos"][2], tolerance=distance, timeout=30)
    return {"ok": False, "detail": "nicht herangekommen"}


def t_collect_drops(radius: int = 12) -> dict:
    drops = [e for e in call("/entities", radius=radius).get("entities", []) if e.get("item")]
    picked = 0
    for drop in drops[:8]:
        x, y, z = drop["pos"]
        if approach(x, y, z, tolerance=1.5, timeout=20):
            picked += 1
    return {"ok": picked > 0, "collected": picked, "seen": len(drops)}


def t_flee(distance: int = 12) -> dict:
    threat = [e for e in call("/entities", radius=16).get("entities", [])
              if any(k in e.get("type", "") for k in ("zombie", "skeleton", "spider", "creeper", "witch", "husk", "drowned"))]
    below = call("/block", x=int(pos()[0]), y=int(pos()[1]) - 1, z=int(pos()[2]))
    if not threat and "lava" not in str(below) and "water" not in str(below):
        return {"ok": True, "detail": "keine Gefahr in der Nähe"}
    here = pos()
    if threat:
        t = threat[0]["pos"]
        dx, dz = here[0] - t[0], here[2] - t[2]
    else:
        dx, dz = 1.0, 1.0
    dist = (dx * dx + dz * dz) ** 0.5 or 1.0
    goal = (here[0] + dx / dist * distance, here[2] + dz / dist * distance)
    ok = approach(goal[0], here[1], goal[1], tolerance=2, timeout=40)
    return {"ok": ok, "detail": f"geflohen vor {threat[0]['type'] if threat else 'Gelände'}",
            "at": [round(v, 1) for v in pos()]}


# ------------------------------------------------- Bauen
BLUEPRINTS = {
    "shelter": [(dx, dy, dz) for dy in range(2) for dx in range(3) for dz in range(3) if not (dx == dz == 1 and dy == 0)],
    "wall": [(dx, dy, 0) for dy in range(2) for dx in range(4)],
    "bridge": [(dx, 0, 0) for dx in range(6)],
}


BUILD_MATERIALS = ("minecraft:cobblestone", "minecraft:dirt", "minecraft:mud", "minecraft:stone",
                   "minecraft:diorite", "minecraft:sandstone", "minecraft:gravel", "minecraft:oak_planks",
                   "minecraft:jungle_planks", "minecraft:sand")


def best_building_block() -> str | None:
    stock = inv()
    ranked = sorted(((stock.get(block, 0), block) for block in BUILD_MATERIALS), reverse=True)
    return ranked[0][1] if ranked and ranked[0][0] > 0 else None


def _base_fits(pattern: list[tuple[int, int, int]], x: int, y: int, z: int, body: set | None = None) -> bool:
    """Alle Blueprint-Zellen sind Luft, haben Auflage und keine liegt in der eigenen Koerperzelle."""
    if body is None:
        here = pos()
        fx, fy, fz = math.floor(here[0]), math.floor(here[1]), math.floor(here[2])
        body = {(fx, fy, fz), (fx, fy + 1, fz)}
    for dx, dy, dz in pattern:
        cell = (x + dx, y + dy, z + dz)
        if cell in body:
            return False
        if not call("/block", x=cell[0], y=cell[1], z=cell[2]).get("passable"):
            return False
    for dx, dy, dz in pattern:
        if dy != 0:
            continue
        if call("/block", x=x + dx, y=y - 1, z=z + dz).get("passable"):
            return False
    return True


def find_build_base(pattern: list[tuple[int, int, int]], x: int, y: int, z: int, radius: int = 5) -> tuple[int, int, int] | None:
    """Freie Bauflaeche in der Naehe suchen (Terrain ist oft schon belegt).

    Ein /box-Aufruf liefert das ganze Umfeld; Kandidaten mit Luft-Zellen und Auflage
    werden danach exakt per /block geprueft.
    """
    span_x = max(dx for dx, _, _ in pattern) - min(dx for dx, _, _ in pattern)
    span_z = max(dz for _, _, dz in pattern) - min(dz for _, _, dz in pattern)
    y_low = y - 3
    height = 8
    width = radius * 2 + 1 + span_x
    depth = radius * 2 + 1 + span_z
    box = call("/box", x0=x - radius, y0=y_low, z0=z - radius, w=width, h=height, d=depth)
    if not box.get("ok"):
        return None
    palette = box.get("palette", [])
    grid = box.get("grid", [])
    air = {i for i, name in enumerate(palette)
           if name in ("minecraft:air", "minecraft:cave_air", "minecraft:void_air")}

    def cell(px: int, py: int, pz: int):
        ix, iy, iz = px - (x - radius), py - y_low, pz - (z - radius)
        if not (0 <= ix < width and 0 <= iy < height and 0 <= iz < depth):
            return None
        return grid[iy][iz][ix]

    here = pos()
    fx, fy, fz = math.floor(here[0]), math.floor(here[1]), math.floor(here[2])
    body = {(fx, fy, fz), (fx, fy + 1, fz)}
    candidates = sorted((abs(dy), dx * dx + dz * dz, dx, dy, dz)
                        for dx in range(-radius, radius + 1)
                        for dz in range(-radius, radius + 1)
                        for dy in range(-3, 4))
    for _, _, dx, dy, dz in candidates:
        bx, by, bz = x + dx, y + dy, z + dz
        if any((bx + px, by + py, bz + pz) in body for px, py, pz in pattern):
            continue
        if any(cell(bx + px, by + py, bz + pz) not in air for px, py, pz in pattern):
            continue
        if any(cell(bx + px, by - 1, bz + pz) in (None, *air)
               for px, py, pz in pattern if py == 0):
            continue
        if _base_fits(pattern, bx, by, bz, body):
            return bx, by, bz
    return None


def t_build_structure(blueprint: str, x: int, y: int, z: int, item: str | None = None) -> dict:
    pattern = BLUEPRINTS.get(blueprint)
    if not pattern:
        return {"ok": False, "detail": f"kein Blueprint {blueprint}"}
    if item:
        stock = inv()
        order = [resolve(item)] if stock.get(resolve(item), 0) > 0 else []
    else:
        stock = inv()
        order = sorted((b for b in BUILD_MATERIALS if stock.get(b, 0) > 0),
                       key=lambda b: stock.get(b, 0), reverse=True)
    if not order:
        return {"ok": False, "detail": "kein Baumaterial im Inventar"}
    if not _base_fits(pattern, x, y, z):
        spot = find_build_base(pattern, x, y, z)
        if not spot:
            return {"ok": False, "detail": "keine freie Bauflaeche in der Naehe", "placed": 0, "planned": len(pattern)}
        x, y, z = spot
    here = pos()
    if ((here[0] - x) ** 2 + (here[2] - z) ** 2) ** 0.5 > 4.0:
        approach(x, y, z, tolerance=3, timeout=60)
    call("/hotbar", item=order[0])
    placed = 0
    for dx, dy, dz in pattern:
        live = inv()
        material = next((b for b in order if live.get(b, 0) > 0), None)
        if not material:
            break
        if t_place(x + dx, y + dy, z + dz, material).get("ok"):
            placed += 1
    return {"ok": placed >= len(pattern) * 0.6, "placed": placed, "planned": len(pattern),
            "base": [x, y, z]}


def t_dig_tunnel(direction: str = "north", length: int = 4) -> dict:
    steps = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}
    if direction not in steps:
        return {"ok": False, "detail": "Richtung north/south/east/west"}
    dx, dz = steps[direction]
    dug = 0
    for _ in range(length):
        here = pos()
        for y in (int(here[1]), int(here[1]) + 1):
            if call("/mine", x=int(here[0]) + dx, y=y, z=int(here[2]) + dz).get("ok"):
                dug += 1
        call("/move", x=int(here[0]) + dx, y=int(here[1]), z=int(here[2]) + dz)
        time.sleep(0.6)
    return {"ok": dug >= length, "blocks": dug, "length": length}


def t_explore(direction: str = "north", distance: int = 64) -> dict:
    steps = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}
    if direction not in steps:
        return {"ok": False, "detail": "Richtung north/south/east/west"}
    dx, dz = steps[direction]
    start = pos()
    goal = (start[0] + dx * distance, start[1], start[2] + dz * distance)
    ok = approach(goal[0], goal[1], goal[2], tolerance=4, timeout=180)
    return {"ok": ok, "from": [round(v, 1) for v in start], "at": [round(v, 1) for v in pos()]}


# ------------------------------------------------- Ofen / Kiste / Essen
def t_smelt(item: str, fuel: str = "coal", count: int = 1) -> dict:
    started = call("/smelt", item=resolve(item), fuel=resolve(fuel), count=count)
    if not started.get("ok"):
        return started
    end = time.time() + 240
    while time.time() < end:
        status = call("/smelt/status")
        if not status.get("active"):
            return {"ok": status.get("made", 0) >= count, **status}
        time.sleep(3)
    return {"ok": False, "detail": "Ofen zu langsam"}


def t_manage_chest(action: str = "deposit", items: dict | None = None) -> dict:
    action = (action or "deposit").lower()
    if action in ("deposit", "einlagern"):
        result = {}
        for item, amount in (items or {}).items():
            result = t_inventory_move(item, to="chest", count=amount)
            if not result.get("ok"):
                return result
        return {"ok": True, **result}
    return {"ok": False, "detail": "withdraw noch nicht gebaut"}


def t_consume(item: str = "") -> dict:
    return t_eat(item)


# ------------------------------------------------- Wegpunkte
WAYPOINTS = Path(__file__).resolve().parent.parent / "docs" / "waypoints.json"


def _load_waypoints() -> dict:
    try:
        return json.loads(WAYPOINTS.read_text())
    except Exception:  # noqa: BLE001
        return {}


def t_waypoint(action: str, name: str = "", x: int | None = None, y: int | None = None, z: int | None = None) -> dict:
    points = _load_waypoints()
    if action == "save":
        here = pos() if x is None else [x, y, z]
        points[name or "punkt"] = [round(v, 1) for v in here]
        WAYPOINTS.parent.mkdir(exist_ok=True)
        WAYPOINTS.write_text(json.dumps(points, indent=1))
        return {"ok": True, "saved": {name: points[name or "punkt"]}}
    if action == "recall":
        spot = points.get(name)
        return {"ok": spot is not None, "waypoint": name, "pos": spot}
    if action == "list":
        return {"ok": True, "waypoints": list(points.keys())}
    return {"ok": False, "detail": "action save/recall/list"}


def t_make_farm(plots: int = 2) -> dict:
    """Hacke craften, Erde/Gras ackern, Samen setzen - am Weltzustand geprueft."""
    if not inv().get("minecraft:wooden_hoe"):
        made = t_craft("wooden_hoe", 1)
        if not made.get("ok"):
            return {"ok": False, "detail": f"Hacke nicht craftbar: {made.get('detail')}"}
    def _find_spots() -> list[tuple[int, int, int]]:
        here = pos()
        found: list[tuple[int, int, int]] = []
        for kind in ("minecraft:grass_block", "minecraft:dirt"):
            for spot in (call("/scan", block=kind, radius=16, limit=32).get("pos") or []):
                x, y, z = int(spot[0]), int(spot[1]), int(spot[2])
                above = call("/block", x=x, y=y + 1, z=z)
                # Ackern braucht LUFT darueber — Ranken sind passable, blockieren aber die Hacke.
                if above.get("id") not in ("minecraft:air", "minecraft:cave_air"):
                    continue
                if (x, y, z) not in found:
                    found.append((x, y, z))
        # 3D-Abstand: auch Boden unter dem Bot (Baum/Anhoehe) beruecksichtigen.
        found.sort(key=lambda s: (s[0] - here[0]) ** 2 + (s[1] - here[1]) ** 2 + (s[2] - here[2]) ** 2)
        return found

    def _till(spots: list[tuple[int, int, int]]) -> list[tuple[int, int, int]]:
        """Nur erreichbare Bloecke ackern; unerreichbare (Wand/Loch) ueberspringen."""
        done: list[tuple[int, int, int]] = []
        attempts = 0
        for x, y, z in spots:
            if len(done) >= plots or attempts >= 6:
                break
            attempts += 1
            if not approach(x, y, z, tolerance=2.5, timeout=8) or not in_reach(x, y, z):
                continue
            call("/hotbar", item="minecraft:wooden_hoe")
            call("/use", x=x, y=y, z=z)
            if call("/block", x=x, y=y, z=z).get("id") == "minecraft:farmland":
                done.append((x, y, z))
        return done

    def _find_farmland() -> list[tuple[int, int, int]]:
        """Leeres Farmland in der Naehe: direkt bepflanzbar, kein Ackern noetig."""
        here = pos()
        found: list[tuple[int, int, int]] = []
        for spot in (call("/scan", block="minecraft:farmland", radius=12, limit=16).get("pos") or []):
            x, y, z = int(spot[0]), int(spot[1]), int(spot[2])
            if call("/block", x=x, y=y + 1, z=z).get("id") in ("minecraft:air", "minecraft:cave_air"):
                found.append((x, y, z))
        found.sort(key=lambda s: abs(s[0] - here[0]) + abs(s[2] - here[2]))
        return found

    call("/hotbar", item="minecraft:wooden_hoe")
    tilled = _find_farmland()[:plots]
    if len(tilled) < plots:
        spots = [s for s in _find_spots() if s not in tilled]
        tilled = tilled + _till(spots)
    if len(tilled) < plots:
        # Hier ist Stein-/Baumboden: naechste Grasflaeche suchen und hingehen.
        for kind in ("minecraft:grass_block", "minecraft:dirt"):
            for ground in (call("/scan", block=kind, radius=48, limit=6).get("pos") or []):
                if len(tilled) >= plots:
                    break
                approach(ground[0], ground[1], ground[2], tolerance=3.0, timeout=12)
                tilled = tilled + _find_farmland()[:max(0, plots - len(tilled))]
                tilled = tilled + _till([s for s in _find_spots() if s not in tilled])
                if tilled:
                    break
    if not tilled:
        return {"ok": False, "detail": "Ackern hat nicht gewirkt"}
    # F-184b: Samen-Bestand mit der Anzahl der Ackerflaechen vergleichen, nicht nur
    # "irgendein Samen da". Vorher blieb 1 Samen fuer 2 Felder liegen -> nur 1 gepflanzt.
    detail = ""
    if inv().get("minecraft:wheat_seeds", 0) < len(tilled):
        got = t_get_seeds(len(tilled))
        detail = got.get("detail", "")
        if inv().get("minecraft:wheat_seeds", 0) == 0:
            return {"ok": False, "detail": f"keine Samen: {detail}",
                    "farmland": len(tilled), "planted": 0, "seeds": 0}
    call("/hotbar", item="minecraft:wheat_seeds")
    planted = 0
    for x, y, z in tilled:
        # Nicht auf das Farmland laufen (trampelt) — nur in Reichweite gehen.
        if approach(x, y, z, tolerance=3.0, timeout=10) and in_reach(x, y, z):
            call("/use", x=x, y=y, z=z)
        if call("/block", x=x, y=y + 1, z=z).get("id") == "minecraft:wheat":
            planted += 1
    out = {"ok": planted > 0, "farmland": len(tilled), "planted": planted}
    if detail:
        out["detail"] = detail
    return out


def t_get_seeds(need: int = 2, max_blocks: int = 64) -> dict:
    """Samen holen: erst Gras abbauen (Bueschel in Griffweite in einem Halt),
    dann stehenden Weizen ernten (liefert sicher Samen). Am Inventar geprueft."""
    def seeds() -> int:
        return inv().get("minecraft:wheat_seeds", 0)

    if seeds() >= need:
        return {"ok": True, "seeds": seeds(), "mined": 0, "harvested": 0}
    mined = 0
    harvested = 0
    end = time.time() + 120
    kinds = ("minecraft:short_grass", "minecraft:tall_grass")

    def fetch(x: int, y: int, z: int) -> bool:
        """An den Block heran und in Griffweite kommen (auch bergauf/bergab)."""
        if in_reach(x, y, z):
            return True
        here = pos()
        dist = ((x - here[0]) ** 2 + (y - here[1]) ** 2 + (z - here[2]) ** 2) ** 0.5
        # F-188: 8s reichten fuer 20 Bloecke nicht — jeder Halm kostete einen Timeout.
        timeout = max(8.0, min(25.0, 4.0 + dist * 0.5))
        return approach(x, y, z, tolerance=2.5, timeout=timeout) and in_reach(x, y, z)

    def harvest_grass(stop_at: float) -> None:
        nonlocal mined
        tried: set[tuple[int, int, int]] = set()
        fails = 0
        while time.time() < stop_at and seeds() < need and mined < max_blocks:
            here = pos()
            cands: list[tuple[int, int, int]] = []
            for kind in kinds:
                for s in (call("/scan", block=kind, radius=48, limit=32).get("pos") or []):
                    spot = (int(s[0]), int(s[1]), int(s[2]))
                    if spot not in tried:
                        cands.append(spot)
            if not cands:
                return
            cands.sort(key=lambda s: (s[0] - here[0]) ** 2 + (s[1] - here[1]) ** 2 + (s[2] - here[2]) ** 2)
            moved = False
            for x, y, z in cands:
                if time.time() >= stop_at or seeds() >= need or mined >= max_blocks:
                    return
                if call("/block", x=x, y=y, z=z).get("id") not in kinds:
                    tried.add((x, y, z))
                    continue
                if not fetch(x, y, z):
                    tried.add((x, y, z))
                    fails += 1
                    if fails >= 4:
                        return
                    continue
                fails = 0
                # Alle Bueschel in Griffweite in einem Halt abraeumen, statt fuer jeden
                # einzelnen Halm durch die Gegend zu laufen.
                batch: list[tuple[int, int, int]] = []
                for kind in kinds:
                    for s in (call("/scan", block=kind, radius=6, limit=32).get("pos") or []):
                        spot = (int(s[0]), int(s[1]), int(s[2]))
                        if spot not in tried and spot not in batch and in_reach(*spot):
                            batch.append(spot)
                if (x, y, z) not in batch:
                    batch.append((x, y, z))
                done: list[tuple[int, int, int]] = []
                for bx, by, bz in batch:
                    if seeds() >= need or mined >= max_blocks:
                        break
                    if call("/block", x=bx, y=by, z=bz).get("id") not in kinds:
                        tried.add((bx, by, bz))
                        continue
                    call("/mine", x=bx, y=by, z=bz)
                    mined += 1
                    tried.add((bx, by, bz))
                    done.append((bx, by, bz))
                    time.sleep(0.35)
                # Drops gehoeren an die abgebauten Zellen — gezielt abholen.
                for bx, by, bz in done:
                    _goto_drop(bx, by, bz, timeout=2.5)
                moved = True
                break
            if not moved:
                return

    def harvest_wheat(stop_at: float) -> None:
        nonlocal harvested
        tried: set[tuple[int, int, int]] = set()
        while time.time() < stop_at and seeds() < need:
            here = pos()
            spots = [(int(s[0]), int(s[1]), int(s[2]))
                     for s in (call("/scan", block="minecraft:wheat", radius=48, limit=32).get("pos") or [])
                     if (int(s[0]), int(s[1]), int(s[2])) not in tried]
            spots.sort(key=lambda s: (s[0] - here[0]) ** 2 + (s[1] - here[1]) ** 2 + (s[2] - here[2]) ** 2)
            for x, y, z in spots:
                if time.time() >= stop_at or seeds() >= need:
                    return
                if call("/block", x=x, y=y, z=z).get("id") != "minecraft:wheat":
                    tried.add((x, y, z))
                    continue
                if not fetch(x, y, z):
                    tried.add((x, y, z))
                    continue
                tried.add((x, y, z))
                call("/mine", x=x, y=y, z=z)
                harvested += 1
                time.sleep(0.6)
                approach(x, y, z, tolerance=1.5, timeout=4)
                break
            else:
                return

    harvest_grass(min(end, time.time() + 60))
    if seeds() < need:
        harvest_wheat(end)
    have = seeds()
    return {"ok": have >= need, "seeds": have, "mined": mined, "harvested": harvested,
            "detail": f"{mined} Gras, {harvested} Weizen -> {have} Samen"}

# ------------------------------------------------- Erz-Suche tiefer
def mine_block_wait(x: int, y: int, z: int, timeout: float = 30) -> bool:
    """Einzelblock abbauen und warten, bis er wirklich Luft ist."""
    call("/mine", x=x, y=y, z=z)
    end = time.time() + timeout
    while time.time() < end:
        if call("/block", x=x, y=y, z=z).get("passable"):
            return True
        time.sleep(1)
    return False


def dig_stairs(dx: int, dz: int, steps: int, wait_timeout: float = 30) -> int:
    """Treppe: pro Stufe 2 hoch + 1 runter, dann hineingehen."""
    done = 0
    for _ in range(steps):
        here = pos()
        x, y, z = int(here[0]), int(here[1]), int(here[2])
        nx, nz = x + dx, z + dz
        mine_block_wait(nx, y + 1, nz, timeout=wait_timeout)
        mine_block_wait(nx, y, nz, timeout=wait_timeout)
        mine_block_wait(nx, y - 1, nz, timeout=wait_timeout)
        call("/goto", x=nx, y=y - 1, z=nz)
        time.sleep(1.2)
        after = pos()
        if abs(after[0] - here[0]) < 0.4 and abs(after[1] - here[1]) < 0.4 and abs(after[2] - here[2]) < 0.4:
            break  # kommt nicht weiter (eine Stufe ist 1 Block, nie 1.5)
        done += 1
    return done


def _goto_drop(x: int, y: int, z: int, timeout: float = 5.0) -> bool:
    """Zielpunkt inkl. Hoehe anlaufen (approach ignoriert y) — fuer Item-Drops."""
    end = time.time() + timeout
    while time.time() < end:
        here = pos()
        if abs(here[0] - x) <= 1.2 and abs(here[1] - y) <= 1.5 and abs(here[2] - z) <= 1.2:
            return True
        call("/goto", x=x, y=y, z=z)
        time.sleep(1.2)
    return False


def t_find_coal(count: int = 2, timeout: float = 120) -> dict:
    """Kohle suchen: naechstes Erz anlaufen/Erzstiege graben, abbauen, Drop holen."""
    before = inv().get("minecraft:coal", 0)
    wanted = before + count
    if before >= wanted:
        return {"ok": True, "coal": before, "before": before, "mined": 0}
    if not any(k.endswith("_pickaxe") and v for k, v in inv().items()):
        # Kohle braucht eine Spitzhacke: notfalls Holz holen und eine craften.
        made = t_craft("wooden_pickaxe", 1)
        if not any(k.endswith("_pickaxe") and v for k, v in inv().items()):
            for species in WOOD_BLOCKS:
                if call("/scan", block=species, radius=32, limit=1).get("pos"):
                    t_mine(species, 1)
                    break
            made = t_craft("wooden_pickaxe", 1)
        if not any(k.endswith("_pickaxe") and v for k, v in inv().items()):
            return {"ok": False, "coal": before, "before": before,
                    "detail": f"keine Spitzhacke: {made.get('detail', '')}"}
    kinds = ("minecraft:coal_ore", "minecraft:deepslate_coal_ore")
    tried: set[tuple[int, int, int]] = set()
    mined = 0
    last = "kein Erz in Sicht"
    end = time.time() + timeout
    # Liegengebliebene Kohle-Drops zuerst einsammeln (z.B. nach Tod oder Abbruch).
    for drop in (call("/entities", radius=8).get("entities", []) or []):
        if drop.get("item") == "minecraft:coal":
            dp = drop.get("pos") or pos()
            _goto_drop(int(dp[0]), int(dp[1]), int(dp[2]))
    while time.time() < end and inv().get("minecraft:coal", 0) < wanted:
        here = pos()
        cands: list[tuple[int, int, int]] = []
        for kind in kinds:
            for s in (call("/scan", block=kind, radius=48, limit=64).get("pos") or []):
                spot = (int(s[0]), int(s[1]), int(s[2]))
                if spot not in tried:
                    cands.append(spot)
        if not cands:
            break
        # 3D-Abstand plus Restweg nach der Treppe: Ziele, die nach der Erzstiege
        # wirklich neben dem Bot liegen, schlagen "direkt unter mir" (dx=dz=0).
        def _plan(spot: tuple[int, int, int]) -> tuple[float, int, int, int]:
            x, y, z = spot
            steps = max(0, min(5, int(here[1]) - y))
            dx = 1 if x > here[0] + 1 else (-1 if x < here[0] - 1 else 0)
            dz = 1 if z > here[2] + 1 else (-1 if z < here[2] - 1 else 0)
            if dx == 0 and dz == 0:
                return (9999.0, 0, 0, 0)
            px, pz = here[0] + dx * steps, here[2] + dz * steps
            remain = ((x - px) ** 2 + (z - pz) ** 2) ** 0.5
            return (remain * 10 + ((here[1] - y - steps) ** 2) * 2, dx, dz, steps)

        planned = sorted((( _plan(s), s) for s in cands), key=lambda item: item[0][0])
        progressed = False
        for (_, dx, dz, steps), (x, y, z) in planned[:8]:
            if time.time() >= end or inv().get("minecraft:coal", 0) >= wanted:
                break
            tried.add((x, y, z))
            if call("/block", x=x, y=y, z=z).get("id") not in kinds:
                continue
            here = pos()
            # Parameter frisch aus der aktuellen Position rechnen.
            steps = max(0, min(5, int(here[1]) - y))
            dx = 1 if x > here[0] + 1 else (-1 if x < here[0] - 1 else 0)
            dz = 1 if z > here[2] + 1 else (-1 if z < here[2] - 1 else 0)
            if steps > 0 and (dx or dz):
                dig_stairs(dx, dz, steps, wait_timeout=5)
            if not approach(x, y, z, tolerance=1.8, timeout=8) and not in_reach(x, y, z):
                last = f"nicht erreichbar {x}/{y}/{z}"
                continue
            if in_reach(x, y, z) and mine_block_wait(x, y, z, timeout=10):
                mined += 1
                time.sleep(0.5)
                # Drop liegt am Erzblock: gezielt hinlaufen und aufnehmen.
                _goto_drop(x, y, z)
                for _ in range(2):
                    for drop in (call("/entities", radius=5).get("entities", []) or []):
                        if drop.get("item") == "minecraft:coal":
                            dp = drop.get("pos") or [x, y, z]
                            _goto_drop(int(dp[0]), int(dp[1]), int(dp[2]))
                    if inv().get("minecraft:coal", 0) > before:
                        break
                    time.sleep(0.4)
                progressed = True
                break
            last = f"nicht in Reichweite {x}/{y}/{z}"
        if not progressed:
            here = pos()
            if here[1] <= 40:
                break
            dx = 1 if cands[0][0] >= here[0] else -1
            dig_stairs(dx, 0, 2, wait_timeout=5)
    got = inv().get("minecraft:coal", 0)
    return {"ok": got >= wanted, "coal": got, "before": before, "mined": mined, "detail": last}


def t_run_plan(plan: str) -> dict:
    """Deterministischen Plan aus plans/*.json ausfuehren (fuer lange Ketten)."""
    import subprocess
    result = subprocess.run(["python3", "scripts/mcdo.py", "run", plan],
                            capture_output=True, text=True, timeout=600)
    return {"ok": result.returncode == 0, "tail": (result.stdout or "").strip().splitlines()[-2:]}


HANDLERS = {
    "state": t_state, "inventory": t_inventory, "scan": t_scan, "move": t_move,
    "goto": t_goto, "walk_to_player": t_walk_to_player, "walk_to_house": t_walk_to_house,
    "mine": t_mine, "mine_block_at": t_mine_block_at, "place": t_place, "craft": t_craft,
    "use_block": t_use, "equip": t_hold, "attack": t_attack, "say": t_chat,
    "stop": t_stop, "wait": t_wait, "door": t_door, "eat": t_eat, "run_plan": t_run_plan,
    "deposit": t_deposit, "move_to": t_move_to, "inventory_move": t_inventory_move,
    "inspect_block": t_inspect_block, "scan_entities": t_scan_entities, "follow": t_follow_entity,
    "collect_drops": t_collect_drops, "flee": t_flee, "build_structure": t_build_structure,
    "dig_tunnel": t_dig_tunnel, "explore": t_explore, "smelt": t_smelt,
    "manage_chest": t_manage_chest, "consume": t_consume, "waypoint": t_waypoint,
    "make_farm": t_make_farm, "ensure_wood": ensure_wood, "find_coal": t_find_coal,
    "check_area_safety": t_check_area_safety, "obtain_flint": t_obtain_flint,
    "ensure_workstation": t_ensure_workstation,
}

# ------------------------------------------------------------- Tool-Definitionen
def _tool(name: str, desc: str, props: dict, required: list[str]) -> dict:
    return {"type": "function", "function": {
        "name": name, "description": desc,
        "parameters": {"type": "object", "properties": props, "required": required}}}


TOOLS = [
    _tool("state", "Position, Leben und aktuellen Zustand abfragen.", {}, []),
    _tool("inventory", "Inventar abfragen (Item -> Anzahl).", {}, []),
    _tool("scan", "Blöcke eines Typs in der Nähe finden.",
          {"block": {"type": "string"}, "radius": {"type": "integer"}, "limit": {"type": "integer"}}, ["block"]),
    _tool("move", "Geradeaus zu einer Position laufen (springt über Stufen).",
          {"x": {"type": "integer"}, "z": {"type": "integer"}, "y": {"type": "integer"}}, ["x", "z"]),
    _tool("goto", "Mit Wegfindung zu einer Position laufen.",
          {"x": {"type": "integer"}, "y": {"type": "integer"}, "z": {"type": "integer"}}, ["x", "y", "z"]),
    _tool("walk_to_player", "Zu einem Spieler laufen.", {"name": {"type": "string"}}, ["name"]),
    _tool("walk_to_house", "Zum Haus laufen.", {}, []),
    _tool("mine", "Blöcke eines Typs abbauen bis die Anzahl erreicht ist.",
          {"block": {"type": "string"}, "count": {"type": "integer"}, "radius": {"type": "integer"}}, ["block"]),
    _tool("mine_block_at", "Einen bestimmten Block abbauen.",
          {"x": {"type": "integer"}, "y": {"type": "integer"}, "z": {"type": "integer"}}, ["x", "y", "z"]),
    _tool("place", "Block setzen (optional Item vorher in die Hand nehmen).",
          {"x": {"type": "integer"}, "y": {"type": "integer"}, "z": {"type": "integer"}, "item": {"type": "string"}},
          ["x", "y", "z"]),
    _tool("craft", "Item craften (Tisch wird bei 3x3 automatisch geöffnet).",
          {"item": {"type": "string"}, "count": {"type": "integer"}}, ["item"]),
    _tool("use_block", "Block rechtsklicken (Tür, Tisch, Ofen).",
          {"x": {"type": "integer"}, "y": {"type": "integer"}, "z": {"type": "integer"}}, ["x", "y", "z"]),
    _tool("equip", "Item in die Hand nehmen.", {"item": {"type": "string"}}, ["item"]),
    _tool("attack", "Nächsten Gegner angreifen (Sekunden).", {"seconds": {"type": "integer"}}, []),
    _tool("say", "Im Chat antworten.", {"text": {"type": "string"}}, ["text"]),
    _tool("stop", "Aktuelle Bewegung/Aufgabe stoppen.", {}, []),
    _tool("wait", "Kurz warten.", {"seconds": {"type": "number"}}, []),
    _tool("door", "Tür öffnen oder schließen.", {"mode": {"type": "string", "enum": ["open", "close"]}}, []),
    _tool("move_to", "Zu Koordinaten, Spieler oder 'home' laufen (ein Tool fuer alle Ziele).",
          {"target": {"type": "string", "description": "x,y,z oder Spielername oder home"}}, ["target"]),
    _tool("inventory_move", "Item bewegen: in Hotbar, in eine Kiste oder auf den Boden.",
          {"item": {"type": "string"}, "to": {"type": "string", "enum": ["hotbar", "chest", "drop"]},
           "count": {"type": "integer"}, "x": {"type": "integer"}, "y": {"type": "integer"}, "z": {"type": "integer"}},
          ["item"]),
    _tool("inspect_block", "Block an exakter Position prüfen.", {"x": {"type": "integer"}, "y": {"type": "integer"}, "z": {"type": "integer"}}, ["x", "y", "z"]),
    _tool("scan_entities", "Spieler/Mobs/Drops in der Nähe.", {"radius": {"type": "integer"}}, []),
    _tool("follow", "Einem Spieler oder Mob folgen.", {"name": {"type": "string"}, "distance": {"type": "number"}}, ["name"]),
    _tool("collect_drops", "Herumliegende Items einsammeln.", {"radius": {"type": "integer"}}, []),
    _tool("flee", "Vor Gefahr weglaufen.", {"distance": {"type": "integer"}}, []),
    _tool("build_structure", "Blueprint bauen (shelter/wall/bridge).", {"blueprint": {"type": "string"}, "x": {"type": "integer"}, "y": {"type": "integer"}, "z": {"type": "integer"}, "item": {"type": "string"}}, ["blueprint", "x", "y", "z"]),
    _tool("dig_tunnel", "Stollen graben.", {"direction": {"type": "string"}, "length": {"type": "integer"}}, []),
    _tool("explore", "In eine Richtung erkunden.", {"direction": {"type": "string"}, "distance": {"type": "integer"}}, []),
    _tool("smelt", "Im Ofen schmelzen.", {"item": {"type": "string"}, "fuel": {"type": "string"}, "count": {"type": "integer"}}, ["item"]),
    _tool("manage_chest", "Kiste befüllen/leeren.", {"action": {"type": "string"}, "items": {"type": "object"}}, []),
    _tool("eat", "Essen (Item in Hand legen und essen).", {"item": {"type": "string"}}, []),
    _tool("waypoint", "Ort speichern/abrufen.", {"action": {"type": "string"}, "name": {"type": "string"}, "x": {"type": "integer"}, "y": {"type": "integer"}, "z": {"type": "integer"}}, ["action"]),
    _tool("make_farm", "Hacke craften, Erde ackern, Samen setzen.", {"plots": {"type": "integer"}}, []),
    _tool("find_coal", "Kohle suchen: sichtbares Erz oder Treppe tiefer, Drops einsammeln.", {"count": {"type": "integer"}}, []),
    _tool("check_area_safety", "Lava/Feuer/Abgrund/Feinde um einen Punkt pruefen (vor dem Graben).",
          {"x": {"type": "integer"}, "y": {"type": "integer"}, "z": {"type": "integer"}, "radius": {"type": "integer"}}, ["x", "y", "z"]),
    _tool("obtain_flint", "Kies abbauen bis Flint im Inventar ist.", {"max_cycles": {"type": "integer"}}, []),
    _tool("ensure_workstation", "Werkbank oder Ofen in Reichweite finden, platzieren oder craften.",
          {"station": {"type": "string", "enum": ["crafting_table", "furnace"]}}, ["station"]),
    _tool("run_plan", "Vorgefertigten deterministischen Plan ausführen (z.B. plans/e1a_flint_iron.json).",
          {"plan": {"type": "string"}}, ["plan"]),
    _tool("deposit", "Items in eine Kiste legen (nächste Kiste oder x/y/z).",
          {"item": {"type": "string"}, "count": {"type": "integer"},
           "x": {"type": "integer"}, "y": {"type": "integer"}, "z": {"type": "integer"}}, ["item"]),
]

TOOLS += [_tool(*recherche.SEARCH_SPEC), _tool(*recherche.READ_SPEC)]
HANDLERS.update(recherche.TOOL_IMPLS)

_unique = {}
for _entry in TOOLS:
    _unique[_entry["function"]["name"]] = _entry
TOOLS = list(_unique.values())

# Rollen statt 34 Tools im Prompt (ab ~15-20 sinkt die Treffsicherheit kleiner Modelle).
ROLES = {
    "miner": ["state", "inventory", "scan", "inspect_block", "check_area_safety", "move_to", "mine",
              "mine_block_at", "craft", "equip", "collect_drops", "inventory_move", "say", "wait"],
    "builder": ["state", "inventory", "scan", "inspect_block", "check_area_safety", "move_to", "place",
                "use_block", "craft", "ensure_workstation", "build_structure", "dig_tunnel",
                "inventory_move", "say"],
    "guard": ["state", "scan_entities", "attack", "flee", "eat", "move_to", "say", "wait"],
    "farmer": ["state", "inventory", "scan", "move_to", "use_block", "craft", "make_farm", "eat",
               "inventory_move", "say"],
    "explorer": ["state", "scan", "scan_entities", "move_to", "explore", "follow", "waypoint",
                 "collect_drops", "obtain_flint", "say", "flee"],
    "smelter": ["state", "inventory", "scan", "ensure_workstation", "smelt", "craft", "move_to",
                "use_block", "say"],
}
ROLE_WORDS = {
    "miner": ("bau ab", "hole", "mine", "grab", "sammle", "erz", "stein", "sand", "holz"),
    "builder": ("baue", "haus", "wand", "brücke", "bruecke", "platz", "setz", "turm"),
    "guard": ("kämpf", "kaempf", "verteidig", "töte", "toete", "weglauf", "flieh"),
    "farmer": ("pflanz", "ernt", "feld", "weizen", "samen", "back", "brot", "kiste"),
    "explorer": ("erkund", "finde", "suche", "lauf", "geh", "folge", "dorf"),
    "smelter": ("schmelz", "ofen", "barren", "smelt", "kochen", "braten"),
}


def pick_role(task: str) -> str:
    text = (task or "").lower()
    for role, words in ROLE_WORDS.items():
        if any(word in text for word in words):
            return role
    return "miner"


def tools_for(role: str) -> list:
    names = set(ROLES.get(role, [])) | {"say", "state"} | set(recherche.TOOL_IMPLS)
    return [entry for entry in TOOLS if entry["function"]["name"] in names]


def execute(name: str, args: dict) -> dict:
    """Fuehrt ein Tool aus und liefert immer den Vertrag ok/value/evidence/error/retryable."""
    handler = HANDLERS.get(name)
    if handler is None:
        return normalize(name, {"ok": False, "detail": f"unbekanntes Tool {name}"})
    try:
        return normalize(name, handler(**(args or {})))
    except TypeError as error:
        return normalize(name, {"ok": False, "detail": f"falsche Argumente: {error}"})
    except Exception as error:  # noqa: BLE001
        return normalize(name, {"ok": False, "detail": str(error)[:160], "retryable": True})
