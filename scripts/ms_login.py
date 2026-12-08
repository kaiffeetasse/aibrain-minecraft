#!/usr/bin/env python3
"""Microsoft-Login ohne Azure-App (Device-Code-Flow).

Schneller Testweg für CON-1: der öffentliche Xbox-Live-Client (`00000000402b5328`)
erlaubt den Device-Code-Flow ohne eigene Azure-Registrierung. Der Nutzer öffnet die
angezeigte URL, gibt den Code ein und bestätigt — danach liegt ein Minecraft-Token
für den Connector in ``~/.secrets/mc-account.json`` (0600).

Aufruf:
    ~/.local/venvs/mclogin/bin/python scripts/ms_login.py

Danach:
    python3 scripts/launch_fabric.py --account-file ~/.secrets/mc-account.json ...
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import msal
from minecraft_launcher_lib import microsoft_account as ma

# Öffentliche Client-ID der Xbox-Live-Apps; kein Azure-Portal nötig.
CLIENT_ID = os.environ.get("MC_CLIENT_ID", "00000000402b5328")
AUTHORITY = "https://login.microsoftonline.com/consumers"
SCOPES = ["XboxLive.signin"]
OUT = Path(os.environ.get("MC_ACCOUNT_FILE", Path.home() / ".secrets/mc-account.json"))


def main() -> int:
    app = msal.PublicClientApplication(CLIENT_ID, authority=AUTHORITY)
    flow = app.initiate_device_flow(scopes=SCOPES)
    if "user_code" not in flow:
        print("Device-Code konnte nicht gestartet werden:", flow, file=sys.stderr)
        return 1

    if "--print-only" in sys.argv:
        print("device_code ok:", flow["verification_uri"], flow["user_code"])
        return 0

    print("1) Öffne:", flow["verification_uri"])
    print("2) Code eingeben:", flow["user_code"])
    print(f"3) Gültig für {flow.get('expires_in', 900) // 60} Minuten — warte auf Bestätigung …")

    result = app.acquire_token_by_device_flow(flow)  # blockiert bis Login
    if "access_token" not in result:
        print("Login fehlgeschlagen:", result.get("error_description") or result, file=sys.stderr)
        return 1

    print("Microsoft-Login ok, hole Xbox-/Minecraft-Token …")
    xbl = ma.authenticate_with_xbl(result["access_token"])
    xsts = ma.authenticate_with_xsts(xbl["Token"])
    mc = ma.authenticate_with_minecraft(xsts["uhs"], xsts["Token"])
    profile = ma.get_profile(mc["access_token"])

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps(
            {
                "name": profile["name"],
                "uuid": profile["id"],
                "access_token": mc["access_token"],
                "refresh_token": mc.get("refresh_token"),
                "client_id": CLIENT_ID,
                "obtained_at": int(time.time()),
            },
            indent=1,
        )
    )
    os.chmod(OUT, 0o600)
    print(f"Gespeichert: {OUT} (Account {profile['name']}, UUID {profile['id']})")
    print("Hinweis: Minecraft-Token läuft nach ~24 h ab; dann Skript erneut ausführen.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
