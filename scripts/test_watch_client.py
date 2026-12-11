#!/usr/bin/env python3
"""Tests für scripts/watch_client.py (F-017).

Belegt: bei totem Token / Exit 3 wird der Dienst **nicht** neu gestartet, der
Befund wird genau einmal gemeldet; bei gültigem Token startet der Wächter wie
bisher. systemd/HTTP werden gepatcht, `mc_token.py` durch ein Stub-Skript ersetzt.
"""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import watch_client  # noqa: E402


class WatchClientTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.state_file = self.dir / "watch_client.json"
        self.token_script = self.dir / "fake_token.py"
        self._patches = [
            mock.patch.object(watch_client, "STATE_FILE", self.state_file),
            mock.patch.object(watch_client, "TOKEN_SCRIPT", str(self.token_script)),
            mock.patch.object(watch_client, "ACCOUNT", str(self.dir / "account.json")),
        ]
        for p in self._patches:
            p.start()

    def tearDown(self) -> None:
        for p in reversed(self._patches):
            p.stop()
        self.tmp.cleanup()

    def _fake_token(self, rc: int, text: str) -> None:
        self.token_script.write_text(f"import sys\nprint({text!r})\nsys.exit({rc})\n")

    def _run_main(self, *, in_game: bool, unit: str, restart_side_effect=None) -> tuple[int, str]:
        restart = mock.Mock(side_effect=restart_side_effect)
        after = {"inGame": True, "health": 20} if in_game else {"inGame": False, "detail": "no player"}
        buf = io.StringIO()
        with mock.patch.object(watch_client, "state", return_value={}), \
                mock.patch.object(watch_client, "unit_state", return_value=unit), \
                mock.patch.object(watch_client, "restart", restart), \
                mock.patch.object(watch_client, "wait_for_game", return_value=after), \
                redirect_stdout(buf):
            rc = watch_client.main()
        self.restart = restart
        return rc, buf.getvalue()

    def test_token_check_reads_exit_code(self) -> None:
        self._fake_token(1, "ABGELAUFEN: access_token wird abgelehnt (401)")
        ok, detail = watch_client.token_check()
        self.assertFalse(ok)
        self.assertIn("ABGELAUFEN", detail)

    def test_token_check_valid(self) -> None:
        self._fake_token(0, "OK: SuperAnii — Token gültig")
        self.assertEqual(watch_client.token_check(), (True, "Token gültig"))

    def test_block_reason_exit3(self) -> None:
        with mock.patch.object(watch_client, "exec_status", return_value="3"):
            reason = watch_client.block_reason()
        self.assertIn("Exit 3", reason or "")

    def test_block_reason_dead_token(self) -> None:
        self._fake_token(1, "ABGELAUFEN (401), refresh_token: NEIN")
        with mock.patch.object(watch_client, "exec_status", return_value="0"):
            reason = watch_client.block_reason()
        self.assertIn("Microsoft-Token", reason or "")
        self.assertIn("refresh_token: NEIN", reason or "")

    def test_block_reason_none_when_token_ok(self) -> None:
        self._fake_token(0, "OK")
        with mock.patch.object(watch_client, "exec_status", return_value="0"):
            self.assertIsNone(watch_client.block_reason())

    def test_dead_token_no_restart_and_one_report(self) -> None:
        self._fake_token(1, "ABGELAUFEN (401), refresh_token: NEIN")
        with mock.patch.object(watch_client, "exec_status", return_value="3"):
            rc1, out1 = self._run_main(in_game=False, unit="failed")
            rc2, out2 = self._run_main(in_game=False, unit="failed")
        self.assertEqual(rc1, 0)
        self.assertIn("Kein Client-Neustart", out1)
        self.assertIn("ms_login.py", out1)
        self.assertEqual(rc2, 0)
        self.assertEqual(out2, "", "zweiter Lauf mit gleicher Ursache muss schweigen")
        self.restart.assert_not_called()
        self.assertEqual(json.loads(self.state_file.read_text())["reason"].count("Exit 3"), 1)

    def test_valid_token_restarts_as_before(self) -> None:
        self._fake_token(0, "OK")
        with mock.patch.object(watch_client, "exec_status", return_value="0"):
            rc, out = self._run_main(in_game=True, unit="failed")
        self.assertEqual(rc, 0)
        self.restart.assert_called_once()
        self.assertIn("neu gestartet", out)

    def test_in_game_is_silent(self) -> None:
        buf = io.StringIO()
        with mock.patch.object(watch_client, "state", return_value={"inGame": True, "health": 20}), \
                redirect_stdout(buf):
            self.assertEqual(watch_client.main(), 0)
        self.assertEqual(buf.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
