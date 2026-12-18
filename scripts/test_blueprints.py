"""Offline tests for schematic parsing, validation and source adapters (no network)."""
from __future__ import annotations

import gzip
import json
import os
import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import blueprints


def _s(value: str) -> bytes:
    data = value.encode("utf-8")
    return struct.pack(">H", len(data)) + data


def _tag(kind: int, name: str, payload: bytes) -> bytes:
    return bytes([kind]) + _s(name) + payload


def _compound(fields) -> bytes:
    values = fields.values() if isinstance(fields, dict) else fields
    return b"".join(values) + b"\x00"


def _int(name: str, value: int) -> bytes:
    return _tag(3, name, struct.pack(">i", value))


def _short(name: str, value: int) -> bytes:
    return _tag(2, name, struct.pack(">h", value))


def _string(name: str, value: str) -> bytes:
    return _tag(8, name, _s(value))


def _compound_field(name: str, fields: dict[str, bytes]) -> bytes:
    return _tag(10, name, _compound(fields))


def _list(name: str, element: int, items: list[bytes]) -> bytes:
    return _tag(9, name, bytes([element]) + struct.pack(">i", len(items)) + b"".join(items))


def _long_array(name: str, values: list[int]) -> bytes:
    payload = struct.pack(">i", len(values)) + b"".join(
        struct.pack(">q", value if value < 2 ** 63 else value - 2 ** 64) for value in values)
    return _tag(12, name, payload)


def _byte_array(name: str, values: list[int]) -> bytes:
    return _tag(7, name, struct.pack(">i", len(values)) + bytes(values))


def _litematic() -> bytes:
    # 2x2x2, palette index 0 air, 1 planks, 2 stairs; order x + z*2 + y*4.
    palette = _list("BlockStatePalette", 10, [
        _compound({_string("Name", "minecraft:air")}),
        _compound({_string("Name", "minecraft:oak_planks")}),
        _compound({_string("Name", "minecraft:oak_stairs"),
                   _compound_field("Properties", {_string("half", "bottom"), _string("facing", "east")})}),
    ])
    values = [0, 1, 0, 0, 0, 0, 2, 0]
    packed = 0
    for index, value in enumerate(values):
        packed |= value << (index * 2)
    region = _compound({
        _compound_field("Size", {_int("x", 2), _int("y", 2), _int("z", 2)}),
        _compound_field("Position", {_int("x", 0), _int("y", 0), _int("z", 0)}),
        palette,
        _long_array("BlockStates", [packed]),
    })
    root = _compound({
        _int("Version", 7),
        _int("MinecraftDataVersion", 4440),
        _compound_field("Metadata", {_string("Name", "Test house")}),
        _compound_field("Regions", {_tag(10, "R", region)}),
    })
    return gzip.compress(_tag(10, "", root))


def _sponge() -> bytes:
    root = _compound({
        _int("Version", 2),
        _int("DataVersion", 3953),
        _short("Width", 2),
        _short("Height", 1),
        _short("Length", 2),
        _compound_field("Palette", {_string("minecraft:stone", "0"), _string("minecraft:oak_planks", "1")}),
        _byte_array("BlockData", [0, 1, 0, 0]),
    })
    return gzip.compress(_tag(10, "", root))


