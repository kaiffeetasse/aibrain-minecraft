#!/usr/bin/env python3
"""Microsoft-Login ohne Azure-App (Device-Code-Flow, Xbox-Live v1).

Der öffentliche Xbox-Live-Client (`00000000402b5328`) hat **keine** Registrierung
in der Microsoft-Identity-Plattform (v2.0) — ``login.microsoftonline.com/consumers``
lehnt ihn mit ``AADSTS700016 unauthorized_client`` ab (echt gemessen 11.12. 23:44).
Er lebt nur auf dem alten Live-Endpunkt:

    device code:  POST https://login.live.com/oauth20_connect.srf
    token/poll:   POST https://login.live.com/oauth20_token.srf

Deshalb spricht dieses Skript den v1-Endpunkt direkt (nur stdlib). Ergebnis ist
dieselbe Datei, die ``aibrain-client.service`` liest (F-048), inklusive
``refresh_token`` + ``token_url``, damit ``scripts/mc_token.py`` danach ohne
Menschen erneuern kann.

Aufruf:
    ~/.local/venvs/mclogin/bin/python scripts/ms_login.py            # Login
    ~/.local/venvs/mclogin/bin/python scripts/ms_login.py --probe    # Flow starten + 1× pollen
    ~/.local/venvs/mclogin/bin/python scripts/ms_login.py --print-only
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

CLIENT_ID = os.environ.get("MC_CLIENT_ID", "00000000402b5328")
DEVICE_URL = "https://login.live.com/oauth20_connect.srf"
TOKEN_URL = "https://login.live.com/oauth20_token.srf"
SCOPE = "XboxLive.signin offline_access"
OUT = Path(os.environ.get("MC_ACCOUNT_FILE", Path.home() / ".secrets" / "aibrain-account.json"))
DEVICE_GRANT = "urn:ietf:params:oauth:grant-type:device_code"
REPO = Path(__file__).resolve().parent.parent
# Letzter ausgegebener Code, damit ein Mensch ihn findet, ohne im Journal zu
# suchen (F-048: 15-Minuten-Fenster war nachts nie zu treffen).
CODE_FILE = REPO / "state" / "login-code.json"


class LoginError(RuntimeError):
    """Device-Code-Flow abgelehnt oder abgelaufen."""


class CodeExpired(LoginError):
    """Nur der Code ist verfallen — ein neuer Code hilft (--watch macht das)."""


def post_form(url: str, payload: dict, timeout: int = 20) -> tuple[int, dict]:
    """POST als Formular; gibt (HTTP-Status, JSON) zurück, wirft nicht bei 4xx."""
    data = urllib.parse.urlencode(payload).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return response.status, json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", "replace")
        try:
            return error.code, json.loads(body or "{}")
        except json.JSONDecodeError:
            return error.code, {"error": "http", "error_description": body[:200]}
    except urllib.error.URLError as error:
        raise LoginError(f"Microsoft nicht erreichbar: {error.reason}") from error


def start_device_flow(client_id: str = CLIENT_ID, request=post_form) -> dict:
    """Startet den Device-Code-Flow am v1-Endpunkt und liefert Code + URL."""
    status, body = request(
        DEVICE_URL,
        {"client_id": client_id, "scope": SCOPE, "response_type": "device_code"},
    )
    if status != 200 or not body.get("user_code"):
        detail = body.get("error_description") or body.get("error") or body
        raise LoginError(f"Device-Code abgelehnt (HTTP {status}): {str(detail)[:200]}")
    return {
        "device_code": str(body["device_code"]),
        "user_code": str(body["user_code"]),
        "verification_uri": str(body.get("verification_uri") or body.get("verification_url") or "https://www.microsoft.com/link"),
        "expires_in": int(body.get("expires_in") or 900),
        "interval": int(body.get("interval") or 5),
    }


def poll_once(device_code: str, client_id: str = CLIENT_ID, request=post_form) -> tuple[str, dict]:
    """Ein Poll. Zustand: done · pending · slow_down · expired · error."""
    status, body = request(
        TOKEN_URL,
        {"client_id": client_id, "grant_type": DEVICE_GRANT, "device_code": device_code, "scope": SCOPE},
    )
    if status == 200 and body.get("access_token"):
        return "done", body
    err = str(body.get("error") or "").lower()
    if err == "authorization_pending":
        return "pending", body
    if err == "slow_down":
        return "slow_down", body
    if err == "expired_token":
        return "expired", body
    return "error", body


def wait_for_token(flow: dict, client_id: str = CLIENT_ID, request=post_form, sleep=time.sleep, log=print) -> dict:
    """Pollt bis Login bestätigt oder Code abgelaufen ist."""
    interval = max(2, flow["interval"])
    deadline = time.time() + flow["expires_in"]
    while time.time() < deadline:
        sleep(interval)
        state, body = poll_once(flow["device_code"], client_id, request)
        if state == "done":
            return body
        if state == "slow_down":
            interval += 5
            continue
        if state == "expired":
            raise CodeExpired("Device-Code abgelaufen — Skript erneut starten")
        if state == "error":
            raise LoginError(f"Login abgelehnt: {body.get('error_description') or body.get('error') or body}")
        log("… noch nicht bestätigt")
    raise CodeExpired("Zeitfenster ohne Bestätigung abgelaufen")


def write_code_file(flow: dict, attempt: int, expires_at: float, path: Path | None = None) -> Path:
    """Schreibt den aktuellen Code atomar nach ``state/login-code.json`` (0600)."""
    target = Path(path) if path else CODE_FILE
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".tmp")
    tmp.write_text(
        json.dumps(
            {
                "user_code": flow["user_code"],
                "verification_uri": flow["verification_uri"],
                "attempt": attempt,
                "expires_at": int(expires_at),
                "issued_at": int(time.time()),
            },
            indent=1,
        )
    )
    os.chmod(tmp, 0o600)
    tmp.replace(target)
    return target


def watch(hours: float = 12.0, code_file: Path | None = None, start=start_device_flow,
          wait=wait_for_token, now=time.time, sleep=time.sleep, log=print) -> dict:
    """Hält den Device-Code-Flow am Leben: nach Ablauf sofort ein neuer Code.

    Ohne das muss der Mensch ein 15-Minuten-Fenster treffen (F-048: 48 h lang
    verpasst). Der jeweils gültige Code steht in ``code_file`` (Default
    ``state/login-code.json``) und in der Ausgabe/Journal.
    """
    deadline = now() + float(hours) * 3600
    attempt = 0
    while now() < deadline:
        attempt += 1
        if attempt > 1:
            # nicht im Sekundentakt neue Codes anfordern
            sleep(5)
        flow = start()
        expires_at = now() + flow["expires_in"]
        target = write_code_file(flow, attempt, expires_at, code_file)
        log(
            f"[{attempt}] Code {flow['user_code']} · {flow['verification_uri']} · "
            f"gültig bis {time.strftime('%H:%M:%S', time.localtime(expires_at))} · {target}"
        )
        try:
            return wait(flow, log=log)
        except CodeExpired:
            log(f"[{attempt}] Code {flow['user_code']} verfallen — neuer Code")
            continue
    raise LoginError(f"in {hours:g} h kein Code bestätigt — letzter Code in {code_file or CODE_FILE}")



def minecraft_tokens(ms_access_token: str) -> dict:
    """MS-Token → XBL → XSTS → Minecraft-Profil (Bibliothek erst hier laden)."""
    from minecraft_launcher_lib import microsoft_account as ma

    xbl = ma.authenticate_with_xbl(ms_access_token)
    xsts = ma.authenticate_with_xsts(xbl["Token"])
    mc = ma.authenticate_with_minecraft(xsts["uhs"], xsts["Token"])
    return {"mc": mc, "profile": ma.get_profile(mc["access_token"])}


def write_account(token: dict, profile: dict) -> Path:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_suffix(OUT.suffix + ".tmp")
    tmp.write_text(
        json.dumps(
            {
                "name": profile["name"],
                "uuid": profile["id"],
                "access_token": token["mc_access_token"],
                "refresh_token": token.get("refresh_token", ""),
                "client_id": CLIENT_ID,
                "token_url": TOKEN_URL,
                "obtained_at": int(time.time()),
            },
            indent=1,
        )
    )
    os.chmod(tmp, 0o600)
    tmp.replace(OUT)
    return OUT


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)

    if "--watch" in argv:
        hours = 12.0
        code_file = None
        for index, arg in enumerate(argv):
            if arg == "--hours" and index + 1 < len(argv):
                hours = float(argv[index + 1])
            if arg == "--code-file" and index + 1 < len(argv):
                code_file = Path(argv[index + 1])
        print(f"watch: {hours:g} h, Code-Datei {code_file or CODE_FILE}", flush=True)
        try:
            token = watch(hours=hours, code_file=code_file)
            print("Microsoft-Login ok, hole Xbox-/Minecraft-Token …", flush=True)
            chain = minecraft_tokens(token["access_token"])
            profile = chain["profile"]
            path = write_account(
                {"mc_access_token": chain["mc"]["access_token"], "refresh_token": token.get("refresh_token", "")},
                profile,
            )
        except LoginError as error:
            print(f"FEHLER: {error}", file=sys.stderr, flush=True)
            return 1
        except Exception as error:  # noqa: BLE001 — Bibliothek wirft eigene Typen
            print(f"FEHLER nach dem Login: {error}", file=sys.stderr, flush=True)
            return 1
        print(f"Gespeichert: {path} (Account {profile['name']}, UUID {profile['id']})", flush=True)
        return 0

    try:
        flow = start_device_flow()
    except LoginError as error:
        print(f"FEHLER: {error}", file=sys.stderr)
        return 1

    print("1) Öffne:", flow["verification_uri"])
    print("2) Code eingeben:", flow["user_code"])
    print(f"3) Gültig für {flow['expires_in'] // 60} Minuten.")

    if "--print-only" in argv:
        return 0
    if "--probe" in argv:
        state, body = poll_once(flow["device_code"])
        print("probe:", state, str(body.get("error_description") or body.get("error") or "")[:160])
        return 0

    print("warte auf Bestätigung …")
    try:
        token = wait_for_token(flow)
        print("Microsoft-Login ok, hole Xbox-/Minecraft-Token …")
        chain = minecraft_tokens(token["access_token"])
        profile = chain["profile"]
        path = write_account(
            {"mc_access_token": chain["mc"]["access_token"], "refresh_token": token.get("refresh_token", "")},
            profile,
        )
    except LoginError as error:
        print(f"FEHLER: {error}", file=sys.stderr)
        return 1
    except Exception as error:  # noqa: BLE001 — Bibliothek wirft eigene Typen
        print(f"FEHLER nach dem Login: {error}", file=sys.stderr)
        return 1
    print(f"Gespeichert: {path} (Account {profile['name']}, UUID {profile['id']})")
    print("renewal: scripts/mc_token.py --ensure nutzt refresh_token + token_url.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
