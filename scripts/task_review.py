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
import time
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
# Gemessen 12.12. über RCON/Tailnet: 0,65 s/Zelle (block_probe, 20 Zellen),
# 0,72 s/Zelle (bauabnahme, 245 Zellen) und 1,21 s/Zelle (Haus-Review, 490
# Zellen) — die Rate ist keine Konstante (F-087). Deshalb misst jeder --rcon-Lauf
# vorher eine Stichprobe; COST_SECONDS ist nur noch der konservative Default,
# wenn keine Stichprobe möglich ist.
COST_SECONDS = 1.2
MIN_COST_SECONDS = 0.2
MAX_COST_SECONDS = 3.0
SAMPLE_CELLS = 6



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


def load_environment(x0: int, y0: int, z0: int, w: int, h: int, d: int,
                     conn: dict | None, url: str = DEFAULT_URL) -> tuple[dict, list[list[int]]]:
    """Umgebungs-Raster lesen — über den Mod oder (Client aus) über RCON.

    RCON ist langsam (gemessen 12.12.: ~0,33 s je Zelle), deshalb liest der Aufrufer mit
    Budget; hier wird nur gelesen und die unbekannten Zellen zurückgegeben.
    """
    if conn:
        import bauabnahme as ba  # gleicher Ordner, nutzt block_probe
        data = ba.load_rcon(x0, y0, z0, w, h, d, conn["host"], conn["port"], conn["password"])
        return data, data.get("unknown", [])
    return box(url, x0, y0, z0, w, h, d), []


def run_structure(box_args: list[int], conn: dict | None = None) -> dict:
    cmd = [sys.executable, os.path.join(HERE, "bauabnahme.py"), "--box", *map(str, box_args), "--json"]
    if conn:
        cmd.append("--rcon")
        cmd += ["--host", conn["host"], "--port", str(conn["port"]), "--password", conn["password"]]
    # Fortschritt von bauabnahme („… y=63 gelesen") mitschreiben statt in einen
    # Puffer zu fangen: ohne diese Zeilen sieht ein langer RCON-Lauf wie ein
    # Hänger aus, und niemand weiß, ob er noch arbeitet (F-085).
    result = subprocess.run(cmd, capture_output=True, text=True)
    for line in (result.stderr or "").splitlines():
        if line.strip():
            print(line, file=sys.stderr)
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return {"ok": False, "results": [
            {"rule": "Bauabnahme", "ok": False, "detail": (result.stderr or result.stdout)[:200], "offenders": []}
        ]}


def box_view(data: dict, box_args: list[int]) -> dict | None:
    """Ausschnitt des schon gelesenen Rasters, der genau der Box entspricht.

    `None`, wenn das Raster die Box nicht vollständig enthält (Box größer als
    MAX_CELLS oder höher als das y-Fenster) — dann muss bauabnahme selbst lesen.
    """
    x1, y1, z1, x2, y2, z2 = box_args
    ox, oy, oz = x1 - data["x0"], y1 - data["y0"], z1 - data["z0"]
    w, h, d = x2 - x1 + 1, y2 - y1 + 1, z2 - z1 + 1
    if ox < 0 or oy < 0 or oz < 0:
        return None
    if ox + w > data["w"] or oy + h > data["h"] or oz + d > data["d"]:
        return None
    grid = [[[data["grid"][oy + dy][oz + dz][ox + dx] for dx in range(w)]
             for dz in range(d)] for dy in range(h)]
    unknown = [[x, y, z] for x, y, z in data.get("unknown", [])
               if x1 <= x <= x2 and y1 <= y <= y2 and z1 <= z <= z2]
    return {"x0": x1, "y0": y1, "z0": z1, "w": w, "h": h, "d": d,
            "palette": data["palette"], "grid": grid, "unknown": unknown}


def structure_from_grid(view: dict) -> dict:
    """Bauabnahme auf dem bereits gelesenen Raster — kein zweiter RCON-Durchlauf.

    Ein Haus kostet sonst Bau (245 Zellen) **plus** Umgebung (637 Zellen) statt
    einmal 637 (F-085). Die Regeln selbst laufen unverändert in bauabnahme.check.
    """
    import bauabnahme as ba  # gleicher Ordner

    results = ba.check(ba.World(view))
    return {"ok": all(r["ok"] for r in results), "results": results}


