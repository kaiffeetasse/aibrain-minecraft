#!/usr/bin/env python3
"""Tests für den Minecraft-Preflight (Versionsbereiche)."""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "mc_preflight", Path(__file__).resolve().parent / "mc_preflight.py"
)
assert SPEC and SPEC.loader
preflight = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(preflight)


class VersionRangeTest(unittest.TestCase):
    def test_tilde_stays_in_minor_line(self) -> None:
        self.assertTrue(preflight.satisfies("26.4", "~26.4"))
        self.assertTrue(preflight.satisfies("26.4.1", "~26.4"))
        self.assertFalse(preflight.satisfies("26.3", "~26.4"))
        self.assertFalse(preflight.satisfies("26.5", "~26.4"))

    def test_fabric_api_style(self) -> None:
        self.assertTrue(preflight.satisfies("26.4", "~26.4-"))
        self.assertFalse(preflight.satisfies("26.3", "~26.4-"))

    def test_maven_ranges(self) -> None:
        self.assertTrue(preflight.satisfies("26.4", "[26.3,26.5)"))
        self.assertFalse(preflight.satisfies("26.5", "[26.3,26.5)"))
        self.assertTrue(preflight.satisfies("26.3", "[26.3,26.5)"))
        self.assertTrue(preflight.satisfies("26.4", ">=26.3 <26.5"))
        self.assertFalse(preflight.satisfies("26.3", ">=26.4 <26.5"))

    def test_wildcard(self) -> None:
        self.assertTrue(preflight.satisfies("26.4", "*"))


if __name__ == "__main__":
    unittest.main()
