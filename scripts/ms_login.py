#!/usr/bin/env python3
"""Microsoft login without an Azure app (device-code flow, Xbox Live v1).

The public Xbox Live client (`00000000402b5328`) has **no** registration
in the Microsoft identity platform (v2.0) — ``login.microsoftonline.com/consumers``
rejects it with ``AADSTS700016 unauthorized_client`` (measured 11.12. 23:44).
It only exists on the old Live endpoint:

    device code:  POST https://login.live.com/oauth20_connect.srf
    token/poll:   POST https://login.live.com/oauth20_token.srf

So this script talks to the v1 endpoint directly (stdlib only). The result is the
same file that ``scripts/play.py`` reads (F-048), including
``refresh_token`` + ``token_url``, so ``scripts/mc_token.py`` can renew it later
without a human.

Usage:
    python3 scripts/ms_login.py            # login
    python3 scripts/ms_login.py --probe    # start flow + poll once
    python3 scripts/ms_login.py --print-only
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
OUT = Path(os.environ.get("MC_ACCOUNT_FILE", Path.home() / ".secrets" / "blockmate-account.json"))
DEVICE_GRANT = "urn:ietf:params:oauth:grant-type:device_code"
REPO = Path(__file__).resolve().parent.parent
# Last issued code, so a human can find it without searching the journal
# (F-048: the 15-minute window was never caught at night).
CODE_FILE = REPO / "state" / "login-code.json"


class LoginError(RuntimeError):
    """Device-code flow rejected or expired."""


class CodeExpired(LoginError):
    """Only the code expired — a new code helps (--watch does that)."""


def post_form(url: str, payload: dict, timeout: int = 20) -> tuple[int, dict]:
    """POST form data; returns (HTTP status, JSON), does not raise on 4xx."""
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
        raise LoginError(f"Microsoft not reachable: {error.reason}") from error


def start_device_flow(client_id: str = CLIENT_ID, request=post_form) -> dict:
    """Starts the device-code flow at the v1 endpoint and returns code + URL."""
    status, body = request(
        DEVICE_URL,
        {"client_id": client_id, "scope": SCOPE, "response_type": "device_code"},
    )
    if status != 200 or not body.get("user_code"):
        detail = body.get("error_description") or body.get("error") or body
        raise LoginError(f"Device code rejected (HTTP {status}): {str(detail)[:200]}")
    return {
        "device_code": str(body["device_code"]),
        "user_code": str(body["user_code"]),
        "verification_uri": str(body.get("verification_uri") or body.get("verification_url") or "https://www.microsoft.com/link"),
        "expires_in": int(body.get("expires_in") or 900),
        "interval": int(body.get("interval") or 5),
    }


def poll_once(device_code: str, client_id: str = CLIENT_ID, request=post_form) -> tuple[str, dict]:
    """One poll. State: done · pending · slow_down · expired · error."""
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
    """Polls until login is confirmed or the code expires."""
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
            raise CodeExpired("Device code expired — start the script again")
        if state == "error":
            raise LoginError(f"Login rejected: {body.get('error_description') or body.get('error') or body}")
        log("… not confirmed yet")
    raise CodeExpired("Time window expired without confirmation")


def write_code_file(flow: dict, attempt: int, expires_at: float, path: Path | None = None) -> Path:
    """Writes the current code atomically to ``state/login-code.json`` (0600)."""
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
    """Keeps the device-code flow alive: a new code right after expiry.

    Without this, a human must catch a 15-minute window (F-048: missed for 48 h).
    The current code is in ``code_file`` (default ``state/login-code.json``) and
    in the output/journal.
    """
    deadline = now() + float(hours) * 3600
    attempt = 0
    while now() < deadline:
        attempt += 1
        if attempt > 1:
            # do not request new codes every second
            sleep(5)
        flow = start()
        expires_at = now() + flow["expires_in"]
        target = write_code_file(flow, attempt, expires_at, code_file)
        log(
            f"[{attempt}] Code {flow['user_code']} · {flow['verification_uri']} · "
            f"valid until {time.strftime('%H:%M:%S', time.localtime(expires_at))} · {target}"
        )
        try:
            return wait(flow, log=log)
        except CodeExpired:
            log(f"[{attempt}] Code {flow['user_code']} expired — new code")
            continue
    raise LoginError(f"no code confirmed in {hours:g} h — last code in {code_file or CODE_FILE}")



def minecraft_tokens(ms_access_token: str) -> dict:
    """MS token → XBL → XSTS → Minecraft profile (load library only here)."""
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
        print(f"watch: {hours:g} h, code file {code_file or CODE_FILE}", flush=True)
        try:
            token = watch(hours=hours, code_file=code_file)
            print("Microsoft login ok, fetching Xbox/Minecraft token …", flush=True)
            chain = minecraft_tokens(token["access_token"])
            profile = chain["profile"]
            path = write_account(
                {"mc_access_token": chain["mc"]["access_token"], "refresh_token": token.get("refresh_token", "")},
                profile,
            )
        except LoginError as error:
            print(f"ERROR: {error}", file=sys.stderr, flush=True)
            return 1
        except Exception as error:  # noqa: BLE001 — Bibliothek wirft eigene Typen
            print(f"ERROR after login: {error}", file=sys.stderr, flush=True)
            return 1
        print(f"Saved: {path} (account {profile['name']}, UUID {profile['id']})", flush=True)
        return 0

    try:
        flow = start_device_flow()
    except LoginError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1

    print("1) Open:", flow["verification_uri"])
    print("2) Enter code:", flow["user_code"])
    print(f"3) Valid for {flow['expires_in'] // 60} minutes.")

    if "--print-only" in argv:
        return 0
    if "--probe" in argv:
        state, body = poll_once(flow["device_code"])
        print("probe:", state, str(body.get("error_description") or body.get("error") or "")[:160])
        return 0

    print("waiting for confirmation …")
    try:
        token = wait_for_token(flow)
        print("Microsoft login ok, fetching Xbox/Minecraft token …")
        chain = minecraft_tokens(token["access_token"])
        profile = chain["profile"]
        path = write_account(
            {"mc_access_token": chain["mc"]["access_token"], "refresh_token": token.get("refresh_token", "")},
            profile,
        )
    except LoginError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    except Exception as error:  # noqa: BLE001 — Bibliothek wirft eigene Typen
        print(f"ERROR after login: {error}", file=sys.stderr)
        return 1
    print(f"Saved: {path} (account {profile['name']}, UUID {profile['id']})")
    print("renewal: scripts/mc_token.py --ensure uses refresh_token + token_url.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
