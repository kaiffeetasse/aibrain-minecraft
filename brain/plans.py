"""Versionierter Cache fuer erfolgreiche Planner-Ergebnisse: normalisierter Satz -> Etappen oder Antwort.

Ein Treffer kostet 0 Tokens. Jeder Eintrag wird beim Laden mit denselben Pruefungen wie ein Modellplan geprueft;
kaputte, veraltete oder nicht mehr erfuellbare Eintraege werden verworfen und neu geplant.
Der Schluessel enthaelt Version, Prompt und Schema, damit Aenderungen den ganzen Cache ungueltig machen.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from dataclasses import fields
from pathlib import Path

import planner
import todos as todo_labels
from telemetry import cache_ordner
from understand import HOECHSTENS, SETS, WELT, Etappe

SCHEMA = 1
MAX_EINTRAEGE = 500


def normalisieren(satz: str) -> str:
    return " ".join(str(satz).lower().split()).strip(" \t\r\n.,!?;:\"'„“")


def version() -> str:
    """Aendert sich mit Prompt, Schema, Mengengrenze oder Sets, nicht mit dem Modell."""
    teile = [f"schema={SCHEMA}", planner.AUFTRAG, planner.TODOS_AUFTRAG, str(HOECHSTENS),
             json.dumps(sorted(SETS.items()), ensure_ascii=False),
             ",".join(feld.name for feld in fields(Etappe))]
    return hashlib.sha256("\n".join(teile).encode()).hexdigest()[:20]


def _gueltig(etappen: list[Etappe], antwort: str) -> bool:
    if etappen:
        return True
    if antwort in ("", planner.NICHT_VERSTANDEN, planner.KEIN_MODELL):
        return False
    return not antwort.startswith("I cannot get that:") and "I am missing the model" not in antwort


def _roh_etappe(etappe: Etappe) -> dict | None:
    """Nur die Felder, die der Planner auch vom Modell bekommt; nie Spielernamen."""
    if etappe.art in ("holen", "bringen"):
        return {"art": etappe.art, "was": etappe.was, "anzahl": etappe.anzahl}
    if etappe.art in ("kommen", "folgen"):
        return {"art": etappe.art}
    if etappe.art == "gehen":
        if etappe.ziel:
            return {"art": "gehen", "ziel": list(etappe.ziel)}
        dimension = next((wort for wort, name in WELT.items() if name == etappe.dim), "")
        return {"art": "gehen", "dimension": dimension} if dimension else None
    return None


def _lesen(roh: object, katalog: dict, inventar: dict | None) -> tuple[list[Etappe], str] | None:
    """Validiert einen Cache-Eintrag mit denselben Regeln wie einen Modellplan; None wenn ungueltig."""
    if not isinstance(roh, dict):
        return None
    teile, antwort = roh.get("etappen", []), roh.get("antwort", "")
    if not isinstance(teile, list) or len(teile) > 64 or not isinstance(antwort, str):
        return None
    if not teile:
        return ([], antwort) if _gueltig([], antwort) else None
    try:
        etappen = [planner._etappe(teil, katalog) for teil in teile if isinstance(teil, dict)]
        if len(etappen) != len(teile):
            return None
        planner._pruefe_bringen(etappen, katalog, inventar or {})
    except (planner.Unbekannt, ValueError, KeyError, TypeError, AttributeError):
        return None
    return etappen, ("" if etappen else antwort)


class Plans:
    def __init__(self, pfad: Path | str | None = None) -> None:
        self.pfad = Path(pfad) if pfad is not None else cache_ordner() / "plans.json"
        self.lock = threading.RLock()

    def _laden(self) -> dict:
        try:
            inhalt = json.loads(self.pfad.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            return {"version": version(), "plans": {}}
        if not isinstance(inhalt, dict) or inhalt.get("version") != version() \
                or not isinstance(inhalt.get("plans"), dict):
            return {"version": version(), "plans": {}}
        return inhalt

    def _sichern(self, inhalt: dict) -> None:
        try:
            self.pfad.parent.mkdir(parents=True, exist_ok=True)
            neu = self.pfad.with_suffix(self.pfad.suffix + ".neu")
            neu.write_text(json.dumps(inhalt, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(neu, self.pfad)
        except OSError:
            pass  # ein kaputter Cache darf das Spiel nie anhalten

    def holen(self, satz: str, katalog: dict, inventar: dict | None = None) -> tuple[list[Etappe], str] | None:
        """None bei Miss oder ungueltigem Eintrag; ungueltige Eintraege werden entfernt."""
        gelesen = self.holen_mit_todos(satz, katalog, inventar)
        return None if gelesen is None else (gelesen[0], gelesen[1])

    def holen_mit_todos(self, satz: str, katalog: dict,
                        inventar: dict | None = None) -> tuple[list[Etappe], str, list[dict]] | None:
        schluessel = normalisieren(satz)
        if not schluessel:
            return None
        with self.lock:
            inhalt = self._laden()
            eintrag = inhalt["plans"].get(schluessel)
            if eintrag is None:
                return None
            gelesen = _lesen(eintrag, katalog, inventar) if isinstance(eintrag, dict) else None
            if gelesen is None:
                inhalt["plans"].pop(schluessel, None)
                self._sichern(inhalt)
                return None
            todos = todo_labels.bereinigen(eintrag.get("todos"), len(gelesen[0])) if isinstance(eintrag, dict) else []
            return gelesen[0], gelesen[1], todos

    def merken(self, satz: str, etappen: list[Etappe], antwort: str, katalog: dict,
               inventar: dict | None = None, todos: list[dict] | None = None) -> bool:
        """Nur gepruefte, erfolgreiche Ergebnisse speichern. False: nicht cachefaehig."""
        schluessel = normalisieren(satz)
        if not schluessel or not _gueltig(etappen, antwort):
            return False
        roh_etappen = []
        if etappen:
            for etappe in etappen:
                roh = _roh_etappe(etappe)
                if roh is None:
                    return False
                roh_etappen.append(roh)
        roh = {"etappen": roh_etappen, "antwort": "" if etappen else antwort}
        geprueft = _lesen(roh, katalog, inventar)
        if geprueft is None:
            return False
        sauber = todo_labels.bereinigen(todos or [], len(roh_etappen)) if roh_etappen else []
        eintrag = {"etappen": roh_etappen, "antwort": "" if geprueft[0] else geprueft[1],
                   "seit": round(time.time())}
        if sauber:
            eintrag["todos"] = [{k: v for k, v in todo.items() if k in ("text", "etappe")} for todo in sauber]
        with self.lock:
            inhalt = self._laden()
            inhalt["plans"][schluessel] = eintrag
            if len(inhalt["plans"]) > MAX_EINTRAEGE:
                for alt in list(inhalt["plans"])[:len(inhalt["plans"]) - MAX_EINTRAEGE]:
                    inhalt["plans"].pop(alt, None)
            self._sichern(inhalt)
        return True

    @staticmethod
    def _todos_schluessel(satz: str, stufen: list[dict]) -> str:
        signatur = hashlib.sha256(json.dumps(stufen, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]
        return f"todos|{normalisieren(satz)}|{signatur}"

    def todos_holen(self, satz: str, stufen: list[dict], anzahl_etappen: int) -> list[dict] | None:
        schluessel = self._todos_schluessel(satz, stufen)
        with self.lock:
            inhalt = self._laden()
            eintrag = inhalt["plans"].get(schluessel)
            if not isinstance(eintrag, dict):
                return None
            sauber = todo_labels.bereinigen(eintrag.get("todos"), anzahl_etappen)
            if not sauber:
                inhalt["plans"].pop(schluessel, None)
                self._sichern(inhalt)
                return None
            return sauber

    def todos_merken(self, satz: str, stufen: list[dict], todos: list[dict], anzahl_etappen: int) -> bool:
        sauber = todo_labels.bereinigen(todos, anzahl_etappen)
        if not sauber:
            return False
        schluessel = self._todos_schluessel(satz, stufen)
        eintrag = {"todos": [{k: v for k, v in todo.items() if k in ("text", "etappe")} for todo in sauber],
                   "seit": round(time.time())}
        with self.lock:
            inhalt = self._laden()
            inhalt["plans"][schluessel] = eintrag
            if len(inhalt["plans"]) > MAX_EINTRAEGE:
                for alt in list(inhalt["plans"])[:len(inhalt["plans"]) - MAX_EINTRAEGE]:
                    inhalt["plans"].pop(alt, None)
            self._sichern(inhalt)
        return True
