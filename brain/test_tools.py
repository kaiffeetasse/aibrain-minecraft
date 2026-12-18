"""Slice 3: deterministic tools validate strictly and return compact results without Minecraft."""
import copy
import unittest

from tools import HOECHSTENS, SCHEMAS, Werkzeuge, schemas
from understand import Etappe


class Umgebung:
    def __init__(self):
        self.snapshot = {"in_game": True, "position": [0, 64, 0], "health": 20, "food": 18,
                         "dimension": "overworld", "inventory": {"oak_log": 2}, "active_order": None,
                         "players_visible": 1, "player_visible": True, "player_position": [10.0, 64.0, 0.0],
                         "places": ["base"], "chests": [[5, 64, 5]]}
        self.katalog = {"log": ["oak_log"], "dirt": ["dirt"]}
        self.orte = {"base": [1, 64, 2, "OVERWORLD"]}
        self.gestartet, self.gestoppt = [], 0
        self.nr = 0
        self.status = {"status": "fertig", "grund": None}
        self.bei_start = None

    def agent_snapshot(self, von=""):
        return copy.deepcopy(self.snapshot)

    def agent_katalog(self):
        return dict(self.katalog)

    def agent_orte(self, von):
        return dict(self.orte)

    def agent_starte(self, text, von, weg, etappen):
        self.nr += 1
        self.gestartet.append((text, von, weg, etappen))
        if self.bei_start:
            self.bei_start(self)
        return self.nr

    def agent_warte(self, nr, timeout, abbruch=None):
        return dict(self.status)

    def agent_stopp(self, von, weg):
        self.gestoppt += 1


