"""B15: Auftrag verstehen. Ohne Minecraft, ohne Modell."""
import unittest
from pathlib import Path

from understand import Etappe, titel, verstehe

KATALOG = {name: [name] for name in (
    "cobblestone", "dirt", "diamond", "iron_ingot", "torch", "diamond_pickaxe", "stone_pickaxe", "coal", "bread",
    "crafting_table", "stick", "sand", "iron_sword", "bucket", "wheat", "chest", "red_dye", "poppy", "wheat_seeds")}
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
        zeilen = text.split("| Understands today |")[1].split("\n\n")[0].splitlines()[2:]
        saetze = [satz.strip() for zeile in zeilen for satz in zeile.split("|")[1].split("·")]
        self.assertGreater(len(saetze), 5)
        for satz in saetze:
            with self.subTest(satz):
                self.assertIn(verstehe(satz, "Kai", KATALOG).art, ("auftrag", "status", "stopp"))


class Vollstaendig(unittest.TestCase):
    """B15.1: fehlt etwas, wird gefragt statt geraten."""

    def test_question_can_be_answered_with_a_number(self):
        frage = verstehe("hol mir Holz", "Kai", KATALOG)
        self.assertIn("How many", frage.antwort)
        self.assertEqual([holen("log", 30), bringen("log", 30)],
                         verstehe(frage.offen.format("30"), "Kai", KATALOG).etappen)

    def test_one_tool_needs_no_number(self):
        self.assertEqual([holen("iron_sword", 1), bringen("iron_sword", 1)],
                         verstehe("hol mir Eisenschwert", "Kai", KATALOG).etappen)

    def test_what_is_not_understood_is_never_ignored(self):
        for satz in ("hol mir 10 Holz aus der roten Kiste", "hol kein Holz", "hol nicht 5 Holz", "bau mir ein Haus",
                     "hol mir 5 Quarks", "Holz", "geh zu 5", "folge dem Schaf"):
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


class Sets(unittest.TestCase):
    """Eine Rüstung sind vier Teile, Werkzeuge sind fünf. Niemand zählt die einzeln auf."""
    RUESTUNG = [f"iron_{teil}" for teil in ("helmet", "chestplate", "leggings", "boots")]
    WERKZEUGE = [f"iron_{teil}" for teil in ("pickaxe", "axe", "shovel", "sword", "hoe")]
    ALLES = KATALOG | {name: [name] for name in RUESTUNG + WERKZEUGE}

    def test_armor_and_tools(self):
        beides = self.RUESTUNG + self.WERKZEUGE
        for satz, teile in {"hol mir full eisen rüstung und werkzeuge": beides,
                            "hol mir eine komplette Eisenrüstung und Eisenwerkzeuge": beides,
                            "besorg mir Rüstung aus Eisen": self.RUESTUNG,
                            "mach mir Eisenwerkzeug": self.WERKZEUGE}.items():
            with self.subTest(satz):
                self.assertEqual([holen(teil, 1) for teil in teile] + [bringen(teil, 1) for teil in teile],
                                 verstehe(satz, "Kai", self.ALLES).etappen)

    def test_never_half_a_set_and_never_a_guessed_material(self):
        ohne_helm = {name: ids for name, ids in self.ALLES.items() if name != "iron_helmet"}
        self.assertEqual("unklar", verstehe("hol mir Eisenrüstung", "Kai", ohne_helm).art)
        for satz in ("hol mir Werkzeuge", "hol mir Steinrüstung", "hol 5 Holz und Werkzeuge", "hol mir rote Eisenrüstung"):
            with self.subTest(satz):
                self.assertEqual("unklar", verstehe(satz, "Kai", self.ALLES).art)


class Spieler(unittest.TestCase):
    def test_a_known_player_is_a_target(self):
        for satz, art, ziel in (("geh zu karottenbunker", "kommen", "Karottenbunker"),
                                ("lauf bitte mal zu Karottenbunker!", "kommen", "Karottenbunker"),
                                ("folge karottenbunker", "folgen", "Karottenbunker"), ("geh zu mir", "kommen", "Kai")):
            with self.subTest(satz):
                self.assertEqual([Etappe(art, ziel=ziel)],
                                 verstehe(satz, "Kai", KATALOG, ["Kai", "Karottenbunker"]).etappen)

    def test_an_unknown_name_is_not_guessed(self):
        self.assertEqual("unklar", verstehe("geh zu karottenbunker", "Kai", KATALOG, ["Kai"]).art)


