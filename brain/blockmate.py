#!/usr/bin/env python3
"""Das Gehirn: hoert im Chat und im Browser zu, arbeitet Auftraege ab, zeigt alles auf einer Seite.

Braucht einen laufenden Koerper mit BODY_API_PORT und BODY_API_TOKEN. Beides zusammen startet scripts/mitspielen.py.

  BLOCKMATE_CHEFS        Spieler, die Auftraege geben duerfen, mit Komma getrennt
  BLOCKMATE_WEB          Adresse der Oberflaeche, sonst 127.0.0.1:8421
  BLOCKMATE_WEB_TOKEN    Pflicht, sobald die Adresse nicht 127.0.0.1 ist
  BLOCKMATE_BUCH         Datei fuer das Auftragsbuch, sonst ~/.local/share/blockmate/buch.json
  BLOCKMATE_MODELL       "aus": nur Regeln, nie ein Modell fragen
"""
from __future__ import annotations

import os
import sys
import threading
import time
import traceback
from pathlib import Path

from arbeiter import Arbeiter
from auftragsbuch import Auftragsbuch
from koerper import Koerper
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
    arbeiter = Arbeiter(Koerper(int(umgebung["BODY_API_PORT"]), umgebung["BODY_API_TOKEN"]), buch, chefs, planer)
    adresse, port = umgebung.get("BLOCKMATE_WEB", "127.0.0.1:8421").rsplit(":", 1)
    try:
        seite = Oberflaeche(arbeiter, adresse, int(port), umgebung.get("BLOCKMATE_WEB_TOKEN", ""))
    except (OSError, ValueError) as fehler:
        print(f"Die Oberfläche startet nicht auf {adresse}:{port}: {fehler}", file=sys.stderr)
        return 2
    threading.Thread(target=seite.serve_forever, daemon=True).start()
    print(f"Blockmate: http://{adresse}:{port}  Aufträge von: {', '.join(chefs)}  "
          f"Modell: {'ja' if planer else 'nein'}", flush=True)
    while True:
        try:
            arbeiter.schritt()
        except Exception:  # ein Fehler in einem Auftrag darf "stopp" nicht taub machen
            traceback.print_exc()
        time.sleep(0.5)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(0)
