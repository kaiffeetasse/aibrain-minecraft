#!/usr/bin/env python3
"""Tests fuer die Destillations-Rangliste. Offline, ohne Minecraft."""
from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import distill


class Rangliste(unittest.TestCase):
    def test_groups_normalised_sentences_and_counts_routes(self):
        eintraege = [
            {"text": "MACH was Schoenes", "route": "planner", "zeit": 10},
            {"text": "mach was Schoenes!", "route": "cache", "zeit": 20},
            {"text": "hol mir quark", "route": "none", "zeit": 5},
            {"text": "  ", "route": "planner"},
            "kaputt",
        ]
        rang = distill.rangliste(eintraege)
        self.assertEqual(["mach was schoenes", "hol mir quark"], [row["text"] for row in rang])
        self.assertEqual(2, rang[0]["count"])
        self.assertEqual({"planner": 1, "cache": 1}, rang[0]["routes"])
        self.assertEqual(20, rang[0]["last_seen"])
        self.assertEqual(1, len(distill.rangliste(eintraege, min_count=2)))

    def test_reads_jsonl_and_skips_broken_lines(self):
        with tempfile.TemporaryDirectory() as ordner:
            pfad = Path(ordner) / "unknown.jsonl"
            pfad.write_text('{"text":"a"}\nkaputt\n{"text":"b"}\n', encoding="utf-8")
            self.assertEqual(["a", "b"], [row.get("text") for row in distill.lese_jsonl(pfad)])
            self.assertEqual([], distill.lese_jsonl(Path(ordner) / "fehlt.jsonl"))

    def test_route_summary_has_tokens_usd_and_cache_hits(self):
        summe = distill.route_uebersicht([
            {"route": "rule", "tokens": 0, "usd": 0, "ms": 10},
            {"route": "rule", "tokens": 0, "usd": 0, "ms": 30},
            {"route": "planner", "tokens": 200, "usd": 0.0015, "ms": 1200},
            {"route": "cache", "tokens": 0, "usd": 0, "ms": 2, "cache_hit": True},
        ])
        self.assertEqual({"count": 2, "tokens": 0, "usd": 0.0, "avg_ms": 20.0, "cache_hits": 0}, summe["rule"])
        self.assertEqual(200, summe["planner"]["tokens"])
        self.assertEqual(0.0015, summe["planner"]["usd"])
        self.assertEqual(1, summe["cache"]["cache_hits"])

    def test_cli_json(self):
        with tempfile.TemporaryDirectory() as ordner:
            unknown, metrics = Path(ordner) / "unknown.jsonl", Path(ordner) / "metrics.jsonl"
            unknown.write_text('{"text":"mach was Schoenes","route":"planner"}\n', encoding="utf-8")
            metrics.write_text('{"route":"planner","tokens":10,"usd":0.0001,"ms":50}\n', encoding="utf-8")
            ausgabe = io.StringIO()
            with redirect_stdout(ausgabe):
                self.assertEqual(0, distill.main(["--unknown", str(unknown), "--metrics", str(metrics), "--json"]))
            daten = json.loads(ausgabe.getvalue())
        self.assertEqual(1, daten["unknown"][0]["count"])
        self.assertEqual(10, daten["routes"]["planner"]["tokens"])


if __name__ == "__main__":
    unittest.main()
