import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import planner
from planner import lesen
from understand import Etappe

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

    def test_sleep_is_a_valid_stage(self):
        etappen, text = lesen(antwort(etappen=[{"art": "schlafen"}]), KATALOG)
        self.assertEqual([Etappe("schlafen")], etappen, text)

    def test_equipment_stages_are_valid(self):
        etappen, text = lesen(antwort(etappen=[{"art": "anziehen"}, {"art": "halten", "was": "torch"},
                                               {"art": "ausziehen", "was": "helmet"}]), KATALOG)
        self.assertEqual([Etappe("anziehen"), Etappe("halten", "torch"), Etappe("ausziehen", "helmet")], etappen, text)
        self.assertEqual([], lesen(antwort(etappen=[{"art": "ausziehen", "was": "sword"}]), KATALOG)[0])

    def test_dig_fill_stages_are_valid(self):
        ver = {"dirt": ["dirt"]}
        etappen, text = lesen(antwort(etappen=[{"art": "loch", "anzahl": 3}, {"art": "wegraeumen"},
                                               {"art": "fuellen", "was": "dirt"}]), ver)
        self.assertEqual([Etappe("loch", anzahl=3), Etappe("wegraeumen", "stone", 1), Etappe("fuellen", "dirt", 1)], etappen, text)

    def test_field_stages_are_valid(self):
        ver = {"wheat": ["wheat"], "wheat_seeds": ["wheat_seeds"]}
        etappen, text = lesen(antwort(etappen=[{"art": "ernten", "was": "wheat", "anzahl": 1},
                                               {"art": "saen", "was": "wheat_seeds", "anzahl": 1}]), ver)
        self.assertEqual([Etappe("ernten", "wheat", 1), Etappe("saen", "wheat_seeds", 1)], etappen, text)

    def test_jump_is_a_valid_stage(self):
        etappen, text = lesen(antwort(etappen=[{"art": "springen"}]), KATALOG)
        self.assertEqual([Etappe("springen")], etappen, text)

    def test_go_to_animal_is_a_valid_stage(self):
        etappen, text = lesen(antwort(etappen=[{"art": "hintier", "was": "cow"}]), KATALOG)
        self.assertEqual([Etappe("hintier", "cow")], etappen, text)
        self.assertEqual([], lesen(antwort(etappen=[{"art": "hintier", "was": "player"}]), KATALOG)[0])

    def test_kill_is_a_valid_stage(self):
        katalog = {**KATALOG, "kw": ["kw"]}
        etappen, text = lesen(antwort(etappen=[{"art": "toeten", "was": "cow", "anzahl": 2}]), katalog)
        self.assertEqual([Etappe("toeten", "cow", 2)], etappen, text)
        self.assertEqual([], lesen(antwort(etappen=[{"art": "toeten", "was": "player", "anzahl": 1}]), katalog)[0])
        self.assertEqual([], lesen(antwort(etappen=[{"art": "toeten", "was": "cow", "anzahl": 0}]), katalog)[0])

    def test_place_is_a_valid_stage(self):
        etappen, text = lesen(antwort(etappen=[{"art": "platzieren", "was": "torch"}]), KATALOG)
        self.assertEqual([Etappe("platzieren", "torch")], etappen, text)
        self.assertEqual([], lesen(antwort(etappen=[{"art": "platzieren", "was": "nope"}]), KATALOG)[0])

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
        with mock.patch.object(planner, "planen", side_effect=RuntimeError("kein Schluessel")):
            planner.fragen("x", {}, {}, lambda *was: (ergebnis.extend(was), da.set()))
            self.assertTrue(da.wait(5))
        self.assertEqual([], ergebnis[0])
        self.assertTrue(ergebnis[1])


