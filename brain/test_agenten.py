"""Oberflaeche, Schritt 1: viele Agenten angelegt, einer spielt. Minecraft und der Koerper sind hier ausgedacht."""
import json
import tempfile
import unittest
from pathlib import Path

from agenten import ROLLEN, Agenten, Belegt
from leitung import Leitung
from spiel import Geht_nicht
from test_arbeiter import Attrappe


class Spiel:
    def __init__(self):
        self.name, self.server, self.soll, self.wie, self.ist = "Blockmate", "", False, "aus", []

    def stand(self):
        return {"stand": self.wie, "server": self.server, "grund": None}

    def beitreten(self, server):
        if self.soll:
            raise Geht_nicht("schon drin")
        self.server, self.soll, self.wie = server, True, "startet"
        self.ist.append(f"{self.name} bei {server}")

    def verlassen(self):
        self.soll, self.wie = False, "aus"
        self.ist.append("weg")

    def takt(self, im_spiel):
        if self.soll and im_spiel:
            self.wie = "drin"


HOLZ = {"name": "Holzfaeller", "server": "mc.example", "rolle": "Holzfäller", "chefs": "Kai"}


class Liste(unittest.TestCase):
    def setUp(self):
        self.ordner = Path(tempfile.mkdtemp())
        self.agenten = Agenten(self.ordner / "agenten.json")

    def test_create_and_keep_after_restart(self):
        agent = self.agenten.neu(HOLZ)
        self.assertEqual(("Holzfaeller", "mc.example", "Holzfäller", ["Kai"]),
                         (agent["name"], agent["server"], agent["rolle"], agent["chefs"]))
        wieder = Agenten(self.ordner / "agenten.json")
        self.assertEqual([agent], wieder.liste())

    def test_the_form_is_filled_with_what_was_used_last(self):
        leer = self.agenten.zuletzt()
        self.assertEqual(("", "Alleskönner", []), (leer["server"], leer["rolle"], leer["chefs"]))
        self.agenten.neu(HOLZ)
        vorschlag = Agenten(self.ordner / "agenten.json").zuletzt()
        self.assertEqual(("mc.example", "Holzfäller", ["Kai"]), (vorschlag["server"], vorschlag["rolle"], vorschlag["chefs"]))
        self.assertEqual("Holzfaeller2", vorschlag["name"])  # derselbe Name waere auf demselben Server doppelt

    def test_nonsense_is_refused_with_a_sentence(self):
        for falsch in ({**HOLZ, "name": "zu"}, {**HOLZ, "name": "mit leer"}, {**HOLZ, "server": "a b"},
                       {**HOLZ, "rolle": "Koenig"}, {**HOLZ, "chefs": ""}, {**HOLZ, "chefs": "Kai, x"}, [], {}):
            with self.subTest(falsch):
                with self.assertRaises(Geht_nicht):
                    self.agenten.neu(falsch)
        self.agenten.neu(HOLZ)
        with self.assertRaises(Geht_nicht):
            self.agenten.neu(HOLZ)  # gleicher Name auf demselben Server
        self.agenten.neu({**HOLZ, "server": "anders.example"})
        self.assertEqual(2, len(self.agenten.liste()))
        self.assertIn("Alleskönner", ROLLEN)

    def test_change_and_delete(self):
        agent = self.agenten.neu(HOLZ)
        self.agenten.aendern(agent["id"], {**HOLZ, "chefs": ["Kai", "Mia"], "rolle": "Wache"})
        self.assertEqual((["Kai", "Mia"], "Wache"), (self.agenten.finde(agent["id"])["chefs"],
                                                     self.agenten.finde(agent["id"])["rolle"]))
        Path(agent["buch"]).parent.mkdir(parents=True)
        Path(agent["buch"]).write_text("{}")
        self.agenten.loeschen(agent["id"])
        self.assertEqual([], self.agenten.liste())
        self.assertFalse(Path(agent["buch"]).exists())
        with self.assertRaises(Geht_nicht):
            self.agenten.finde(agent["id"])

    def test_the_old_single_bot_becomes_the_first_agent(self):
        """Wer vorher ohne Liste lief, behaelt Auftraege und Orte."""
        alt = self.ordner / "buch.json"
        alt.write_text(json.dumps({"auftraege": [], "orte": []}))
        agenten = Agenten(self.ordner / "agenten.json", {"name": "Blockmate", "server": "mc.example", "chefs": ["Kai"]}, alt)
        (agent,) = agenten.liste()
        self.assertEqual(("Blockmate", str(alt), agent["id"]), (agent["name"], agent["buch"], agenten.aktiv))
        agenten = Agenten(self.ordner / "agenten.json", {"name": "Anders", "chefs": ["Kai"]}, alt)
        self.assertEqual(["Blockmate"], [a["name"] for a in agenten.liste()])  # nur beim ersten Mal


