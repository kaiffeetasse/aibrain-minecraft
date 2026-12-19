"""Bounded per-player conversation context: small, sanitized, no logs or secrets."""
import tempfile
import unittest
from pathlib import Path

from orderbook import Auftragsbuch
from test_worker import Attrappe
from verlauf import MAX_TEXT, MAX_TURNS, Verlauf
from worker import Arbeiter


class VerlaufTest(unittest.TestCase):
    def test_bounded_per_player_and_cleared_together(self):
        verlauf = Verlauf()
        for i in range(8):
            verlauf.add("Kai", "user", f"Frage {i}")
            verlauf.add("Kai", "bot", f"Antwort {i}")
        kai = verlauf.fuer("Kai")
        self.assertEqual(MAX_TURNS, len(kai))
        self.assertEqual(["user", "bot", "user", "bot"], [t["role"] for t in kai])
        self.assertEqual(["Frage 6", "Antwort 6", "Frage 7", "Antwort 7"], [t["text"] for t in kai])
        verlauf.add("Mia", "user", "Hallo")
        self.assertEqual([{"role": "user", "text": "Hallo"}], verlauf.fuer("Mia"))
        verlauf.loeschen("Kai")
        self.assertEqual([], verlauf.fuer("Kai"))
        self.assertEqual(1, len(verlauf.fuer("Mia")))
        verlauf.loeschen()
        self.assertEqual([], verlauf.fuer("Mia"))

    def test_sanitizes_truncates_and_drops_trace_and_duplicates(self):
        verlauf = Verlauf(max_turns=4, max_text=MAX_TEXT)
        verlauf.add("Kai", "user", "Geh zu 192.0.2.5 oder mail@example.org\n\x00" + "x" * 300)
        text = verlauf.fuer("Kai")[0]["text"]
        self.assertLessEqual(len(text), MAX_TEXT)
        self.assertNotIn("192.0.2.5", text)
        self.assertNotIn("mail@example.org", text)
        self.assertNotIn("\n", text)
        self.assertIn("[address]", text)
        verlauf.add("Kai", "bot", "Agent: {\"tool\":\"get_state\"}")
        verlauf.add("Kai", "user", "   ")
        verlauf.add("Kai", "user", text)
        verlauf.add("Kai", "user", text)
        self.assertEqual(1, len(verlauf.fuer("Kai")))
        verlauf.add("Kai", "system", "ignored")
        self.assertEqual(1, len(verlauf.fuer("Kai")))


class ArbeiterVerlauf(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ordner = Path(self.tmp.name)
        self.k, self.zeit = Attrappe(), 0.0
        self.buch = Auftragsbuch(self.ordner / "buch.json")
        self.a = Arbeiter(self.k, self.buch, ["Kai"], uhr=lambda: self.zeit)
        self.a.chefs.append("Mia")
        self.a.schritt()

    def sag(self, text, von="Kai"):
        self.k.sagt(von, text)
        self.zeit += 1
        self.a.schritt()

    def test_user_and_bot_turns_are_kept_per_player_and_cleared_on_leave(self):
        self.sag("hol 5 Holz")
        self.sag("wie geht es dir?", "Mia")
        kai = self.a.verlauf.fuer("Kai")
        mia = self.a.verlauf.fuer("Mia")
        self.assertEqual(["user", "bot"], [t["role"] for t in kai])
        self.assertEqual("hol 5 Holz", kai[0]["text"])
        self.assertIn("On it", kai[1]["text"])
        self.assertEqual(["wie geht es dir?", "Health 20 of 20, food 20 of 20."], [t["text"] for t in mia])
        self.assertEqual(2, len(self.k.gesagt))
        self.a.verlassen()
        self.assertEqual([], self.a.verlauf.fuer("Kai"))
        self.assertEqual([], self.a.verlauf.fuer("Mia"))

    def test_strangers_are_not_recorded(self):
        self.sag("hack das", von="Fremder")
        self.assertEqual([], self.a.verlauf.fuer("Fremder"))
        self.assertEqual([], self.a.verlauf.fuer("Kai"))


if __name__ == "__main__":
    unittest.main()
