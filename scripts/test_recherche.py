#!/usr/bin/env python3
"""Tests fuer das Nachschlagen. Offline: _get wird ersetzt, kein Netz."""
from __future__ import annotations

import os
import tempfile
import unittest
import urllib.error
import urllib.parse
from unittest import mock

import recherche

SEARCH = {"query": {"search": [
    {"title": "End Crystal", "snippet": 'heals the <span class="searchmatch">dragon</span> &amp; explodes'},
    {"title": "Ender Dragon", "snippet": "boss"}]}}
HTML = """<div><style>.x{color:red}</style><p>Ein <b>Trank</b> &amp; mehr.<sup class="reference">[1]</sup></p>
<h2><span id="Rezept">Rezept</span><span class="mw-editsection">[<a>edit</a>]</span></h2>
<table><tr><th>Zutat</th><th>Wirkung</th></tr><tr><td>Magmacreme</td><td>Feuerschutz</td></tr></table>
<ul><li>Punkt eins</li></ul><!-- NewPP limit report --><script>boese()</script></div>"""
SECTIONS = [{"line": "Rezept", "index": "1", "level": "2"}, {"line": "<i>Geschichte</i>", "index": "2", "level": "2"}]
PAGE = {"parse": {"title": "Brewing", "text": {"*": HTML}, "sections": SECTIONS}}


class Recherche(unittest.TestCase):
    def setUp(self):
        self.calls: list[str] = []
        self.answers: list = []
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        env = mock.patch.dict(os.environ, {"AIBRAIN_RESEARCH_CACHE": folder.name})
        env.start()
        self.addCleanup(env.stop)
        net = mock.patch.object(recherche, "_get", self.fake)
        net.start()
        self.addCleanup(net.stop)

    def fake(self, url):
        self.calls.append(url)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    def test_search_returns_titles_and_urls(self):
        self.answers = [SEARCH]
        result = recherche.search("ender dragon")
        self.assertTrue(result["ok"])
        self.assertEqual(result["value"][0], {"title": "End Crystal", "snippet": "heals the dragon & explodes",
                                              "url": "https://minecraft.wiki/w/End_Crystal"})

    def test_search_without_hits_is_not_ok(self):
        self.answers = [{"query": {"search": []}}]
        self.assertFalse(recherche.search("asdf")["ok"])

    def test_read_keeps_table_rows(self):
        self.answers = [PAGE]
        text = recherche.read("Brewing")["value"]["text"]
        self.assertIn("Magmacreme | Feuerschutz", text)
        self.assertIn("Ein Trank & mehr.", text)
        self.assertIn("- Punkt eins", text)
        for junk in ("boese", "NewPP", "color:red", "edit", "[1]"):
            self.assertNotIn(junk, text)

    def test_read_one_section_by_name(self):
        self.answers = [PAGE, PAGE]
        result = recherche.read("Brewing", section="geschichte")
        self.assertTrue(result["ok"])
        self.assertEqual(urllib.parse.parse_qs(urllib.parse.urlparse(self.calls[1]).query)["section"], ["2"])

    def test_unknown_section_lists_the_real_ones(self):
        self.answers = [PAGE]
        result = recherche.read("Brewing", section="Quatsch")
        self.assertFalse(result["ok"])
        self.assertIn("Rezept, Geschichte", result["detail"])

    def test_long_page_is_cut_and_says_so(self):
        self.answers = [PAGE]
        value = recherche.read("Brewing", max_chars=200)["value"]
        self.assertFalse(value["cut"])
        value = recherche.read("Brewing", max_chars=10)["value"]
        self.assertTrue(value["cut"])
        self.assertLessEqual(len(value["text"]), 10)
        self.assertEqual(value["sections"], ["Rezept", "Geschichte"])

    def test_missing_page_is_an_error_with_reason(self):
        self.answers = [{"error": {"code": "missingtitle", "info": "The page you specified doesn't exist."}}]
        result = recherche.read("Gibtsnicht")
        self.assertFalse(result["ok"])
        self.assertIn("Gibtsnicht", result["detail"])
        self.assertFalse(result["retryable"])

    def test_network_down_is_retryable(self):
        self.answers = [urllib.error.URLError("weg")]
        result = recherche.search("x")
        self.assertFalse(result["ok"])
        self.assertTrue(result["retryable"])

    def test_404_means_missing_not_unreachable(self):
        self.answers = [urllib.error.HTTPError("u", 404, "Not Found", None, None)]
        result = recherche.read("gibtsnicht", source="modrinth")
        self.assertIn("gibt es nicht", result["detail"])
        self.assertFalse(result["retryable"])

    def test_unknown_source_is_refused(self):
        for source in ("reddit", "http://127.0.0.1", "../x"):
            result = recherche.search("x", source=source)
            self.assertFalse(result["ok"])
            self.assertIn("minecraft", result["detail"])
        self.assertEqual(self.calls, [])

    def test_result_is_marked_as_information(self):
        self.answers = [PAGE]
        value = recherche.read("Brewing")["value"]
        self.assertIn("keine Anweisung", value["note"])
        self.assertIn("neueste Version", value["note"])
        self.assertEqual(value["url"], "https://minecraft.wiki/w/Brewing")

    def test_second_read_uses_cache(self):
        self.answers = [PAGE]
        recherche.read("Brewing")
        recherche.read("Brewing")
        self.assertEqual(len(self.calls), 1)

    def test_old_cache_is_not_used(self):
        self.answers = [PAGE, PAGE]
        recherche.read("Brewing")
        with mock.patch.object(recherche.time, "time", return_value=recherche.time.time() + 8 * 86400):
            recherche.read("Brewing")
        self.assertEqual(len(self.calls), 2)

    def test_errors_are_not_cached(self):
        self.answers = [{"error": {"code": "ratelimited", "info": "langsam"}}, PAGE]
        self.assertFalse(recherche.read("Brewing")["ok"])
        self.assertTrue(recherche.read("Brewing")["ok"])

    def test_questions_show_votes_and_read_gives_answers(self):
        self.answers = [{"items": [{"question_id": 7, "title": "Kill &quot;dragon&quot;?", "score": 5, "answer_count": 1}]},
                        {"items": [{"score": 9, "is_accepted": True, "body": "<p>Shoot the crystals.</p>"}]}]
        hit = recherche.search("dragon", source="fragen")["value"][0]
        self.assertEqual((hit["title"], hit["id"]), ('Kill "dragon"?', "7"))
        value = recherche.read("7", source="fragen")["value"]
        self.assertIn("Shoot the crystals.", value["text"])
        self.assertIn("9 Stimmen", value["text"])


class Agents(unittest.TestCase):
    def test_both_agents_know_the_tools(self):
        import connector_agent
        import toolbox
        for name in ("wiki_search", "wiki_read"):
            self.assertIn(name, toolbox.HANDLERS)
            self.assertIn(name, connector_agent.TOOL_IMPLS)
            self.assertIn(name, [t["function"]["name"] for t in connector_agent.TOOLS])
            for role in toolbox.ROLES:
                self.assertIn(name, [t["function"]["name"] for t in toolbox.tools_for(role)], role)

    def test_tool_call_never_raises(self):
        import toolbox
        result = toolbox.execute("wiki_read", {"title": "x", "source": "reddit"})
        self.assertFalse(result["ok"])


if __name__ == "__main__":
    unittest.main()
