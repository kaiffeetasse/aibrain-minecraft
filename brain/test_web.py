import json
import threading
import unittest
import urllib.error
import urllib.request

from web import Oberflaeche


class Arbeiter:
    def __init__(self):
        self.gehoert, self.stopps = [], 0

    def stand(self):
        return {"koerper": False}

    def hoere(self, text):
        self.gehoert.append(text)

    def stopp(self):
        self.stopps += 1


class Web(unittest.TestCase):
    token = ""

    def setUp(self):
        self.arbeiter = Arbeiter()
        self.server = Oberflaeche(self.arbeiter, "127.0.0.1", 0, self.token)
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

    def test_page_and_state(self):
        code, seite = self.frage("/")
        self.assertEqual(200, code)
        self.assertIn("Blockmate", seite)
        self.assertEqual((200, {"koerper": False}), (lambda c, t: (c, json.loads(t)))(*self.frage("/api/stand")))

    def test_order_and_stop(self):
        self.assertEqual(200, self.frage("/api/auftrag", {"text": "hol 5 Holz"})[0])
        self.assertEqual(200, self.frage("/api/stopp", {})[0])
        self.assertEqual((["hol 5 Holz"], 1), (self.arbeiter.gehoert, self.arbeiter.stopps))

    def test_nonsense_is_refused(self):
        for daten in ({}, {"text": ""}, {"text": 5}, [], {"text": "x" * 301}):
            with self.subTest(daten):
                self.assertEqual(400, self.frage("/api/auftrag", daten)[0])
        self.assertEqual(404, self.frage("/../koerper.py")[0])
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


class Offen(unittest.TestCase):
    def test_open_to_the_network_only_with_a_token(self):
        with self.assertRaises(ValueError):
            Oberflaeche(Arbeiter(), "0.0.0.0", 0, "")


if __name__ == "__main__":
    unittest.main()