class Parsing(unittest.TestCase):
    def test_litematic_palette_states_and_order(self):
        grid, meta = blueprints.parse_schematic(_litematic())
        self.assertEqual((2, 2, 2), (len(grid[0][0]), len(grid), len(grid[0])))
        self.assertEqual("minecraft:oak_planks", grid[0][0][1])
        self.assertEqual("minecraft:oak_stairs[facing=east,half=bottom]", grid[1][1][0])
        self.assertEqual("litematic", meta["format"])
        self.assertEqual("Test house", meta["name"])

    def test_sponge_fixture(self):
        grid, meta = blueprints.parse_schematic(_sponge())
        self.assertEqual("minecraft:stone", grid[0][0][0])
        self.assertEqual("minecraft:oak_planks", grid[0][0][1])
        self.assertEqual("sponge", meta["format"])

    def test_plan_from_grid_encloses_air_and_skips_exterior(self):
        size = 3
        cube = [[[None] * size for _ in range(size)] for _ in range(size)]
        for y in range(size):
            for z in range(size):
                for x in range(size):
                    inside = 0 < x < size - 1 and 0 < y < size - 1 and 0 < z < size - 1
                    cube[y][z][x] = None if inside else "minecraft:stone"
        plan = blueprints.plan_from_grid(cube, "Box")
        blueprints.validate_plan(plan)
        self.assertEqual("Box", plan["title"])
        self.assertEqual([-2], [plan["cells"][1][1][1]])
        self.assertEqual(0, plan["cells"][0][0][0])

    def test_rejects_broken_or_legacy_input(self):
        with self.assertRaises(blueprints.BlueprintError):
            blueprints.read_nbt(b"not nbt")
        with self.assertRaises(blueprints.BlueprintError):
            blueprints.parse_schematic(gzip.compress(_tag(10, "", _compound({
                _short("Width", 1), _short("Height", 1), _short("Length", 1),
                _byte_array("Blocks", [1]),
            }))))

    def test_newer_and_modded_blocks_are_mapped_or_dropped_with_a_report(self):
        converted = {}
        self.assertEqual("minecraft:chain[axis=y]", blueprints._modernise_block(
            "minecraft:iron_chain[axis=y]", converted))
        self.assertEqual("minecraft:oak_planks", blueprints._modernise_block(
            "extshape:petrified_oak_planks", converted))
        self.assertIsNone(blueprints._modernise_block("minecraft:resin_brick", converted))
        self.assertIsNone(blueprints._modernise_block("some_mod:magic_block", converted))
        self.assertEqual({"iron_chain->chain": 1, "extshape:petrified_oak_planks->oak_planks": 1,
                          "dropped:resin_brick": 1, "dropped:some_mod:magic_block": 1}, converted)
        grid = [[["minecraft:iron_chain[axis=y]", "some_mod:magic_block", None]]]
        plan = blueprints.plan_from_grid(grid, "Mapped")
        self.assertIn("iron_chain->chain", plan["meta"]["converted"])
        self.assertEqual(["minecraft:chain[axis=y]"], plan["palette"])

    def test_more_house_and_farm_blocks_are_accepted(self):
        plan = {"title": "Details", "palette": [
            "minecraft:red_bed[facing=north,part=foot]", "minecraft:oak_sign[rotation=0]",
            "minecraft:oak_wall_sign[facing=north]", "minecraft:spruce_fence_gate[facing=east]",
            "minecraft:oak_trapdoor[facing=north,half=top]", "minecraft:cobblestone_wall",
            "minecraft:oak_button[face=wall,facing=north]", "minecraft:lever[face=floor,facing=east]",
            "minecraft:rail[shape=north_south]", "minecraft:lantern[hanging=true]",
            "minecraft:chain[axis=y]", "minecraft:redstone_torch[lit=true]"],
            "cells": [[[0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]]]}
        self.assertEqual([], blueprints.buildable_problems(plan))

    def test_save_plan_updates_external_index(self):
        with tempfile.TemporaryDirectory() as folder:
            with mock.patch.dict(os.environ, {"BLOCKMATE_PLANS": folder}):
                plan = {"title": "Tiny", "palette": ["minecraft:oak_planks"], "cells": [[[0]]],
                        "meta": {"kind": "house", "tags": ["house"], "source_url": "https://x", "converted": {}}}
                blueprints.save_plan("tiny_test", plan)
                index = json.loads((Path(folder) / "index.json").read_text())
                self.assertEqual("Tiny", index["plans"]["tiny_test"]["title"])
                self.assertEqual("house", index["plans"]["tiny_test"]["kind"])
                self.assertEqual("https://x", index["plans"]["tiny_test"]["source_url"])

    def test_unbuildable_and_too_large_are_rejected(self):
        bad = {"title": "Bad", "palette": ["minecraft:command_block", "minecraft:bed"], "cells": [[[0, 1]]]}
        self.assertIn("command_block", " ".join(blueprints.buildable_problems(bad)))
        farm = {"title": "Farm", "palette": ["minecraft:farmland", "minecraft:water", "minecraft:wheat",
                                             "minecraft:redstone_wire", "minecraft:stone"], "cells": [[[0, 1, 2, 3, 4]]]}
        self.assertEqual([], blueprints.buildable_problems(farm))
        plan_big = {"title": "Huge", "palette": ["minecraft:stone"],
                    "cells": [[[0] for _ in range(blueprints.MAX_DIM + 1)]]}
        with self.assertRaises(blueprints.BlueprintError):
            blueprints.validate_plan(plan_big)

    def test_repository_fixture_plans_are_valid(self):
        folder = Path(__file__).resolve().parent.parent / "body/src/main/resources/plans"
        for name in ("imported_house.json", "imported_farm.json"):
            plan = json.loads((folder / name).read_text(encoding="utf-8"))
            self.assertEqual([], blueprints.validate_plan(plan), name)

    def test_import_bytes_and_save_uses_plan_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            with mock.patch.dict(os.environ, {"BLOCKMATE_PLANS": folder}):
                plan = blueprints.import_bytes(_litematic(), "Imported")
                self.assertEqual("Imported", plan["title"])
                path = blueprints.save_plan("my_house", plan)
                saved = json.loads(path.read_text())
                self.assertIn("palette", saved)
                self.assertEqual("abfielder", blueprints.plan_name(
                    blueprints._candidate(source="Abfielder", id="11177"))[:9])
                self.assertLessEqual(len(blueprints.plan_name(
                    blueprints._candidate(source="MineSchematic", id="a" * 80))), 30)


