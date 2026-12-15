#!/usr/bin/env python3
"""W3-Tests: die W2-Tools aus toolbox.py (check_area_safety, obtain_flint,
ensure_workstation, eat, t_place) — je Erfolg und Fehlerfall.

Offline (immer): toolbox.call wird durch einen Fake-HTTP-Ersatz getauscht,
so wie die Tools ihre Antworten sehen. Kein Net, kein Client nötig.
Live (nur wenn Client 127.0.0.1:18799 antwortet): check_area_safety mit
Vertrag ok/value/evidence/error/retryable.

    python3 scripts/test_toolbox_w2.py
"""
from __future__ import annotations

import sys
import urllib.request

sys.path.insert(0, "scripts")
import toolbox  # noqa: E402


class Fake:
    """Antwortet wie der Client: ordnet Pfad -> Handler(callable(**params))."""

    def __init__(self, routes: dict):
        self.routes = routes
        self.calls: list[tuple] = []

    def __call__(self, path: str, **params) -> dict:
        self.calls.append((path, params))
        handler = self.routes.get(path)
        if handler is None:
            return {"ok": True}
        return handler(**params) if callable(handler) else handler

    def path_calls(self, path: str) -> int:
        return sum(1 for p, _ in self.calls if p == path)


def patch(fake: Fake):
    original = toolbox.call
    setattr(toolbox, "call", fake)
    return original


# ----------------------------------------------------------------- Tests
def test_check_area_safety() -> None:
    base = {"x": 10, "y": 64, "z": 10}
    safe_routes = {
        "/block": lambda x, y, z: {"id": "minecraft:air", "passable": True} if y >= 64
        else {"id": "minecraft:stone", "passable": False},
        "/entities": {"entities": []},
    }
    original = patch(Fake(safe_routes))
    try:
        entry = toolbox.execute("check_area_safety", {**base, "radius": 4})
        assert entry["ok"] is True and entry["safe"] is True, entry
        assert entry["hazards"] == [] and entry["drop"] == 0, entry
        for key in ("ok", "value", "evidence", "error", "retryable"):
            assert key in entry, f"check_area_safety: {key} fehlt"
    finally:
        setattr(toolbox, "call", original)

    # Lava direkt daneben
    lava_routes = dict(safe_routes)
    lava_routes["/block"] = lambda x, y, z: {"id": "minecraft:lava", "passable": False} \
        if (x, y, z) == (11, 64, 10) else {"id": "minecraft:air", "passable": True} if y >= 64 \
        else {"id": "minecraft:stone", "passable": False}
    original = patch(Fake(lava_routes))
    try:
        entry = toolbox.execute("check_area_safety", {**base, "radius": 4})
        assert entry["ok"] is False and entry["safe"] is False, entry
        assert any(h.startswith("lava@") for h in entry["hazards"]), entry
    finally:
        setattr(toolbox, "call", original)

    # Abgrund: 4 Bloecke Luft unter dem Punkt
    fall_routes = {
        "/block": lambda x, y, z: {"id": "minecraft:air", "passable": True},
        "/entities": {"entities": []},
    }
    original = patch(Fake(fall_routes))
    try:
        entry = toolbox.execute("check_area_safety", {**base, "radius": 4})
        assert entry["ok"] is False and entry["drop"] >= 3, entry
        assert any(h.startswith("fall>") for h in entry["hazards"]), entry
    finally:
        setattr(toolbox, "call", original)

    # Zombie in der Naehe
    mob_routes = {
        "/block": lambda x, y, z: {"id": "minecraft:stone", "passable": False},
        "/entities": {"entities": [{"type": "minecraft:zombie", "pos": [10, 64, 12], "dist": 2.0}]},
    }
    original = patch(Fake(mob_routes))
    try:
        entry = toolbox.execute("check_area_safety", {**base, "radius": 4})
        assert entry["ok"] is False, entry
        assert "mobs:zombie" in entry["hazards"], entry
    finally:
        setattr(toolbox, "call", original)
    print("check_area_safety: 4/4 OK (sicher, lava, fall, mobs)")


