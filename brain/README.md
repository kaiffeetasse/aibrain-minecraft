# brain: das Gehirn von Blockmate

Nimmt Aufträge aus Chat und Browser an, teilt sie in Etappen, gibt sie dem Körper und prüft nach. Nur Python, keine
Pakete. Gestartet wird es von [`scripts/mitspielen.py`](../scripts/mitspielen.py) oder als [Dienst](../docs/BETRIEB.md).

| Datei | Aufgabe |
|---|---|
| `verstehen.py` | Satz in Etappen, mit festen Regeln. Ein unbekanntes Wort heißt nachfragen, nie raten |
| `planer.py` | nur wenn die Regeln nicht reichen: DeepSeek Flash, danach kostenlose Modelle über OpenRouter |
| `auftragsbuch.py` | ein Buch für alle Aufträge, übersteht einen Neustart |
| `arbeiter.py` | arbeitet ab, misst den Zuwachs, bricht nach 3 Runden ohne Änderung mit Grund ab |
| `koerper.py` | spricht mit dem Mod |
| `spiel.py` | startet und beendet Minecraft, verbindet nach einer Unterbrechung neu |
| `agenten.py` | die Agenten: je einer mit Name, Server, Rolle und Chefs, mit eigenem Auftragsbuch |
| `leitung.py` | verbindet Agenten, Arbeiter und Minecraft. Es spielt immer nur einer, die anderen ruhen |
| `web.py`, `index.html` | die Oberfläche, mit Anmeldung, sobald ein Kennwort gesetzt ist |

## Oberfläche

Wie ein Chat: links die Agenten, rechts der gewählte mit den Reitern Gespräch, Übersicht, Gedächtnis und Einstellungen.
„Neuer Agent“ fragt nach Server, Name, Rolle und Chefs, vorausgefüllt mit dem zuletzt Benutzten, und tritt gleich bei.
Spielt schon ein anderer, fragt die Seite, ob er aufhören soll. Im Gespräch wird jeder Auftrag zur Liste seiner
Etappen, die er abhakt. Die Bilder im Inventar liest `web.py` aus dem Minecraft auf diesem Rechner, ins Repo gehören
sie nicht. Fehlt es, steht dort ein Kürzel. Die Wege stehen oben in `web.py`.

Im Labor gibt es keine Liste: Dort startet jemand anders Minecraft, und das Gehirn arbeitet wie früher mit einem Bot.

## Einstellungen

| Variable | Bedeutung |
|---|---|
| `BLOCKMATE_CHEFS` | Spieler, die Aufträge geben dürfen, mit Komma getrennt. Andere werden ignoriert. Ohne Labor nur der Vorschlag für den ersten Agenten, danach stehen sie je Agent in der Oberfläche |
| `BLOCKMATE_WEB` | Adresse der Oberfläche, Standard `127.0.0.1:8421` |
| `BLOCKMATE_WEB_TOKEN` | das Kennwort, mindestens 16 Zeichen. Nötig, sobald die Oberfläche nicht nur auf diesem Rechner erreichbar ist |
| `BLOCKMATE_NAME` | Name des ersten Agenten auf Servern ohne Anmeldung, Standard `Blockmate` |
| `BLOCKMATE_KONTO` | Konto-Datei für Server mit Anmeldung, aus `scripts/ms_login.py`. Der Name kommt dann vom Konto |
| `BLOCKMATE_SERVER` | Vorschlag im Adressfeld |
| `BLOCKMATE_ORDNER` | Spielordner, Standard `~/.local/share/blockmate/spiel` |
| `DEEPSEEK_API_KEY` | Schlüssel für DeepSeek. Fehlt er, gilt der aus opencode (`~/.local/share/opencode/auth.json`) |
| `OPENROUTER_API_KEY` | Schlüssel für die kostenlosen Modelle, und für DeepSeek Flash, wenn dessen eigener fehlt |
| `BLOCKMATE_BUDGET_USD` | Höchstens so viel am Tag, Standard 0,05. Danach nur noch kostenlose Modelle |
| `BLOCKMATE_MODELL=aus` | nie ein Modell fragen |

An ein Modell gehen nur der Satz und das Inventar, keine Spielernamen und keine Serveradressen. Wer selbst einen
Namen in den Satz schreibt, schickt ihn mit.

## Schnittstelle des Körpers

Der Mod öffnet sie nur, wenn `BODY_API_PORT` und `BODY_API_TOKEN` gesetzt sind, und nur auf `127.0.0.1`.
Jede Anfrage braucht den Kopf `X-Blockmate-Token`.

| Anfrage | Was |
|---|---|
| `GET /zustand` | Ort, Leben, Hunger, Inventar, Spieler in Sicht, laufender Auftrag |
| `GET /gegenstaende` | alles, was er besorgen kann |
| `GET /plan?name=fuer_2&holz=` | Bauplan mit Größe, Material und Blöcken, wählt das Holz, wenn keins genannt ist |
| `GET /truhe?x=&y=&z=` | Truhe nahe der Stelle: `{"pos": [x, y, z], "frei": true}`, 404 ohne Truhe |
| `POST /truhe` | `{"x": …, "y": …, "z": …, "frei": true}` gibt eine Truhe frei oder sperrt sie wieder |
| `GET /ereignisse?seit=N` | Chat und Meldungen ab Nummer N |
| `POST /auftrag` | `{"id": …, "befehl": "get oak_log 10"}`, erlaubt sind get, give, goto, follow, food, build, take |
| `POST /stopp` | sofort aufhören |
| `POST /chat` | `{"text": …, "an": Spieler}` |

## Testen

```bash
python3 -m unittest discover -s brain -p 'test_*.py'
python3 brain/test_szenarien.py --modell
```

`test_szenarien.py` spielt 50 wilde Aufträge in einer ausgedachten Welt bis zum Ende durch und prüft, was danach wirklich
bei wem liegt. Im Check kommen die Antworten des Modells aus `szenarien_modell.json`. Mit `--modell` fragt es das echte
Modell, für etwa 1 Cent, und zeichnet neu auf. Nötig, wenn sich der Auftrag in `planer.py` ändert.

Im echten Spiel: `python3 body/lab/lab.py B15.3` (ebenso `B15.4`, `B16.2`, `B17.2` und `B18.2`).
