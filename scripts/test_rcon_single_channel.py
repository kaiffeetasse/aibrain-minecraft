"""F-128: RCON nur über einen Kanal — `console_lock` für Batch-Sitzungen, kein eigener Socket.

Der Befund nennt vier Skripte. Zwei davon (`protocol_probe.py`, `mc_protocol_matrix.py`)
sprechen das Minecraft-Status/Login-Protokoll, nicht RCON — sie sind hier bewusst
ausgenommen, sonst wäre der Test eine Lüge. Die zwei echten RCON-Fälle
(`house_site.py`, `surface_probe.py`) sind umgestellt und werden statisch geprüft,
damit die Klasse nicht zurückkommt.
"""
from __future__ import annotations

import contextlib
import sys
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

import rcon  # noqa: E402

# Skripte, die einen eigenen Socket öffnen dürfen: `rcon.py` ist der Kanal,
# `block_probe.py` hält den Lock als Sitzung (F-126), die zwei Protokoll-Sonden
# sprechen Minecraft-Status/Login (kein RCON, siehe Test darunter), der Test selbst.
ALLOWED = {"rcon.py", "block_probe.py", "protocol_probe.py", "mc_protocol_matrix.py",
           "test_rcon_single_channel.py"}
# RCON-Marker (Handshake). `AIBRAIN_MC_RCON_PASSWORD` steht in vielen Skripten als
# Argument für `rcon.run` — das ist kein eigener Kanal, deshalb zählt nur der Handshake.
MARKERS = ("_pack(1, 3",)


class FakeSock:
    def __init__(self, events: list[str]) -> None:
        self.events = events
        self.sent: list[bytes] = []

    def settimeout(self, _timeout: float) -> None:
        self.events.append("timeout")

    def sendall(self, data: bytes) -> None:
        self.sent.append(data)
        self.events.append("send")

    def __enter__(self):
        return self

    def __exit__(self, *_exc) -> bool:
        self.events.append("close")
        return False


class SessionTest(unittest.TestCase):
    def setUp(self) -> None:
        self.events: list[str] = []
        self.sock = FakeSock(self.events)
        self.auth_seen = 0

        def fake_recv(_sock):
            if self.auth_seen == 0:
                self.auth_seen = 1
                return 1, 0, ""
            return 2, 0, "pong"

        @contextlib.contextmanager
        def recorder(*_args, **_kwargs):
            self.events.append("lock_enter")
            try:
                yield
            finally:
                self.events.append("lock_exit")

        self.patches = [
            mock.patch.object(rcon, "console_lock", recorder),
            mock.patch.object(rcon, "target", lambda *a, **k: ("127.0.0.1", 25576, "pw")),
            mock.patch.object(rcon, "_recv", fake_recv),
            mock.patch.object(rcon, "_log_command", lambda _cmd: None),
            mock.patch.object(rcon.socket, "create_connection",
                              lambda *_a, **_k: self.sock),
        ]
        for patch in self.patches:
            patch.start()

    def tearDown(self) -> None:
        for patch in reversed(self.patches):
            patch.stop()

    def test_session_holds_the_lock_for_its_whole_life(self):
        with rcon.session() as console:
            self.assertEqual(self.events, ["lock_enter", "timeout", "send"])
            self.assertEqual(console.run("list"), "pong")
            self.assertEqual(console.run("difficulty"), "pong")
            self.assertNotIn("lock_exit", self.events)
        # Socket schließt vor dem Lock (verschachtelt) — der Lock hält den Kanal länger.
        self.assertEqual(self.events[-2:], ["close", "lock_exit"])

    def test_session_refuses_a_bad_password(self):
        with mock.patch.object(rcon, "_recv", lambda _sock: (-1, 0, "")):
            with self.assertRaises(PermissionError):
                with rcon.session():
                    pass
        self.assertIn("lock_exit", self.events)  # Lock wird auch im Fehlerfall frei


class HouseSiteTest(unittest.TestCase):
    def test_rcon_send_goes_through_rcon_run(self):
        import house_site

        calls: list[tuple] = []
        targets: list[object] = []

        def fake_target(host=None):
            targets.append(host)
            return "100.72.111.97", 25575, "pw"

        with mock.patch.object(house_site.rcon, "target", fake_target), \
             mock.patch.object(house_site.rcon, "env", lambda *names, **kw: ""):
            with mock.patch.object(house_site.rcon, "run",
                                   lambda *args: calls.append(args) or "ok"):
                self.assertEqual(house_site.rcon_send(["list", "difficulty"]), ["ok", "ok"])
        self.assertEqual(targets, [None])
        self.assertEqual(calls, [("100.72.111.97", 25575, "pw", "list"),
                                 ("100.72.111.97", 25575, "pw", "difficulty")])


class NoRawRconSocketTest(unittest.TestCase):
    def test_only_allowed_scripts_open_their_own_socket(self):
        offenders = {}
        for path in sorted(SCRIPTS.glob("*.py")):
            if path.name in ALLOWED:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            if "socket.create_connection" in text:
                offenders[path.name] = "eigener Socket"
            hits = [marker for marker in MARKERS if marker in text]
            if hits:
                offenders[path.name] = hits
        self.assertEqual(offenders, {}, f"eigener RCON-Kanal statt console_lock: {offenders}")

    def test_block_probe_session_keeps_the_lock(self):
        text = (SCRIPTS / "block_probe.py").read_text(encoding="utf-8", errors="replace")
        self.assertIn("rcon.console_lock()", text)

    def test_protocol_probes_are_not_rcon(self):
        # Belegt die Ausnahme im Test selbst: diese zwei Dateien sprechen kein RCON.
        for name in ("protocol_probe.py", "mc_protocol_matrix.py"):
            text = (SCRIPTS / name).read_text(encoding="utf-8", errors="replace")
            for marker in MARKERS:
                self.assertNotIn(marker, text, name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
