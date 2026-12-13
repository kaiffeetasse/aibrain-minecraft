"""Tests fuer scripts/tool_prep.py (F-099): Hiebe-Rechnung, Material, Desync-Zweig."""
from __future__ import annotations

import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import tool_prep


def stack(item_id: str, count: int = 1, damage: int = 0) -> dict:
    return {"id": item_id, "count": count, "damage": damage}


class PrepPlanTest(unittest.TestCase):
    def test_no_tool_needs_two_fresh_picks_for_239_cells(self):
        # 239 Zellen / 131 Hiebe = 1,82 -> 2 Stueck (F-098-Zahl).
        mats = [stack("minecraft:cobblestone", 64), stack("minecraft:stick", 64)]
        plan = tool_prep.prep_plan(239, mats, "minecraft:stone_pickaxe")
        self.assertEqual(plan["craft"], 2)
        self.assertEqual(plan["hits_remaining"], 0)
        self.assertTrue(plan["ok"])
        # Ohne Werkzeug und ohne Material ist derselbe Bedarf nicht craftbar.
        bare = tool_prep.prep_plan(239, [], "minecraft:stone_pickaxe")
        self.assertEqual(bare["craft"], 2)
        self.assertFalse(bare["ok"])

    def test_material_is_counted_per_piece(self):
        # 2 Pickel brauchen 6 Cobblestone + 4 Sticks.
        items = [stack("minecraft:cobblestone", 6), stack("minecraft:stick", 4)]
        plan = tool_prep.prep_plan(239, items, "minecraft:stone_pickaxe")
        self.assertTrue(plan["ok"], plan["missing"])
        items = [stack("minecraft:cobblestone", 6), stack("minecraft:stick", 1)]
        plan = tool_prep.prep_plan(239, items, "minecraft:stone_pickaxe")
        self.assertFalse(plan["ok"])
        self.assertEqual(plan["missing"]["stick"], {"need": 4, "have": 1, "short": 3})

    def test_worn_pickaxe_counts_remaining_hits_not_pieces(self):
        # Schaden 120 -> 11 Hiebe; 2 halb abgenutzte decken 239 nicht.
        items = [stack("minecraft:stone_pickaxe", 1, 120), stack("minecraft:stone_pickaxe", 1, 120),
                 stack("minecraft:cobblestone", 64), stack("minecraft:stick", 64)]
        plan = tool_prep.prep_plan(239, items, "minecraft:stone_pickaxe")
        self.assertEqual(plan["hits_remaining"], 22)
        self.assertEqual(plan["craft"], 2)

    def test_enough_tool_crafts_nothing(self):
        items = [stack("minecraft:stone_pickaxe", 2)]
        plan = tool_prep.prep_plan(239, items, "minecraft:stone_pickaxe")
        self.assertEqual(plan["craft"], 0)
        self.assertTrue(plan["ok"])

    def test_wooden_recipe_counts_every_wood_type_as_planks(self):
        items = [stack("minecraft:jungle_planks", 4), stack("minecraft:oak_planks", 2),
                 stack("minecraft:stick", 2)]
        plan = tool_prep.prep_plan(239, items, "minecraft:wooden_pickaxe")
        # 239 / 59 Hiebe = 5 Pickel -> 15 Planks + 10 Sticks: Planks 6/15, Sticks 2/10.
        self.assertEqual(plan["craft"], 5)
        self.assertEqual(plan["missing"]["planks"]["have"], 6)
        self.assertEqual(plan["missing"]["stick"]["short"], 8)

    def test_unknown_tool_has_no_invented_limit(self):
        plan = tool_prep.prep_plan(50, [stack("minecraft:netherite_pickaxe")], "minecraft:netherite_pickaxe")
        self.assertIsNone(plan["limit"])
        self.assertEqual(plan["craft"], 0)
        self.assertTrue(plan["ok"])

    def test_wooden_pickaxes_count_towards_the_stone_budget(self):
        # F-133: 2 frische Holzpickel (118) + 1 Steinpickel (131) = 249 >= 242.
        items = [stack("minecraft:wooden_pickaxe", 1, 0), stack("minecraft:wooden_pickaxe", 1, 0),
                 stack("minecraft:stone_pickaxe", 1, 0)]
        plan = tool_prep.prep_plan(242, items, "minecraft:stone_pickaxe")
        self.assertEqual(plan["hits_remaining"], 249)
        self.assertEqual(plan["craft"], 0)
        self.assertTrue(plan["ok"])
        self.assertEqual([b["tool"] for b in plan["breakdown"]], ["wooden_pickaxe", "stone_pickaxe"])
        self.assertEqual([b["hits"] for b in plan["breakdown"]], [118, 131])


class RemainingCellsTest(unittest.TestCase):
    def test_progress_is_subtracted_from_the_plan(self):
        order = [(1, 2, 3), (4, 5, 6), (7, 8, 9)]
        self.assertEqual(tool_prep.remaining_cells({"done": [[4, 5, 6]]}, order), 2)
        self.assertEqual(tool_prep.remaining_cells({}, order), 3)
        self.assertEqual(tool_prep.remaining_cells({"done": [[1, 2, 3], [4, 5, 6], [7, 8, 9]]}, order), 0)


class InventoryTest(unittest.TestCase):
    def test_offline_player_returns_none(self):
        class Session:
            def command(self, cmd):
                return "No entity was found"

        self.assertIsNone(tool_prep.read_items(Session()))

    def test_count_tool_sums_stacks(self):
        items = [stack("minecraft:stone_pickaxe"), stack("minecraft:stone_pickaxe", 2),
                 stack("minecraft:stick", 9)]
        self.assertEqual(tool_prep.count_tool(items, "minecraft:stone_pickaxe"), 3)


class TargetTest(unittest.TestCase):
    """F-110-Klasse: das RCON-Ziel wird aufgeloest, nicht aus drei `env()`-Aufrufen gebaut."""

    def test_session_runs_the_command_on_the_resolved_target(self):
        import rcon
        from unittest import mock

        def fake_target(*_a, **_k):
            return ("127.0.0.1", 25576, "devpw")

        with mock.patch.object(rcon, "target", fake_target), \
                mock.patch.object(rcon, "run", side_effect=lambda *a: f"ran {a}") as run:
            session = tool_prep._rcon_session("127.0.0.1")
            out = session.command("list")
        self.assertEqual(out, "ran ('127.0.0.1', 25576, 'devpw', 'list')")
        self.assertTrue(run.called)


if __name__ == "__main__":
    unittest.main()