class Gemein(unittest.TestCase):
    """Saetze, die fast wie ein Auftrag aussehen. Lieber nachfragen als das Falsche tun."""
    ORTE = {"basis": [1, 2, 3, "OVERWORLD"]}
    INVENTAR = {"iron_ingot": 3}

    def art(self, satz):
        return verstehe(satz, "Kai", KATALOG, ["Kai", "Gurkentruppe"], self.INVENTAR, self.ORTE).art

    def test_almost_orders_are_not_guessed(self):
        for satz in ("stopf die kiste voll", "nicht 5 sondern 10 holz", "egal was, hol 5 holz", "hol 5 holz kohle",
                     "hol 5 holz und dann stopp", "hol mir das schwert von gurkentruppe", "vergiss nicht die fackeln",
                     "geh sterben", "geh weg", "komm nicht her", "komm später her", "folge gurkentruppe und dann hol 5 holz",
                     "hast du lust zu spielen?", "wo ist das nächste dorf", "merk dir 10 holz", "hier ist ein creeper",
                     "gib mir alles gold der welt", "bring es mir", "hol 5 holz und bau ein haus"):
            with self.subTest(satz):
                self.assertEqual("unklar", self.art(satz))

    def test_every_way_to_say_stop(self):
        for satz in ("STOOOPPPP!!!!", "nein", "nein, lass das", "lass es sein", "schluss jetzt", "lieber nicht", "vergiss es",
                     "genug", "aufhören"):
            with self.subTest(satz):
                self.assertEqual("stopp", self.art(satz))

    def test_questions_never_start_work(self):
        for satz, art in {"hast du eisen?": "wie_viel", "wo bin ich": "wo", "wo ist meine basis": "wo", "danke": "antwort",
                          "hilfe": "hilfe", "wie viele leben hast du?": "befinden", "geh auf höhe 999": "antwort",
                          "merk dir das": "antwort", "hol mir -5 holz": "frage"}.items():
            with self.subTest(satz):
                self.assertEqual(art, self.art(satz))

    def test_for_someone_else(self):
        def fuer(satz):
            return verstehe(satz, "Kai", KATALOG, ["Kai", "Gurkentruppe"], self.INVENTAR, self.ORTE)
        self.assertEqual([holen("log", 5), Etappe("bringen", "log", 5, "Gurkentruppe")],
                         fuer("bring gurkentruppe 5 holz").etappen)
        self.assertEqual([Etappe("bringen", "iron_ingot", 3, "Gurkentruppe")], fuer("gib gurkentruppe alles").etappen)
        self.assertEqual("bring Gurkentruppe {} holz", fuer("bring gurkentruppe holz").offen)


class EinStueck(unittest.TestCase):
    """Ohne Zahl ist "a door" genau eine, und Tuer, Treppe, Zaun kennt er auch auf Deutsch."""

    KATALOG = {name: [name] for name in ("door", "stairs", "sign", "fence", "hopper", "poppy", "log", "water_bucket")}

    def test_one_piece(self):
        for satz, was, anzahl in (("make me a door", "door", 1), ("make me a sign", "sign", 1), ("craft me a hopper", "hopper", 1),
                                  ("mach mir eine Tür", "door", 1), ("craft mir 3 Zäune", "fence", 3),
                                  ("mach mir 4 Treppen", "stairs", 4), ("get me a poppy", "poppy", 1)):
            v = verstehe(satz, "Kai", self.KATALOG)
            self.assertEqual([("holen", was, anzahl), ("bringen", was, anzahl)],
                             [(e.art, e.was, e.anzahl) for e in v.etappen], satz)

    def test_an_article_does_not_invent_orders(self):
        for satz in ("tell me a joke", "a nice day", "i am a player"):
            self.assertEqual("unklar", verstehe(satz, "Kai", self.KATALOG).art, satz)