def _print_only_build(box_args: list[int], structure: dict, offen_path: str) -> None:
    x1, y1, z1, x2, y2, z2 = box_args
    print(f"Task-Review (nur Bau) {x1}/{y1}/{z1} … {x2}/{y2}/{z2} — Umgebung NICHT geprüft")
    print("  Bau:")
    for result in structure["results"]:
        print(f"    {'ok  ' if result['ok'] else 'FEHL'} {result['rule']}: {result['detail']}")
        for offender in result["offenders"]:
            print(f"         → {offender}")
    findings = open_findings(offen_path, box_args)
    if findings:
        print("  Offene Punkte in diesem Bereich (docs/OFFEN.md):")
        for item in findings:
            print(f"    - {item}")
    print("Ergebnis:", "bestanden (nur Bau)" if structure["ok"] else "Mängel offen (nur Bau)")


def y_window(y1: int, y2: int, below: int = 2, above: int = 6,
             max_levels: int = 32) -> tuple[int, int, bool]:
    """y-Fenster des Umgebungs-Rasters: `below` Ebenen unter, `above` über der Box.

    Defaults (2/6) ergeben für das Haus exakt das alte Fenster y61…73. Sie sind
    die Stellschraube gegen den Kostentreiber: die y-Ebenen machen bei pad 0 den
    Unterschied zwischen „nur Hauskörper" und einem echten Umkreis (F-086).
    Gibt (ry, ry2, clipped) zurück; `clipped` meldet, wenn `max_levels` greift.
    """
    below = max(0, below)
    above = max(0, above)
    ry, ry2 = y1 - below, y2 + above
    clipped = (ry2 - ry + 1) > max_levels
    if clipped:
        ry2 = ry + max_levels - 1
    return ry, ry2, clipped


def plan_raster(x1: int, z1: int, x2: int, z2: int, ry: int, ry2: int,
                radius: int, budget: int | None) -> tuple[int, int, int, int, int, bool]:
    """Umkreis so wählen, dass das Umgebungs-Raster ins Zellen-Budget passt.

    Gibt (pad, w, h, d, cells, over_budget) zurück. Passt der Baukörper allein
    schon nicht ins Budget, gibt es kein pad < 0 — dann wird pad=0 genommen und
    over_budget=True gemeldet, damit der Bericht die Zahl nennt, statt ein
    Budget zu behaupten, das nicht gehalten wird (F-084). budget=None ist der
    Mod-Pfad ohne Zellenkosten (dort gilt immer der gewünschte Radius).
    """
    wanted = max(0, min(radius, 16))
    h = ry2 - ry + 1
    for candidate in range(wanted, -1, -1):
        w = min(MAX_CELLS, (x2 - x1 + 1) + 2 * candidate)
        d = min(MAX_CELLS, (z2 - z1 + 1) + 2 * candidate)
        if budget is None or w * d * h <= budget:
            return candidate, w, h, d, w * d * h, False
    w = min(MAX_CELLS, x2 - x1 + 1)
    d = min(MAX_CELLS, z2 - z1 + 1)
    return 0, w, h, d, w * d * h, True


def budget_cells(time_budget: int, rate: float, sample_seconds: float = 0.0) -> int:
    """Zellen, die in `time_budget` passen — abzüglich der schon verbrauchten Stichprobe.

    F-087: gerechnet wird mit der **gemessenen** Rate des Laufs; die Stichprobe
    selbst kostet Zeit und darf das Budget nicht sprengen.
    """
    usable = max(1, time_budget - int(round(sample_seconds)))
    return max(1, int(usable / rate))


def clamp_rate(rate: float, low: float = MIN_COST_SECONDS, high: float = MAX_COST_SECONDS) -> float:
    """Messwerte auf einen plausiblen Bereich klemmen — eine 0,01 s/Zelle wäre ein Messfehler."""
    return max(low, min(high, rate))