class Sources(unittest.TestCase):
    def test_abfielder_search_and_detail(self):
        search_page = '''
        <div><a href="/Products/ProductDetails.php?id=11177" aria-label="View details for house">
        <h5 class="card-title text-truncate" title="house">house</h5>
        <p class="text-muted small mb-0">Unknown</p>
        <i class="fa-solid fa-download"></i> 16,927 <i class="fa-solid fa-eye"></i> 45,794</a></div>'''
        with mock.patch.object(blueprints, "_text", return_value=search_page):
            hits = blueprints.search_abfielder("house")
        self.assertEqual(1, len(hits))
        self.assertEqual(("Abfielder", "11177", "house", 16927, 45794),
                         (hits[0]["source"], hits[0]["id"], hits[0]["title"], hits[0]["downloads"], hits[0]["views"]))
        detail = '''<html><head><title>Minecraft Schematic house by Unknown | abfielder.com</title></head><body>
        <p>Created by Unknown 22 Mar 2026 Published</p><p>45,802 Views 16,928 Downloads</p>
        <p>Build dimensions 33 × 18 × 15 blocks 2,841 total blocks Tags House Product image</p></body></html>'''
        with mock.patch.object(blueprints, "_text", return_value=detail):
            full = blueprints.detail_abfielder(hits[0])
        self.assertEqual((33, 18, 15), full["dimensions"])
        self.assertEqual(2841, full["blocks"])
        self.assertEqual(["House"], full["tags"])

    def test_mineschematic_embedded_json(self):
        payload = '35:["$","X",null,{"schematic":{"slug":"abc","title":"Cottage","category":"houses",' \
                  '"uploader_username":"kai","width":7,"height":5,"length":9,"block_count":120,' \
                  '"downloads":50,"views":100,"tags":["Medieval Houses"],"top_blocks":[{"name":"minecraft:spruce_planks"}]}}]'
        page = f'<script>self.__next_f.push([1,{json.dumps(payload)}])</script>'
        with mock.patch.object(blueprints, "_text", return_value=page):
            candidate = blueprints._detail_mineschematic("abc")
        self.assertEqual("Cottage", candidate["title"])
        self.assertEqual((7, 5, 9), candidate["dimensions"])
        self.assertIn("spruce_planks", candidate["tags"])

    def test_download_mineschematic_reports_captcha(self):
        error = blueprints.SourceError('HTTP 400: {"detail":"CAPTCHA verification required"}')
        with mock.patch.object(blueprints, "_fetch", side_effect=error):
            with self.assertRaises(blueprints.DownloadBlocked):
                blueprints.download_mineschematic({"id": "abc"})

    def test_search_sources_keeps_working_when_one_site_fails(self):
        good = [blueprints._candidate(source="Abfielder", id="1", title="House")]
        sources = {
            "Abfielder": (lambda q, limit: good, lambda item: item, None),
            "MineSchematic": (mock.Mock(side_effect=blueprints.SourceError("down")), None, None),
        }
        with mock.patch.dict(blueprints.SOURCES, sources, clear=True):
            found = blueprints.search_sources(["house"], 3)
        self.assertEqual([("Abfielder", "1")], [(item["source"], item["id"]) for item in found])


if __name__ == "__main__":
    unittest.main()