class ErstUnverstanden(unittest.TestCase):
    """Beim Durchspielen von survey.py gefunden: auf Deutsch ging es, auf Englisch nicht."""

    def test_eat_something_reports_hunger(self):
        for satz in ("eat something", "eat", "have something to eat", "iss was", "iss etwas", "iß was", "esse was"):
            with self.subTest(satz):
                verstanden = verstehe(satz, "Kai", KATALOG)
                self.assertEqual("hunger", verstanden.art, satz)
                self.assertEqual([], verstanden.etappen, satz)

    def test_brew_healing_potion(self):
        for satz in ("brew a healing potion", "brau einen heiltrank"):
            with self.subTest(satz):
                self.assertEqual([Etappe("brauen", was="healing_potion", anzahl=1)],
                                 verstehe(satz, "Kai", KATALOG).etappen, satz)

    def test_enchant_my_sword(self):
        for satz in ("enchant my sword", "verzauber mein schwert"):
            with self.subTest(satz):
                self.assertEqual([Etappe("verzaubern", was="iron_sword", anzahl=1)],
                                 verstehe(satz, "Kai", KATALOG, inventar={"iron_sword": 1}).etappen, satz)
        antwort = verstehe("enchant my sword", "Kai", KATALOG, inventar={})
        self.assertEqual("antwort", antwort.art)

    def test_trade_with_villager(self):
        for satz in ("trade with the villager", "handel mit dem dorfbewohner"):
            with self.subTest(satz):
                self.assertEqual([Etappe("handeln", anzahl=1)],
                                 verstehe(satz, "Kai", KATALOG).etappen, satz)

    def test_go_fishing(self):
        for satz in ("go fishing", "geh angeln"):
            with self.subTest(satz):
                self.assertEqual([Etappe("angeln", was="cod", anzahl=1)],
                                 verstehe(satz, "Kai", KATALOG).etappen, satz)

    def test_light_up_the_area(self):
        for satz in ("light up this area", "light up the area", "leuchte die gegend aus",
                     "beleuchte die fläche", "mach hier licht"):
            with self.subTest(satz):
                self.assertEqual([Etappe("licht", anzahl=16)],
                                 verstehe(satz, "Kai", KATALOG).etappen, satz)

    def test_care_for_animals(self):
        for satz, art, mob in (("breed the cows", "zuechten", "cow"), ("züchte die kühe", "zuechten", "cow"),
                               ("feed the chickens", "fuettern", "chicken"), ("fütter die hühner", "fuettern", "chicken"),
                               ("tame the wolf", "zahmen", "wolf"), ("zähm den wolf", "zahmen", "wolf")):
            with self.subTest(satz):
                self.assertEqual([Etappe(art, was=mob, anzahl=1)],
                                 verstehe(satz, "Kai", KATALOG).etappen, satz)

    def test_find_village_and_explore(self):
        for satz in ("find a village", "such ein dorf"):
            with self.subTest(satz):
                self.assertEqual([Etappe("dorf", anzahl=1)], verstehe(satz, "Kai", KATALOG).etappen, satz)
        for satz in ("explore the area", "erkunde die gegend"):
            with self.subTest(satz):
                self.assertEqual([Etappe("erkunden", anzahl=1)], verstehe(satz, "Kai", KATALOG).etappen, satz)

    def test_use_door_and_lever(self):
        for satz, was in (("open the door", "door"), ("mach die tür auf", "door"),
                          ("pull the lever", "lever"), ("leg den hebel um", "lever")):
            with self.subTest(satz):
                self.assertEqual([Etappe("benutzen", was=was)], verstehe(satz, "Kai", KATALOG).etappen, satz)

    def test_build_portal(self):
        for satz in ("build a nether portal", "bau ein netherportal"):
            with self.subTest(satz):
                self.assertEqual([Etappe("portal", anzahl=1)], verstehe(satz, "Kai", KATALOG).etappen, satz)

    def test_wall_and_bridge(self):
        for satz in ("build a wall 5 long and 2 high", "bau eine mauer 5 lang und 2 hoch"):
            with self.subTest(satz):
                v = verstehe(satz, "Kai", KATALOG, inventar={"cobblestone": 10})
                self.assertEqual([Etappe("mauer", was="cobblestone", anzahl=10, ziel=[5, 2])], v.etappen, satz)
        for satz in ("build a bridge over the water", "bau eine brücke über das wasser"):
            with self.subTest(satz):
                v = verstehe(satz, "Kai", KATALOG, inventar={"oak_planks": 32})
                self.assertEqual([Etappe("bruecke", was="oak_planks", anzahl=1)], v.etappen, satz)

    def test_dig_clear_fill(self):
        for satz, n in (("dig a 3x3 hole here", 3), ("grab hier ein 3x3 loch", 3)):
            with self.subTest(satz):
                self.assertEqual([Etappe("loch", anzahl=n)], verstehe(satz, "Kai", KATALOG).etappen, satz)
        for satz in ("remove the stone blocks over there", "räum die steine da weg"):
            with self.subTest(satz):
                self.assertEqual([Etappe("wegraeumen", was="stone", anzahl=1)], verstehe(satz, "Kai", KATALOG).etappen, satz)
        for satz in ("fill the hole", "mach das loch zu"):
            with self.subTest(satz):
                v = verstehe(satz, "Kai", KATALOG, inventar={"dirt": 8})
                self.assertEqual([Etappe("fuellen", was="dirt", anzahl=1)], v.etappen, satz)
        self.assertIn("blocks", verstehe("fill the hole", "Kai", KATALOG).antwort)

    def test_harvest_and_sow(self):
        for satz in ("harvest the wheat", "ernte den weizen", "ernte das feld"):
            with self.subTest(satz):
                self.assertEqual([Etappe("ernten", was="wheat", anzahl=1)], verstehe(satz, "Kai", KATALOG).etappen, satz)
        for satz in ("plant the seeds", "pflanz die samen ein"):
            with self.subTest(satz):
                v = verstehe(satz, "Kai", KATALOG, inventar={"wheat_seeds": 3})
                self.assertEqual([Etappe("saen", was="wheat_seeds", anzahl=1)], v.etappen, satz)
        self.assertIn("seeds", verstehe("plant the seeds", "Kai", KATALOG).antwort)

    def test_chest_questions_and_sorting(self):
        for satz in ("what is in the chest?", "was ist in der truhe?"):
            with self.subTest(satz):
                v = verstehe(satz, "Kai", KATALOG)
                self.assertEqual("truhe_inhalt", v.art, satz)
                self.assertEqual([], v.etappen, satz)
        for satz in ("sort the chest", "sortier die truhe", "sortiere die kiste"):
            with self.subTest(satz):
                v = verstehe(satz, "Kai", KATALOG)
                self.assertEqual("truhe_sortieren", v.art, satz)
                self.assertEqual([], v.etappen, satz)

    def test_jump_orders(self):
        for satz in ("jump", "jump once", "spring", "springe", "hüpf"):
            with self.subTest(satz):
                self.assertEqual([Etappe("springen")], verstehe(satz, "Kai", KATALOG).etappen, satz)

    def test_go_to_animal(self):
        for satz in ("go to the cow", "geh zur kuh", "geh zu der kuh", "lauf zum rind"):
            with self.subTest(satz):
                self.assertEqual([Etappe("hintier", was="cow")], verstehe(satz, "Kai", KATALOG).etappen, satz)

    def test_milk_a_cow(self):
        for satz in ("milk the cow", "milch die kuh", "melk die kuh", "melke eine kuh"):
            with self.subTest(satz):
                self.assertEqual([holen("milk", 1)], verstehe(satz, "Kai", KATALOG).etappen, satz)

    def test_craft_red_dye(self):
        for satz in ("make me red dye", "craft me red dye", "mach mir rote farbe"):
            with self.subTest(satz):
                self.assertEqual([holen("red_dye", 1), bringen("red_dye", 1)],
                                 verstehe(satz, "Kai", KATALOG).etappen, satz)
        self.assertEqual([holen("red_dye", 1)], verstehe("hol 1 rote farbe", "Kai", KATALOG).etappen)

    def test_plant_a_tree(self):
        for satz in ("plant a tree", "plant the sapling", "pflanz einen baum", "pflanze einen baum ein"):
            with self.subTest(satz):
                v = verstehe(satz, "Kai", KATALOG, inventar={"oak_sapling": 1})
                self.assertEqual([Etappe("platzieren", was="oak_sapling")], v.etappen, satz)
        self.assertIn("sapling", verstehe("plant a tree", "Kai", KATALOG).antwort)

    def test_chop_down_a_tree(self):
        for satz in ("chop down a tree", "cut down a tree", "fäll einen baum", "fälle einen baum", "hau einen baum um"):
            with self.subTest(satz):
                self.assertEqual([holen("log", 8)], verstehe(satz, "Kai", KATALOG).etappen, satz)

    def test_time_and_online_questions(self):
        for satz in ("is it day or night?", "ist es tag oder nacht?", "ist es jetzt nacht?"):
            with self.subTest(satz):
                v = verstehe(satz, "Kai", KATALOG)
                self.assertEqual("uhrzeit", v.art, satz)
                self.assertEqual([], v.etappen, satz)
        for satz in ("who is online?", "wer ist online?"):
            with self.subTest(satz):
                v = verstehe(satz, "Kai", KATALOG)
                self.assertEqual("online", v.art, satz)
                self.assertEqual([], v.etappen, satz)

    def test_kill_orders(self):
        for satz, mob, zahl in (("kill 2 cows", "cow", 2), ("kill the zombie", "zombie", 1),
                                ("töte 2 kühe", "cow", 2), ("töte den zombie", "zombie", 1),
                                ("erschlag 3 schafe", "sheep", 3)):
            with self.subTest(satz):
                verstanden = verstehe(satz, "Kai", KATALOG)
                self.assertEqual([Etappe("toeten", was=mob, anzahl=zahl)], verstanden.etappen, satz)
        for satz in ("kill Kai", "töte Kai", "töte Gurkentruppe"):
            with self.subTest(satz):
                self.assertEqual("unklar", verstehe(satz, "Kai", KATALOG, ["Kai", "Gurkentruppe"]).art)

    def test_place_orders(self):
        for satz, was in (("place a torch here", "torch"), ("place a chest", "chest"),
                          ("put down the crafting table", "crafting_table"),
                          ("stell hier eine fackel hin", "torch"), ("stell eine truhe hin", "chest"),
                          ("stell die werkbank hin", "crafting_table")):
            with self.subTest(satz):
                verstanden = verstehe(satz, "Kai", KATALOG, inventar={was: 1})
                self.assertEqual([Etappe("platzieren", was=was)], verstanden.etappen, satz)

    def test_sleep_orders(self):
        for satz in ("go to sleep", "sleep in the bed", "go to bed", "geh schlafen", "schlaf in dem bett", "leg dich schlafen"):
            with self.subTest(satz):
                verstanden = verstehe(satz, "Kai", KATALOG)
                self.assertEqual("auftrag", verstanden.art, satz)
                self.assertEqual([Etappe("schlafen")], verstanden.etappen, satz)

    def test_equipment_orders(self):
        for satz in ("put on your armor", "wear your armor", "zieh deine rüstung an", "rüste dich aus"):
            with self.subTest(satz):
                verstanden = verstehe(satz, "Kai", KATALOG, inventar={"iron_chestplate": 1, "iron_boots": 1})
                self.assertEqual([Etappe("anziehen")], verstanden.etappen, satz)
        for satz, teil in (("take off your helmet", "helmet"), ("zieh deinen helm aus", "helmet"),
                           ("put off your boots", "boots"), ("zieh deine stiefel aus", "boots")):
            with self.subTest(satz):
                self.assertEqual([Etappe("ausziehen", was=teil)],
                                 verstehe(satz, "Kai", KATALOG, inventar={"iron_sword": 1}).etappen, satz)
        for satz in ("hold your sword", "nimm dein schwert in die hand", "halte deinen schwert"):
            with self.subTest(satz):
                self.assertEqual([Etappe("halten", was="iron_sword")],
                                 verstehe(satz, "Kai", KATALOG, inventar={"iron_sword": 1}).etappen, satz)

    def test_house_for_one_person(self):
        for satz in ("build me a house for 1 person", "build a house for one person"):
            v = verstehe(satz, "Kai", KATALOG)
            self.assertEqual(("bauen", "for_1"), (v.art, v.was), satz)

    def test_places(self):
        self.assertEqual("orte", verstehe("which places do you know?", "Kai", KATALOG).art)


