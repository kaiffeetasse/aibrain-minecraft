"""Visible task checklist: model-written labels, deterministic measured statuses."""
from __future__ import annotations

import re

MAX_TODOS = 6
MIN_TODOS = 2
MAX_TEXT = 80


def _text(wert) -> str:
    if not isinstance(wert, str):
        return ""
    text = re.sub(r"[\x00-\x1f\x7f]+", " ", " ".join(wert.split())).strip()
    return text[:MAX_TEXT]


def bereinigen(roh, anzahl_etappen: int = 0) -> list[dict]:
    """Validate model-supplied todo labels. Returns [] when fewer than 2 usable todos remain."""
    if not isinstance(roh, list):
        return []
    todos: list[dict] = []
    gesehen: set[str] = set()
    for eintrag in roh:
        if isinstance(eintrag, str):
            text, etappe = _text(eintrag), None
        elif isinstance(eintrag, dict):
            text = _text(eintrag.get("text"))
            etappe = eintrag.get("etappe")
            if etappe is not None and (type(etappe) is not int or not 0 <= etappe < anzahl_etappen):
                continue  # an invalid stage link drops that todo; never guess
        else:
            continue
        if not text or text.lower() in gesehen:
            continue
        gesehen.add(text.lower())
        todo = {"text": text, "status": "offen"}
        if etappe is not None:
            todo["etappe"] = etappe
        todos.append(todo)
        if len(todos) >= MAX_TODOS:
            break
    return todos if len(todos) >= MIN_TODOS else []


def sync(auftrag: dict) -> None:
    """Derive todo statuses only from the measured order and etappe statuses."""
    todos = auftrag.get("todos")
    if not isinstance(todos, list) or not todos:
        return
    etappen = auftrag.get("etappen") or []
    status = auftrag.get("status")
    laufend_je_etappe: set[int] = set()
    verarbeitet: set[int] = set()
    for index, todo in enumerate(todos):
        if not isinstance(todo, dict):
            continue
        ziel = todo.get("etappe")
        if type(ziel) is int and 0 <= ziel < len(etappen):
            verarbeitet.add(index)
            etappe_status = etappen[ziel].get("status")
            if etappe_status == "fertig":
                todo["status"] = "fertig"
            elif etappe_status == "gescheitert":
                todo["status"] = "gescheitert"
            elif status in ("gescheitert", "abgebrochen"):
                todo["status"] = "gescheitert"
            elif etappe_status == "laeuft":
                if ziel not in laufend_je_etappe:
                    todo["status"] = "laeuft"
                    laufend_je_etappe.add(ziel)
                else:
                    todo["status"] = "offen"
            else:
                todo["status"] = "offen"
    # Todos without a valid stage link follow the measured order status as a whole.
    laeuft = any(todo.get("status") == "laeuft" for todo in todos if isinstance(todo, dict))
    for index, todo in enumerate(todos):
        if index in verarbeitet or not isinstance(todo, dict):
            continue
        if status == "fertig":
            todo["status"] = "fertig"
        elif status in ("gescheitert", "abgebrochen"):
            todo["status"] = "gescheitert"
        elif status == "laeuft":
            if not laeuft:
                todo["status"] = "laeuft"
                laeuft = True
            else:
                todo["status"] = "offen"
        else:
            todo["status"] = "offen"
    # Order-level terminal status always closes every remaining checkbox truthfully.
    if status == "fertig":
        for todo in todos:
            if isinstance(todo, dict):
                todo["status"] = "fertig"
    elif status in ("gescheitert", "abgebrochen"):
        for todo in todos:
            if isinstance(todo, dict) and todo.get("status") != "fertig":
                todo["status"] = "gescheitert"


def stufen(etappen: list[dict]) -> list[dict]:
    """Compact stage descriptions for the label-only LLM call: no player names, no target fields."""
    out: list[dict] = []
    for index, etappe in enumerate(etappen):
        if not isinstance(etappe, dict):
            continue
        info: dict = {"index": index, "art": etappe.get("art", "")}
        for schluessel in ("was", "anzahl", "holz", "titel"):
            wert = etappe.get(schluessel)
            if wert not in (None, "", 0):
                info[schluessel] = wert
        out.append(info)
    return out
