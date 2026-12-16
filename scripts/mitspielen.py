#!/usr/bin/env python3
"""Laedt Blockmate auf einen Server ein: startet Minecraft, das Gehirn und die Oberflaeche. Strg+C beendet alles.

  cd body && ./gradlew labCommands                                          # einmal, und nach jeder Aenderung am Mod
  python3 scripts/mitspielen.py --server 192.168.1.5 --chef Kai              # Server ohne Anmeldung (online-mode=false)
  python3 scripts/mitspielen.py --server mc.example --chef Kai --konto ~/.secrets/aibrain-account.json

Der Server braucht Minecraft 1.21.1, Mods braucht er nicht. Danach: http://127.0.0.1:8421, oder im Spiel
"/msg Blockmate hol mir 64 Holz". Die Konto-Datei schreibt scripts/ms_login.py. Im Haus-Netz sichtbar machen:
--web 0.0.0.0:8421 und BLOCKMATE_WEB_TOKEN setzen.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "brain"))
import blockmate  # noqa: E402
from spiel import client  # noqa: E402,F401  getestet in test_mitspielen.py

ORDNER = REPO / "body/run/mitspielen"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--server", required=True, help="Adresse, auch mit :Port")
    parser.add_argument("--chef", required=True, action="append", help="Spieler, der Aufträge geben darf (mehrfach möglich)")
    parser.add_argument("--name", default="Blockmate", help="Name des Bots ohne Konto")
    parser.add_argument("--konto", type=Path, help="Konto-Datei für Server mit Anmeldung")
    parser.add_argument("--web", default="127.0.0.1:8421", help="Adresse der Oberfläche")
    args = parser.parse_args()
    os.environ.update({"BLOCKMATE_BEITRETEN": args.server, "BLOCKMATE_CHEFS": ",".join(args.chef), "BLOCKMATE_WEB": args.web,
                       "BLOCKMATE_NAME": args.name, "BLOCKMATE_ORDNER": str(ORDNER)})
    if args.konto:
        os.environ["BLOCKMATE_KONTO"] = str(args.konto.expanduser())
    return blockmate.main()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(0)