class InDieTruhe(unittest.TestCase):
    """B20.3: Sachen in eine Truhe legen, deutsch und englisch."""
    DABEI = {"oak_log": 9, "spruce_log": 1, "iron_ingot": 3, "diamond_pickaxe": 1, "bread": 4}

    def v(self, satz, inventar=None):
        return verstehe(satz, "Kai", KATALOG, ["Kai"], self.DABEI if inventar is None else inventar)

    def test_counted(self):
        for satz in ("leg 5 Holz in die Truhe", "pack bitte 5 holz in eine kiste", "lager 5 Holz ein",
                     "put 5 wood in the chest", "store 5 logs in a chest", "please put 5 wood into your chest"):
            with self.subTest(satz):
                self.assertEqual([Etappe("ablegen", "log", 5)], self.v(satz).etappen)

    def test_all_of_one_thing(self):
        for satz in ("leg dein Holz in die Truhe", "leg das ganze Holz in die Kiste", "put your wood in the chest",
                     "put all your wood in a chest", "store the wood"):
            with self.subTest(satz):
                self.assertEqual([Etappe("ablegen", "log", 10)], self.v(satz).etappen)

    def test_everything_but_not_tools_and_food(self):
        for satz in ("leg alles in die Truhe", "put everything in a chest", "store all your stuff"):
            with self.subTest(satz):
                self.assertEqual({("log", 10), ("iron_ingot", 3)},
                                 {(e.was, e.anzahl) for e in self.v(satz).etappen})

    def test_after_collecting(self):
        for satz in ("hol 20 Holz und leg es in eine Kiste", "get 20 wood and put it in a chest",
                     "get 20 wood then put it in the chest"):
            with self.subTest(satz):
                self.assertEqual([holen("log", 20), Etappe("ablegen", "log", 20)], self.v(satz, {}).etappen)

    def test_too_little_or_unknown(self):
        self.assertIn("only have 10", self.v("leg 50 Holz in die Truhe").antwort)
        self.assertIn("don't have any", self.v("put your dirt in the chest").antwort)
        self.assertEqual("unklar", self.v("leg den Quatsch in die Truhe").art)
        self.assertEqual("unklar", self.v("leg es in die Truhe").art)
        self.assertIn("don't have anything", self.v("leg alles in die Truhe", {"diamond_pickaxe": 1}).antwort)

    def test_title(self):
        self.assertEqual("put 5 Wood in a chest", titel(self.v("leg 5 Holz in die Truhe").etappen))


