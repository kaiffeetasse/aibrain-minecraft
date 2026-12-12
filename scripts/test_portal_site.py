"""Tests fuer scripts/portal_site.py (reine Auswertung, keine Welt)."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import portal_site as ps  # noqa: E402

PLANE = 640


def sandbox(value="s"):
    """Alle Zellen des Standardfensters mit einem Code fuellen."""
    return {f"{x},{y},{z}": value
            for x in range(637, 645) for y in range(-55, -48) for z in range(-494, -488)}


class FrameGeometry(unittest.TestCase):
    def test_frame_has_14_cells_and_10_without_corners(self):
        self.assertEqual(len(ps.frame_cells("x", PLANE, -493, -54)), 14)
        self.assertEqual(len(ps.frame_cells("x", PLANE, -493, -54, corners=False)), 10)

    def test_frame_lies_in_one_plane(self):
        self.assertEqual({c[0] for c in ps.frame_cells("x", PLANE, -493, -54)}, {PLANE})

    def test_interior_is_2x3(self):
        inside = ps.interior_cells("x", PLANE, -493, -54)
        self.assertEqual(len(inside), 6)
        self.assertEqual({dz for _, _, dz in inside}, {-492, -491})
        self.assertEqual({dy for _, dy, _ in inside}, {-53, -52, -51})

    def test_frame_and_interior_fill_the_4x5_face(self):
        face = set(ps.frame_cells("x", PLANE, -493, -54)) | set(ps.interior_cells("x", PLANE, -493, -54))
        self.assertEqual(len(face), 20)


class Evaluation(unittest.TestCase):
    def test_solid_window_is_ok(self):
        res = ps.evaluate(sandbox("s"), "x", PLANE, -493, -54, depth=3)
        self.assertTrue(res["ok"], res["problems"])

    def test_air_in_back_wall_is_red(self):
        cells = sandbox("s")
        cells["639,-52,-492"] = "a"
        res = ps.evaluate(cells, "x", PLANE, -493, -54, depth=3)
        self.assertFalse(res["ok"])
        self.assertTrue(any("Ruecken" in p for p in res["problems"]))

    def test_air_behind_the_stand_room_is_red(self):
        """Front ist die Wand hinter dem Aufstellraum (x643), nicht die Molde."""

        cells = sandbox("s")
        cells["643,-52,-492"] = "a"
        res = ps.evaluate(cells, "x", PLANE, -493, -54, depth=3)
        self.assertFalse(res["ok"])
        self.assertTrue(any("Front" in p for p in res["problems"]))

    def test_lava_in_window_is_red_even_if_walls_solid(self):
        cells = sandbox("s")
        cells["637,-55,-494"] = "L0"
        res = ps.evaluate(cells, "x", PLANE, -493, -54, depth=3)
        self.assertFalse(res["ok"])
        self.assertTrue(any("Fluid" in p for p in res["problems"]))

    def test_missing_cell_counts_as_not_solid(self):
        cells = sandbox("s")
        del cells["640,-50,-493"]
        res = ps.evaluate(cells, "x", PLANE, -493, -54, depth=3)
        self.assertFalse(res["ok"])
        self.assertTrue(any("Rahmen" in p for p in res["problems"]))

    def test_depth_defaults_to_the_old_one_layer_geometry(self):
        cells = sandbox("s")
        res = ps.evaluate(cells, "x", 639, -493, -54)
        self.assertTrue(res["ok"], res["problems"])


class Plan(unittest.TestCase):
    def test_plan_carves_three_layers_and_pours_14(self):
        plan = ps.pour_plan("x", PLANE, -493, -54)
        self.assertEqual(len(plan["carve"]), 60)
        self.assertEqual({c[0] for c in plan["carve"]}, {640, 641, 642})
        self.assertEqual(len(plan["steps"]), 14)

    def test_every_pour_is_within_player_reach(self):
        plan = ps.pour_plan("x", PLANE, -493, -54)
        self.assertLessEqual(max(s["reach"] for s in plan["steps"]), 4.4)

    def test_pour_order_starts_at_the_bottom_row(self):
        plan = ps.pour_plan("x", PLANE, -493, -54)
        self.assertEqual(plan["steps"][0]["frame"][1], -54)

    def test_needed_cells_are_far_fewer_than_the_old_window(self):
        todo = ps.needed_cells("x", PLANE, -493, -54, 3)
        self.assertEqual(len(todo), len(set(todo)))
        self.assertLess(len(todo), 120, "nur Rahmen/Innen/Ruecken/Front/Sohle lesen")
        self.assertIn((639, -52, -492), todo, "Ruecken wird gemessen")
        self.assertIn((643, -52, -492), todo, "Frontwand hinter dem Stand wird gemessen")


class StandGeometry(unittest.TestCase):
    """F-088: der Stand steht im Aufstellraum, nicht im Gangmaul."""

    def test_stand_is_the_front_room_two_cells_from_the_mould(self):
        import portal_access as pa
        plan = ps.pour_plan("x", PLANE, -493, -54)
        self.assertEqual(plan["stand"], list(pa.STAND_CELL))
        self.assertEqual(plan["stand"], [642, -54, -492])
        self.assertEqual(plan["plug"], [], "kein Pfropfen mehr (F-088)")

    def test_one_layer_geometry_keeps_the_old_plug(self):
        plan = ps.pour_plan("x", 639, -493, -54, depth=1)
        self.assertEqual(plan["stand"], [641, -54, -492])
        self.assertEqual(len(plan["plug"]), 2)


class LineOfSight(unittest.TestCase):
    """F-088: `reach` ist nur eine Entfernung — der Guss braucht Sichtlinie."""

    def test_open_corridor_sees_the_target(self):
        stand = (641, -54, -492)
        target = (640, -54, -492)
        # Gang 2 hoch + die ganze Molden-Ebene x640 ausgehoe hlt (carve).
        open_cells = {(641, -54, -492), (641, -53, -492)}
        open_cells |= {(640, y, z) for y in range(-54, -49) for z in range(-493, -489)}
        self.assertTrue(ps.visible(ps.eye_of(stand), target, open_cells))

    def test_a_wall_cell_blocks_the_line(self):
        stand = (641, -54, -492)
        target = (640, -54, -492)
        open_cells = {(641, -54, -492), (641, -53, -492)}
        self.assertFalse(ps.visible(ps.eye_of(stand), target, open_cells))

    def test_the_new_geometry_sees_all_14_cells(self):
        import portal_access
        sections = portal_access.plan()["sections"]
        dig = {(x, y, z) for sec in sections.values() for x, y, z in sec["cells"]}
        plan = ps.pour_plan("x", PLANE, -493, -54)
        open_cells = dig | {tuple(c) for c in plan["carve"]}
        open_cells -= {tuple(c) for c in plan["plug"]}
        rep = ps.reach_report(plan, open_cells)
        blocked = [r for r in rep if not r["visible"]]
        self.assertEqual(len(rep), 14)
        self.assertEqual(blocked, [], f"F-088: verdeckt {blocked}")
        self.assertLessEqual(max(r["reach"] for r in rep), 4.4)

    def test_the_old_one_layer_geometry_is_still_blind(self):
        """Regression: die Molde hinter der Gangwand bleibt unsichtbar (F-088-Befund)."""
        import portal_access as pa
        plan = ps.pour_plan("x", 639, -493, -54, depth=1)
        # Grab-Plan von 18:40: Gang x649..641, Pfropfen steht, Nische x639.
        open_cells = set(pa.corridor_cells()) | {tuple(c) for c in plan["carve"]}
        open_cells -= {tuple(c) for c in plan["plug"]}
        rep = ps.reach_report(plan, open_cells)
        self.assertEqual([r for r in rep if r["visible"]], [])


if __name__ == "__main__":
    unittest.main()
