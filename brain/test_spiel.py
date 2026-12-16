"""Beitreten und Verlassen. Minecraft ist hier ein kleines Python-Programm, das nur wartet."""
import json
import os
import socket
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import spiel
from spiel import Geht_nicht, Spiel

START = ["java", "-Dbody.lab=true", "Main", "--username", "LabBot", "--quickPlayMultiplayer", "127.0.0.1:25571"]
WARTET = [sys.executable, "-c", "import time; print('da', flush=True); time.sleep(60)"]
STUERZT_AB = [sys.executable, "-c", "print('kaputt')"]


class Fall(unittest.TestCase):
    def setUp(self):
        ordner = tempfile.TemporaryDirectory()
        self.addCleanup(ordner.cleanup)
        self.ordner, self.zeit, self.programm, self.befehle = Path(ordner.name), 0.0, WARTET, []
        self.enterContext(mock.patch.object(spiel.nachtlauf, "LOCK", self.ordner / "lauf.lock"))
        self.neu()

    def neu(self):
        self.s = Spiel(self.ordner, "Blockmate", {}, start=lambda: START, uhr=lambda: self.zeit, huelle=self.huelle)
        self.addCleanup(self.s.beenden)

    def huelle(self, befehl):
        self.befehle.append(befehl)
        return self.programm

    def takt(self, im_spiel=False, sekunden=0.0):
        self.zeit += sekunden
        self.s.takt(im_spiel)

    def warte_auf_ende(self):
        self.s.prozess.wait(10)


class Beitreten(Fall):
    def test_join_and_leave(self):
        self.assertEqual("aus", self.s.stand()["stand"])
        self.s.beitreten("mc.example:25566")
        self.assertEqual(("startet", "mc.example:25566"), (self.s.stand()["stand"], self.s.stand()["server"]))
        self.assertIn("mc.example:25566", self.befehle[0])
        self.assertNotIn("-Dbody.lab=true", self.befehle[0])
        self.takt(im_spiel=True)
        self.assertEqual("drin", self.s.stand()["stand"])
        prozess = self.s.prozess
        self.s.verlassen()
        self.assertIsNotNone(prozess.poll())
        self.assertEqual("aus", self.s.stand()["stand"])
        self.takt(sekunden=999)
        self.assertEqual("aus", self.s.stand()["stand"])

    def test_only_one_at_a_time(self):
        self.s.beitreten("eins.example")
        with self.assertRaises(Geht_nicht):
            self.s.beitreten("zwei.example")
        self.assertEqual("eins.example", self.s.stand()["server"])

    def test_nonsense_address(self):
        for adresse in ("", "-Dx=y", "a b", "http://x", "x:99999", "x:0", "x;rm", "a" * 300, None, 5):
            with self.subTest(adresse), self.assertRaises(Geht_nicht):
                self.s.beitreten(adresse)
        self.assertEqual([], self.befehle)

    def test_not_while_a_test_run_is_on(self):
        with spiel.nachtlauf.lock():
            with self.assertRaises(Geht_nicht):
                self.s.beitreten("mc.example")
        self.s.beitreten("mc.example")
        self.assertEqual(3, spiel.nachtlauf.main(["--frei"]))  # und umgekehrt
        self.s.verlassen()
        self.assertEqual(0, spiel.nachtlauf.main(["--frei"]))


