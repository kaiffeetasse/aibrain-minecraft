#!/usr/bin/env python3
"""Test lab (T2): plays a scenario several times with a real server and client.

  cd body && ./gradlew labCommands
  python3 lab/lab.py U1.2              # 8 runs per scenario
  python3 lab/lab.py U1.2 --write      # enter the result in the skilltree
  python3 lab/lab.py all --runs 3      # replay all previously green lab tests
"""
from __future__ import annotations

import argparse
import datetime
import json
import signal
import subprocess
import sys

import agentflow
import animal
import answers
import armor
import bow
import build
import chest
import chestlook
import crystal
import describe
import dig
import dye
import eat
import farm
import fight
import milk
import brew
import enchant
import trade
import fishing
import animalcare
import discover
import doorlever
import netherportal
import forest
import guard
import hunger
import jump
import kill
import light
import place
import portal
import protect
import retreat
import provisions
import schematic
import shape
import sleep
import smelt
import store
import talk
import tree
import wait
import wear
import wounded
from world import BODY, Lab, LabError

CHECKS = {"U1.2": eat.SCENES, "U2.2": retreat.SCENES, "U2.3": wounded.SCENES, "E8.4": portal.SCENES, "U12.4": armor.SCENES,
          "U8.2": provisions.SCENES, "U3.2": fight.SCENES,
          "M1.2": bow.SCENES, "M1.3": bow.MOVING,
          "E9.3": crystal.SHOOT, "E9.4": crystal.CLIMB,
          "B15.3": talk.DELIVER, "B16.2": talk.STOP, "B17.2": talk.IMPOSSIBLE, "B15.4": talk.WILD,
          "B18.2": talk.HOME, "B19.2": protect.SCENES,
          "B11.2": build.HUT, "B11.4": build.HOUSE, "B12.2": describe.SCENES, "B20.2": chest.SCENES, "B20.3": store.SCENES,
          "B22.2": schematic.SCENES, "B22.3": schematic.CHAT,
          "B2.1": wait.WAIT, "B2.2": wait.COME, "B3.2": guard.SCENES,
          "B4.2": forest.SCENES, "U8.3": hunger.SCENES, "E2.4": smelt.SCENES, "U9.3": sleep.SCENES, "U12.5": wear.SCENES, "B19.3": place.SCENES, "U3.3": kill.SCENES, "B21.3": answers.SCENES, "E1.4": tree.SCENES, "B4.3": tree.PLANT, "E2.5": dye.SCENES, "B7.3": milk.SCENES, "B2.3": animal.SCENES, "B2.4": jump.SCENES, "B9.3": chestlook.LOOK, "B8.3": chestlook.SORT, "B6.3": farm.SCENES, "B19.4": dig.SCENES, "B12.3": shape.SCENES, "B10.3": netherportal.SCENES, "B19.5": doorlever.SCENES, "B2.5": discover.SCENES, "B7.4": animalcare.SCENES, "M3.3": fishing.SCENES, "M5.4": trade.SCENES, "B14.2": light.SCENES,
          "M6.4": enchant.SCENES, "M8.4": brew.SCENES, "A1": agentflow.SCENES}
FULL = 8              # runs per scenario needed for a green test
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
                print(f"{'ok ' if result['ok'] else 'RED'} {name} {number}/{runs} "
                      + json.dumps(result, ensure_ascii=False), flush=True)
    return passed


def still_green(check: str, runs: int) -> bool:
    """Ein Kampf geht selten auch mal schief. Nach einem Ausfall muss der Test mit vollen 8 Durchgaengen sauber sein."""
    for number in (runs, FULL):
        total = number * len(CHECKS[check])
        passed = play(check, number)
        print(f"{check}: {passed} of {total}", flush=True)
        if passed == total:
            return True
        if number == runs:
            print(f"FLAKY: {check}, retrying with {FULL} runs per scenario", flush=True)
    return False


def write(check: str, passed: int, total: int, scenes: list[str]) -> None:
    tests = json.loads(TESTS.read_text(encoding="utf-8"))
    tests[check] = {"passed": passed, "of": total, "date": datetime.date.today().isoformat(),
                    "note": f"body/lab, scenarios: {', '.join(scenes)}"}
    TESTS.write_text(json.dumps(tests, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    subprocess.run([sys.executable, BODY.parent / "scripts/skilltree.py"], check=True, stdout=subprocess.DEVNULL)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("check", choices=[*CHECKS, "all"])
    parser.add_argument("--runs", type=int, default=FULL)
    parser.add_argument("--write", action="store_true", help="enter the result in docs/skilltree/tests.json")
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be at least 1")
    if args.write and args.check == "all":
        parser.error("--write only with a single test")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))  # damit Lab aufraeumt
    try:
        if args.check == "all":
            checks = green(json.loads(TESTS.read_text(encoding="utf-8")))
            red = [check for check in checks if not still_green(check, args.runs)]
            print(f"RED: {', '.join(red)}" if red else f"All green: {', '.join(checks)}")
            return 1 if red else 0
        passed, total = play(args.check, args.runs), args.runs * len(CHECKS[args.check])
    except LabError as error:
        print(f"Lab aborted: {error}", file=sys.stderr)
        return 2
    print(f"{args.check}: {passed} of {total}")
    if args.write:
        write(args.check, passed, total, list(CHECKS[args.check]))
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
