"""Arbeitet das Auftragsbuch ab: hoert zu, gibt dem Koerper Befehle und misst, ob etwas passiert ist.

schritt() laeuft einmal je Sekunde. Haken setzt nur die Messung aus /zustand, nie eine Meldung des Koerpers.
"""
from __future__ import annotations

import math
import queue
import re
import threading
import time
from collections import deque
from typing import Callable

from auftragsbuch import Auftragsbuch
from koerper import Abgelehnt, KoerperWeg
from verstehen import KANN, Etappe, verstehe, wort

RUNDEN = 3             # so oft darf eine Etappe ohne messbare Aenderung neu starten
STILL = 180            # Sekunden ohne Bewegung und ohne neues Inventar. Ein Ofen braucht 10 je Barren
OHNE_ZUWACHS = 900     # Sekunden ohne neues Inventar, auch wenn er herumlaeuft
OHNE_ZIEL = 3600       # Sekunden, in denen das Gesuchte nicht mehr wird, egal was sonst passiert
ENDLOS = ("folgen",)


class Arbeiter:
    def __init__(self, koerper, buch: Auftragsbuch, chefs: list[str], planer: Callable | None = None,
                 uhr: Callable[[], float] = time.monotonic) -> None:
        self.koerper, self.buch, self.chefs, self.planer, self.uhr = koerper, buch, chefs, planer, uhr
        self.lock = threading.RLock()
        self.zustand: dict | None = None
        self.katalog: dict[str, list[str]] = {}
        self.protokoll: deque[dict] = deque(maxlen=200)
        self.geplant: queue.Queue = queue.Queue()
        self.start, self.seit = None, 0
        self.offen: dict[str, str] = {}      # Spieler -> Satz mit Luecke, nach einer Rueckfrage
        self.abgewiesen: set[str] = set()
        self._ruhe()

    # ---------------------------------------------------------------- Takt

    def schritt(self) -> None:
        with self.lock:
            try:
                self.zustand = self.koerper.zustand()
                if not self.katalog:
                    self.katalog = self.koerper.gegenstaende()
                self._zuhoeren()
                self._geplantes()
                if self.zustand["imSpiel"]:
                    self._arbeiten()
                else:
                    self._ruhe()
            except KoerperWeg:
                self.zustand = None
                self._ruhe()

    def _ruhe(self) -> None:
        """Ab jetzt neu messen, wie lange sich nichts tut."""
        self.bild = self._bild()
        self.bewegt = self.zuwachs = self.naeher = self.uhr()

    def _bild(self) -> tuple | None:
        if not self.zustand or not self.zustand["imSpiel"]:
            return None
        return (self.zustand["inventar"], [round(zahl / 3) for zahl in self.zustand["pos"]], self.zustand["dimension"])

    # ---------------------------------------------------------------- Reden

    def _zuhoeren(self) -> None:
        post = self.koerper.ereignisse(self.seit)
        if self.start is None:  # was vor dem Start gesagt wurde, ist kein Auftrag mehr
            self.start, self.seit = post["start"], post["naechstes"]
            return
        if post["start"] != self.start:  # Minecraft neu gestartet, die Zaehlung beginnt von vorn
            self.start, self.seit = post["start"], 0
            post = self.koerper.ereignisse(0)
        self.seit = post["naechstes"]
        for zeile in post["ereignisse"]:
            text = zeile["text"]
            if not zeile["fluestern"]:
                name = re.escape(self.zustand["name"])
                angesprochen = re.match(rf"\s*@?{name}\b[\s,:!]*", text, re.IGNORECASE)
                if not angesprochen:
                    continue
                text = text[angesprochen.end():]
            self._hoere(text, zeile["von"], "chat")

    def hoere(self, text: str, weg: str = "web") -> None:
        """Aus dem Web spricht der erste freigegebene Spieler."""
        with self.lock:
            self._hoere(text, self.chefs[0] if self.chefs else "Web", weg)

    def _hoere(self, text: str, von: str, weg: str) -> None:
        text = text.strip()[:300]
        self._notiz(von, text)
        if weg == "chat" and von.lower() not in (chef.lower() for chef in self.chefs):
            if von not in self.abgewiesen:
                self.abgewiesen.add(von)
                self._sag("Aufträge nehme ich nur von freigegebenen Spielern an.", von, weg)
            return
        luecke = self.offen.pop(von, "")
        # Wen er sieht, zuletzt: dort steht der Name so, wie der Koerper ihn braucht.
        bekannte = [*self.chefs, *((self.zustand or {}).get("spieler") or {})]
        verstanden = verstehe(text, von, self.katalog, bekannte)
        if luecke and verstanden.art == "unklar":
            ergaenzt = verstehe(luecke.format(text.strip(" .!")), von, self.katalog)
            verstanden = ergaenzt if ergaenzt.art != "unklar" else verstanden
        if verstanden.art == "stopp":
            self._stopp(von, weg)
        elif verstanden.art == "status":
            self._sag(self.bericht(), von, weg)
        elif verstanden.art == "frage":
            self.offen[von] = verstanden.offen
            self._sag(verstanden.antwort, von, weg)
        elif self.zustand is None or not self.katalog:
            self._sag("Ich bin auf keinem Server. Im Browser geht das mit „Beitreten“.", von, weg)
        elif verstanden.art == "auftrag":
            auftrag = self.buch.neu(text, von, weg, verstanden.etappen)
            self._sag("Mache ich: " + self._plan(auftrag), von, weg)
        elif self.planer and len(text) > 3 and not text.isdigit():
            auftrag = self.buch.neu(text, von, weg, None)
            self.planer(text, self.katalog, self.zustand or {},
                        lambda etappen, antwort, nr=auftrag["nr"]: self.geplant.put((nr, etappen, antwort)))
        else:
            self._sag("Das verstehe ich nicht. " + verstanden.antwort, von, weg)

    def stopp(self) -> None:
        with self.lock:
            self._stopp("Web", "web")

    def verlassen(self) -> None:
        """Offenes gilt nur fuer diesen Server."""
        with self.lock:
            self.buch.abbrechen("Server verlassen")
            self.zustand = None

    def _stopp(self, von: str, weg: str) -> None:
        anzahl = self.buch.abbrechen(f"Stopp von {von}")
        try:
            self.koerper.stopp()
        except KoerperWeg:
            pass  # _arbeiten haelt ihn an, sobald er wieder da ist
        self._sag("Gestoppt." if anzahl else "Ich mache gerade nichts.", von, weg)

    def _geplantes(self) -> None:
        while not self.geplant.empty():
            nr, etappen, antwort = self.geplant.get()
            auftrag = next((a for a in self.buch.auftraege if a["nr"] == nr and a["status"] == "plant"), None)
            if auftrag is None:  # inzwischen gestoppt
                continue
            for etappe in etappen:  # ans Modell gehen keine Spielernamen, es schreibt "Spieler"
                if etappe.art in ("bringen", "kommen", "folgen"):
                    etappe.ziel = auftrag["von"]
            if etappen:
                self.buch.planen(auftrag, etappen)
                self._sag("Mache ich: " + self._plan(auftrag), auftrag["von"], auftrag["weg"])
                self.buch.sichern()
            else:
                self._ende(auftrag, "gescheitert", antwort or "Das verstehe ich nicht. " + KANN)

    def _sag(self, text: str, an: str, weg: str) -> None:
        text = re.sub(r"[\x00-\x1f\x7f§]+", " ", text).strip()
        if len(text) > 200:
            text = text[:197] + "..."
        self._notiz("Blockmate", text)
        if weg == "chat":
            try:
                self.koerper.chat(text, an)
            except (KoerperWeg, Abgelehnt):
                pass  # steht im Protokoll

    def _notiz(self, von: str, text: str) -> None:
        self.protokoll.append({"zeit": round(time.time()), "von": von, "text": text})

    @staticmethod
    def _plan(auftrag: dict) -> str:
        return ", dann ".join(etappe["text"] for etappe in auftrag["etappen"]) + "."

    def bericht(self) -> str:
        if not self.zustand or not self.zustand["imSpiel"]:
            return "Ich bin gerade nicht im Spiel."
        ort = " ".join(str(round(zahl)) for zahl in self.zustand["pos"])
        auftrag = self.buch.aktuell()
        if auftrag is None:
            return f"Ich mache gerade nichts und stehe bei {ort}."
        etappe = next((e for e in auftrag["etappen"] if e["status"] != "fertig"), auftrag["etappen"][-1])
        stand = f" ({etappe['ist']} von {etappe['anzahl']})" if etappe["art"] in ("holen", "bringen") and etappe["ist"] else ""
        return f"{etappe['text']}{stand}. Ich bin bei {ort}."

    def stand(self) -> dict:
        """Alles fuer die Oberflaeche."""
        with self.lock:
            return {"koerper": self.zustand is not None, "zustand": self.zustand, "auftraege": self.buch.liste(),
                    "protokoll": list(self.protokoll), "chefs": self.chefs, "modell": self.planer is not None}

    # ---------------------------------------------------------------- Arbeiten

    def _arbeiten(self) -> None:
        auftrag = self.buch.aktuell()
        if auftrag is None:
            if self.zustand["auftrag"]["status"] == "laeuft":  # gestoppt, waehrend der Koerper weg war
                self.koerper.stopp()
            return
        auftrag["status"] = "laeuft"
        etappe = next((e for e in auftrag["etappen"] if e["status"] != "fertig"), None)
        if etappe is None:
            self._ende(auftrag, "fertig")
            return
        if etappe["art"] in ENDLOS and etappe["befehl"] and self.buch.wartet_jemand():
            etappe["status"] = "fertig"
            self._ende(auftrag, "fertig")
            return
        try:
            self._etappe(auftrag, etappe)
        except Abgelehnt as fehler:
            self._ende(auftrag, "gescheitert", str(fehler))

    def _etappe(self, auftrag: dict, etappe: dict) -> None:
        if etappe["art"] == "kommen" and etappe["ziel"] not in self.zustand["spieler"]:
            grund = ("Ich sehe dich nicht. Sag mir, wo du bist" if etappe["ziel"] == auftrag["von"] else
                     f"Ich sehe {etappe['ziel']} nicht. Sag mir, wo das ist")
            self._ende(auftrag, "gescheitert", grund + ", etwa „geh zu 100 64 -20“.")
            return
        if etappe["basis"] is None:
            etappe["basis"] = 0 if etappe["vorhanden"] else self._bestand(etappe)
            etappe["status"] = "laeuft"
            self._ruhe()
        vorher, (etappe["ist"], geschafft) = etappe["ist"], self._messen(etappe)
        if geschafft:
            etappe["status"] = "fertig"
            if self.zustand["auftrag"]["status"] == "laeuft":
                self.koerper.stopp()
            if all(e["status"] == "fertig" for e in auftrag["etappen"]):
                self._ende(auftrag, "fertig")
            self.buch.sichern()
            return
        if vorher is not None and etappe["ist"] is not None and etappe["ist"] > vorher:
            etappe["runden"] = 0
            self.naeher = self.uhr()
        koerper = self.zustand["auftrag"]
        if koerper["id"] != etappe["befehl"] or etappe["befehl"] is None:  # neu, oder Minecraft wurde neu gestartet
            self._befehl(auftrag, etappe)
        elif koerper["status"] == "fehler":
            self._ende(auftrag, "gescheitert", koerper["grund"] or "Der Körper meldet einen Fehler")
        elif koerper["status"] != "laeuft":
            if etappe["art"] in ENDLOS:
                self._ende(auftrag, "gescheitert", f"Ich habe {etappe['ziel']} verloren.")
            elif etappe["art"] == "kommen" and math.dist(etappe["zu"], self.zustand["spieler"][etappe["ziel"]]) > 5:
                self._befehl(auftrag, etappe)  # der Spieler ist weitergelaufen, das ist kein Fehlversuch
            else:
                self._neue_runde(auftrag, etappe)
        elif etappe["art"] not in ENDLOS and self._steht_still():
            self.koerper.stopp()
            self._neue_runde(auftrag, etappe)

    def _neue_runde(self, auftrag: dict, etappe: dict) -> None:
        etappe["runden"] += 1
        if etappe["runden"] >= RUNDEN:
            woran = self.zustand.get("kette") or []
            self._ende(auftrag, "gescheitert", f"{etappe['text']}: {RUNDEN} Versuche ohne messbaren Fortschritt."
                       + (f" Zuletzt: {woran[-1][:80]}" if woran else ""))
        else:
            self._befehl(auftrag, etappe)

    def _steht_still(self) -> bool:
        jetzt = self.uhr()
        bild = self._bild()
        if self.bild is None or bild[0] != self.bild[0]:
            self.zuwachs = self.bewegt = jetzt
        elif bild != self.bild:
            self.bewegt = jetzt
        self.bild = bild
        return (jetzt - self.bewegt > STILL or jetzt - self.zuwachs > OHNE_ZUWACHS or jetzt - self.naeher > OHNE_ZIEL)

    def _bestand(self, etappe: dict) -> float:
        if etappe["art"] == "essen":
            return self.zustand["essen"]
        return sum(self.zustand["inventar"].get(name, 0) for name in self.katalog.get(etappe["was"], []))

    def _messen(self, etappe: dict) -> tuple[float | None, bool]:
        """(wie viel schon, geschafft?)"""
        art, pos = etappe["art"], self.zustand["pos"]
        if art in ("holen", "essen"):
            ist = max(0, self._bestand(etappe) - etappe["basis"])
            return ist, ist >= etappe["anzahl"]
        if art == "bringen":
            ist = max(0, etappe["basis"] - self._bestand(etappe))
            return ist, ist >= etappe["anzahl"]
        if art == "kommen":
            return None, math.dist(pos, self.zustand["spieler"][etappe["ziel"]]) <= 5
        if art == "gehen":
            ziel = etappe["ziel"]
            hier = pos if len(ziel) == 3 else (pos[0], pos[2])
            return None, math.dist(hier, ziel) <= 3
        return None, False

    def _befehl(self, auftrag: dict, etappe: dict) -> None:
        art, was, rest = etappe["art"], etappe["was"], etappe["anzahl"] - (etappe["ist"] or 0)
        if art == "kommen":
            etappe["zu"] = self.zustand["spieler"][etappe["ziel"]]
            ziel = " ".join(str(math.floor(zahl)) for zahl in etappe["zu"])
        befehl = {"holen": lambda: f"get {was} {etappe['basis'] + etappe['anzahl']}",
                  "bringen": lambda: f"give {etappe['ziel']} {was} {rest}",
                  "gehen": lambda: "goto " + " ".join(map(str, etappe["ziel"])),
                  "kommen": lambda: f"goto {ziel}",
                  "folgen": lambda: f"follow {etappe['ziel']}",
                  "essen": lambda: f"food {etappe['basis'] + etappe['anzahl']}"}[art]()
        # Die Zeit macht die Nummer eindeutig, auch nach einem Neustart des Gehirns.
        etappe["befehl"] = f"{auftrag['nr']}-{auftrag['etappen'].index(etappe)}-{time.time_ns() // 1000}"
        self.koerper.auftrag(etappe["befehl"], befehl)
        self._ruhe()
        self.buch.sichern()

    def _ende(self, auftrag: dict, status: str, grund: str | None = None) -> None:
        auftrag.update(status=status, grund=grund)
        for etappe in auftrag["etappen"]:
            if status == "gescheitert" and etappe["status"] == "laeuft":
                etappe["status"] = "gescheitert"
        self.buch.sichern()
        text = f"Fertig: {auftrag['text']}" if status == "fertig" else f"Nicht geschafft: {grund}"
        self._sag(text, auftrag["von"], auftrag["weg"])


__all__ = ["Arbeiter", "Etappe", "STILL", "OHNE_ZUWACHS", "wort"]
