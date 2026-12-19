"""Offline tests for blueprint search, scoring and selection (model and network stubbed)."""
from __future__ import annotations

import json
import unittest
from unittest import mock

import plan_search

blueprints = plan_search.blueprints


def cand(source="Abfielder", ident="1", **extra):
    base = blueprints._candidate(source=source, id=ident, title="Medieval House", author="Kai",
                                 tags=["house", "medieval"], dimensions=(15, 12, 13), blocks=900,
                                 downloads=5000, views=9000, top_blocks=["stone_bricks", "oak_planks"])
    base.update(extra)
    return base


def fake_json(answer: dict):
    return lambda _system, _user: json.dumps(answer)


class Analyse(unittest.TestCase):
    def test_build_wish_detection(self):
        for text in ("bau ein haus", "baue eine farm", "build a tower", "kannst du ein schloss bauen"):
            self.assertTrue(plan_search.ist_bauwunsch(text), text)
        for text in ("hol mir holz", "komm her", "was baust du?"):
            self.assertFalse(plan_search.ist_bauwunsch(text), text)

    def test_making_an_item_is_not_building(self):
        """ "make me a door" will ein Teil aus der Werkbank und keinen Bauplan aus dem Netz."""
        for text in ("make me a door", "make me 4 stairs", "make me a fishing rod", "create a sign", "can you make me red dye"):
            self.assertFalse(plan_search.ist_bauwunsch(text), text)
        for text in ("make me a house", "make a big castle", "create a wheat farm", "can you make me a tower"):
            self.assertTrue(plan_search.ist_bauwunsch(text), text)

    def test_german_wish_becomes_english_query(self):
        criteria = plan_search.analysiere("bau ein mehrstöckiges haus", llm=lambda *_: "")
        self.assertIn("house", " ".join(criteria["queries"]).lower())
        self.assertIn("two story", " ".join(criteria["queries"]).lower())
        self.assertEqual("", criteria["frage"])

    def test_vague_wish_asks_a_question(self):
        criteria = plan_search.analysiere("bau was", llm=lambda *_: "")
        self.assertEqual([], criteria["queries"])
        self.assertIn("What exactly", criteria["frage"])

    def test_model_can_expand_queries_and_ask(self):
        llm = fake_json({"queries": ["medieval starter house", "small medieval cottage"], "typ": "house",
                         "stil": "medieval", "groesse": "small", "frage": ""})
        criteria = plan_search.analysiere("bau was kleines mittelalterliches", llm=llm)
        self.assertIn("medieval starter house", criteria["queries"])
        self.assertEqual("medieval", criteria["stil"])
        vague = fake_json({"queries": [], "typ": "", "stil": "", "groesse": "", "frage": "Welcher Stil?"})
        self.assertEqual("Welcher Stil?", plan_search.analysiere("bau was", llm=vague)["frage"])

    def test_question_form_is_cleaned(self):
        criteria = plan_search.analysiere("kannst du ein modernes haus bauen", llm=lambda *_: "")
        self.assertIn("modern", criteria["queries"][0].lower())
        self.assertIn("house", criteria["queries"][0].lower())
        self.assertNotIn("kannst", criteria["queries"][0].lower())

    def test_url_is_kept_as_direct_source(self):
        criteria = plan_search.analysiere("bau https://example.com/house.litematic", llm=lambda *_: "")
        self.assertEqual("https://example.com/house.litematic", criteria["url"])


class Bewerten(unittest.TestCase):
    def test_deterministic_score_prefers_fitting_buildable_plan(self):
        good = cand()
        too_big = cand("MineSchematic", "big", title="Huge castle", tags=["castle"], dimensions=(100, 80, 90),
                       blocks=50000)
        bad_blocks = cand(title="Farm house", tags=["farm"], top_blocks=["bed", "spawner"])
        modded = cand("MineSchematic", "mod", required_mods=["create"], min_version="1.21.6")
        ranked, frage = plan_search.bewerte([too_big, bad_blocks, modded, good], {
            "queries": ["medieval house"], "wish": "bau ein mittelalterliches haus", "typ": "house",
            "stil": "medieval", "groesse": ""}, llm=lambda *_: "")
        self.assertEqual("Abfielder:1", ranked[0]["id_key"])
        self.assertEqual("", frage)
        self.assertGreater(ranked[0]["score"], ranked[-1]["score"])
        self.assertIn("too large", " ".join(ranked[1]["notes"] + ranked[0]["notes"]) + " ".join(
            note for item in ranked for note in item["notes"]))

    def test_model_scores_are_combined_and_choice_wins(self):
        first = cand(ident="a", title="Plain House")
        second = cand(ident="b", title="Medieval Cottage", tags=["medieval", "house"])
        answer = {"scores": [{"id": "Abfielder:a", "score": 4.0, "reason": "ok"},
                             {"id": "Abfielder:b", "score": 9.0, "reason": "fits medieval"}],
                  "choice": "Abfielder:b", "frage": ""}
        ranked, frage = plan_search.bewerte([first, second], {
            "queries": ["medieval house"], "wish": "mittelalterliches haus", "typ": "house", "stil": "medieval",
            "groesse": ""}, llm=fake_json(answer))
        self.assertEqual("Abfielder:b", ranked[0]["id_key"])
        self.assertEqual(9.0, ranked[0]["llm_score"])
        self.assertEqual("fits medieval", ranked[0]["llm_reason"])
        self.assertEqual("", frage)

    def test_model_question_is_returned_when_it_cannot_rate(self):
        answer = {"scores": [], "choice": "", "frage": "Welche Größe?"}
        ranked, frage = plan_search.bewerte([cand()], {
            "queries": ["haus"], "wish": "bau ein haus", "typ": "house", "stil": "", "groesse": ""},
            llm=fake_json(answer))
        self.assertTrue(ranked)
        self.assertEqual("Welche Größe?", frage)


