import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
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

    def test_a_set_is_one_step_for_the_model(self):
        teile = [f"iron_{teil}" for teil in ("helmet", "chestplate", "leggings", "boots")]
        plan = antwort(etappen=[{"art": "holen", "was": "iron_armor", "anzahl": 1},
                                {"art": "bringen", "was": "iron_armor", "anzahl": 1}])
        self.assertEqual([Etappe("holen", teil, 1) for teil in teile] + [Etappe("bringen", teil, 1, "Spieler") for teil in teile],
                         lesen(plan, {teil: [teil] for teil in teile})[0])
        self.assertEqual([], lesen(plan, KATALOG)[0])

    def test_he_can_only_bring_what_he_has(self):
        """Sonst stellt der Koerper es dreimal her und die Messung sieht trotzdem nie einen Erfolg."""
        bringen = {"art": "bringen", "was": "log", "anzahl": 8}
        for holen, inventar, gut in (([], {}, False), ([], {"oak_log": 8}, True), ([], {"oak_log": 7}, False),
                                     ([{"art": "holen", "was": "torch", "anzahl": 8}], {}, False),
                                     ([{"art": "holen", "was": "log", "anzahl": 5}], {"oak_log": 3}, True)):
            with self.subTest(holen=holen, inventar=inventar):
                self.assertEqual(gut, bool(lesen(antwort(etappen=[*holen, bringen]), KATALOG, inventar)[0]))


class Fragen(unittest.TestCase):
    def test_always_answers(self):
        da, ergebnis = threading.Event(), []
        with mock.patch.object(planer, "planen", side_effect=RuntimeError("kein Schluessel")):
            planer.fragen("x", {}, {}, lambda *was: (ergebnis.extend(was), da.set()))
            self.assertTrue(da.wait(5))
        self.assertEqual([], ergebnis[0])
        self.assertTrue(ergebnis[1])


class Modellwahl(unittest.TestCase):
    """DeepSeek zuerst, hoechstens bis zum Tagesbudget, sonst die kostenlosen."""

    def setUp(self):
        self.ordner = Path(tempfile.mkdtemp())
        self.anfragen = []
        self.kaputt = set()
        for was in (mock.patch.object(planer.modelle, "LEDGER", self.ordner / "kosten.jsonl"),
                    mock.patch.object(planer, "OPENCODE", self.ordner / "auth.json"),
                    mock.patch.object(planer.modelle, "_key", return_value="frei"),
                    mock.patch.object(planer, "_post", self.post),
                    mock.patch.dict(os.environ, {"DEEPSEEK_API_KEY": "tief"})):
            was.start()
            self.addCleanup(was.stop)

    def post(self, api, schluessel, daten):
        self.anfragen.append((api.split("/")[2], schluessel, daten["model"]))
        if daten["model"] in self.kaputt:
            raise OSError("keine Verbindung")
        return {"choices": [{"message": {"content": antwort(etappen=[{"art": "kommen"}])}}],
                "usage": {"prompt_tokens": 1000, "completion_tokens": 1000}}

    def test_deepseek_first_and_its_cost_is_written_down(self):
        self.assertEqual([Etappe("kommen", ziel="Spieler")], planer.planen("x", KATALOG, {})[0])
        self.assertEqual([("api.deepseek.com", "tief", "deepseek-flash")], self.anfragen)
        self.assertAlmostEqual(0.0015, planer.modelle.spent())

    def test_second_try_then_the_free_ones(self):
        self.kaputt = {"deepseek-flash", planer.DEEPSEEK_OPENROUTER}
        self.assertTrue(planer.planen("x", KATALOG, {})[0])
        self.assertEqual(["deepseek-flash", "deepseek-flash", planer.DEEPSEEK_OPENROUTER, planer.KOSTENLOS[0]], [a[2] for a in self.anfragen])
        self.assertEqual(("openrouter.ai", "frei"), self.anfragen[-1][:2])

    def test_deepseek_over_openrouter_without_its_own_key(self):
        with mock.patch.dict(os.environ, {"DEEPSEEK_API_KEY": ""}):
            self.assertTrue(planer.planen("x", KATALOG, {})[0])
        self.assertEqual([("openrouter.ai", "frei", planer.DEEPSEEK_OPENROUTER)], self.anfragen)
        self.assertGreater(planer.modelle.spent(), 0)

    def test_no_paid_model_once_the_budget_is_gone(self):
        with mock.patch.object(planer.modelle, "BUDGET", 0.0):
            planer.planen("x", KATALOG, {})
        self.assertEqual([planer.KOSTENLOS[0]], [a[2] for a in self.anfragen])

    def test_key_from_opencode(self):
        with mock.patch.dict(os.environ, {"DEEPSEEK_API_KEY": ""}):
            self.assertEqual("", planer.deepseek_schluessel())
            planer.OPENCODE.write_text(json.dumps({"deepseek": {"type": "api", "key": "aus-opencode"}}))
            self.assertEqual("aus-opencode", planer.deepseek_schluessel())
            planer.OPENCODE.write_text("kaputt")
            self.assertEqual("", planer.deepseek_schluessel())

    def test_ready_with_either_key(self):
        self.assertTrue(planer.bereit())
        with mock.patch.object(planer.modelle, "_key", side_effect=planer.modelle.NoModel):
            self.assertTrue(planer.bereit())
            with mock.patch.dict(os.environ, {"DEEPSEEK_API_KEY": ""}):
                self.assertFalse(planer.bereit())


if __name__ == "__main__":
    unittest.main()