def sample_positions(box_args: list[int], count: int = SAMPLE_CELLS) -> list[tuple[int, int, int]]:
    """Bis zu `count` echte Zellen aus der Box für die Ratenmessung (Ecken + Mitte).

    Die Stichprobe muss denselben Lesepfad benutzen wie das spätere Raster
    (`block_probe.identify`, Tag-Kaskade) — nur dann ist ihre Rate übertragbar.
    """
    x1, y1, z1, x2, y2, z2 = box_args
    if count <= 0:
        return []
    xm, ym, zm = (x1 + x2) // 2, (y1 + y2) // 2, (z1 + z2) // 2
    candidates = [
        (x1, y1, z1), (x2, y2, z2), (x1, y2, z2), (x2, y1, z1),
        (xm, ym, zm), (x1, ym, z2), (x2, ym, z1),
        # Ring um die Box: eine 1-Zellen-Box hat sonst nur eine Messzelle, und
        # ein einzelner Wert (inkl. Verbindungsaufbau) ist keine Rate (F-087).
        (x1 - 1, ym, z1), (x2 + 1, ym, z2), (xm, ym, z1 - 1), (xm, ym, z2 + 1),
    ]
    picked: list[tuple[int, int, int]] = []
    for cell in candidates:
        if cell not in picked:
            picked.append(cell)
        if len(picked) >= count:
            break
    return picked


def sample_rate(positions: list[tuple[int, int, int]], probe_fn, clock=time.monotonic) -> tuple[float, int, float]:
    """Misst Sekunden je Zelle an `positions` über `probe_fn` (testbar ohne RCON).

    Gibt (rate, zellen, gesamtsekunden) zurück. F-087: die Rate ist keine
    Konstante (0,65 / 0,72 / 1,21 s gemessen), also wird sie je Lauf gemessen
    statt aus einem festen Faktor gerechnet.
    """
    if not positions:
        return COST_SECONDS, 0, 0.0
    start = clock()
    for pos in positions:
        probe_fn(pos)
    elapsed = max(0.0, clock() - start)
    return elapsed / len(positions), len(positions), elapsed


