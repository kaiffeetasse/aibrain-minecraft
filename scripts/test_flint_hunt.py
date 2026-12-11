"""Unit tests für F-003: `/scan` liefert Untergrund zuerst — der Filter muss
oberflächlichen Kies auswählen (Bot-Ebene + oben offen), nicht Tunnel-Kies.

Kein Server, kein Client: `surface_candidates` wird mit echten Scan-Zellen aus
dem 11.12.-Lauf gefüttert (Untergrund y55 aus dem Eisentunnel, Uferkies y62
unter Wasser, Oberflächenkies y62 unter Luft).
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import flint_hunt  # noqa: E402


def open_only(cells):
    """open_above-Stub: nur die Zellen in `cells` sind von oben offen."""
    return lambda x, y, z: (x, y + 1, z) in cells


class SurfaceCandidatesTest(unittest.TestCase):
    def test_underground_gravel_is_dropped(self):
        # Tunnel-Kies bei y55 (aus dem alten Eisentunnel, 11.12. 10:30)
        cand = [(672, 55, -490), (673, 56, -489)]
        self.assertEqual(
            flint_hunt.surface_candidates(cand, 63.0, open_only(set())), []
        )

    def test_surface_gravel_under_air_is_kept(self):
        cand = [(677, 62, -464)]
        picked = flint_hunt.surface_candidates(cand, 63.0, open_only({(677, 63, -464)}))
        self.assertEqual(picked, [(677, 62, -464)])

    def test_water_covered_shore_gravel_is_dropped(self):
        # Uferkies: oben Wasser -> F-024/F-005-Falle, nicht anfassen
        cand = [(677, 62, -464)]
        self.assertEqual(
            flint_hunt.surface_candidates(cand, 63.0, open_only(set())), []
        )

    def test_one_step_below_feet_is_kept(self):
        cand = [(675, 62, -477)]
        picked = flint_hunt.surface_candidates(cand, 63.0, open_only({(675, 63, -477)}))
        self.assertEqual(picked, [(675, 62, -477)])

    def test_more_than_one_step_below_feet_is_dropped(self):
        cand = [(675, 61, -477)]
        self.assertEqual(
            flint_hunt.surface_candidates(cand, 63.0, open_only({(675, 62, -477)})), []
        )

    def test_order_is_kept_for_callers(self):
        cand = [(678, 62, -465), (677, 62, -464), (676, 62, -465)]
        opened = {(678, 63, -465), (677, 63, -464), (676, 63, -465)}
        picked = flint_hunt.surface_candidates(cand, 63.0, open_only(opened))
        self.assertEqual(picked, [(678, 62, -465), (677, 62, -464), (676, 62, -465)])

    def test_open_above_constant_only_air(self):
        self.assertIn("minecraft:air", flint_hunt.OPEN_ABOVE)
        self.assertNotIn("minecraft:water", flint_hunt.OPEN_ABOVE)


if __name__ == "__main__":
    unittest.main()
