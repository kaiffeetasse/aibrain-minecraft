import hashlib
import socket
import tempfile
import unittest
from pathlib import Path

import server


class Einrichten(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ordner = Path(self.tmp.name) / "testserver"
        self.ordner.mkdir()
        self.inhalt = b"server jar"
        self.sha1 = hashlib.sha1(self.inhalt).hexdigest()

    def test_the_bot_can_join_and_break_blocks_near_spawn(self):
        server.einstellen(self.ordner, port=25565, flach=False, offen=False)
        werte = server.lese(self.ordner / "server.properties")
        self.assertEqual("false", werte["online-mode"])  # der Bot hat kein gekauftes Konto
        self.assertEqual("false", werte["enforce-secure-profile"])
        self.assertEqual("0", werte["spawn-protection"])
        self.assertEqual("127.0.0.1", werte["server-ip"])  # ohne Anmeldung nur von diesem Rechner aus
        self.assertEqual("minecraft\\:normal", werte["level-type"])

    def test_own_settings_stay(self):
        (self.ordner / "server.properties").write_text("motd=Meiner\nonline-mode=true\nlevel-type=minecraft\\:normal\n")
        (self.ordner / "world").mkdir()
        server.einstellen(self.ordner, port=25566, flach=True, offen=True)
        werte = server.lese(self.ordner / "server.properties")
        self.assertEqual("Meiner", werte["motd"])
        self.assertEqual("false", werte["online-mode"])
        self.assertEqual("25566", werte["server-port"])
        self.assertEqual("", werte["server-ip"])
        self.assertEqual("minecraft\\:normal", werte["level-type"])  # die Welt gibt es schon, flach gilt nur fuer neue

    def test_eula_only_with_the_users_word(self):
        self.assertFalse(server.eula(self.ordner, zugestimmt=False))
        self.assertFalse((self.ordner / "eula.txt").exists())
        self.assertTrue(server.eula(self.ordner, zugestimmt=True))
        self.assertTrue(server.eula(self.ordner, zugestimmt=False))  # einmal zugestimmt reicht

    def test_server_jar_from_cache_without_download(self):
        cache = Path(self.tmp.name) / "minecraft-server.jar"
        cache.write_bytes(self.inhalt)
        geladen = []
        jar = server.besorgen(self.ordner, [cache], self.sha1, lambda: geladen.append(1) or b"")
        self.assertEqual(self.inhalt, jar.read_bytes())
        self.assertEqual([], geladen)

    def test_download_is_checked(self):
        jar = server.besorgen(self.ordner, [], self.sha1, lambda: self.inhalt)
        self.assertEqual(self.inhalt, jar.read_bytes())
        (self.ordner / "server.jar").unlink()
        with self.assertRaises(SystemExit):
            server.besorgen(self.ordner, [], self.sha1, lambda: b"etwas anderes")
        self.assertFalse((self.ordner / "server.jar").exists())

    def test_a_wrong_cache_is_ignored(self):
        cache = Path(self.tmp.name) / "minecraft-server.jar"
        cache.write_bytes(b"alt")
        jar = server.besorgen(self.ordner, [cache], self.sha1, lambda: self.inhalt)
        self.assertEqual(self.inhalt, jar.read_bytes())


class Port(unittest.TestCase):
    def test_a_busy_port_takes_the_next_free_one(self):
        """Auf 25565 laeuft oft schon ein anderer Server, etwa eine neuere Version in Docker."""
        with socket.socket() as fremd:
            fremd.bind(("127.0.0.1", 0))
            fremd.listen()
            port = fremd.getsockname()[1]
            self.assertTrue(server.belegt(port))
            frei = server.freier_port(port)
            self.assertNotEqual(port, frei)
            self.assertFalse(server.belegt(frei))


class Java(unittest.TestCase):
    def test_version(self):
        self.assertEqual(21, server.hauptversion('openjdk version "21.0.7" 2025-04-15'))
        self.assertEqual(17, server.hauptversion('openjdk version "17.0.2"'))
        self.assertEqual(8, server.hauptversion('java version "1.8.0_391"'))
        self.assertEqual(0, server.hauptversion("kaputt"))


if __name__ == "__main__":
    unittest.main()
