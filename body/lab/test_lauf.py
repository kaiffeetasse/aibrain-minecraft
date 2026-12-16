#!/usr/bin/env python3
"""Tests fuer die Auswertung echter Laeufe. Offline, ohne Minecraft."""
import unittest

import lauf


def sample(t=0, pos=(0, 64, 0), dim="overworld", crystals=None, **inventory):
    return {"t": t, "pos": list(pos), "dim": dim, "crystals": crystals, "inv": inventory}


class Stages(unittest.TestCase):
    def test_tools_count_when_they_were_in_the_inventory(self):
        timeline = [sample(10, wooden_pickaxe=1), sample(20, stone_pickaxe=1), sample(30, iron_pickaxe=1)]
        self.assertEqual(lauf.stages(timeline, False), {"E1": 10, "E2": 20, "E3": 30})

    def test_dimensions(self):
        timeline = [sample(1), sample(5, dim="the_nether"), sample(9, dim="the_end")]
        self.assertEqual(lauf.stages(timeline, False), {"E5": 5, "E8": 9})

    def test_six_blaze_rods_also_when_already_ground_to_powder(self):
        self.assertEqual(lauf.stages([sample(1, blaze_rod=5)], False), {})
        self.assertEqual(lauf.stages([sample(1, blaze_rod=6)], False), {"E6": 1})
        self.assertEqual(lauf.stages([sample(1, blaze_rod=2, blaze_powder=4, ender_eye=4)], False), {"E6": 1})

    def test_eyes(self):
        self.assertEqual(lauf.stages([sample(3, ender_eye=12)], False), {"E6": 3, "E7": 3})

    def test_crystals_only_count_after_they_were_seen(self):
        self.assertNotIn("E9", lauf.stages([sample(1, dim="the_end", crystals=0)], False))
        timeline = [sample(1, dim="the_end", crystals=10), sample(2, dim="the_end", crystals=0)]
        self.assertEqual(lauf.stages(timeline, False)["E9"], 2)

    def test_dragon_comes_from_the_server_advancement(self):
        self.assertEqual(lauf.stages([sample(7, dim="the_end")], True), {"E8": 7, "E10": 7})

    def test_empty_timeline(self):
        self.assertEqual(lauf.stages([], False), {})


class Standstill(unittest.TestCase):
    def test_same_place_for_ten_minutes(self):
        timeline = [sample(t, (1, 64, t % 2)) for t in range(0, 620, 10)]
        self.assertTrue(lauf.stands_still(timeline))

    def test_too_short_or_moving(self):
        self.assertFalse(lauf.stands_still([sample(t) for t in range(0, 300, 10)]))
        self.assertFalse(lauf.stands_still([sample(t, (t, 64, 0)) for t in range(0, 620, 10)]))
        self.assertFalse(lauf.stands_still([]))


class Deaths(unittest.TestCase):
    LOG = ["[12:00:00] [Server thread/INFO]: LabBot joined the game",
           "[12:01:00] [Server thread/INFO]: LabBot was slain by Zombie",
           "[12:02:00] [Server thread/INFO]: LabBot has made the advancement [Stone Age]",
           "[12:03:00] [Server thread/INFO]: LabBot tried to swim in lava"]

    def test_reads_the_cause(self):
        self.assertEqual(lauf.deaths(self.LOG), ["was slain by Zombie", "tried to swim in lava"])

    def test_reads_the_format_of_our_server(self):
        log = ["[10:49:20] [Server thread/INFO] (Minecraft) LabBot joined the game",
               "[10:56:12] [Server thread/INFO] (Minecraft) LabBot was shot by Pillager"]  # aus Lauf 5
        self.assertEqual(lauf.deaths(log), ["was shot by Pillager"])

    def test_chat_is_no_death(self):
        for source in ("]:", "] (Minecraft)"):
            line = f"[12:00:00] [Server thread/INFO{source} <LabBot> LabBot was slain by Zombie"
            self.assertEqual(lauf.deaths([line]), [])


class Entry(unittest.TestCase):
    def test_next_id_and_fields(self):
        entry = lauf.entry([{"id": "lauf-1"}, {"id": "lauf-2"}], {"E1": 5, "E10": 9}, ["fell"], "Drache besiegt", "abc1234")
        self.assertEqual(entry["id"], "lauf-3")
        self.assertEqual((entry["kind"], entry["reached"], entry["deaths"]), ("drache", ["E1", "E10"], ["fell"]))
        self.assertTrue(entry["xray"])

    def test_inventory_from_server_answer(self):
        answer = ('LabBot has the following entity data: [{Slot: 0b, components: {"minecraft:damage": 3}, '
                  'id: "minecraft:stone_pickaxe", count: 1}, {count: 12, Slot: 1b, id: "minecraft:dirt"}, '
                  '{count: 4, Slot: 2b, id: "minecraft:dirt"}]')
        self.assertEqual(lauf.inventory(answer), {"stone_pickaxe": 1, "dirt": 16})


if __name__ == "__main__":
    unittest.main()
