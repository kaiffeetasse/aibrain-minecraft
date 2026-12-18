#!/usr/bin/env python3
"""Testlabor (T2): spielt eine Lage mehrmals mit echtem Server und Client durch.

  cd body && ./gradlew labCommands
  python3 lab/lab.py U1.2              # 8 Durchgaenge je Lage
  python3 lab/lab.py U1.2 --write      # Ergebnis in den Skilltree eintragen
  python3 lab/lab.py gruen --runs 3    # alles, was schon gruen war, noch einmal
"""
from __future__ import annotations

import argparse
import datetime
import json
import signal
import subprocess
import sys

import armor
import bow
import build
import chest
import crystal
import describe
import eat
import fight
import forest
import guard
import portal
import protect
import proviant
import talk
import wait
import wounded
from world import BODY, Lab, LabError

CHECKS = {"U1.2": eat.SCENES, "U2.3": wounded.SCENES, "E8.4": portal.SCENES, "U12.4": armor.SCENES,
          "U8.2": proviant.SCENES, "U3.2": fight.SCENES,
          "M1.2": bow.SCENES, "M1.3": bow.MOVING,
          "E9.3": crystal.SHOOT, "E9.4": crystal.CLIMB,
          "B15.3": talk.DELIVER, "B16.2": talk.STOP, "B17.2": talk.IMPOSSIBLE, "B15.4": talk.WILD,
          "B18.2": talk.HOME, "B19.2": protect.SCENES,
          "B11.2": build.HUT, "B11.4": build.HOUSE, "B12.2": describe.SCENES, "B20.2": chest.SCENES,
          "B2.1": wait.WAIT, "B2.2": wait.COME, "B3.2": guard.SCENES,
          "B4.2": forest.SCENES}
FULL = 8              # so viele Durchgaenge je Lage braucht ein gruener Test
TESTS = BODY.parent / "docs/skilltree/tests.json"


def green(tests: dict) -> list[str]:
    """Labortests, die laut Skilltree bestanden sind. Sie duerfen nicht wieder rot werden."""
    return [check for check in CHECKS if check in tests and tests[check]["passed"] == tests[check]["of"]]


def play(check: str, runs: int) -> int:
    """Jeder Test bekommt eine frische Welt, sonst stoert der eine den naechsten."""
    passed = 0
    with Lab() as lab:
        for name, scene in CHECKS[check].items():
            for number in range(1, runs + 1):
                result = scene(lab)
                passed += result["ok"]
                print(f"{'ok ' if result['ok'] else 'ROT'} {name} {number}/{runs} "
                      + json.dumps(result, ensure_ascii=False), flush=True)
    return passed


def still_green(check: str, runs: int) -> bool:
    """Ein Kampf geht selten auch mal schief. Nach einem Ausfall muss der Test mit vollen 8 Durchgaengen sauber sein."""
    for number in (runs, FULL):
        total = number * len(CHECKS[check])
        passed = play(check, number)
        print(f"{check}: {passed} von {total}", flush=True)
        if passed == total:
            return True
        if number == runs:
            print(f"WACKLIG: {check}, noch einmal mit {FULL} Durchgaengen je Lage", flush=True)
    return False


def write(check: str, passed: int, total: int, scenes: list[str]) -> None:
    tests = json.loads(TESTS.read_text(encoding="utf-8"))
    tests[check] = {"passed": passed, "of": total, "date": datetime.date.today().isoformat(),
                    "note": f"body/lab, Lagen: {', '.join(scenes)}"}
    TESTS.write_text(json.dumps(tests, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    subprocess.run([sys.executable, BODY.parent / "scripts/skilltree.py"], check=True, stdout=subprocess.DEVNULL)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("check", choices=[*CHECKS, "gruen"])
    parser.add_argument("--runs", type=int, default=FULL)
    parser.add_argument("--write", action="store_true", help="Ergebnis in docs/skilltree/tests.json eintragen")
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs muss mindestens 1 sein")
    if args.write and args.check == "gruen":
        parser.error("--write nur mit einem einzelnen Test")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))  # damit Lab aufraeumt
    try:
        if args.check == "gruen":
            checks = green(json.loads(TESTS.read_text(encoding="utf-8")))
            red = [check for check in checks if not still_green(check, args.runs)]
            print(f"ROT: {', '.join(red)}" if red else f"Alle gruen: {', '.join(checks)}")
            return 1 if red else 0
        passed, total = play(args.check, args.runs), args.runs * len(CHECKS[args.check])
    except LabError as error:
        print(f"Labor abgebrochen: {error}", file=sys.stderr)
        return 2
    print(f"{args.check}: {passed} von {total}")
    if args.write:
        write(args.check, passed, total, list(CHECKS[args.check]))
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
