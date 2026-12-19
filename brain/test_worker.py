"""B16, B17: sofort reagieren und ehrlich berichten. Der Koerper ist hier ausgedacht."""
import tempfile
import unittest
from pathlib import Path

from worker import OHNE_ZUWACHS, STILL, Arbeiter, freie_plaetze, touren
from orderbook import Auftragsbuch
from body_client import Abgelehnt, KoerperWeg
from understand import Etappe


class Attrappe:
    """Tut nur, was der Test sagt. So laesst sich pruefen, was das Gehirn aus einer falschen Meldung macht."""

    def __init__(self):
        self.inventar, self.pos, self.spieler = {}, [0.0, 64.0, 0.0], {"Kai": [30.0, 64.0, 0.0]}
        self.im_spiel, self.weg, self.start = True, False, "a"
        self.auftrag_, self.zeilen, self.befehle, self.gesagt, self.stopps = {"status": "frei", "id": None}, [], [], [], 0
        self.essen, self.hunger, self.schlaeft = 0, 20, False
        self.getragen, self.hand, self.gestellt = {}, "", None
        self.getoetet = None
        self.zeit, self.online = 6000, ["Kai", "LabBot"]
        self.tier = None
        self.spruenge = 0
        self.truhe_inhalt = None
        self.geerntet = self.gepflanzt = None
        self.gearbeitet = None
        self.gebaut = None
        self.portal = None
        self.benutzt = None
        self.dorf = self.erkundet = None
        self.tierarbeit = None
        self.geangelt = None
        self.gehandelt = None
        self.verzaubert = None
        self.gebraut = None
        self.truhe_, self.truhe_frei, self.freigaben = [31, 64, 1], False, []
        self.ablage, self.abgelegt = None, 0

    def _da(self):
        if self.weg:
            raise KoerperWeg("weg")

    def zustand(self):
        self._da()
        return {"imSpiel": self.im_spiel, "name": "Blockmate", "auftrag": dict(self.auftrag_), "pos": list(self.pos),
                "dimension": "overworld", "leben": 20, "hunger": self.hunger, "essen": self.essen,
                "schlaeft": self.schlaeft, "getragen": self.getragen, "hand": self.hand,
                "gestellt": self.gestellt, "getoetet": self.getoetet,
                "zeit": self.zeit, "online": self.online, "tier": self.tier, "spruenge": self.spruenge,
                "truhe_inhalt": self.truhe_inhalt,
                "geerntet": self.geerntet, "gepflanzt": self.gepflanzt, "gearbeitet": self.gearbeitet,
                "gebaut": self.gebaut, "portal": self.portal, "benutzt": self.benutzt,
                "dorf": self.dorf, "erkundet": self.erkundet, "tierarbeit": self.tierarbeit,
                "geangelt": self.geangelt, "gehandelt": self.gehandelt, "verzaubert": self.verzaubert,
                "gebraut": self.gebraut,
                "inventar": dict(self.inventar), "spieler": dict(self.spieler), "kette": ["Sammelt Holz"],
                "ablage": self.ablage, "abgelegt": self.abgelegt}

    def gegenstaende(self):
        self._da()
        return {"log": ["oak_log", "spruce_log"], "dirt": ["dirt"], "torch": ["torch"], "red_dye": ["red_dye"], "milk": ["milk"], "wheat": ["wheat"], "wheat_seeds": ["wheat_seeds"]}

    def ereignisse(self, seit):
        self._da()
        return {"start": self.start, "naechstes": len(self.zeilen),
                "ereignisse": [z for z in self.zeilen if z["nr"] >= seit]}

    def auftrag(self, nummer, befehl):
        self._da()
        self.befehle.append(befehl)
        self.auftrag_ = {"id": nummer, "befehl": befehl, "status": "laeuft", "grund": None}

    def stopp(self):
        self._da()
        self.stopps += 1
        if self.auftrag_["status"] == "laeuft":
            self.auftrag_["status"] = "gestoppt"

    def chat(self, text, an=None):
        self._da()
        self.gesagt.append((an, text))

    def plan(self, name, holz=""):
        self._da()
        return {"titel": "House for 2 people", "holz": holz or "spruce", "breite": 7, "hoehe": 5, "laenge": 9,
                "material": {"spruce_planks": 90, "cobblestone": 35, "torch": 2}}

    def truhe(self, x, y, z):
        self._da()
        if self.truhe_ is None:
            raise Abgelehnt("Keine Truhe in der Nähe")
        return {"pos": list(self.truhe_), "frei": self.truhe_frei}

    def freigeben(self, pos, frei=True):
        self._da()
        self.freigaben.append((list(pos), frei))
        self.truhe_frei = frei

    def sagt(self, von, text, fluestern=True):
        self.zeilen.append({"nr": len(self.zeilen), "von": von, "text": text, "fluestern": fluestern})