if __name__ == "__main__":
    unittest.main()


class Bauen(unittest.TestCase):
    """B12.1: Aus der Beschreibung wird ein Bauplan, gebaut wird erst nach dem Ja."""

    def bau(self, satz):
        return verstehe(satz, "Kai", KATALOG)

    def test_house_for_persons(self):
        for satz, plan, holz in (("baue ein haus für 2 personen", "for_2", ""),
                                 ("bau mir eine Hütte", "for_1", ""),
                                 ("bau uns ein haus für zwei personen", "for_2", ""),
                                 ("kannst du ein Haus für vier Leute bauen?", "for_4", ""),
                                 ("bau ein haus für 3 personen aus fichte", "for_3", "spruce"),
                                 ("baue mir ein kleines Haus für eine Person aus Birke", "for_1", "birch"),
                                 ("bau ein haus für mich", "for_1", "")):
            verstanden = self.bau(satz)
            self.assertEqual("bauen", verstanden.art, satz)
            self.assertEqual(plan, verstanden.was, satz)
            self.assertEqual(holz, verstanden.holz, satz)

    def test_too_many_people_is_asked_not_guessed(self):
        verstanden = self.bau("bau ein haus für 20 personen")
        self.assertEqual("unklar", verstanden.art)
        self.assertIn("6", verstanden.antwort)

    def test_a_house_without_people_is_not_guessed(self):
        for satz in ("bau mir ein Haus", "bau uns ein haus aus fichte"):
            verstanden = self.bau(satz)
            self.assertEqual("unklar", verstanden.art, satz)
            self.assertIn("people", verstanden.antwort, satz)

    def test_unknown_wood_is_asked(self):
        verstanden = self.bau("bau ein haus für 2 personen aus marmor")
        self.assertEqual("unklar", verstanden.art)
        self.assertIn("Spruce", verstanden.antwort)

    def test_the_question_can_be_answered(self):
        for satz, antwort, plan, holz in (
                ("bau mir ein Haus", "2", "for_2", ""),
                ("bau uns ein haus aus fichte", "3 personen", "for_3", "spruce"),
                ("bau ein haus für 20 personen", "4", "for_4", ""),
                ("bau ein haus für 2 personen aus marmor", "fichte", "for_2", "spruce"),
                ("build a house", "2 people", "for_2", ""),
                ("build a house for 2 people from marble", "spruce", "for_2", "spruce")):
            frage = self.bau(satz)
            self.assertTrue(frage.offen, satz)
            verstanden = self.bau(frage.offen.format(antwort))
            self.assertEqual("bauen", verstanden.art, (satz, antwort))
            self.assertEqual(plan, verstanden.was, (satz, antwort))
            self.assertEqual(holz, verstanden.holz, (satz, antwort))

    def test_yes_and_no(self):
        for satz in ("ja", "Ja!", "jo", "ok", "klar", "mach das", "bau es", "ja bitte", "los",
                     "bau es da wo du gerade bist", "bau es hier", "build it where you are", "build it here"):
            self.assertEqual("ja", self.bau(satz).art, satz)
        for satz in ("nein", "nö", "lieber nicht", "doch nicht", "nicht bauen", "lass es"):
            self.assertIn(self.bau(satz).art, ("nein", "stopp"), satz)  # "nein" allein heisst schon immer Stopp

    def test_house_words_still_mean_home(self):
        self.assertNotEqual("bauen", self.bau("geh nach haus").art)


