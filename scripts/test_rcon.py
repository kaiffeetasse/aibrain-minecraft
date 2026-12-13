"""Tests für das Secrets-Laden in scripts/rcon.py (F-081)."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import rcon  # noqa: E402


class LoadSecretsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.NamedTemporaryFile("w", suffix=".env", delete=False)
        self.tmp.write("# Kommentar\n\nAIBRAIN_MC_RCON_HOST=100.1.2.3\n")
        self.tmp.write("AIBRAIN_MC_RCON_PORT=25575\nAIBRAIN_MC_RCON_PASSWORD=geheim\n")
        self.tmp.close()
        self.keys = ["AIBRAIN_MC_RCON_HOST", "AIBRAIN_MC_RCON_PORT", "AIBRAIN_MC_RCON_PASSWORD"]
        self.saved = {key: os.environ.pop(key, None) for key in self.keys}

    def tearDown(self) -> None:
        os.unlink(self.tmp.name)
        for key, value in self.saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def test_fills_unset_names_from_file(self) -> None:
        rcon.load_secrets(self.tmp.name)
        self.assertEqual(os.environ["AIBRAIN_MC_RCON_HOST"], "100.1.2.3")
        self.assertEqual(os.environ["AIBRAIN_MC_RCON_PASSWORD"], "geheim")
        self.assertEqual(rcon.env("AIBRAIN_MC_RCON_PASSWORD"), "geheim")

    def test_existing_environment_wins(self) -> None:
        os.environ["AIBRAIN_MC_RCON_HOST"] = "127.0.0.1"
        rcon.load_secrets(self.tmp.name)
        self.assertEqual(os.environ["AIBRAIN_MC_RCON_HOST"], "127.0.0.1")

    def test_missing_file_is_not_an_error(self) -> None:
        rcon.load_secrets(os.path.join(tempfile.gettempdir(), "gibt-es-nicht.env"))
        self.assertNotIn("AIBRAIN_MC_RCON_HOST", os.environ)

    def test_explicit_legacy_port_wins_over_the_secrets_file(self) -> None:
        """F-101: `AIBRAIN_RCON_PORT=25576` wurde still verworfen, weil der Secrets-Name zuerst kam."""
        rcon.load_secrets(self.tmp.name)
        os.environ["AIBRAIN_RCON_PORT"] = "25576"
        try:
            self.assertEqual(rcon.env("AIBRAIN_MC_RCON_PORT", "AIBRAIN_RCON_PORT"), "25576")
        finally:
            os.environ.pop("AIBRAIN_RCON_PORT", None)
        self.assertEqual(rcon.env("AIBRAIN_MC_RCON_PORT", "AIBRAIN_RCON_PORT"), "25575")

    def test_own_value_beats_a_file_filled_alias_even_in_declared_order(self) -> None:
        """Der Aufrufer-Env gewinnt auch dann, wenn der Secrets-Name in der Liste vorn steht."""
        rcon.load_secrets(self.tmp.name)
        os.environ["AIBRAIN_RCON_HOST"] = "127.0.0.1"
        try:
            self.assertEqual(rcon.env("AIBRAIN_MC_RCON_HOST", "AIBRAIN_RCON_HOST"), "127.0.0.1")
        finally:
            os.environ.pop("AIBRAIN_RCON_HOST", None)


class TargetTest(unittest.TestCase):
    """F-110: lokaler Host ⇒ Dev-`.env`, echter Host ⇒ Prod-Secrets."""

    def setUp(self) -> None:
        self.tmp = tempfile.NamedTemporaryFile("w", suffix=".env", delete=False)
        self.tmp.write("AIBRAIN_RCON_PORT=25576\nAIBRAIN_RCON_PASSWORD=devpass\n")
        self.tmp.close()
        self.keys = ["AIBRAIN_RCON_PORT", "AIBRAIN_RCON_PASSWORD"]
        self.saved = {key: os.environ.pop(key, None) for key in self.keys}

    def tearDown(self) -> None:
        os.unlink(self.tmp.name)
        for key, value in self.saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def test_local_host_reads_the_repo_env(self) -> None:
        _host, port, password = rcon.target("127.0.0.1", None, None, dev_path=self.tmp.name)
        self.assertEqual(port, 25576)
        self.assertEqual(password, "devpass")

    def test_prod_host_never_gets_the_dev_password(self) -> None:
        _host, port, password = rcon.target("100.72.111.97", None, None, dev_path=self.tmp.name)
        self.assertEqual(port, int(rcon.env("AIBRAIN_MC_RCON_PORT", "AIBRAIN_RCON_PORT", default="25575")))
        self.assertEqual(password, rcon.env("AIBRAIN_MC_RCON_PASSWORD", "AIBRAIN_RCON_PASSWORD",
                                            default="aibrain-test"))
        self.assertNotEqual(password, "devpass")

    def test_explicit_values_win_on_a_local_host(self) -> None:
        _host, port, password = rcon.target("127.0.0.1", 25599, "handgesetzt", dev_path=self.tmp.name)
        self.assertEqual((port, password), (25599, "handgesetzt"))

    def test_process_env_beats_the_repo_env(self) -> None:
        os.environ["AIBRAIN_RCON_PASSWORD"] = "ausprozess"
        try:
            _host, _port, password = rcon.target("localhost", None, None, dev_path=self.tmp.name)
            self.assertEqual(password, "ausprozess")
        finally:
            os.environ.pop("AIBRAIN_RCON_PASSWORD", None)


if __name__ == "__main__":
    unittest.main()