class Probleme(Fall):
    def test_never_gets_in(self):
        self.s.beitreten("mc.example")
        self.s.log.write_text("x\n[12:00:00] [Render thread/WARN]: Client disconnected with reason: You are not white-listed on this server!\n")
        self.takt(sekunden=spiel.DRAUSSEN + 1)
        stand = self.s.stand()
        self.assertEqual("fehler", stand["stand"])
        self.assertIn("white-listed", stand["grund"])
        self.assertIsNone(self.s.prozess)
        self.s.beitreten("mc.example")  # noch einmal versuchen geht
        self.assertEqual("startet", self.s.stand()["stand"])

    def verbindet(self):
        self.s.log.write_text("[22:00:27] [Render thread/INFO] (Minecraft) Connecting to mc.example, 25565\n")
        self.takt()

    def test_refused_at_the_door(self):
        """Den Grund schreibt Minecraft hier nicht ins Protokoll, deshalb fragt das Gehirn den Server selbst."""
        for antwort, wort in ((767, "Whitelist"), (None, "nicht erreichbar"), (765, "1.21.1")):
            with self.subTest(antwort), mock.patch.object(spiel, "version", return_value=antwort):
                self.s.beitreten("mc.example")
                self.takt(sekunden=spiel.GEDULD + 1)
                self.assertEqual("startet", self.s.stand()["stand"])  # Minecraft laedt noch
                self.verbindet()
                self.takt(sekunden=spiel.GEDULD + 1)
                self.assertEqual("fehler", self.s.stand()["stand"])
                self.assertIn(wort, self.s.stand()["grund"])

    def test_reconnects_when_the_server_comes_back(self):
        self.s.beitreten("mc.example")
        self.takt(im_spiel=True)
        self.takt(sekunden=1)
        self.takt(sekunden=spiel.GEDULD - 5)
        self.assertEqual(1, len(self.befehle))
        self.takt(sekunden=10)
        self.assertEqual((2, "startet"), (len(self.befehle), self.s.stand()["stand"]))
        self.verbindet()
        self.takt(sekunden=spiel.GEDULD + 1)
        self.assertEqual(3, len(self.befehle))
        with mock.patch.object(spiel, "version", return_value=None):
            self.verbindet()
            self.takt(sekunden=spiel.LANGE_WEG)
        self.assertEqual("fehler", self.s.stand()["stand"])

    def test_asks_the_server_for_its_version(self):
        with socket.create_server(("127.0.0.1", 0)) as server:
            def antworten():
                verbindung, _ = server.accept()
                with verbindung:
                    verbindung.recv(1000)
                    text = json.dumps({"version": {"protocol": 767}, "x": "y" * 300}).encode()
                    inhalt = b"\x00" + spiel._zahl(len(text)) + text
                    verbindung.sendall(spiel._zahl(len(inhalt)) + inhalt)
            threading.Thread(target=antworten, daemon=True).start()
            self.assertEqual(767, spiel.version(f"127.0.0.1:{server.getsockname()[1]}"))
        self.assertIsNone(spiel.version("127.0.0.1:1"))

    def test_a_short_server_restart_is_survived(self):
        self.s.beitreten("mc.example")
        self.takt(im_spiel=True, sekunden=1000)
        self.takt(sekunden=spiel.DRAUSSEN - 10)
        self.assertEqual("startet", self.s.stand()["stand"])
        self.takt(im_spiel=True, sekunden=5)
        self.takt(sekunden=spiel.DRAUSSEN - 10)
        self.assertNotEqual("fehler", self.s.stand()["stand"])

    def test_crash_is_retried_but_not_forever(self):
        self.programm = STUERZT_AB
        self.s.beitreten("mc.example")
        for _ in range(spiel.VERSUCHE + 1):
            if self.s.prozess:
                self.warte_auf_ende()
            self.takt()
        self.assertEqual("fehler", self.s.stand()["stand"])
        self.assertEqual(spiel.VERSUCHE, len(self.befehle))


class Neustart(Fall):
    def test_comes_back_after_a_restart(self):
        self.s.beitreten("mc.example")
        self.s.beenden()
        self.neu()
        self.takt()
        self.assertEqual(("startet", "mc.example"), (self.s.stand()["stand"], self.s.stand()["server"]))

    def test_stays_away_after_leaving(self):
        self.s.beitreten("mc.example")
        self.s.verlassen()
        self.neu()
        self.takt()
        self.assertEqual(("aus", "mc.example"), (self.s.stand()["stand"], self.s.stand()["server"]))

    def test_waits_for_the_test_run_after_a_restart(self):
        self.s.beitreten("mc.example")
        self.s.beenden()
        with spiel.nachtlauf.lock():
            self.neu()
            self.takt()
            self.assertEqual("wartet", self.s.stand()["stand"])
        self.takt(sekunden=1)
        self.assertEqual("startet", self.s.stand()["stand"])

    def test_broken_file(self):
        (self.ordner / "spiel.json").write_text("{kaputt")
        self.neu()
        self.takt()
        self.assertEqual("aus", self.s.stand()["stand"])

    def test_nothing_is_left_running(self):
        """Auch Minecrafts Kinder muessen weg, unter Linux steckt es in xvfb-run."""
        self.programm = ["/bin/sh", "-c", f"{sys.executable} -c 'import os,time; print(os.getpid(), flush=True); time.sleep(60)' & wait"]
        self.s.beitreten("mc.example")
        for _ in range(100):
            if self.s.log.read_text().strip():
                break
            time.sleep(0.05)
        kind = int(self.s.log.read_text())
        self.s.beenden()
        time.sleep(0.2)
        with self.assertRaises(ProcessLookupError):
            os.kill(kind, 0)


if __name__ == "__main__":
    unittest.main()
