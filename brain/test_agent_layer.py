"""Slice 1 der Agentenschicht: Metriken, unbekannte Saetze und kostenlose Regel-Luecken."""
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import planner
from orderbook import Auftragsbuch
from telemetry import Spuren
from test_worker import Attrappe
from understand import SETS, WOERTER, Etappe, verstehe
from worker import Arbeiter


def zeilen(pfad: Path) -> list[dict]:
    return [json.loads(zeile) for zeile in pfad.read_text(encoding="utf-8").splitlines() if zeile]


KATALOG = {name: [name] for name in (*WOERTER, *(teil for teile in SETS.values() for teil in teile), "oak_log")}
KATALOG |= {"log": ["oak_log"], "planks": ["oak_planks"], "bed": ["white_bed"]}


class Metriken(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ordner = Path(self.tmp.name)
        self.spuren = Spuren(self.ordner)
        self.koerper = Attrappe()
        self.zeit = 0.0
        self.buch = Auftragsbuch(self.ordner / "buch.json")

    def arbeit(self, planer=None):
        a = Arbeiter(self.koerper, self.buch, ["Kai"], planer=planer, uhr=lambda: self.zeit, spuren=self.spuren)
        a.schritt()
        return a

    def test_rule_writes_one_compact_line_without_text_or_player(self):
        a = self.arbeit()
        uhr = [0.0]

        def tick():
            uhr[0] += 0.1
            return uhr[0]

        a.uhr = tick
        self.koerper.sagt("Kai", "hol 5 Holz")
        a.schritt()
        metrik = zeilen(self.ordner / "metrics.jsonl")
        self.assertEqual(1, len(metrik))
        self.assertEqual(("rule", 0, False, None), (metrik[0]["route"], metrik[0]["tokens"],
                                                   metrik[0]["cache_hit"], metrik[0]["model"]))
        self.assertGreater(metrik[0]["ms"], 0)
        roh = (self.ordner / "metrics.jsonl").read_text(encoding="utf-8")
        self.assertNotIn("Holz", roh)
        self.assertNotIn("Kai", roh)
        self.assertFalse((self.ordner / "unknown.jsonl").exists())

    def test_unknown_sentence_is_logged_without_crashing(self):
        a = self.arbeit()
        self.koerper.sagt("Kai", "flibber flabber quatsch")
        a.schritt()
        unbekannt = zeilen(self.ordner / "unknown.jsonl")
        self.assertEqual(1, len(unbekannt))
        self.assertEqual(("flibber flabber quatsch", "none"), (unbekannt[0]["text"], unbekannt[0]["route"]))
        self.assertEqual("rule", zeilen(self.ordner / "metrics.jsonl")[0]["route"])

    def test_unknown_sentence_going_to_planner_is_also_logged(self):
        wartend = []
        a = self.arbeit(planer=lambda satz, katalog, zustand, fertig: wartend.append(fertig))
        self.koerper.sagt("Kai", "mach was Schoenes mit Holz")
        a.schritt()
        self.assertEqual("mach was Schoenes mit Holz", zeilen(self.ordner / "unknown.jsonl")[0]["text"])
        self.assertEqual("planner", zeilen(self.ordner / "unknown.jsonl")[0]["route"])

    def test_planner_metric_has_route_model_and_tokens(self):
        da, ergebnis = threading.Event(), []

        def fake_planen(satz, katalog, zustand, info=None):
            info.update(model="deepseek-flash", tokens=123)
            return [Etappe("holen", "log", 1)], ""

        with mock.patch.object(planner, "planen", side_effect=fake_planen):
            planner.fragen("mach was Schoenes", KATALOG, {},
                           lambda *was: (ergebnis.extend(was), da.set()), self.spuren)
            self.assertTrue(da.wait(5))
        metrik = zeilen(self.ordner / "metrics.jsonl")
        self.assertEqual(1, len(metrik))
        self.assertEqual(("planner", "deepseek-flash", 123, False),
                         (metrik[0]["route"], metrik[0]["model"], metrik[0]["tokens"], metrik[0]["cache_hit"]))
        self.assertGreaterEqual(metrik[0]["ms"], 0)
        self.assertNotIn("Schoenes", (self.ordner / "metrics.jsonl").read_text(encoding="utf-8"))

    def test_planen_counts_tokens_of_a_failed_first_attempt(self):
        gut = json.dumps({"etappen": [{"art": "kommen"}], "antwort": ""})
        with mock.patch.object(planner, "reihenfolge", return_value=("erster", "zweiter")), \
                mock.patch.object(planner, "_frage_mit_verbrauch", side_effect=[
                    ("kein json", {"prompt_tokens": 10, "completion_tokens": 5}),
                    (gut, {"prompt_tokens": 20, "completion_tokens": 7})]):
            info = {}
            etappen, antwort = planner.planen("x", KATALOG, {}, info=info)
        self.assertEqual([Etappe("kommen", ziel="Spieler")], etappen)
        self.assertEqual("", antwort)
        self.assertEqual({"model": "zweiter", "tokens": 42}, info)


class RegelLuecken(unittest.TestCase):
    def test_english_articles_before_tools_and_items_work(self):
        faelle = {
            "get me a stone pickaxe": [Etappe("holen", "stone_pickaxe", 1), Etappe("bringen", "stone_pickaxe", 1, "Kai")],
            "make me an iron sword": [Etappe("holen", "iron_sword", 1), Etappe("bringen", "iron_sword", 1, "Kai")],
            "craft a wooden axe": [Etappe("holen", "wooden_axe", 1)],
            "get me a diamond shovel": [Etappe("holen", "diamond_shovel", 1), Etappe("bringen", "diamond_shovel", 1, "Kai")],
            "get me an iron helmet": [Etappe("holen", "iron_helmet", 1), Etappe("bringen", "iron_helmet", 1, "Kai")],
            "get me 64 oak planks": [Etappe("holen", "planks", 64), Etappe("bringen", "planks", 64, "Kai")],
            "get me a diamond": [Etappe("holen", "diamond", 1), Etappe("bringen", "diamond", 1, "Kai")],
        }
        for satz, erwartet in faelle.items():
            with self.subTest(satz):
                verstanden = verstehe(satz, "Kai", KATALOG)
                self.assertEqual("auftrag", verstanden.art, verstanden.antwort)
                self.assertEqual(erwartet, verstanden.etappen)

    def test_some_asks_for_an_amount_but_a_tree_is_an_order(self):
        verstanden = verstehe("collect some wood", "Kai", KATALOG)
        self.assertEqual("frage", verstanden.art)
        self.assertIn("How many Wood", verstanden.antwort)
        self.assertEqual([Etappe("holen", "log", 8)], verstehe("chop down a tree", "Kai", KATALOG).etappen)
        self.assertEqual([Etappe("essen", anzahl=20)], verstehe("get me some food", "Kai", KATALOG).etappen)


if __name__ == "__main__":
    unittest.main()
