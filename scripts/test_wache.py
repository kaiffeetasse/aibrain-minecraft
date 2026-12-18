#!/usr/bin/env python3
"""Tests fuer die Git-Hooks. Mit echtem Git in einem leeren Ordner, ohne Minecraft."""
from __future__ import annotations

import hashlib
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import wache


class Secrets(unittest.TestCase):
    def diff(self, *lines):
        return "+++ b/x.py\n" + "\n".join("+" + line for line in lines)

    def test_finds_tokens_addresses_and_mails(self):
        word = {hashlib.sha256(b"beispielfirma").hexdigest()}
        with mock.patch.object(wache, "WORDS", word):
            found = wache.secrets(self.diff("token = 'ghp_" + "a" * 36 + "'", "host = '192.168.1.20'",
                                            "mail = 'jemand@gmail.com'", "server = 'mc.Beispielfirma.de'"))
        self.assertEqual(found, ["x.py: Adresse im Heimnetz", "x.py: E-Mail-Adresse", "x.py: Firmenname",
                                 "x.py: GitHub-Token", "x.py: IP-Adresse"])

    def test_leaves_normal_code_alone(self):
        self.assertEqual(wache.secrets(self.diff(
            "version = '1.21.1'", "@Override", "author = 'kaiffeetasse <qyp@web.de>'",
            "Co-Authored-By: Claude <noreply@anthropic.com>", "user.email=test@example.invalid",
            "url = 'http://127.0.0.1:8080'", "--server 192.0.2.5", "@AGENTS.md")), [])

    def test_removed_lines_do_not_count(self):
        self.assertEqual(wache.secrets("+++ b/x.py\n-host = '192.168.1.20'"), [])


class Hook(unittest.TestCase):
    def test_check_runs_without_the_hooks_git_variables(self):
        with mock.patch.dict("os.environ", {"GIT_DIR": "/echt/.git", "GIT_INDEX_FILE": "x", "HOME": "/h"}), \
                mock.patch("subprocess.run", return_value=mock.Mock(returncode=0)) as run:
            wache.check()
        env = run.call_args.kwargs["env"]
        self.assertNotIn("GIT_DIR", env)
        self.assertNotIn("GIT_INDEX_FILE", env)
        self.assertEqual(env["HOME"], "/h")


class Repo(unittest.TestCase):
    def setUp(self):
        self.repo = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.object(wache, "REPO", self.repo))
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "kaiffeetasse")
        self.git("config", "user.email", "qyp@web.de")
        self.write("body/src/A.java", "class A {}")
        self.write("docs/x.md", "x")
        self.base = self.commit("start")
        self.git("update-ref", "refs/remotes/origin/main", self.base)

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.repo, check=True, capture_output=True, text=True).stdout.strip()

    def write(self, path, text):
        (self.repo / path).parent.mkdir(parents=True, exist_ok=True)
        (self.repo / path).write_text(text)

    def commit(self, message):
        self.git("add", ".")
        self.git("-c", "core.hooksPath=/dev/null", "commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def push(self, local, remote_ref="refs/heads/main"):
        wache.push([f"refs/heads/main {local} {remote_ref} {self.base}"], quick_check=lambda: None)


class Commit(Repo):
    def test_wrong_author_is_refused(self):
        self.git("config", "user.email", "jemand@example.com")
        with self.assertRaisesRegex(wache.Refused, "Autor"):
            wache.commit()

    def test_env_file_is_refused(self):
        self.write(".env", "KEY=1")
        self.git("add", ".env")
        with self.assertRaisesRegex(wache.Refused, ".env"):
            wache.commit()

    def test_secret_in_staged_line_is_refused(self):
        self.write("brain/x.py", "HOST = '10.0.0.7'\n")
        self.git("add", "brain/x.py")
        with self.assertRaisesRegex(wache.Refused, "Heimnetz"):
            wache.commit()

    def test_clean_commit_passes(self):
        self.write("brain/x.py", "x = 1\n")
        self.git("add", "brain/x.py")
        wache.commit()


class Ci(Repo):
    def test_clean_commits_pass(self):
        self.write("brain/x.py", "x = 1\n")
        self.assertEqual(wache.ci(self.base, self.commit("gut")), [])

    def test_commit_without_hooks_is_found(self):
        self.git("config", "user.email", "jemand@example.com")
        self.write("brain/x.py", "HOST = '192.168.0.9'\n")
        self.write(".env", "KEY=1")
        found = wache.ci(self.base, self.commit("ohne Hooks"))
        self.assertTrue(any("Autor" in f for f in found), found)
        self.assertTrue(any(".env" in f for f in found), found)
        self.assertTrue(any("Heimnetz" in f for f in found), found)

    def test_unknown_before_checks_only_the_last_commit(self):
        self.write("brain/x.py", "x = 1\n")
        self.assertEqual(wache.ci(wache.ZERO, self.commit("neu")), [])


class Push(Repo):
    def test_only_main(self):
        with self.assertRaisesRegex(wache.Refused, "Nur main"):
            self.push(self.base, "refs/heads/test")

    def test_docs_need_no_lab(self):
        self.write("docs/x.md", "y")
        self.write("body/README.md", "neu")
        self.push(self.commit("docs"))

    def test_body_needs_green_lab(self):
        self.write("body/src/A.java", "class A { int x; }")
        local = self.commit("feat")
        with self.assertRaisesRegex(wache.Refused, "--labor gruen"):
            self.push(local)

    def test_stamp_allows_exactly_that_state(self):
        self.write("body/src/A.java", "class A { int x; }")
        wache.stempel()
        local = self.commit("feat")
        self.push(local)
        self.write("body/src/A.java", "class A { int y; }")  # nach dem Labor noch geaendert
        with self.assertRaisesRegex(wache.Refused, "A.java"):
            self.push(self.commit("noch was"))

    def test_deleted_file_must_be_gone_in_lab_too(self):
        wache.stempel()
        (self.repo / "body/src/A.java").unlink()
        with self.assertRaisesRegex(wache.Refused, "A.java"):
            self.push(self.commit("weg"))

    def test_changes_of_others_are_left_to_ci(self):
        self.write("body/src/B.java", "class B {}")  # von einem anderen, schon auf origin
        self.base = self.commit("anderer")
        (self.repo / "body/src/B.java").unlink()  # im eigenen Labor war B noch nicht da
        self.write("body/src/A.java", "class A { int x; }")
        wache.stempel()
        self.git("checkout", "--", "body/src/B.java")  # nach pull --rebase
        self.push(self.commit("meins"))


if __name__ == "__main__":
    unittest.main()
