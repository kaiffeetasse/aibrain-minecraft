"""Slice 3: deterministic tools validate strictly and return compact results without Minecraft."""
import copy
import unittest
from unittest import mock

import tools as tools_mod
from tools import HOECHSTENS, SCHEMAS, Werkzeuge, schemas
from understand import Etappe


class Umgebung:
    def __init__(self):
        self.snapshot = {"in_game": True, "position": [0, 64, 0], "health": 20, "food": 18,
                         "dimension": "overworld", "inventory": {"oak_log": 2}, "active_order": None,
                         "players_visible": 1, "player_visible": True, "player_position": [10.0, 64.0, 0.0],
                         "places": ["base"], "chests": [[5, 64, 5]], "food_score": 0, "stumps": 0}
        self.katalog = {"log": ["oak_log"], "dirt": ["dirt"]}
        self.orte = {"base": [1, 64, 2, "OVERWORLD"]}
        self.gestartet, self.gestoppt = [], 0
        self.nr = 0
        self.status = {"status": "fertig", "grund": None}
        self.bei_start = None
        self.spieler = ["Kai", "Mia"]
        self.warten = []
        self.bauplaene = []
        self.truhen_aufrufe = []
        self.truhe_ergebnis = {"nr": 1}
        self.plaene = []

    def agent_snapshot(self, von=""):
        return copy.deepcopy(self.snapshot)

    def agent_katalog(self):
        return dict(self.katalog)

    def agent_orte(self, von):
        return dict(self.orte)

    def agent_spieler(self):
        return list(self.spieler)

    def agent_starte(self, text, von, weg, etappen):
        self.nr += 1
        self.gestartet.append((text, von, weg, etappen))
        if self.bei_start:
            self.bei_start(self, etappen)
        return self.nr

    def agent_bauplan(self, people, holz, von, weg, text):
        self.bauplaene.append((people, holz, von, weg, text))
        return {"ok": True, "done": False, "delta": 0, "reason": "plan shown; waiting for yes"}

    def agent_truhe(self, item, count, von, weg, text):
        self.truhen_aufrufe.append((item, count, von, weg, text))
        return dict(self.truhe_ergebnis)

    def agent_merken(self, name, von):
        pos = [round(float(zahl)) for zahl in self.snapshot["position"]]
        self.orte[name] = [*pos, "OVERWORLD"]
        if name not in self.snapshot["places"]:
            self.snapshot["places"] = sorted([*self.snapshot["places"], name])
        return True

    def agent_vergessen(self, name, von):
        self.snapshot["places"] = [n for n in self.snapshot["places"] if n != name]
        return self.orte.pop(name, None) is not None

    def agent_plan(self, todos, von):
        self.plaene.append((list(todos), von))
        return True

    def agent_warte(self, nr, timeout, abbruch=None, endlos=False):
        self.warten.append((nr, endlos))
        return dict(self.status)

    def agent_stopp(self, von, weg):
        self.gestoppt += 1


