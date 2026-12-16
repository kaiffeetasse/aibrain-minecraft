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
import json
import os
import re
import secrets
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "body/lab"))
import world  # noqa: E402

ORDNER = REPO / "body/run/mitspielen"


def client(start: list[str], server: str, konto: dict) -> list[str]:
    """Der Startbefehl aus dem Labor, aber mit eigenem Server und Namen und ohne Laborbefehle."""
    befehl = [teil for teil in start if teil != "-Dbody.lab=true"]
    befehl[befehl.index("--username") + 1] = konto["name"]
    befehl[befehl.index("--quickPlayMultiplayer") + 1] = server
    if konto.get("access_token"):
        befehl += ["--accessToken", konto["access_token"], "--uuid", konto["uuid"]]
    return befehl


def freier_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--server", required=True, help="Adresse, auch mit :Port")
    parser.add_argument("--chef", required=True, action="append", help="Spieler, der Aufträge geben darf (mehrfach möglich)")
    parser.add_argument("--name", default="Blockmate", help="Name des Bots ohne Konto")
    parser.add_argument("--konto", type=Path, help="Konto-Datei für Server mit Anmeldung")
    parser.add_argument("--web", default="127.0.0.1:8421", help="Adresse der Oberfläche")
    args = parser.parse_args()
    if not re.fullmatch(r"\w{3,16}", args.name):
        parser.error("--name: 3 bis 16 Buchstaben, Ziffern oder _")
    start = world.BODY / "build/lab.json"
    if not start.exists():
        parser.error("Erst bauen: cd body && ./gradlew labCommands")
    konto = {"name": args.name}
    if args.konto:
        import mc_token
        try:
            konto = mc_token.ensure_account(args.konto)
        except mc_token.TokenError as fehler:
            print(f"Anmeldung klappt nicht: {fehler}", file=sys.stderr)
            return 3

    ORDNER.mkdir(parents=True, exist_ok=True)
    if not (ORDNER / "options.txt").exists():
        (ORDNER / "options.txt").write_text(world.OPTIONS)
    umgebung = {**os.environ, "BODY_API_PORT": str(freier_port()), "BODY_API_TOKEN": secrets.token_hex(16),
                "BLOCKMATE_CHEFS": ",".join(args.chef), "BLOCKMATE_WEB": args.web, "PYTHONUNBUFFERED": "1"}
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    laufend: list[subprocess.Popen] = []
    log = ORDNER / "minecraft.log"
    try:
        with log.open("w") as out:
            befehl = world.headless(client(json.loads(start.read_text())["client"]["command"], args.server, konto))
            for teil, ausgabe in (([sys.executable, str(REPO / "brain/blockmate.py")], None), (befehl, out)):
                laufend.append(subprocess.Popen(teil, cwd=ORDNER, env=umgebung, stdin=subprocess.DEVNULL, stdout=ausgabe,
                                                stderr=subprocess.STDOUT if ausgabe else None, start_new_session=True))
        print(f"Minecraft startet als {konto['name']}, das dauert etwa eine Minute. Protokoll: {log}", flush=True)
        while all(prozess.poll() is None for prozess in laufend):
            time.sleep(1)
        wer = "Das Gehirn" if laufend[0].poll() is not None else "Minecraft"
        print(f"{wer} hat sich beendet. Protokoll: {log}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 0
    finally:
        for prozess in reversed(laufend):
            for zeichen in (signal.SIGTERM, signal.SIGKILL):
                if prozess.poll() is None:
                    try:
                        os.killpg(prozess.pid, zeichen)
                        prozess.wait(15)
                    except (ProcessLookupError, subprocess.TimeoutExpired):
                        pass


if __name__ == "__main__":
    raise SystemExit(main())
