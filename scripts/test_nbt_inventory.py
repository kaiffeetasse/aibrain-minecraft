import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nbt_inventory import parse_inventory  # noqa: E402

# Verbatim from survival run 8 (2026-12-07 06:10), where the flat regex lost the sword.
RUN8 = ('Surv070657 has the following entity data: [{components: {"minecraft:damage": 12}, count: 1, '
        'Slot: 0b, id: "minecraft:wooden_sword"}, {count: 2, Slot: 1b, id: "minecraft:spruce_planks"}, '
        '{count: 31, Slot: 2b, id: "minecraft:stick"}, {count: 1, Slot: 5b, id: "minecraft:rotten_flesh"}]')


class ParseInventoryTest(unittest.TestCase):
    def test_damaged_tool_is_counted(self):
        self.assertEqual(parse_inventory(RUN8), {
            "minecraft:wooden_sword": 1, "minecraft:spruce_planks": 2,
            "minecraft:stick": 31, "minecraft:rotten_flesh": 1})

    def test_same_item_in_two_slots_is_summed(self):
        raw = '[{count: 3, Slot: 0b, id: "minecraft:dirt"}, {count: 4, Slot: 9b, id: "minecraft:dirt"}]'
        self.assertEqual(parse_inventory(raw), {"minecraft:dirt": 7})

    def test_nested_id_does_not_replace_item_id(self):
        raw = ('[{components: {"minecraft:container": [{slot: 0, item: {id: "minecraft:stone", count: 5}}]}, '
               'count: 1, Slot: 0b, id: "minecraft:shulker_box"}]')
        self.assertEqual(parse_inventory(raw), {"minecraft:shulker_box": 1})

    def test_empty_inventory(self):
        self.assertEqual(parse_inventory("Surv has the following entity data: []"), {})
        self.assertEqual(parse_inventory("No entity was found"), {})


if __name__ == "__main__":
    unittest.main()
