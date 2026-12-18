#!/usr/bin/env python3
"""Check the Minecraft token and renew it without a human (F-048).

The client connects with the ``access_token`` from
``~/.secrets/blockmate-account.json``; Microsoft tokens last ~24 h. Until 11.12.
nobody noticed: ``launch_fabric.py`` started with an expired token, the server
answered ``Disconnected`` and the service entered a reconnect loop. This module
checks the token against the Mojang API and renews it from the ``refresh_token``
(MS → XBL → XSTS → Minecraft), without an Azure app and without a device code.
The device code (``scripts/ms_login.py``) is only needed when the refresh token
itself is missing or expired.

Standard library only — runs in the service's system Python.

CLI:
    python3 scripts/mc_token.py --check     # token status, no writes
    python3 scripts/mc_token.py --ensure    # check, renew on 401 + save
    python3 scripts/mc_token.py --refresh   # renew immediately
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

DEFAULT_ACCOUNT = Path.home() / ".secrets" / "blockmate-account.json"
DEFAULT_CLIENT_ID = "00000000402b5328"  # public Xbox Live app, no Azure portal
TOKEN_URL = "https://login.microsoftonline.com/consumers/oauth2/v2.0/token"
# The public Xbox client (DEFAULT_CLIENT_ID) only exists on the old Live endpoint;
# refresh_tokens from there are rejected at v2.0 with AADSTS700016 (measured 11.12.).
V1_TOKEN_URL = "https://login.live.com/oauth20_token.srf"
XBL_URL = "https://user.auth.xboxlive.com/user/authenticate"
XSTS_URL = "https://xsts.auth.xboxlive.com/xsts/authorize"
MC_LOGIN_URL = "https://api.minecraftservices.com/authentication/login_with_xbox"
PROFILE_URL = "https://api.minecraftservices.com/minecraft/profile"
SCOPE = "XboxLive.signin offline_access"
XSTS_HINTS = {
    "2148916233": "no Xbox account for this Microsoft ID",
    "2148916235": "Xbox Live not available in this country",
    "2148916238": "account is marked as a child (family required)",
}


class TokenError(RuntimeError):
    """Token missing, expired or cannot be renewed."""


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
        raise TokenError(f"HTTP {error.code} from {urllib.parse.urlsplit(url).netloc}: {body}") from error
    except urllib.error.URLError as error:
        raise TokenError(f"Network error for {urllib.parse.urlsplit(url).netloc}: {error.reason}") from error


def profile(token: str, request=_request) -> dict | None:
    """Mojang profile for the token — ``None`` means token expired/invalid."""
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
        raise TokenError(f"Microsoft refresh rejected (HTTP {error.code}): {body}") from error
    except urllib.error.URLError as error:
        raise TokenError(f"Microsoft not reachable: {error.reason}") from error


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
        raise TokenError(f"XBL response without uhs: {str(xbl)[:200]}") from error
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
        raise TokenError(f"XSTS rejected: {error}{' — ' + hint if hint else ''}") from error
    mc = request(MC_LOGIN_URL, {"identityToken": f"XBL3.0 x={uhs};{xsts['Token']}"})
    token = mc.get("access_token")
    if not token:
        raise TokenError(f"Minecraft login without access_token: {str(mc)[:200]}")
    who = profile(token, request)
    if who is None:
        raise TokenError("fresh Minecraft token is rejected by /minecraft/profile")
    return {"access_token": token, "name": who.get("name"), "uuid": who.get("id"), "expires_in": mc.get("expires_in")}


def load(path: Path) -> dict:
    try:
        return json.loads(Path(path).expanduser().read_text())
    except FileNotFoundError as error:
        raise TokenError(f"{path} missing — run python3 scripts/ms_login.py once") from error
    except json.JSONDecodeError as error:
        raise TokenError(f"{path} is not valid JSON: {error}") from error


def write(path: Path, account: dict) -> None:
    path = Path(path).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(account, indent=1) + "\n")
    os.chmod(tmp, 0o600)
    tmp.replace(path)


def ensure_account(path: Path = DEFAULT_ACCOUNT, force: bool = False, log=print, request=_request) -> dict:
    """Token valid? Otherwise renew with the refresh token and write it back."""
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
            f"Access token expired and no refresh_token in {path} — "
            "run `python3 scripts/ms_login.py` once (device code, human needed)"
        )
    client_id = account.get("client_id") or os.environ.get("MC_CLIENT_ID", DEFAULT_CLIENT_ID)
    token_url = account.get("token_url") or (V1_TOKEN_URL if client_id == DEFAULT_CLIENT_ID else TOKEN_URL)
    log("Token expired — renewing with refresh_token …")
    ms = refresh_microsoft(refresh_token, client_id, request, token_url)
    if not ms.get("access_token"):
        raise TokenError(f"Microsoft refresh without access_token: {str(ms)[:200]}")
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
    log(f"Token renewed for {updated['name']} (UUID {updated['uuid']}), saved in {path}")
    return updated


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--account-file", default=str(os.environ.get("MC_ACCOUNT_FILE", DEFAULT_ACCOUNT)))
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true", help="check only, do not write")
    group.add_argument("--ensure", action="store_true", help="check, renew on 401")
    group.add_argument("--refresh", action="store_true", help="renew immediately")
    args = parser.parse_args()
    path = Path(args.account_file).expanduser()
    try:
        if args.check:
            account = load(path)
            who = profile(account.get("access_token") or "")
            if who is None:
                print(f"EXPIRED: access_token in {path} is rejected (401); "
                      f"refresh_token: {'yes' if account.get('refresh_token') else 'NO'}")
                return 1
            print(f"OK: {who['name']} ({who['id']}) — token valid")
            return 0
        account = ensure_account(path, force=args.refresh)
        print(f"OK: {account['name']} ({account['uuid']})")
        return 0
    except TokenError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
