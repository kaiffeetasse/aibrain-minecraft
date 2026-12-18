"""Tests fuer das Beenden von Minecraft samt Kindern."""
from __future__ import annotations

import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import spiel
from spiel import Spiel

START = ["java", "Main", "--username", "Bot", "--quickPlayMultiplayer", "127.0.0.1:25571"]


class Beenden(unittest.TestCase):
    def test_returns_only_after_the_whole_group_is_gone(self):
        ordner = tempfile.TemporaryDirectory()
        self.addCleanup(ordner.cleanup)
        pfad = Path(ordner.name)
        self.enterContext(mock.patch.object(spiel.nachtlauf, "LOCK", pfad / "lauf.lock"))
        self.enterContext(mock.patch.object(spiel, "STOPFRIST", 0.2))
        kind = ("import os, signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); "
                "print(os.getpid(), flush=True); time.sleep(60)")
        programm = ["/bin/sh", "-c", f'{os.sys.executable} -c "{kind}" & wait']
        s = Spiel(pfad, "Bot", {}, start=lambda: START, huelle=lambda _: programm)
        self.addCleanup(s.beenden)
        s.beitreten("mc.example")
        pid = s.prozess.pid
        for _ in range(100):
            if s.log.exists() and s.log.read_text().strip():
                break
            time.sleep(0.05)
        s.beenden()
        with self.assertRaises(ProcessLookupError):
            os.killpg(pid, 0)


if __name__ == "__main__":
    unittest.main()
