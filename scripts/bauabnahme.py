#!/usr/bin/env python3
"""Bauabnahme: prüft ein Gebäude gegen die Regeln (docs/HANDBUCH.md, Harte Regeln).

Warum: „sieht furchtbar aus" ist kein Kriterium, das ein Agent prüfen kann. Jede
Regel der Bauordnung hat hier einen Test, damit ein Lauf nicht „Haus fertig"
meldet, während Boden, Fenster oder Innenraum fehlen.

Die Blöcke kommen aus dem Mod (`/box`, 3D-Ausschnitt in einem Aufruf) — nicht aus
RCON: ein 9x5x9-Haus wären sonst 400 Einzelproben. Ist der Client aus (F-048), liest
`--rcon` denselben Ausschnitt über `scripts/block_probe.py` (Tag-Kaskade, 0,37 s je
Zelle) — bei 245 Zellen ~1,5 min statt „gar keine Abnahme" (F-055).

Beispiel:
  python3 scripts/bauabnahme.py --box 673 63 -495 681 68 -487
  python3 scripts/bauabnahme.py --box ... --rcon      # ohne Client, über RCON
  python3 scripts/bauabnahme.py --box ... --json
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request

DEFAULT_URL = "http://127.0.0.1:18799"

# Innenraum darf diese Blöcke enthalten; alles andere ist ein loser Block.
FURNITURE = {
    "chest", "trapped_chest", "barrel", "furnace", "blast_furnace", "smoker",
    "crafting_table", "cartography_table", "smithing_table", "anvil",
    "torch", "wall_torch", "lantern", "soul_lantern", "campfire",
    "bed", "ladder", "scaffolding", "cauldron", "flower_pot", "bookshelf",
    "white_bed", "red_bed", "blue_bed", "green_bed",
    "oak_door", "jungle_door", "spruce_door", "birch_door", "door",
    "water", "farmland", "wheat", "carrots", "potatoes", "beetroots",
    "grass", "short_grass", "fern", "vine", "carpet", "moss_carpet",
    "sign", "wall_sign", "hanging_sign", "item_frame", "painting",
}
LIGHT = {"torch", "wall_torch", "lantern", "soul_lantern", "campfire", "glowstone",
         "shroomlight", "jack_o_lantern", "candle", "sea_lantern"}
GLASS = {"glass", "glass_pane", "tinted_glass", "white_stained_glass", "white_stained_glass_pane"}
NATURAL_FLOOR = {"grass_block", "dirt", "coarse_dirt", "stone", "sand", "gravel", "mud", "podzol"}

# Einrichtung: was ein Haus bewohnbar macht. Der Schlüssel ist die Kategorie im Bericht.
REQUIRED_FURNITURE = {
    "Truhe": ("chest", "trapped_chest", "barrel"),
    "Werkbank": ("crafting_table",),
    "Ofen": ("furnace", "blast_furnace", "smoker"),
    "Bett": ("bed",),
}
# Alles, was als Möbel zählt und deshalb nie im Boden stecken darf.
FURNITURE_BLOCKS = (
    "chest", "trapped_chest", "barrel", "furnace", "blast_furnace", "smoker",
    "crafting_table", "anvil", "bookshelf", "smithing_table",
)

# `block_probe.identify` benennt nur Blöcke aus seiner Tag-Kaskade; ein `orange_bed`
# fällt dort als "unbekannt" durch (F-126: Bett stand da, Abnahme sagte „fehlt: Bett").
# Deshalb werden unbekannte Zellen hier gegen eine kurze Möbelliste geprüft, bevor
# sie als „unbekannt" gezählt werden — ein Fehlschlag bleibt ein Fehlschlag.
BED_COLORS = ("white", "orange", "magenta", "light_blue", "yellow", "lime", "pink",
              "gray", "light_gray", "cyan", "purple", "blue", "brown", "green",
              "red", "black")
NAME_CANDIDATES = tuple(f"{color}_bed" for color in BED_COLORS) + (
    "bed", "chest", "trapped_chest", "barrel", "furnace", "blast_furnace", "smoker",
    "crafting_table", "anvil", "bookshelf", "smithing_table",
    "torch", "wall_torch", "lantern", "soul_lantern", "cauldron", "flower_pot",
    "ladder", "scaffolding",
)


def name_unknown(session, pos: tuple[int, int, int]) -> str | None:
    """Zweite Chance für Zellen, die `identify` nicht benennen konnte."""
    import block_probe as bp

    for candidate in NAME_CANDIDATES:
        matched, _ = bp.probe(session, pos[0], pos[1], pos[2], f"minecraft:{candidate}")
        if matched:
            return candidate
    return None



def short(block_id: str) -> str:
    return block_id.replace("minecraft:", "")


def load(url: str, x0: int, y0: int, z0: int, w: int, h: int, d: int) -> dict:
    query = f"{url}/box?x0={x0}&y0={y0}&z0={z0}&w={w}&h={h}&d={d}"
    try:
        with urllib.request.urlopen(query, timeout=20) as response:
            data = json.load(response)
    except (urllib.error.URLError, TimeoutError) as exc:
        # Kein Client = keine Daten. Das darf nicht wie "Mängel" (Exit 1) aussehen (F-055).
        print(f"FEHLER: keine Verbindung zum Mod ({url}): {exc}")
        print("Abnahme NICHT durchgeführt — läuft aibrain-client.service? (Token: scripts/ms_login.py)")
        sys.exit(3)
    if not data.get("ok"):
        raise SystemExit(f"/box antwortete nicht mit ok: {data}")
    return data


def load_rcon(x0: int, y0: int, z0: int, w: int, h: int, d: int,
              host: str, port: int, password: str) -> dict:
    """Liest denselben Ausschnitt wie `/box`, aber je Zelle über RCON (F-055/F-048).

    Identität kommt aus `block_probe.identify` (Tag-Kaskade) — ein unbekannter Block
    wird als `unbekannt` geführt und nie stillschweigend als Luft oder als fest
    gezählt: der Aufrufer bekommt die Zellen zurück und die Abnahme endet mit Exit 2.
    """
    import block_probe as bp  # gleicher Ordner; nutzt rcon.env für die Zugangsdaten

    session = bp.Session(host, port, password)
    session.cmd(f"scoreboard objectives add {bp.OBJECTIVE} dummy")
    palette = ["air"]
    index = {"air": 0}
    unknown: list[list[int]] = []
    grid: list[list[list[int]]] = []
    try:
        for dy in range(h):
            plane: list[list[int]] = []
            for dz in range(d):
                row: list[int] = []
                for dx in range(w):
                    cell = bp.identify(session, (x0 + dx, y0 + dy, z0 + dz))
                    name = cell["id"]
                    if name is None:
                        name = name_unknown(session, (x0 + dx, y0 + dy, z0 + dz))
                    if name is None:
                        unknown.append([x0 + dx, y0 + dy, z0 + dz])
                        name = "unbekannt"
                    if name not in index:
                        index[name] = len(palette)
                        palette.append(name)
                    row.append(index[name])
                plane.append(row)
            grid.append(plane)
            print(f"  … y={y0 + dy} gelesen ({len(unknown)} unbekannt)", file=sys.stderr)
    finally:
        session.close()
    return {"x0": x0, "y0": y0, "z0": z0, "w": w, "h": h, "d": d,
            "palette": palette, "grid": grid, "unknown": unknown}


class World:

    def __init__(self, data: dict) -> None:
        self.x0, self.y0, self.z0 = data["x0"], data["y0"], data["z0"]
        self.w, self.h, self.d = data["w"], data["h"], data["d"]
        self.palette = data["palette"]
        self.grid = data["grid"]
        self.unknown: list[list[int]] = data.get("unknown", [])

    def at(self, dx: int, dy: int, dz: int) -> str:
        return short(self.palette[self.grid[dy][dz][dx]])

    def coords(self, dx: int, dy: int, dz: int) -> str:
        return f"{self.x0 + dx}/{self.y0 + dy}/{self.z0 + dz}"

    def solid(self, dx: int, dy: int, dz: int) -> bool:
        return self.at(dx, dy, dz) != "air"


def check(world: World) -> list[dict]:
    results: list[dict] = []

    def add(name: str, ok: bool, detail: str, offenders: list[str] | None = None) -> None:
        results.append({"rule": name, "ok": ok, "detail": detail, "offenders": offenders or []})

    # Ränder: erster/letzter Ring in x und z ist Wand, y0 = Boden, y(h-1) = Decke.
    width, depth, height = world.w, world.d, world.h

    # 1. Boden vollständig und kein Naturboden
    holes = [world.coords(dx, 0, dz)
             for dz in range(1, depth - 1) for dx in range(1, width - 1) if not world.solid(dx, 0, dz)]
    add("Boden vollständig", not holes, f"{len(holes)} Löcher im Boden", holes[:6])

    floor_blocks = {world.at(dx, 0, dz) for dz in range(1, depth - 1) for dx in range(1, width - 1)} - {"air"}
    furniture_in_floor = {b for b in floor_blocks if b in FURNITURE_BLOCKS or b.endswith("_bed")}
    floor_blocks -= furniture_in_floor
    natural = floor_blocks & NATURAL_FLOOR
    if not floor_blocks:
        add("Boden gebaut (kein Gras/Erde)", False, "kein Boden vorhanden", [])
    else:
        detail = "Material: " + ", ".join(sorted(floor_blocks))
        if natural:
            detail += " — Naturboden: " + ", ".join(sorted(natural))
        if furniture_in_floor:
            detail += " — im Boden: " + ", ".join(sorted(furniture_in_floor))
        add("Boden gebaut (kein Gras/Erde)", not natural and not furniture_in_floor,
            detail, sorted(natural | furniture_in_floor))

    # 2. Wände geschlossen (Ausnahme: Fenster und Tür)
    wall_gaps: list[str] = []
    door_cells: list[tuple[int, int, int]] = []
    for dy in range(1, height - 1):
        for dz in range(depth):
            for dx in range(width):
                if not (dx in (0, width - 1) or dz in (0, depth - 1)):
                    continue
                block = world.at(dx, dy, dz)
                if block.endswith("_door") or block == "door":
                    door_cells.append((dx, dy, dz))
                    continue
                if block in GLASS:
                    continue
                if block == "air":
                    wall_gaps.append(world.coords(dx, dy, dz))
    add("Wände dicht (außer Fenster/Tür)", not wall_gaps,
        f"{len(wall_gaps)} offene Wandzellen", wall_gaps[:6])

    # 3. Fenster: mindestens eine Scheibe je Wandseite (N/S/O/W)
    def glass_on(side: str) -> int:
        count = 0
        for dy in range(1, height - 1):
            if side in ("north", "south"):
                dz = 0 if side == "north" else depth - 1
                for dx in range(1, width - 1):
                    if world.at(dx, dy, dz) in GLASS:
                        count += 1
            else:
                dx = 0 if side == "west" else width - 1
                for dz in range(1, depth - 1):
                    if world.at(dx, dy, dz) in GLASS:
                        count += 1
        return count

    sides = {side: glass_on(side) for side in ("north", "south", "west", "east")}
    missing = [side for side, count in sides.items() if count == 0]
    add("Fenster auf jeder Seite", not missing,
        "Scheiben: " + ", ".join(f"{k} {v}" for k, v in sides.items()), missing)

    # 4. Innenraum frei (außer Möbeln)
    loose: list[str] = []
    for dy in range(1, height - 1):
        for dz in range(1, depth - 1):
            for dx in range(1, width - 1):
                block = world.at(dx, dy, dz)
                if block == "air":
                    continue
                if block.endswith("_door") or block in FURNITURE:
                    continue
                if block.endswith("_bed") or block.endswith("_carpet") or block.endswith("_sign"):
                    continue
                loose.append(f"{world.coords(dx, dy, dz)} {block}")
    add("Innenraum ohne lose Blöcke", not loose, f"{len(loose)} Fremdblöcke innen", loose[:6])

    # 5. Decke geschlossen
    roof_holes = [world.coords(dx, height - 1, dz)
                  for dz in range(depth) for dx in range(width) if not world.solid(dx, height - 1, dz)]
    add("Decke geschlossen", not roof_holes, f"{len(roof_holes)} Löcher im Dach", roof_holes[:6])

    # 6. Licht: mindestens eine Quelle je 16 Bodenfelder
    floor_area = max(1, (width - 2) * (depth - 2))
    lights = sum(1 for dy in range(1, height) for dz in range(depth) for dx in range(width)
                 if world.at(dx, dy, dz) in LIGHT)
    needed = max(1, round(floor_area / 16))
    add("Licht im Haus", lights >= needed, f"{lights} Lichtquellen, {needed} nötig", [])

    # 7. Tür: zwei Zellen übereinander, begehbar
    columns: dict[tuple[int, int], list[int]] = {}
    for dx, dy, dz in door_cells:
        columns.setdefault((dx, dz), []).append(dy)
    usable = any(sorted(dys) == [1, 2] or (1 in dys and 2 in dys) for dys in columns.values())
    add("Tür 2 hoch und begehbar", usable,
        f"{len(columns)} Türspalte, Höhen {[sorted(v) for v in columns.values()] or '—'}", [])

    # 8. Möbel stehen auf dem Boden, nicht darin
    embedded: list[str] = []
    for dz in range(1, depth - 1):
        for dx in range(1, width - 1):
            block = world.at(dx, 0, dz)
            if block in FURNITURE_BLOCKS or block.endswith("_bed"):
                embedded.append(f"{world.coords(dx, 0, dz)} {block} steckt im Boden")
    add("Möbel nicht im Boden", not embedded,
        f"{len(embedded)} Möbelstück(e) in der Bodenebene", embedded[:4])

    # 9. Einrichtung vollständig
    inside = set()
    for dy in range(1, height):
        for dz in range(1, depth - 1):
            for dx in range(1, width - 1):
                inside.add(world.at(dx, dy, dz))
    missing_furniture = [
        name for name, family in REQUIRED_FURNITURE.items()
        if not any(block in family or block.endswith("_bed") and "Bett" == name for block in inside)
    ]
    hint = ""
    if furniture_in_floor:
        hint = f" (im Boden gefunden, zählt nicht: {', '.join(sorted(furniture_in_floor))})"
    add("Einrichtung vorhanden (Truhe, Werkbank, Ofen, Bett)", not missing_furniture,
        "fehlt: " + (", ".join(missing_furniture) or "nichts") + hint, missing_furniture)

    # 10. Möbel frei stehend (Luft darüber, ein freier Nachbar zum Hinstellen)
    stuck: list[str] = []
    for dy in range(1, height - 1):
        for dz in range(1, depth - 1):
            for dx in range(1, width - 1):
                block = world.at(dx, dy, dz)
                if not (block in FURNITURE_BLOCKS or block.endswith("_bed")):
                    continue
                if world.at(dx, dy + 1, dz) != "air":
                    stuck.append(f"{world.coords(dx, dy, dz)} {block}: oben zu")
                    continue
                neighbours = [world.at(dx + ox, dy, dz + oz) for ox, oz in ((1, 0), (-1, 0), (0, 1), (0, -1))]
                if "air" not in neighbours:
                    stuck.append(f"{world.coords(dx, dy, dz)} {block}: rundum zu")
    add("Möbel erreichbar", not stuck, f"{len(stuck)} Möbelstück(e) eingeklemmt", stuck[:4])

    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Bauabnahme gegen die Regeln in docs/HANDBUCH.md")
    parser.add_argument("--box", nargs=6, type=int, metavar=("X1", "Y1", "Z1", "X2", "Y2", "Z2"),
                        required=True, help="Ecken des Gebäudes, jeweils inklusive")
    parser.add_argument("--url", default=DEFAULT_URL, help="Mod-Basis (Default: %(default)s)")
    parser.add_argument("--rcon", action="store_true",
                        help="Ausschnitt über RCON lesen statt über den Mod (Client aus, langsamer)")
    parser.add_argument("--host", default=None, help="RCON-Host für --rcon")
    parser.add_argument("--port", type=int, default=None, help="RCON-Port für --rcon")
    parser.add_argument("--password", default=None, help="RCON-Passwort für --rcon")
    parser.add_argument("--json", action="store_true", help="Maschinenlesbare Ausgabe")
    args = parser.parse_args()

    x1, y1, z1, x2, y2, z2 = args.box
    x1, x2 = min(x1, x2), max(x1, x2)
    y1, y2 = min(y1, y2), max(y1, y2)
    z1, z2 = min(z1, z2), max(z1, z2)

    if args.rcon:
        import rcon  # lokal, nur im RCON-Pfad
        # F-110: `target()` nimmt für 127.0.0.1 das Repo-`.env` (Dev), sonst die Secrets.
        host, port, password = rcon.target(args.host, args.port, args.password)
        data = load_rcon(x1, y1, z1, x2 - x1 + 1, y2 - y1 + 1, z2 - z1 + 1,
                         host, port, password)
    else:
        data = load(args.url, x1, y1, z1, x2 - x1 + 1, y2 - y1 + 1, z2 - z1 + 1)
    world = World(data)
    results = check(world)
    failed = [r for r in results if not r["ok"]]
    unknown = world.unknown

    if args.json:
        print(json.dumps({"box": [x1, y1, z1, x2, y2, z2], "ok": not failed and not unknown,
                          "source": "rcon" if args.rcon else "mod",
                          "unknown": unknown, "results": results},
                         ensure_ascii=False, indent=2))
    else:
        size = f"{world.w}×{world.h}×{world.d}"
        source = "RCON" if args.rcon else "Mod /box"
        print(f"Bauabnahme {x1}/{y1}/{z1} … {x2}/{y2}/{z2}  ({size}, Quelle: {source})")
        for result in results:
            mark = "ok  " if result["ok"] else "FEHL"
            print(f"  {mark} {result['rule']}: {result['detail']}")
            for offender in result["offenders"]:
                print(f"       → {offender}")
        if unknown:
            print(f"  ?    {len(unknown)} Zelle(n) nicht benennbar — Abnahme unvollständig: "
                  + ", ".join(f"{x}/{y}/{z}" for x, y, z in unknown[:6]))
        print("Ergebnis:", "bestanden" if not failed and not unknown
              else (f"{len(failed)} Regel(n) verletzt" if failed else "nicht bewertbar (unbekannte Blöcke)"))
    if unknown:
        return 2
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
