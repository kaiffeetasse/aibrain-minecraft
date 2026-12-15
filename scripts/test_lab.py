"""Unit tests for the lab evidence format (OPS-6 step 1).

No server, no .env, no LLM: these tests only read/write temporary files and
prove the two properties that make merges conflict-free:

* `load_runs()` returns one chronological list without repeated run_id lines.
* `write_progress()` is deterministic — same runs.jsonl, same bytes.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import lab  # noqa: E402


def line(**record) -> str:
    return json.dumps(record, ensure_ascii=False) + "\n"


class LoadRunsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.runs = root / "runs.jsonl"
        patcher = mock.patch.object(lab, "RUNS", self.runs)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_sorts_by_timestamp_regardless_of_line_order(self):
        # A union merge appends the other side's lines at the end: the file is
        # then not chronological. Readers must not depend on line order.
        self.runs.write_text(
            line(id="a", ts="2026-12-07T22:00:00")
            + line(id="b", ts="2026-12-07T20:00:00")
            + line(id="c", ts="2026-12-07T21:00:00"),
            encoding="utf-8",
        )
        self.assertEqual([r["id"] for r in lab.load_runs()], ["b", "c", "a"])

    def test_drops_repeated_run_id(self):
        self.runs.write_text(
            line(id="a", ts="2026-12-07T20:00:00", run_id="same")
            + line(id="a", ts="2026-12-07T20:00:00", run_id="same")
            + line(id="a", ts="2026-12-07T20:00:01", run_id="other"),
            encoding="utf-8",
        )
        runs = lab.load_runs()
        self.assertEqual(len(runs), 2)
        self.assertEqual([r["run_id"] for r in runs], ["same", "other"])

    def test_old_lines_without_run_id_stay_valid(self):
        self.runs.write_text(
            line(id="a", ts="2026-12-01T10:00:00")
            + line(id="b", ts="2026-12-01T11:00:00"),
            encoding="utf-8",
        )
        self.assertEqual(len(lab.load_runs()), 2)

    def test_malformed_line_is_skipped(self):
        self.runs.write_text(line(id="a", ts="2026-12-01T10:00:00") + "{broken\n",
                             encoding="utf-8")
        self.assertEqual([r["id"] for r in lab.load_runs()], ["a"])

    def test_append_run_adds_identity_fields(self):
        lab.append_run({"id": "a", "ts": "2026-12-07T22:00:00", "passed": True})
        record = json.loads(self.runs.read_text(encoding="utf-8").strip())
        self.assertTrue(record["run_id"])
        self.assertEqual(record["host"], lab.socket.gethostname())
        self.assertIn("commit", record)

    def test_append_run_keeps_identity_of_the_caller(self):
        lab.append_run({"id": "a", "ts": "2026-12-07T22:00:00", "run_id": "mine",
                        "host": "mac"})
        record = json.loads(self.runs.read_text(encoding="utf-8").strip())
        self.assertEqual((record["run_id"], record["host"]), ("mine", "mac"))


class WriteProgressTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.runs = root / "runs.jsonl"
        patcher = mock.patch.object(lab, "RUNS", self.runs)
        patcher.start()
        self.addCleanup(patcher.stop)
        scenario = {"id": "alpha", "title": "A", "goal": "Ziel A"}
        patcher = mock.patch.object(lab, "SCENARIOS", [scenario])
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_two_generations_are_byte_identical(self):
        self.runs.write_text(
            line(id="alpha", ts="2026-12-07T20:00:00", passed=False,
                 checks=[{"name": "x", "ok": False, "detail": "d"}]),
            encoding="utf-8",
        )
        first = lab.progress_text().encode("utf-8")
        second = lab.progress_text().encode("utf-8")
        self.assertEqual(first, second)
        self.assertIn(b"Stand: 2026-12-07 20:00", first)

    def test_header_uses_newest_record_not_wall_clock(self):
        self.runs.write_text(
            line(id="alpha", ts="2026-01-02T03:04:05", passed=True, checks=[]),
            encoding="utf-8",
        )
        text = lab.progress_text()
        self.assertIn("Stand: 2026-01-02 03:04:05 · 1/1 Szenarien bestanden", text)

    def test_empty_history_is_stable(self):
        self.runs.write_text("", encoding="utf-8")
        first = lab.progress_text().encode("utf-8")
        second = lab.progress_text().encode("utf-8")
        self.assertEqual(first, second)
        self.assertIn(b"Stand: \xe2\x80\x93 \xc2\xb7 0/1", first)

    def test_status_does_not_recreate_deleted_docs_progress(self):
        self.runs.write_text("", encoding="utf-8")
        self.assertFalse((self.runs.parent / "docs" / "PROGRESS.md").exists())
        lab.write_progress()
        self.assertFalse((self.runs.parent / "docs" / "PROGRESS.md").exists())


class LastSkillResultTest(unittest.TestCase):
    """The status line carries a timestamp between "Last OK" and the JSON."""

    def test_pattern_matches_status_with_timestamp(self):
        line = ('AIBrain | Task idle | Last OK 18:28:26 '
                '{"ok":true,"skill":"gather_wood","gained":80}')
        match = lab.RESULT_PATTERN.search(line)
        assert match is not None
        self.assertEqual(json.loads(match.group(1))["gained"], 80)

    def test_pattern_matches_status_without_timestamp(self):
        line = 'AIBrain | Task idle | Last FAIL {"ok":false,"skill":"gather_wood"}'
        match = lab.RESULT_PATTERN.search(line)
        assert match is not None
        self.assertFalse(json.loads(match.group(1))["ok"])


class HungerCheckTest(unittest.TestCase):
    """AC5 sampler: the eat has to happen within 15 s of the first low food,
    and food must never drop below 6 (the run is judged from samples, not from
    what the agent claims)."""

    def samples(self, rows):
        return [{"t": t, "food": food, "hp": 20.0, "bread": bread} for t, food, bread in rows]

    def check(self, rows):
        with mock.patch.object(lab, "_SAMPLES", self.samples(rows)):
            return lab.check_hunger()()

    def test_eat_within_window_and_food_above_six_passes(self):
        ok, detail = self.check([(0.0, 18, 4), (5.0, 14, 4), (6.0, 20, 2), (30.0, 16, 2)])
        self.assertTrue(ok, detail)
        self.assertIn("min food 14", detail)

    def test_late_eat_fails(self):
        ok, detail = self.check([(0.0, 14, 4), (20.0, 18, 2)])
        self.assertFalse(ok)
        self.assertIn("after 20.0s", detail)

    def test_food_below_six_fails_even_when_eaten(self):
        ok, detail = self.check([(0.0, 14, 4), (2.0, 20, 2), (3.0, 5, 2)])
        self.assertFalse(ok)
        self.assertIn("min food 5", detail)

    def test_no_low_food_never_eats_fails(self):
        ok, detail = self.check([(0.0, 20, 4), (5.0, 18, 4)])
        self.assertFalse(ok)
        self.assertIn("food never reached 14", detail)


if __name__ == "__main__":
    unittest.main()
