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


if __name__ == "__main__":
    unittest.main()
