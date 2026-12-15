#!/usr/bin/env python3
"""Tests fuer den Nachtlauf. Git und Minecraft werden ersetzt."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

import modelle
import nachtlauf


class Night(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (folder / "bericht.md").write_text("# lauf-9")
        self.enterContext(mock.patch.object(nachtlauf, "REPORT", folder / "bericht.md"))
        self.enterContext(mock.patch.object(nachtlauf, "LOCK", folder / "lock"))
        self.classify = self.enterContext(mock.patch.object(modelle, "classify", return_value=("U3", "Sich wehren")))
        self.calls = []

    def fake(self, branch="main", status="", failing=None):
        def run(*command, code=1):
            self.calls.append(" ".join(command))
            if failing and failing in self.calls[-1]:
                raise nachtlauf.Stop("kaputt", code)
            if "--show-current" in command:
                return branch
            if "--porcelain" in command:
                return status
            return "lauf-9: 3 Tode. Erreicht: E1. Tode: fell" if "lauf.py" in self.calls[-1] else ""
        self.enterContext(mock.patch.object(nachtlauf, "run", run))

    def test_measures_commits_and_pushes(self):
        self.fake()
        text = nachtlauf.night()
        self.assertIn("U3 Sich wehren", text)
        self.assertIn("Drachen-Run", text)
        self.assertEqual(self.calls[-1], "git push")
        self.assertIn("git add README.md docs/skilltree", self.calls)

    def test_never_touches_unfinished_work_or_other_branches(self):
        for bad in ({"status": " M body/x.java"}, {"branch": "test"}):
            self.calls.clear()
            self.fake(**bad)
            with self.assertRaises(nachtlauf.Stop):
                nachtlauf.night()
            self.assertFalse([c for c in self.calls if "pull" in c or "lauf.py" in c])

    def test_broken_lab_commits_nothing(self):
        self.fake(failing="lauf.py")
        with self.assertRaises(nachtlauf.Stop) as stop:
            nachtlauf.night()
        self.assertEqual(stop.exception.code, 2)
        self.assertFalse([c for c in self.calls if "commit" in c])

    def test_works_without_a_model(self):
        self.fake()
        self.classify.side_effect = modelle.NoModel("kein Schluessel")
        self.assertIn("nicht eingeordnet", nachtlauf.night())

    def test_only_one_at_a_time(self):
        with nachtlauf.lock():
            self.assertEqual(nachtlauf.main(["--frei"]), 3)
        self.assertEqual(nachtlauf.main(["--frei"]), 0)


if __name__ == "__main__":
    unittest.main()
