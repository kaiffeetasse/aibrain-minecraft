"""Tests fuer scripts/portal_site.py (reine Auswertung, keine Welt)."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import portal_site as ps  # noqa: E402


def sandbox(value="s"):
    """Alle Zellen des Standardfensters mit einem Code fuellen."""
    return {f"{x},{y},{z}": value
            for x in range(637, 643) for y in range(-55, -48) for z in range(-494, -488)}


class FrameGeometry(unittest.TestCase):
    def test_frame_has_14_cells_and_10_without_corners(self):
        self.assertEqual(len(ps.frame_cells("x", 639, -493, -54)), 14)
        self.assertEqual(len(ps.frame_cells("x", 639, -493, -54, corners=False)), 10)

    def test_frame_lies_in_one_plane(self):
        self.assertEqual({c[0] for c in ps.frame_cells("x", 639, -493, -54)}, {639})

    def test_interior_is_2x3(self):
        inside = ps.interior_cells("x", 639, -493, -54)
        self.assertEqual(len(inside), 6)
        self.assertEqual({dz for _, _, dz in inside}, {-492, -491})
        self.assertEqual({dy for _, dy, _ in inside}, {-53, -52, -51})

    def test_frame_and_interior_fill_the_4x5_face(self):
        face = set(ps.frame_cells("x", 639, -493, -54)) | set(ps.interior_cells("x", 639, -493, -54))
        self.assertEqual(len(face), 20)


class Evaluation(unittest.TestCase):
    def test_solid_window_is_ok(self):
        res = ps.evaluate(sandbox("s"), "x", 639, -493, -54)
        self.assertTrue(res["ok"], res["problems"])

    def test_air_in_back_wall_is_red(self):
        cells = sandbox("s")
        cells["638,-52,-492"] = "a"
        res = ps.evaluate(cells, "x", 639, -493, -54)
        self.assertFalse(res["ok"])
        self.assertTrue(any("Ruecken" in p for p in res["problems"]))

    def test_lava_in_window_is_red_even_if_walls_solid(self):
        cells = sandbox("s")
        cells["637,-55,-494"] = "L0"
        res = ps.evaluate(cells, "x", 639, -493, -54)
        self.assertFalse(res["ok"])
        self.assertTrue(any("Fluid" in p for p in res["problems"]))

    def test_missing_cell_counts_as_not_solid(self):
        cells = sandbox("s")
        del cells["639,-50,-493"]
        res = ps.evaluate(cells, "x", 639, -493, -54)
        self.assertFalse(res["ok"])
        self.assertTrue(any("Rahmen" in p for p in res["problems"]))


class Plan(unittest.TestCase):
    def test_plan_carves_20_cells_and_pours_14(self):
        plan = ps.pour_plan("x", 639, -493, -54)
        self.assertEqual(len(plan["carve"]), 20)
        self.assertEqual(len(plan["steps"]), 14)

    def test_every_pour_is_within_player_reach(self):
        plan = ps.pour_plan("x", 639, -493, -54)
        self.assertLessEqual(max(s["reach"] for s in plan["steps"]), 4.5)

    def test_pour_order_starts_at_the_bottom_row(self):
        plan = ps.pour_plan("x", 639, -493, -54)
        self.assertEqual(plan["steps"][0]["frame"][1], -54)


class SealedPour(unittest.TestCase):
    """F-080: die Standzelle darf nicht das Gangmaul sein (Lava laeuft sonst ins Standfeld)."""

    def test_sealed_stand_is_the_west_end_but_not_the_mouth(self):
        import portal_access as pa
        plan = ps.pour_plan("x", 639, -493, -54)
        corridor = set(pa.corridor_cells())
        stand = tuple(plan["stand"])
        self.assertIn(stand, corridor)
        self.assertEqual(stand[0], min(x for x, _, _ in corridor))  # Westende = Stand
        self.assertNotIn(stand, set(pa.PLUG_CELLS))

    def test_plug_is_the_old_mouth_and_belongs_to_both_plans(self):
        import portal_access as pa
        plan = ps.pour_plan("x", 639, -493, -54)
        self.assertEqual({tuple(c) for c in plan["plug"]}, set(pa.PLUG_CELLS))
        self.assertEqual(plan["plug"], plan["open_after"])
        dug = {tuple(c) for c in pa.plan()["order"]}
        self.assertFalse(dug & set(pa.PLUG_CELLS), "Pfropfen darf nicht im Grabbefehl stehen")

    def test_sealed_plan_is_still_in_reach_from_one_stance(self):
        plan = ps.pour_plan("x", 639, -493, -54)
        self.assertLessEqual(max(s["reach"] for s in plan["steps"]), 4.4)

    def test_unsealed_plan_keeps_the_old_geometry(self):
        plan = ps.pour_plan("x", 639, -493, -54, sealed=False)
        self.assertEqual(plan["stand"], [640, -54, -492])
        self.assertEqual(plan["plug"], [])


if __name__ == "__main__":
    unittest.main()


class LineOfSight(unittest.TestCase):
    """F-088: `reach` ist nur eine Entfernung — der Guss braucht Sichtlinie."""

    def test_open_corridor_sees_the_target(self):
        stand = (641, -54, -492)
        target = (639, -54, -492)
        # Auge steht 1,62 hoch -> Kopfzelle (641,-53,...); der Gang ist 2 hoch.
        open_cells = {(641, -54, -492), (641, -53, -492),
                      (640, -54, -492), (640, -53, -492)}
        self.assertTrue(ps.visible(ps.eye_of(stand), target, open_cells))

    def test_a_wall_cell_blocks_the_line(self):
        stand = (641, -54, -492)
        target = (639, -54, -492)
        open_cells = {(641, -54, -492), (641, -53, -492)}
        self.assertFalse(ps.visible(ps.eye_of(stand), target, open_cells))

    def test_the_planned_niche_is_not_visible_from_the_stand_cell(self):
        import portal_access
        sections = portal_access.plan()["sections"]
        dig = {(x, y, z) for sec in sections.values() for x, y, z in sec["cells"]}
        plan = ps.pour_plan("x", 639, -493, -54)
        open_cells = dig | {tuple(c) for c in plan["carve"]}
        open_cells -= {tuple(c) for c in plan["plug"]}
        rep = ps.reach_report(plan, open_cells)
        visible = [r for r in rep if r["visible"]]
        self.assertEqual(len(rep), 14)
        self.assertEqual(visible, [], "F-088: Nische x=639 liegt hinter der Gangwand x=640")
