"""Tests for restart_report.py (F-017): journal parsing and classification."""

import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path

import restart_report as rr

TOKEN = (
    "2026-12-11T20:15:58+01:00 htpc systemd[1]: Started aibrain-client.service - AIBrain client agent.",
    "2026-12-11T20:15:58+01:00 htpc systemd[1]: aibrain-client.service: Main process exited, code=exited, status=3/NOTIMPLEMENTED",
    "2026-12-11T20:15:58+01:00 htpc systemd[1]: aibrain-client.service: Failed with result 'exit-code'.",
)


class ParseJournalTest(unittest.TestCase):
    def test_pairs_start_with_exit_and_signal(self):
        lines = [
            TOKEN[0],
            TOKEN[1],
            "2026-12-11T19:23:00+01:00 htpc systemd[1]: aibrain-client.service: Main process exited, code=killed, status=143",
        ]
        starts = rr.parse_journal(lines)
        self.assertEqual(len(starts), 1)
        self.assertEqual(starts[0]["exit"], 3)
        self.assertEqual(starts[0]["signal"], 143, "a second exit line must not overwrite the start it belongs to")
        self.assertEqual(starts[0]["result"], None)

    def test_lines_before_first_start_are_ignored(self):
        starts = rr.parse_journal([
            "2026-12-11T08:00:00+01:00 htpc systemd[1]: aibrain-client.service: Main process exited, code=exited, status=3",
            TOKEN[0],
        ])
        self.assertEqual(len(starts), 1)
        self.assertIsNone(starts[0]["exit"])

    def test_failed_result_is_kept(self):
        starts = rr.parse_journal(list(TOKEN) + [TOKEN[2]])
        self.assertEqual(starts[0]["result"], "exit-code")

    def test_clean_stop_is_exit_zero_not_running(self):
        starts = rr.parse_journal([
            "2026-12-11T15:05:24+01:00 htpc systemd[1]: Started aibrain-client.service",
            "2026-12-11T15:05:24+01:00 htpc systemd[1]: aibrain-client.service: Deactivated successfully.",
        ])
        self.assertEqual(starts[0]["exit"], 0)
        self.assertEqual(rr.classify(starts[0], []), "stopped")


class ClassifyTest(unittest.TestCase):
    def test_token_exit_is_labelled(self):
        start = {"ts": "2026-12-11T20:15:58+01:00", "exit": 3, "signal": None, "result": "exit-code"}
        self.assertEqual(rr.classify(start, []), "token")

    def test_sigterm_is_labelled_terminated(self):
        start = {"ts": "2026-12-11T19:23:00+01:00", "exit": None, "signal": 143, "result": None}
        self.assertEqual(rr.classify(start, []), "terminated")

    def test_deploy_within_two_minutes_wins(self):
        start = {"ts": "2026-12-11T19:21:52+01:00", "exit": 143, "signal": None, "result": None}
        deploy = dt.datetime.fromisoformat("2026-12-11T19:21:51.644")
        self.assertEqual(rr.classify(start, [deploy]), "deploy")

    def test_old_deploy_does_not_cover_later_crash(self):
        start = {"ts": "2026-12-11T20:15:58+01:00", "exit": 1, "signal": None, "result": None}
        deploy = dt.datetime.fromisoformat("2026-12-11T18:00:00")
        self.assertEqual(rr.classify(start, [deploy]), "crash")

    def test_missing_exit_is_not_guessed(self):
        start = {"ts": "2026-12-11T20:15:58+01:00", "exit": None, "signal": None, "result": None}
        self.assertEqual(rr.classify(start, []), "running")


class CrashLoopTest(unittest.TestCase):
    def test_three_starts_in_ten_minutes_is_a_loop(self):
        starts = [{"ts": f"2026-12-11T00:1{i}:00+01:00"} for i in range(3)]
        self.assertEqual(len(rr.crash_loops(starts)), 1)

    def test_spread_starts_are_no_loop(self):
        starts = [{"ts": "2026-12-11T00:00:00+01:00"}, {"ts": "2026-12-11T03:00:00+01:00"},
                  {"ts": "2026-12-11T06:00:00+01:00"}]
        self.assertEqual(rr.crash_loops(starts), [])


class EndToEndTest(unittest.TestCase):
    def test_main_reports_real_counts_from_a_journal_file(self):
        journal = "\n".join([
            "2026-12-11T20:08:48+01:00 htpc systemd[1]: Started aibrain-client.service",
            "2026-12-11T20:08:48+01:00 htpc systemd[1]: aibrain-client.service: Main process exited, code=exited, status=3/NOTIMPLEMENTED",
            "2026-12-11T20:15:58+01:00 htpc systemd[1]: Started aibrain-client.service",
            "2026-12-11T20:15:58+01:00 htpc systemd[1]: aibrain-client.service: Main process exited, code=exited, status=3/NOTIMPLEMENTED",
        ]) + "\n"
        with tempfile.TemporaryDirectory() as tmp:
            jf = Path(tmp) / "journal.txt"
            jf.write_text(journal, encoding="utf-8")
            rl = Path(tmp) / "restart.jsonl"
            rl.write_text(json.dumps({"type": "restart", "reason": "x", "ts": "2026-12-11T18:00:00"}) + "\n",
                          encoding="utf-8")
            import contextlib, io, sys
            old = sys.argv
            sys.argv = ["restart_report.py", "--day", "2026-12-11", "--journal-file", str(jf),
                        "--restart-log", str(rl)]
            try:
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rr.main()
            finally:
                sys.argv = old
            out = buf.getvalue()
        self.assertIn("2 Starts", out)
        self.assertIn("token", out)
        self.assertIn("2 Starts ohne Deploy", out)


if __name__ == "__main__":
    unittest.main()
