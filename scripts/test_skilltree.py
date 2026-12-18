#!/usr/bin/env python3
"""Tests fuer die Balkenrechnung. Alles offline, kein Minecraft."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import skilltree


def stage(sid, branch, checks=None):
    return {"id": sid, "branch": branch, "group": "g", "title": sid, "proof": "p",
            "checks": checks if checks is not None else {f"{sid}.1": "T2 x"}}


def dragon(rid, *reached, xray=True):
    return {"id": rid, "date": "2026-12-15", "kind": "drache", "reached": list(reached), "xray": xray}


def tree(stages, runs=(), tests=None):
    return {"skills": {"next": [], "stages": stages}, "runs": list(runs), "tests": tests or {}}


GREEN = {"passed": 8, "of": 8, "date": "2026-12-15"}


class Points(unittest.TestCase):
    def test_empty_tree_is_zero(self):
        data = tree([stage("E1", "drache"), stage("M1", "meister"), stage("B1", "blockmate")])
        self.assertEqual(skilltree.bars(data), {"drache": 0, "vanilla": 0, "blockmate": 0})

    def test_one_of_five_runs_gives_one_point(self):
        data = tree([stage("E1", "drache")], [dragon("lauf-1", "E1")])
        self.assertEqual(skilltree.stage_points("E1", data), 1.0)

    def test_only_last_five_runs_count(self):
        runs = [dragon("alt", "E1")] + [dragon(f"neu-{i}") for i in range(5)]
        self.assertEqual(skilltree.stage_points("E1", tree([stage("E1", "drache")], runs)), 0.0)

    def test_green_tests_give_five_points(self):
        self.assertEqual(skilltree.stage_points("E1", tree([stage("E1", "drache")], tests={"E1.1": GREEN})), 5.0)

    def test_survival_checks_count_for_dragon_stages_only(self):
        data = tree([stage("E1", "drache"), stage("U1", "ueberleben"), stage("M1", "meister")],
                    tests={"U1.1": GREEN})
        self.assertEqual(skilltree.stage_points("E1", data), 2.5)
        self.assertEqual(skilltree.stage_points("M1", data), 0.0)

    def test_attempts_count_only_for_tried_stage(self):
        attempt = {"id": "v1", "date": "2026-12-16", "kind": "versuch", "tried": ["M1"], "reached": ["M1"], "xray": False}
        data = tree([stage("M1", "meister"), stage("M2", "meister"), stage("E1", "drache")], [attempt])
        self.assertEqual(skilltree.stage_points("M1", data), 1.0)
        self.assertEqual(skilltree.stage_points("M2", data), 0.0)
        self.assertEqual(skilltree.stage_points("E1", data), 0.0)

    def test_attempts_do_not_push_dragon_runs_out(self):
        attempts = [{"id": f"v{i}", "date": "2026-12-16", "kind": "versuch", "tried": ["M1"], "reached": [], "xray": False}
                    for i in range(5)]
        data = tree([stage("E1", "drache"), stage("M1", "meister")], [dragon("lauf-1", "E1")] + attempts)
        self.assertEqual(skilltree.stage_points("E1", data), 1.0)

    def test_capped_at_99_until_run_without_xray(self):
        stages = [stage("E10", "drache")]
        tests = {"E10.1": GREEN}
        with_xray = [dragon(f"r{i}", "E10") for i in range(5)]
        self.assertEqual(skilltree.bars(tree(stages, with_xray, tests))["drache"], 99)
        clean = with_xray[:4] + [dragon("sauber", "E10", xray=False)]
        self.assertEqual(skilltree.bars(tree(stages, clean, tests))["drache"], 100)

    def test_never_rounds_up_to_the_next_percent(self):
        data = tree([stage("E1", "drache"), stage("E2", "drache"), stage("E3", "drache")], [dragon("a", "E1")])
        self.assertEqual(skilltree.bars(data)["drache"], 3)  # 3,33


class Green(unittest.TestCase):
    def green(self, text, passed, of):
        data = tree([stage("E1", "drache", {"E1.1": text})],
                    tests={"E1.1": {"passed": passed, "of": of, "date": "2026-12-15"}})
        return skilltree.is_green("E1.1", data)

    def test_t2_needs_eight_of_eight(self):
        self.assertTrue(self.green("T2 x", 8, 8))
        self.assertFalse(self.green("T2 x", 7, 7))

    def test_sixteen_of_seventeen_is_red(self):
        self.assertFalse(self.green("T2 x", 16, 17))

    def test_t1_needs_one_run(self):
        self.assertTrue(self.green("T1 x", 1, 1))
        self.assertFalse(self.green("T1 x", 0, 0))


class Validate(unittest.TestCase):
    def test_unknown_id_is_reported(self):
        data = tree([stage("E1", "drache")], [dragon("lauf-1", "E11")], {"E1.9": GREEN})
        problems = "\n".join(skilltree.validate(data))
        self.assertIn("E11", problems)
        self.assertIn("E1.9", problems)

    def test_duplicate_and_wrong_prefix_are_reported(self):
        data = tree([stage("E1", "drache"), stage("E1", "drache"), stage("E2", "drache", {"E3.1": "T2 x", "E2.1": "x"})])
        problems = "\n".join(skilltree.validate(data))
        self.assertIn("doppelt", problems)
        self.assertIn("E3.1", problems)
        self.assertIn("E2.1", problems)

    def test_attempt_must_not_reach_what_it_did_not_try(self):
        run = {"id": "v1", "date": "2026-12-16", "kind": "versuch", "tried": ["M1"], "reached": ["M2"], "xray": False}
        self.assertTrue(skilltree.validate(tree([stage("M1", "meister"), stage("M2", "meister")], [run])))


class Evidence(unittest.TestCase):
    """Ein Haken ohne echten Test zaehlt nicht."""

    def setUp(self):
        self.repo = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for path, text in {"body/lab/lab.py": 'CHECKS = {"B1.2": x.SCENES}',
                           "body/src/test/java/gg/ShieldTest.java": "", "brain/test_verstehen.py": ""}.items():
            (self.repo / path).parent.mkdir(parents=True, exist_ok=True)
            (self.repo / path).write_text(text)

    def problems(self, **notes):
        checks = {"B1.1": "T1 x", "B1.2": "T2 x"}
        tests = {check.replace("_", "."): {"passed": 1, "of": 1, "date": "d", "note": note}
                 for check, note in notes.items()}
        return skilltree.evidence(tree([stage("B1", "blockmate", checks)], tests=tests), self.repo)

    def test_existing_tests_pass(self):
        self.assertEqual(self.problems(B1_1="body, ShieldTest; brain/test_verstehen.py", B1_2="body/lab"), [])

    def test_t1_must_name_a_test(self):
        self.assertIn("nennt keinen Test", self.problems(B1_1="von Hand geprueft")[0])

    def test_named_tests_must_exist(self):
        found = self.problems(B1_1="body, SwordTest; brain/test_fehlt.py")
        self.assertEqual(len(found), 2)
        self.assertIn("SwordTest.java", found[0])

    def test_t2_must_be_a_lab_check(self):
        self.repo.joinpath("body/lab/lab.py").write_text("CHECKS = {}")
        self.assertIn("CHECKS", self.problems(B1_2="body/lab")[0])


class Output(unittest.TestCase):
    def test_bar_has_twenty_cells(self):
        for percent in (0, 1, 50, 99, 100):
            self.assertEqual(len(skilltree.draw(percent)), 20)
        self.assertEqual(skilltree.draw(99).count("░"), 1, "99 % darf nicht voll aussehen")
        self.assertEqual(skilltree.draw(1).count("█"), 1, "1 % darf nicht leer aussehen")

    def test_readme_without_markers_is_an_error(self):
        with self.assertRaises(ValueError):
            skilltree.insert_block("# Titel\n", "neu")

    def test_readme_keeps_everything_else(self):
        text = f"vorher\n{skilltree.START}\nalt\n{skilltree.END}\nnachher\n"
        self.assertEqual(skilltree.insert_block(text, "neu"),
                         f"vorher\n{skilltree.START}\nneu\n{skilltree.END}\nnachher\n")

    def test_repo_pages_are_current(self):
        repo = Path(__file__).resolve().parent.parent
        self.assertEqual(skilltree.validate(skilltree.load(repo / "docs/skilltree")), [])
        self.assertEqual(skilltree.outdated(repo), [], "python3 scripts/skilltree.py ausfuehren")


if __name__ == "__main__":
    unittest.main()
