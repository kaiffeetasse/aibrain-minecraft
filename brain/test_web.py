import json
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from game import Geht_nicht
import web
import worker
from web import Oberflaeche


class Arbeiter:
    def __init__(self):
        self.gehoert, self.stopps, self.verlassen_ = [], 0, 0

    def stand(self):
        return {"koerper": False}

    def hoere(self, text):
        self.gehoert.append(text)

    def stopp(self):
        self.stopps += 1

    def verlassen(self):
        self.verlassen_ += 1

    def bauplaene(self):
        return [{"name": "web_tiny_starter_home", "titel": "Tiny Starter Home", "breite": 13, "laenge": 12}]

    def plan_info(self, name):
        if name != "web_tiny_starter_home":
            raise RuntimeError("unknown plan")
        return {"titel": "Tiny Starter Home", "breite": 13, "laenge": 12, "hoehe": 7,
                "material": {"oak_planks": 10}, "art": "house", "tags": ["house", "small"]}

    def bauplan_suchen(self, text):
        return {"ok": True, "name": "abfielder_123", "titel": "Found House", "info": "Abfielder: Found House",
                "breite": 9, "laenge": 9, "hoehe": 6, "material": {}, "art": "house", "tags": ["house"]}


class Spiel:
    def __init__(self):
        self.ist = []

    def stand(self):
        return {"stand": "aus", "server": "mc.example", "grund": None}

    def beitreten(self, server):
        if server != "mc.example":
            raise Geht_nicht("This address does not work")
        self.ist.append("bei " + server)

    def verlassen(self):
        self.ist.append("weg")


class Web(unittest.TestCase):
    token = ""

    def setUp(self):
        self.arbeiter = Arbeiter()
        self.spiel = Spiel()
        self.server = Oberflaeche(self.arbeiter, "127.0.0.1", 0, self.token, self.spiel)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def frage(self, pfad, daten=None, **kopf):
        kopf = {"X-Blockmate": "1", "Content-Type": "application/json", **{k.replace("_", "-"): v for k, v in kopf.items()}}
        anfrage = urllib.request.Request(f"http://127.0.0.1:{self.server.server_port}{pfad}",
                                         None if daten is None else json.dumps(daten).encode(), kopf)
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(anfrage, timeout=5) as antwort:
                return antwort.status, antwort.read().decode()
        except urllib.error.HTTPError as fehler:
            with fehler:
                return fehler.code, fehler.read().decode()

    def test_plaene_route_lists_saved_plans(self):
        code, text = self.frage("/api/plaene")
        self.assertEqual(200, code)
        self.assertEqual({"plaene": [{"name": "web_tiny_starter_home", "titel": "Tiny Starter Home", "breite": 13, "laenge": 12}]},
                         json.loads(text))

    def test_plan_info_and_search_routes(self):
        code, text = self.frage("/api/plan?agent=x&name=web_tiny_starter_home")
        self.assertEqual(200, code)
        self.assertEqual("Tiny Starter Home", json.loads(text)["plan"]["titel"])
        self.assertEqual(404, self.frage("/api/plan?agent=x&name=nope")[0])
        code, text = self.frage("/api/plan_suche", {"agent": "x", "text": "medieval house"})
        self.assertEqual(200, code)
        self.assertEqual("abfielder_123", json.loads(text)["name"])
        self.assertEqual(400, self.frage("/api/plan_suche", {"agent": "x", "text": ""})[0])

    def test_page_and_state(self):
        code, seite = self.frage("/")
        self.assertEqual(200, code)
        self.assertIn("Blockmate", seite)
        code, stand = self.frage("/api/stand")
        self.assertEqual((200, False, "aus"), (code, json.loads(stand)["koerper"], json.loads(stand)["spiel"]["stand"]))

    def test_order_and_stop(self):
        self.assertEqual(200, self.frage("/api/auftrag", {"text": "hol 5 Holz"})[0])
        self.assertEqual(200, self.frage("/api/stopp", {})[0])
        self.assertEqual((["hol 5 Holz"], 1), (self.arbeiter.gehoert, self.arbeiter.stopps))

    def test_join_and_leave(self):
        self.assertEqual(200, self.frage("/api/beitreten", {"server": "mc.example"})[0])
        self.assertEqual(200, self.frage("/api/verlassen", {})[0])
        self.assertEqual((["bei mc.example", "weg"], 1), (self.spiel.ist, self.arbeiter.verlassen_))
        code, text = self.frage("/api/beitreten", {"server": "woanders"})
        self.assertEqual((409, "This address does not work"), (code, json.loads(text)["fehler"]))
        self.assertEqual(409, self.frage("/api/beitreten", {})[0])
        self.server.spiel = None  # im Labor startet jemand anders Minecraft
        self.assertEqual(404, self.frage("/api/beitreten", {"server": "mc.example"})[0])

    def test_nonsense_is_refused(self):
        for daten in ({}, {"text": ""}, {"text": 5}, [], {"text": "x" * 301}):
            with self.subTest(daten):
                self.assertEqual(400, self.frage("/api/auftrag", daten)[0])
        self.assertEqual(404, self.frage("/../body_client.py")[0])
        self.assertEqual([], self.arbeiter.gehoert)

    def test_other_websites_cannot_command(self):
        """Eine fremde Seite im selben Browser darf den Bot nicht steuern."""
        self.assertEqual(403, self.frage("/api/stopp", {}, X_Blockmate="")[0])
        self.assertEqual(403, self.frage("/api/stand", Host="boese.example")[0])
        self.assertEqual(0, self.arbeiter.stopps)


