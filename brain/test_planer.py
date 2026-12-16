import json
import threading
import unittest
from unittest import mock

import planer
from planer import lesen
from verstehen import Etappe

KATALOG = {"log": ["oak_log"], "torch": ["torch"]}


def antwort(**felder):
    return "Gern!\n```json\n" + json.dumps({"etappen": [], "antwort": "", **felder}) + "\n```"


class Lesen(unittest.TestCase):
    def test_valid_plan(self):
        etappen, text = lesen(antwort(etappen=[{"art": "holen", "was": "log", "anzahl": 8},
                                               {"art": "bringen", "was": "log", "anzahl": 8},
                                               {"art": "gehen", "ziel": [1, 64, -3]}, {"art": "kommen"}]), KATALOG)
        self.assertEqual([Etappe("holen", "log", 8), Etappe("bringen", "log", 8, "Spieler"),
                          Etappe("gehen", ziel=[1, 64, -3]), Etappe("kommen", ziel="Spieler")], etappen)

    def test_one_wrong_step_spoils_the_plan(self):
        for falsch in ({"art": "bauen", "was": "haus"}, {"art": "holen", "was": "haus", "anzahl": 1},
                       {"art": "holen", "was": "log", "anzahl": 0}, {"art": "holen", "was": "log", "anzahl": 9999},
                       {"art": "holen", "was": "log", "anzahl": "8"}, {"art": "holen", "was": "log", "anzahl": True},
                       {"art": "gehen", "ziel": "nach Hause"}, {"art": "gehen", "ziel": [1]}, "holen", {}):
            with self.subTest(falsch):
                etappen, text = lesen(antwort(etappen=[{"art": "kommen"}, falsch]), KATALOG)
                self.assertEqual([], etappen)
                self.assertTrue(text)

    def test_no_with_a_reason(self):
        self.assertEqual(([], "Häuser kann ich noch nicht."), lesen(antwort(antwort="Häuser kann ich noch nicht."), KATALOG))

    def test_garbage(self):
        for text in ("", "keine Ahnung", "{kaputt", "[]", '{"etappen": 5}', '{"etappen": null, "antwort": null}'):
            with self.subTest(text):
                etappen, grund = lesen(text, KATALOG)
                self.assertEqual([], etappen)
                self.assertTrue(grund)

    def test_too_many_steps(self):
        self.assertEqual([], lesen(antwort(etappen=[{"art": "kommen"}] * 9), KATALOG)[0])


class Fragen(unittest.TestCase):
    def test_always_answers(self):
        da, ergebnis = threading.Event(), []
        with mock.patch.object(planer, "planen", side_effect=RuntimeError("kein Schluessel")):
            planer.fragen("x", {}, {}, lambda *was: (ergebnis.extend(was), da.set()))
            self.assertTrue(da.wait(5))
        self.assertEqual([], ergebnis[0])
        self.assertTrue(ergebnis[1])


if __name__ == "__main__":
    unittest.main()
