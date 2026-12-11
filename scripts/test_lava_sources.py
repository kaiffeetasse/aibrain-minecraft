#!/usr/bin/env python3
"""Tests fuer den Lava-Quellenzensus (F-050) — ohne Server, mit Fake-Probe.

Die Fake-Probe wirft fuer unbekannte Zellen KeyError — genau wie RCON bei
nicht geladenen Chunks keine Antwort "failed" liefert. So testet der Test auch,
dass das Skript Abwesenheit nie als Beweis nimmt.
"""
from __future__ import annotations

import unittest

import lava_sources as ls

AIR = "minecraft:air"
STONE = "minecraft:stone"


class FakeProbe:
    """world: {(x,y,z): set(block-ids)}."""

    def __init__(self, world):
        self.world = world
        self.commands = 0

    def fill(self, x0, x1, y0, y1, z0, z1, blocks=()):
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                for z in range(z0, z1 + 1):
                    self.world.setdefault((x, y, z), set()).update(blocks)
        return self

    def is_block(self, x, y, z, block):
        self.commands += 1
        if (x, y, z) not in self.world:
            raise KeyError(f"{x}/{y}/{z} unbekannt (= nicht geladen)")
        return block in self.world[(x, y, z)]


def lake(sources, flowing):
    world = {}
    for cell in sources:
        world.setdefault(cell, set()).update({ls.LAVA, ls.SOURCE})
    for cell in flowing:
        world.setdefault(cell, set()).add(ls.LAVA)
    return FakeProbe(world)


class LavaSourcesTest(unittest.TestCase):
    def test_cluster_trennt_getrennte_pools_und_sortiert(self):
        pools = ls.cluster({(0, -8, 0), (1, -8, 0), (2, -8, 0), (20, -8, 0), (20, -8, 1)})
        self.assertEqual([len(p) for p in pools], [3, 2])

    def test_cluster_verbindet_ueber_hoehe(self):
        pools = ls.cluster({(0, -8, 0), (0, -7, 0), (5, -8, 0)})
        self.assertEqual([len(p) for p in pools], [2, 1])

    def test_classify_zaehlt_nur_quellen(self):
        probe = lake(sources=[(0, -8, 0), (3, -8, 0)], flowing=[(1, -8, 0), (2, -8, 0)])
        self.assertEqual(ls.classify(probe, set(probe.world)), [(0, -8, 0), (3, -8, 0)])

    def test_dry_stand_findet_luft_mit_festem_boden(self):
        probe = lake(sources=[(10, -8, 10)], flowing=[])
        probe.world[(11, -8, 10)] = {AIR}
        probe.world[(11, -9, 10)] = {STONE}
        probe.world[(11, -7, 10)] = {AIR}
        self.assertEqual(ls.dry_stand(probe, [(10, -8, 10)]), (11, -8, 10))

    def test_dry_stand_verwirft_schwebende_zelle(self):
        probe = lake(sources=[(10, -8, 10)], flowing=[])
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            probe.world[(10 + dx, -8, 10 + dz)] = {AIR}   # Nachbar: Luft
            probe.world[(10 + dx, -7, 10 + dz)] = {AIR}   # Kopfraum: Luft
            probe.world[(10 + dx, -9, 10 + dz)] = {AIR}   # kein Boden
        self.assertIsNone(ls.dry_stand(probe, [(10, -8, 10)]))

    def test_unbekannte_zelle_wirft_statt_nein_zu_sagen(self):
        probe = FakeProbe({})
        with self.assertRaises(KeyError):
            probe.is_block(0, 0, 0, AIR)

    def test_fine_cells_zaehlt_ueberlappende_boxen_einmal(self):
        probe = lake(sources=[(0, -8, 0)], flowing=[(1, -8, 0)])
        probe.fill(-3, 4, -10, -6, -3, 4)
        boxes = ls.boxes_around([(0, -8, 0), (1, -8, 0)])
        self.assertEqual(ls.fine_cells(probe, boxes), {(0, -8, 0), (1, -8, 0)})

    def test_coarse_hits_findet_nur_rastertreffer(self):
        probe = lake(sources=[(0, -8, 0)], flowing=[(1, -8, 0)])
        probe.fill(0, 4, -8, -8, 0, 4)
        self.assertEqual(ls.coarse_hits(probe, 0, 4, -8, -8, 0, 4, step=2), [(0, -8, 0)])

    def test_report_pool_bbox_und_quelle(self):
        r = ls.report_pool(1, {(0, -8, 0), (1, -8, 0)}, [(0, -8, 0)], (1, -8, 0))
        self.assertEqual(r["source_count"], 1)
        self.assertEqual(r["bbox"], [0, -8, 0, 1, -8, 0])
        self.assertEqual(r["stand"], [1, -8, 0])


if __name__ == "__main__":
    unittest.main()