class MitToken(Web):
    token = "geheim-geheim-geheim"

    def frage(self, pfad, daten=None, **kopf):
        return super().frage(pfad, daten, **{"X_Blockmate_Token": self.token, **kopf})

    def test_other_websites_cannot_command(self):
        self.assertEqual(403, self.frage("/api/stopp", {}, X_Blockmate="")[0])
        self.assertEqual(200, self.frage("/api/stand", Host="blockmate.example")[0])

    def test_wrong_token(self):
        self.assertEqual(401, self.frage("/api/stand", X_Blockmate_Token="falsch")[0])
        self.assertEqual(401, self.frage("/api/stopp", {}, X_Blockmate_Token="")[0])
        self.assertEqual(200, self.frage("/", X_Blockmate_Token="")[0])


class Anmelden(Web):
    """Im Browser: einmal das Kennwort, danach ein Cookie, das kein Skript lesen kann."""
    token = "geheim-geheim-geheim"
    cookie = ""

    def frage(self, pfad, daten=None, **kopf):
        return super().frage(pfad, daten, **{**({"Cookie": self.cookie} if self.cookie else {}), **kopf})

    def anmelden(self, kennwort, **kopf):
        anfrage = urllib.request.Request(f"http://127.0.0.1:{self.server.server_port}/api/anmelden",
                                         json.dumps({"kennwort": kennwort}).encode(), {"X-Blockmate": "1", **kopf})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(anfrage, timeout=5) as antwort:
            return antwort.headers["Set-Cookie"]

    def setUp(self):
        super().setUp()
        self.cookie = self.anmelden(self.token).split(";")[0]

    def test_other_websites_cannot_command(self):
        self.assertEqual(403, self.frage("/api/stopp", {}, X_Blockmate="")[0])

    def test_cookie_is_protected_and_holds_no_password(self):
        cookie = self.anmelden(self.token, **{"X-Forwarded-Proto": "https"})
        for teil in ("HttpOnly", "SameSite=Strict", "Secure", "Path=/"):
            self.assertIn(teil, cookie)
        self.assertNotIn(self.token, cookie)
        self.assertNotIn("Secure", self.anmelden(self.token))  # im Haus-Netz ohne https

    def test_wrong_password(self):
        with mock.patch("web.BREMSE", 0.2):
            start = time.monotonic()
            for falsch in ("falsch", "", None, 5):
                self.assertEqual(401, self.frage("/api/anmelden", {"kennwort": falsch})[0])
            self.assertGreater(time.monotonic() - start, 0.8)  # Raten dauert

    def test_without_or_with_a_wrong_cookie(self):
        for cookie in ("x=1", "blockmate=", "blockmate=falsch", "blockmate=" + self.token):
            with self.subTest(cookie):
                self.assertEqual(401, self.frage("/api/stand", Cookie=cookie)[0])
                self.assertEqual(401, self.frage("/api/beitreten", {"server": "mc.example"}, Cookie=cookie)[0])

    def test_sign_out(self):
        self.assertEqual(200, self.frage("/api/abmelden", {})[0])


