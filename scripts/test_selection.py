#!/usr/bin/env python3
"""Tests fuer die Auswahl der schnellen Tests. Ohne Git, ohne Minecraft."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import selection


class PythonTests(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.write("brain/foo.py", "X = 1\n")
        self.write("brain/bar.py", "from foo import X\n")
        self.write("brain/test_foo.py", "import foo\n")
        self.write("brain/test_bar.py", "import bar\n")
        self.write("brain/test_other.py", "import math\n")

    def write(self, path: str, text: str) -> None:
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")

    def chosen(self, *paths: str) -> list[str]:
        return selection.selected_python(self.root, "brain", list(paths))

    def test_changed_module_selects_direct_and_indirect_tests(self) -> None:
        self.assertEqual(self.chosen("brain/foo.py"), ["test_bar.py", "test_foo.py"])

    def test_changed_test_selects_itself(self) -> None:
        self.assertEqual(self.chosen("brain/test_other.py"), ["test_other.py"])

    def test_changed_module_without_test_checks_whole_suite(self) -> None:
        self.write("brain/neu.py", "Y = 2\n")
        self.assertEqual(self.chosen("brain/neu.py"), ["test_bar.py", "test_foo.py", "test_other.py"])

    def test_docs_change_selects_nothing(self) -> None:
        self.assertEqual(self.chosen("docs/ROADMAP.md", "README.md"), [])

    def test_unknown_file_selects_all_fast_tests(self) -> None:
        files = ["requirements.txt"]
        python, java = selection.selection(self.root, files)
        self.assertEqual(python["brain"], ["test_bar.py", "test_foo.py", "test_other.py"])
        self.assertEqual(java, [])

    def test_unknown_state_runs_everything(self) -> None:
        python, _ = selection.selection(self.root, None)
        self.assertEqual(python["brain"], ["test_bar.py", "test_foo.py", "test_other.py"])


class JavaTests(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.write("body/src/main/java/gg/kai/decide/Foo.java", "class Foo {}\n")
        self.write("body/src/test/java/gg/kai/decide/FooTest.java", "class FooTest {}\n")
        self.write("body/src/test/java/gg/kai/decide/OtherTest.java", "class OtherTest {}\n")

    def write(self, path: str, text: str) -> None:
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")

    def test_matching_class_selects_only_its_test(self) -> None:
        self.assertEqual(selection.selected_java(self.root, ["body/src/main/java/gg/kai/decide/Foo.java"]),
                         ["gg.kai.decide.FooTest"])

    def test_unmatched_change_checks_all_java_tests(self) -> None:
        self.write("body/src/main/java/gg/kai/decide/Bar.java", "class Bar {}\n")
        self.assertEqual(selection.selected_java(self.root, ["body/src/main/java/gg/kai/decide/Bar.java"]),
                         ["gg.kai.decide.FooTest", "gg.kai.decide.OtherTest"])

    def test_build_file_change_checks_all_java_tests(self) -> None:
        self.assertEqual(selection.selected_java(self.root, ["body/build.gradle"]),
                         ["gg.kai.decide.FooTest", "gg.kai.decide.OtherTest"])


if __name__ == "__main__":
    unittest.main()
