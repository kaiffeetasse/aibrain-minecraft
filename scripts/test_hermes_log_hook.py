"""Tests für den Hermes-Live-Log-Hook (F-019)."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import hermes_log_hook  # noqa: E402


class HookEntryTest(unittest.TestCase):
    def test_pre_tool_call_becomes_tool_call_line(self):
        kind, fields = hermes_log_hook.to_trace_entry({
            "hook_event_name": "pre_tool_call",
            "tool_name": "terminal",
            "tool_input": {"command": "curl -s http://127.0.0.1:18799/state"},
        })
        self.assertEqual(kind, "tool_call")
        self.assertEqual(fields["name"], "terminal")
        self.assertEqual(fields["phase"], "start")
        self.assertIn("18799", fields["args"]["command"])

    def test_post_tool_call_carries_result_and_duration(self):
        kind, fields = hermes_log_hook.to_trace_entry({
            "hook_event_name": "post_tool_call",
            "tool_name": "read_file",
            "tool_input": {"path": "docs/ROADMAP.md"},
            "extra": {"result": "ok", "duration_ms": 12},
        })
        self.assertEqual(kind, "tool_call")
        self.assertEqual(fields["result"], "ok")
        self.assertEqual(fields["duration_ms"], 12)
        self.assertEqual(fields["phase"], "done")

    def test_llm_events_map_to_ui_types(self):
        kind, fields = hermes_log_hook.to_trace_entry({
            "hook_event_name": "pre_llm_call",
            "extra": {},
            "tool_input": {"model": "deepseek-flash", "messages": [{"role": "user", "content": "hi"}]},
        })
        self.assertEqual((kind, fields["model"]), ("llm_request", "deepseek-flash"))
        kind, fields = hermes_log_hook.to_trace_entry({
            "hook_event_name": "post_llm_call", "extra": {"content": "fertig"},
        })
        self.assertEqual((kind, fields["content"]), ("llm_response", "fertig"))

    def test_unknown_event_still_writes_a_line(self):
        kind, fields = hermes_log_hook.to_trace_entry({"hook_event_name": "custom_thing"})
        self.assertEqual(kind, "hermes_event")
        self.assertEqual(fields["event"], "custom_thing")

    def test_long_text_is_clipped(self):
        kind, fields = hermes_log_hook.to_trace_entry({
            "hook_event_name": "post_tool_call",
            "tool_name": "terminal",
            "extra": {"result": "x" * 50_000},
        })
        self.assertEqual(kind, "tool_call")
        self.assertLess(len(fields["result"]), 50_000)
        self.assertIn("Zeichen", fields["result"])


class MainTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = os.environ.get("AIBRAIN_STATE_DIR")
        os.environ["AIBRAIN_STATE_DIR"] = self.tmp.name

    def tearDown(self):
        if self.old is None:
            os.environ.pop("AIBRAIN_STATE_DIR", None)
        else:
            os.environ["AIBRAIN_STATE_DIR"] = self.old
        self.tmp.cleanup()

    def _lines(self):
        files = sorted(Path(self.tmp.name).glob("agent-*.jsonl"))
        if not files:
            return []
        return [json.loads(line) for line in files[0].read_text(encoding="utf-8").splitlines() if line.strip()]

    def test_main_writes_ui_compatible_line(self):
        payload = json.dumps({
            "hook_event_name": "pre_tool_call",
            "tool_name": "write_file",
            "tool_input": {"path": "docs/HANDBUCH.md", "content": "x"},
        })
        self.assertEqual(hermes_log_hook.main(payload), 0)
        lines = self._lines()
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0]["type"], "tool_call")
        self.assertEqual(lines[0]["name"], "write_file")
        self.assertTrue(lines[0]["ts"])

    def test_main_never_raises_on_garbage(self):
        for text in ("", "kein json", "[1,2,3]", "{unfertig"):
            self.assertEqual(hermes_log_hook.main(text), 0)


if __name__ == "__main__":
    unittest.main()