class Truhe(unittest.TestCase):
    """B20: „aus der Truhe“ heißt: aus der Truhe neben dem Spieler, und nur, wenn sie frei ist."""

    def test_take_from_the_chest(self):
        for satz, was, anzahl in (("hol mir 3 Eisen aus der Truhe", "iron_ingot", 3),
                                  ("hol mir 10 Holz aus der Kiste hier", "log", 10),
                                  ("bring mir 2 Brot aus dieser Truhe", "bread", 2)):
            with self.subTest(satz):
                verstanden = verstehe(satz, "Kai", KATALOG)
                self.assertEqual("truhe", verstanden.art)
                self.assertEqual([Etappe("truhe", was=was, anzahl=anzahl), bringen(was, anzahl)], verstanden.etappen)

    def test_which_chest_is_not_guessed(self):
        for satz in ("hol mir 10 Holz aus der roten Kiste", "hol mir aus der Truhe", "hol mir 5 Quarks aus der Truhe"):
            with self.subTest(satz):
                self.assertEqual("unklar", verstehe(satz, "Kai", KATALOG).art)


class Warten(unittest.TestCase):
    """B2: „warte hier“ ist ein Auftrag. Er bleibt an der Stelle, bis etwas anderes kommt. „warte“ allein ist Stopp."""

    def test_wait_here(self):
        for satz in ("warte hier", "Warte hier auf mich!", "bleib hier", "bleib da", "warte bitte hier", "warte auf mich"):
            with self.subTest(satz):
                verstanden = verstehe(satz, "Kai", KATALOG)
                self.assertEqual("auftrag", verstanden.art)
                self.assertEqual([Etappe("warten")], verstanden.etappen)
                self.assertTrue(verstanden.ersetzt)  # wer „warte hier“ sagt, meint jetzt

    def test_coordinates_as_answer(self):
        """Die Antwort auf „Wo bist du?“ wird mit der Lücke aus dem Gehirn zu einem ganzen Satz."""
        verstanden = verstehe("geh zu 200 -60 0, dann komm her", "Kai", KATALOG)
        self.assertEqual(["gehen", "kommen"], [etappe.art for etappe in verstanden.etappen])
        self.assertEqual([200, -60, 0], verstanden.etappen[0].ziel)
        for satz in ("200 -60 0", "200, -60, 0", "x 200 z 0"):
            with self.subTest(satz):
                self.assertEqual("unklar", verstehe(satz, "Kai", KATALOG).art)


