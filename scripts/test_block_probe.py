#!/usr/bin/env python3
"""Unit tests for block_probe.identify (F-062: naming a block over RCON).

No server needed: the fake session answers `execute if block … run time query
gametime` from a small world model, including the "Unknown block tag" refusal.
"""
from __future__ import annotations

import unittest

import block_probe as bp

TAGS = {
    "#minecraft:planks": {"jungle_planks", "mangrove_planks", "oak_planks"},
    "#minecraft:logs": {"jungle_log"},
    "#minecraft:base_stone_overworld": {"stone", "diorite"},
    # Auf dem echten Server gültig, trifft aber keinen Block (12.12. gemessen,
    # F-068) — `grass_block` kam deshalb als `id: null` zurück.
    "#minecraft:dirt": set(),
    "#minecraft:impermeable": {"glass"},
}


class FakeSession:
    def __init__(self, world: dict[tuple[int, int, int], str], fluids: dict | None = None):
        self.world = world
        self.fluids = fluids or {}
        self.commands: list[str] = []

    def cmd(self, command: str) -> str:
        self.commands.append(command)
        if "scoreboard objectives add" in command:
            return "Objective aibrain_probe already exists"
        parts = command.split()
        if parts[:3] != ["execute", "if", "block"]:
            raise AssertionError(f"unerwarteter Befehl: {command}")
        x, y, z = int(parts[3]), int(parts[4]), int(parts[5])
        pred = parts[6]
        cell = (x, y, z)
        if pred.startswith("#"):
            if pred not in TAGS:
                return f"Unknown block tag '{pred[1:]}'...0 64 -493 <--[HERE]"
            return "The game time is 1 tick(s)" if self.world.get(cell) in TAGS[pred] else ""
        name = pred.split("[")[0].removeprefix("minecraft:")
        if name in ("water", "lava"):
            return "The game time is 1 tick(s)" if self.fluids.get(cell, ("",))[0] == name else ""
        if "[" in pred:
            level = int(pred.split("level=")[1].rstrip("]"))
            return "The game time is 1 tick(s)" if self.fluids.get(cell) == (name, level) else ""
        if name not in {b.removeprefix("minecraft:") for b in TAGS["#minecraft:planks"]} | {
                "stone", "diorite", "glass", "grass_block", "dirt", "farmland", "cobblestone",
                "air", "cave_air", "void_air", "water", "lava", "jungle_log", "dirt_path"}:
            return f"Unknown block type 'minecraft:{name}'...<--[HERE]"
        return "The game time is 1 tick(s)" if self.world.get(cell) == name else ""


class IdentifyTest(unittest.TestCase):
    def test_planks_come_from_the_tag_cascade(self):
        session = FakeSession({(1, 2, 3): "jungle_planks"})
        found = bp.identify(session, (1, 2, 3))
        self.assertEqual(found["id"], "jungle_planks")
        self.assertEqual(found["family"], "planks")
        self.assertEqual(found["tag"], "#minecraft:planks")
        self.assertFalse(found["uncertain"])

    def test_air_is_named_before_any_tag_probe(self):
        session = FakeSession({(1, 2, 3): "air"})
        found = bp.identify(session, (1, 2, 3))
        self.assertEqual(found["id"], "air")
        self.assertFalse(any("#" in c for c in session.commands))

    def test_source_water_reports_its_level(self):
        session = FakeSession({}, fluids={(1, 2, 3): ("water", 0)})
        found = bp.identify(session, (1, 2, 3))
        self.assertEqual(found["id"], "water")
        self.assertEqual(found["level"], 0)

    def test_unknown_tag_is_reported_not_swallowed(self):
        # Ein Tippfehler in der Kaskade darf nie als "kein Treffer" durchgehen.
        session = FakeSession({(1, 2, 3): "jungle_planks"})
        original = bp.TAG_CASCADE
        bp.TAG_CASCADE = (("gibtsnicht", ("jungle_planks",)),) + original
        try:
            found = bp.identify(session, (1, 2, 3))
        finally:
            bp.TAG_CASCADE = original
        self.assertTrue(any("#minecraft:gibtsnicht" in e for e in found["errors"]))
        self.assertEqual(found["id"], "jungle_planks")  # die echte Kaskade greift danach

    def test_explicit_fallback_names_a_taggless_block(self):
        session = FakeSession({(1, 2, 3): "cobblestone"})
        found = bp.identify(session, (1, 2, 3))
        self.assertEqual(found["id"], "cobblestone")
        self.assertEqual(found["family"], "explicit")

    def test_dirt_path_is_named(self):
        # F-079: Dorfwege (`dirt_path`) standen in keiner Tag-/Namensliste —
        # die Zelle vor einer Dorftuer las `id: null` (Nachtbau 12.12.).
        session = FakeSession({(1, 2, 3): "dirt_path"})
        found = bp.identify(session, (1, 2, 3))
        self.assertEqual(found["id"], "dirt_path")
        self.assertTrue(found["id"] in bp.EXPLICIT)

    def test_grass_block_is_named_even_when_the_dirt_tag_does_not_match(self):
        # F-068: `#minecraft:dirt` ist gültig, trifft aber nichts — der Block
        # muss trotzdem über die direkte Mitgliederliste benannt werden.
        session = FakeSession({(1, 2, 3): "grass_block"})
        found = bp.identify(session, (1, 2, 3))
        self.assertEqual(found["id"], "grass_block")
        self.assertEqual(found["family"], "dirt")
        self.assertIsNone(found["tag"])
        self.assertFalse(found["uncertain"])
        self.assertFalse(any("dirt" in e for e in found["errors"]))

    def test_tag_hit_without_a_named_member_is_an_error(self):
        session = FakeSession({(1, 2, 3): "bamboo_planks"})
        original_tags, original_cascade = dict(TAGS), bp.TAG_CASCADE
        TAGS["#minecraft:planks"] = {"bamboo_planks"}  # Tag trifft, Mitgliederliste blind
        bp.TAG_CASCADE = (("planks", ("jungle_planks", "oak_planks")),)
        try:
            found = bp.identify(session, (1, 2, 3))
        finally:
            TAGS.update(original_tags)
            bp.TAG_CASCADE = original_cascade
        self.assertIsNone(found["id"])
        self.assertTrue(any("kein Mitglied benannt" in e for e in found["errors"]))

    def test_box_counts_every_cell(self):
        session = FakeSession({(0, 0, 0): "jungle_planks", (0, 1, 0): "glass",
                               (1, 0, 0): "air"})
        report = bp.identify_box(session, (0, 0, 0), (1, 1, 0))
        self.assertEqual(report["cells"], 4)
        self.assertEqual(report["by_block"]["jungle_planks"], 1)
        self.assertIn([1, 1, 0], report["unbekannt"])

    def test_cell_spec_needs_three_numbers(self):
        self.assertEqual(bp._cell("1,2,3"), (1, 2, 3))
        with self.assertRaises(SystemExit):
            bp._cell("1,2")


if __name__ == "__main__":
    unittest.main()
