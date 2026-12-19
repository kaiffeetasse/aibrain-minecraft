"""Slice 2 der Agentenschicht: versionierter Plan-Cache, Vorbedingungen und Destillation."""
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import planner
import plans as plans_mod
from orderbook import Auftragsbuch
from plans import Plans, normalisieren, version
from telemetry import Spuren
from test_scenarios import SZENARIEN, aufgezeichnet, durchspielen
from test_worker import Attrappe
from understand import Etappe
from worker import Arbeiter

KATALOG = {"log": ["oak_log"], "dirt": ["dirt"]}


def zeilen(pfad: Path) -> list[dict]:
    return [json.loads(zeile) for zeile in pfad.read_text(encoding="utf-8").splitlines() if zeile]


class Cache(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ordner = Path(self.tmp.name)
        self.plans = Plans(self.ordner / "plans.json")

    def test_plan_roundtrip_normalises_and_keeps_no_player_names(self):
        etappen = [Etappe("holen", "log", 3), Etappe("bringen", "log", 3, "Kai"),
                   Etappe("gehen", ziel=[], dim="NETHER"), Etappe("kommen", ziel="Kai")]
        self.assertTrue(self.plans.merken("  Hol MIR 3 Holz! ", etappen, "", KATALOG, {}))
        geladen = self.plans.holen("hol mir 3 holz", KATALOG, {})
        self.assertEqual([Etappe("holen", "log", 3), Etappe("bringen", "log", 3, "Spieler"),
                          Etappe("gehen", ziel=[], dim="NETHER"), Etappe("kommen", ziel="Spieler")], geladen[0])
        self.assertEqual("", geladen[1])
        self.assertNotIn("Kai", self.plans.pfad.read_text(encoding="utf-8"))

    def test_answer_only_is_cached_but_errors_are_not(self):
        self.assertTrue(self.plans.merken("tell me a joke", [], "Why did the creeper cross the road?", KATALOG, {}))
        self.assertEqual(([], "Why did the creeper cross the road?"), self.plans.holen("Tell me a joke!", KATALOG, {}))
        for antwort in (planner.NICHT_VERSTANDEN, "I cannot get that: quark",
                        "I am missing the model for planning right now. " + planner.NICHT_VERSTANDEN, ""):
            with self.subTest(antwort):
                self.assertFalse(self.plans.merken("neu " + antwort[:10], [], antwort, KATALOG, {}))
        self.assertFalse(self.plans.merken("hol 1 diamant", [Etappe("holen", "diamond", 1)], "", KATALOG, {}))

    def test_prompt_or_schema_change_invalidates_the_cache(self):
        self.assertTrue(self.plans.merken("hol mir 3 holz", [Etappe("holen", "log", 3)], "", KATALOG, {}))
        with mock.patch.object(planner, "AUFTRAG", planner.AUFTRAG + " changed"):
            self.assertIsNone(self.plans.holen("hol mir 3 holz", KATALOG, {}))
        with mock.patch.object(plans_mod, "SCHEMA", plans_mod.SCHEMA + 1):
            self.assertIsNone(self.plans.holen("hol mir 3 holz", KATALOG, {}))
        self.assertIsNotNone(self.plans.holen("hol mir 3 holz", KATALOG, {}))

    def test_malformed_or_unsafe_entries_are_dropped(self):
        schluessel = normalisieren("hol mir 3 holz")
        datei = {"version": version(), "plans": {
            normalisieren("kaputt"): "kein objekt",
            normalisieren("boese"): {"etappen": [{"art": "bauen", "was": "haus"}], "antwort": ""},
            normalisieren("quatsch"): {"etappen": [{"art": "holen", "was": "diamond", "anzahl": 1}], "antwort": ""},
            schluessel: {"etappen": [{"art": "holen", "was": "log", "anzahl": 3}], "antwort": ""}}}
        self.plans.pfad.write_text(json.dumps(datei), encoding="utf-8")
        for satz in ("kaputt", "boese", "quatsch"):
            with self.subTest(satz):
                self.assertIsNone(self.plans.holen(satz, KATALOG, {}))
        self.assertEqual([Etappe("holen", "log", 3)], self.plans.holen("hol mir 3 holz", KATALOG, {})[0])
        uebrig = json.loads(self.plans.pfad.read_text(encoding="utf-8"))["plans"]
        self.assertEqual([schluessel], list(uebrig))
        broken = self.ordner / "broken.json"
        broken.write_text("{kaputt", encoding="utf-8")
        self.assertIsNone(Plans(broken).holen("hol mir 3 holz", KATALOG, {}))

    def test_preconditions_catalog_and_inventory_are_checked(self):
        self.assertTrue(self.plans.merken("hol mir 3 holz", [Etappe("holen", "log", 3)], "", KATALOG, {}))
        self.assertIsNone(self.plans.holen("hol mir 3 holz", {"dirt": ["dirt"]}, {}))
        self.assertIsNone(self.plans.holen("hol mir 3 holz", KATALOG, {}))  # Eintrag wurde verworfen
        self.assertTrue(self.plans.merken("gib mir dein holz", [Etappe("bringen", "log", 3, "Spieler")],
                                          "", KATALOG, {"oak_log": 3}))
        self.assertIsNone(self.plans.holen("gib mir dein holz", KATALOG, {}))

    def test_cache_is_bounded(self):
        with mock.patch.object(plans_mod, "MAX_EINTRAEGE", 2):
            for nummer in range(3):
                self.assertTrue(self.plans.merken(f"hol mir {nummer + 1} holz",
                                                  [Etappe("holen", "log", nummer + 1)], "", KATALOG, {}))
        self.assertIsNone(self.plans.holen("hol mir 1 holz", KATALOG, {}))
        self.assertIsNotNone(self.plans.holen("hol mir 3 holz", KATALOG, {}))


class BudgetLeer(unittest.TestCase):
    def test_empty_budget_is_not_remembered(self):
        """Sonst sagte er auch morgen noch, das Budget sei aufgebraucht."""
        self.assertFalse(plans_mod._gueltig([], planner.KEIN_MODELL))


class ArbeiterCache(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ordner = Path(self.tmp.name)
        self.plans = Plans(self.ordner / "plans.json")
        self.spuren = Spuren(self.ordner)
        self.koerper, self.zeit = Attrappe(), 0.0

    def arbeit(self, planer):
        a = Arbeiter(self.koerper, Auftragsbuch(self.ordner / "buch.json"), ["Kai"], planer=planer,
                     uhr=lambda: self.zeit, spuren=self.spuren, plans=self.plans)
        a.schritt()
        return a

    def sag(self, a, text):
        self.koerper.sagt("Kai", text)
        self.zeit += 1
        a.schritt()

    def test_second_repeat_costs_zero_and_keeps_the_plan(self):
        aufrufe = []

        def planer(satz, katalog, zustand, fertig):
            aufrufe.append(satz)
            fertig([Etappe("holen", "log", 2), Etappe("bringen", "log", 2, "Spieler")], "")

        a = self.arbeit(planer)
        self.sag(a, "mach was Schoenes mit Holz")
        self.assertEqual(1, len(aufrufe))
        self.assertEqual("bring 2 Wood to Kai", self.buch_letzter(a)["etappen"][1]["text"])
        self.sag(a, "Mach was Schoenes mit Holz!")
        self.assertEqual(1, len(aufrufe))
        self.assertEqual("bring 2 Wood to Kai", self.buch_letzter(a)["etappen"][1]["text"])
        metrik = zeilen(self.ordner / "metrics.jsonl")
        self.assertEqual([("cache", 0, True, None, 0.0)],
                         [(m["route"], m["tokens"], m["cache_hit"], m["model"], m["usd"]) for m in metrik])
        self.assertEqual(["planner", "cache"], [u["route"] for u in zeilen(self.ordner / "unknown.jsonl")])
        self.assertNotIn("Kai", self.plans.pfad.read_text(encoding="utf-8"))

    def buch_letzter(self, a):
        return a.buch.liste()[-1]

    def test_answer_only_repeat_is_free_and_not_a_failed_order(self):
        aufrufe = []

        def planer(satz, katalog, zustand, fertig):
            aufrufe.append(satz)
            fertig([], "Why did the creeper cross the road?")

        a = self.arbeit(planer)
        self.sag(a, "tell me a joke")
        self.sag(a, "Tell me a joke!")
        self.assertEqual(1, len(aufrufe))
        self.assertEqual([], a.buch.liste())
        self.assertEqual(2, sum("creeper" in text for _, text in self.koerper.gesagt))

    def test_invalid_cached_plan_is_replanned_and_replaced(self):
        datei = {"version": version(), "plans": {normalisieren("mach was Schoenes mit Holz"): {
            "etappen": [{"art": "holen", "was": "diamond", "anzahl": 1}], "antwort": ""}}}
        self.plans.pfad.write_text(json.dumps(datei), encoding="utf-8")
        aufrufe = []

        def planer(satz, katalog, zustand, fertig):
            aufrufe.append(satz)
            fertig([Etappe("holen", "log", 2)], "")

        a = self.arbeit(planer)
        self.sag(a, "mach was Schoenes mit Holz")
        self.sag(a, "mach was Schoenes mit Holz")
        self.assertEqual(1, len(aufrufe))
        gespeichert = json.loads(self.plans.pfad.read_text(encoding="utf-8"))["plans"]
        self.assertEqual([{"art": "holen", "was": "log", "anzahl": 2}],
                         gespeichert[normalisieren("mach was Schoenes mit Holz")]["etappen"])

    def test_rules_still_win_before_cache_or_planner(self):
        def planer(*_):
            self.fail("fuer eine Regel darf kein Modell laufen")

        a = self.arbeit(planer)
        self.sag(a, "hol 5 Holz")
        self.assertEqual("rule", zeilen(self.ordner / "metrics.jsonl")[0]["route"])
        self.assertFalse(self.plans.pfad.exists())


class SzenarienCache(unittest.TestCase):
    def test_scenario_suite_twice_second_pass_spends_no_model(self):
        with tempfile.TemporaryDirectory() as ordner:
            plans = Plans(Path(ordner) / "plans.json")
            aufrufe = []

            def modell(satz, katalog, zustand):
                aufrufe.append(satz)
                return aufgezeichnet(satz, katalog, zustand)

            for runde in (1, 2):
                for name, (_, pruefung) in SZENARIEN.items():
                    spiel = durchspielen(name, modell, plans)
                    self.assertTrue(pruefung(spiel), name)
                if runde == 1:
                    self.assertGreater(len(aufrufe), 0)
                    erste = len(aufrufe)
                    aufrufe.clear()
            self.assertEqual([], aufrufe)
            self.assertGreater(erste, 0)


class PromptUndKosten(unittest.TestCase):
    def test_compact_inventory_has_only_positive_counts(self):
        self.assertEqual({"dirt": 2, "oak_log": 3},
                         planner._inventar_kurz({"oak_log": 3, "coal": 0, "dirt": 2, "x": -1, "y": "kaputt"}))

    def test_planner_metric_contains_usd(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        spuren = Spuren(Path(tmp.name))
        da, ergebnis = threading.Event(), []

        def fake_planen(satz, katalog, zustand, info=None):
            info.update(model="deepseek-flash", tokens=100, usd=0.0015)
            return [Etappe("holen", "log", 1)], ""

        with mock.patch.object(planner, "planen", side_effect=fake_planen):
            planner.fragen("x", KATALOG, {}, lambda *was: (ergebnis.extend(was), da.set()), spuren)
            self.assertTrue(da.wait(5))
        metrik = zeilen(Path(tmp.name) / "metrics.jsonl")[0]
        self.assertEqual(0.0015, metrik["usd"])
        self.assertEqual(100, metrik["tokens"])


if __name__ == "__main__":
    unittest.main()
