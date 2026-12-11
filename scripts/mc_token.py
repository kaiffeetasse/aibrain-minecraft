#!/usr/bin/env python3
"""Minecraft-Token prüfen und ohne Menschen erneuern (F-048).

Der Client verbindet sich mit dem ``access_token`` aus
``~/.secrets/aibrain-account.json``; Microsoft-Tokens gelten ~24 h. Bis 11.12.
merkte das niemand: ``launch_fabric.py`` startete mit dem abgelaufenen Token,
der Server antwortete ``Disconnected`` und der Dienst lief in eine
Reconnect-Schleife. Dieses Modul prüft den Token gegen die Mojang-API und
erneuert ihn aus dem ``refresh_token`` (MS → XBL → XSTS → Minecraft), ohne
Azure-App und ohne Device-Code. Der Device-Code (``scripts/ms_login.py``) ist
nur noch nötig, wenn der Refresh-Token selbst fehlt oder abgelaufen ist.

Nur Standardbibliothek — läuft im System-Python des Dienstes.

CLI:
    python3 scripts/mc_token.py --check     # Token-Status, kein Schreibzugriff
    python3 scripts/mc_token.py --ensure    # prüfen, bei 401 erneuern + speichern
    python3 scripts/mc_token.py --refresh   # sofort erneuern
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

DEFAULT_ACCOUNT = Path.home() / ".secrets" / "aibrain-account.json"
DEFAULT_CLIENT_ID = "00000000402b5328"  # öffentliche Xbox-Live-App, kein Azure-Portal
TOKEN_URL = "https://login.microsoftonline.com/consumers/oauth2/v2.0/token"
# Der öffentliche Xbox-Client (DEFAULT_CLIENT_ID) existiert nur am alten Live-Endpunkt;
# refresh_tokens von dort werden an v2.0 mit AADSTS700016 abgewiesen (gemessen 11.12.).
V1_TOKEN_URL = "https://login.live.com/oauth20_token.srf"
XBL_URL = "https://user.auth.xboxlive.com/user/authenticate"
XSTS_URL = "https://xsts.auth.xboxlive.com/xsts/authorize"
MC_LOGIN_URL = "https://api.minecraftservices.com/authentication/login_with_xbox"
PROFILE_URL = "https://api.minecraftservices.com/minecraft/profile"
SCOPE = "XboxLive.signin offline_access"
XSTS_HINTS = {
    "2148916233": "kein Xbox-Konto an dieser Microsoft-ID",
    "2148916235": "Xbox Live im Land nicht verfügbar",
    "2148916238": "Konto ist als Kind markiert (Familie nötig)",
}


class TokenError(RuntimeError):
    """Token fehlt, ist abgelaufen und lässt sich nicht erneuern."""


def _request(url: str, payload: dict | None, headers: dict | None = None, timeout: int = 20) -> dict:
    data = None
    head = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode()
        head["Content-Type"] = "application/json"
    head.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=head, method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", "replace")[:300]
        raise TokenError(f"HTTP {error.code} von {urllib.parse.urlsplit(url).netloc}: {body}") from error
    except urllib.error.URLError as error:
        raise TokenError(f"Netzwerkfehler zu {urllib.parse.urlsplit(url).netloc}: {error.reason}") from error


def profile(token: str, request=_request) -> dict | None:
    """Mojang-Profil zum Token — ``None`` heißt: Token abgelaufen/ungültig."""
    try:
        data = request(PROFILE_URL, None, {"Authorization": f"Bearer {token}"})
    except TokenError as error:
        if "HTTP 401" in str(error) or "HTTP 403" in str(error):
            return None
        raise
    return data if data.get("id") else None


def refresh_microsoft(refresh_token: str, client_id: str, request=_request, token_url: str = TOKEN_URL) -> dict:
    data = urllib.parse.urlencode(
        {
            "client_id": client_id,
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "scope": SCOPE,
        }
    ).encode()
    req = urllib.request.Request(token_url, data=data, headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", "replace")[:300]
        raise TokenError(f"Microsoft-Refresh abgelehnt (HTTP {error.code}): {body}") from error
    except urllib.error.URLError as error:
        raise TokenError(f"Microsoft nicht erreichbar: {error.reason}") from error


def refresh_minecraft(ms_access_token: str, request=_request) -> dict:
    """MS-Token → Xbox-Live → XSTS → Minecraft-Access-Token (+ Profil)."""
    xbl = request(
        XBL_URL,
        {
            "Properties": {"AuthMethod": "RPS", "SiteName": "user.auth.xboxlive.com", "RpsTicket": f"d={ms_access_token}"},
            "RelyingParty": "http://auth.xboxlive.com",
            "TokenType": "JWT",
        },
    )
    try:
        uhs = xbl["DisplayClaims"]["xui"][0]["uhs"]
    except (KeyError, IndexError, TypeError) as error:
        raise TokenError(f"XBL-Antwort ohne uhs: {str(xbl)[:200]}") from error
    try:
        xsts = request(
            XSTS_URL,
            {
                "Properties": {"SandboxId": "RETAIL", "UserTokens": [xbl["Token"]]},
                "RelyingParty": "rp://api.minecraftservices.com/",
                "TokenType": "JWT",
            },
        )
    except TokenError as error:
        hint = next((text for code, text in XSTS_HINTS.items() if code in str(error)), "")
        raise TokenError(f"XSTS abgelehnt: {error}{' — ' + hint if hint else ''}") from error
    mc = request(MC_LOGIN_URL, {"identityToken": f"XBL3.0 x={uhs};{xsts['Token']}"})
    token = mc.get("access_token")
    if not token:
        raise TokenError(f"Minecraft-Login ohne access_token: {str(mc)[:200]}")
    who = profile(token, request)
    if who is None:
        raise TokenError("frisches Minecraft-Token wird von /minecraft/profile abgelehnt")
    return {"access_token": token, "name": who.get("name"), "uuid": who.get("id"), "expires_in": mc.get("expires_in")}


def load(path: Path) -> dict:
    try:
        return json.loads(Path(path).expanduser().read_text())
    except FileNotFoundError as error:
        raise TokenError(f"{path} fehlt — einmal ~/.local/venvs/mclogin/bin/python scripts/ms_login.py") from error
    except json.JSONDecodeError as error:
        raise TokenError(f"{path} ist kein gültiges JSON: {error}") from error


def write(path: Path, account: dict) -> None:
    path = Path(path).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(account, indent=1) + "\n")
    os.chmod(tmp, 0o600)
    tmp.replace(path)


def ensure_account(path: Path = DEFAULT_ACCOUNT, force: bool = False, log=print, request=_request) -> dict:
    """Token gültig? sonst per Refresh-Token erneuern und zurückschreiben."""
    account = load(path)
    token = account.get("access_token")
    if token and not force:
        who = profile(token, request)
        if who is not None:
            return {**account, "name": who.get("name") or account.get("name"), "uuid": who.get("id") or account.get("uuid"),
                    "verified_at": int(time.time())}
    refresh_token = account.get("refresh_token")
    if not refresh_token:
        raise TokenError(
            f"Access-Token abgelaufen und kein refresh_token in {path} — "
            "einmal `~/.local/venvs/mclogin/bin/python scripts/ms_login.py` (Device-Code, Mensch nötig)"
        )
    client_id = account.get("client_id") or os.environ.get("MC_CLIENT_ID", DEFAULT_CLIENT_ID)
    token_url = account.get("token_url") or (V1_TOKEN_URL if client_id == DEFAULT_CLIENT_ID else TOKEN_URL)
    log("Token abgelaufen — erneuere per refresh_token …")
    ms = refresh_microsoft(refresh_token, client_id, request, token_url)
    if not ms.get("access_token"):
        raise TokenError(f"Microsoft-Refresh ohne access_token: {str(ms)[:200]}")
    fresh = refresh_minecraft(ms["access_token"], request)
    updated = {
        "name": fresh["name"] or account.get("name"),
        "uuid": fresh["uuid"] or account.get("uuid"),
        "access_token": fresh["access_token"],
        "refresh_token": ms.get("refresh_token") or refresh_token,
        "client_id": client_id,
        "token_url": token_url,
        "obtained_at": int(time.time()),
        "expires_in": fresh.get("expires_in"),
    }
    write(path, updated)
    log(f"Token erneuert für {updated['name']} (UUID {updated['uuid']}), gespeichert in {path}")
    return updated


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--account-file", default=str(os.environ.get("MC_ACCOUNT_FILE", DEFAULT_ACCOUNT)))
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true", help="nur prüfen, nichts schreiben")
    group.add_argument("--ensure", action="store_true", help="prüfen, bei 401 erneuern")
    group.add_argument("--refresh", action="store_true", help="sofort erneuern")
    args = parser.parse_args()
    path = Path(args.account_file).expanduser()
    try:
        if args.check:
            account = load(path)
            who = profile(account.get("access_token") or "")
            if who is None:
                print(f"ABGELAUFEN: access_token in {path} wird abgelehnt (401); "
                      f"refresh_token: {'ja' if account.get('refresh_token') else 'NEIN'}")
                return 1
            print(f"OK: {who['name']} ({who['id']}) — Token gültig")
            return 0
        account = ensure_account(path, force=args.refresh)
        print(f"OK: {account['name']} ({account['uuid']})")
        return 0
    except TokenError as error:
        print(f"FEHLER: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