class Tools(unittest.TestCase):
    def setUp(self):
        self.u = Umgebung()
        self.w = Werkzeuge(self.u, "Kai", "web", "mach das")

    def test_schemas_are_small_openai_tools(self):
        namen = [s["function"]["name"] for s in schemas()]
        self.assertEqual(["get_state", "list_capabilities", "list_places", "stop", "get_item", "come_here"], namen)
        for schema in schemas():
            funktion = schema["function"]
            self.assertEqual("function", schema["type"])
            self.assertTrue(funktion["description"])
            self.assertEqual("object", funktion["parameters"]["type"])
            self.assertFalse(funktion["parameters"]["additionalProperties"])
        self.assertEqual(namen, [s["function"]["name"] for s in self.w.schemas()])
        get_item = SCHEMAS["get_item"]["function"]["parameters"]
        self.assertEqual({"item", "count"}, set(get_item["required"]))
        self.assertEqual({"item", "count"}, set(get_item["properties"]))

    def test_unknown_tool_and_malformed_arguments_do_not_execute(self):
        for name, args in (("shell", {"cmd": "/op Kai"}), ("", {}), (None, {}),
                           ("get_item", {"item": "log"}), ("get_item", {"item": "log", "count": 1, "extra": 1}),
                           ("get_item", {"item": "log", "count": 0}), ("get_item", {"item": "log", "count": HOECHSTENS + 1}),
                           ("get_item", {"item": "log", "count": True}), ("get_item", {"item": "log", "count": "2"}),
                           ("get_item", {"item": "", "count": 1}), ("get_item", ["log", 2]), ("come_here", {"player": "Kai"})):
            with self.subTest(name=name, args=args):
                ergebnis = self.w.ausfuehren(name, args)
                self.assertFalse(ergebnis["ok"])
                self.assertTrue(ergebnis["done"])
                self.assertEqual(0, ergebnis["delta"])
                self.assertTrue(ergebnis["reason"])
        self.assertEqual([], self.u.gestartet)

    def test_unknown_item_fails_short_without_creating_an_order(self):
        ergebnis = self.w.ausfuehren("get_item", {"item": "bedrock", "count": 1})
        self.assertEqual({"ok": False, "done": True, "delta": 0, "reason": "unknown item: bedrock"}, ergebnis)
        self.assertEqual([], self.u.gestartet)

    def test_get_state_is_compact_and_has_no_full_logs(self):
        ergebnis = self.w.ausfuehren("get_state", {})
        self.assertEqual((True, True, 0), (ergebnis["ok"], ergebnis["done"], ergebnis["delta"]))
        self.assertEqual({"position", "health", "food", "dimension", "inventory", "active_order",
                          "players_visible", "player_visible", "places", "chests"}, set(ergebnis["state"]))
        self.assertNotIn("kette", ergebnis["state"])
        self.assertEqual({"oak_log": 2}, ergebnis["state"]["inventory"])
        self.u.snapshot["in_game"] = False
        self.assertFalse(self.w.ausfuehren("get_state", {})["ok"])

    def test_list_places_and_capabilities(self):
        orte = self.w.ausfuehren("list_places", {})
        self.assertEqual({"base": {"pos": [1, 64, 2], "dimension": "OVERWORLD"}}, orte["places"])
        katalog = self.w.ausfuehren("list_capabilities", {})
        self.assertEqual(["dirt", "log"], katalog["items"])
        self.assertIn("get_item", katalog["tools"])
        self.assertEqual(HOECHSTENS, katalog["max_count"])

    def test_get_item_creates_existing_stage_and_measures_delta(self):
        def gib(u):
            u.snapshot["inventory"] = {"oak_log": 7}
        self.u.bei_start = gib
        ergebnis = self.w.ausfuehren("get_item", {"item": "log", "count": 5})
        self.assertEqual({"ok": True, "done": True, "delta": 5, "reason": ""}, ergebnis)
        self.assertEqual(1, len(self.u.gestartet))
        text, von, weg, etappen = self.u.gestartet[0]
        self.assertEqual(("mach das", "Kai", "web", [Etappe("holen", "log", 5)]), (text, von, weg, etappen))

    def test_failed_or_timed_out_order_becomes_compact_failure(self):
        self.u.status = {"status": "gescheitert", "grund": "no seeds nearby"}
        ergebnis = self.w.ausfuehren("get_item", {"item": "dirt", "count": 2})
        self.assertEqual((False, True, 0, "no seeds nearby"),
                         (ergebnis["ok"], ergebnis["done"], ergebnis["delta"], ergebnis["reason"]))
        self.u.status = {"status": "timeout", "grund": "timed out after 1 s"}
        ergebnis = self.w.ausfuehren("get_item", {"item": "dirt", "count": 2})
        self.assertEqual((False, False, "timed out after 1 s"),
                         (ergebnis["ok"], ergebnis["done"], ergebnis["reason"]))

    def test_come_here_tracks_distance_and_failure(self):
        def naeher(u):
            u.snapshot["position"] = [8, 64, 0]
        self.u.bei_start = naeher
        ergebnis = self.w.ausfuehren("come_here", {})
        self.assertEqual({"ok": True, "done": True, "delta": 8, "reason": ""}, ergebnis)
        self.assertEqual([Etappe("kommen", ziel="Kai")], self.u.gestartet[0][3])
        self.u.status = {"status": "gescheitert", "grund": "I cannot see you."}
        ergebnis = self.w.ausfuehren("come_here", {})
        self.assertEqual((False, True, "I cannot see you."), (ergebnis["ok"], ergebnis["done"], ergebnis["reason"]))

    def test_stop_calls_the_deterministic_stop(self):
        ergebnis = self.w.ausfuehren("stop", {})
        self.assertEqual({"ok": True, "done": True, "delta": 0, "reason": "stopped"}, ergebnis)
        self.assertEqual(1, self.u.gestoppt)

    def test_kurzstatus_is_compact_for_the_prompt(self):
        self.assertEqual({"position", "health", "food", "dimension", "inventory", "active_order", "places"},
                         set(self.w.kurzstatus()))
        self.u.snapshot["in_game"] = False
        self.assertEqual({"in_game": False}, self.w.kurzstatus())


if __name__ == "__main__":
    unittest.main()