class Beschuetzen(unittest.TestCase):
    """B3: „beschütz mich“ heißt bei Kai bleiben und abwehren, was ihn angreift. Hört nicht von selbst auf."""

    def test_protect_me(self):
        for satz in ("beschütz mich", "Beschütze mich!", "pass auf mich auf", "bitte beschütz mich", "beschuetz mich"):
            with self.subTest(satz):
                verstanden = verstehe(satz, "Kai", KATALOG)
                self.assertEqual("auftrag", verstanden.art)
                self.assertEqual([Etappe("schuetzen", ziel="Kai")], verstanden.etappen)

    def test_protect_someone_else(self):
        verstanden = verstehe("beschütze karottenbunker", "Kai", KATALOG, ["Karottenbunker"])
        self.assertEqual([Etappe("schuetzen", ziel="Karottenbunker")], verstanden.etappen)
        self.assertEqual("unklar", verstehe("beschütze das schaf", "Kai", KATALOG).art)

    def test_protecting_never_ends(self):
        self.assertEqual("unklar", verstehe("beschütz mich und hol 5 holz", "Kai", KATALOG).art)
        self.assertEqual(["holen", "schuetzen"],
                         [e.art for e in verstehe("hol 5 holz, dann beschütz mich", "Kai", KATALOG).etappen])


