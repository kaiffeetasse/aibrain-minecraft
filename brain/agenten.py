"""Die Agenten: je einer auf einem Server, mit Name, Rolle und den Spielern, die ihm Auftraege geben duerfen.

Schritt 1: Beliebig viele sind angelegt, einer spielt. Jeder hat sein eigenes Auftragsbuch, also eigene Auftraege,
Orte und Truhen. Die Liste steht in einer Datei und uebersteht einen Neustart.
"""
from __future__ import annotations

import copy
import json
import os
import re
import secrets
import threading
import time
from pathlib import Path

from spiel import Geht_nicht, pruefe

ROLLEN = ("Alleskönner", "Holzfäller", "Bauer", "Baumeister", "Wache", "Angler", "Alchemist")
NAME = re.compile(r"[A-Za-z0-9_]{3,16}")


class Belegt(Geht_nicht):
    """Ein anderer Agent spielt gerade. Die Oberflaeche fragt, ob er aufhoeren soll."""


def _chefs(roh) -> list[str]:
    namen = roh.split(",") if isinstance(roh, str) else roh if isinstance(roh, list) else []
    namen = [n.strip() for n in namen if isinstance(n, str) and n.strip()]
    if not namen or not all(NAME.fullmatch(n) for n in namen):
        raise Geht_nicht("Wer darf ihm Aufträge geben? Spielernamen mit Komma getrennt, je 3 bis 16 Zeichen.")
    return list(dict.fromkeys(namen))


class Agenten:
    def __init__(self, datei: Path, vorschlag: dict | None = None, altes_buch: Path | None = None) -> None:
        self.datei, self.lock = datei, threading.RLock()
        self.vorschlag = {"name": "Blockmate", "server": "", "rolle": ROLLEN[0], "chefs": [], **(vorschlag or {})}
        self.agenten: list[dict] = []
        self.aktiv: str | None = None  # der zuletzt gestartete, der als Einziger spielen darf
        self._zuletzt: dict | None = None
        try:
            inhalt = json.loads(datei.read_text(encoding="utf-8"))
            self.agenten, self.aktiv, self._zuletzt = list(inhalt["agenten"]), inhalt.get("aktiv"), inhalt.get("zuletzt")
        except FileNotFoundError:
            if altes_buch is not None and self.vorschlag["chefs"]:  # bisher lief genau ein Bot, ohne Liste
                try:
                    agent = self.neu(self.vorschlag, altes_buch)
                    self.aktiv = agent["id"]
                    self._sichern()
                except Geht_nicht:
                    pass
        except (OSError, ValueError, KeyError, TypeError):
            os.replace(datei, datei.with_suffix(".kaputt"))

    def _sichern(self) -> None:
        self.datei.parent.mkdir(parents=True, exist_ok=True)
        neu = self.datei.with_suffix(".neu")
        neu.write_text(json.dumps({"agenten": self.agenten, "aktiv": self.aktiv, "zuletzt": self._zuletzt},
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(neu, self.datei)

    def _pruefe(self, daten, ausser: str | None = None) -> dict:
        if not isinstance(daten, dict):
            raise Geht_nicht("Name, Server und Chefs fehlen.")
        name = daten.get("name")
        if not isinstance(name, str) or not NAME.fullmatch(name.strip()):
            raise Geht_nicht("Der Name braucht 3 bis 16 Buchstaben, Ziffern oder _.")
        server, rolle = pruefe(daten.get("server")), daten.get("rolle") or ROLLEN[0]
        if rolle not in ROLLEN:
            raise Geht_nicht("Diese Rolle gibt es nicht.")
        name = name.strip()
        if any(a["name"].lower() == name.lower() and a["server"] == server and a["id"] != ausser for a in self.agenten):
            raise Geht_nicht(f"Auf {server} gibt es schon einen Agenten namens {name}.")
        return {"name": name, "server": server, "rolle": rolle, "chefs": _chefs(daten.get("chefs"))}

    def neu(self, daten, buch: Path | None = None) -> dict:
        with self.lock:
            werte = self._pruefe(daten)
            nummer = secrets.token_hex(4)
            agent = {"id": nummer, **werte, "angelegt": round(time.time()),
                     "buch": str(buch or self.datei.parent / "agenten" / f"{nummer}.json")}
            self.agenten.append(agent)
            self._zuletzt = dict(werte)
            self._sichern()
            return copy.deepcopy(agent)

    def aendern(self, nummer: str, daten) -> dict:
        with self.lock:
            agent = self._finde(nummer)
            agent.update(self._pruefe(daten, nummer))
            self._sichern()
            return copy.deepcopy(agent)

    def loeschen(self, nummer: str) -> None:
        with self.lock:
            agent = self._finde(nummer)
            self.agenten.remove(agent)
            if self.aktiv == nummer:
                self.aktiv = None
            Path(agent["buch"]).unlink(missing_ok=True)
            self._sichern()

    def setze_aktiv(self, nummer: str) -> None:
        with self.lock:
            agent = self._finde(nummer)
            self.aktiv, self._zuletzt = nummer, {k: agent[k] for k in ("name", "server", "rolle", "chefs")}
            self._sichern()

    def _finde(self, nummer) -> dict:
        agent = next((a for a in self.agenten if a["id"] == nummer), None)
        if agent is None:
            raise Geht_nicht("Diesen Agenten gibt es nicht mehr.")
        return agent

    def finde(self, nummer) -> dict:
        with self.lock:
            return copy.deepcopy(self._finde(nummer))

    def liste(self) -> list[dict]:
        with self.lock:
            return copy.deepcopy(self.agenten)

    def zuletzt(self) -> dict:
        """Fuer das Formular "Neuer Agent": was zuletzt benutzt wurde, mit einem Namen, den es dort noch nicht gibt."""
        with self.lock:
            werte = copy.deepcopy(self._zuletzt or {k: self.vorschlag[k] for k in ("name", "server", "rolle", "chefs")})
            basis, nummer = werte["name"], 1
            while any(a["name"].lower() == werte["name"].lower() and a["server"] == werte["server"] for a in self.agenten):
                nummer += 1
                werte["name"] = basis[:16 - len(str(nummer))] + str(nummer)
            return werte
