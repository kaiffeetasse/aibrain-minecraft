"""Slice 3: bounded tool-calling loop and worker integration, with scripted LLM and fake body."""
import copy
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import agent
import planner
from orderbook import Auftragsbuch
from telemetry import Spuren
from test_tools import Umgebung
from test_worker import Attrappe
from tools import Werkzeuge
from worker import Arbeiter


def antwort_text(text: str) -> dict:
    return {"role": "assistant", "content": text}


def antwort_tool(name: str, argumente, call_id: str = "c1") -> dict:
    roh = argumente if isinstance(argumente, str) else json.dumps(argumente)
    return {"role": "assistant", "content": "", "tool_calls": [
        {"id": call_id, "type": "function", "function": {"name": name, "arguments": roh}}]}


class LLM:
    def __init__(self, antworten):
        self.antworten = list(antworten)
        self.aufrufe = []

    def __call__(self, modell, nachrichten, schemas):
        self.aufrufe.append((modell, copy.deepcopy(nachrichten), schemas))
        if not self.antworten:
            raise AssertionError("scripted LLM has no response left")
        item = self.antworten.pop(0)
        if isinstance(item, Exception):
            raise item
        return item, {"prompt_tokens": 10, "completion_tokens": 5}


class AgentLoop(unittest.TestCase):
    def setUp(self):
        self.u = Umgebung()
        self.w = Werkzeuge(self.u, "Kai", "web", "mach das")
        self.spur = []

    def laufen(self, frage, **werte):
        return agent.laufen("mach das", self.w, spur=self.spur.append, timeout=werte.pop("timeout", 5.0),
                            modelle=werte.pop("modelle", ("fake",)), frage=frage, **werte)

    def test_scripted_tool_calls_act_and_then_answer(self):
        def bei_start(u, _etappen):
            etappe = u.gestartet[-1][3][0]
            if etappe.art == "holen":
                u.snapshot["inventory"] = {"oak_log": 5}
            elif etappe.art == "kommen":
                u.snapshot["position"] = [8, 64, 0]
        self.u.bei_start = bei_start
        llm = LLM([antwort_tool("get_item", {"item": "log", "count": 3}),
                   antwort_tool("come_here", {}, "c2"), antwort_text("Fertig.")])
        ergebnis = self.laufen(llm)
        self.assertEqual("Fertig.", ergebnis["antwort"])
        self.assertTrue(ergebnis["ok"])
        self.assertEqual(["get_item", "come_here"], [t["tool"] for t in ergebnis["trace"]])
        self.assertEqual([True, True], [t["ok"] for t in ergebnis["trace"]])
        self.assertEqual([3, 8], [t["delta"] for t in ergebnis["trace"]])
        self.assertEqual(self.spur, ergebnis["trace"])
        self.assertEqual(["holen", "kommen"], [u[3][0].art for u in self.u.gestartet])
        self.assertEqual({"model": "fake", "tokens": 45, "usd": 0.0, "steps": 3, "tools": 2}, ergebnis["info"])
        self.assertEqual(3, len(llm.aufrufe))
        system = llm.aufrufe[0][1][0]["content"]
        user = llm.aufrufe[0][1][1]["content"]
        self.assertIn("Never write server commands", system)
        self.assertIn("Request: mach das", user)
        self.assertIn("State:", user)
        self.assertEqual(["get_state", "list_capabilities", "list_places", "stop", "get_item", "bring_item", "update_plan"],
                         [s["function"]["name"] for s in llm.aufrufe[0][2]])

    def test_update_plan_tool_returns_todo_labels(self):
        llm = LLM([antwort_tool("update_plan", {"todos": ["Erde suchen", "Erde holen"]}),
                   antwort_text("Alles klar.")])
        ergebnis = self.laufen(llm)
        self.assertEqual(["Erde suchen", "Erde holen"], ergebnis["todos"])
        self.assertTrue(ergebnis["ok"])
        self.assertEqual(["update_plan"], [t["tool"] for t in ergebnis["trace"]])
        self.assertEqual([(["Erde suchen", "Erde holen"], "Kai")], self.u.plaene)

    def test_malformed_and_unknown_tool_calls_go_back_to_model(self):
        llm = LLM([antwort_tool("get_item", "{kaputt"), antwort_tool("run_command", {"cmd": "op Kai"}, "c2"),
                   antwort_text("Not possible.")])
        ergebnis = self.laufen(llm)
        self.assertEqual("Not possible.", ergebnis["antwort"])
        self.assertEqual(2, len(ergebnis["trace"]))
        self.assertFalse(ergebnis["trace"][0]["ok"])
        self.assertIn("invalid arguments", ergebnis["trace"][0]["reason"])
        self.assertFalse(ergebnis["trace"][1]["ok"])
        self.assertIn("unknown tool: run_command", ergebnis["trace"][1]["reason"])
        self.assertEqual([], self.u.gestartet)
        tool_nachricht = llm.aufrufe[1][1][-1]
        self.assertEqual("tool", tool_nachricht["role"])
        self.assertIn("invalid arguments", tool_nachricht["content"])
        tool_nachricht2 = llm.aufrufe[2][1][-1]
        self.assertIn("unknown tool: run_command", tool_nachricht2["content"])

    def test_failed_tool_ends_with_reason_instead_of_looping(self):
        llm = LLM([antwort_tool("get_item", {"item": "bedrock", "count": 1}),
                   antwort_tool("get_item", {"item": "bedrock", "count": 1})])
        ergebnis = self.laufen(llm)
        self.assertFalse(ergebnis["ok"])
        self.assertEqual("unknown item: bedrock", ergebnis["antwort"])
        self.assertEqual(2, len(llm.aufrufe))
        self.assertEqual(2, len(ergebnis["trace"]))
        self.assertEqual([], self.u.gestartet)

    def test_loop_limit_stops_endless_tool_calls(self):
        class Endlos(LLM):
            def __call__(self, modell, nachrichten, schemas):
                self.aufrufe.append((modell, copy.deepcopy(nachrichten), schemas))
                return antwort_tool("get_state", {}), {"prompt_tokens": 1, "completion_tokens": 1}
        llm = Endlos([])
        ergebnis = self.laufen(llm, max_schritte=3)
        self.assertFalse(ergebnis["ok"])
        self.assertEqual("I stopped after too many steps.", ergebnis["antwort"])
        self.assertEqual(3, len(llm.aufrufe))
        self.assertEqual(3, len(ergebnis["trace"]))

    def test_wall_clock_timeout_stops_a_slow_model(self):
        def langsam(modell, nachrichten, schemas):
            time.sleep(0.08)
            return antwort_text("zu spaet"), {"prompt_tokens": 1, "completion_tokens": 1}
        start = time.monotonic()
        ergebnis = self.laufen(langsam, timeout=0.03)
        self.assertFalse(ergebnis["ok"])
        self.assertEqual(agent.TIMEOUT_ANTWORT, ergebnis["antwort"])
        self.assertLess(time.monotonic() - start, 1.0)
        self.assertEqual(2, ergebnis["info"]["tokens"])

    def test_model_error_falls_back_to_next_model(self):
        aufrufe = []

        def frage(modell, nachrichten, schemas):
            aufrufe.append(modell)
            if modell == "kaputt":
                raise OSError("network down")
            return antwort_text("Fallback."), {"prompt_tokens": 7, "completion_tokens": 3}

        ergebnis = agent.laufen("mach das", self.w, timeout=5.0, modelle=("kaputt", "gut"), frage=frage)
        self.assertEqual("Fallback.", ergebnis["antwort"])
        self.assertEqual(["kaputt", "gut"], aufrufe)
        self.assertEqual({"model": "gut", "tokens": 10, "usd": 0.0, "steps": 1, "tools": 0}, ergebnis["info"])

    def test_budget_exhaustion_skips_paid_models(self):
        with tempfile.TemporaryDirectory() as ordner:
            with mock.patch.object(planner.models, "LEDGER", Path(ordner) / "cost.jsonl"), \
                    mock.patch.object(planner.models, "BUDGET", 0.0), \
                    mock.patch.object(planner.models, "spent", return_value=0.0), \
                    mock.patch.object(planner.models, "_key", return_value="frei"), \
                    mock.patch.object(planner, "deepseek_schluessel", return_value="tief"), \
                    mock.patch.object(planner, "_post", autospec=True, side_effect=self._post_ok) as post:
                ergebnis = agent.laufen("hello", self.w, timeout=5.0, frage=None)
        self.assertEqual("Hi", ergebnis["antwort"])
        self.assertTrue(post.called)
        modelle = [aufruf.args[2]["model"] for aufruf in post.call_args_list]
        self.assertTrue(all(not m.startswith("deepseek") for m in modelle))
        self.assertEqual(planner.KOSTENLOS[0], modelle[0])

    @staticmethod
    def _post_ok(api, schluessel, daten):
        return {"choices": [{"message": {"role": "assistant", "content": "Hi"}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5}}

    def test_budget_exhaustion_without_any_fallback_model_answers_short(self):
        with mock.patch.object(planner.models, "BUDGET", 0.0), \
                mock.patch.object(planner.models, "spent", return_value=0.0), \
                mock.patch.object(planner.models, "_key", side_effect=planner.models.NoModel), \
                mock.patch.object(planner, "deepseek_schluessel", return_value="tief"), \
                mock.patch.object(planner, "_post") as post:
            ergebnis = agent.laufen("hello", self.w, timeout=5.0, frage=None)
        self.assertEqual(agent.KEIN_MODELL, ergebnis["antwort"])
        self.assertFalse(ergebnis["ok"])
        post.assert_not_called()

    def test_cancellation_interrupts_tool_wait_quickly(self):
        class Wartend(Umgebung):
            def agent_warte(self, nr, timeout, abbruch=None, endlos=False):
                ende = time.monotonic() + timeout
                while time.monotonic() < ende:
                    if abbruch is not None and abbruch.is_set():
                        return {"status": "abgebrochen", "grund": "stopped"}
                    time.sleep(0.01)
                return {"status": "timeout", "grund": "timed out"}
        self.u = Wartend()
        werkzeuge = Werkzeuge(self.u, "Kai", "web", "mach das")
        abbruch = threading.Event()
        llm = LLM([antwort_tool("get_item", {"item": "log", "count": 1})])
        ergebnis = {}

        def arbeit():
            ergebnis.update(agent.laufen("mach das", werkzeuge, abbruch=abbruch, timeout=5.0,
                                         modelle=("fake",), frage=llm))
        thread = threading.Thread(target=arbeit)
        thread.start()
        time.sleep(0.05)
        t0 = time.monotonic()
        abbruch.set()
        thread.join(1.0)
        self.assertFalse(thread.is_alive())
        self.assertLess(time.monotonic() - t0, 0.5)
        self.assertTrue(ergebnis["abgebrochen"])
        self.assertEqual("", ergebnis["antwort"])
        self.assertEqual(1, len(ergebnis["trace"]))
        self.assertFalse(ergebnis["trace"][0]["ok"])


class ArbeiterAgent(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ordner = Path(self.tmp.name)
        self.k = Attrappe()
        self.buch = Auftragsbuch(self.ordner / "buch.json")
        self.spuren = Spuren(self.ordner)

    def agent_fn(self, llm):
        def laufen(satz, werkzeuge, abbruch, spur, timeout):
            return agent.laufen(satz, werkzeuge, abbruch=abbruch, spur=spur, timeout=timeout,
                                modelle=("fake",), frage=llm)
        return laufen

    def treibe(self, a, bedingung, timeout=3.0, sim=None):
        ende = time.monotonic() + timeout
        while time.monotonic() < ende:
            if sim:
                sim(self.k)
            a.schritt()
            if bedingung():
                return True
            time.sleep(0.005)
        return False

    def test_multi_step_get_item_then_come_here_changes_server_state(self):
        llm = LLM([antwort_tool("get_item", {"item": "log", "count": 3}),
                   antwort_tool("come_here", {}, "c2"), antwort_text("Alles erledigt.")])

        def sim(k):
            if k.auftrag_.get("status") != "laeuft":
                return
            befehl = k.auftrag_.get("befehl", "")
            if befehl == "get log 3":
                k.inventar = {"oak_log": 3}
                k.auftrag_["status"] = "fertig"
            elif befehl == "goto 30 64 0":
                k.pos = [29.0, 64.0, 0.0]
                k.auftrag_["status"] = "fertig"

        a = Arbeiter(self.k, self.buch, ["Kai"], spuren=self.spuren, agent=self.agent_fn(llm), agent_timeout=5.0)
        a.schritt()
        self.k.sagt("Kai", "mach irgendwas mit holz")
        self.assertTrue(self.treibe(a, lambda: any("Alles erledigt." in text for _, text in self.k.gesagt), sim=sim))
        self.assertEqual({"oak_log": 3}, self.k.inventar)
        self.assertIn("get log 3", self.k.befehle)
        self.assertIn("goto 30 64 0", self.k.befehle)
        self.assertEqual(["fertig", "fertig"], [auftrag["status"] for auftrag in self.buch.liste()])
        protokoll = " ".join(zeile["text"] for zeile in a.protokoll)
        self.assertIn("Agent:", protokoll)
        self.assertIn("get_item", protokoll)
        self.assertIn("come_here", protokoll)
        metrik = [json.loads(zeile) for zeile in (self.ordner / "metrics.jsonl").read_text().splitlines() if zeile]
        agent_zeilen = [zeile for zeile in metrik if zeile["route"] == "agent"]
        self.assertEqual(1, len(agent_zeilen))
        self.assertEqual(("fake", 45, False), (agent_zeilen[0]["model"], agent_zeilen[0]["tokens"],
                                               agent_zeilen[0]["cache_hit"]))

    def test_force_flag_sends_even_known_rule_through_agent(self):
        llm = LLM([antwort_text("Vom Agenten.")])
        a = Arbeiter(self.k, self.buch, ["Kai"], spuren=self.spuren, agent=self.agent_fn(llm), agent_force=True)
        a.schritt()
        self.k.sagt("Kai", "hol 5 Holz")
        self.assertTrue(self.treibe(a, lambda: any("Vom Agenten." in text for _, text in self.k.gesagt)))
        self.assertEqual([], self.k.befehle)
        self.assertEqual([], self.buch.liste())
        self.assertEqual(1, len(llm.aufrufe))
        self.assertEqual(1, sum(zeile["route"] == "agent" for zeile in
                                [json.loads(z) for z in (self.ordner / "metrics.jsonl").read_text().splitlines() if z]))

    def test_agent_prompt_gets_bounded_history_without_current_request(self):
        llm = LLM([antwort_text("Erledigt.")])
        a = self.arbeit_mit_agent(llm)
        a.schritt()
        self.k.sagt("Kai", "wie geht es dir?")
        a.schritt()
        self.k.sagt("Kai", "mach irgendwas mit holz")
        self.assertTrue(self.treibe(a, lambda: any("Erledigt." in text for _, text in self.k.gesagt)))
        user = llm.aufrufe[0][1][1]["content"]
        state = json.loads(user.split("\n", 1)[0].removeprefix("State: "))
        self.assertEqual(["wie geht es dir?", "Health 20 of 20, food 20 of 20."],
                         [t["text"] for t in state["history"]])
        self.assertEqual(["user", "bot"], [t["role"] for t in state["history"]])
        self.assertNotIn("mach irgendwas mit holz", json.dumps(state["history"]))
        self.assertEqual(4, len(a.verlauf.fuer("Kai")))
        self.assertEqual(["wie geht es dir?", "Health 20 of 20, food 20 of 20.",
                          "mach irgendwas mit holz", "Erledigt."],
                         [t["text"] for t in a.verlauf.fuer("Kai")])

    def arbeit_mit_agent(self, llm):
        self.spuren = Spuren(self.ordner)
        return Arbeiter(self.k, self.buch, ["Kai"], spuren=self.spuren, agent=self.agent_fn(llm), agent_timeout=5.0)

    def test_unknown_sentence_uses_agent_before_planner_when_enabled(self):
        llm = LLM([antwort_text("Vom Agenten.")])

        def planner(*_):
            self.fail("der Planner darf im Agentenmodus nicht vorher laufen")

        a = Arbeiter(self.k, self.buch, ["Kai"], planer=planner, spuren=self.spuren,
                     agent=self.agent_fn(llm))
        a.schritt()
        self.k.sagt("Kai", "mach irgendwas mit holz")
        self.assertTrue(self.treibe(a, lambda: any("Vom Agenten." in text for _, text in self.k.gesagt)))
        self.assertEqual(1, len(llm.aufrufe))
        self.assertEqual("agent", [json.loads(z)["route"] for z in
                                   (self.ordner / "metrics.jsonl").read_text().splitlines() if z][-1])

    def test_without_force_rules_still_win_over_agent(self):
        llm = LLM([antwort_text("Darf nicht laufen.")])
        aufrufe = []

        def agent_fn(satz, werkzeuge, abbruch, spur, timeout):
            aufrufe.append(satz)
            return self.agent_fn(llm)(satz, werkzeuge, abbruch, spur, timeout)

        a = Arbeiter(self.k, self.buch, ["Kai"], spuren=self.spuren, agent=agent_fn)
        a.schritt()
        self.k.sagt("Kai", "hol 5 Holz")
        a.schritt()
        self.assertEqual([], aufrufe)
        self.assertEqual(["get log 5"], self.k.befehle)

    def test_stop_cancels_a_running_agent_tool_quickly(self):
        llm = LLM([antwort_tool("get_item", {"item": "log", "count": 5})])
        a = Arbeiter(self.k, self.buch, ["Kai"], spuren=self.spuren, agent=self.agent_fn(llm), agent_timeout=10.0)
        a.schritt()
        self.k.sagt("Kai", "mach irgendwas mit holz")
        self.assertTrue(self.treibe(a, lambda: "get log 5" in self.k.befehle, timeout=2.0))
        self.k.sagt("Kai", "stopp")
        t0 = time.monotonic()
        a.schritt()
        self.assertGreaterEqual(self.k.stopps, 1)
        self.assertIn("Stopped.", self.k.gesagt[-1][1])
        self.assertTrue(self.treibe(a, lambda: not a.agent_events, timeout=1.5))
        self.assertLess(time.monotonic() - t0, 1.5)
        self.assertEqual("abgebrochen", self.buch.liste()[-1]["status"])
        self.assertEqual(1, len(llm.aufrufe))
        self.assertFalse(any("Something went wrong" in text for _, text in self.k.gesagt))

    def test_go_to_then_wait_here_changes_position_and_keeps_waiting_order(self):
        llm = LLM([antwort_tool("go_to", {"x": 10, "z": 20}),
                   antwort_tool("wait_here", {}, "c2"), antwort_text("Bin da.")])

        def sim(k):
            if k.auftrag_.get("status") != "laeuft":
                return
            if k.auftrag_.get("befehl") == "goto 10 20":
                k.pos = [10.0, 64.0, 20.0]
                k.auftrag_["status"] = "fertig"

        a = Arbeiter(self.k, self.buch, ["Kai"], spuren=self.spuren, agent=self.agent_fn(llm), agent_timeout=5.0)
        a.schritt()
        self.k.sagt("Kai", "mach irgendwas mit holz")
        self.assertTrue(self.treibe(a, lambda: any("Bin da." in text for _, text in self.k.gesagt), sim=sim))
        self.assertEqual([10.0, 64.0, 20.0], self.k.pos)
        self.assertEqual(["goto 10 20", "goto 10 64 20"], self.k.befehle)
        self.assertEqual(["fertig", "laeuft"], [auftrag["status"] for auftrag in self.buch.liste()])
        protokoll = " ".join(zeile["text"] for zeile in a.protokoll)
        self.assertIn('"tool":"go_to"', protokoll)
        self.assertIn('"tool":"wait_here"', protokoll)

    def test_follow_and_protect_tools_start_running_orders(self):
        for tool, args, befehl, art in (("follow_player", {"player": "Kai"}, "follow Kai", "folgen"),
                                        ("protect_player", {"player": "Kai"}, "protect Kai", "schuetzen")):
            with self.subTest(tool=tool), tempfile.TemporaryDirectory() as ordner:
                self.k, self.buch = Attrappe(), Auftragsbuch(Path(ordner) / "buch.json")
                self.spuren = Spuren(Path(ordner))
                llm = LLM([antwort_tool(tool, args), antwort_text("Erledigt.")])
                a = Arbeiter(self.k, self.buch, ["Kai"], spuren=self.spuren,
                             agent=self.agent_fn(llm), agent_timeout=5.0)
                a.schritt()
                self.k.sagt("Kai", "mach irgendwas mit holz")
                self.assertTrue(self.treibe(a, lambda: any("Erledigt." in text for _, text in self.k.gesagt)))
                self.assertIn(befehl, self.k.befehle)
                auftrag = self.buch.liste()[-1]
                self.assertEqual((art, "laeuft"), (auftrag["etappen"][0]["art"], auftrag["status"]))

    def test_build_house_tool_keeps_yes_confirmation(self):
        llm = LLM([antwort_tool("build_house", {"people": 2, "wood": "spruce"}),
                   antwort_text("Say yes or no.")])
        a = Arbeiter(self.k, self.buch, ["Kai"], spuren=self.spuren, agent=self.agent_fn(llm), agent_timeout=5.0)
        a.schritt()
        self.k.sagt("Kai", "mach irgendwas mit holz")
        self.assertTrue(self.treibe(a, lambda: any("Say yes or no." in text for _, text in self.k.gesagt)))
        self.assertEqual([], self.buch.liste())
        self.assertIn("Kai", a.vorschlaege)
        self.assertTrue(any(text.startswith("Plan: ") for _, text in self.k.gesagt))
        self.assertFalse(any("build " in befehl for befehl in self.k.befehle))
        self.k.sagt("Kai", "ja")
        self.assertTrue(self.treibe(a, lambda: any(b.startswith("build for_2 32 64 -4 spruce")
                                                  for b in self.k.befehle), timeout=1.0))

    def test_take_from_chest_tool_keeps_foreign_chest_confirmation(self):
        llm = LLM([antwort_tool("take_from_chest", {"item": "dirt", "count": 2}),
                   antwort_text("May I open it?")])
        a = Arbeiter(self.k, self.buch, ["Kai"], spuren=self.spuren, agent=self.agent_fn(llm), agent_timeout=5.0)
        a.schritt()
        self.k.sagt("Kai", "mach irgendwas mit holz")
        self.assertTrue(self.treibe(a, lambda: any("May I open it?" in text for _, text in self.k.gesagt)))
        self.assertEqual([], self.buch.liste())
        self.assertEqual([], self.k.freigaben)
        self.assertIn("Kai", a.vorschlaege)
        self.k.sagt("Kai", "ja")
        self.assertTrue(self.treibe(a, lambda: any(b.startswith("take 31 64 1 dirt 2") for b in self.k.befehle),
                                    timeout=1.0))
        self.assertEqual([([31, 64, 1], True)], self.k.freigaben)

    def test_take_from_chest_free_runs_take_and_delivery(self):
        self.k.truhe_frei = True
        llm = LLM([antwort_tool("take_from_chest", {"item": "dirt", "count": 2}),
                   antwort_text("Geholt.")])

        def sim(k):
            if k.auftrag_.get("status") != "laeuft":
                return
            befehl = k.auftrag_.get("befehl", "")
            if befehl == "take 31 64 1 dirt 2":
                k.inventar = {"dirt": 2}
                k.auftrag_["status"] = "fertig"
            elif befehl == "give Kai dirt 2":
                k.inventar = {}
                k.auftrag_["status"] = "fertig"

        a = Arbeiter(self.k, self.buch, ["Kai"], spuren=self.spuren, agent=self.agent_fn(llm), agent_timeout=5.0)
        a.schritt()
        self.k.sagt("Kai", "mach irgendwas mit holz")
        self.assertTrue(self.treibe(a, lambda: any("Geholt." in text for _, text in self.k.gesagt), sim=sim))
        self.assertIn("take 31 64 1 dirt 2", self.k.befehle)
        self.assertIn("give Kai dirt 2", self.k.befehle)
        self.assertEqual("fertig", self.buch.liste()[-1]["status"])

    def test_update_plan_labels_attach_to_the_next_agent_order(self):
        llm = LLM([antwort_tool("update_plan", {"todos": ["Erde holen", "Erde bringen"]}),
                   antwort_tool("get_item", {"item": "dirt", "count": 2}, "c2"), antwort_text("Geholt.")])

        def sim(k):
            if k.auftrag_.get("status") == "laeuft" and k.auftrag_.get("befehl") == "get dirt 2":
                k.inventar = {"dirt": 2}
                k.auftrag_["status"] = "fertig"

        a = Arbeiter(self.k, self.buch, ["Kai"], spuren=self.spuren, agent=self.agent_fn(llm), agent_timeout=5.0)
        a.schritt()
        self.k.sagt("Kai", "mach irgendwas mit holz")
        self.assertTrue(self.treibe(a, lambda: any("Geholt." in text for _, text in self.k.gesagt), sim=sim))
        auftrag = self.buch.liste()[-1]
        self.assertEqual(["Erde holen", "Erde bringen"], [t["text"] for t in auftrag["todos"]])
        self.assertEqual(["fertig", "fertig"], [t["status"] for t in auftrag["todos"]])

    def test_remember_and_forget_place_tools_update_book(self):
        llm = LLM([antwort_tool("remember_place", {"name": "mine"}), antwort_tool("list_places", {}, "c2"),
                   antwort_tool("forget_place", {"name": "mine"}, "c3"), antwort_text("Vergessen.")])
        a = Arbeiter(self.k, self.buch, ["Kai"], spuren=self.spuren, agent=self.agent_fn(llm), agent_timeout=5.0)
        a.schritt()
        self.k.sagt("Kai", "mach irgendwas mit holz")
        self.assertTrue(self.treibe(a, lambda: any("Vergessen." in text for _, text in self.k.gesagt)))
        self.assertEqual({}, self.buch.orte_fuer("Kai"))
        protokoll = " ".join(zeile["text"] for zeile in a.protokoll)
        for name in ("remember_place", "list_places", "forget_place"):
            self.assertIn(f'"tool":"{name}"', protokoll)


if __name__ == "__main__":
    unittest.main()