class Titel(unittest.TestCase):
    """Der Auftrag heisst, wie man ihn in eine Liste schreiben wuerde, nicht wie er gesagt wurde."""

    def t(self, satz):
        return titel(verstehe(satz, "Kai", KATALOG).etappen)

    def test_short_title_from_the_stages(self):
        self.assertEqual("get 64 Wood", self.t("hol mir 64 Holz"))
        self.assertEqual("get 64 Wood", self.t("bring mir 64 Holz"))
        self.assertEqual("follow Kai", self.t("folge mir"))

    def test_tours_and_replanting_do_not_count(self):
        touren = [Etappe("holen", "log", 300), Etappe("bringen", "log", 300, "Kai"),
                  Etappe("holen", "log", 200), Etappe("bringen", "log", 200, "Kai"), Etappe("pflanzen")]
        self.assertEqual("get 500 Wood", titel(touren))

    def test_two_things_are_joined(self):
        self.assertEqual("get 10 Iron and come to Kai",
                         titel([Etappe("holen", "iron_ingot", 10), Etappe("kommen", ziel="Kai")]))
        self.assertEqual("get 10 Iron and 2 more",
                         titel([Etappe("holen", "iron_ingot", 10), Etappe("kommen", ziel="Kai"), Etappe("warten")]))

    def test_nothing_planned_yet(self):
        self.assertEqual("", titel([]))

class Englisch(unittest.TestCase):
    """English commands are understood by the same rules; greetings get an answer."""

    def test_greeting(self):
        for satz in ("hi", "hello", "hey Blockmate"):
            verstanden = verstehe(satz, "Kai", KATALOG)
            self.assertEqual("antwort", verstanden.art)
            self.assertIn("Blockmate", verstanden.antwort)

    def test_english_commands(self):
        for satz, erwartet in (
            ("get me 64 wood", [holen("log", 64), bringen("log", 64)]),
            ("collect 20 cobblestone", [holen("cobblestone", 20)]),
            ("bring me 5 bread", [holen("bread", 5), bringen("bread", 5)]),
            ("craft 4 sticks", [holen("stick", 4)]),
            ("come here", [Etappe("kommen", ziel="Kai")]),
            ("follow me", [Etappe("folgen", ziel="Kai")]),
            ("wait here", [Etappe("warten")]),
            ("protect me", [Etappe("schuetzen", ziel="Kai")]),
            ("go to 100 64 -20", [Etappe("gehen", ziel=[100, 64, -20])]),
            ("go north 100 blocks", [Etappe("gehen", ziel=[0, -100], relativ=True)]),
            ("go to height 11", [Etappe("gehen", ziel=[11])]),
            ("go to the nether", [Etappe("gehen", ziel=[], dim="NETHER")]),
        ):
            with self.subTest(satz):
                verstanden = verstehe(satz, "Kai", KATALOG)
                self.assertEqual("auftrag", verstanden.art, verstanden.antwort)
                self.assertEqual(erwartet, verstanden.etappen)

    def test_english_sequences_and_questions(self):
        verstanden = verstehe("yo bro get me 20 iron and then come here", "Kai", KATALOG)
        self.assertEqual([Etappe("holen", "iron_ingot", 20), Etappe("bringen", "iron_ingot", 20, "Kai"),
                          Etappe("kommen", ziel="Kai")], verstanden.etappen)
        for satz, art in (("what do you have?", "inventar"), ("how are you?", "befinden"),
                          ("how much wood do you have?", "wie_viel"), ("where is Kai?", "wo"),
                          ("what can you do?", "hilfe"), ("stop", "stopp"), ("thanks", "antwort"),
                          ("yes", "ja"), ("again", "nochmal")):
            with self.subTest(satz):
                self.assertEqual(art, verstehe(satz, "Kai", KATALOG, ["Kai"]).art)

    def test_english_build_chest_and_memory(self):
        bau = verstehe("build a house for 2 people out of spruce", "Kai", KATALOG)
        self.assertEqual(("bauen", "for_2", "spruce"), (bau.art, bau.was, bau.holz))
        truhe = verstehe("get me 3 iron from the chest", "Kai", KATALOG)
        self.assertEqual("truhe", truhe.art)
        self.assertEqual([Etappe("truhe", "iron_ingot", 3), bringen("iron_ingot", 3)], truhe.etappen)
        ort = verstehe("remember this as base", "Kai", KATALOG)
        self.assertEqual(("merken", "base"), (ort.art, ort.was))
