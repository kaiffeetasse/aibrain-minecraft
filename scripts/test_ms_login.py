"""Tests für scripts/ms_login.py — Device-Code gegen den Live-v1-Endpunkt.

Fehlerklasse (LEARNINGS 11.12.): ein Client, der nur am v1-Endpunkt existiert, wird
an v2.0 mit AADSTS700016 abgewiesen; darum prüfen die Tests Endpunkt und Grant.
"""

from __future__ import annotations

import unittest

import ms_login


class StartFlowTest(unittest.TestCase):
    def test_start_uses_live_endpoint_and_device_grant(self):
        seen = {}

        def fake(url, payload, timeout=20):
            seen.update(url=url, payload=payload)
            return 200, {"device_code": "dc", "user_code": "ABCD-1234",
                         "verification_uri": "https://www.microsoft.com/link",
                         "expires_in": 900, "interval": 5}

        flow = ms_login.start_device_flow("00000000402b5328", request=fake)
        self.assertEqual(seen["url"], "https://login.live.com/oauth20_connect.srf")
        self.assertEqual(seen["payload"]["response_type"], "device_code")
        self.assertEqual(seen["payload"]["client_id"], "00000000402b5328")
        self.assertIn("XboxLive.signin", seen["payload"]["scope"])
        self.assertEqual(flow["user_code"], "ABCD-1234")
        self.assertEqual(flow["interval"], 5)

    def test_start_rejects_unauthorized_client(self):
        def fake(url, payload, timeout=20):
            return 400, {"error": "unauthorized_client",
                         "error_description": "AADSTS700016: Application with identifier ... not found"}

        with self.assertRaises(ms_login.LoginError) as caught:
            ms_login.start_device_flow(request=fake)
        self.assertIn("AADSTS700016", str(caught.exception))


class PollTest(unittest.TestCase):
    def test_pending_then_done(self):
        answers = [
            (400, {"error": "authorization_pending"}),
            (200, {"access_token": "ms-at", "refresh_token": "rt"}),
        ]
        calls = []

        def fake(url, payload, timeout=20):
            calls.append((url, payload))
            return answers.pop(0)

        flow = {"device_code": "dc", "user_code": "u", "verification_uri": "v",
                "expires_in": 60, "interval": 2}
        token = ms_login.wait_for_token(flow, request=fake, sleep=lambda s: None, log=lambda *a: None)
        self.assertEqual(token["access_token"], "ms-at")
        self.assertEqual(calls[0][0], "https://login.live.com/oauth20_token.srf")
        self.assertEqual(calls[0][1]["grant_type"], "urn:ietf:params:oauth:grant-type:device_code")

    def test_expired_code_raises(self):
        def fake(url, payload, timeout=20):
            return 400, {"error": "expired_token"}

        flow = {"device_code": "dc", "user_code": "u", "verification_uri": "v",
                "expires_in": 60, "interval": 2}
        with self.assertRaises(ms_login.LoginError):
            ms_login.wait_for_token(flow, request=fake, sleep=lambda s: None, log=lambda *a: None)

    def test_consent_denied_reports_reason(self):
        def fake(url, payload, timeout=20):
            return 400, {"error": "access_denied", "error_description": "Nutzer hat abgelehnt"}

        flow = {"device_code": "dc", "user_code": "u", "verification_uri": "v",
                "expires_in": 60, "interval": 2}
        with self.assertRaises(ms_login.LoginError) as caught:
            ms_login.wait_for_token(flow, request=fake, sleep=lambda s: None, log=lambda *a: None)
        self.assertIn("abgelehnt", str(caught.exception))


class AccountFileTest(unittest.TestCase):
    def test_written_file_points_at_v1_token_url(self):
        import json
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp:
            ms_login.OUT = Path(tmp) / "acc.json"
            path = ms_login.write_account(
                {"mc_access_token": "mc-at", "refresh_token": "rt"},
                {"name": "SuperAnii", "id": "uuid-1"},
            )
            data = json.loads(path.read_text())
            self.assertEqual(data["access_token"], "mc-at")
            self.assertEqual(data["refresh_token"], "rt")
            self.assertEqual(data["client_id"], "00000000402b5328")
            self.assertEqual(data["token_url"], "https://login.live.com/oauth20_token.srf")
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()
