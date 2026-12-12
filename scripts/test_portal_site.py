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


class Cycles(unittest.TestCase):
    """F-090: je Rahmenzelle eine Fuellquelle, ein Deckel, ein Guss, eine Wasserquelle."""

    STAND = (642, -54, -492)

    def _sources(self, n=14, spread=1):
        """n Quellen unter y-56 in der Naehe des Guss-Stands, Standzelle je 1 Block daneben."""
        out = []
        for i in range(n):
            x = 643 + (i % 5) * spread
            z = -492 + (i // 5) * spread
            out.append({"source": [x, -56, z], "lid": [x, -55, z], "stand": [x, -54, z]})
        return out

    def _walk(self, sources, extra=()):
        cells = {tuple(s["stand"]) for s in sources} | {self.STAND} | set(extra)
        # alles zwischen Stand und Quellen als Gang oeffnen (y-54)
        xs = [c[0] for c in cells]
        zs = [c[2] for c in cells]
        for x in range(min(xs), max(xs) + 1):
            for z in range(min(zs), max(zs) + 1):
                cells.add((x, -54, z))
        return cells

    def test_every_frame_gets_one_source_one_cover_and_the_same_water(self):
        # 14 Standzellen im Pendelbudget (Manhattan <= 4 um den Guss-Stand)
        offsets = [(dx, dz) for dx in range(-2, 3) for dz in range(-2, 3)
                   if 0 < abs(dx) + abs(dz) <= 4][:14]
        srcs = [{"source": [self.STAND[0] + dx, -56, self.STAND[2] + dz],
                 "lid": [self.STAND[0] + dx, -55, self.STAND[2] + dz],
                 "stand": [self.STAND[0] + dx, -54, self.STAND[2] + dz]} for dx, dz in offsets]
        plan = ps.pour_plan("x", PLANE, -493, -54, sources=srcs, walk_cells=self._walk(srcs))
        cyc = plan["cycles"]
        self.assertEqual(len(cyc), 14)
        self.assertEqual([c["frame"] for c in cyc], [s["frame"] for s in plan["steps"]])
        used = [tuple(c["fill_from"]) for c in cyc]
        self.assertEqual(len(set(used)), 14, "jede Quelle nur einmal verbraucht")
        self.assertTrue(all(tuple(u) in {tuple(s["source"]) for s in srcs} for u in used))
        self.assertEqual({tuple(c["water"]) for c in cyc}, {ps.WATER_SOURCE})
        self.assertTrue(all(c["pour"]["cell"] == c["frame"] for c in cyc))
        self.assertLessEqual(max(c["pendel"] for c in cyc), ps.PENDEL_MAX_WALK)
        self.assertEqual(plan["cycle_summary"]["missing"], 0)

    def test_too_few_sources_stay_open_instead_of_filling_twice(self):
        srcs = self._sources(10)
        plan = ps.pour_plan("x", PLANE, -493, -54, sources=srcs, walk_cells=self._walk(srcs))
        self.assertEqual(plan["cycle_summary"]["fills"], 10)
        self.assertEqual(plan["cycle_summary"]["missing"], 4)
        self.assertEqual(sum(1 for c in plan["cycles"] if c["fill_from"] is None), 4)
        self.assertEqual(plan["cycle_summary"]["sources_used"], 10)

    def test_covers_are_closed_until_the_profile_reads_air(self):
        srcs = self._sources(14)
        closed = ps.pour_plan("x", PLANE, -493, -54, sources=srcs, walk_cells=self._walk(srcs))
        self.assertEqual({c["cover_state"] for c in closed["cycles"]}, {"geschlossen"})
        cells = {f"{x},{y},{z}": "s" for s in srcs for x, y, z in [s["lid"]]}
        cells["643,-55,-492"] = "a"
        lids = ps.open_lids_from_profile(cells, srcs)
        self.assertEqual(lids, [[643, -55, -492]])
        plan = ps.pour_plan("x", PLANE, -493, -54, sources=srcs,
                            walk_cells=self._walk(srcs), lid_open=lids)
        states = {tuple(c["cover"]): c["cover_state"] for c in plan["cycles"]}
        self.assertEqual(states[(643, -55, -492)], "offen (RCON)")
        self.assertTrue(all(v == "geschlossen" for k, v in states.items() if k != (643, -55, -492)))

    def test_summary_line_names_fills_gushes_and_the_water_side(self):
        srcs = self._sources(14)
        plan = ps.pour_plan("x", PLANE, -493, -54, sources=srcs, walk_cells=self._walk(srcs))
        line = plan["summary"]
        # F-091: keine „1 Wasserquelle, wird wiederverwendet"-Behauptung mehr, sondern die Zahl.
        self.assertIn("14 Füllungen, 14 Güsse", line)
        # F-092: der Default ist der belegte Modus (14 Wege), nicht der ungetestete (1 Weg).
        self.assertIn("Wasser pond: 14 Weg(e) nach oben", line)
        self.assertIn("Pendel max", line)

    def test_default_water_mode_is_the_proven_one(self):
        """F-092: `portable` ist im Spiel ungetestet ⇒ Default muss `pond` sein."""
        self.assertEqual(ps.WATER_MODE_DEFAULT, "pond")
        srcs = self._sources(14)
        plan = ps.pour_plan("x", PLANE, -493, -54, sources=srcs, walk_cells=self._walk(srcs))
        self.assertEqual(plan["water_plan"]["mode"], "pond")
        self.assertEqual(plan["water_plan"]["trips_up"], 14)
        # pond: je Zyklus hin und zurueck zum Teich (116 Bloecke hoch, 116 runter).
        self.assertEqual(plan["water_plan"]["walk_per_cycle"], 2 * 116)
        self.assertEqual({c["water_walk"] for c in plan["cycles"]}, {232})

    def test_water_side_is_computed_for_both_modes(self):
        """F-091: die Wasserseite ist eine eigene Rechnung, kein behauptetes Wiederverwenden."""
        srcs = self._sources(14)
        walk = self._walk(srcs)
        port = ps.pour_plan("x", PLANE, -493, -54, sources=srcs, walk_cells=walk,
                            water_mode="portable")
        pond = ps.pour_plan("x", PLANE, -493, -54, sources=srcs, walk_cells=walk,
                            water_mode="pond")
        self.assertEqual(port["water_plan"]["trips_up"], 1)
        self.assertEqual(pond["water_plan"]["trips_up"], 14, "je Zelle ein Weg zum Teich")
        # Höhe wird aus den echten Koordinaten gerechnet (Teich y62, Stand y-54), nicht geraten.
        self.assertEqual(port["water_plan"]["height"], 62 - (-54))
        self.assertEqual(port["water_plan"]["initial_fill"], list(ps.WATER_SOURCE))
        # Beide Modi tragen ihre Zahl in jeder Zykluszeile.
        for cyc in (port, pond):
            self.assertEqual({c["water_mode"] for c in cyc["cycles"]}, {cyc["water_plan"]["mode"]})
            self.assertTrue(all(c["water_trips_up"] == 1 for c in cyc["cycles"]))
        # „portable" nennt ausdrücklich die offene Mechanik (F-045/F-046) statt sie zu verschweigen.
        self.assertIn("ungetestet", port["water_plan"]["note"])
        self.assertIn("kein wasser", pond["water_plan"]["note"].lower())
        with self.assertRaises(ValueError):
            ps.water_plan("zauberei", (642, -54, -492), 14)

    def test_no_path_is_not_reported_as_ok(self):
        """Abstand ist keine Begehbarkeit: ohne Gangzellen bleibt der Zyklus 'kein Weg'."""
        srcs = [{"source": [660, -56, -500], "lid": [660, -55, -500], "stand": [660, -54, -500]}]
        plan = ps.pour_plan("x", PLANE, -493, -54, sources=srcs,
                            walk_cells={(660, -54, -500), self.STAND})
        self.assertEqual(plan["cycles"][0]["status"], "kein Weg")
        self.assertEqual(plan["cycles"][0]["pendel"], None)
        self.assertEqual(plan["cycle_summary"]["missing"], 13, "eine Quelle fuer 14 Rahmenzellen")
        self.assertIn(plan["cycles"][0]["frame"], plan["cycle_summary"]["over_budget"])

    def test_walk_budget_and_reach_are_two_different_things(self):
        """F-090: der Laufweg wird in Schritten gemessen, nicht in Arm-Reichweite (4,4)."""
        # eine Quelle 13 Schritte weg: mit Arm-Reichweite 4,4 waere sie "zu weit",
        # als Laufweg im Stollen ist sie im Budget (PENDEL_MAX_WALK).
        far = {"source": [self.STAND[0] + 13, -56, self.STAND[2]],
               "lid": [self.STAND[0] + 13, -55, self.STAND[2]],
               "stand": [self.STAND[0] + 13, -54, self.STAND[2]]}
        walk = {(x, -54, self.STAND[2]) for x in range(self.STAND[0], self.STAND[0] + 14)}
        plan = ps.pour_plan("x", PLANE, -493, -54, sources=[far], walk_cells=walk)
        cyc = plan["cycles"][0]
        self.assertEqual(cyc["pendel"], 13)
        self.assertGreater(cyc["pendel"], ps.PENDEL_MAX, "13 Schritte sind ueber der Arm-Reichweite")
        self.assertEqual(cyc["status"], "ok", "als Laufweg ist 13 im Budget")
        self.assertEqual(plan["cycle_summary"]["pendel_max_allowed"], ps.PENDEL_MAX_WALK)
        self.assertEqual(plan["cycle_summary"]["reach_max_allowed"], ps.PENDEL_MAX)

    def test_walk_over_the_budget_is_named_as_walk_not_as_reach(self):
        far = {"source": [self.STAND[0] + ps.PENDEL_MAX_WALK + 2, -56, self.STAND[2]],
               "lid": [self.STAND[0] + ps.PENDEL_MAX_WALK + 2, -55, self.STAND[2]],
               "stand": [self.STAND[0] + ps.PENDEL_MAX_WALK + 2, -54, self.STAND[2]]}
        walk = {(x, -54, self.STAND[2]) for x in range(self.STAND[0], self.STAND[0] + 20)}
        plan = ps.pour_plan("x", PLANE, -493, -54, sources=[far], walk_cells=walk)
        self.assertIn("Laufweg", plan["cycles"][0]["status"])
        self.assertIn(plan["cycles"][0]["frame"], plan["cycle_summary"]["over_budget"])

    def test_two_separately_loaded_source_lists_share_one_reservation(self):
        """F-093: Reservierung ueber Koordinaten — frisch geladene Listen sind andere Objekte."""
        first = self._sources(14)
        # dieselben 14 Zellen, neu geladen (andere dict-Objekte, gleiche Koordinaten)
        second = [{"source": list(s["source"]), "lid": list(s["lid"]), "stand": list(s["stand"])}
                  for s in first]
        self.assertFalse(any(a is b for a in first for b in second))
        # Profil + Quellen-Datei: beide Listen vollstaendig, also 28 Eintraege / 14 Zellen
        plan = ps.pour_plan("x", PLANE, -493, -54, sources=first + second,
                            walk_cells=self._walk(first))
        sm = plan["cycle_summary"]
        self.assertEqual(sm["sources_used"], 14, "koordinatengleich = dieselbe Quelle")
        self.assertEqual(sm["missing"], 0)
        self.assertEqual(sm["sources_available"], 14)
        self.assertEqual(sm["duplicate_sources"], 14, "die zweite Liste ist eine Kopie")
        used = [tuple(c["fill_from"]) for c in plan["cycles"]]
        self.assertEqual(len(set(used)), 14, "keine Zelle doppelt verbraucht")

    def test_seven_plus_seven_different_lists_use_all_fourteen(self):
        """F-093: zwei *verschiedene* frisch geladene Listen ergeben 14 Quellen."""
        first = self._sources(7)
        rest = self._sources(14)[7:]
        second = [{"source": list(s["source"]), "lid": list(s["lid"]), "stand": list(s["stand"])}
                  for s in rest]
        plan = ps.pour_plan("x", PLANE, -493, -54, sources=first + second,
                            walk_cells=self._walk(first + second))
        sm = plan["cycle_summary"]
        self.assertEqual(sm["sources_used"], 14)
        self.assertEqual(sm["missing"], 0)
        self.assertEqual(sm["sources_available"], 14)
        self.assertEqual(sm["duplicate_sources"], 0, "7+7 sind verschiedene Zellen")

    def test_the_same_cell_twice_in_the_pool_is_reported_and_used_once(self):
        """F-093: dieselbe Zelle doppelt in einer Liste ist keine zweite Quelle."""
        srcs = self._sources(10)
        twin = {"source": list(srcs[0]["source"]), "lid": list(srcs[0]["lid"]),
                "stand": list(srcs[0]["stand"])}
        plan = ps.pour_plan("x", PLANE, -493, -54, sources=srcs + [twin],
                            walk_cells=self._walk(srcs))
        sm = plan["cycle_summary"]
        self.assertEqual(sm["duplicate_sources"], 1)
        self.assertEqual(sm["sources_available"], 10)
        self.assertEqual(sm["sources_used"], 10)
        used = [tuple(c["fill_from"]) for c in plan["cycles"] if c["fill_from"]]
        self.assertEqual(used.count(tuple(srcs[0]["source"])), 1)


if __name__ == "__main__":
    unittest.main()