class Lokal(unittest.TestCase):
    PLAENE = [
        {"name": "web_tiny_starter_home", "titel": "Tiny Starter Home (Abfielder)", "art": "house", "tags": ["house", "small", "tiny"]},
        {"name": "web_sugarcane_farm", "titel": "Automatic Sugar Cane Farm (Abfielder)", "art": "farm",
         "tags": ["farm", "sugar_cane", "automatic"]},
    ]

    def test_picks_unique_curated_plan(self):
        self.assertEqual("web_tiny_starter_home", plan_search.lokale_wahl("bau tiny starter home", self.PLAENE)["name"])
        self.assertEqual("web_sugarcane_farm", plan_search.lokale_wahl("build automatic sugar cane farm", self.PLAENE)["name"])

    def test_no_match_or_tie_returns_none(self):
        self.assertIsNone(plan_search.lokale_wahl("bau ein meer", self.PLAENE))
        tie = self.PLAENE + [{"name": "web_other_house", "titel": "Tiny Starter Home", "art": "house", "tags": ["house", "small", "tiny"]}]
        self.assertIsNone(plan_search.lokale_wahl("bau tiny starter home", tie))


class Suche(unittest.TestCase):
    def test_skips_blocked_download_and_takes_next_candidate(self):
        first = cand("MineSchematic", "locked", title="Perfect House")
        second = cand("Abfielder", "ok", title="Wooden House")
        calls = []

        def importer(candidate):
            calls.append(candidate["id"])
            if candidate["id"] == "locked":
                raise blueprints.DownloadBlocked("captcha")
            return "abfielder_ok", {"title": candidate["title"]}

        answer = {"scores": [{"id": "MineSchematic:locked", "score": 10, "reason": "best"},
                             {"id": "Abfielder:ok", "score": 8, "reason": "good"}],
                  "choice": "MineSchematic:locked", "frage": ""}
        with mock.patch.object(plan_search.planner, "bereit", return_value=False):
            name, info, follow = plan_search.suche_und_waehle(
                "bau ein mittelalterliches haus",
                llm=lambda system, user: ("{}" if "queries" in system else json.dumps(answer)),
                search=lambda queries, limit_per_source=4, progress=None: [first, second],
                importer=importer)
        self.assertEqual("abfielder_ok", name)
        self.assertIn("Abfielder", info)
        self.assertFalse(follow)
        self.assertEqual(["locked", "ok"], calls)

    def test_no_hit_asks_followup(self):
        with mock.patch.object(plan_search.planner, "bereit", return_value=False):
            name, info, follow = plan_search.suche_und_waehle(
                "bau eine unterwasserstadt", llm=lambda *_: "", search=lambda *a, **k: [], importer=lambda c: None)
        self.assertEqual("", name)
        self.assertTrue(follow)
        self.assertIn("Abfielder", info)

    def test_question_from_analysis_or_rating_is_carried(self):
        answer = {"queries": [], "typ": "", "stil": "", "groesse": "", "frage": "Welcher Stil?"}
        with mock.patch.object(plan_search.planner, "bereit", return_value=False):
            name, info, follow = plan_search.suche_und_waehle("bau was", llm=fake_json(answer))
        self.assertEqual(("", "Welcher Stil?", True), (name, info, follow))

    def test_direct_url_is_imported(self):
        seen = []

        def importer(candidate):
            seen.append(candidate)
            return "url_house", {"title": candidate["title"]}

        with mock.patch.object(plan_search.planner, "bereit", return_value=False):
            name, info, follow = plan_search.suche_und_waehle(
                "bau https://example.com/house.litematic", llm=lambda *_: "", importer=importer)
        self.assertEqual("url_house", name)
        self.assertEqual("URL", info)
        self.assertFalse(follow)
        self.assertEqual("https://example.com/house.litematic", seen[0]["url"])


if __name__ == "__main__":
    unittest.main()
