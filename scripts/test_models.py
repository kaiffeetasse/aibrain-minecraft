#!/usr/bin/env python3
"""Tests fuer die Decision-Modelle. Offline: _post wird ersetzt."""
from __future__ import annotations

import math
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

import models


def answer(choice="U3", top=0.9, confidence=0.8, cost=0.00002):
    return {"usage": {"cost": cost}, "answers": {"wahl": {
        "choice": choice, "confidence": confidence, "probabilities": {choice: top}}}}


class Models(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.enterContext(mock.patch.object(models, "LEDGER", Path(folder.name) / "k/cost.jsonl"))

    def post(self, *results):
        return self.enterContext(mock.patch.object(models, "_post", side_effect=results))

    def test_first_model_is_enough(self):
        post = self.post(answer())
        self.assertEqual(models.choose("x", "?", {"U3": "defend"}), "U3")
        self.assertEqual(post.call_count, 1)
        self.assertEqual(post.call_args.args[0], models.MODELS[0])

    def test_falls_back_when_the_first_one_is_busy(self):
        post = self.post(urllib.error.HTTPError("u", 429, "busy", {}, None), answer())
        self.assertEqual(models.choose("x", "?", {"U3": "defend"}), "U3")
        self.assertEqual(post.call_args.args[0], models.MODELS[1])

    def test_unsure_or_unknown_answers_are_none(self):
        for result in (answer(top=0.5), answer(confidence=0.1), answer(choice="X9")):
            self.post(result)
            self.assertIsNone(models.choose("x", "?", {"U3": "defend"}))

    def test_all_models_down(self):
        self.post(*[urllib.error.URLError("weg")] * len(models.MODELS))
        with self.assertRaises(models.NoModel):
            models.choose("x", "?", {"U3": "defend"})

    def test_budget_is_a_hard_limit_when_set(self):
        post = self.post(answer(cost=1.0), answer())
        with mock.patch.object(models, "BUDGET", 0.05):
            models.choose("x", "?", {"U3": "defend"})
            with self.assertRaises(models.NoModel):
                models.choose("x", "?", {"U3": "defend"})
        self.assertEqual(post.call_count, 1)

    def test_default_budget_is_unlimited_but_spend_is_still_counted(self):
        self.assertTrue(math.isinf(models.BUDGET))
        self.assertIsNone(models.daily_limit())
        post = self.post(answer(cost=1.0), answer(cost=2.0))
        models.choose("x", "?", {"U3": "defend"})
        models.choose("x", "?", {"U3": "defend"})
        self.assertEqual(post.call_count, 2)
        self.assertAlmostEqual(3.0, models.spent())

    def test_budget_can_be_switched_off_or_limited(self):
        for value in (None, "", "unlimited", "off", "inf", "kaputt", "-1"):
            self.assertTrue(math.isinf(models._budget(value)), value)
        self.assertEqual(0.05, models._budget("0.05"))
        self.assertEqual(0.0, models._budget("0"))
        with mock.patch.object(models, "BUDGET", 0.05):
            self.assertEqual(0.05, models.daily_limit())

    def test_spent_cli_shows_unlimited_as_information(self):
        with mock.patch.object(models, "spent", return_value=0.05027), \
                mock.patch.object(models, "BUDGET", float("inf")), \
                mock.patch("builtins.print") as out:
            self.assertEqual(models.main(["spent"]), 0)
        self.assertEqual("today 0.05027 USD (no daily limit)", out.call_args.args[0])
        with mock.patch.object(models, "spent", return_value=0.02), \
                mock.patch.object(models, "BUDGET", 0.05), \
                mock.patch("builtins.print") as out:
            self.assertEqual(models.main(["spent"]), 0)
        self.assertEqual("today 0.02000 USD of 0.05 USD", out.call_args.args[0])

    def test_missing_price_of_a_paid_model_is_not_free(self):
        self.post(urllib.error.URLError("weg"), answer(cost=None))
        models.choose("x", "?", {"U3": "defend"})
        self.assertGreater(models.spent(), 0)

    def test_probe_asks_every_model_about_every_sample(self):
        n = len(models.MODELS) * len(models.SAMPLES)
        post = self.post(*[answer()] * n)
        with mock.patch("builtins.print") as out:
            self.assertEqual(models.probe(), 0)
        self.assertEqual({call.args[0] for call in post.call_args_list}, set(models.MODELS))
        self.assertIn(f"{len(models.MODELS)} of {n} correct", out.call_args.args[0])

    def test_classify_uses_the_skilltree(self):
        post = self.post(answer())
        self.assertEqual(models.classify("was slain by Zombie")[0], "U3")
        self.assertIn("U13", post.call_args.args[2]["wahl"]["criteria"])


if __name__ == "__main__":
    unittest.main()
