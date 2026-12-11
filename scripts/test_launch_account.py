#!/usr/bin/env python3
"""Tests für den Token-Vorstart (F-048): toter Token stoppt den Start, gültiger nicht."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from launch_fabric import AccountBlocked, resolve_account  # noqa: E402
from mc_token import TokenError  # noqa: E402


class ResolveAccountTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "account.json"
        self.path.write_text(json.dumps({"name": "SuperAnii", "uuid": "abc", "access_token": "alt"}))

    def tearDown(self):
        self.dir.cleanup()

    def test_toter_token_ohne_refresh_blockiert(self):
        def ensure(_path):
            raise TokenError("kein refresh_token")

        with self.assertRaises(AccountBlocked) as caught:
            resolve_account(self.path, ensure=ensure, profile_fn=lambda token: None)
        text = str(caught.exception)
        self.assertIn("abgelaufen", text)
        self.assertIn("ms_login.py", text)
        self.assertIn("restart aibrain-client", text)

    def test_refresh_fehler_aber_token_gueltig_startet(self):
        def ensure(_path):
            raise TokenError("Microsoft nicht erreichbar")

        account = resolve_account(self.path, ensure=ensure, profile_fn=lambda token: {"id": "abc"})
        self.assertEqual(account["access_token"], "alt")

    def test_netzfehler_bei_der_probe_startet_mit_altem_token(self):
        def ensure(_path):
            raise TokenError("kein refresh_token")

        def profile(_token):
            raise TokenError("Netzwerkfehler zu api.minecraftservices.com")

        account = resolve_account(self.path, ensure=ensure, profile_fn=profile)
        self.assertEqual(account["access_token"], "alt")

    def test_erfolgreicher_refresh_wird_durchgereicht(self):
        fresh = {"name": "SuperAnii", "uuid": "abc", "access_token": "neu"}

        account = resolve_account(self.path, ensure=lambda _path: fresh, profile_fn=lambda token: None)
        self.assertEqual(account["access_token"], "neu")


if __name__ == "__main__":
    unittest.main()