class Betrieb(unittest.TestCase):
    def setUp(self):
        self.koerper, self.spiel = Attrappe(), Spiel()
        self.agenten = Agenten(Path(tempfile.mkdtemp()) / "agenten.json")
        self.leitung = Leitung(self.agenten, self.koerper, self.spiel)

    def takte(self, n=2):
        for _ in range(n):
            self.leitung.schritt()

    def test_create_joins_with_its_own_name(self):
        agent = self.leitung.anlegen(HOLZ)
        self.assertEqual(["Holzfaeller bei mc.example"], self.spiel.ist)
        self.takte()
        stand = self.leitung.stand(agent["id"])
        self.assertEqual(("drin", True, True), (stand["spiel"]["stand"], stand["aktiv"], stand["koerper"]))
        self.assertEqual("drin", self.leitung.uebersicht()["agenten"][0]["stand"])

    def test_only_one_plays_at_a_time(self):
        erster = self.leitung.anlegen(HOLZ)
        with self.assertRaises(Belegt) as belegt:
            self.leitung.anlegen({**HOLZ, "name": "Baumeister"})
        self.assertIn("Holzfaeller", str(belegt.exception))
        self.assertEqual(1, len(self.agenten.liste()))  # nichts angelegt, erst fragen
        zweiter = self.leitung.anlegen({**HOLZ, "name": "Baumeister"}, wechseln=True)
        self.assertEqual(["Holzfaeller bei mc.example", "weg", "Baumeister bei mc.example"], self.spiel.ist)
        staende = {a["name"]: a["stand"] for a in self.leitung.uebersicht()["agenten"]}
        self.assertEqual({"Holzfaeller": "aus", "Baumeister": "startet"}, staende)
        self.assertFalse(self.leitung.stand(erster["id"])["aktiv"])
        self.assertTrue(self.leitung.stand(zweiter["id"])["aktiv"])

    def test_each_agent_has_its_own_conversation_and_orders(self):
        erster = self.leitung.anlegen(HOLZ)
        self.takte()
        self.leitung.auftrag(erster["id"], "hol 5 Holz")
        zweiter = self.agenten.neu({**HOLZ, "name": "Baumeister"})
        self.assertEqual(1, len(self.leitung.stand(erster["id"])["auftraege"]))
        auftraege = {a["name"]: a["auftrag"] for a in self.leitung.uebersicht()["agenten"]}
        self.assertEqual({"Holzfaeller": "5 Holz holen", "Baumeister": ""}, auftraege)  # fuer die Liste links
        self.assertEqual([], self.leitung.stand(zweiter["id"])["auftraege"])
        self.leitung.auftrag(zweiter["id"], "hol 5 Holz")  # er spielt nicht: sagt es und tut nichts
        self.assertEqual([], self.leitung.stand(zweiter["id"])["auftraege"])
        self.assertIn("keinem Server", self.leitung.stand(zweiter["id"])["protokoll"][-1]["text"])

    def test_stop_of_a_resting_agent_does_not_stop_the_playing_one(self):
        erster = self.leitung.anlegen(HOLZ)
        self.takte()
        zweiter = self.agenten.neu({**HOLZ, "name": "Baumeister"})
        self.leitung.stopp(zweiter["id"])
        self.assertEqual(0, self.koerper.stopps)
        self.leitung.stopp(erster["id"])
        self.assertEqual(1, self.koerper.stopps)

    def test_leave_and_join_again(self):
        agent = self.leitung.anlegen(HOLZ)
        self.leitung.verlassen(agent["id"])
        self.assertEqual("aus", self.leitung.uebersicht()["agenten"][0]["stand"])
        self.leitung.beitreten(agent["id"])
        self.assertEqual(["Holzfaeller bei mc.example", "weg", "Holzfaeller bei mc.example"], self.spiel.ist)

    def test_change_while_playing_rejoins(self):
        """Name oder Server im laufenden Spiel aendern: er geht raus und kommt so wieder."""
        agent = self.leitung.anlegen(HOLZ)
        self.leitung.aendern(agent["id"], {**HOLZ, "chefs": "Kai, Mia"})  # Chefs: ohne neu beizutreten
        self.assertEqual(["Kai", "Mia"], self.leitung.arbeiter(agent["id"]).chefs)
        self.assertEqual(["Holzfaeller bei mc.example"], self.spiel.ist)
        self.takte()
        self.leitung.auftrag(agent["id"], "hol 5 Holz")
        self.leitung.aendern(agent["id"], {**HOLZ, "name": "Holzi", "chefs": "Kai, Mia"})
        self.assertEqual(["Holzfaeller bei mc.example", "weg", "Holzi bei mc.example"], self.spiel.ist)
        self.assertNotEqual("abgebrochen", self.leitung.stand(agent["id"])["auftraege"][-1]["status"])  # gleicher Server
        self.leitung.aendern(agent["id"], {**HOLZ, "name": "Holzi", "server": "anders.example"})
        self.assertEqual(["weg", "Holzi bei anders.example"], self.spiel.ist[-2:])
        self.assertEqual("abgebrochen", self.leitung.stand(agent["id"])["auftraege"][-1]["status"])  # galt dort
        self.assertEqual("anders.example", self.leitung.arbeiter(agent["id"]).buch.server)

    def test_delete_only_while_resting(self):
        agent = self.leitung.anlegen(HOLZ)
        with self.assertRaises(Geht_nicht):
            self.leitung.loeschen(agent["id"])
        self.leitung.verlassen(agent["id"])
        self.leitung.loeschen(agent["id"])
        self.assertEqual([], self.leitung.uebersicht()["agenten"])

    def test_memory_shows_places_and_chests_and_can_forget(self):
        agent = self.leitung.anlegen(HOLZ)
        self.takte()
        arbeiter = self.leitung.arbeiter(agent["id"])
        arbeiter.buch.merken("zuhause", "Kai", [1, 64, 2], "overworld")
        arbeiter.buch.freigegeben([31, 64, 1], "Kai")
        gedaechtnis = self.leitung.stand(agent["id"])["gedaechtnis"]
        self.assertEqual([{"name": "zuhause", "von": "Kai", "pos": [1, 64, 2], "dim": "overworld"}], gedaechtnis["orte"])
        self.assertEqual([[31, 64, 1]], [t["pos"] for t in gedaechtnis["truhen"]])
        self.assertEqual(["Kai"], gedaechtnis["chefs"])
        self.leitung.vergessen(agent["id"], "zuhause", "Kai")
        self.leitung.zuruecknehmen(agent["id"], [31, 64, 1])
        self.assertEqual([([31, 64, 1], False)], self.koerper.freigaben[-1:])
        gedaechtnis = self.leitung.stand(agent["id"])["gedaechtnis"]
        self.assertEqual(([], []), (gedaechtnis["orte"], gedaechtnis["truhen"]))

    def test_places_can_be_added_renamed_and_moved(self):
        agent = self.leitung.anlegen(HOLZ)
        nr = agent["id"]
        self.leitung.ort(nr, {"name": "Lager", "von": "Kai", "pos": [5, 70, -3], "dim": "OVERWORLD"})
        self.leitung.ort(nr, {"alt": {"name": "lager", "von": "Kai"}, "name": "Kiste", "von": "Kai",
                              "pos": [6, 70, -3], "dim": "NETHER"})
        self.assertEqual([{"name": "kiste", "von": "Kai", "pos": [6, 70, -3], "dim": "NETHER"}],
                         self.leitung.stand(nr)["gedaechtnis"]["orte"])
        self.assertEqual({"kiste": [6, 70, -3, "NETHER"]}, self.leitung.arbeiter(nr).buch.orte_fuer("Kai"))
        for falsch in ({"name": "", "von": "Kai", "pos": [1, 2, 3], "dim": "OVERWORLD"},
                       {"name": "x", "von": "Kai", "pos": [1, 2], "dim": "OVERWORLD"},
                       {"name": "x", "von": "Kai", "pos": [1, 2, 3], "dim": "Mond"},
                       {"name": "x", "von": "Fremder", "pos": [1, 2, 3], "dim": "OVERWORLD"},
                       {"alt": {"name": "gibtsnicht", "von": "Kai"}, "name": "x", "von": "Kai", "pos": [1, 2, 3], "dim": "OVERWORLD"}):
            with self.assertRaises(Geht_nicht, msg=falsch):
                self.leitung.ort(nr, falsch)

    def test_a_chest_can_be_released_from_the_page(self):
        agent = self.leitung.anlegen(HOLZ)
        self.takte()
        self.leitung.freigeben(agent["id"], [7, 64, 7])
        self.assertEqual([([7, 64, 7], True)], self.koerper.freigaben[-1:])
        self.assertEqual([[7, 64, 7]], [t["pos"] for t in self.leitung.stand(agent["id"])["gedaechtnis"]["truhen"]])
        self.leitung.verlassen(agent["id"])
        with self.assertRaises(Geht_nicht):
            self.leitung.freigeben(agent["id"], [8, 64, 8])

    def test_a_chest_can_only_be_closed_while_playing(self):
        agent = self.leitung.anlegen(HOLZ)
        self.leitung.arbeiter(agent["id"]).buch.freigegeben([31, 64, 1], "Kai")
        self.leitung.verlassen(agent["id"])
        with self.assertRaises(Geht_nicht):
            self.leitung.zuruecknehmen(agent["id"], [31, 64, 1])

    def test_trail_for_the_map(self):
        agent = self.leitung.anlegen(HOLZ)
        for x in (0, 1, 10, 20):
            self.koerper.pos = [float(x), 64.0, 5.0]
            self.leitung.schritt()
        self.assertEqual([[0, 5, "overworld"], [10, 5, "overworld"], [20, 5, "overworld"]],
                         self.leitung.stand(agent["id"])["spur"])

    def test_without_minecraft_of_its_own_there_is_no_joining(self):
        """Im Labor startet jemand anders Minecraft."""
        leitung = Leitung(self.agenten, self.koerper, None)
        agent = self.agenten.neu(HOLZ)
        with self.assertRaises(Geht_nicht):
            leitung.beitreten(agent["id"])

    def test_join_from_the_command_line(self):
        """scripts/mitspielen.py: derselbe Name wird wiederverwendet, sonst neu angelegt."""
        self.leitung.mitspielen("Holzfaeller", "mc.example", ["Kai"])
        self.leitung.mitspielen("Holzfaeller", "mc.example", ["Kai"])
        self.assertEqual(1, len(self.agenten.liste()))
        self.assertEqual("Holzfaeller bei mc.example", self.spiel.ist[-1])


if __name__ == "__main__":
    unittest.main()