def measure_rate(conn: dict, positions: list[tuple[int, int, int]]) -> tuple[float, int, float] | None:
    """Echte RCON-Stichprobe: eine Verbindung, dieselbe `identify`-Kaskade wie das Raster."""
    if not positions:
        return None
    import block_probe as bp  # gleicher Ordner

    session = None
    try:
        session = bp.Session(conn["host"], conn["port"], conn["password"])
        if len(positions) > 1:
            # Aufwärmen: der erste Befehl auf einer frischen Verbindung trägt den
            # Handshake — er wird nicht mitgemessen (F-087, sonst 5 s/Zelle bei n=1).
            bp.identify(session, tuple(positions[0]))
        return sample_rate(positions, lambda pos: bp.identify(session, tuple(pos)))
    except (OSError, PermissionError) as exc:
        print(f"Warnung: Raten-Stichprobe fehlgeschlagen ({exc}) — Schätzung mit Default "
              f"{COST_SECONDS:.2f} s/Zelle.", file=sys.stderr)
        return None
    finally:
        if session is not None:
            session.close()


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
    parser.add_argument("--rcon", action="store_true",
                        help="Bau + Umgebung über RCON lesen statt über den Mod (Client aus, langsam)")
    parser.add_argument("--host", default=None, help="RCON-Host für --rcon")
    parser.add_argument("--port", type=int, default=None, help="RCON-Port für --rcon")
    parser.add_argument("--password", default=None, help="RCON-Passwort für --rcon")
    parser.add_argument("--max-cells", type=int, default=None,
                        help="Zellen-Budget für das Umgebungs-Raster bei --rcon "
                             "(Default: aus --time-budget / %.2f s je Zelle)" % COST_SECONDS)
    parser.add_argument("--time-budget", type=int, default=420,
                        help="Sekunden, die der RCON-Lauf höchstens dauern darf (Default: %(default)s)")
    parser.add_argument("--sample-cells", type=int, default=SAMPLE_CELLS,
                        help="Zellen für die Raten-Stichprobe vor dem Raster (Default: %(default)s, 0 = keine)")
    parser.add_argument("--y-below", type=int, default=2,
                        help="y-Ebenen unter der Box im Umgebungs-Raster (Default: %(default)s)")
    parser.add_argument("--y-above", type=int, default=6,
                        help="y-Ebenen über der Box im Umgebungs-Raster (Default: %(default)s); "
                             "kleiner = mehr Umkreis im selben Budget (F-086)")
    parser.add_argument("--only-build", action="store_true",
                        help="nur die Bauabnahme der Box (schnell), ohne Umgebungs-Raster")
    parser.add_argument("--offen", default=os.path.join(HERE, "..", "docs", "OFFEN.md"))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    x1, y1, z1, x2, y2, z2 = args.box
    x1, x2 = min(x1, x2), max(x1, x2)
    y1, y2 = min(y1, y2), max(y1, y2)
    z1, z2 = min(z1, z2), max(z1, z2)

    conn = None
    if args.rcon:
        import rcon  # Secrets sind beim Import geladen (F-082)
        conn = {
            "host": args.host or rcon.env("AIBRAIN_MC_RCON_HOST", "AIBRAIN_RCON_HOST", default="127.0.0.1"),
            "port": args.port or int(rcon.env("AIBRAIN_MC_RCON_PORT", "AIBRAIN_RCON_PORT", default="25575")),
            "password": args.password or rcon.env("AIBRAIN_MC_RCON_PASSWORD", "AIBRAIN_RCON_PASSWORD",
                                                  default="aibrain-test"),
        }
    max_cells = args.max_cells
    # F-087: die Rate ist je Lauf verschieden (0,65 / 0,72 / 1,21 s/Zelle) — vor
    # dem Raster an wenigen echten Zellen messen und mit DIESER Rate rechnen.
    rate, rate_label, sample_seconds = COST_SECONDS, f"Default {COST_SECONDS:.2f}", 0.0
    if conn and args.sample_cells > 0:
        measured = measure_rate(conn, sample_positions([x1, y1, z1, x2, y2, z2], args.sample_cells))
        if measured is not None:
            raw_rate, n, sample_seconds = measured
            rate = clamp_rate(raw_rate)
            rate_label = f"Stichprobe {n} Zellen in {sample_seconds:.1f} s"
            clamped = "" if rate == raw_rate else f", geklemmt auf {rate:.2f}"
            print(f"Rate: {raw_rate:.2f} s/Zelle gemessen ({rate_label}{clamped}; "
                  f"Default {COST_SECONDS:.2f}).", file=sys.stderr)
    if conn and max_cells is None:
        # Budget aus der verfügbaren Zeit statt aus einer festen 600 (F-085);
        # die Stichprobe ist schon verbraucht, also von der Restzeit abziehen.
        max_cells = budget_cells(args.time_budget, rate, sample_seconds)

    if args.only_build:
        structure = run_structure([x1, y1, z1, x2, y2, z2], conn)
        print(json.dumps({"box": [x1, y1, z1, x2, y2, z2], "ok": structure["ok"],
                          "structure": structure["results"], "only_build": True,
                          "environment": [], "furniture_outside": [], "unknown": [],
                          "open_findings": open_findings(args.offen, [x1, y1, z1, x2, y2, z2])},
                         ensure_ascii=False, indent=2) if args.json else
              _print_only_build([x1, y1, z1, x2, y2, z2], structure, args.offen))
        return 0 if structure["ok"] else 1

    ry, ry2, y_clipped = y_window(y1, y2, args.y_below, args.y_above)
    if y_clipped:
        print(f"Hinweis: y-Fenster auf {ry2 - ry + 1} Ebenen gedeckelt (--y-below {args.y_below}, "
              f"--y-above {args.y_above}) — weiter oben liegende Blöcke sind NICHT geprüft.", file=sys.stderr)
    wanted = max(0, min(args.radius, 16))
    pad, rw, rh, rd, cells, over_budget = plan_raster(
        x1, z1, x2, z2, ry, ry2, args.radius, max_cells if conn else None)
    if over_budget:
        print(f"Budget überschritten: der Baukörper allein ist {cells} Zellen groß (Budget {max_cells}) — "
              f"kleiner als Umkreis 0 geht nicht, es wird trotzdem gelesen. Wer das Budget halten will, "
              f"setzt --max-cells {cells} oder verkleinert die Box.", file=sys.stderr)
    elif pad < wanted:
        print(f"Hinweis: Umkreis auf {pad} reduziert (RCON, Budget {max_cells} Zellen) — "
              f"weiter weg liegende Blöcke sind NICHT geprüft.", file=sys.stderr)
    if conn and pad == 0 and wanted > 0:
        # F-086: „Umkreis 0" muss klar als „nur Hauskörper" lesbar sein, sonst
        # liest sich der Bericht wie ein vollständiger Umgebungs-Check.
        print(f"Hinweis: Umkreis 0 — nur Hauskörper, kein Umkreis geprüft "
              f"(y-Fenster {ry2 - ry + 1} Ebenen, Budget {max_cells} Zellen). "
              f"Mehr Umkreis: --y-above {max(0, args.y_above - 3)}/--y-below {args.y_below} "
              f"oder --time-budget {args.time_budget + 120}.", file=sys.stderr)
    if conn:
        need = cells * rate
        print(f"RCON-Raster {rw}×{rh}×{rd} = {cells} Zellen ≈ {need:.0f} s "
              f"({rate:.2f} s/Zelle, {rate_label}, Stichprobe {sample_seconds:.0f} s), "
              f"Zeitbudget {args.time_budget} s …",
              file=sys.stderr)
        if need + sample_seconds > args.time_budget:
            # Nicht blind ins Kommando-Limit laufen (F-085): laut sagen und raus.
            print(f"FEHLER: {cells} Zellen brauchen ≈ {need:.0f} s bei {rate:.2f} s/Zelle "
                  f"({rate_label}), das Zeitbudget ist {args.time_budget} s (Stichprobe "
                  f"{sample_seconds:.0f} s schon verbraucht). Review NICHT durchgeführt. Enger: "
                  f"--time-budget {int(need + sample_seconds) + 30}, kleinerer --radius, "
                  f"kleinere Box oder --only-build (nur Bau).", file=sys.stderr)
            return 4
    rx, rz = x1 - pad, z1 - pad
    data, unknown = load_environment(rx, ry, rz, rw, rh, rd, conn, args.url)
    grid = Grid(data)

    # Ein Raster, beide Prüfungen: die Bauabnahme läuft auf dem Ausschnitt, den
    # der Umgebungs-Lauf schon gelesen hat — sonst kostet das Haus 245 + 637
    # Zellen statt 637 (F-085).
    view = box_view(data, [x1, y1, z1, x2, y2, z2]) if conn else None
    if view is not None:
        structure = structure_from_grid(view)
    else:
        structure = run_structure([x1, y1, z1, x2, y2, z2], conn)

    environment = review_environment(grid)
    outdoor_furniture = furniture_outside(grid, [x1, y1, z1, x2, y2, z2])
    findings = open_findings(args.offen, [x1, y1, z1, x2, y2, z2])

    ok = structure["ok"] and not environment and not outdoor_furniture and not unknown

    if args.json:
        print(json.dumps({
            "box": [x1, y1, z1, x2, y2, z2], "ok": ok,
            "structure": structure["results"], "environment": environment,
            "furniture_outside": outdoor_furniture,
            "unknown": unknown, "radius_used": pad, "radius_wanted": wanted,
            "cells": cells, "budget_exceeded": over_budget,
            "max_cells": max_cells,
            "rate_seconds_per_cell": round(rate, 3), "rate_source": rate_label,
            "sample_seconds": round(sample_seconds, 2),
            "y_below": args.y_below, "y_above": args.y_above, "y_levels": ry2 - ry + 1,
            "open_findings": findings,
        }, ensure_ascii=False, indent=2))
    else:
        print(f"Task-Review {x1}/{y1}/{z1} … {x2}/{y2}/{z2} (Umkreis {pad}"
              f"{', nur Hauskörper' if pad == 0 and wanted > 0 else ''}"
              f", {ry2 - ry + 1} y-Ebenen"
              f"{', Budget überschritten' if over_budget else ''})")
        print("  Bau:")
        for result in structure["results"]:
            print(f"    {'ok  ' if result['ok'] else 'FEHL'} {result['rule']}: {result['detail']}")
            for offender in result["offenders"]:
                print(f"         → {offender}")
        print("  Umgebung:")
        if unknown:
            print(f"    ?    {len(unknown)} Zelle(n) nicht benennbar — Review unvollständig: "
                  + ", ".join(f"{x}/{y}/{z}" for x, y, z in unknown[:6]))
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
        print("Ergebnis:", "bestanden" if ok else ("nicht bewertbar (unbekannte Blöcke)" if unknown else "Mängel offen"))
    if unknown:
        return 2
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
