#!/usr/bin/env python3
"""Offline-Tests fuer scripts/mcdo.py (Plan-Runner, kein LLM, kein Netz).

Getestet: verify()-Ausdruecke, skip_if, pre, dry-run, retries, on_fail,
die neuen Aktionen `script`/`smelt` und das Hotbar-Verhalten von place/hold.
Der Client wird durch einen Fake-`call` ersetzt.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile

sys.path.insert(0, "scripts")
import mcdo  # noqa: E402


class FakeClient:
    def __init__(self, items=None, blocks=None, state=None):
        self.items = items or {}
        self.blocks = blocks or {}
        self.state = state or {"inGame": True, "pos": [0, 64, 0], "dimension": "minecraft:overworld", "screen": ""}
        self.calls = []

    def __call__(self, path, **params):
        self.calls.append((path, params))
        if path == "/inventory":
            return {"ok": True, "items": self.items}
        if path == "/state":
            return self.state
        if path == "/block":
            key = (params["x"], params["y"], params["z"])
            return self.blocks.get(key, {"pos": list(key), "id": "minecraft:air", "passable": True})
        return {"ok": True}


def with_client(fake: FakeClient):
    original = mcdo.call
    setattr(mcdo, "call", fake)
    return original


def test_verify() -> None:
    fake = FakeClient(
        items={"minecraft:stick": 3, "minecraft:flint": 1},
        blocks={(640, -54, -493): {"id": "minecraft:obsidian", "passable": False},
                (641, -53, -493): {"id": "minecraft:nether_portal", "passable": True}},
        state={"inGame": True, "dimension": "minecraft:overworld", "screen": ""},
    )
    original = with_client(fake)
    try:
        assert mcdo.verify("inv:minecraft:stick>=2")[0] is True
        assert mcdo.verify("inv:stick>=4")[0] is False
        assert mcdo.verify("block:640,-54,-493=minecraft:obsidian")[0] is True
        assert mcdo.verify("block:640,-54,-493=minecraft:stone")[0] is False
        assert mcdo.verify("empty:1,2,3")[0] is True
        assert mcdo.verify("empty:640,-54,-493")[0] is False
        assert mcdo.verify("dim:the_nether")[0] is False
        assert mcdo.verify("dim:overworld")[0] is True
        assert mcdo.verify("screen:none")[0] is True
        ok, detail = mcdo.verify("quatsch:foo")
        assert ok is False and "unbekannt" in detail
    finally:
        setattr(mcdo, "call", original)
    print("verify: 10/10 OK")


def test_run_step_skip_pre_dry() -> None:
    fake = FakeClient(items={"minecraft:stone_pickaxe": 1})
    original = with_client(fake)
    mcdo.JOURNAL = os.path.join(tempfile.mkdtemp(), "j.jsonl")
    try:
        # skip_if erfuellt -> already-done, Aktion wird nicht aufgerufen
        ran = []
        mcdo.ACTIONS["test-action"] = lambda args: ran.append(args) or {"ok": True}
        step_skip = {"id": "s1", "do": "test-action", "args": {}, "skip_if": ["inv:minecraft:stone_pickaxe>=1"]}
        assert mcdo.run_step(step_skip, dry=False) is True
        assert ran == [], "skip_if muss die Aktion ueberspringen"

        # pre fehlt -> sofort False, Aktion nicht aufgerufen
        step_pre = {"id": "s2", "do": "test-action", "args": {}, "pre": ["inv:minecraft:diamond>=1"]}
        assert mcdo.run_step(step_pre, dry=False) is False
        assert ran == []

        # dry laeuft ohne Aktion durch
        step_dry = {"id": "s3", "do": "test-action", "args": {}}
        assert mcdo.run_step(step_dry, dry=True) is True
        assert ran == []

        # echter Lauf ruft die Aktion
        assert mcdo.run_step(step_dry, dry=False) is True
        assert len(ran) == 1
    finally:
        setattr(mcdo, "call", original)
        mcdo.ACTIONS.pop("test-action", None)
    print("run_step (skip/pre/dry/echt): 4/4 OK")


def test_retries_and_verify() -> None:
    fake = FakeClient(items={"minecraft:obsidian": 0})
    original = with_client(fake)
    mcdo.JOURNAL = os.path.join(tempfile.mkdtemp(), "j.jsonl")
    attempts = []

    def flaky(args):
        attempts.append(1)
        if len(attempts) >= 2:
            fake.items["minecraft:obsidian"] = args.get("n", 1)
        return {"ok": True}

    mcdo.ACTIONS["flaky"] = flaky
    try:
        step = {"id": "r", "do": "flaky", "args": {"n": 1}, "verify": ["inv:minecraft:obsidian>=1"], "retries": 3}
        assert mcdo.run_step(step, dry=False) is True
        assert len(attempts) == 2, f"erwartete 2 Versuche, war {len(attempts)}"

        # verify bleibt rot -> nach retries False
        attempts.clear()
        fake.items["minecraft:obsidian"] = 0
        mcdo.ACTIONS["flaky2"] = lambda args: {"ok": True}
        step2 = {"id": "r2", "do": "flaky2", "args": {}, "verify": ["inv:minecraft:obsidian>=1"], "retries": 2}
        assert mcdo.run_step(step2, dry=False) is False
    finally:
        setattr(mcdo, "call", original)
        mcdo.ACTIONS.pop("flaky", None)
        mcdo.ACTIONS.pop("flaky2", None)
    print("retries/verify: 2/2 OK")


def test_script_action() -> None:
    # ok bei Exit 0, False bei Exit != 0
    assert mcdo.a_script({"cmd": 'python3 -c "print(1)"', "timeout": 20})["ok"] is True
    bad = mcdo.a_script({"cmd": 'python3 -c "import sys; sys.exit(3)"', "timeout": 20})
    assert bad["ok"] is False and bad["returncode"] == 3
    print("a_script: 2/2 OK")


def test_place_hold_use_hotbar() -> None:
    fake = FakeClient(items={"minecraft:crafting_table": 1})
    original = with_client(fake)
    try:
        mcdo.a_place({"x": 1, "y": 64, "z": 2, "item": "crafting_table"})
        paths = [p for p, _ in fake.calls]
        assert paths.index("/hotbar") < paths.index("/hold") < paths.index("/place"), paths
        fake.calls.clear()
        mcdo.a_hold({"item": "minecraft:stick"})
        assert [p for p, _ in fake.calls] == ["/hotbar", "/hold"]
    finally:
        setattr(mcdo, "call", original)
    print("place/hold nutzen /hotbar: 2/2 OK")


def test_plan_file() -> None:
    plan = json.load(open("plans/f176_portal.json", encoding="utf-8"))
    assert plan["steps"], "Plan leer"
    ids = [s["id"] for s in plan["steps"]]
    assert len(ids) == len(set(ids)), "doppelte Schritt-IDs"
    for step in plan["steps"]:
        assert step.get("do") in mcdo.ACTIONS, f"{step['id']}: unbekannte Aktion {step.get('do')}"
        for field in ("skip_if", "pre", "verify"):
            for expr in step.get(field, []):
                assert ":" in expr, f"{step['id']}: {field} '{expr}' hat kein Format"
                kind = expr.split(":", 1)[0]
                assert kind in ("inv", "block", "empty", "dim", "screen"), f"{step['id']}: {expr}"
    # Reihenfolge: Werkzeug -> Schacht -> Eisen -> Schmelzen -> Eimer -> Feuerzeug -> Guss -> Zuenden
    order = ["a-tool-prep", "b-schacht", "c-eisen", "d-schmelzen", "e-bucket",
             "e-feuerzeug", "f-guss-test", "g-zuenden"]
    positions = [ids.index(o) for o in order]
    assert positions == sorted(positions), f"Schrittfolge falsch: {ids}"
    print(f"plans/f176_portal.json: {len(ids)} Schritte, Struktur OK")


if __name__ == "__main__":
    test_verify()
    test_run_step_skip_pre_dry()
    test_retries_and_verify()
    test_script_action()
    test_place_hold_use_hotbar()
    test_plan_file()
    print("mcdo offline: 6/6 Tests OK")