class Agentenseite(unittest.TestCase):
    """Die neue Oberflaeche: links die Agenten, rechts einer davon."""
    token = ""

    def setUp(self):
        import tempfile
        import zipfile
        from pathlib import Path

        from agents import Agenten
        from manager import Leitung
        from test_agents import Spiel as SpielAttrappe
        from test_worker import Attrappe
        ordner = Path(tempfile.mkdtemp())
        self.koerper, self.spiel = Attrappe(), SpielAttrappe()
        self.leitung = Leitung(Agenten(ordner / "agenten.json"), self.koerper, self.spiel)
        self.jar = ordner / "minecraft.jar"
        with zipfile.ZipFile(self.jar, "w") as jar:
            jar.writestr("assets/minecraft/textures/item/stick.png", b"PNG stock")
            jar.writestr("assets/minecraft/textures/block/oak_log.png", b"PNG stamm")
            jar.writestr("assets/minecraft/textures/gui/sprites/hud/heart/full.png", b"PNG herz")
            jar.writestr("assets/minecraft/textures/gui/sprites/hud/food_half.png", b"PNG halbe keule")
            modelle = {"item/crafting_table": {"parent": "minecraft:block/crafting_table"},  # Name des Bilds steht im Modell
                       "block/crafting_table": {"parent": "minecraft:block/cube", "textures": {
                           "particle": "minecraft:block/crafting_table_front", "down": "minecraft:block/oak_planks",
                           "north": "minecraft:block/crafting_table_front"}},
                       "item/oak_stairs": {"parent": "minecraft:block/oak_stairs"},
                       "block/oak_stairs": {"parent": "minecraft:block/stairs", "textures": {"side": "#holz", "holz": "block/oak_planks"}},
                       "item/chest": {"parent": "builtin/entity", "textures": {"particle": "minecraft:block/oak_planks"}},
                       "item/kreis": {"parent": "item/kreis", "textures": {"side": "#side"}}}
            for name, modell in modelle.items():
                jar.writestr(f"assets/minecraft/models/{name}.json", json.dumps(modell))
            jar.writestr("assets/minecraft/textures/block/crafting_table_front.png", b"PNG werkbank")
            jar.writestr("assets/minecraft/textures/block/oak_planks.png", b"PNG bretter")
        self.server = Oberflaeche(Arbeiter(), "127.0.0.1", 0, self.token, self.spiel, leitung=self.leitung, bilder=self.jar)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    frage = Web.frage

    def json(self, pfad, daten=None, **kopf):
        code, text = self.frage(pfad, daten, **kopf)
        return code, json.loads(text) if text.startswith(("{", "[")) else text

    def test_list_and_form_suggestion(self):
        code, liste = self.json("/api/agenten")
        self.assertEqual((200, [], 1), (code, liste["agenten"], liste["gleichzeitig"]))
        self.assertIn("All-rounder", liste["rollen"])
        self.assertIn("name", liste["vorschlag"])

    def test_create_join_and_switch(self):
        holz = {"name": "Holzfaeller", "server": "mc.example", "rolle": "Forester", "chefs": "Kai"}
        code, antwort = self.json("/api/agenten", holz)
        self.assertEqual(200, code)
        erster = antwort["agent"]["id"]
        code, antwort = self.json("/api/agenten", {**holz, "name": "Baumeister"})
        self.assertEqual((409, True), (code, antwort["belegt"]))
        self.assertIn("Holzfaeller is playing right now", antwort["fehler"])
        self.assertEqual(200, self.json("/api/agenten", {**holz, "name": "Baumeister", "wechseln": True})[0])
        staende = {a["name"]: a["stand"] for a in self.json("/api/agenten")[1]["agenten"]}
        self.assertEqual({"Holzfaeller": "aus", "Baumeister": "startet"}, staende)
        code, antwort = self.json("/api/agent", {"agent": erster, "tun": "beitreten"})
        self.assertEqual((409, True), (code, antwort["belegt"]))
        self.assertEqual(200, self.json("/api/agent", {"agent": erster, "tun": "beitreten", "wechseln": True})[0])

    def test_refusals_say_why(self):
        code, antwort = self.json("/api/agenten", {"name": "x", "server": "mc.example", "chefs": "Kai"})
        self.assertEqual(409, code)
        self.assertIn("3 to 16", antwort["fehler"])
        self.assertEqual(409, self.json("/api/stand?agent=gibtsnicht")[0])
        self.assertEqual(400, self.json("/api/agent", {"agent": "x", "tun": "fliegen"})[0])
        self.assertEqual(400, self.json("/api/agent", ["kein", "objekt"])[0])

    def test_detail_orders_and_memory(self):
        nummer = self.json("/api/agenten", {"name": "Holzfaeller", "server": "mc.example", "chefs": "Kai"})[1]["agent"]["id"]
        self.leitung.schritt()
        self.assertEqual(200, self.json("/api/agent", {"agent": nummer, "tun": "auftrag", "text": "hol 5 Holz"})[0])
        self.assertEqual(400, self.json("/api/agent", {"agent": nummer, "tun": "auftrag", "text": "x" * 301})[0])
        arbeiter = self.leitung.arbeiter(nummer)
        arbeiter.buch.merken("zuhause", "Kai", [1, 64, 2], "overworld")
        arbeiter.buch.freigegeben([31, 64, 1], "Kai")
        code, stand = self.json(f"/api/stand?agent={nummer}")
        self.assertEqual((200, "Holzfaeller", 1), (code, stand["agent"]["name"], len(stand["auftraege"])))
        self.assertEqual(["zuhause"], [o["name"] for o in stand["gedaechtnis"]["orte"]])
        self.assertEqual(200, self.json("/api/agent", {"agent": nummer, "tun": "vergessen", "name": "zuhause", "von": "Kai"})[0])
        self.assertEqual(200, self.json("/api/agent", {"agent": nummer, "tun": "truhe", "pos": [31, 64, 1]})[0])
        self.assertEqual(400, self.json("/api/agent", {"agent": nummer, "tun": "truhe", "pos": "31"})[0])
        gedaechtnis = self.json(f"/api/stand?agent={nummer}")[1]["gedaechtnis"]
        self.assertEqual(([], []), (gedaechtnis["orte"], gedaechtnis["truhen"]))
        ort = {"agent": nummer, "tun": "ort", "name": "Lager", "von": "Kai", "pos": [5, 70, -3], "dim": "OVERWORLD"}
        self.assertEqual(200, self.json("/api/agent", ort)[0])
        self.assertEqual(409, self.json("/api/agent", {**ort, "dim": "Mond"})[0])
        self.assertEqual(200, self.json("/api/agent", {"agent": nummer, "tun": "freigeben", "pos": [7, 64, 7]})[0])
        self.assertEqual(400, self.json("/api/agent", {"agent": nummer, "tun": "freigeben", "pos": [7, 64]})[0])
        gedaechtnis = self.json(f"/api/stand?agent={nummer}")[1]["gedaechtnis"]
        self.assertEqual((["lager"], [[7, 64, 7]]), ([o["name"] for o in gedaechtnis["orte"]], [t["pos"] for t in gedaechtnis["truhen"]]))
        self.assertEqual(200, self.json("/api/agent", {"agent": nummer, "tun": "stopp"})[0])
        self.assertEqual(200, self.json("/api/agent", {"agent": nummer, "tun": "verlassen"})[0])
        self.assertEqual(200, self.json("/api/agent", {"agent": nummer, "tun": "aendern", "name": "Holzfaeller",
                                                       "server": "anders.example", "chefs": ["Kai"], "rolle": "Guard"})[0])
        self.assertEqual(200, self.json("/api/agent", {"agent": nummer, "tun": "loeschen"})[0])
        self.assertEqual([], self.json("/api/agenten")[1]["agenten"])

    def test_the_page_may_show_pictures_only_from_itself(self):
        import urllib.request
        anfrage = urllib.request.Request(f"http://127.0.0.1:{self.server.server_port}/")
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(anfrage, timeout=5) as antwort:
            self.assertIn("img-src 'self'", antwort.headers["Content-Security-Policy"])

    def test_item_pictures_come_from_minecraft_itself(self):
        code, bild = self.frage("/bild/stick.png", X_Blockmate="")  # ein <img> schickt keinen eigenen Kopf
        self.assertEqual((200, "PNG stock"), (code, bild))
        self.assertEqual("PNG stamm", self.frage("/bild/oak_log.png")[1])
        self.assertEqual("PNG herz", self.frage("/bild/herz.png")[1])  # Leben, wie im Spiel unten am Bildschirm
        self.assertEqual("PNG halbe keule", self.frage("/bild/hunger_halb.png")[1])
        for falsch in ("/bild/diamond.png", "/bild/../stick.png", "/bild/Stick.png", "/bild/stick"):
            with self.subTest(falsch):
                self.assertEqual(404, self.frage(falsch)[0])
        if not self.token:
            self.assertEqual(403, self.frage("/bild/stick.png", Host="boese.example")[0])
        self.server.bilder = None  # kein Minecraft auf diesem Rechner: die Seite zeigt dann Text
        self.assertEqual(404, self.frage("/bild/stick.png")[0])

    def test_pictures_with_another_name_are_found_through_the_model(self):
        self.assertEqual("PNG werkbank", self.frage("/bild/crafting_table.png")[1])
        self.assertEqual("PNG bretter", self.frage("/bild/oak_stairs.png")[1])
        for ohne in ("chest", "kreis"):  # Truhe: nur Bretter als Splitter, das waere das falsche Bild. Kreis: kein Ende
            with self.subTest(ohne):
                self.assertEqual(404, self.frage(f"/bild/{ohne}.png")[0])

    def test_the_old_page_without_a_list_has_no_agents(self):
        self.server.leitung = None
        self.assertEqual(404, self.frage("/api/agenten")[0])


class AgentenseiteMitToken(Agentenseite):
    token = "geheim-geheim-geheim"

    def frage(self, pfad, daten=None, **kopf):
        return Web.frage(self, pfad, daten, **{"X_Blockmate_Token": self.token, **kopf})

    def test_pictures_need_the_sign_in_too(self):
        self.assertEqual(401, Web.frage(self, "/bild/stick.png")[0])


class Seite(unittest.TestCase):
    def test_the_page_hides_the_announcement_the_worker_really_sends(self):
        seite = (Path(web.__file__).with_name("index.html")).read_text(encoding="utf-8")
        self.assertIn(f"p.text.startsWith({json.dumps(worker.ZUSAGE)})", seite)


class Offen(unittest.TestCase):
    def test_open_to_the_network_only_with_a_token(self):
        with self.assertRaises(ValueError):
            Oberflaeche(Arbeiter(), "0.0.0.0", 0, "")


if __name__ == "__main__":
    unittest.main()