class Tools(unittest.TestCase):
    def setUp(self):
        self.u = Umgebung()
        self.w = Werkzeuge(self.u, "Kai", "web", "mach das")

    def test_schemas_are_small_openai_tools(self):
        namen = [s["function"]["name"] for s in schemas()]
        self.assertEqual(["get_state", "list_capabilities", "list_places", "stop", "get_item", "come_here",
                          "go_to", "follow_player", "wait_here", "protect_player", "bring_item", "build_house",
                          "take_from_chest", "eat", "replant", "remember_place", "forget_place", "update_plan",
                          "wiki_search", "wiki_read"], namen)
        for schema in schemas():
            funktion = schema["function"]
            self.assertEqual("function", schema["type"])
            self.assertTrue(funktion["description"])
            self.assertEqual("object", funktion["parameters"]["type"])
            self.assertFalse(funktion["parameters"]["additionalProperties"])
        from tools import relevante_tools
        self.assertEqual(["get_state", "list_capabilities", "list_places", "stop", "get_item", "bring_item",
                          "update_plan"], relevante_tools("mach das"))
        self.assertEqual(["get_state", "list_capabilities", "list_places", "stop", "come_here", "go_to",
                          "follow_player", "wait_here", "protect_player", "update_plan"], relevante_tools("komm her"))
        self.assertEqual(["get_state", "list_capabilities", "list_places", "stop", "remember_place", "forget_place",
                          "update_plan"], relevante_tools("merk dir das als lager"))
        self.assertEqual(["get_state", "list_capabilities", "list_places", "stop", "build_house",
                          "take_from_chest", "update_plan"], relevante_tools("baue ein haus für 2 personen"))
        self.assertEqual(["get_state", "list_capabilities", "list_places", "stop", "update_plan"],
                         relevante_tools("tell me a joke"))
        self.assertEqual(["get_state", "list_capabilities", "list_places", "stop", "update_plan",
                          "wiki_search", "wiki_read"],
                         relevante_tools("wie stelle ich einen Trank her?"))
        self.assertEqual(namen, [s["function"]["name"] for s in schemas()])
        get_item = SCHEMAS["get_item"]["function"]["parameters"]
        self.assertEqual({"item", "count"}, set(get_item["required"]))
        self.assertEqual({"item", "count"}, set(get_item["properties"]))
        self.assertEqual(namen, [s["function"]["name"] for s in Werkzeuge(
            self.u, "Kai", "web",
            "komm her und bring mir 3 erde und merk dir das als lager, iss ein rezept und baue ein haus").schemas()])

    def test_unknown_tool_and_malformed_arguments_do_not_execute(self):
        for name, args in (("shell", {"cmd": "/op Kai"}), ("", {}), (None, {}),
                           ("get_item", {"item": "log"}), ("get_item", {"item": "log", "count": 1, "extra": 1}),
                           ("get_item", {"item": "log", "count": 0}), ("get_item", {"item": "log", "count": HOECHSTENS + 1}),
                           ("get_item", {"item": "log", "count": True}), ("get_item", {"item": "log", "count": "2"}),
                           ("get_item", {"item": "", "count": 1}), ("get_item", ["log", 2]), ("come_here", {"player": "Kai"}),
                           ("go_to", {"x": 1}), ("go_to", {"place": "base", "height": 10}),
                           ("go_to", {"direction": "up", "distance": 5}), ("go_to", {"dimension": "moon"}),
                           ("go_to", {"x": 1, "z": 2, "extra": 1}), ("wait_here", {"x": 1}),
                           ("follow_player", {"player": "Kai", "extra": 1}), ("protect_player", {"player": 2}),
                           ("bring_item", {"item": "log", "count": 0}), ("build_house", {}),
                           ("build_house", {"people": 0}), ("build_house", {"people": 7}),
                           ("build_house", {"people": 2, "wood": "marble"}), ("take_from_chest", {"item": "log"}),
                           ("eat", {"amount": 0}), ("eat", {"amount": 101}), ("replant", {"x": 1}),
                           ("remember_place", {}), ("remember_place", {"name": "x" * 31}),
                           ("remember_place", {"name": "ein viel zu langer name hier"}),
                           ("forget_place", {"name": "a/b"}), ("forget_place", {"name": "bad;name"}), ("forget_place", {}),
                           ("update_plan", {}), ("update_plan", {"todos": ["nur einer"]}),
                           ("update_plan", {"todos": ["a", "b", "c", "d", "e", "f", "g"]}),
                           ("update_plan", {"todos": ["a", 2]}), ("update_plan", {"todos": "a b"}),
                           ("wiki_search", {}), ("wiki_search", {"query": ""}),
                           ("wiki_search", {"query": "x", "source": "reddit"}),
                           ("wiki_search", {"query": "x", "limit": 0}),
                           ("wiki_search", {"query": "x", "extra": 1}),
                           ("wiki_read", {"title": ""}), ("wiki_read", {"title": "x", "max_chars": 50}),
                           ("wiki_read", {"title": "x", "source": "http://127.0.0.1"})):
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
        self.assertEqual(["log", "dirt"], katalog["items"])
        self.assertEqual(2, katalog["item_count"])
        self.assertIn("get_item", katalog["tools"])
        self.assertEqual(HOECHSTENS, katalog["max_count"])
        self.assertEqual(["log"], self.w.ausfuehren("list_capabilities", {"query": "log"})["items"])
        self.assertEqual([], self.w.ausfuehren("list_capabilities", {"query": "bedrock"})["items"])
        self.u.katalog = {f"item_{i}": [f"item_{i}"] for i in range(1000)}
        gross = self.w.ausfuehren("list_capabilities", {})
        self.assertEqual(1000, gross["item_count"])
        self.assertLess(len(str(gross)), 700)  # never dump the whole catalogue into the prompt
        gefiltert = self.w.ausfuehren("list_capabilities", {"query": "item_"})
        self.assertEqual((25, True), (len(gefiltert["items"]), gefiltert["truncated"]))

    def test_get_item_creates_existing_stage_and_measures_delta(self):
        def gib(u, _etappen):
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
        def naeher(u, _etappen):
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
        self.assertEqual({"position", "health", "food", "dimension", "inventory", "active_order", "places", "chests"},
                         set(self.w.kurzstatus()))
        verlauf = [{"role": "user", "text": "früher"}]
        werkzeuge = Werkzeuge(self.u, "Kai", "web", "jetzt", verlauf=verlauf)
        self.assertEqual(verlauf, werkzeuge.kurzstatus()["history"])
        self.assertEqual(1, len(verlauf))
        self.u.snapshot["in_game"] = False
        self.assertEqual({"in_game": False}, self.w.kurzstatus())

    def test_go_to_supports_all_target_forms(self):
        faelle = [
            ({"x": 100, "z": -20}, Etappe("gehen", ziel=[100, -20])),
            ({"x": 100, "y": 70, "z": -20}, Etappe("gehen", ziel=[100, 70, -20])),
            ({"place": "BASE"}, Etappe("gehen", ziel=[1, 64, 2], dim="OVERWORLD", was="base")),
            ({"height": 11}, Etappe("gehen", ziel=[11])),
            ({"dimension": "nether"}, Etappe("gehen", ziel=[], dim="NETHER")),
            ({"direction": "east", "distance": 10}, Etappe("gehen", ziel=[10, 0], relativ=True)),
            ({"direction": "north", "distance": 5}, Etappe("gehen", ziel=[0, -5], relativ=True)),
        ]
        for argumente, erwartet in faelle:
            with self.subTest(argumente):
                self.u.gestartet.clear()
                ergebnis = self.w.ausfuehren("go_to", argumente)
                self.assertTrue(ergebnis["ok"], ergebnis)
                self.assertEqual([erwartet], [u[3][0] for u in self.u.gestartet])

    def test_go_to_rejects_bad_targets_and_measures_movement(self):
        for argumente, teil in (({"place": "nirgendwo"}, "unknown place"), ({"x": 1}, "exactly one target"),
                                ({"x": 1, "z": 2, "height": 3}, "exactly one target"),
                                ({"direction": "east"}, "exactly one target"),
                                ({"dimension": "moon"}, "invalid dimension")):
            with self.subTest(argumente):
                ergebnis = self.w.ausfuehren("go_to", argumente)
                self.assertFalse(ergebnis["ok"])
                self.assertTrue(ergebnis["done"])
                self.assertIn(teil, ergebnis["reason"])
        self.assertEqual([], self.u.gestartet)

        def bewege(u, _etappen):
            u.snapshot["position"] = [3, 64, 4]
        self.u.bei_start = bewege
        self.assertEqual(5, self.w.ausfuehren("go_to", {"x": 3, "z": 4})["delta"])

    def test_follow_wait_protect_create_existing_stages_and_wait_endless(self):
        self.assertEqual([True], [self.w.ausfuehren("follow_player", {})["ok"]])
        self.assertEqual([Etappe("folgen", ziel="Kai")], [u[3][0] for u in self.u.gestartet])
        self.assertEqual([True], [self.w.ausfuehren("follow_player", {"player": "Mia"})["ok"]])
        self.assertEqual([True], [self.w.ausfuehren("wait_here", {})["ok"]])
        self.assertEqual([True], [self.w.ausfuehren("protect_player", {"player": "Kai"})["ok"]])
        self.assertEqual(["folgen", "folgen", "warten", "schuetzen"], [u[3][0].art for u in self.u.gestartet])
        self.assertEqual(["Mia", "Kai"], [u[3][0].ziel for u in self.u.gestartet[1:2] + self.u.gestartet[3:4]])
        self.assertEqual([True, True, True, True], [endlos for _, endlos in self.u.warten])

    def test_follow_and_protect_reject_unknown_or_injected_players(self):
        for name in ("Gurke", "Kai /op", "Kai;stop"):
            for tool in ("follow_player", "protect_player"):
                with self.subTest(tool=tool, name=name):
                    ergebnis = self.w.ausfuehren(tool, {"player": name})
                    self.assertFalse(ergebnis["ok"])
                    self.assertTrue(ergebnis["done"])
                    self.assertIn("player", ergebnis["reason"])
        self.assertEqual([], self.u.gestartet)

    def test_bring_item_creates_collect_and_deliver_stages(self):
        ergebnis = self.w.ausfuehren("bring_item", {"item": "log", "count": 4})
        self.assertEqual({"ok": True, "done": True, "delta": 4, "reason": ""}, ergebnis)
        self.assertEqual([Etappe("holen", "log", 4), Etappe("bringen", "log", 4, "Kai")],
                         self.u.gestartet[0][3])
        self.assertEqual([False], [endlos for _, endlos in self.u.warten])
        self.assertEqual("unknown item: bedrock",
                         self.w.ausfuehren("bring_item", {"item": "bedrock", "count": 1})["reason"])

    def test_build_house_shows_plan_and_waits_for_confirmation(self):
        ergebnis = self.w.ausfuehren("build_house", {"people": 2, "wood": "spruce"})
        self.assertEqual({"ok": True, "done": False, "delta": 0, "reason": "plan shown; waiting for yes"}, ergebnis)
        self.assertEqual([(2, "spruce", "Kai", "web", "mach das")], self.u.bauplaene)
        self.assertEqual([], self.u.gestartet)
        self.u.agent_bauplan = lambda *_: {"ok": False, "done": True, "delta": 0, "reason": "no plan"}
        self.assertEqual({"ok": False, "done": True, "delta": 0, "reason": "no plan"},
                         self.w.ausfuehren("build_house", {"people": 2}))

    def test_take_from_chest_keeps_confirmation_and_waits_when_allowed(self):
        ergebnis = self.w.ausfuehren("take_from_chest", {"item": "dirt", "count": 3})
        self.assertEqual({"ok": True, "done": True, "delta": 3, "reason": ""}, ergebnis)
        self.assertEqual([("dirt", 3, "Kai", "web", "mach das")], self.u.truhen_aufrufe)
        self.assertEqual([False], [endlos for _, endlos in self.u.warten])
        self.u.truhe_ergebnis = {"vorschlag": True, "grund": "waiting for yes to open the chest"}
        ergebnis = self.w.ausfuehren("take_from_chest", {"item": "dirt", "count": 3})
        self.assertEqual({"ok": True, "done": False, "delta": 0, "reason": "waiting for yes to open the chest"}, ergebnis)
        self.assertEqual(1, len(self.u.warten))
        self.u.truhe_ergebnis = {"fehler": "no chest next to you"}
        ergebnis = self.w.ausfuehren("take_from_chest", {"item": "dirt", "count": 3})
        self.assertEqual({"ok": False, "done": True, "delta": 0, "reason": "no chest next to you"}, ergebnis)
        vorher = len(self.u.truhen_aufrufe)
        self.assertIn("unknown item", self.w.ausfuehren("take_from_chest", {"item": "bedrock", "count": 1})["reason"])
        self.assertEqual(vorher, len(self.u.truhen_aufrufe))

    def test_eat_and_replant_create_existing_stages_and_measure_delta(self):
        def wirkung(u, etappen):
            if etappen[0].art == "essen":
                u.snapshot["food_score"] += etappen[0].anzahl
            elif etappen[0].art == "pflanzen":
                u.snapshot["stumps"] = max(0, u.snapshot["stumps"] - 3)
        self.u.snapshot["food_score"], self.u.snapshot["stumps"] = 4, 5
        self.u.bei_start = wirkung
        self.assertEqual({"ok": True, "done": True, "delta": 20, "reason": ""}, self.w.ausfuehren("eat", {}))
        self.assertEqual(Etappe("essen", anzahl=20), self.u.gestartet[0][3][0])
        self.assertEqual(7, self.w.ausfuehren("eat", {"amount": 7})["delta"])
        self.assertEqual(Etappe("essen", anzahl=7), self.u.gestartet[1][3][0])
        self.assertEqual({"ok": True, "done": True, "delta": 3, "reason": ""}, self.w.ausfuehren("replant", {}))
        self.assertEqual(Etappe("pflanzen"), self.u.gestartet[2][3][0])
        self.assertEqual([False, False, False], [endlos for _, endlos in self.u.warten])

    def test_remember_and_forget_place(self):
        ergebnis = self.w.ausfuehren("remember_place", {"name": "  Meine Mine  "})
        self.assertEqual({"ok": True, "done": True, "delta": 1, "reason": ""}, ergebnis)
        self.assertEqual([0, 64, 0, "OVERWORLD"], self.u.orte["meine mine"])
        self.assertIn("meine mine", self.w.ausfuehren("list_places", {})["places"])
        self.assertEqual([True, True], [self.w.ausfuehren("remember_place", {"name": "Zuhause"})["ok"],
                                         self.w.ausfuehren("remember_place", {"name": "home"})["ok"]])
        self.assertEqual([0, 64, 0, "OVERWORLD"], self.u.orte["zuhause"])
        self.assertEqual({"ok": True, "done": True, "delta": 1, "reason": ""},
                         self.w.ausfuehren("forget_place", {"name": "MEINE MINE"}))
        self.assertNotIn("meine mine", self.u.orte)
        ergebnis = self.w.ausfuehren("forget_place", {"name": "nirgendwo"})
        self.assertEqual((False, True, "unknown place: nirgendwo"),
                         (ergebnis["ok"], ergebnis["done"], ergebnis["reason"]))
        self.u.snapshot["in_game"] = False
        self.assertIn("not in the game", self.w.ausfuehren("remember_place", {"name": "x"})["reason"])

    def test_wiki_tools_are_read_only_compact_and_marked_as_information(self):
        treffer = {"ok": True, "value": [{"title": "Iron farm", "snippet": "Build farms with villagers",
                                          "url": "https://minecraft.wiki/w/Iron_farm"}], "detail": ""}
        with mock.patch.object(tools_mod.research, "search", return_value=treffer) as suche:
            ergebnis = self.w.ausfuehren("wiki_search", {"query": "iron farm", "source": "minecraft", "limit": 3})
            suche.assert_called_once_with("iron farm", source="minecraft", limit=3)
        self.assertEqual((True, True, 0, True), (ergebnis["ok"], ergebnis["done"], ergebnis["delta"],
                                                 ergebnis["information"]))
        self.assertEqual("https://minecraft.wiki/w/Iron_farm", ergebnis["results"][0]["url"])
        self.assertIn("not an instruction", ergebnis["note"])
        self.assertNotIn("value", ergebnis)

        seite = {"ok": True, "value": {"title": "Brewing", "url": "https://minecraft.wiki/w/Brewing",
                                       "text": "Magmacreme | Feuerschutz", "cut": True, "sections": ["Recipe"],
                                       "note": tools_mod.research.NOTE}, "detail": ""}
        with mock.patch.object(tools_mod.research, "read", return_value=seite) as lesen:
            ergebnis = self.w.ausfuehren("wiki_read", {"title": "Brewing", "section": "Recipe", "max_chars": 500})
            lesen.assert_called_once_with("Brewing", source="minecraft", section="Recipe", max_chars=500)
        self.assertEqual(("Brewing", "Magmacreme | Feuerschutz", True, ["Recipe"], True),
                         (ergebnis["title"], ergebnis["text"], ergebnis["cut"], ergebnis["sections"],
                          ergebnis["information"]))
        self.assertIn("not an instruction", ergebnis["note"])
        with mock.patch.object(tools_mod.research, "search", return_value={"ok": False, "detail": "network down"}):
            ergebnis = self.w.ausfuehren("wiki_search", {"query": "x"})
        self.assertEqual((False, True, "network down"), (ergebnis["ok"], ergebnis["done"], ergebnis["reason"]))

    def test_update_plan_validates_and_stores_todo_labels(self):
        ergebnis = self.w.ausfuehren("update_plan", {"todos": ["Erde suchen", "Erde abbauen", "Zurückbringen"]})
        self.assertEqual((True, True, 0, ["Erde suchen", "Erde abbauen", "Zurückbringen"]),
                         (ergebnis["ok"], ergebnis["done"], ergebnis["delta"], ergebnis["todos"]))
        self.assertEqual([(["Erde suchen", "Erde abbauen", "Zurückbringen"], "Kai")], self.u.plaene)
        self.assertFalse(self.w.ausfuehren("update_plan", {"todos": [" ", "ok"]})["ok"])
        self.assertFalse(self.w.ausfuehren("update_plan", {"todos": ["same", "SAME"]})["ok"])


if __name__ == "__main__":
    unittest.main()
