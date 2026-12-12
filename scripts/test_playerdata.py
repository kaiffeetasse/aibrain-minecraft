"""Tests fuer scripts/playerdata.py — NBT wird im Test byteweise gebaut (kein Fremdpaket)."""
from __future__ import annotations

import gzip
import os
import struct
import tempfile
import unittest

import playerdata


def _s(text: str) -> bytes:
    raw = text.encode()
    return struct.pack(">H", len(raw)) + raw


def _named(tag: int, name: str, payload: bytes) -> bytes:
    return bytes([tag]) + _s(name) + payload


def _compound(*children: bytes) -> bytes:
    return b"".join(children) + b"\x00"


def _byte(value: int) -> bytes:
    return struct.pack(">b", value)


def _int(value: int) -> bytes:
    return struct.pack(">i", value)


def _float(value: float) -> bytes:
    return struct.pack(">f", value)


def _double(value: float) -> bytes:
    return struct.pack(">d", value)


def _list(tag: int, *items: bytes) -> bytes:
    return bytes([tag]) + _int(len(items)) + b"".join(items)


def _player_nbt() -> bytes:
    item_pick = _compound(
        _named(1, "Slot", _byte(0)),
        _named(8, "id", _s("minecraft:wooden_pickaxe")),
        _named(1, "count", _byte(1)),
        _named(10, "components", _compound(_named(3, "minecraft:damage", _int(55)))),
    )
    item_bucket = _compound(
        _named(1, "Slot", _byte(1)),
        _named(8, "id", _s("minecraft:bucket")),
        _named(1, "count", _byte(1)),
    )
    root = _compound(
        _named(9, "Inventory", _list(10, item_pick, item_bucket)),
        _named(5, "Health", _float(20.0)),
        _named(3, "SelectedItemSlot", _int(0)),
        _named(9, "Pos", _list(6, _double(652.5), _double(32.0), _double(-492.5))),
        _named(8, "Dimension", _s("minecraft:overworld")),
    )
    return bytes([10]) + _s("") + root


class PlayerdataTest(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.path = tempfile.mkstemp(suffix=".dat")
        os.close(fd)
        with open(self.path, "wb") as fh:
            fh.write(gzip.compress(_player_nbt()))

    def tearDown(self) -> None:
        os.unlink(self.path)

    def test_inventory_und_summen(self) -> None:
        root = playerdata.load_file(self.path)
        items = playerdata.inventory(root)
        self.assertEqual([it["slot"] for it in items], [0, 1])
        self.assertEqual(playerdata.totals(items),
                         {"minecraft:bucket": 1, "minecraft:wooden_pickaxe": 1})

    def test_schaden_aus_components(self) -> None:
        root = playerdata.load_file(self.path)
        pick = playerdata.inventory(root)[0]
        self.assertEqual(pick["damage"], 55)
        self.assertIsNone(playerdata.inventory(root)[1]["damage"])

    def test_pos_und_health(self) -> None:
        root = playerdata.load_file(self.path)
        self.assertEqual(root["Health"], 20.0)
        self.assertEqual(root["Pos"], [652.5, 32.0, -492.5])
        self.assertEqual(root["Dimension"], "minecraft:overworld")

    def test_kaputte_datei_ist_kein_traceback(self) -> None:
        with open(self.path, "wb") as fh:
            fh.write(b"kein nbt")
        self.assertEqual(playerdata.main(["--file", self.path]), 2)

    def test_json_ausgabe(self) -> None:
        self.assertEqual(playerdata.main(["--file", self.path, "--json"]), 0)


if __name__ == "__main__":
    unittest.main()
