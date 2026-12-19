"""Static checks for UI pieces that have no browser test runner here."""
import unittest
from pathlib import Path

SEITE = Path(__file__).with_name("index.html").read_text(encoding="utf-8")


class Oberflaeche(unittest.TestCase):
    def test_agent_steps_are_collapsed_and_formatted(self):
        self.assertIn('el("details", "agentsteps")', SEITE)
        self.assertIn("Agent steps (", SEITE)
        self.assertIn("function agentZeile", SEITE)
        self.assertIn("→ ${erg}", SEITE)

    def test_budget_dashboard_is_visible_in_overview(self):
        self.assertIn('id="budget"', SEITE)
        self.assertIn('id="budgetbalken"', SEITE)
        self.assertIn("function zeigeBudget", SEITE)
        self.assertIn("cents per day", SEITE)
        self.assertIn("No daily limit.", SEITE)
        self.assertIn("k.budget != null", SEITE)


if __name__ == "__main__":
    unittest.main()
