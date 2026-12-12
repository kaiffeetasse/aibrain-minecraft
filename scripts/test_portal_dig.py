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
