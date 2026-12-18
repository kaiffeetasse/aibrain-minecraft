"""Slice 1b: visible todo labels with statuses derived strictly from measured stages."""
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import planner
import todos
from orderbook import Auftragsbuch
from plans import Plans, normalisieren
from telemetry import Spuren
from test_worker import Attrappe
from understand import Etappe
from worker import Arbeiter


class Bereinigen(unittest.TestCase):
    def test_accepts_two_to_six_clean_labels_and_links(self):
        roh = ["  Erde suchen  ", {"text": "Erde abbauen", "etappe": 0}, {"text": "Cap", "etappe": 1},
               {"text": "extra", "etappe": 9}, {"text": "Erde suchen"}, {"text": "   "}, 42, "Zurückbringen"]
        self.assertEqual(
            [{"text": "Erde suchen", "status": "offen"},
             {"text": "Erde abbauen", "status": "offen", "etappe": 0},
             {"text": "Cap", "status": "offen", "etappe": 1},
             {"text": "Zurückbringen", "status": "offen"}],
            todos.bereinigen(roh, 2))

    def test_too_few_or_malformed_falls_back_and_extra_is_capped(self):
        self.assertEqual([], todos.bereinigen([], 1))
        self.assertEqual([], todos.bereinigen(["nur eins"], 1))
        self.assertEqual([], todos.bereinigen("keine liste", 1))
        self.assertEqual([], todos.bereinigen([{"text": "x", "etappe": 5}, {"text": "y", "etappe": -1}], 2))
        self.assertEqual([], todos.bereinigen([{"text": "x", "etappe": True}, "y"], 2))
        viele = todos.bereinigen([f"Schritt {i}" for i in range(10)], 1)
        self.assertEqual(6, len(viele))
        self.assertEqual(["Schritt 0", "Schritt 1"], [t["text"] for t in viele[:2]])
        self.assertEqual(["same", "dritter", "vierter"],
                         [t["text"] for t in todos.bereinigen(["same", "SAME", "dritter", "vierter"], 0)])


class Status(unittest.TestCase):
    def auftrag(self):
        return {"status": "laeuft", "etappen": [{"status": "offen"}, {"status": "offen"}],
                "todos": [{"text": "a", "status": "fertig", "etappe": 0},
                          {"text": "b", "status": "fertig", "etappe": 1}]}

    def test_model_claims_are_ignored_and_only_measured_transitions_tick(self):
        auftrag = self.auftrag()
        todos.sync(auftrag)
        self.assertEqual(["offen", "offen"], [t["status"] for t in auftrag["todos"]])
        auftrag["etappen"][0]["status"] = "laeuft"
        todos.sync(auftrag)
        self.assertEqual(["laeuft", "offen"], [t["status"] for t in auftrag["todos"]])
        auftrag["etappen"][0]["status"] = "fertig"
        auftrag["etappen"][1]["status"] = "laeuft"
        todos.sync(auftrag)
        self.assertEqual(["fertig", "laeuft"], [t["status"] for t in auftrag["todos"]])
        auftrag.update(status="gescheitert")
        todos.sync(auftrag)
        self.assertEqual(["fertig", "gescheitert"], [t["status"] for t in auftrag["todos"]])

    def test_multiple_todos_on_one_stage_and_terminal_states(self):
        auftrag = {"status": "laeuft", "etappen": [{"status": "laeuft"}],
                   "todos": [{"text": "a", "etappe": 0}, {"text": "b", "etappe": 0}, {"text": "c"}]}
        todos.sync(auftrag)
        self.assertEqual(["laeuft", "offen", "offen"], [t["status"] for t in auftrag["todos"]])
        auftrag["etappen"][0]["status"] = "fertig"
        auftrag["status"] = "fertig"
        todos.sync(auftrag)
        self.assertEqual(["fertig", "fertig", "fertig"], [t["status"] for t in auftrag["todos"]])
        for ende in ("gescheitert", "abgebrochen"):
            auftrag = {"status": ende, "etappen": [{"status": "offen"}],
                       "todos": [{"text": "a", "status": "fertig", "etappe": 0}, {"text": "b"}]}
            todos.sync(auftrag)
            self.assertEqual(["gescheitert", "gescheitert"], [t["status"] for t in auftrag["todos"]])
            self.assertNotIn("offen", [t["status"] for t in auftrag["todos"]])

    def test_stages_for_labels_have_no_player_names_or_targets(self):
        stufen = todos.stufen([{"art": "bringen", "was": "dirt", "anzahl": 3, "ziel": "Kai", "text": "bring 3 Dirt to Kai"},
                               {"art": "bauen", "was": "for_2", "anzahl": 2, "holz": "spruce", "titel": "House for 2 people"}])
        self.assertEqual([{"index": 0, "art": "bringen", "was": "dirt", "anzahl": 3},
                          {"index": 1, "art": "bauen", "was": "for_2", "anzahl": 2, "holz": "spruce",
                           "titel": "House for 2 people"}], stufen)
        self.assertNotIn("Kai", json.dumps(stufen))