class Fall(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.TemporaryDirectory()
        self.addCleanup(self.ordner.cleanup)
        self.k, self.zeit, self.planer = Attrappe(), 0.0, None
        self.neu()

    def neu(self, planer=None, sucher=None):
        """Wie ein Neustart des Gehirns: gleiche Datei, gleicher Koerper."""
        self.buch = Auftragsbuch(Path(self.ordner.name) / "buch.json")
        self.a = Arbeiter(self.k, self.buch, ["Kai"], planer=planer, uhr=lambda: self.zeit, sucher=sucher)
        self.a.schritt()

    def sagt(self, text, von="Kai", fluestern=True):
        self.k.sagt(von, text, fluestern)
        self.a.schritt()

    def weiter(self, sekunden=1, **werte):
        for name, wert in werte.items():
            setattr(self.k, name, wert)
        self.zeit += sekunden
        self.a.schritt()

    @property
    def letzter(self):
        return self.buch.liste()[-1]


class Beweis(Fall):
    """B17.1: ohne Beweis kein Haken."""

    def test_growth_counts_not_stock(self):
        self.k.inventar = {"oak_log": 10}
        self.sagt("hol 5 Holz")
        self.weiter()
        self.assertEqual(["get log 15"], self.k.befehle)
        self.assertEqual("laeuft", self.letzter["status"])
        self.weiter(inventar={"oak_log": 12, "spruce_log": 3})
        self.assertEqual("fertig", self.letzter["status"])
        self.assertIn("Completed", self.k.gesagt[-1][1])

    def test_a_claim_is_no_proof(self):
        self.sagt("hol 5 Holz")
        self.weiter()
        self.k.auftrag_["status"] = "fertig"
        self.weiter()
        self.assertNotEqual("fertig", self.letzter["status"])
        self.assertEqual(2, len(self.k.befehle))

    def test_delivery_is_measured_too(self):
        self.sagt("hol mir 5 Holz")
        self.weiter()
        self.weiter(inventar={"oak_log": 5})
        self.weiter()
        self.assertEqual("give Kai log 5", self.k.befehle[-1])
        self.k.auftrag_["status"] = "fertig"
        self.weiter()
        self.assertEqual("laeuft", self.letzter["status"])
        self.weiter(inventar={})
        self.assertEqual("fertig", self.letzter["status"])

    def test_death_on_the_way_does_not_tick_the_box(self):
        self.sagt("hol 5 Holz")
        self.weiter()
        self.weiter(inventar={"oak_log": 4})
        self.weiter(inventar={})
        self.weiter(inventar={"oak_log": 1})
        self.assertEqual("laeuft", self.letzter["status"])

    def test_body_error_is_reported_with_its_reason(self):
        self.sagt("hol 5 Holz")
        self.weiter()
        self.k.auftrag_.update(status="fehler", grund="kaputt")
        self.weiter()
        self.assertEqual("gescheitert", self.letzter["status"])
        self.assertIn("kaputt", self.letzter["grund"])
        self.assertIn("kaputt", self.k.gesagt[-1][1])


class Stillstand(Fall):
    """B17.3: nach 3 Runden ohne messbare Aenderung abbrechen."""

    def test_three_rounds_without_change(self):
        self.sagt("hol 5 Holz")
        self.weiter()
        for _ in range(3):
            self.assertEqual("laeuft", self.letzter["status"])
            self.weiter(STILL + 1)
            self.weiter()
        self.assertEqual("gescheitert", self.letzter["status"])
        self.assertEqual(3, len(self.k.befehle))
        self.assertIn("3", self.letzter["grund"])

    def test_claiming_done_three_times(self):
        self.sagt("hol 5 Holz")
        self.weiter()
        for _ in range(3):
            self.k.auftrag_["status"] = "fertig"
            self.weiter()
            self.weiter()
        self.assertEqual("gescheitert", self.letzter["status"])

    def test_moving_is_a_change(self):
        self.sagt("hol 5 Holz")
        self.weiter()
        for i in range(5):  # zusammen unter OHNE_ZUWACHS
            self.weiter(STILL - 5, pos=[i * 10.0, 64.0, 0.0])
        self.assertEqual(1, len(self.k.befehle))

    def test_walking_around_forever_is_none(self):
        self.sagt("hol 5 Holz")
        self.weiter()
        for i in range(3 * OHNE_ZUWACHS // 60 + 9):
            self.weiter(60, pos=[i * 10.0, 64.0, 0.0])
        self.assertEqual("gescheitert", self.letzter["status"])

    def test_waiting_outside_the_game_does_not_count(self):
        self.sagt("hol 5 Holz")
        self.weiter()
        self.weiter(im_spiel=False)
        self.weiter(STILL * 9)
        self.weiter(im_spiel=True)
        self.assertEqual("laeuft", self.letzter["status"])
        self.assertEqual(1, len(self.k.befehle))


class Stopp(Fall):
    """B16.1: Stopp geht immer vor."""

    def test_stop_ends_everything(self):
        self.sagt("hol 5 Holz")
        self.sagt("hol 7 Erde")
        self.sagt("stopp")
        self.assertEqual({"abgebrochen"}, {a["status"] for a in self.buch.liste()})
        self.assertGreaterEqual(self.k.stopps, 1)
        befehle = len(self.k.befehle)
        self.weiter(100)
        self.assertEqual(befehle, len(self.k.befehle))

    def test_stop_in_the_same_moment_as_orders(self):
        self.k.sagt("Kai", "hol 5 Holz")
        self.k.sagt("Kai", "stopp")
        self.k.sagt("Kai", "hol 7 Erde")
        self.a.schritt()
        self.weiter()
        self.assertEqual(["abgebrochen", "laeuft"], [a["status"] for a in self.buch.liste()])
        self.assertEqual(["get dirt 7"], self.k.befehle)

    def test_answer_of_the_model_after_stop_is_dropped(self):
        wartend = []
        self.neu(planer=lambda satz, katalog, zustand, fertig: wartend.append(fertig))
        self.sagt("mach was Schönes mit Holz")
        self.assertEqual("plant", self.letzter["status"])
        self.sagt("stopp")
        wartend[0]([Etappe("holen", was="log", anzahl=3)], None)
        self.weiter()
        self.assertEqual("abgebrochen", self.letzter["status"])
        self.assertEqual([], self.k.befehle)

    def test_stop_also_works_when_nothing_is_open(self):
        self.sagt("stopp")
        self.assertEqual(1, self.k.stopps)


class Wer(Fall):
    def test_strangers_cannot_command(self):
        self.sagt("hol 5 Holz", von="Fremder")
        self.sagt("hol 5 Holz")
        self.sagt("stopp", von="Fremder")
        self.assertEqual(1, len(self.buch.liste()))
        self.assertNotEqual("abgebrochen", self.letzter["status"])
        self.assertEqual(1, sum("approved players" in text for _, text in self.k.gesagt))

    def test_a_chef_needs_no_name_in_open_chat(self):
        self.sagt("hol 5 Holz", fluestern=False)
        self.assertEqual(1, len(self.buch.liste()))
        self.sagt("Blockmate, stopp", fluestern=False)
        self.assertEqual("abgebrochen", self.letzter["status"])

    def test_the_name_in_front_is_fine_everywhere(self):
        """Gefluestert oder in der Oberflaeche: "Blockmate, hol 5 Holz" ist derselbe Auftrag."""
        self.sagt("Blockmate, hol 5 Holz")
        self.assertEqual(1, len(self.buch.liste()))
        self.a.hoere("@Blockmate: was machst du?")
        self.assertIn("5 Wood", self.a.protokoll[-1]["text"])

    def test_others_need_the_name_in_open_chat(self):
        self.sagt("hol 5 Holz", von="Fremder", fluestern=False)
        self.assertEqual([], self.k.gesagt)
        self.sagt("Blockmate, hol 5 Holz", von="Fremder", fluestern=False)
        self.assertEqual([], self.buch.liste())
        self.assertEqual(1, sum("approved players" in text for _, text in self.k.gesagt))

    def test_old_chat_is_not_executed_after_a_restart(self):
        self.sagt("hol 5 Holz")
        self.sagt("stopp")
        self.neu()
        self.weiter()
        self.assertEqual(1, len(self.buch.liste()))

    def test_chat_goes_on_when_minecraft_restarts(self):
        for _ in range(5):
            self.sagt("was machst du?")
        self.k.start, self.k.zeilen = "b", []
        self.weiter()
        self.sagt("hol 5 Holz")
        self.assertEqual(1, len(self.buch.liste()))


class Reden(Fall):
    def test_question_then_number(self):
        self.sagt("hol Holz")
        self.assertIn("How many", self.k.gesagt[-1][1])
        self.sagt("12")
        self.weiter()
        self.assertEqual(["get log 12"], self.k.befehle)

    def test_milk_order(self):
        self.sagt("milk the cow")
        self.weiter()
        self.assertEqual(["get milk 1"], self.k.befehle)

    def test_red_dye_order(self):
        self.sagt("hol mir 1 rote farbe")
        self.weiter()
        self.assertEqual(["get red_dye 1"], self.k.befehle)

    def test_chop_tree_starts_without_question(self):
        self.sagt("chop down a tree")
        self.weiter()
        self.assertEqual(["get log 8"], self.k.befehle)
        self.assertEqual(1, len(self.buch.liste()))

    def test_number_without_question_is_no_order(self):
        self.sagt("12")
        self.assertEqual([], self.buch.liste())

    def test_the_order_gets_a_short_title(self):
        self.sagt("hol mir bitte 64 Holz")
        self.assertEqual("get 64 Wood", self.buch.liste()[-1]["titel"])

    def test_status_names_the_order(self):
        self.sagt("hol 5 Holz")
        self.weiter()
        self.sagt("was machst du?")
        self.assertIn("5 Wood", self.k.gesagt[-1][1])

    def test_the_browser_gets_the_whole_answer(self):
        """Im Chat ist nach 200 Zeichen Schluss, die Oberflaeche zeigt alles."""
        self.sagt("flibber flabber quatsch")
        chat, protokoll = self.k.gesagt[-1][1], self.a.protokoll[-1]["text"]
        self.assertTrue(chat.endswith("...") and len(chat) <= 200)
        self.assertGreater(len(protokoll), 200)
        self.assertFalse(protokoll.endswith("..."))

    def test_replies_are_public_never_whispered(self):
        self.sagt("hol 5 Holz")
        self.assertTrue(self.k.gesagt)
        self.assertTrue(all(an is None for an, _ in self.k.gesagt))

    def test_answers_are_allowed_in_chat(self):
        self.sagt("@get " + "x" * 300)
        self.assertTrue(self.k.gesagt)
        for _, text in self.k.gesagt:
            self.assertLessEqual(len(text), 200)
            self.assertNotIn(text[0], "@/#")


class Essen(Fall):
    """U8.3: "eat something" ist eine Antwort auf seinen Hunger, kein Auftrag, der Essen wirft."""

    def test_hungry_reports_the_value(self):
        self.k.hunger = 6
        self.sagt("eat something")
        self.assertEqual([], self.buch.liste())
        self.assertEqual([], self.k.befehle)
        self.assertIn("hungry", self.k.gesagt[-1][1])
        self.assertIn("6", self.k.gesagt[-1][1])

    def test_full_says_full(self):
        self.k.hunger = 20
        self.sagt("iss was")
        self.assertEqual([], self.buch.liste())
        self.assertEqual([], self.k.befehle)
        self.assertIn("full", self.k.gesagt[-1][1])


class Schlafen(Fall):
    """U9.3: Schlafen ist erst fertig, wenn der Koerper im Bett liegt und das meldet."""

    def test_sleep_only_done_when_sleeping(self):
        self.sagt("geh schlafen")
        self.weiter()
        self.assertEqual(["sleep"], self.k.befehle)
        self.assertEqual("laeuft", self.letzter["status"])
        self.k.auftrag_["status"] = "fertig"
        self.weiter()
        self.assertEqual("laeuft", self.letzter["status"], "ohne gemessenes Schlafen kein Haken")
        self.weiter(schlaeft=True)
        self.assertEqual("fertig", self.letzter["status"])
        self.assertIn("Completed", self.k.gesagt[-1][1])


class Ausruesten(Fall):
    """U12.5: Rüstung an, Schwert in der Hand, Helm aus - immer am gemessenen Zustand."""

    def test_wear_armor_needs_worn_and_body_done(self):
        self.sagt("put on your armor")
        self.weiter()
        self.assertEqual(["wear"], self.k.befehle)
        self.k.auftrag_["status"] = "fertig"
        self.weiter()
        self.assertEqual("laeuft", self.letzter["status"], "ohne getragene Rüstung kein Haken")
        self.k.auftrag_["status"] = "fertig"
        self.weiter(getragen={"chestplate": "iron_chestplate"})
        self.assertEqual("fertig", self.letzter["status"])

    def test_hold_needs_it_in_hand(self):
        self.k.inventar = {"iron_sword": 1}
        self.sagt("hold your sword")
        self.weiter()
        self.assertEqual(["hold iron_sword"], self.k.befehle)
        self.weiter(hand="iron_sword")
        self.assertEqual("fertig", self.letzter["status"])

    def test_take_off_needs_slot_empty_and_says_so(self):
        self.k.getragen = {"helmet": "iron_helmet"}
        self.sagt("take off your helmet")
        self.weiter()
        self.assertEqual(["takeoff helmet"], self.k.befehle)
        self.k.auftrag_["status"] = "fertig"
        self.weiter()
        self.assertEqual("laeuft", self.letzter["status"])
        self.k.auftrag_["status"] = "fertig"
        self.weiter(getragen={})
        self.assertEqual("fertig", self.letzter["status"])
        self.assertIn("Took off", self.k.gesagt[-1][1])


class Platzieren(Fall):
    """B19.3: Platzieren ist fertig, wenn der Körper fertig meldet und der Block dort steht."""

    def test_plant_sapling_uses_place(self):
        self.k.inventar = {"oak_sapling": 1}
        self.sagt("plant a tree")
        self.weiter()
        self.assertEqual(["place oak_sapling"], self.k.befehle)

    def test_place_needs_measured_block(self):
        self.k.inventar = {"torch": 1}
        self.sagt("place a torch here")
        self.weiter()
        self.assertEqual(["place torch"], self.k.befehle)
        self.k.auftrag_["status"] = "fertig"
        self.weiter()
        self.assertEqual("laeuft", self.letzter["status"], "ohne gemessenen Block kein Haken")
        self.k.auftrag_["status"] = "fertig"
        self.weiter(gestellt={"pos": [1, 64, 0], "block": "torch"})
        self.assertEqual("fertig", self.letzter["status"])


class Toeten(Fall):
    """U3.3: Kills zaehlen nur mit gemeldeter Zahl toter Tiere."""

    def test_kill_needs_dead_count(self):
        self.k.inventar = {"iron_sword": 1}
        self.sagt("kill 2 cows")
        self.weiter()
        self.assertEqual(["kill cow 2"], self.k.befehle)
        self.k.auftrag_["status"] = "fertig"
        self.weiter()
        self.assertEqual("laeuft", self.letzter["status"], "ohne gemessene Kills kein Haken")
        self.k.auftrag_["status"] = "fertig"
        self.weiter(getoetet={"mob": "cow", "count": 2})
        self.assertEqual("fertig", self.letzter["status"])
        self.assertIn("Completed", self.k.gesagt[-1][1])


class FragenZeitOnline(Fall):
    """B21.3: Tag/Nacht und Online-Liste kommen aus dem gemessenen Zustand."""

    def test_night_and_day(self):
        self.k.zeit = 18000
        self.sagt("is it day or night?")
        self.assertIn("It is night", self.k.gesagt[-1][1])
        self.k.zeit = 6000
        self.sagt("ist es tag oder nacht?")
        self.assertIn("It is day", self.k.gesagt[-1][1])
        self.assertEqual([], self.k.befehle)

    def test_who_is_online(self):
        self.sagt("wer ist online?")
        self.assertIn("Kai", self.k.gesagt[-1][1])
        self.assertIn("LabBot", self.k.gesagt[-1][1])
        self.assertEqual([], self.k.befehle)


class ZumTier(Fall):
    """B2.3: Zum Tier gehen ist erst fertig, wenn er wirklich dort angekommen ist."""

    def test_go_to_cow_needs_arrival(self):
        self.sagt("go to the cow")
        self.weiter()
        self.assertEqual(["gotomob cow"], self.k.befehle)
        self.k.auftrag_["status"] = "fertig"
        self.weiter()
        self.assertEqual("laeuft", self.letzter["status"], "ohne gemessene Ankunft kein Haken")
        self.k.auftrag_["status"] = "fertig"
        self.weiter(pos=[-10.0, 64.0, 10.0], tier={"mob": "cow", "pos": [-10, 64, 10]})
        self.assertEqual("fertig", self.letzter["status"])


class Springen(Fall):
    """B2.4: Springen zaehlt erst mit einem gemessenen Sprung im Koerperzustand."""

    def test_jump_needs_measured_jump(self):
        self.sagt("jump")
        self.weiter()
        self.assertEqual(["jump"], self.k.befehle)
        self.k.auftrag_["status"] = "fertig"
        self.weiter()
        self.assertEqual("laeuft", self.letzter["status"], "ohne gemessenen Sprung kein Haken")
        self.k.auftrag_["status"] = "fertig"
        self.weiter(spruenge=1)
        self.assertEqual("fertig", self.letzter["status"])


class TruheLesen(Fall):
    """B9/B8: Truhe ansehen und sortieren, mit Messung am Koerperzustand."""

    def test_look_in_chest(self):
        self.sagt("what is in the chest?")
        self.weiter()
        self.assertEqual(["lookchest 31 64 1"], self.k.befehle)
        self.k.auftrag_["status"] = "fertig"
        self.weiter()
        self.assertEqual("laeuft", self.letzter["status"])
        self.k.auftrag_["status"] = "fertig"
        self.weiter(truhe_inhalt={"pos": [31, 64, 1], "art": "look", "items": {"iron_ingot": 5}})
        self.assertEqual("fertig", self.letzter["status"])
        self.assertIn("iron_ingot", self.k.gesagt[-1][1])

    def test_sort_chest(self):
        self.sagt("sort the chest")
        self.weiter()
        self.assertEqual(["sortchest 31 64 1"], self.k.befehle)
        self.k.auftrag_["status"] = "fertig"
        self.weiter(truhe_inhalt={"pos": [31, 64, 1], "art": "sort", "items": {"dirt": 10}})
        self.assertEqual("fertig", self.letzter["status"])
        self.assertIn("Sorted", self.k.gesagt[-1][1])


class Feld(Fall):
    """B6.3: Ernten und Saeen zaehlen nur mit gemessener Arbeit im Feld."""

    def test_harvest_needs_measured_crops(self):
        self.sagt("harvest the wheat")
        self.weiter()
        self.assertEqual(["harvest"], self.k.befehle)
        self.k.auftrag_["status"] = "fertig"
        self.weiter(geerntet={"item": "wheat", "count": 3})
        self.assertEqual("fertig", self.letzter["status"])

    def test_plant_needs_measured_seed(self):
        self.k.inventar = {"wheat_seeds": 3}
        self.sagt("plant the seeds")
        self.weiter()
        self.assertEqual(["plantseeds wheat_seeds"], self.k.befehle)
        self.k.auftrag_["status"] = "fertig"
        self.weiter(gepflanzt={"item": "wheat_seeds", "count": 3})
        self.assertEqual("fertig", self.letzter["status"])


class Graben(Fall):
    """B19.4: Graben, Wegraeumen und Fuellen brauchen messbare Arbeit."""

    def test_dig_hole_needs_cleared_cells(self):
        self.sagt("dig a 3x3 hole here")
        self.weiter()
        self.assertEqual(1, len(self.k.befehle))
        self.assertTrue(self.k.befehle[0].startswith("digarea "))
        self.k.auftrag_["status"] = "fertig"
        self.weiter(gearbeitet={"kind": "dig", "item": "", "count": 9})
        self.assertEqual("fertig", self.letzter["status"])

    def test_fill_hole_needs_placed_block(self):
        self.k.inventar = {"dirt": 8}
        self.sagt("fill the hole")
        self.weiter()
        self.assertEqual(["fillhole dirt"], self.k.befehle)
        self.k.auftrag_["status"] = "fertig"
        self.weiter(gearbeitet={"kind": "fill", "item": "dirt", "count": 1})
        self.assertEqual("fertig", self.letzter["status"])


class BauenForm(Fall):
    """B12.3: Mauer und Bruecke zaehlen nur mit gemessenen Bloecken."""

    def test_wall(self):
        self.k.inventar = {"cobblestone": 10}
        self.sagt("build a wall 5 long and 2 high")
        self.weiter()
        self.assertTrue(self.k.befehle[0].startswith("buildwall 5 2 cobblestone "))
        self.k.auftrag_["status"] = "fertig"
        self.weiter(gebaut={"art": "wall", "item": "cobblestone", "count": 10})
        self.assertEqual("fertig", self.letzter["status"])

    def test_bridge(self):
        self.k.inventar = {"oak_planks": 32}
        self.sagt("build a bridge over the water")
        self.weiter()
        self.assertTrue(self.k.befehle[0].startswith("buildbridge oak_planks "))
        self.k.auftrag_["status"] = "fertig"
        self.weiter(gebaut={"art": "bridge", "item": "oak_planks", "count": 4})
        self.assertEqual("fertig", self.letzter["status"])


class Portal(Fall):
    """B10.3: Portal ist erst fertig, wenn der Koerper es wirklich gebaut hat."""

    def test_build_portal_needs_measured_portal(self):
        self.sagt("build a nether portal")
        self.weiter()
        self.assertTrue(self.k.befehle[0].startswith("buildportal "))
        self.k.auftrag_["status"] = "fertig"
        self.weiter()
        self.assertEqual("laeuft", self.letzter["status"])
        self.k.auftrag_["status"] = "fertig"
        self.weiter(portal={"pos": [1, 64, 1]})
        self.assertEqual("fertig", self.letzter["status"])


class Benutzen(Fall):
    """B19.5: Tür und Hebel zaehlen erst, wenn der Koerper sie wirklich benutzt hat."""

    def test_open_door(self):
        self.sagt("open the door")
        self.weiter()
        self.assertEqual(["usedoor"], self.k.befehle)
        self.k.auftrag_["status"] = "fertig"
        self.weiter(benutzt={"art": "door", "pos": [5, 64, 5]})
        self.assertEqual("fertig", self.letzter["status"])

    def test_pull_lever(self):
        self.sagt("leg den hebel um")
        self.weiter()
        self.assertEqual(["uselever"], self.k.befehle)
        self.k.auftrag_["status"] = "fertig"
        self.weiter(benutzt={"art": "door", "pos": [5, 64, 5]})
        self.assertEqual("laeuft", self.letzter["status"])
        self.k.auftrag_["status"] = "fertig"
        self.weiter(benutzt={"art": "lever", "pos": [5, 64, 5]})
        self.assertEqual("fertig", self.letzter["status"])


class Entdecken(Fall):
    """B2.5: Dorf finden und Gegend erkunden brauchen gemessene Wege."""

    def test_find_village(self):
        self.sagt("find a village")
        self.weiter()
        self.assertEqual(["findvillage"], self.k.befehle)
        self.k.auftrag_["status"] = "fertig"
        self.weiter()
        self.assertEqual("laeuft", self.letzter["status"])
        self.k.auftrag_["status"] = "fertig"
        self.weiter(dorf={"pos": [16, 64, 10]}, pos=[16.0, 64.0, 10.0])
        self.assertEqual("fertig", self.letzter["status"])
        self.assertIn("Found a village at 16 64 10", self.k.gesagt[-1][1])

    def test_explore_area_needs_distance(self):
        self.sagt("explore the area")
        self.weiter()
        self.assertEqual(["explore"], self.k.befehle)
        self.k.auftrag_["status"] = "fertig"
        self.weiter(erkundet={"pos": [5, 64, 0], "strecke": 5})
        self.assertEqual("laeuft", self.letzter["status"])
        self.k.auftrag_["status"] = "fertig"
        self.weiter(erkundet={"pos": [25, 64, 0], "strecke": 25}, pos=[25.0, 64.0, 0.0])
        self.assertEqual("fertig", self.letzter["status"])
        self.assertIn("Explored", self.k.gesagt[-1][1])


class Tierpflege(Fall):
    """B7.4: Zuechten, Fuettern und Zaehmen nur mit gemessener Tierarbeit."""

    def test_breed_cows(self):
        self.sagt("breed the cows")
        self.weiter()
        self.assertEqual(["breed cow"], self.k.befehle)
        self.k.auftrag_["status"] = "fertig"
        self.weiter(tierarbeit={"art": "tame", "mob": "cow", "count": 1, "pos": [4, 64, 6]})
        self.assertEqual("laeuft", self.letzter["status"])
        self.k.auftrag_["status"] = "fertig"
        self.weiter(tierarbeit={"art": "breed", "mob": "cow", "count": 1, "pos": [4, 64, 6]})
        self.assertEqual("fertig", self.letzter["status"])

    def test_feed_chickens(self):
        self.sagt("fütter die hühner")
        self.weiter()
        self.assertEqual(["feed chicken"], self.k.befehle)
        self.k.auftrag_["status"] = "fertig"
        self.weiter(tierarbeit={"art": "feed", "mob": "chicken", "count": 2, "pos": [4, 64, 6]})
        self.assertEqual("fertig", self.letzter["status"])

    def test_tame_wolf(self):
        self.sagt("tame the wolf")
        self.weiter()
        self.assertEqual(["tame wolf"], self.k.befehle)
        self.k.auftrag_["status"] = "fertig"
        self.weiter(tierarbeit={"art": "tame", "mob": "wolf", "count": 1, "pos": [4, 64, 6]})
        self.assertEqual("fertig", self.letzter["status"])
        self.assertIn("Tamed", self.k.gesagt[-1][1])


class Angeln(Fall):
    """M3.3: Angeln zaehlt nur mit gefangenem Fisch aus dem Koerper."""

    def test_go_fishing_needs_cod(self):
        self.sagt("go fishing")
        self.weiter()
        self.assertEqual(["fish"], self.k.befehle)
        self.k.auftrag_["status"] = "fertig"
        self.weiter(geangelt={"item": "salmon", "count": 1, "pos": [3, 64, 4]})
        self.assertEqual("laeuft", self.letzter["status"])
        self.k.auftrag_["status"] = "fertig"
        self.weiter(geangelt={"item": "cod", "count": 1, "pos": [3, 64, 4]}, inventar={"cod": 1})
        self.assertEqual("fertig", self.letzter["status"])


class Licht(Fall):
    """B14.2: Licht machen heisst light <radius>, fertig erst wenn der Koerper den Auftrag fertig meldet."""

    def test_light_up_the_area(self):
        self.sagt("light up this area")
        self.weiter()
        self.assertEqual(["light 16"], self.k.befehle)
        self.assertEqual("laeuft", self.letzter["status"])
        self.k.auftrag_["status"] = "fertig"
        self.weiter()
        self.assertEqual("fertig", self.letzter["status"])


class Handeln(Fall):
    """M5.4: Handel zaehlt erst, wenn der Koerper wirklich getauscht hat."""

    def test_trade_needs_measured_trade(self):
        self.sagt("trade with the villager")
        self.weiter()
        self.assertEqual(["trade"], self.k.befehle)
        self.k.auftrag_["status"] = "fertig"
        self.weiter()
        self.assertEqual("laeuft", self.letzter["status"])
        self.k.auftrag_["status"] = "fertig"
        self.weiter(gehandelt={"item": "emerald", "count": 1, "pos": [5, 64, 5]}, inventar={"emerald": 1})
        self.assertEqual("fertig", self.letzter["status"])


class Verzaubern(Fall):
    """M6.4: Verzaubern zaehlt erst, wenn der Koerper den verzauberten Gegenstand gemessen hat."""

    def test_enchant_sword_needs_measured_item(self):
        self.k.inventar = {"iron_sword": 1}
        self.sagt("enchant my sword")
        self.weiter()
        self.assertEqual(["enchant iron_sword"], self.k.befehle)
        self.k.auftrag_["status"] = "fertig"
        self.weiter()
        self.assertEqual("laeuft", self.letzter["status"])
        self.k.auftrag_["status"] = "fertig"
        self.weiter(verzaubert={"item": "iron_sword", "count": 1, "pos": [5, 64, 5]})
        self.assertEqual("fertig", self.letzter["status"])
        self.assertIn("Enchanted", self.k.gesagt[-1][1])


class Brauen(Fall):
    """M8.4: Brauen zaehlt erst, wenn der Koerper den Trank gemessen hat."""

    def test_brew_needs_measured_potion(self):
        self.sagt("brew a healing potion")
        self.weiter()
        self.assertEqual(["brew healing_potion"], self.k.befehle)
        self.k.auftrag_["status"] = "fertig"
        self.weiter()
        self.assertEqual("laeuft", self.letzter["status"])
        self.k.auftrag_["status"] = "fertig"
        self.weiter(gebraut={"item": "healing_potion", "count": 3, "pos": [5, 64, 5]})
        self.assertEqual("fertig", self.letzter["status"])


class Wege(Fall):
    def test_come_here(self):
        self.sagt("komm her")
        self.weiter()
        self.assertEqual(["goto 30 64 0"], self.k.befehle)
        self.weiter(pos=[28.0, 64.0, 1.0])
        self.assertEqual("fertig", self.letzter["status"])

    def test_come_here_while_the_player_walks_on(self):
        self.sagt("komm her")
        self.weiter()
        for i in range(1, 6):
            self.k.auftrag_["status"] = "fertig"
            self.weiter(pos=[i * 30.0, 64.0, 0.0], spieler={"Kai": [i * 30.0 + 30, 64.0, 0.0]})
        self.assertEqual("laeuft", self.letzter["status"])
        self.assertEqual("goto 180 64 0", self.k.befehle[-1])

    def test_come_here_without_seeing_the_player(self):
        self.k.spieler = {}
        self.sagt("komm her")
        self.weiter()
        self.assertEqual("gescheitert", self.letzter["status"])
        self.assertIn("cannot see", self.letzter["grund"])

    def test_go_to_another_player_by_name(self):
        self.k.spieler = {"Kai": [30.0, 64.0, 0.0], "Karottenbunker": [90.0, 70.0, 5.0]}
        self.sagt("geh zu karottenbunker")
        self.weiter()
        self.assertEqual(["goto 90 70 5"], self.k.befehle)

    def test_go_to_a_player_he_does_not_see(self):
        self.a.chefs.append("Karottenbunker")
        self.sagt("geh zu karottenbunker")
        self.weiter()
        self.assertEqual("gescheitert", self.letzter["status"])
        self.assertIn("Karottenbunker", self.letzter["grund"])

    def test_following_ends_with_the_next_order(self):
        self.sagt("folge mir")
        self.weiter(STILL * 5)
        self.assertEqual("laeuft", self.letzter["status"])
        self.sagt("hol 5 Holz")
        self.weiter()
        self.weiter()
        self.assertEqual(["follow Kai", "get log 5"], self.k.befehle)

    def test_go_to_place_without_height(self):
        self.sagt("geh zu 100 -20")
        self.weiter()
        self.assertEqual(["goto 100 -20"], self.k.befehle)
        self.weiter(pos=[99.0, 80.0, -20.0])
        self.assertEqual("fertig", self.letzter["status"])


class Orte(Fall):
    """B18.1: speichern, laden, Veraltetes ersetzen."""

    def test_saved_loaded_and_replaced(self):
        self.sagt("merk dir das als Zuhause")
        self.k.spieler = {"Kai": [-5.0, 70.0, 9.0]}
        self.sagt("merk dir das als Zuhause")
        self.neu()
        self.assertEqual({"zuhause": [-5, 70, 9, "OVERWORLD"]}, self.buch.orte_fuer("Kai"))
        self.sagt("geh nach Hause")
        self.weiter()
        self.assertEqual(["goto -5 70 9 OVERWORLD"], self.k.befehle)

    def test_everyone_has_their_own_home(self):
        self.a.chefs.append("Mia")
        self.k.spieler["Mia"] = [7.0, 64.0, 7.0]
        self.sagt("das hier ist mein zuhause")
        self.sagt("das hier ist mein zuhause", von="Mia")
        self.sagt("geh nach hause")
        self.weiter()
        self.assertEqual(["goto 30 64 0 OVERWORLD"], self.k.befehle)

    def test_home_belongs_to_one_server(self):
        self.buch.server = "a.example"
        self.sagt("merk dir das als Zuhause")
        self.sagt("geh nach Hause")
        self.weiter()
        self.buch.server = "b.example"
        self.assertEqual({}, self.buch.orte_fuer("Kai"))
        self.sagt("nochmal")  # auch nicht auf dem Umweg ueber den letzten Auftrag
        self.assertIn("What exactly", self.k.gesagt[-1][1])
        self.buch.server = "a.example"
        self.assertIn("zuhause", self.buch.orte_fuer("Kai"))

    def test_a_changed_order_survives_a_lost_body(self):
        self.sagt("hol 5 Holz")
        self.weiter()
        self.k.weg = True
        self.a.hoere("lieber 8")
        self.assertEqual(8, self.letzter["etappen"][0]["anzahl"])

    def test_an_old_book_has_no_places(self):
        (Path(self.ordner.name) / "buch.json").write_text('{"auftraege": []}')
        self.neu()
        self.assertEqual({}, self.buch.orte_fuer("Kai"))


class Tod(Fall):
    def unterwegs(self):
        self.sagt("hol mir 5 Holz")
        self.weiter()
        self.weiter(inventar={"oak_log": 5})
        self.weiter()

    def test_lost_is_not_delivered(self):
        self.unterwegs()
        self.weiter(inventar={}, pos=[500.0, 64.0, 0.0])
        self.assertEqual("laeuft", self.letzter["status"])
        self.weiter()
        self.assertEqual("get log 5", self.k.befehle[-1])
        self.weiter(inventar={"oak_log": 5})
        self.weiter()
        self.weiter(inventar={}, pos=[0.0, 64.0, 0.0])
        self.assertEqual("gescheitert", self.letzter["status"])

    def test_a_slow_look_is_no_death(self):
        self.unterwegs()
        self.weiter(8, inventar={}, pos=[45.0, 64.0, 0.0])  # 8 Sekunden ohne Antwort, er ist nur gelaufen
        self.assertEqual("fertig", self.letzter["status"])


class Neustart(Fall):
    def test_order_goes_on_with_the_old_target(self):
        self.k.inventar = {"oak_log": 10}
        self.sagt("hol 5 Holz")
        self.weiter(inventar={"oak_log": 13})
        self.neu()
        self.weiter()
        self.assertEqual("laeuft", self.letzter["status"])
        self.assertEqual({"get log 15"}, set(self.k.befehle))
        self.weiter(inventar={"oak_log": 15})
        self.assertEqual("fertig", self.letzter["status"])

    def test_body_away(self):
        self.sagt("hol 5 Holz")
        self.weiter()
        self.weiter(weg=True)
        self.weiter(STILL * 9)
        self.assertFalse(self.a.stand()["koerper"])
        self.weiter(weg=False, auftrag_={"status": "frei", "id": None})
        self.weiter()
        self.assertEqual("laeuft", self.letzter["status"])
        self.assertEqual(2, len(self.k.befehle))

    def test_broken_file_is_kept_aside(self):
        pfad = Path(self.ordner.name) / "buch.json"
        pfad.write_text("{kaputt")
        self.assertEqual([], Auftragsbuch(pfad).liste())
        self.assertTrue(pfad.with_suffix(".kaputt").exists())


class Planen(Fall):
    def test_model_plans_what_the_rules_do_not_know(self):
        self.neu(planer=lambda satz, katalog, zustand, fertig: fertig([Etappe("holen", was="log", anzahl=3)], None))
        self.sagt("ich brauche Material für einen Zaun")
        self.weiter()
        self.assertEqual(["get log 3"], self.k.befehle)

    def test_model_answer_only_is_a_chat_reply_not_a_failed_order(self):
        self.neu(planer=lambda satz, katalog, zustand, fertig: fertig([], "Why did the creeper cross the road?"))
        self.sagt("tell me a joke")
        self.weiter()
        self.assertEqual([], self.buch.liste())
        self.assertIn("Why did the creeper", self.k.gesagt[-1][1])
        self.assertNotIn("Failed", self.k.gesagt[-1][1])


class Draussen(Fall):
    def test_no_orders_while_he_is_on_no_server(self):
        self.k.weg = True
        self.a.schritt()
        self.a.hoere("hol 5 Holz")
        self.assertIsNone(self.buch.aktuell())
        self.assertIn("Join", self.a.stand()["protokoll"][-1]["text"])

    def test_leaving_ends_open_orders(self):
        self.sagt("hol 5 Holz")
        self.a.verlassen()
        self.assertIsNone(self.buch.aktuell())
        self.assertEqual("abgebrochen", self.buch.liste()[-1]["status"])


if __name__ == "__main__":
    unittest.main()


class Bauen(Fall):
    """B12: erst den Plan zeigen, gebaut wird nur nach dem Ja."""

    def plan_zeigen(self):
        self.sagt("baue ein haus für 2 personen")
        self.weiter()
        return self.k.gesagt[-1][1]

    def test_plan_first_then_nothing(self):
        gezeigt = self.plan_zeigen()
        for wort_ in ("House for 2 people", "Spruce", "7", "9", "at 32 64 -4", "yes"):
            self.assertIn(wort_, gezeigt)
        self.weiter(600)
        self.assertEqual([], self.k.befehle)
        self.assertEqual([], self.buch.liste())

    def test_yes_builds_what_was_shown(self):
        self.plan_zeigen()
        self.sagt("ja")
        self.weiter()
        self.assertEqual(["build for_2 32 64 -4 spruce"], self.k.befehle)
        self.assertIn("On it", self.k.gesagt[-1][1])

    def test_house_without_people_asks_and_never_troubles_the_model(self):
        self.neu(planer=lambda *_: self.fail("Der Planer darf hier nicht gefragt werden"))
        self.sagt("baue ein haus")
        self.assertIn("For how many people", self.k.gesagt[-1][1])
        self.assertEqual([], self.buch.liste())
        self.sagt("2 people")
        self.assertIn("House for 2 people", self.k.gesagt[-1][1])
        self.assertIn("at 32 64 -4", self.k.gesagt[-1][1])
        self.sagt("ja")
        self.weiter()
        self.assertEqual(["build for_2 32 64 -4 spruce"], self.k.befehle)

    def test_builds_next_to_itself_when_it_cannot_see_the_player(self):
        self.k.spieler = {}
        self.sagt("bau ein haus für 2 personen")
        self.assertIn("at 2 64 -4", self.k.gesagt[-1][1])
        self.sagt("bau es da wo du gerade bist")
        self.weiter()
        self.assertEqual(["build for_2 2 64 -4 spruce"], self.k.befehle)

    def test_questions_after_each_other_are_both_answered(self):
        self.neu(planer=lambda *_: self.fail("Der Planer darf hier nicht gefragt werden"))
        self.sagt("bau ein haus aus marmor")
        self.assertIn("Which wood", self.k.gesagt[-1][1])
        self.sagt("spruce")
        self.assertIn("For how many people", self.k.gesagt[-1][1])
        self.sagt("3 people")
        self.assertIn("made of Spruce", self.k.gesagt[-1][1])

    def test_no_and_late_yes(self):
        self.plan_zeigen()
        self.sagt("nein")
        self.sagt("ja")
        self.weiter()
        self.assertEqual([], self.k.befehle)
        self.plan_zeigen()
        self.weiter(301)
        self.sagt("ja")
        self.weiter()
        self.assertEqual([], self.k.befehle)

    def test_something_else_drops_the_plan(self):
        self.plan_zeigen()
        self.sagt("wie geht es dir?")
        self.sagt("ja")
        self.weiter()
        self.assertEqual([], self.k.befehle)

    def test_yes_from_someone_else_does_not_count(self):
        self.a.chefs.append("Gurke")
        self.plan_zeigen()
        self.sagt("ja", von="Gurke")
        self.weiter()
        self.assertEqual([], self.k.befehle)

    def test_done_when_the_body_has_checked_every_block(self):
        self.plan_zeigen()
        self.sagt("ja")
        self.weiter()
        self.weiter(60)
        self.assertEqual("laeuft", self.letzter["status"])
        self.k.auftrag_["status"] = "fertig"
        self.weiter()
        self.assertEqual("fertig", self.letzter["status"])

    def test_not_seeing_the_player_builds_next_to_itself(self):
        self.k.spieler = {}
        gesagt = self.plan_zeigen()
        self.assertIn("at 2 64 -4", gesagt)
        self.assertIn("Should I build it", gesagt)


class Truhe(Fall):
    """B20: Eine fremde Truhe bleibt zu, bis der Spieler „ja“ sagt."""

    def fragen(self):
        self.sagt("hol mir 3 Erde aus der Truhe")
        self.weiter()
        return self.k.gesagt[-1][1]

    def test_foreign_chest_is_asked_first(self):
        frage = self.fragen()
        for wort_ in ("31 64 1", "May I", "yes"):
            self.assertIn(wort_, frage)
        self.weiter(600)
        self.assertEqual([], self.k.befehle)
        self.assertEqual([], self.k.freigaben)

    def test_yes_releases_and_takes(self):
        self.fragen()
        self.sagt("ja")
        self.weiter()
        self.assertEqual([([31, 64, 1], True)], self.k.freigaben)
        self.assertEqual(["take 31 64 1 dirt 3"], self.k.befehle)

    def test_no_keeps_it_closed(self):
        self.fragen()
        self.sagt("nein")
        self.weiter()
        self.assertIn("stays closed", self.k.gesagt[-1][1])
        self.sagt("ja")
        self.weiter()
        self.assertEqual([], self.k.befehle)
        self.assertEqual([], self.k.freigaben)

    def test_released_chest_needs_no_question(self):
        self.k.truhe_frei = True
        self.sagt("hol mir 3 Erde aus der Truhe")
        self.weiter()
        self.assertEqual(["take 31 64 1 dirt 3"], self.k.befehle)
        self.assertIn("On it", self.k.gesagt[-1][1])

    def test_then_brought_to_the_player(self):
        self.k.truhe_frei = True
        self.sagt("hol mir 3 Erde aus der Truhe")
        self.weiter()
        self.k.inventar = {"dirt": 3}
        self.k.auftrag_["status"] = "fertig"
        self.weiter()
        self.weiter()
        self.assertEqual("give Kai dirt 3", self.k.befehle[-1])

    def test_held_stack_is_not_done_yet(self):
        """Er haelt den ganzen Stapel in der Hand und legt den Rest gleich zurueck. Erst der Koerper weiss, wann es passt."""
        self.k.truhe_frei = True
        self.sagt("hol mir 3 Erde aus der Truhe")
        self.weiter()
        self.k.inventar = {"dirt": 5}
        self.weiter()
        self.weiter()
        self.assertEqual(["take 31 64 1 dirt 3"], self.k.befehle)
        self.assertEqual(0, self.k.stopps)

    def test_no_chest_nearby(self):
        self.k.truhe_ = None
        self.assertIn("do not see a chest", self.fragen())
        self.assertEqual([], self.k.befehle)


class Warten(Fall):
    """B2: Er bleibt, wo er ist. Wird er weggeschoben, geht er zurück. Ein neuer Auftrag beendet das Warten."""

    def warten(self):
        self.k.pos = [5.4, 64.0, -3.6]
        self.sagt("warte hier")
        self.weiter()
        self.assertEqual(["goto 5 64 -4"], self.k.befehle)
        self.k.auftrag_["status"] = "fertig"

    def test_stays_while_the_player_walks_away(self):
        self.warten()
        for i in range(1, 6):
            self.weiter(STILL, spieler={"Kai": [i * 40.0, 64.0, 0.0]})
        self.assertEqual("laeuft", self.letzter["status"])
        self.assertEqual(["goto 5 64 -4"], self.k.befehle)

    def test_goes_back_when_pushed(self):
        self.warten()
        self.weiter(pos=[11.0, 64.0, -4.0])
        self.assertEqual("goto 5 64 -4", self.k.befehle[-1])
        self.assertEqual(2, len(self.k.befehle))
        self.k.auftrag_["status"] = "fertig"
        self.weiter(pos=[5.5, 64.0, -3.5])
        self.assertEqual(2, len(self.k.befehle))
        self.assertEqual("laeuft", self.letzter["status"])

    def test_next_order_ends_waiting(self):
        self.warten()
        self.weiter(60)
        self.sagt("komm her")
        self.weiter()
        self.weiter()
        self.assertEqual("goto 30 64 0", self.k.befehle[-1])
        self.assertEqual("fertig", self.buch.liste()[-2]["status"])

    def test_wait_here_replaces_what_he_is_doing(self):
        self.sagt("hol 5 Holz")
        self.weiter()
        self.sagt("warte hier")
        self.weiter()
        self.assertEqual("abgebrochen", self.buch.liste()[-2]["status"])
        self.assertEqual("goto 0 64 0", self.k.befehle[-1])

    def test_stop_ends_waiting(self):
        self.warten()
        self.sagt("stopp")
        self.assertIn("Stopped", self.k.gesagt[-1][1])
        self.weiter(pos=[20.0, 64.0, 0.0])
        self.assertEqual(1, len(self.k.befehle))


class Beschuetzen(Fall):
    """B3: Der Körper bleibt beim Spieler und wehrt ab. Das Gehirn schickt nur den Befehl und wartet."""

    def test_protects_until_the_next_order(self):
        self.sagt("beschütz mich")
        self.weiter(STILL * 5)
        self.assertEqual(["protect Kai"], self.k.befehle)
        self.assertEqual("laeuft", self.letzter["status"])
        self.assertIn("protect Kai", self.k.gesagt[-1][1])
        self.sagt("hol 5 Holz")
        self.weiter()
        self.weiter()
        self.assertEqual(["protect Kai", "get log 5"], self.k.befehle)


class Nachpflanzen(Fall):
    """B4: Wo er Holz geschlagen hat, pflanzt er nach. Fertig ist erst, wenn der Koerper keinen offenen Stumpf mehr meldet."""

    def setUp(self):
        super().setUp()
        self.k.stuempfe = 0
        zustand = self.k.zustand
        self.k.zustand = lambda: {**zustand(), "stuempfe": self.k.stuempfe}

    def test_delivers_then_replants(self):
        self.sagt("hol mir 64 Holz")
        self.assertIn("bring 64 Wood to Kai, then replant trees", self.k.gesagt[-1][1])
        self.weiter()
        self.weiter(inventar={"oak_log": 64}, stuempfe=9)
        self.weiter()
        self.assertEqual("give Kai log 64", self.k.befehle[-1])
        self.weiter(inventar={})
        self.weiter()
        self.assertEqual("replant", self.k.befehle[-1])
        self.k.auftrag_["status"] = "fertig"
        self.weiter()
        self.assertEqual("laeuft", self.letzter["status"], "der Koerper sagt fertig, aber 9 Stuempfe sind noch offen")
        self.weiter(stuempfe=0)
        self.assertEqual("fertig", self.letzter["status"])

    def test_each_planted_stump_is_progress(self):
        self.sagt("hol 5 Holz")
        self.weiter()
        self.weiter(inventar={"oak_log": 5}, stuempfe=9)
        self.weiter()
        self.assertEqual("replant", self.k.befehle[-1])
        for offen in (8, 7, 6, 5, 4):
            self.k.auftrag_["status"] = "fertig"
            self.weiter(stuempfe=offen)
            self.weiter()
        self.assertEqual("laeuft", self.letzter["status"], "jeder neue Setzling ist Fortschritt, kein Fehlversuch")
        for _ in range(3):
            self.k.auftrag_["status"] = "fertig"
            self.weiter()
            self.weiter()
        self.assertEqual("gescheitert", self.letzter["status"], "drei Runden ohne neuen Setzling")

    def test_nothing_to_plant_is_done_at_once(self):
        self.sagt("hol 5 Holz, dann komm her")
        self.weiter()
        self.weiter(inventar={"oak_log": 5})
        self.weiter()
        self.assertEqual(["get log 5", "goto 30 64 0"], self.k.befehle)

    def test_only_after_wood(self):
        self.sagt("hol mir 5 Erde")
        self.assertNotIn("replant", self.k.gesagt[-1][1])

    def test_again_does_not_plant_twice(self):
        self.sagt("hol 5 Holz")
        self.weiter()
        self.weiter(inventar={"oak_log": 5})
        self.sagt("nochmal")
        self.assertEqual(1, self.k.gesagt[-1][1].count("replant"))


class Touren(Fall):
    """B4.1: Passt die Menge nicht ins Inventar, bringt er sie in mehreren Touren."""

    def test_split_by_free_slots(self):
        self.assertEqual([1000], touren(1000, 36))
        self.assertEqual([512, 488], touren(1000, 10))
        self.assertEqual([64, 36], touren(100, 2), "eine Tour ist mindestens ein Stapel")
        self.assertEqual([5], touren(5, 0))

    def test_free_slots(self):
        self.assertEqual(36, freie_plaetze({}))
        self.assertEqual(32, freie_plaetze({"dirt": 65, "iron_pickaxe": 1, "oak_log": 64}))

    def test_full_inventory_means_tours(self):
        self.k.inventar = {f"stein{i}": 64 for i in range(30)}
        self.sagt("hol mir 500 Holz")
        plan = self.k.gesagt[-1][1]
        self.assertIn("get 256 Wood, then bring 256 Wood to Kai, then replant trees, then get 244 Wood", plan)
        self.weiter()
        self.assertEqual(["get log 256"], self.k.befehle)

    def test_room_enough_is_one_tour(self):
        self.sagt("hol mir 500 Holz")
        self.assertEqual(1, self.k.gesagt[-1][1].count("get "))

    def test_less_means_the_tours_again(self):
        self.k.inventar = {f"stein{i}": 64 for i in range(30)}
        self.sagt("hol mir 500 Holz")
        self.sagt("lieber 100")
        self.assertEqual(1, self.k.gesagt[-1][1].count("get "))
        self.assertIn("bring 100 Wood to Kai", self.k.gesagt[-1][1])


class Uebergabe(Fall):
    """B20.3: Sieht er den Empfaenger nicht, legt er die Sachen in eine Truhe und sagt, wo sie steht.
    Nur wenn das nicht geht, wartet er damit auf der Stelle."""

    def gesammelt(self, spieler):
        self.k.spieler = spieler
        self.sagt("hol mir 5 Holz")
        self.weiter()
        self.weiter(inventar={"oak_log": 5})
        self.weiter()

    def scheitert(self):
        for _ in range(3):
            self.k.auftrag_.update(status="fehler", grund="Kein Platz")
            self.weiter()

    def test_stores_in_a_chest_and_says_where(self):
        self.gesammelt({})
        self.assertIn("I cannot see you. I will put it in a chest", self.k.gesagt[-1][1])
        self.assertEqual("store log 5", self.k.befehle[-1])
        self.k.ablage = [12, 64, -3]
        self.k.auftrag_["status"] = "fertig"
        self.weiter(inventar={})
        self.assertEqual("fertig", self.letzter["status"])
        gesagt = " | ".join(text for _, text in self.k.gesagt)
        self.assertIn("5 Wood is in the chest at 12 64 -3", gesagt)
        self.assertEqual([[12, 64, -3]], [t["pos"] for t in self.buch.gedaechtnis()["truhen"]])

    def test_crafting_the_chest_is_not_storing(self):
        """Fuer die Truhe braucht er selbst Holz. Weniger Holz heisst also nicht, dass es in der Truhe liegt."""
        self.gesammelt({})
        self.weiter(inventar={})
        self.assertEqual("laeuft", self.letzter["status"])

    def test_body_says_done_but_items_are_still_there(self):
        self.gesammelt({})
        self.k.ablage = [12, 64, -3]
        self.k.auftrag_["status"] = "fertig"
        self.weiter()
        self.assertEqual("laeuft", self.letzter["status"])

    def test_collected_more_than_needed_on_the_way(self):
        """Fuer die Truhe ging Holz drauf, er holte mehr nach als noetig. Es zaehlt, was der Koerper in die Truhe legte."""
        self.gesammelt({})
        self.k.ablage, self.k.abgelegt = [12, 64, -3], 5
        self.k.auftrag_["status"] = "fertig"
        self.weiter(inventar={"oak_log": 2})
        self.assertEqual("fertig", self.letzter["status"])
        self.assertTrue(any("5 Wood is in the chest at 12 64 -3" in text for _, text in self.k.gesagt))

    def test_stops_searching_when_the_player_leaves(self):
        self.gesammelt({"Kai": [0.0, 64.0, 0.0]})
        self.assertEqual("give Kai log 5", self.k.befehle[-1])
        self.weiter(spieler={}, pos=[4.0, 64.0, 4.0])
        self.assertEqual("store log 5", self.k.befehle[-1])

    def test_waits_with_the_items_when_storing_fails(self):
        self.k.pos = [-188.0, 119.0, -18.0]
        self.gesammelt({})
        self.scheitert()
        self.assertIn("I will wait at -188 119 -18", self.k.gesagt[-1][1])
        self.assertEqual("goto -188 119 -18", self.k.befehle[-1])
        self.k.auftrag_["status"] = "fertig"
        gesagt, befehle = len(self.k.gesagt), len(self.k.befehle)
        for _ in range(5):
            self.weiter(2000)
        self.assertEqual((gesagt, befehle), (len(self.k.gesagt), len(self.k.befehle)))
        self.assertEqual("laeuft", self.letzter["status"])
        self.weiter(spieler={"Kai": [-180.0, 119.0, -18.0]})
        self.assertEqual("give Kai log 5", self.k.befehle[-1])
        self.weiter(inventar={})
        self.assertEqual("fertig", self.letzter["status"])

    def test_goes_back_when_pushed_away(self):
        self.k.pos = [0.0, 64.0, 0.0]
        self.gesammelt({})
        self.scheitert()
        self.k.auftrag_["status"] = "fertig"
        self.weiter(pos=[6.0, 64.0, 0.0])
        self.assertEqual("goto 0 64 0", self.k.befehle[-1])
        self.assertEqual("laeuft", self.k.auftrag_["status"])

    def test_waiting_does_not_block_the_next_order(self):
        self.gesammelt({})
        self.scheitert()
        self.sagt("geh zu 100 64 100")
        self.weiter()
        self.weiter()
        erster, zweiter = self.buch.liste()[-2:]
        self.assertEqual("gescheitert", erster["status"])
        self.assertIn("still have", erster["grund"])
        self.assertEqual("goto 100 64 100", self.k.befehle[-1])
        self.assertEqual("laeuft", zweiter["status"])

    def test_several_items_one_report(self):
        self.k.inventar, self.k.spieler = {"oak_log": 3, "dirt": 7}, {}
        self.weiter()
        self.sagt("gib mir alles")
        self.weiter()
        self.k.ablage = [1, 64, 1]
        for rest in ({"dirt": 7}, {}) if self.k.befehle[-1] == "store log 3" else ({"oak_log": 3}, {}):
            self.k.auftrag_["status"] = "fertig"
            self.weiter(inventar=rest)
            self.weiter()
        self.assertEqual("fertig", self.letzter["status"])
        self.assertEqual(1, sum("in the chest at 1 64 1" in text for _, text in self.k.gesagt))
        self.assertEqual(1, sum("I cannot see you" in text for _, text in self.k.gesagt))


class Einlagern(Fall):
    """B20.3: "leg 5 Holz in die Truhe" """

    def test_stores_what_it_has(self):
        self.k.inventar = {"oak_log": 9}
        self.weiter()
        self.sagt("put 5 wood in the chest")
        self.weiter()
        self.assertEqual("store log 5", self.k.befehle[-1])
        self.k.ablage = [12, 64, -3]
        self.k.auftrag_["status"] = "fertig"
        self.weiter(inventar={"oak_log": 4})
        self.assertEqual("fertig", self.letzter["status"])
        self.assertTrue(any("5 Wood is in the chest at 12 64 -3" in text for _, text in self.k.gesagt))

    def test_takes_from_the_chest_it_remembers(self):
        """Steht neben dem Spieler keine Truhe, ist "die Truhe" die, in die er selbst gelegt hat."""
        self.buch.freigegeben([12, 64, -3], "Kai")
        gefragt = []
        def truhe(x, y, z):
            gefragt.append((x, y, z))
            if (x, y, z) != (12, 64, -3):
                raise Abgelehnt("Keine Truhe in der Nähe")
            return {"pos": [12, 64, -3], "frei": True}
        self.k.truhe = truhe
        for spieler in ({"Kai": [300.0, 64.0, 0.0]}, {}):
            self.k.spieler = spieler
            self.weiter()
            self.sagt("get me 2 wood from the chest")
            self.weiter()
            self.assertEqual("take 12 64 -3 log 2", self.k.befehle[-1])
            self.a.stopp()

    def test_says_when_it_has_too_little(self):
        self.k.inventar = {"oak_log": 2}
        self.weiter()
        self.sagt("leg 5 Holz in die Truhe")
        self.assertIn("I only have 2 Wood", self.k.gesagt[-1][1])
        self.assertEqual([], self.k.befehle)


class TodBeimSammeln(Fall):
    def test_says_that_the_collected_items_are_gone(self):
        self.k.pos = [0.0, 64.0, 0.0]
        self.sagt("hol 64 Holz")
        self.weiter()
        self.weiter(inventar={"oak_log": 20})
        self.weiter(inventar={}, pos=[500.0, 64.0, 0.0])
        self.assertIn("I died and lost 20 Wood", self.k.gesagt[-1][1])
        gesagt = len(self.k.gesagt)
        self.weiter()
        self.assertEqual(gesagt, len(self.k.gesagt))
        self.assertEqual("laeuft", self.letzter["status"])


class Herkommen(Fall):
    """B2: Sieht er den Spieler nicht, fragt er nach den Koordinaten. Die Antwort allein reicht dann."""

    def test_asks_where_and_takes_coordinates(self):
        self.k.spieler = {}
        self.sagt("komm her")
        self.weiter()
        self.assertEqual("gescheitert", self.letzter["status"])
        self.assertIn("cannot see you", self.k.gesagt[-1][1])
        self.assertIn("coordinates", self.k.gesagt[-1][1])
        self.sagt("200 -60 0")
        self.assertIn("On it", self.k.gesagt[-1][1])
        self.weiter()
        self.assertEqual(["goto 200 -60 0"], self.k.befehle)
        self.k.spieler = {"Kai": [215.0, -60.0, 1.0]}
        self.weiter(pos=[199.0, -60.0, 0.0])
        self.weiter()
        self.assertEqual("goto 215 -60 1", self.k.befehle[-1])
        self.weiter(pos=[213.0, -60.0, 1.0])
        self.assertEqual("fertig", self.letzter["status"])

    def test_answer_counts_once(self):
        self.k.spieler = {}
        self.sagt("komm her")
        self.weiter()
        self.sagt("hallo")
        self.sagt("200 -60 0")
        self.assertNotIn("On it", self.k.gesagt[-1][1])


class PlanSuche(Fall):
    """Schematic search: async result, preview yes-flow and chat follow-up."""

    def warte(self):
        import time
        for _ in range(100):
            if self.a.bau_ergebnisse.empty() and not self.a.suche:
                break
            time.sleep(0.005)
            self.weiter(0)

    def test_build_wish_searches_and_builds_only_after_yes(self):
        calls = []

        def sucher(text):
            calls.append(text)
            return "abfielder_1", "Abfielder: Cottage", False

        self.neu(planer=lambda *_: self.fail("planner must not run for a blueprint search"), sucher=sucher)
        self.sagt("bau ein kleines mittelalterliches haus")
        self.assertIn("Searching blueprint sources", "\n".join(text for _, text in self.k.gesagt))
        self.warte()
        self.assertIn("Found: Abfielder: Cottage", self.k.gesagt[-1][1])
        self.assertIn("Plan:", self.k.gesagt[-1][1])
        self.assertEqual([], self.buch.liste())
        self.assertEqual([], self.k.befehle)
        self.sagt("yes")
        self.weiter()
        self.assertEqual(["build abfielder_1 32 64 -4 spruce"], self.k.befehle)

    def test_followup_question_is_remembered_and_combined(self):
        seen = []
        def sucher(text):
            seen.append(text)
            if len(seen) == 1:
                return "", "Which style?", True
            return "abfielder_2", "Abfielder: Castle", False

        self.neu(sucher=sucher)
        self.sagt("bau was schönes")
        self.warte()
        self.assertIn("Which style?", self.k.gesagt[-1][1])
        self.assertEqual(["bau was schönes"], seen)
        self.sagt("mittelalterlich")
        self.warte()
        self.assertEqual(["bau was schönes", "bau was schönes mittelalterlich"], seen)
        self.assertIn("Found: Abfielder: Castle", self.k.gesagt[-1][1])

    def test_other_orders_are_not_swallowed_by_an_open_search(self):
        """Nach einer Suche ohne Treffer hing er jeden weiteren Satz an die Suche an und tat nichts anderes mehr."""
        seen, gefragt = [], []
        self.neu(planer=lambda satz, *_: gefragt.append(satz), sucher=lambda text: (seen.append(text), ("", "Which style?", True))[1])
        self.sagt("build something nice")
        self.warte()
        self.sagt("get 5 wood")
        self.weiter()
        self.assertEqual("get log 5", self.k.befehle[-1])
        self.sagt("stop")
        self.sagt("build something nice")
        self.warte()
        self.sagt("smelt my iron ore")
        self.assertEqual(["smelt my iron ore"], gefragt)
        self.assertEqual(["build something nice"] * 2, seen)

    def test_curated_library_plan_is_chosen_without_network_or_model(self):
        self.k.plaene = lambda: [{"name": "web_tiny_starter_home", "titel": "Tiny Starter Home (Abfielder)", "art": "house",
                                  "tags": ["house", "small"], "breite": 13, "laenge": 12, "hoehe": 10}]
        self.neu(planer=lambda *_: self.fail("planner must not run"), sucher=lambda *_: self.fail("network search must not run"))
        self.sagt("build tiny starter home")
        self.assertIn("Found: library: Tiny Starter Home (Abfielder)", self.k.gesagt[-1][1])
        self.assertIn("Should I build it", self.k.gesagt[-1][1])
        self.sagt("yes")
        self.weiter()
        self.assertEqual(["build web_tiny_starter_home 32 64 -4 spruce"], self.k.befehle)

    def test_web_search_from_ui_imports_and_returns_metadata(self):
        self.neu(sucher=lambda text: ("abfielder_123", "Abfielder: Found House", False))
        result = self.a.bauplan_suchen("medieval house")
        self.assertTrue(result["ok"])
        self.assertEqual(("abfielder_123", "Abfielder: Found House"), (result["name"], result["info"]))
        self.assertEqual("House for 2 people", result["titel"])
        self.assertIn("spruce_planks", result["material"])

    def test_stop_drops_running_search(self):
        import threading
        gate = threading.Event()

        def sucher(text):
            gate.wait(2)
            return "abfielder_3", "Abfielder: Late", False

        self.neu(sucher=sucher)
        self.sagt("bau ein haus mit türmen")
        self.sagt("stopp")
        gate.set()
        self.warte()
        self.assertNotIn("Found:", self.k.gesagt[-1][1])
        self.assertEqual([], self.buch.liste())
