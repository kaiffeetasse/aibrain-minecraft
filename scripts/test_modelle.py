#!/usr/bin/env python3
"""Tests fuer die Decision-Modelle. Offline: _post wird ersetzt."""
from __future__ import annotations

import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

import modelle


def answer(choice="U3", top=0.9, confidence=0.8, cost=0.00002):
    return {"usage": {"cost": cost}, "answers": {"wahl": {
        "choice": choice, "confidence": confidence, "probabilities": {choice: top}}}}


class Models(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.enterContext(mock.patch.object(modelle, "LEDGER", Path(folder.name) / "k/kosten.jsonl"))

    def post(self, *results):
        return self.enterContext(mock.patch.object(modelle, "_post", side_effect=results))

    def test_first_model_is_enough(self):
        post = self.post(answer())
        self.assertEqual(modelle.choose("x", "?", {"U3": "wehren"}), "U3")
        self.assertEqual(post.call_count, 1)
        self.assertEqual(post.call_args.args[0], modelle.MODELS[0])

    def test_falls_back_when_the_first_one_is_busy(self):
        post = self.post(urllib.error.HTTPError("u", 429, "busy", {}, None), answer())
        self.assertEqual(modelle.choose("x", "?", {"U3": "wehren"}), "U3")
        self.assertEqual(post.call_args.args[0], modelle.MODELS[1])

    def test_unsure_or_unknown_answers_are_none(self):
        for result in (answer(top=0.5), answer(confidence=0.1), answer(choice="X9")):
            self.post(result)
            self.assertIsNone(modelle.choose("x", "?", {"U3": "wehren"}))

    def test_all_models_down(self):
        self.post(*[urllib.error.URLError("weg")] * len(modelle.MODELS))
        with self.assertRaises(modelle.NoModel):
            modelle.choose("x", "?", {"U3": "wehren"})

    def test_budget_is_a_hard_limit(self):
        post = self.post(answer(cost=1.0), answer())
        modelle.choose("x", "?", {"U3": "wehren"})
        with self.assertRaises(modelle.NoModel):
            modelle.choose("x", "?", {"U3": "wehren"})
        self.assertEqual(post.call_count, 1)

    def test_missing_price_of_a_paid_model_is_not_free(self):
        self.post(urllib.error.URLError("weg"), answer(cost=None))
        modelle.choose("x", "?", {"U3": "wehren"})
        self.assertGreater(modelle.spent(), 0)

    def test_probe_asks_every_model_about_every_sample(self):
        n = len(modelle.MODELS) * len(modelle.SAMPLES)
        post = self.post(*[answer()] * n)
        with mock.patch("builtins.print") as out:
            self.assertEqual(modelle.probe(), 0)
        self.assertEqual({call.args[0] for call in post.call_args_list}, set(modelle.MODELS))
        self.assertIn(f"{len(modelle.MODELS)} von {n} richtig", out.call_args.args[0])

    def test_classify_uses_the_skilltree(self):
        post = self.post(answer())
        self.assertEqual(modelle.classify("was slain by Zombie")[0], "U3")
        self.assertIn("U13", post.call_args.args[2]["wahl"]["criteria"])


if __name__ == "__main__":
    unittest.main()