class Modellwahl(unittest.TestCase):
    """DeepSeek zuerst, bei gesetztem Tageslimit nur bis dahin, sonst die kostenlosen."""

    def setUp(self):
        self.ordner = Path(tempfile.mkdtemp())
        self.anfragen = []
        self.kaputt = set()
        for was in (mock.patch.object(planner.models, "LEDGER", self.ordner / "kosten.jsonl"),
                    mock.patch.object(planner, "OPENCODE", self.ordner / "auth.json"),
                    mock.patch.object(planner.models, "_key", return_value="frei"),
                    mock.patch.object(planner, "_post", self.post),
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
        self.assertEqual([Etappe("kommen", ziel="Spieler")], planner.planen("x", KATALOG, {})[0])
        self.assertEqual([("api.deepseek.com", "tief", "deepseek-flash")], self.anfragen)
        self.assertAlmostEqual(0.0015, planner.models.spent())

    def test_second_try_then_the_free_ones(self):
        self.kaputt = {"deepseek-flash", planner.DEEPSEEK_OPENROUTER}
        self.assertTrue(planner.planen("x", KATALOG, {})[0])
        self.assertEqual(["deepseek-flash", "deepseek-flash", planner.DEEPSEEK_OPENROUTER, planner.KOSTENLOS[0]], [a[2] for a in self.anfragen])
        self.assertEqual(("openrouter.ai", "frei"), self.anfragen[-1][:2])

    def test_deepseek_over_openrouter_without_its_own_key(self):
        with mock.patch.dict(os.environ, {"DEEPSEEK_API_KEY": ""}):
            self.assertTrue(planner.planen("x", KATALOG, {})[0])
        self.assertEqual([("openrouter.ai", "frei", planner.DEEPSEEK_OPENROUTER)], self.anfragen)
        self.assertGreater(planner.models.spent(), 0)

    def test_no_paid_model_once_the_budget_is_gone(self):
        with mock.patch.object(planner.models, "BUDGET", 0.0):
            planner.planen("x", KATALOG, {})
        self.assertEqual([planner.KOSTENLOS[0]], [a[2] for a in self.anfragen])

    def test_paid_model_stays_available_past_the_old_cap_by_default(self):
        with mock.patch.object(planner.models, "spent", return_value=5.0):
            self.assertIn("deepseek-flash", planner.reihenfolge()[:2])

    def test_key_from_opencode(self):
        with mock.patch.dict(os.environ, {"DEEPSEEK_API_KEY": ""}):
            self.assertEqual("", planner.deepseek_schluessel())
            planner.OPENCODE.write_text(json.dumps({"deepseek": {"type": "api", "key": "aus-opencode"}}))
            self.assertEqual("aus-opencode", planner.deepseek_schluessel())
            planner.OPENCODE.write_text("kaputt")
            self.assertEqual("", planner.deepseek_schluessel())

    def test_ready_with_either_key(self):
        self.assertTrue(planner.bereit())
        with mock.patch.object(planner.models, "_key", side_effect=planner.models.NoModel):
            self.assertTrue(planner.bereit())
            with mock.patch.dict(os.environ, {"DEEPSEEK_API_KEY": ""}):
                self.assertFalse(planner.bereit())


class Minecraftname(unittest.TestCase):
    def test_item_id_finds_its_catalogue_entry(self):
        """Im Katalog heisst der Milcheimer "milk". Das Modell sagt "milk_bucket" und bekam "I cannot get that"."""
        etappen, antwort = lesen('{"etappen":[{"art":"holen","was":"milk_bucket","anzahl":1}]}', {"milk": ["milk_bucket"]})
        self.assertEqual([("milk", 1)], [(e.was, e.anzahl) for e in etappen], antwort)


class BudgetLeer(unittest.TestCase):
    def test_says_that_the_budget_is_used_up(self):
        """Ohne Modell liegt es nicht am Satz. "I did not understand" schickte den Spieler auf die falsche Faehrte."""
        with mock.patch.object(planner, "deepseek_schluessel", lambda: "x"), \
                mock.patch.object(planner, "_openrouter_schluessel", lambda: ""), \
                mock.patch.object(planner.models, "BUDGET", 0.05), \
                mock.patch.object(planner.models, "spent", lambda: 1.0):
            etappen, antwort = planner.planen("tell me about creepers", {}, {})
        self.assertEqual([], etappen)
        self.assertIn("budget", antwort)

    def test_without_a_key_it_is_not_the_budget(self):
        with mock.patch.object(planner, "deepseek_schluessel", lambda: ""), \
                mock.patch.object(planner, "_openrouter_schluessel", lambda: ""):
            self.assertEqual(([], planner.NICHT_VERSTANDEN), planner.planen("tell me about creepers", {}, {}))


if __name__ == "__main__":
    unittest.main()
