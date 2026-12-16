"""B15: Auftrag verstehen. Ohne Minecraft, ohne Modell."""
import unittest
from pathlib import Path

from verstehen import Etappe, verstehe

KATALOG = {name: [name] for name in (
    "cobblestone", "dirt", "diamond", "iron_ingot", "torch", "diamond_pickaxe", "stone_pickaxe", "coal", "bread",
    "crafting_table", "stick", "sand", "iron_sword", "bucket", "wheat")}
KATALOG |= {"log": ["oak_log", "spruce_log"], "planks": ["oak_planks"], "bed": ["white_bed"]}


def holen(was, anzahl):
    return Etappe("holen", was=was, anzahl=anzahl)


def bringen(was, anzahl):
    return Etappe("bringen", was=was, anzahl=anzahl, ziel="Kai")


# B15.2: 20 Saetze, jeweils richtiger Auftrag oder passende Rueckfrage
SAETZE = {
    "hol mir 64 Holz": [holen("log", 64), bringen("log", 64)],
    "Hol mir bitte 1000 Holz!": [holen("log", 1000), bringen("log", 1000)],
    "sammel 20 Bruchstein": [holen("cobblestone", 20)],
    "besorg uns mal zehn Fackeln": [holen("torch", 10), bringen("torch", 10)],
    "kannst du mir einen Stack Erde holen?": [holen("dirt", 64), bringen("dirt", 64)],
    "mach dir eine Steinspitzhacke": [holen("stone_pickaxe", 1)],
    "craft 4 sticks": [holen("stick", 4)],
    "hol 3 Eisen und 2 Diamanten": [holen("iron_ingot", 3), holen("diamond", 2)],
    "bring mir 5 Brote": [holen("bread", 5), bringen("bread", 5)],
    "komm her": [Etappe("kommen", ziel="Kai")],
    "komm bitte mal zu mir": [Etappe("kommen", ziel="Kai")],
    "folge mir": [Etappe("folgen", ziel="Kai")],
    "komm mit": [Etappe("folgen", ziel="Kai")],
    "geh zu 100 64 -20": [Etappe("gehen", ziel=[100, 64, -20])],
    "lauf nach x=100 z=-20": [Etappe("gehen", ziel=[100, -20])],
    "stopp": "stopp",
    "was machst du gerade?": "status",
    "hol mir Holz": "frage",
    "hol mir was": "frage",
    "hol mir 5000 Holz": "frage",
}


class Saetze(unittest.TestCase):
    def test_twenty_sentences(self):
        self.assertEqual(20, len(SAETZE))
        for satz, erwartet in SAETZE.items():
            with self.subTest(satz):
                ergebnis = verstehe(satz, "Kai", KATALOG)
                if isinstance(erwartet, str):
                    self.assertEqual(erwartet, ergebnis.art)
                    self.assertEqual([], ergebnis.etappen)
                else:
                    self.assertEqual("auftrag", ergebnis.art, ergebnis.antwort)
                    self.assertEqual(erwartet, ergebnis.etappen)


class Anleitung(unittest.TestCase):
    def test_every_example_in_the_readme_works(self):
        text = (Path(__file__).resolve().parent.parent / "README.md").read_text()
        zeilen = text.split("| Versteht er heute |")[1].split("\n\n")[0].splitlines()[2:]
        saetze = [satz.strip() for zeile in zeilen for satz in zeile.split("|")[1].split("·")]
        self.assertGreater(len(saetze), 5)
        for satz in saetze:
            with self.subTest(satz):
                self.assertIn(verstehe(satz, "Kai", KATALOG).art, ("auftrag", "status", "stopp"))


class Vollstaendig(unittest.TestCase):
    """B15.1: fehlt etwas, wird gefragt statt geraten."""

    def test_question_can_be_answered_with_a_number(self):
        frage = verstehe("hol mir Holz", "Kai", KATALOG)
        self.assertIn("Wie viel", frage.antwort)
        self.assertEqual([holen("log", 30), bringen("log", 30)],
                         verstehe(frage.offen.format("30"), "Kai", KATALOG).etappen)

    def test_one_tool_needs_no_number(self):
        self.assertEqual([holen("iron_sword", 1), bringen("iron_sword", 1)],
                         verstehe("hol mir Eisenschwert", "Kai", KATALOG).etappen)

    def test_what_is_not_understood_is_never_ignored(self):
        for satz in ("hol mir 10 Holz aus der roten Kiste", "hol kein Holz", "hol nicht 5 Holz", "bau mir ein Haus",
                     "hol mir 5 Quarks", "Holz", "geh zu 5", "folge dem Schaf", "hallo"):
            with self.subTest(satz):
                self.assertEqual("unklar", verstehe(satz, "Kai", KATALOG).art)

    def test_stop_wins_whatever_follows(self):
        for satz in ("Stopp!", "stop", "halt", "hör auf", "Stopp, hol lieber 5 Holz", "warte", "bleib stehen"):
            with self.subTest(satz):
                self.assertEqual("stopp", verstehe(satz, "Kai", KATALOG).art)

    def test_item_must_exist_in_the_body(self):
        self.assertEqual("unklar", verstehe("hol 5 Sand", "Kai", {"log": ["oak_log"]}).art)

    def test_numbers(self):
        self.assertEqual("frage", verstehe("hol 0 Holz", "Kai", KATALOG).art)
        self.assertEqual([holen("log", 128)], verstehe("hol 2 Stacks Holz", "Kai", KATALOG).etappen)


if __name__ == "__main__":
    unittest.main()
