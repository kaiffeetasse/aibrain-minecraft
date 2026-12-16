#!/usr/bin/env python3
"""Das Gehirn: hoert im Chat und im Browser zu, arbeitet Auftraege ab, zeigt alles auf einer Seite.

Minecraft startet es selbst, sobald jemand auf "Beitreten" klickt. Laeuft der Koerper schon (wie im Labor), sagen
BODY_API_PORT und BODY_API_TOKEN, wo. Einfacher Start: scripts/mitspielen.py, Dauerbetrieb: deploy/blockmate.service

  BLOCKMATE_CHEFS        Spieler, die Auftraege geben duerfen, mit Komma getrennt
  BLOCKMATE_WEB          Adresse der Oberflaeche, sonst 127.0.0.1:8421
  BLOCKMATE_WEB_TOKEN    Pflicht, sobald die Adresse nicht 127.0.0.1 ist
  BLOCKMATE_NAME         Name des Bots auf Servern ohne Anmeldung, sonst Blockmate
  BLOCKMATE_KONTO        Konto-Datei fuer Server mit Anmeldung (scripts/ms_login.py)
  BLOCKMATE_SERVER       Vorschlag im Adressfeld
  BLOCKMATE_BEITRETEN    diesem Server gleich beim Start beitreten
  BLOCKMATE_ORDNER       Spielordner, sonst ~/.local/share/blockmate/spiel
  BLOCKMATE_BUCH         Datei fuer das Auftragsbuch, sonst ~/.local/share/blockmate/buch.json
  BLOCKMATE_MODELL       "aus": nur Regeln, nie ein Modell fragen
"""
from __future__ import annotations

import os
import re
import secrets
import signal
import sys
import threading
import time
import traceback
from pathlib import Path

from arbeiter import Arbeiter
from auftragsbuch import Auftragsbuch
from koerper import Koerper
from spiel import Geht_nicht, Spiel, freier_port
from web import Oberflaeche


def main() -> int:
    umgebung = os.environ
    chefs = [name.strip() for name in umgebung.get("BLOCKMATE_CHEFS", "").split(",") if name.strip()]
    if not chefs:
        print("BLOCKMATE_CHEFS fehlt: Wer darf Aufträge geben?", file=sys.stderr)
        return 2
    planer = None
    if umgebung.get("BLOCKMATE_MODELL") != "aus":
        import planer as modell
        planer = modell.fragen if modell.bereit() else None
    buch = Auftragsbuch(Path(umgebung.get("BLOCKMATE_BUCH") or Path.home() / ".local/share/blockmate/buch.json"))
    spiel = None
    if "BODY_API_PORT" in umgebung:
        port, token = int(umgebung["BODY_API_PORT"]), umgebung["BODY_API_TOKEN"]
    else:
        port, token = freier_port(), secrets.token_hex(16)
        name, konto = umgebung.get("BLOCKMATE_NAME") or "Blockmate", umgebung.get("BLOCKMATE_KONTO")
        if not re.fullmatch(r"[A-Za-z0-9_]{3,16}", name):
            print("BLOCKMATE_NAME: 3 bis 16 Buchstaben, Ziffern oder _", file=sys.stderr)
            return 2
        ordner = Path(umgebung.get("BLOCKMATE_ORDNER") or Path.home() / ".local/share/blockmate/spiel")
        spiel = Spiel(ordner, name, {"BODY_API_PORT": str(port), "BODY_API_TOKEN": token}, Path(konto) if konto else None,
                      umgebung.get("BLOCKMATE_SERVER", ""))
    arbeiter = Arbeiter(Koerper(port, token), buch, chefs, planer)
    adresse, web_port = umgebung.get("BLOCKMATE_WEB", "127.0.0.1:8421").rsplit(":", 1)
    try:
        seite = Oberflaeche(arbeiter, adresse, int(web_port), umgebung.get("BLOCKMATE_WEB_TOKEN", ""), spiel)
    except (OSError, ValueError) as fehler:
        print(f"Die Oberfläche startet nicht auf {adresse}:{web_port}: {fehler}", file=sys.stderr)
        return 2
    threading.Thread(target=seite.serve_forever, daemon=True).start()
    print(f"Blockmate: http://{adresse}:{web_port}  Aufträge von: {', '.join(chefs)}  "
          f"Modell: {'ja' if planer else 'nein'}", flush=True)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        if spiel and umgebung.get("BLOCKMATE_BEITRETEN"):
            spiel.verlassen()  # vergiss, wo er beim letzten Mal war
            spiel.beitreten(umgebung["BLOCKMATE_BEITRETEN"])
            print(f"Minecraft startet, das dauert etwa eine Minute. Protokoll: {spiel.log}", flush=True)
        while True:
            try:
                if spiel:
                    buch.server = spiel.server
                arbeiter.schritt()
                if spiel:
                    spiel.takt(bool(arbeiter.zustand and arbeiter.zustand["imSpiel"]))
            except Exception:  # ein Fehler in einem Auftrag darf "stopp" nicht taub machen
                traceback.print_exc()
            time.sleep(0.5)
    except Geht_nicht as fehler:
        print(fehler, file=sys.stderr)
        return 3
    finally:
        if spiel:
            spiel.beenden()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(0)
