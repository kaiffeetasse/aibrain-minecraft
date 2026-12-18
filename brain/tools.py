"""Deterministic tools for the agent layer: strict argument validation and compact results.

Every tool returns JSON with at least {ok, done, delta, reason}. Write tools create existing Etappe/order
entries and wait for the worker/body to measure the result; no tool exposes raw Minecraft or server commands.
"""
from __future__ import annotations

import math
import threading

from understand import HOECHSTENS, Etappe, bestand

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
}


def schemas() -> list[dict]:
    return [SCHEMAS[name] for name in ("get_state", "list_capabilities", "list_places", "stop", "get_item", "come_here")]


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
        """OpenAI-compatible schema list; for the first slice all tools are small and relevant."""
        return [schema for schema in schemas() if schema["function"]["name"] in
                ("get_state", "list_capabilities", "list_places", "stop", "get_item", "come_here")]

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

    def _warten(self, nr: int, timeout: float | None) -> dict:
        return self.umgebung.agent_warte(nr, timeout if timeout is not None else self.timeout, self.abbruch)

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