class Buch(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.pfad = Path(self.tmp.name) / "buch.json"

    def test_old_books_without_todos_stay_readable_and_new_ones_persist(self):
        self.pfad.write_text(json.dumps({"auftraege": [{"nr": 1, "text": "alt", "von": "Kai", "weg": "chat",
                                                         "server": "", "status": "fertig", "grund": None,
                                                         "seit": 1, "etappen": [{"art": "holen", "text": "get 1 Dirt",
                                                                                 "status": "fertig"}], "titel": "get 1 Dirt"}],
                                         "orte": [], "truhen": []}), encoding="utf-8")
        buch = Auftragsbuch(self.pfad)
        self.assertEqual([], buch.liste()[0].get("todos", []))
        self.assertNotIn("todos", buch.sichern() or buch.liste()[0])
        auftrag = buch.neu("hol mir 2 Holz", "Kai", "chat", [Etappe("holen", "log", 2), Etappe("bringen", "log", 2, "Kai")],
                           [{"text": "Holz sammeln", "etappe": 0}, {"text": "Holz bringen", "etappe": 1}])
        self.assertEqual(["offen", "offen"], [t["status"] for t in auftrag["todos"]])
        self.assertFalse(buch.todos_setzen(auftrag["nr"], [{"text": "x"}, {"text": "y"}]))
        wieder = Auftragsbuch(self.pfad).liste()[-1]
        self.assertEqual(["Holz sammeln", "Holz bringen"], [t["text"] for t in wieder["todos"]])
        self.assertTrue(buch.todos_setzen(auftrag["nr"], [{"text": "x"}, {"text": "y"}], ersetzen=True))
        wieder = Auftragsbuch(self.pfad).liste()[-1]
        self.assertEqual(["x", "y"], [t["text"] for t in wieder["todos"]])

    def test_abort_marks_unfinished_todos_failed(self):
        buch = Auftragsbuch(self.pfad)
        auftrag = buch.neu("hol mir 2 Holz", "Kai", "chat", [Etappe("holen", "log", 2)],
                           [{"text": "sammeln", "etappe": 0}, {"text": "fertig machen", "etappe": 0}])
        auftrag["etappen"][0]["status"] = "laeuft"
        buch.abbrechen("Stop from Kai")
        self.assertEqual(["gescheitert", "gescheitert"], [t["status"] for t in buch.liste()[-1]["todos"]])


class PlannerTodos(unittest.TestCase):
    KATALOG = {"log": ["oak_log"], "dirt": ["dirt"], "torch": ["torch"]}

    def plan(self, todos_roh):
        return json.dumps({"etappen": [{"art": "holen", "was": "log", "anzahl": 2},
                                       {"art": "bringen", "was": "log", "anzahl": 2}],
                           "todos": todos_roh, "antwort": ""})

    def test_planner_reads_valid_todos_and_drops_malformed_ones(self):
        etappen, antwort, todos_list = planner.lesen_mit_todos(
            self.plan(["Holz sammeln", {"text": "Holz bringen", "etappe": 1}]), self.KATALOG, {})
        self.assertEqual(2, len(etappen))
        self.assertEqual("", antwort)
        self.assertEqual([{"text": "Holz sammeln", "status": "offen"},
                          {"text": "Holz bringen", "status": "offen", "etappe": 1}], todos_list)
        self.assertEqual([], planner.lesen_mit_todos(self.plan(["nur eins"]), self.KATALOG, {})[2])
        self.assertEqual([], planner.lesen_mit_todos(self.plan("kaputt"), self.KATALOG, {})[2])

    def test_planen_reports_todos_without_breaking_existing_info(self):
        roh = self.plan(["Holz sammeln", {"text": "Holz bringen", "etappe": 1}])
        with mock.patch.object(planner, "reihenfolge", return_value=("fake",)), \
                mock.patch.object(planner, "_frage_mit_verbrauch", return_value=(roh, {"prompt_tokens": 5,
                                                                                     "completion_tokens": 5})):
            info = {}
            etappen, antwort = planner.planen("x", self.KATALOG, {}, info=info)
        self.assertEqual(2, len(etappen))
        self.assertEqual("", antwort)
        self.assertEqual(2, len(info["todos"]))
        self.assertEqual(10, info["tokens"])
        with mock.patch.object(planner, "reihenfolge", return_value=("fake",)), \
                mock.patch.object(planner, "_frage_mit_verbrauch",
                                  return_value=(json.dumps({"etappen": [{"art": "kommen"}], "antwort": ""}),
                                                {"prompt_tokens": 5, "completion_tokens": 5})):
            info = {}
            planner.planen("x", self.KATALOG, {}, info=info)
        self.assertEqual({"model": "fake", "tokens": 10}, info)

    def test_todos_fuer_validates_and_tracks_tokens(self):
        antwort = json.dumps({"todos": [{"text": "Plan ansehen", "etappe": 0},
                                        {"text": "Haus bauen", "etappe": 0}]})
        with mock.patch.object(planner, "reihenfolge", return_value=("fake",)), \
                mock.patch.object(planner, "_todos_anfrage", return_value=(antwort, {"prompt_tokens": 7,
                                                                                      "completion_tokens": 3})):
            info = {}
            ergebnis = planner.todos_fuer("baue ein haus", [{"index": 0, "art": "bauen"}], info)
        self.assertEqual(["Plan ansehen", "Haus bauen"], [t["text"] for t in ergebnis])
        self.assertEqual({"model": "fake", "tokens": 10, "usd": 0.0}, info)
        with mock.patch.object(planner, "reihenfolge", return_value=("fake",)), \
                mock.patch.object(planner, "_todos_anfrage", return_value=("kaputt", {})):
            self.assertEqual([], planner.todos_fuer("x", [{"index": 0, "art": "bauen"}], {}))


class CacheTodos(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.plans = Plans(Path(self.tmp.name) / "plans.json")

    def test_plan_cache_keeps_todos_and_old_entries_default_to_empty(self):
        etappen = [Etappe("holen", "log", 2), Etappe("bringen", "log", 2, "Spieler")]
        label = [{"text": "Holz sammeln", "etappe": 0}, {"text": "Holz bringen", "etappe": 1}]
        self.assertTrue(self.plans.merken("hol mir 2 holz", etappen, "", {"log": ["oak_log"]}, {}, todos=label))
        geladen = self.plans.holen_mit_todos("hol mir 2 holz", {"log": ["oak_log"]}, {})
        self.assertEqual(["Holz sammeln", "Holz bringen"], [t["text"] for t in geladen[2]])
        self.assertEqual((geladen[0], geladen[1]), self.plans.holen("hol mir 2 holz", {"log": ["oak_log"]}, {}))
        # an old entry without todos still loads and falls back to []
        datei = json.loads(self.plans.pfad.read_text())
        key = normalisieren("hol mir 2 holz")
        datei["plans"][key].pop("todos", None)
        self.plans.pfad.write_text(json.dumps(datei))
        self.assertEqual([], self.plans.holen_mit_todos("hol mir 2 holz", {"log": ["oak_log"]}, {})[2])

    def test_todo_label_cache_repeat_and_invalidation(self):
        stufen = [{"index": 0, "art": "bauen"}]
        label = [{"text": "Plan ansehen", "etappe": 0}, {"text": "Haus bauen", "etappe": 0}]
        self.assertTrue(self.plans.todos_merken("baue ein haus", stufen, label, 1))
        self.assertEqual(["Plan ansehen", "Haus bauen"], [t["text"] for t in self.plans.todos_holen(
            "baue ein haus", stufen, 1)])
        with mock.patch.object(planner, "TODOS_AUFTRAG", planner.TODOS_AUFTRAG + " changed"):
            self.assertIsNone(self.plans.todos_holen("baue ein haus", stufen, 1))
        self.assertFalse(self.plans.todos_merken("x", stufen, ["nur eins"], 1))


class WorkerTodos(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ordner = Path(self.tmp.name)
        self.spuren = Spuren(self.ordner)
        self.plans = Plans(self.ordner / "plans.json")
        self.k = Attrappe()
        self.zeit = 0.0
        self.buch = Auftragsbuch(self.ordner / "buch.json")

    def arbeit(self, beschreiber=None, planer=None):
        a = Arbeiter(self.k, self.buch, ["Kai"], planer=planer, uhr=lambda: self.zeit, spuren=self.spuren,
                     plans=self.plans, beschreiber=beschreiber)
        a.schritt()
        return a

    def sag(self, a, text):
        self.k.sagt("Kai", text)
        self.zeit += 1
        a.schritt()

    def warte(self, a, bedingung, timeout=2.0):
        ende = time.monotonic() + timeout
        while time.monotonic() < ende:
            a.schritt()
            if bedingung():
                return True
            time.sleep(0.005)
        return False

    def test_build_order_gets_background_todos_and_cache_hit_costs_zero(self):
        aufrufe = []

        def label(satz, stufen, info):
            aufrufe.append((satz, stufen))
            info.update(tokens=120, usd=0.001, model="fake")
            return [{"text": "Bauplatz prüfen", "etappe": 0}, {"text": "Wände und Dach bauen", "etappe": 0}]

        a = self.arbeit(label)
        self.sag(a, "baue ein haus für 2 personen")
        self.assertEqual([], self.buch.liste())
        self.sag(a, "ja")
        self.assertTrue(self.warte(a, lambda: bool(self.buch.liste()) and bool(self.buch.liste()[-1]["todos"])))
        auftrag = self.buch.liste()[-1]
        self.assertEqual(1, len(auftrag["etappen"]))
        self.assertEqual(["Bauplatz prüfen", "Wände und Dach bauen"], [t["text"] for t in auftrag["todos"]])
        self.assertEqual(["laeuft", "offen"], [t["status"] for t in auftrag["todos"]])
        self.assertEqual(1, len(aufrufe))
        self.assertNotIn("Kai", json.dumps(aufrufe[0][1]))
        metrik = [json.loads(z) for z in (self.ordner / "metrics.jsonl").read_text().splitlines() if z]
        todo_metrik = [m for m in metrik if m["route"] == "todos"]
        self.assertEqual([("todos", 120, False, "fake")],
                         [(m["route"], m["tokens"], m["cache_hit"], m["model"]) for m in todo_metrik])

        # neue Welt, gleicher Cache: der Wiederholungslauf ruft kein Modell
        self.k = Attrappe()
        self.buch = Auftragsbuch(self.ordner / "buch2.json")

        def verboten(*_):
            self.fail("Cache-Treffer darf kein Modell fragen")
        a2 = self.arbeit(verboten)
        self.sag(a2, "baue ein haus für 2 personen")
        self.sag(a2, "ja")
        self.assertTrue(self.warte(a2, lambda: bool(self.buch.liste()) and bool(self.buch.liste()[-1]["todos"])))
        metrik = [json.loads(z) for z in (self.ordner / "metrics.jsonl").read_text().splitlines() if z]
        todo_metrik = [m for m in metrik if m["route"] == "todos"]
        self.assertEqual([("todos", 0, True, None)],
                         [(m["route"], m["tokens"], m["cache_hit"], m["model"]) for m in todo_metrik[-1:]])

    def test_malformed_breakdown_falls_back_without_fake_todos(self):
        a = self.arbeit(lambda *_: [{"text": "nur eins", "etappe": 0}])
        self.sag(a, "baue ein haus für 2 personen")
        self.sag(a, "ja")
        self.assertTrue(self.warte(a, lambda: len(self.buch.liste()) == 1))
        time.sleep(0.05)
        a.schritt()
        self.assertEqual([], self.buch.liste()[-1]["todos"])

    def test_todo_statuses_follow_measured_stage_transitions_and_stop(self):
        a = self.arbeit(lambda *_: [{"text": "Holz sammeln", "etappe": 0}, {"text": "Holz bringen", "etappe": 1}])
        self.sag(a, "hol mir 5 holz")
        self.assertTrue(self.warte(a, lambda: bool(self.buch.liste()[-1]["todos"])))
        auftrag = self.buch.liste()[-1]
        self.assertEqual(["laeuft", "offen"], [t["status"] for t in auftrag["todos"]])
        self.assertEqual("get log 5", self.k.befehle[-1])
        self.k.inventar = {"oak_log": 5}
        self.zeit += 1
        a.schritt()
        self.assertEqual(["fertig", "offen"], [t["status"] for t in self.buch.liste()[-1]["todos"]])
        self.zeit += 1
        a.schritt()
        self.assertEqual(["fertig", "laeuft"], [t["status"] for t in self.buch.liste()[-1]["todos"]])
        self.sag(a, "stopp")
        self.assertEqual(["fertig", "gescheitert"], [t["status"] for t in self.buch.liste()[-1]["todos"]])

    def test_planner_todos_flow_into_order(self):
        def planer(satz, katalog, zustand, fertig):
            fertig([Etappe("holen", "log", 2)], "", [{"text": "Holz holen", "etappe": 0},
                                                       {"text": "Danach aufräumen", "etappe": 1}])
        a = self.arbeit(planer=planer)
        self.sag(a, "mach was Schoenes mit holz")
        auftrag = self.buch.liste()[-1]
        self.assertEqual(["Holz holen", "Danach aufräumen"], [t["text"] for t in auftrag["todos"]])
        self.assertEqual(["laeuft", "offen"], [t["status"] for t in auftrag["todos"]])

    def test_model_off_shows_no_fake_todos(self):
        a = self.arbeit()
        self.sag(a, "baue ein haus für 2 personen")
        self.sag(a, "ja")
        auftrag = self.buch.liste()[-1]
        self.assertEqual([], auftrag["todos"])
        self.assertEqual(1, len(auftrag["etappen"]))


if __name__ == "__main__":
    unittest.main()
