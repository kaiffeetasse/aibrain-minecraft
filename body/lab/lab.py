#!/usr/bin/env python3
"""Testlabor (T2): spielt eine Lage mehrmals mit echtem Server und Client durch.

  cd body && ./gradlew labCommands
  python3 lab/lab.py U1.2              # 8 Durchgaenge je Lage
  python3 lab/lab.py U1.2 --write      # Ergebnis in den Skilltree eintragen
"""
from __future__ import annotations

import argparse
import datetime
import json
import signal
import subprocess
import sys

import armor
import eat
import portal
import wounded
from world import BODY, Lab, LabError

CHECKS = {"U1.2": eat.SCENES, "U2.3": wounded.SCENES, "E8.4": portal.SCENES, "U12.4": armor.SCENES}
TESTS = BODY.parent / "docs/skilltree/tests.json"


def write(check: str, passed: int, total: int, scenes: list[str]) -> None:
    tests = json.loads(TESTS.read_text(encoding="utf-8"))
    tests[check] = {"passed": passed, "of": total, "date": datetime.date.today().isoformat(),
                    "note": f"body/lab, Lagen: {', '.join(scenes)}"}
    TESTS.write_text(json.dumps(tests, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    subprocess.run([sys.executable, BODY.parent / "scripts/skilltree.py"], check=True, stdout=subprocess.DEVNULL)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("check", choices=CHECKS)
    parser.add_argument("--runs", type=int, default=8)
    parser.add_argument("--write", action="store_true", help="Ergebnis in docs/skilltree/tests.json eintragen")
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs muss mindestens 1 sein")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))  # damit Lab aufraeumt
    scenes = CHECKS[args.check]
    passed = 0
    try:
        with Lab() as lab:
            for name, scene in scenes.items():
                for number in range(1, args.runs + 1):
                    result = scene(lab)
                    passed += result["ok"]
                    print(f"{'ok ' if result['ok'] else 'ROT'} {name} {number}/{args.runs} "
                          + json.dumps(result, ensure_ascii=False), flush=True)
    except LabError as error:
        print(f"Labor abgebrochen: {error}", file=sys.stderr)
        return 2
    total = args.runs * len(scenes)
    print(f"{args.check}: {passed} von {total}")
    if args.write:
        write(args.check, passed, total, list(scenes))
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
