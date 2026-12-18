#!/usr/bin/env python3
"""Tests fuer die Auswahl der Labortests. Offline, ohne Minecraft."""
import os
import socket
import subprocess
import threading
import unittest
from unittest import mock

import build
import lab
import world


class Green(unittest.TestCase):
    def test_only_recorded_and_fully_passed(self):
        tests = {"U1.2": {"passed": 16, "of": 16}, "E8.4": {"passed": 7, "of": 8}, "U1.1": {"passed": 1, "of": 1}}
        self.assertEqual(lab.green(tests), ["U1.2"])

    def again(self, *passed):
        """U12.4 hat zwei Lagen: erst 3 Durchgaenge je Lage, also 6, bei Rot noch einmal 16."""
        with mock.patch.object(lab, "play", side_effect=passed) as play, mock.patch("builtins.print"):
            return lab.still_green("U12.4", 3), [call.args for call in play.call_args_list]

    def test_green_is_played_once(self):
        self.assertEqual(self.again(6), (True, [("U12.4", 3)]))

    def test_one_rare_failure_needs_a_full_clean_repeat(self):
        self.assertEqual(self.again(5, 16), (True, [("U12.4", 3), ("U12.4", 8)]))

    def test_failing_again_is_red(self):
        self.assertFalse(self.again(5, 15)[0])


class PalettePlans(unittest.TestCase):
    """Imported palette/cells fixtures load with the same lab code and need farm materials."""

    def test_imported_house_and_farm_fixtures(self):
        house = build.load("imported_house", "oak")
        farm = build.load("imported_farm", "oak")
        self.assertIn((0, 0, 0), house)
        self.assertIn((2, 7, 4), house)
        need = build.materials(farm)
        self.assertEqual(1, need["water_bucket"])
        self.assertEqual(1, need["wooden_hoe"])
        self.assertEqual(8, need["wheat_seeds"])
        self.assertEqual(1, need["redstone"])
        self.assertGreater(need["dirt"], 0)


class Ports(unittest.TestCase):
    """Nach einem Labortest haelt Minecraft den Port oft noch ein paar Sekunden. CI am 18.12.: der naechste brach ab."""

    def listen(self) -> tuple[socket.socket, int]:
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        sock.listen()
        self.addCleanup(sock.close)
        return sock, sock.getsockname()[1]

    def test_bound_port_blocks_start_even_before_listen(self) -> None:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
            with self.assertRaisesRegex(world.LabError, str(port)):
                world.wait_free([port], 0)

    def test_waits_until_the_last_lab_has_let_go(self) -> None:
        sock, port = self.listen()
        threading.Timer(0.5, sock.close).start()
        world.wait_free([port], 5)

    def test_gives_up_if_another_lab_keeps_running(self) -> None:
        _, port = self.listen()
        with self.assertRaisesRegex(world.LabError, "belegt"):
            world.wait_free([port], 0.5)


class Stop(unittest.TestCase):
    """CI und Mac am 18.12.: das Startskript war weg, Minecraft darunter hielt noch Port und session.lock."""

    def test_waits_for_everything_it_started(self):
        prozess = subprocess.Popen(["sh", "-c", '(trap "" TERM; sleep 1) & exec sleep 30'], start_new_session=True)
        threading.Event().wait(0.3)
        world.stop(prozess, 5)
        with self.assertRaises(ProcessLookupError):
            os.killpg(prozess.pid, 0)  # niemand mehr in der Gruppe

    def test_kills_what_will_not_end(self):
        prozess = subprocess.Popen(["sh", "-c", '(trap "" TERM; sleep 30) & exec sleep 30'], start_new_session=True)
        threading.Event().wait(0.3)
        world.stop(prozess, 0.5)
        with self.assertRaises(ProcessLookupError):
            os.killpg(prozess.pid, 0)

    def test_tolerates_permission_error_while_group_is_disappearing(self):
        prozess = mock.Mock(pid=12345)
        prozess.poll.return_value = -15
        with mock.patch.object(world.os, "killpg", side_effect=[None, PermissionError(), ProcessLookupError()]), \
                mock.patch.object(world.time, "sleep"):
            world.stop(prozess, 5)


if __name__ == "__main__":
    unittest.main()
