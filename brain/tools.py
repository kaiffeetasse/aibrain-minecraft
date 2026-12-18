"""Deterministic tools for the agent layer: strict argument validation and compact results.

Every tool returns JSON with at least {ok, done, delta, reason}. Write tools create existing Etappe/order
entries and wait for the worker/body to measure the result; no tool exposes raw Minecraft or server commands.
"""
from __future__ import annotations

import math
import re
import threading

from understand import HOECHSTENS, WELT, Etappe, bestand

TOOL_TIMEOUT = 120.0


def _fehler(grund: str, done: bool = False) -> dict:
    return {"ok": False, "done": done, "delta": 0, "reason": grund[:160]}


def _erfolg(delta: int = 0, reason: str = "", **werte) -> dict:
    return {"ok": True, "done": True, "delta": int(delta), "reason": reason, **werte}


SCHEMAS = {
    "get_state": {
        "type": "function",
        "function": {
            "name": "get_state",
            "description": "Compact state: position, health, food, inventory, dimension, active order, visible player and places.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    "list_capabilities": {
        "type": "function",
        "function": {
            "name": "list_capabilities",
            "description": "List available tools and the item names that can be fetched.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    "list_places": {
        "type": "function",
        "function": {
            "name": "list_places",
            "description": "List remembered places with coordinates and dimension.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    "stop": {
        "type": "function",
        "function": {
            "name": "stop",
            "description": "Immediately stop the current order, the body and any running agent session.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    "get_item": {
        "type": "function",
        "function": {
            "name": "get_item",
            "description": "Collect or craft an item deterministically and wait until the measured order finishes.",
            "parameters": {
                "type": "object",
                "properties": {
                    "item": {"type": "string", "minLength": 1, "maxLength": 64},
                    "count": {"type": "integer", "minimum": 1, "maximum": HOECHSTENS},
                },
                "required": ["item", "count"],
                "additionalProperties": False,
            },
        },
    },
    "come_here": {
        "type": "function",
        "function": {
            "name": "come_here",
            "description": "Walk to the player who asked and wait until the measured order finishes.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    "go_to": {
        "type": "function",
        "function": {
            "name": "go_to",
            "description": "Go to coordinates (x and z, optional y), a remembered place, a height, a direction and distance, or another dimension. Give exactly one of those targets.",
            "parameters": {
                "type": "object",
                "properties": {
                    "x": {"type": "integer", "minimum": -30000000, "maximum": 30000000},
                    "y": {"type": "integer", "minimum": -64, "maximum": 320},
                    "z": {"type": "integer", "minimum": -30000000, "maximum": 30000000},
                    "place": {"type": "string", "minLength": 1, "maxLength": 30},
                    "height": {"type": "integer", "minimum": -64, "maximum": 320},
                    "direction": {"type": "string", "enum": ["north", "south", "east", "west"]},
                    "distance": {"type": "integer", "minimum": 1, "maximum": 100000},
                    "dimension": {"type": "string", "enum": ["nether", "overworld", "end"]},
                },
                "additionalProperties": False,
            },
        },
    },
    "follow_player": {
        "type": "function",
        "function": {
            "name": "follow_player",
            "description": "Follow the player who asked (or another visible player) until a new order or stop arrives.",
            "parameters": {
                "type": "object",
                "properties": {"player": {"type": "string", "minLength": 1, "maxLength": 16}},
                "additionalProperties": False,
            },
        },
    },
    "wait_here": {
        "type": "function",
        "function": {
            "name": "wait_here",
            "description": "Hold the current spot until a new order or stop arrives; walks back if pushed away.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    "protect_player": {
        "type": "function",
        "function": {
            "name": "protect_player",
            "description": "Stay with the player who asked (or another visible player) and fight what attacks them.",
            "parameters": {
                "type": "object",
                "properties": {"player": {"type": "string", "minLength": 1, "maxLength": 16}},
                "additionalProperties": False,
            },
        },
    },
}


def schemas() -> list[dict]:
    return [SCHEMAS[name] for name in ("get_state", "list_capabilities", "list_places", "stop", "get_item", "come_here",
                                       "go_to", "follow_player", "wait_here", "protect_player")]


def _pruefe(argumente, schema: dict) -> str:
    """Returns a short reason if the arguments do not match the schema, otherwise ''."""
    if not isinstance(argumente, dict):
        return "arguments must be a JSON object"
    parameter = schema.get("function", schema).get("parameters", {})
    eigenschaften = parameter.get("properties", {})
    for schluessel in argumente:
        if schluessel not in eigenschaften:
            return f"unknown argument: {schluessel}"
    for schluessel in parameter.get("required", []):
        if schluessel not in argumente:
            return f"missing argument: {schluessel}"
    for schluessel, wert in argumente.items():
        regel = eigenschaften[schluessel]
        typ = regel.get("type")
        if typ == "string":
            if not isinstance(wert, str) or not regel.get("minLength", 0) <= len(wert) <= regel.get("maxLength", 100000):
                return f"invalid {schluessel}"
            if "enum" in regel and wert not in regel["enum"]:
                return f"invalid {schluessel}: must be one of {', '.join(regel['enum'])}"
        elif typ == "integer":
            if type(wert) is not int or not regel.get("minimum", -10**9) <= wert <= regel.get("maximum", 10**9):
                return f"invalid {schluessel}: must be an integer between {regel.get('minimum')} and {regel.get('maximum')}"
    return ""


class Werkzeuge:
    """Tool registry bound to one agent session. `umgebung` is the worker (or a fake in tests)."""

    def __init__(self, umgebung, von: str, weg: str, text: str, abbruch: threading.Event | None = None,
                 timeout: float = TOOL_TIMEOUT) -> None:
        self.umgebung, self.von, self.weg, self.text = umgebung, von, weg, text
        self.abbruch, self.timeout = abbruch or threading.Event(), timeout

    def schemas(self) -> list[dict]:
        """OpenAI-compatible schema list; the toolbox is still small enough for one request."""
        return schemas()

    def kurzstatus(self) -> dict:
        """Compact state sent once as prompt context; never logs, player lists or server addresses."""
        snap = self.umgebung.agent_snapshot(self.von) or {}
        if not snap.get("in_game"):
            return {"in_game": False}
        return {name: snap.get(name) for name in
                ("position", "health", "food", "dimension", "inventory", "active_order", "places")}

    def ausfuehren(self, name: str, argumente, timeout: float | None = None) -> dict:
        if not isinstance(name, str) or name not in SCHEMAS:
            return _fehler(f"unknown tool: {str(name)[:40]}", done=True)
        grund = _pruefe(argumente, SCHEMAS[name])
        if grund:
            return _fehler(grund, done=True)
        try:
            if name == "get_state":
                return self._get_state()
            if name == "list_capabilities":
                return self._list_capabilities()
            if name == "list_places":
                return self._list_places()
            if name == "stop":
                self.umgebung.agent_stopp(self.von, self.weg)
                return _erfolg(0, "stopped")
            if name == "get_item":
                return self._get_item(argumente["item"], argumente["count"], timeout)
            if name == "come_here":
                return self._come_here(timeout)
            if name == "go_to":
                return self._go_to(argumente, timeout)
            if name == "follow_player":
                return self._follow_player(argumente, timeout)
            if name == "wait_here":
                return self._wait_here(timeout)
            if name == "protect_player":
                return self._protect_player(argumente, timeout)
        except Exception as fehler:  # a broken body must become a short tool result, not a crash
            return _fehler(f"{type(fehler).__name__}: {fehler}", done=True)
        return _fehler("unknown tool", done=True)

    def _get_state(self) -> dict:
        snap = self.umgebung.agent_snapshot(self.von) or {}
        if not snap.get("in_game"):
            return _fehler("not in the game right now", done=True)
        state = {name: snap.get(name) for name in
                 ("position", "health", "food", "dimension", "inventory", "active_order", "players_visible",
                  "player_visible", "places", "chests")}
        return _erfolg(0, "", state=state)

    def _list_capabilities(self) -> dict:
        katalog = self.umgebung.agent_katalog() or {}
        return _erfolg(0, "", tools=[schema["function"]["name"] for schema in self.schemas()],
                       items=sorted(katalog), max_count=HOECHSTENS)

    def _list_places(self) -> dict:
        orte = self.umgebung.agent_orte(self.von) or {}
        return _erfolg(0, "", places={name: {"pos": list(ort[:-1]), "dimension": ort[-1]} for name, ort in orte.items()})

    @staticmethod
    def _abstand(snap: dict) -> float | None:
        pos = snap.get("player_position")
        if not pos or not snap.get("position") or len(pos) < 3 or len(snap.get("position", [])) < 3:
            return None
        return math.dist([float(z) for z in pos], [float(z) for z in snap["position"]])

    def _warten(self, nr: int, timeout: float | None, endlos: bool = False) -> dict:
        return self.umgebung.agent_warte(nr, timeout if timeout is not None else self.timeout, self.abbruch,
                                         endlos=endlos)

    @staticmethod
    def _ergebnis(status: dict, delta: int, erfolg: bool) -> dict:
        stand = status.get("status")
        if erfolg and stand == "fertig":
            return _erfolg(delta, "")
        if stand == "timeout":
            return {"ok": False, "done": False, "delta": int(delta), "reason": status.get("grund") or "timed out"}
        return {"ok": False, "done": True, "delta": int(delta), "reason": status.get("grund") or stand or "failed"}

    def _get_item(self, item: str, count: int, timeout: float | None) -> dict:
        katalog = self.umgebung.agent_katalog() or {}
        if item not in katalog:
            return _fehler(f"unknown item: {item}", done=True)
        vorher = self.umgebung.agent_snapshot(self.von) or {}
        if not vorher.get("in_game"):
            return _fehler("not in the game right now", done=True)
        inv_vorher = vorher.get("inventory") or {}
        nr = self.umgebung.agent_starte(self.text, self.von, self.weg,
                                        [Etappe("holen", was=item, anzahl=count)])
        status = self._warten(nr, timeout)
        nachher = self.umgebung.agent_snapshot(self.von) or {}
        delta = max(0, bestand(item, katalog, nachher.get("inventory") or {}) - bestand(item, katalog, inv_vorher))
        return self._ergebnis(status, delta, status.get("status") == "fertig")

    def _come_here(self, timeout: float | None) -> dict:
        vorher = self.umgebung.agent_snapshot(self.von) or {}
        if not vorher.get("in_game"):
            return _fehler("not in the game right now", done=True)
        abstand_vorher = self._abstand(vorher)
        nr = self.umgebung.agent_starte(self.text, self.von, self.weg, [Etappe("kommen", ziel=self.von)])
        status = self._warten(nr, timeout)
        nachher = self.umgebung.agent_snapshot(self.von) or {}
        abstand_nachher = self._abstand(nachher)
        delta = 0
        if abstand_vorher is not None and abstand_nachher is not None:
            delta = max(0, round(abstand_vorher - abstand_nachher))
        return self._ergebnis(status, delta, status.get("status") == "fertig")

    @staticmethod
    def _bewegung(vorher: dict, nachher: dict) -> int:
        if not vorher.get("in_game") or not nachher.get("in_game"):
            return 0
        if vorher.get("dimension") != nachher.get("dimension"):
            return 1
        p1, p2 = vorher.get("position"), nachher.get("position")
        if not p1 or not p2 or len(p1) < 3 or len(p2) < 3:
            return 0
        return round(math.dist([float(z) for z in p1], [float(z) for z in p2]))

    def _go_to(self, argumente: dict, timeout: float | None) -> dict:
        keys = set(argumente)
        if keys <= {"x", "y", "z"} and {"x", "z"} <= keys:
            ziel = [argumente["x"], argumente["y"], argumente["z"]] if "y" in keys else [argumente["x"], argumente["z"]]
            etappe = Etappe("gehen", ziel=ziel)
        elif keys == {"place"}:
            orte = self.umgebung.agent_orte(self.von) or {}
            gesucht = argumente["place"].strip().lower()
            name = next((name for name in orte if name.lower() == gesucht), None)
            if name is None:
                return _fehler(f"unknown place: {argumente['place']}", done=True)
            ort = orte[name]
            etappe = Etappe("gehen", ziel=list(ort[:-1]), dim=ort[-1], was=name)
        elif keys == {"height"}:
            etappe = Etappe("gehen", ziel=[argumente["height"]])
        elif keys == {"direction", "distance"}:
            x, z = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}[argumente["direction"]]
            etappe = Etappe("gehen", ziel=[x * argumente["distance"], z * argumente["distance"]], relativ=True)
        elif keys == {"dimension"}:
            etappe = Etappe("gehen", ziel=[], dim=WELT[argumente["dimension"]])
        else:
            return _fehler("give exactly one target: x/z, place, height, direction+distance or dimension", done=True)
        vorher = self.umgebung.agent_snapshot(self.von) or {}
        if not vorher.get("in_game"):
            return _fehler("not in the game right now", done=True)
        nr = self.umgebung.agent_starte(self.text, self.von, self.weg, [etappe])
        status = self._warten(nr, timeout)
        nachher = self.umgebung.agent_snapshot(self.von) or {}
        return self._ergebnis(status, self._bewegung(vorher, nachher), status.get("status") == "fertig")

    def _spieler(self, argumente: dict) -> tuple[str | None, str]:
        ziel = str(argumente.get("player") or self.von)
        bekannt = {self.von}
        if hasattr(self.umgebung, "agent_spieler"):
            bekannt.update(self.umgebung.agent_spieler() or [])
        if not re.fullmatch(r"[A-Za-z0-9_]{1,16}", ziel) or ziel not in bekannt:
            return None, f"unknown or invisible player: {ziel[:20]}"
        return ziel, ""

    def _follow_player(self, argumente: dict, timeout: float | None) -> dict:
        vorher = self.umgebung.agent_snapshot(self.von) or {}
        if not vorher.get("in_game"):
            return _fehler("not in the game right now", done=True)
        ziel, fehler = self._spieler(argumente)
        if fehler:
            return _fehler(fehler, done=True)
        nr = self.umgebung.agent_starte(self.text, self.von, self.weg, [Etappe("folgen", ziel=ziel)])
        status = self._warten(nr, timeout, endlos=True)
        return self._ergebnis(status, 0, status.get("status") == "fertig")

    def _wait_here(self, timeout: float | None) -> dict:
        vorher = self.umgebung.agent_snapshot(self.von) or {}
        if not vorher.get("in_game"):
            return _fehler("not in the game right now", done=True)
        nr = self.umgebung.agent_starte(self.text, self.von, self.weg, [Etappe("warten")])
        status = self._warten(nr, timeout, endlos=True)
        return self._ergebnis(status, 0, status.get("status") == "fertig")

    def _protect_player(self, argumente: dict, timeout: float | None) -> dict:
        vorher = self.umgebung.agent_snapshot(self.von) or {}
        if not vorher.get("in_game"):
            return _fehler("not in the game right now", done=True)
        ziel, fehler = self._spieler(argumente)
        if fehler:
            return _fehler(fehler, done=True)
        nr = self.umgebung.agent_starte(self.text, self.von, self.weg, [Etappe("schuetzen", ziel=ziel)])
        status = self._warten(nr, timeout, endlos=True)
        return self._ergebnis(status, 0, status.get("status") == "fertig")
