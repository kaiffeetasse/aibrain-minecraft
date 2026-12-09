#!/usr/bin/env python3
"""Preflight für Minecraft-Deployments: Mod-Jar vs. Server-Version vs. Mod-Abhängigkeiten.

Warum: Am 2026-12-09 wurde ein 26.4-Mod auf einen 26.3-Server kopiert (Crash:
ClassNotFoundException) und danach ViaFabric 0.22 auf 26.4 gestartet (Crash-Loop:
unterstützt nur ≤26.3). Beides wäre vor dem Neustart erkennbar gewesen.

Prüft:
  1. `fabric.mod.json` des Mod-Jars: erlaubter `minecraft`-Bereich vs. Zielversion.
  2. Jede weitere Mod im Ziel-mods/: deklarierte `minecraft`-Bereiche (z. B. ViaFabric).
  3. Meldet fehlende harte Abhängigkeiten (`depends`) gegen die vorhandenen Mods.

Aufruf:
  python3 scripts/mc_preflight.py --jar build/libs/aibrain-0.1.0.jar \\
      --version 26.4 --mods-dir /pfad/zu/mods [--quiet]
Exit 0 = grün, 1 = Problem gefunden (Text nennt Jar und Grund).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
from pathlib import Path


def read_mod_json(jar: Path) -> dict | None:
    try:
        with zipfile.ZipFile(jar) as archive:
            with archive.open("fabric.mod.json") as handle:
                return json.load(handle)
    except (OSError, KeyError, zipfile.BadZipFile, json.JSONDecodeError):
        return None


def parse_version(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", text)[:3])


def satisfies(version: str, spec: str) -> bool:
    """Maven-artiger Ausschnitt: *, exakt, >=, <=, >, <, ~x.y, [low,high) / [low,high]."""
    target = parse_version(version)
    for raw in spec.split("||"):
        clause = raw.strip()
        if clause in ("", "*"):
            return True
        ok = True
        if clause[0] in "[(":
            inner = clause[1:-1]
            low, _, high = inner.partition(",")
            if low.strip():
                ok = ok and target >= parse_version(low)
            if high.strip():
                boundary = parse_version(high)
                ok = ok and (target <= boundary if clause.endswith("]") else target < boundary)
        else:
            for token in clause.split():
                if token.startswith(">="):
                    ok = ok and target >= parse_version(token[2:])
                elif token.startswith("<="):
                    ok = ok and target <= parse_version(token[2:])
                elif token.startswith(">"):
                    ok = ok and target > parse_version(token[1:])
                elif token.startswith("<"):
                    ok = ok and target < parse_version(token[1:])
                elif token.startswith("~"):
                    # ~26.4 heißt: gleiche Major.Minor-Reihe (26.4.x), nicht 26.3 oder 26.5
                    base = parse_version(token[1:])
                    ok = ok and target[: len(base)] == base
                elif token:
                    ok = ok and target == parse_version(token)
        if ok:
            return True
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jar", required=True, help="Mod-Jar, das deployt werden soll")
    parser.add_argument("--version", required=True, help="Ziel-Minecraft-Version, z. B. 26.4")
    parser.add_argument("--mods-dir", default="", help="Verzeichnis der Ziel-mods/ (optional)")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    problems: list[str] = []
    jar = Path(args.jar).expanduser()
    data = read_mod_json(jar)
    if data is None:
        print(f"FEHLER: {jar} ist kein lesbares Fabric-Mod-Jar", file=sys.stderr)
        return 1
    spec = (data.get("depends") or {}).get("minecraft", "*")
    if not satisfies(args.version, spec):
        problems.append(f"{jar.name}: erlaubt minecraft '{spec}', Ziel ist {args.version}")
    if not args.quiet:
        print(f"mod   {jar.name}: minecraft '{spec}' → Ziel {args.version} "
              f"{'ok' if satisfies(args.version, spec) else 'FALSCH'}")

    if args.mods_dir:
        mods = Path(args.mods_dir).expanduser()
        available: dict[str, str] = {}
        needed: dict[str, str] = {}
        for other in sorted(mods.glob("*.jar")):
            meta = read_mod_json(other)
            if meta is None:
                continue
            mod_id = meta.get("id", other.stem)
            available[mod_id] = other.name
            depends = (meta.get("depends") or {}).get("minecraft")
            if depends and not satisfies(args.version, depends):
                problems.append(f"{other.name} (id {mod_id}): erlaubt minecraft '{depends}', Ziel ist {args.version}")
            for dep in (meta.get("depends") or {}):
                if dep not in ("minecraft", "java", "fabricloader", "fabric-api"):
                    needed[dep] = f"{other.name} braucht {dep}"
            if not args.quiet:
                print(f"mods  {other.name}: minecraft '{depends or '*'}' "
                      f"{'ok' if not depends or satisfies(args.version, depends) else 'FALSCH'}")
        for dep, why in needed.items():
            if dep not in available:
                problems.append(f"{why}, ist aber nicht in {mods}")

    if problems:
        print("\nPREFLIGHT ROT:", file=sys.stderr)
        for problem in problems:
            print(f"  - {problem}", file=sys.stderr)
        print("Nicht deployen — erst Version/Mods angleichen (siehe docs/stories/OPS-8-port-26-4.md).",
              file=sys.stderr)
        return 1
    if not args.quiet:
        print("PREFLIGHT grün")
    return 0


if __name__ == "__main__":
    sys.exit(main())
