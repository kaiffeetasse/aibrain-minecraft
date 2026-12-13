"""Tests fuer scripts/portal_dig.py — Reihenfolge, Standzelle, Werkzeugpflicht.

Kein Client, keine Welt: Mod-Aufrufe und RCON sind Fakes.
"""
import unittest

import portal_dig


class OrderTest(unittest.TestCase):
    def test_reihenfolge_bleibt_und_duplikate_fliegen_raus(self):
        plan = {"order": [[1, 2, 3], [4, 5, 6], [1, 2, 3]], "supports": []}
        self.assertEqual(portal_dig.load_order(plan), [(1, 2, 3), (4, 5, 6)])

    def test_schacht_kommt_vor_der_nische(self):
        plan = {"order": [[640, -54, -493], [650, 29, -493]], "supports": []}
        self.assertEqual(portal_dig.load_order(plan)[0], (640, -54, -493))

    def test_auflage_im_grabplan_wird_gemeldet(self):
        order = [(0, 10, 0), (0, 9, 0)]
        self.assertEqual(portal_dig.support_violations(order, [[0, 9, 0]]), [(0, 9, 0)])

    def test_sauberer_plan_hat_keine_verletzung(self):
        order = [(0, 10, 0), (1, 10, 0)]
        self.assertEqual(portal_dig.support_violations(order, [[0, 9, 0]]), [])

    def test_schon_offene_zellen_fallen_aus_der_arbeit(self):
        order = [(0, 10, 0), (0, 9, 0), (0, 8, 0)]
        self.assertEqual(portal_dig.remaining(order, {(0, 9, 0)}), [(0, 10, 0), (0, 8, 0)])

    def test_echter_plan_hat_242_zellen_und_103_auflagen(self):
        import portal_access
        plan = portal_access.plan()
        order = portal_dig.load_order(plan)
        self.assertEqual(len(order), 242)
        self.assertEqual(len(plan["supports"]), 103)
        self.assertEqual(portal_dig.support_violations(order, plan["supports"]), [])
        self.assertIn((642, -54, -492), order)      # Standzelle (F-095) wird mitgegraben
        self.assertNotIn((639, -54, -493), order)   # Ruecken bleibt Fels (F-088)


class StandTest(unittest.TestCase):
    def test_gleiche_ebene_wird_bevorzugt(self):
        cell = (0, 10, 0)
        air = {(0, 12, 0), (1, 10, 0)}
        self.assertEqual(portal_dig.stand_for(cell, air), (1, 10, 0))

    def test_ohne_offene_zelle_gibt_es_keinen_stand(self):
        self.assertIsNone(portal_dig.stand_for((0, 10, 0), set()))

    def test_zu_weit_weg_zaehlt_nicht(self):
        air = {(6, 10, 0)}
        self.assertIsNone(portal_dig.stand_for((0, 10, 0), air))

    def test_stufe_darueber_ist_im_schacht_gueltig(self):
        self.assertEqual(portal_dig.stand_for((0, 10, 0), {(0, 11, 0)}), (0, 11, 0))

    def test_diagonal_zwei_bloecke_weg_ist_stand(self):
        # F-136: live 649/-54/-492 — Bot stand 647/-53/-493 (dx=-2, dy=+1, dz=-1),
        # Distanz Auge->Blockmitte 3,23 < 4,0; vorher „keine Standzelle".
        cell = (649, -54, -492)
        self.assertEqual(portal_dig.stand_for(cell, {(647, -53, -493)}), (647, -53, -493))

    def test_drift_reserve_038(self):
        # F-138: (0,12,2) liegt 3,70 weg — mit 0,4 Reserve (4,0) noch erlaubt, mit 0,8 (3,6)
        # nicht mehr: wait_arrive akzeptiert bis 0,8 daneben, live stand der Bot 4,77 weg.
        self.assertEqual(portal_dig.stand_for((0, 10, 0), {(1, 10, 2)}), (1, 10, 2))   # 2,50
        self.assertIsNone(portal_dig.stand_for((0, 10, 0), {(0, 12, 2)}))             # 3,70


