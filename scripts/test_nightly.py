#!/usr/bin/env python3
"""Tests fuer den Nachtrun. Git und Minecraft werden ersetzt."""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import models
import nightly


class Night(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (folder / "report.md").write_text("# run-9")
        self.enterContext(mock.patch.object(nightly, "REPORT", folder / "report.md"))
        self.enterContext(mock.patch.object(nightly, "LOCK", folder / "lock"))
        self.classify = self.enterContext(mock.patch.object(models, "classify",
                                                              return_value=("U3", "Defend yourself even when eating")))
        self.calls = []

    def fake(self, branch="main", status="", failing=None):
        def run(*command, code=1):
            self.calls.append(" ".join(command))
            if failing and failing in self.calls[-1]:
                raise nightly.Stop("kaputt", code)
            if "--show-current" in command:
                return branch
            if "--porcelain" in command:
                return status
            return "run-9: 3 Deaths. Reached: E1. Deaths: fell" if "run.py" in self.calls[-1] else ""
        self.enterContext(mock.patch.object(nightly, "run", run))

    def test_measures_commits_and_pushes(self):
        self.fake()
        text = nightly.night()
        self.assertIn("U3 Defend yourself even when eating", text)
        self.assertIn("Dragon Run", text)
        self.assertEqual(self.calls[-1], "git push")
        self.assertIn("git add README.md docs/skilltree docs/runs/run-9.md", self.calls)

    def test_never_touches_unfinished_work_or_other_branches(self):
        for bad in ({"status": " M body/x.java"}, {"branch": "test"}):
            self.calls.clear()
            self.fake(**bad)
            with self.assertRaises(nightly.Stop):
                nightly.night()
            self.assertFalse([c for c in self.calls if "pull" in c or "run.py" in c])

    def test_broken_lab_commits_nothing(self):
        self.fake(failing="run.py")
        with self.assertRaises(nightly.Stop) as stop:
            nightly.night()
        self.assertEqual(stop.exception.code, 2)
        self.assertFalse([c for c in self.calls if "commit" in c])

    def test_failed_push_leaves_a_clean_tree(self):
        self.fake(failing="git push")
        with self.assertRaises(nightly.Stop):
            nightly.night()
        self.assertEqual(self.calls.count("git push"), 3)
        self.assertEqual(self.calls[-1], "git reset --keep HEAD~1")

    def test_works_without_a_model(self):
        self.fake()
        self.classify.side_effect = models.NoModel("kein Schluessel")
        self.assertIn("not classified", nightly.night())

    def test_only_one_at_a_time(self):
        with nightly.lock():
            self.assertEqual(nightly.main(["--free"]), 3)
        self.assertEqual(nightly.main(["--free"]), 0)


class TwoMachines(unittest.TestCase):
    """Mit echtem Git: ein anderer Rechner traegt waehrend des Nachtlaufs selbst einen Lauf ein."""

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        seed = self.folder / "seed"
        for name in ("README.md", "docs/skilltree", "scripts/skilltree.py", "body/lab/run.py", "body/lab/world.py"):
            source, target = nightly.REPO / name, seed / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(source, target) if source.is_dir() else shutil.copy(source, target)
        (seed / ".gitignore").write_text("body/run\n__pycache__\n")
        self.git(seed, "init", "-q", "-b", "main")
        self.git(seed, "add", ".")
        self.git(seed, "commit", "-q", "-m", "start")
        self.git(self.folder, "clone", "-q", "--bare", "seed", "origin")
        self.other, self.mine = self.folder / "other", self.folder / "mine"
        for clone in (self.other, self.mine):
            self.git(self.folder, "clone", "-q", "origin", clone.name)
            self.git(clone, "config", "user.name", "test")
            self.git(clone, "config", "user.email", "test@example.invalid")
        self.before = len(self.runs(seed))
        self.enterContext(mock.patch.object(nightly, "REPO", self.mine))
        self.enterContext(mock.patch.object(nightly, "REPORT", self.mine / "body/run/full/report.md"))
        self.enterContext(mock.patch.object(models, "classify", return_value=None))

    @staticmethod
    def git(folder, *command):
        identity = ("-c", "user.name=test", "-c", "user.email=test@example.invalid")
        return subprocess.run(["git", *identity, *command], cwd=folder, check=True, capture_output=True, text=True).stdout

    @staticmethod
    def runs(folder):
        return json.loads((folder / "docs/skilltree/runs.json").read_text(encoding="utf-8"))

    def measured(self, clone, end):
        out = clone / "body/run/full"
        out.mkdir(parents=True, exist_ok=True)
        last = self.runs(clone)[-1]
        number = int(last["id"].split("-")[1]) + 1
        (out / "entry.json").write_text(json.dumps({**last, "id": f"run-{number}", "end": end}))
        (out / "report.md").write_text(f"# run-{number}: {end}")

    def other_machine_pushes(self):
        self.git(self.other, "pull", "-q")
        self.measured(self.other, "Run from the other machine")
        subprocess.run(["python3", "body/lab/run.py", "--enter"], cwd=self.other, check=True, capture_output=True)
        self.git(self.other, "commit", "-q", "-am", "run: other")
        self.git(self.other, "push", "-q")

    def night(self, before_push=lambda: None):
        real = nightly.run

        def run(*command, code=1):
            if "gradlew" in command[0]:
                return ""
            if "run.py" in " ".join(command) and "--enter" not in command:  # das Spiel selbst
                self.measured(self.mine, "Nightly run")
                self.other_machine_pushes()
                return ""
            if command == ("git", "push"):
                before_push()
            return real(*command, code=code)
        with mock.patch.object(nightly, "run", run):
            return nightly.night()

    def check(self, others):
        self.git(self.other, "pull", "-q")
        new = self.runs(self.other)[self.before:]
        self.assertEqual([r["end"] for r in new], ["Run from the other machine"] * others + ["Nightly run"])
        self.assertEqual(len({r["id"] for r in self.runs(self.other)}), self.before + others + 1)
        self.assertEqual(self.git(self.mine, "status", "--porcelain", "--branch").strip(), "## main...origin/main")
        return new[-1]["id"]

    def test_both_runs_are_kept(self):
        text = self.night()
        number = self.check(others=1)
        self.assertTrue(text.startswith(number), text)
        self.assertIn(number, nightly.REPORT.read_text())

    def test_tries_again_when_the_push_comes_too_late(self):
        late = [self.other_machine_pushes]
        self.night(before_push=lambda: late and late.pop()())
        self.check(others=2)


if __name__ == "__main__":
    unittest.main()
