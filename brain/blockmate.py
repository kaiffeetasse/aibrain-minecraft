#!/usr/bin/env python3
"""The brain: listens in chat and in the browser, works through orders, shows everything on one page.

It starts Minecraft itself when someone clicks "Join". If the body is already running (as in the lab),
BODY_API_PORT and BODY_API_TOKEN tell it where. Simple start: scripts/play.py, continuous operation:
deploy/blockmate.service

  BLOCKMATE_OWNERS       players allowed to give orders, comma separated. Without lab only a suggestion for the
                         first agent; afterwards they are stored per agent in the UI
  BLOCKMATE_WEB          UI address, default 127.0.0.1:8421
  BLOCKMATE_WEB_TOKEN    required as soon as the address is not 127.0.0.1
  BLOCKMATE_NAME         bot name on servers without authentication, default Blockmate
  BLOCKMATE_ACCOUNT      account file for servers with authentication (scripts/ms_login.py)
  BLOCKMATE_SERVER       suggestion in the address field
  BLOCKMATE_JOIN         join this server right at start
  BLOCKMATE_FOLDER       game folder, default ~/.local/share/blockmate/game
  BLOCKMATE_BOOK         order book file, default ~/.local/share/blockmate/book.json. The agent list sits next to
                         it in agents.json, every further agent has its book in agents/
  BLOCKMATE_MODEL        "off": rules only, never ask a model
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

from agents import Agenten
from worker import Arbeiter
from orderbook import Auftragsbuch
from body_client import Koerper
from manager import Leitung
from game import Geht_nicht, Spiel, freier_port
from plans import Plans
from telemetry import Spuren
from web import Oberflaeche, finde_bilder


def main() -> int:
    umgebung = os.environ

    def setting(name: str, legacy: str = "") -> str:
        if umgebung.get(name):
            return umgebung[name]
        return umgebung.get(legacy, "") if legacy else ""

    chefs = [name.strip() for name in setting("BLOCKMATE_OWNERS", "BLOCKMATE_CHEFS").split(",") if name.strip()]
    labor = "BODY_API_PORT" in umgebung  # there someone else starts Minecraft, and there is only one bot
    if labor and not chefs:
        print("BLOCKMATE_OWNERS missing: who may give orders?", file=sys.stderr)
        return 2
    spuren, plans = Spuren(), Plans()
    planer, kosten, agent_fn, agent_force, agent_timeout, beschreiber = None, None, None, False, 120.0, None
    if setting("BLOCKMATE_MODEL", "BLOCKMATE_MODELL") not in ("off", "aus"):
        import agent as agent_modul
        import planner as modell
        planer = (lambda satz, katalog, zustand, fertig: modell.fragen(satz, katalog, zustand, fertig, spuren)
                  ) if modell.bereit() else None
        beschreiber = ((lambda satz, stufen, info: modell.todos_fuer(satz, stufen, info=info))
                       if modell.bereit() else None)
        kosten = lambda: {"heute": modell.models.spent(), "budget": modell.models.daily_limit()}  # noqa: E731
        modus = setting("BLOCKMATE_AGENT", "").strip().lower()
        if modus not in ("", "off", "aus", "0", "nein", "false") and agent_modul.bereit():
            agent_force = modus == "force"
            try:
                agent_timeout = float(setting("BLOCKMATE_AGENT_TIMEOUT", "") or agent_timeout)
            except ValueError:
                agent_timeout = 120.0
            agent_fn = (lambda satz, werkzeuge, abbruch, spur, timeout:
                        agent_modul.laufen(satz, werkzeuge, abbruch=abbruch, spur=spur, timeout=timeout))
    import plan_search
    sucher = None if setting("BLOCKMATE_MODEL", "BLOCKMATE_MODELL") in ("off", "aus") else plan_search.suche_und_waehle
    basis = Path.home() / ".local/share/blockmate"
    book_setting = setting("BLOCKMATE_BOOK", "BLOCKMATE_BUCH")
    if book_setting:
        buchpfad = Path(book_setting)
    else:
        buchpfad = basis / "book.json"
        if not buchpfad.exists() and (basis / "buch.json").exists():
            buchpfad = basis / "buch.json"
    spiel = leitung = None
    if labor:
        port, token = int(umgebung["BODY_API_PORT"]), umgebung["BODY_API_TOKEN"]
    else:
        port, token = freier_port(), secrets.token_hex(16)
        name = umgebung.get("BLOCKMATE_NAME") or "Blockmate"
        konto = setting("BLOCKMATE_ACCOUNT", "BLOCKMATE_KONTO")
        if not re.fullmatch(r"[A-Za-z0-9_]{3,16}", name):
            print("BLOCKMATE_NAME: 3 to 16 letters, digits or _", file=sys.stderr)
            return 2
        folder_setting = setting("BLOCKMATE_FOLDER", "BLOCKMATE_ORDNER")
        if folder_setting:
            ordner = Path(folder_setting)
        else:
            ordner = basis / "game"
            if not ordner.exists() and (basis / "spiel").exists():
                ordner = basis / "spiel"
        spiel = Spiel(ordner, name, {"BODY_API_PORT": str(port), "BODY_API_TOKEN": token}, Path(konto) if konto else None,
                      umgebung.get("BLOCKMATE_SERVER", ""))
        agentdatei = buchpfad.with_name("agents.json")
        if not agentdatei.exists() and buchpfad.with_name("agenten.json").exists():
            agentdatei = buchpfad.with_name("agenten.json")
        agenten = Agenten(agentdatei, {"name": name, "server": spiel.server, "chefs": chefs}, buchpfad)
        leitung = Leitung(agenten, Koerper(port, token), spiel, planer, kosten, spuren, sucher, plans,
                          agent_fn, agent_force, agent_timeout, beschreiber)
    arbeiter = (leitung.vertreter() if leitung else
                Arbeiter(Koerper(port, token), Auftragsbuch(buchpfad), chefs, planer,
                         spuren=spuren, sucher=sucher, plans=plans,
                         agent=agent_fn, agent_force=agent_force, agent_timeout=agent_timeout,
                         beschreiber=beschreiber))
    adresse, web_port = umgebung.get("BLOCKMATE_WEB", "127.0.0.1:8421").rsplit(":", 1)
    try:
        seite = Oberflaeche(arbeiter, adresse, int(web_port), umgebung.get("BLOCKMATE_WEB_TOKEN", ""), None,
                            leitung, finde_bilder())
    except (OSError, ValueError) as fehler:
        print(f"The UI does not start on {adresse}:{web_port}: {fehler}", file=sys.stderr)
        return 2
    threading.Thread(target=seite.serve_forever, daemon=True).start()
    print(f"Blockmate: http://{adresse}:{web_port}  orders from: {', '.join(chefs) or 'per agent'}  "
          f"model: {'yes' if planer else 'no'}", flush=True)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        if leitung and setting("BLOCKMATE_JOIN", "BLOCKMATE_BEITRETEN"):
            if not chefs:
                print("BLOCKMATE_OWNERS missing: who may give orders?", file=sys.stderr)
                return 2
            leitung.mitspielen(name, setting("BLOCKMATE_JOIN", "BLOCKMATE_BEITRETEN"), chefs)
            print(f"Minecraft starts, this takes about a minute. Log: {spiel.log}", flush=True)
        while True:
            try:
                if leitung:
                    leitung.schritt()
                else:
                    arbeiter.schritt()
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
