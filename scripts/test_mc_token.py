"""Tests für scripts/mc_token.py (Token-Check + Refresh ohne Menschen, F-048)."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
import urllib.error
import urllib.parse
from pathlib import Path
from unittest import mock

import mc_token


class FakeResponse:
    def __init__(self, payload: dict):
        self._body = json.dumps(payload).encode()

    def read(self) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def fake_urlopen(routes, calls):
    def opener(req, timeout=None):
        url = req.full_url
        body = req.data.decode() if req.data else ""
        calls.append((url, body))
        for prefix, handler in routes.items():
            if url.startswith(prefix):
                result = handler(body)
                if isinstance(result, int):
                    raise urllib.error.HTTPError(url, result, "denied", {}, io.BytesIO(b'{"error":"invalid_grant"}'))
                return FakeResponse(result)
        raise AssertionError(f"unerwartete URL {url}")

    return opener


class EnsureAccountTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.path = self.dir / "account.json"
        self.path.write_text(
            json.dumps(
                {
                    "name": "SuperAnii",
                    "uuid": "e406b8b18dfa4ef98facef69ffcfde5b",
                    "access_token": "alt",
                    "refresh_token": "rt-1",
                    "client_id": "app",
                }
            )
        )
        self.calls: list[tuple[str, str]] = []

    def test_gueltiger_token_wird_nicht_erneuert(self):
        routes = {mc_token.PROFILE_URL: lambda body: {"id": "uuid-neu", "name": "SuperAnii"}}
        with mock.patch("urllib.request.urlopen", fake_urlopen(routes, self.calls)):
            account = mc_token.ensure_account(self.path, log=lambda *_: None)
        self.assertEqual(account["access_token"], "alt")
        self.assertEqual(len(self.calls), 1)  # nur die Profilprobe
        self.assertNotIn("obtained_at", json.loads(self.path.read_text()))

    def test_abgelaufener_token_wird_per_refresh_erneuert(self):
        routes = {
            mc_token.PROFILE_URL: lambda body: {"id": "uuid-neu", "name": "NeuName"}
            if "neu-token" in body or "NEU" in body
            else 401,
            mc_token.TOKEN_URL: lambda body: {"access_token": "ms-neu", "refresh_token": "rt-2"},
            mc_token.XBL_URL: lambda body: {"Token": "xbl", "DisplayClaims": {"xui": [{"uhs": "uhs-1"}]}},
            mc_token.XSTS_URL: lambda body: {"Token": "xsts"},
            mc_token.MC_LOGIN_URL: lambda body: {"access_token": "NEU", "expires_in": 86400},
        }
        # Profilprobe: alter Token → 401, frischer Token → Profil. Der Header trägt den Token,
        # deshalb hier über die Authorization-Zeile unterscheiden.
        def opener(req, timeout=None):
            auth = req.headers.get("Authorization", "")
            body = req.data.decode() if req.data else ""
            self.calls.append((req.full_url, auth, body))
            if req.full_url == mc_token.PROFILE_URL:
                if "Bearer NEU" in auth:
                    return FakeResponse({"id": "uuid-neu", "name": "NeuName"})
                raise urllib.error.HTTPError(req.full_url, 401, "denied", {}, io.BytesIO(b"{}"))
            for prefix, handler in routes.items():
                if req.full_url.startswith(prefix):
                    return FakeResponse(handler(body))
            raise AssertionError(req.full_url)

        with mock.patch("urllib.request.urlopen", opener):
            account = mc_token.ensure_account(self.path, log=lambda *_: None)

        self.assertEqual(account["access_token"], "NEU")
        self.assertEqual(account["refresh_token"], "rt-2")
        saved = json.loads(self.path.read_text())
        self.assertEqual(saved["access_token"], "NEU")
        self.assertEqual(saved["refresh_token"], "rt-2")
        self.assertEqual(saved["uuid"], "uuid-neu")
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        joined = " ".join(url for url, _, _ in self.calls)
        self.assertIn("login.microsoftonline.com", joined)
        self.assertIn("user.auth.xboxlive.com", joined)
        self.assertIn("xsts.auth.xboxlive.com", joined)
        self.assertIn("login_with_xbox", joined)
        xsts_body = next(body for url, _, body in self.calls if "xsts.auth.xboxlive.com" in url)
        self.assertEqual(json.loads(xsts_body)["Properties"]["UserTokens"], ["xbl"])
        mc_body = next(body for url, _, body in self.calls if "login_with_xbox" in url)
        self.assertEqual(json.loads(mc_body)["identityToken"], "XBL3.0 x=uhs-1;xsts")

    def test_ohne_refresh_token_klare_meldung(self):
        account = json.loads(self.path.read_text())
        account.pop("refresh_token")
        self.path.write_text(json.dumps(account))
        routes = {mc_token.PROFILE_URL: lambda body: 401}
        with mock.patch("urllib.request.urlopen", fake_urlopen(routes, self.calls)):
            with self.assertRaises(mc_token.TokenError) as ctx:
                mc_token.ensure_account(self.path, log=lambda *_: None)
        self.assertIn("ms_login.py", str(ctx.exception))
        self.assertIn("refresh_token", str(ctx.exception))

    def test_xsts_absage_nennt_grund(self):
        def opener(req, timeout=None):
            if req.full_url == mc_token.PROFILE_URL:
                raise urllib.error.HTTPError(req.full_url, 401, "denied", {}, io.BytesIO(b"{}"))
            if req.full_url == mc_token.TOKEN_URL:
                return FakeResponse({"access_token": "ms-neu", "refresh_token": "rt-2"})
            if req.full_url == mc_token.XBL_URL:
                return FakeResponse({"Token": "xbl", "DisplayClaims": {"xui": [{"uhs": "u"}]}})
            raise urllib.error.HTTPError(req.full_url, 401, "denied", {}, io.BytesIO(b'{"XErr":2148916233}'))

        with mock.patch("urllib.request.urlopen", opener):
            with self.assertRaises(mc_token.TokenError) as ctx:
                mc_token.ensure_account(self.path, log=lambda *_: None)
        self.assertIn("kein Xbox-Konto", str(ctx.exception))


class ProfileTest(unittest.TestCase):
    def test_401_ist_none(self):
        def opener(req, timeout=None):
            raise urllib.error.HTTPError(req.full_url, 401, "denied", {}, io.BytesIO(b"{}"))

        with mock.patch("urllib.request.urlopen", opener):
            self.assertIsNone(mc_token.profile("abgelaufen"))

    def test_netzfehler_wird_nicht_als_abgelaufen_gedeutet(self):
        def opener(req, timeout=None):
            raise urllib.error.URLError("offline")

        with mock.patch("urllib.request.urlopen", opener):
            with self.assertRaises(mc_token.TokenError):
                mc_token.profile("egal")


if __name__ == "__main__":
    unittest.main()
