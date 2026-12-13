"""Tests für scripts/pour_test.py — Reihenfolge, Abbruch und die zwei F-092-Proben.

Kein Client, keine Welt: die Mod-Aufrufe werden durch Fakes ersetzt.
"""
import unittest

import pour_test


class BuildStepsTest(unittest.TestCase):
    def test_fill_kommt_vor_dem_guss(self):
        api = [s["api"] for s in pour_test.build_steps((641, -56, -493))]
        self.assertEqual(api.index("/bucket/fill"), 2)
        self.assertEqual(api.index("/bucket/empty"), 4)

    def test_erster_guss_trifft_die_rahmenzelle(self):
        steps = pour_test.build_steps((641, -56, -493))
        pour = [s for s in steps if s["api"] == "/bucket/empty"][0]
        self.assertEqual(tuple(int(v) for v in pour["params"].values()), pour_test.FRAME)

    def test_wasserzelle_ist_nachbar_der_rahmenzelle(self):
        self.assertEqual(pour_test.WATER_CELL[0], pour_test.FRAME[0] + 1)
        self.assertEqual(pour_test.WATER_CELL[1:], pour_test.FRAME[1:])

    def test_quelle_wird_uebergeben(self):
        steps = pour_test.build_steps((639, -56, -495))
        fill = [s for s in steps if s["api"] == "/bucket/fill"][0]
        self.assertEqual((fill["params"]["x"], fill["params"]["z"]), ("639", "-495"))


class PreflightTest(unittest.TestCase):
    class Fake:
        def __init__(self, passed):
            self.passed = passed
            self.seen = []

        def command(self, cmd):
            self.seen.append(cmd)
            return "Test passed" if any(p in cmd for p in self.passed) else "Test failed"

    def test_alle_fuenf_vorbedingungen_ok(self):
        f = self.Fake(["#minecraft:replaceable", "#minecraft:base_stone_overworld", "minecraft:air"])
        checks = pour_test.preflight(f)
        self.assertEqual(len(checks), 5)
        self.assertTrue(all(c["ok"] for c in checks), [c["name"] for c in checks if not c["ok"]])

    def test_standzelle_in_fels_wird_gemeldet(self):
        f = self.Fake(["#minecraft:replaceable", "#minecraft:base_stone_overworld"])
        checks = pour_test.preflight(f)
        failed = [c["name"] for c in checks if not c["ok"]]
        self.assertEqual(failed, ["Standzelle ausgehöhlt (Fuß + Kopf Luft)"])

    def test_gegossene_zelle_ist_keine_vorbedingung_mehr(self):
        # F-142: offene Rahmenzelle ist jetzt Vorbedingung (Grabplan hebt sie aus), die
        # alte Fels-Forderung konnte nach fertigem portal_dig nie gruen werden.
        f = self.Fake(["#minecraft:replaceable", "minecraft:lava", "minecraft:water",
                       "#minecraft:base_stone_overworld", "minecraft:air"])
        checks = pour_test.preflight(f)
        failed = [c["name"] for c in checks if not c["ok"]]
        self.assertEqual(failed, ["Rahmenzelle ist fluidfrei"])

    def test_rahmenzelle_in_fels_wird_gemeldet(self):
        f = self.Fake(["#minecraft:base_stone_overworld", "minecraft:air"])
        checks = pour_test.preflight(f)
        failed = [c["name"] for c in checks if not c["ok"]]
        self.assertEqual(failed, ["Rahmenzelle ist offen (ausgehoben)"])


class RunLiveTest(unittest.TestCase):
    def _session(self, obsidian=True, water=True):
        class S:
            def command(self, cmd):
                if "SelectedItem" in cmd:
                    return 'SelectedItem: {id: "minecraft:lava_bucket"}'
                if "minecraft:obsidian" in cmd:
                    return "Test passed" if obsidian else ""
                if "minecraft:water[level=0]" in cmd:
                    return "Test passed" if water else ""
                return "Test passed"
        return S()

    def test_gruen_wenn_obsidian_und_quelle_stehen(self):
        calls = []

        def call(path, **params):
            calls.append(path)
            return {"ok": True}

        self.assertEqual(pour_test.run_live(call, self._session(), (641, -56, -493)), 0)
        self.assertEqual(calls[0], "/hotbar")

    def test_abbruch_wenn_fuellen_nicht_ok(self):
        state = {"n": 0}

        def call(path, **params):
            state["n"] += 1
            return {"ok": path != "/bucket/fill", "detail": "hand ist bucket"}

        self.assertEqual(pour_test.run_live(call, self._session(), (641, -56, -493)), 1)
        self.assertEqual(state["n"], 3)

    def test_rot_wenn_wasserquelle_verbraucht_ist(self):
        def call(path, **params):
            return {"ok": True}

        code = pour_test.run_live(call, self._session(obsidian=True, water=False),
                                  (641, -56, -493))
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()


class RconSessionTest(unittest.TestCase):
    def test_session_runs_the_command_on_the_resolved_target(self):
        """F-120: das Ziel kommt aus rcon.target, nicht aus drei env()-Aufrufen."""
        import rcon
        from unittest import mock

        def fake_target(*_a, **_k):
            return ("127.0.0.1", 25576, "devpw")

        with mock.patch.object(rcon, "target", fake_target), \
                mock.patch.object(rcon, "run", side_effect=lambda *a: f"ran {a}"):
            session = pour_test._rcon_session("127.0.0.1")
            out = session.command("list")
        self.assertEqual(out, "ran ('127.0.0.1', 25576, 'devpw', 'list')")