class DamageTest(unittest.TestCase):
    def test_damage_wird_gelesen(self):
        hand = 'SuperAnii has the following entity data: {count: 1, Damage: 57, id: "minecraft:stone_pickaxe"}'
        self.assertEqual(portal_dig.damage_of(hand), 57)

    def test_unbenutztes_werkzeug_ist_null(self):
        hand = 'SuperAnii has the following entity data: {count: 1, id: "minecraft:stone_pickaxe"}'
        self.assertEqual(portal_dig.damage_of(hand), 0)

    def test_leere_hand_ist_none(self):
        self.assertIsNone(portal_dig.damage_of("No entity was found"))


class MineCellTest(unittest.TestCase):
    class Call:
        def __init__(self, move_ok=True, mine_ok=True):
            self.move_ok, self.mine_ok, self.seen = move_ok, mine_ok, []

        def __call__(self, path, **params):
            self.seen.append((path, params))
            if path == "/move":
                return {"ok": self.move_ok, "detail": "stuck"}
            if path == "/mine":
                return {"ok": self.mine_ok, "detail": "no path"}
            return {"ok": True}

    class Session:
        def __init__(self, hand, gone=True):
            self.hand, self.gone, self.cmds = hand, gone, []

        def command(self, cmd):
            self.cmds.append(cmd)
            if "SelectedItem" in cmd:
                return self.hand
            if "#minecraft:replaceable" in cmd:
                return "Test passed" if self.gone else "Test failed"
            return "Test failed"

    def test_glueckliche_zelle_wird_belegt(self):
        call = self.Call()
        s = self.Session('{count: 1, id: "minecraft:stone_pickaxe"}')
        air = {(1, 10, 0)}
        res = portal_dig.mine_cell(call, s, (0, 10, 0), air, "minecraft:stone_pickaxe")
        self.assertTrue(res["ok"])
        self.assertEqual([p for p, _ in call.seen], ["/move", "/mine"])
        self.assertTrue(any("#minecraft:replaceable" in c for c in s.cmds))

    def test_holzpickel_in_der_hand_graebt_trotz_stein_wunsch(self):
        # F-133: der Wunsch ist Stein, aber eine Holzspitzhacke in der Hand ist Werkzeug genug.
        call = self.Call()
        s = self.Session('{count: 1, id: "minecraft:wooden_pickaxe"}')
        res = portal_dig.mine_cell(call, s, (0, 10, 0), {(1, 10, 0)}, "minecraft:stone_pickaxe")
        self.assertTrue(res["ok"])
        self.assertEqual([p for p, _ in call.seen], ["/move", "/mine"])

    def test_falsches_werkzeug_wird_geholt_und_sonst_abgebrochen(self):
        call = self.Call()
        s = self.Session('{count: 1, id: "minecraft:jungle_planks"}')
        res = portal_dig.mine_cell(call, s, (0, 10, 0), {(1, 10, 0)},
                                   "minecraft:stone_pickaxe")
        self.assertFalse(res["ok"])
        self.assertIn("Werkzeug", res["reason"])
        self.assertIn("/hotbar", [p for p, _ in call.seen])
        self.assertNotIn("/mine", [p for p, _ in call.seen])

    def test_zelle_bleibt_fest_gilt_als_fehler(self):
        s = self.Session('{count: 1, id: "minecraft:stone_pickaxe"}', gone=False)
        res = portal_dig.mine_cell(self.Call(), s, (0, 10, 0), {(1, 10, 0)},
                                   "minecraft:stone_pickaxe")
        self.assertFalse(res["ok"])
        self.assertIn("noch fest", res["reason"])

    def test_ohne_standzelle_wird_nicht_gegraben(self):
        call = self.Call()
        s = self.Session('{count: 1, id: "minecraft:stone_pickaxe"}')
        res = portal_dig.mine_cell(call, s, (0, 10, 0), set(), "minecraft:stone_pickaxe")
        self.assertFalse(res["ok"])
        self.assertEqual(call.seen, [])

    def test_move_fehler_bricht_ab(self):
        call = self.Call(move_ok=False)
        s = self.Session('{count: 1, id: "minecraft:stone_pickaxe"}')
        res = portal_dig.mine_cell(call, s, (0, 10, 0), {(1, 10, 0)},
                                   "minecraft:stone_pickaxe")
        self.assertFalse(res["ok"])
        self.assertIn("/move", res["reason"])


if __name__ == "__main__":
    unittest.main()


