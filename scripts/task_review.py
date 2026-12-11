#!/usr/bin/env python3
"""Task-Review: das „Code Review" für Minecraft-Aufgaben.

Nach jeder Aufgabe, nicht nur nach Bauten: prüft die Welt gegen die Bauordnung und
gegen typische Hinterlassenschaften (schwebende Baublöcke, Möbel im Boden, offene
Punkte im Umfeld) und gibt eine Mängelliste mit Koordinaten aus. Exit 1 = es gibt
etwas zu tun.

Der Ablauf im Nachtbau ist dann: Aufgabe → Review → jeder rote Punkt wird noch im
selben Lauf behoben → Review erneut, bis grün (max. 3 Runden) → erst dann Häkchen.

Beispiele:
  python3 scripts/task_review.py --box 674 63 -494 680 67 -488
  python3 scripts/task_review.py --box ... --radius 12 --json
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_URL = "http://127.0.0.1:18799"

# Nur selbst gesetzte Blöcke: Naturmaterial (Logs, Erde) darf schweben, es ist gewachsen.
BUILT = ("planks", "cobblestone", "stone_bricks", "glass", "glass_pane", "bricks",
         "torch", "lantern", "_door", "_stairs", "_slab", "_fence")

# Möbel, die in ein Haus gehören — draußen liegen gelassen sind sie ein QOL-Befund.
FURNITURE = ("crafting_table", "chest", "trapped_chest", "barrel", "furnace",
             "blast_furnace", "smoker", "anvil", "bookshelf")
MAX_CELLS = 48


def box(url: str, x0: int, y0: int, z0: int, w: int, h: int, d: int) -> dict:
    query = f"{url}/box?x0={x0}&y0={y0}&z0={z0}&w={w}&h={h}&d={d}"
    try:
        with urllib.request.urlopen(query, timeout=30) as response:
            data = json.load(response)
    except (urllib.error.URLError, TimeoutError) as exc:
        # Kein Client = keine Daten. Nicht als "Mängel" (Exit 1) verkaufen (F-055).
        print(f"FEHLER: keine Verbindung zum Mod ({url}): {exc}")
        print("Review NICHT durchgeführt — läuft aibrain-client.service? (Token: scripts/ms_login.py)")
        sys.exit(3)
    if not data.get("ok"):
        raise SystemExit(f"/box: {data}")
    return data


class Grid:
    def __init__(self, data: dict) -> None:
        self.x0, self.y0, self.z0 = data["x0"], data["y0"], data["z0"]
        self.w, self.h, self.d = data["w"], data["h"], data["d"]
        self.palette = [p.replace("minecraft:", "") for p in data["palette"]]
        self.cells = data["grid"]

    def at(self, dx: int, dy: int, dz: int) -> str:
        if not (0 <= dx < self.w and 0 <= dy < self.h and 0 <= dz < self.d):
            return "out"
        return self.palette[self.cells[dy][dz][dx]]

    def coords(self, dx: int, dy: int, dz: int) -> str:
        return f"{self.x0 + dx}/{self.y0 + dy}/{self.z0 + dz}"


def is_built(block: str) -> bool:
    return any(token in block for token in BUILT)


def review_environment(grid: Grid) -> list[str]:
    """Schwebende Baublöcke: Luft darunter und kein Nachbar derselben Familie."""
    floating: list[str] = []
    for dy in range(grid.h):
        for dz in range(grid.d):
            for dx in range(grid.w):
                block = grid.at(dx, dy, dz)
                if block in ("air", "out") or not is_built(block):
                    continue
                below = grid.at(dx, dy - 1, dz)
                if below not in ("air", "out"):
                    continue
                family = block.split("_")[0]
                touches = any(
                    grid.at(dx + ox, dy, dz + oz).split("_")[0] == family
                    for ox, oz in ((1, 0), (-1, 0), (0, 1), (0, -1))
                )
                if not touches:
                    floating.append(f"{grid.coords(dx, dy, dz)} {block} hängt in der Luft")
    return floating[:8]


def furniture_outside(grid: Grid, box_args: list[int]) -> list[str]:
    """Möbel im Umkreis, aber außerhalb des Hauses: draußen vergessene Werkbank & Co."""
    x1, y1, z1, x2, y2, z2 = box_args
    outside: list[str] = []
    for dy in range(grid.h):
        for dz in range(grid.d):
            for dx in range(grid.w):
                block = grid.at(dx, dy, dz)
                if not (block in FURNITURE or block.endswith("_bed")):
                    continue
                x, y, z = grid.x0 + dx, grid.y0 + dy, grid.z0 + dz
                inside = x1 <= x <= x2 and y1 <= y <= y2 and z1 <= z <= z2
                if not inside:
                    outside.append(f"{x}/{y}/{z} {block} steht draußen")
    return outside[:8]


def run_structure(box_args: list[int]) -> dict:
    cmd = [sys.executable, os.path.join(HERE, "bauabnahme.py"), "--box", *map(str, box_args), "--json"]
    result = subprocess.run(cmd, capture_output=True, text=True)
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return {"ok": False, "results": [
            {"rule": "Bauabnahme", "ok": False, "detail": (result.stderr or result.stdout)[:200], "offenders": []}
        ]}


def open_findings(path: str, box_args: list[int]) -> list[str]:
    """Offene Einträge aus docs/OFFEN.md, deren Koordinaten im geprüften Bereich liegen."""
    if not os.path.exists(path):
        return []
    x1, y1, z1, x2, y2, z2 = box_args
    hits: list[str] = []
    current = ""
    for line in open(path, encoding="utf-8"):
        if line.startswith("- [ ]"):
            current = line.strip()[:90]
        for token in line.replace("`", " ").split():
            parts = token.split("/")
            if len(parts) != 3 or not all(part.lstrip("-").isdigit() for part in parts):
                continue
            x, y, z = (int(part) for part in parts)
            if x1 - 2 <= x <= x2 + 2 and y1 - 3 <= y <= y2 + 3 and z1 - 2 <= z <= z2 + 2:
                if current and current not in hits:
                    hits.append(current)
                break
    return hits


def main() -> int:
    parser = argparse.ArgumentParser(description="Review einer Minecraft-Aufgabe")
    parser.add_argument("--box", nargs=6, type=int, required=True,
                        metavar=("X1", "Y1", "Z1", "X2", "Y2", "Z2"))
    parser.add_argument("--radius", type=int, default=10, help="Umkreis um die Box (Default 10)")
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--offen", default=os.path.join(HERE, "..", "docs", "OFFEN.md"))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    x1, y1, z1, x2, y2, z2 = args.box
    x1, x2 = min(x1, x2), max(x1, x2)
    y1, y2 = min(y1, y2), max(y1, y2)
    z1, z2 = min(z1, z2), max(z1, z2)

    structure = run_structure([x1, y1, z1, x2, y2, z2])

    pad = max(0, min(args.radius, 16))
    rx, rz = x1 - pad, z1 - pad
    rw, rd = min(MAX_CELLS, (x2 - x1 + 1) + 2 * pad), min(MAX_CELLS, (z2 - z1 + 1) + 2 * pad)
    ry, ry2 = y1 - 2, min(y1 + 14, y2 + 6)
    grid = Grid(box(args.url, rx, ry, rz, rw, ry2 - ry + 1, rd))

    environment = review_environment(grid)
    outdoor_furniture = furniture_outside(grid, [x1, y1, z1, x2, y2, z2])
    findings = open_findings(args.offen, [x1, y1, z1, x2, y2, z2])

    ok = structure["ok"] and not environment and not outdoor_furniture

    if args.json:
        print(json.dumps({
            "box": [x1, y1, z1, x2, y2, z2], "ok": ok,
            "structure": structure["results"], "environment": environment,
            "furniture_outside": outdoor_furniture,
            "open_findings": findings,
        }, ensure_ascii=False, indent=2))
    else:
        print(f"Task-Review {x1}/{y1}/{z1} … {x2}/{y2}/{z2} (Umkreis {pad})")
        print("  Bau:")
        for result in structure["results"]:
            print(f"    {'ok  ' if result['ok'] else 'FEHL'} {result['rule']}: {result['detail']}")
            for offender in result["offenders"]:
                print(f"         → {offender}")
        print("  Umgebung:")
        if environment:
            for item in environment:
                print(f"    FEHL {item}")
        else:
            print("    ok   keine schwebenden Baublöcke")
        if outdoor_furniture:
            for item in outdoor_furniture:
                print(f"    FEHL {item} — gehört ins Haus")
        else:
            print("    ok   kein Möbel draußen vergessen")
        if findings:
            print("  Offene Punkte in diesem Bereich (docs/OFFEN.md):")
            for item in findings:
                print(f"    - {item}")
        print("Ergebnis:", "bestanden" if ok else "Mängel offen")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