def test_obtain_flint() -> None:
    stock = {"minecraft:flint": 0}
    state = {"scans": 1}

    def scan(**kw):
        if kw.get("block") != "minecraft:gravel":
            return {"ok": True, "pos": []}
        if state["scans"] > 0:
            state["scans"] -= 1
            return {"ok": True, "pos": [[5, 64, 5]]}
        return {"ok": True, "pos": []}

    def job(**kw):
        stock["minecraft:flint"] += 1  # ein Gravel -> Flint
        return {"ok": True, "targets": 1}

    routes = {
        "/inventory": lambda **kw: {"items": dict(stock)},
        "/scan": scan,
        "/job": job,
        "/job/status": {"active": False, "state": "done"},
    }
    original = patch(Fake(routes))
    try:
        entry = toolbox.execute("obtain_flint", {"max_cycles": 3})
        assert entry["ok"] is True and entry["flint"] == 1, entry
        assert entry.get("cycles", 0) >= 1, entry
    finally:
        setattr(toolbox, "call", original)

    # Fehlerfall: kein Kies in Sicht -> ehrlich failed, Inventar unveraendert
    stock["minecraft:flint"] = 0
    routes = {
        "/inventory": lambda **kw: {"items": dict(stock)},
        "/scan": {"ok": True, "pos": []},
        "/job": {"ok": True},
        "/job/status": {"active": False},
    }
    original = patch(Fake(routes))
    try:
        entry = toolbox.execute("obtain_flint", {"max_cycles": 3})
        assert entry["ok"] is False and entry["flint"] == 0, entry
        assert entry["error"], "Fehlerfall muss error-Code tragen"
    finally:
        setattr(toolbox, "call", original)
    print("obtain_flint: 2/2 OK (flint nach Gravel, keine Quelle)")


def test_ensure_workstation() -> None:
    # 1) Tisch steht schon in Reichweite
    routes = {
        "/scan": {"ok": True, "pos": [[5, 64, 5]]},
        "/inventory": {"items": {}},
    }
    original = patch(Fake(routes))
    try:
        entry = toolbox.execute("ensure_workstation", {"station": "crafting_table"})
        assert entry["ok"] is True and entry["pos"] == [5, 64, 5], entry
    finally:
        setattr(toolbox, "call", original)

    # 2) Tisch im Inventar, aber keiner in Reichweite -> platzieren
    stock = {"minecraft:crafting_table": 1}

    def block(x, y, z):
        # nur (1,0) relativ zum Spieler (0,64,0) ist frei
        return {"id": "minecraft:air", "passable": True} if (x, y, z) == (1, 64, 0) \
            else {"id": "minecraft:grass_block", "passable": False}

    routes = {
        "/scan": {"ok": True, "pos": []},
        "/inventory": lambda **kw: {"items": dict(stock)},
        "/state": {"ok": True, "pos": [0.5, 64.0, 0.5], "health": 20},
        "/block": block,
        "/hotbar": {"ok": True, "slot": 0},
        "/place": {"ok": True, "detail": "placed 1,64,0"},
    }
    original = patch(Fake(routes))
    try:
        entry = toolbox.execute("ensure_workstation", {"station": "crafting_table"})
        assert entry["ok"] is True and entry["pos"] == [1, 64, 0], entry
    finally:
        setattr(toolbox, "call", original)

    # 3) nichts im Inventar, Rezept fehlgeschlagen -> Fehler mit Klartext
    routes = {
        "/scan": {"ok": True, "pos": []},
        "/inventory": {"items": {}},
        "/craft": {"ok": False, "detail": "fehlt: planks"},
    }
    original = patch(Fake(routes))
    try:
        entry = toolbox.execute("ensure_workstation", {"station": "furnace"})
        assert entry["ok"] is False and "nicht craftbar" in entry["detail"], entry
    finally:
        setattr(toolbox, "call", original)
    print("ensure_workstation: 3/3 OK (vorhanden, platziert, nicht craftbar)")


def test_eat() -> None:
    stock = {"minecraft:bread": 2}
    food = {"value": 14}
    eaten = {"done": False}

    def state(**kw):
        return {"ok": True, "pos": [0, 64, 0], "food": food["value"], "health": 20}

    def eat(**kw):
        if eaten["done"]:
            return {"ok": True}
        eaten["done"] = True
        stock["minecraft:bread"] -= 1
        food["value"] = 18
        return {"ok": True, "detail": "gegessen"}

    routes = {
        "/inventory": lambda **kw: {"items": dict(stock)},
        "/state": state,
        "/hotbar": {"ok": True, "slot": 8},
        "/hold": {"ok": True},
        "/eat": eat,
    }
    original = patch(Fake(routes))
    try:
        entry = toolbox.execute("eat", {})
        assert entry["ok"] is True and entry["item"] == "minecraft:bread", entry
        assert entry["before"] == 14 and entry["after"] == 18, entry
        assert stock["minecraft:bread"] == 1
    finally:
        setattr(toolbox, "call", original)

    # kein Essen im Inventar
    routes = {"/inventory": {"items": {"minecraft:stick": 3}}, "/state": state}
    original = patch(Fake(routes))
    try:
        entry = toolbox.execute("eat", {})
        assert entry["ok"] is False and "kein Essen" in entry["detail"], entry
    finally:
        setattr(toolbox, "call", original)

    # /eat meldet ok, aber Hunger/Bestand aendern sich nicht -> ehrlich False
    routes = {
        "/inventory": {"items": {"minecraft:bread": 1}},
        "/state": {"ok": True, "food": 20},
        "/hotbar": {"ok": True},
        "/hold": {"ok": True},
        "/eat": {"ok": True},
    }
    original = patch(Fake(routes))
    try:
        entry = toolbox.execute("eat", {})
        assert entry["ok"] is False, f"ohne Wirkung kein ok: {entry}"
    finally:
        setattr(toolbox, "call", original)
    print("eat: 3/3 OK (isst, kein Essen, ohne Wirkung)")