class ToolBudgetTest(unittest.TestCase):
    """F-098: Hiebe statt Stuecke — ein Lauf darf nicht mitten im Schacht ohne Hacke stehen."""

    def test_frischer_steinpickel_hat_131_hiebe(self):
        plan = portal_dig.tool_plan(131, [{"id": "minecraft:stone_pickaxe", "count": 1, "damage": 0}])
        self.assertEqual(plan["remaining"], 131)
        self.assertTrue(plan["enough"])
        self.assertEqual(plan["craft"], 0)

    def test_abgenutzter_pickel_zaehlt_nur_seine_resthiebe(self):
        plan = portal_dig.tool_plan(239, [{"id": "minecraft:stone_pickaxe", "count": 1, "damage": 120}])
        self.assertEqual(plan["remaining"], 11)
        self.assertFalse(plan["enough"])
        self.assertEqual(plan["craft"], 2)          # 239-11 = 228 => 2 x 131

    def test_zwei_frische_pickel_decken_239_zellen(self):
        items = [{"id": "minecraft:stone_pickaxe", "count": 1, "damage": 0},
                 {"id": "minecraft:stone_pickaxe", "count": 1, "damage": 0}]
        plan = portal_dig.tool_plan(239, items)
        self.assertEqual(plan["remaining"], 262)
        self.assertTrue(plan["enough"])

    def test_zwei_halb_abgenutzte_pickel_reichen_nicht(self):
        # 131 + (131-40) = 222 < 239: das ist der Unterschied zwischen Stueck und Hieb.
        items = [{"id": "minecraft:stone_pickaxe", "count": 1, "damage": 0},
                 {"id": "minecraft:stone_pickaxe", "count": 1, "damage": 40}]
        plan = portal_dig.tool_plan(239, items)
        self.assertEqual(plan["remaining"], 222)
        self.assertFalse(plan["enough"])
        self.assertEqual(plan["craft"], 1)

    def test_stueckzahl_zaehlt_nicht_nur_den_ersten_eintrag(self):
        # F-099: ein Eintrag mit count: 2 sind zwei Pickel (262 Hiebe), nicht einer.
        items = [{"id": "minecraft:stone_pickaxe", "count": 2, "damage": 0}]
        plan = portal_dig.tool_plan(239, items)
        self.assertEqual(plan["remaining"], 262)
        self.assertEqual(plan["pieces"], 2)
        self.assertTrue(plan["enough"])

    def test_unbekanntes_werkzeug_ist_keine_falsche_grenze(self):
        plan = portal_dig.tool_plan(50, [{"id": "minecraft:netherite_pickaxe", "count": 1, "damage": 0}],
                                    "minecraft:netherite_pickaxe")
        self.assertIsNone(plan["remaining"])
        self.assertIn("Nutzungs-Limit", plan["note"])

    def test_offline_spieler_hat_kein_inventar(self):
        self.assertIsNone(portal_dig.inventory_items("No entity was found"))
        self.assertIsNone(portal_dig.inventory_items(""))

    def test_schaden_aus_components_wird_gelesen(self):
        raw = ('SuperAnii has the following entity data: [{Slot: 0b, count: 1, id: "minecraft:stone_pickaxe", '
               'components: {"minecraft:damage": 77}}, {Slot: 1b, count: 78, id: "minecraft:cobblestone"}]')
        items = portal_dig.inventory_items(raw)
        self.assertEqual(items[0]["id"], "minecraft:stone_pickaxe")
        self.assertEqual(items[0]["damage"], 77)
        self.assertEqual(items[1]["count"], 78)


class RconSessionTest(unittest.TestCase):
    def test_session_runs_the_command_on_the_resolved_target(self):
        """F-120: das Ziel kommt aus rcon.target, nicht aus drei env()-Aufrufen."""
        import rcon
        from unittest import mock

        def fake_target(*_a, **_k):
            return ("127.0.0.1", 25576, "devpw")

        with mock.patch.object(rcon, "target", fake_target), \
                mock.patch.object(rcon, "run", side_effect=lambda *a: f"ran {a}"):
            session = portal_dig._rcon_session("127.0.0.1")
            out = session.command("list")
        self.assertEqual(out, "ran ('127.0.0.1', 25576, 'devpw', 'list')")