def test_ensure_table_here() -> None:
    """ensure_table_here darf nie "kein Tisch" liefern: Stamm -> Bretter -> Tisch -> platzieren."""
    stock = {"minecraft:oak_log": 1}
    placed = {"done": False}

    def inventory(**kw):
        return {"items": dict(stock)}

    def craft(item=None, count=1, **kw):
        item = item or ""
        if item.endswith("planks"):
            stock["minecraft:oak_log"] = 0
            stock["minecraft:oak_planks"] = stock.get("minecraft:oak_planks", 0) + 4 * count
            return {"ok": True, "detail": "crafted planks"}
        if item.endswith("crafting_table"):
            if stock.get("minecraft:oak_planks", 0) < 4:
                return {"ok": False, "detail": "fehlt: planks"}
            stock["minecraft:oak_planks"] -= 4
            stock["minecraft:crafting_table"] = stock.get("minecraft:crafting_table", 0) + 1
            return {"ok": True, "detail": "crafted table"}
        return {"ok": False, "detail": "unbekannt"}

    def block(x, y, z):
        if (x, y, z) == (1, 64, 0):
            if placed["done"]:
                return {"id": "minecraft:crafting_table", "passable": False}
            return {"id": "minecraft:air", "passable": True}
        if (x, y, z) == (1, 63, 0):
            return {"id": "minecraft:dirt", "passable": False}
        return {"id": "minecraft:grass_block", "passable": False}

    def place(x=None, y=None, z=None, item=None, **kw):
        placed["done"] = True
        key = item if str(item or "").startswith("minecraft:") else "minecraft:" + str(item)
        stock[key] = max(0, stock.get(key, 0) - 1)
        return {"ok": True, "detail": f"placed {x},{y},{z}"}

    routes = {
        "/scan": {"ok": True, "pos": []},
        "/inventory": inventory,
        "/state": {"ok": True, "pos": [0.5, 64.0, 0.5], "health": 20},
        "/block": block,
        "/craft": craft,
        "/hotbar": {"ok": True, "slot": 0},
        "/place": place,
        "/goto": {"ok": True},
        "/use": {"ok": True},
    }
    original = patch(Fake(routes))
    try:
        ok = toolbox.ensure_table_here()
        assert ok is True, "Tisch haette gecraftet + platziert werden muessen"
        assert placed["done"], "Tisch muss neben dem Spieler stehen"
        assert stock.get("minecraft:crafting_table", 0) == 0, "Tisch-Item muss verbraucht sein"
    finally:
        setattr(toolbox, "call", original)
    print("ensure_table_here: 1/1 OK (Stamm -> Bretter -> Tisch -> platziert)")


def test_place_hotbar_retry() -> None:
    attempts = {"n": 0}

    def place(x, y, z, item=None):
        attempts["n"] += 1
        if attempts["n"] == 1:
            return {"ok": False, "detail": "item not in hotbar"}
        return {"ok": True, "detail": f"placed {x},{y},{z}"}

    routes = {"/hotbar": {"ok": True, "slot": 3}, "/place": place}
    fake = Fake(routes)
    original = patch(fake)
    try:
        entry = toolbox.execute("place", {"x": 1, "y": 64, "z": 2, "item": "crafting_table"})
        assert entry["ok"] is True, entry
        assert fake.path_calls("/hotbar") >= 2, "Hotbar muss vor + nach dem Fehler gesetzt werden"
    finally:
        setattr(toolbox, "call", original)
    print("t_place: 1/1 OK (hotbar-Fehler -> zweiter Versuch klappt)")


def test_live() -> bool:
    try:
        urllib.request.urlopen("http://127.0.0.1:18799/state", timeout=3).read()
    except Exception:  # noqa: BLE001
        print("live: Client nicht erreichbar - uebersprungen")
        return False
    state = toolbox.call("/state")
    pos = state.get("pos") or [0, 0, 0]
    entry = toolbox.execute("check_area_safety",
                            {"x": int(pos[0]), "y": int(pos[1]), "z": int(pos[2]), "radius": 4})
    for key in ("ok", "value", "evidence", "error", "retryable"):
        assert key in entry, f"live check_area_safety: {key} fehlt"
    assert isinstance(entry["ok"], bool) and entry["evidence"], entry
    print(f"live check_area_safety: ok={entry['ok']} detail={entry['detail'][:60]}")
    return True


if __name__ == "__main__":
    test_check_area_safety()
    test_obtain_flint()
    test_ensure_workstation()
    test_eat()
    test_place_hotbar_retry()
    test_ensure_table_here()
    print("toolbox_w2 offline: 6/6 Tests OK")
    test_live()
