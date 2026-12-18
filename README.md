# Blockmate: ein Mitspieler für Minecraft

Ein Kompagnon, den man auf seinen Server einlädt. Er spielt mit und übernimmt, worauf man keine Lust hat
(„bewirtschafte das Feld“, „hol mir 1000 Holz“). Er soll Minecraft auch allein durchspielen können.
Erst Vanilla, später Mods.

*English: an AI companion for your Minecraft server. The body (a fork of AltoClef) plays without any LLM, a language
model only plans. Docs are in German. Contributing, also for AI agents: [CONTRIBUTING.md](CONTRIBUTING.md).*

**Mitmachen**, auch als KI-Agent: [CONTRIBUTING.md](CONTRIBUTING.md).

## Fortschritt

<!-- skilltree:start -->
```
Drachen-Run     ████████░░░░░░░░░░░░  41 %
Vanilla gesamt  ███░░░░░░░░░░░░░░░░░  17 %
Blockmate       █████░░░░░░░░░░░░░░░  26 %
Mods            später
```

**Als Nächstes:** B14 Gelände ausleuchten, M1 Bogenschießen, E9 Kristalle, U8 Genug Essen dabeihaben, U2 Bei wenig Leben in Sicherheit gehen, U3 Sich wehren, auch wenn er essen will

| Bereich | Tests grün | Im echten Spiel geschafft |
|---|---|---|
| [Vanilla](docs/skilltree/vanilla.md) | 8 von 79 | 10 von 26 |
| [Überleben](docs/skilltree/ueberleben.md) | 4 von 33 | zählt bei jedem Drachen-Run mit |
| [Blockmate](docs/skilltree/blockmate.md) | 31 von 55 | 0 von 24 |
| [Mods](docs/skilltree/mods.md) | später | später |
<!-- skilltree:end -->

Den Balken rechnet [ein Skript](scripts/skilltree.py) aus Tests und echten Läufen,
[so wird gezählt](docs/superpowers/specs/2026-12-15-skilltree-design.md#fortschrittsbalken).

## Wie es funktioniert

```
Du:      "hol mir 64 Holz"                            im Spiel geflüstert oder im Browser
Gehirn:  teilt in Etappen und prüft das Ergebnis      brain/, Regeln zuerst, sonst DeepSeek Flash
Körper:  läuft, gräbt, baut, kämpft, isst             body/, 0 Tokens
```

## Mitspielen

Blockmate kommt auf jeden Server mit **Minecraft 1.21.1**. Der Server braucht keine Mods, dein Rechner braucht
Python 3.10 und Java 21. Einmal bauen, und nach jeder Änderung am Mod:

```bash
cd body && ./gradlew labCommands
```

Dann einladen. `--chef` ist dein Spielername, nur diese Spieler dürfen Aufträge geben:

```bash
python3 scripts/mitspielen.py --server 192.0.2.5 --chef DeinName
```

Server mit Anmeldung (`online-mode=true`) brauchen ein eigenes Minecraft-Konto für den Bot: einmal
`python3 scripts/ms_login.py`, danach zusätzlich `--konto ~/.secrets/aibrain-account.json`.

- **Im Spiel:** `/msg Blockmate hol mir 64 Holz`, oder im Chat `komm her`. Wer nicht mit `--chef` freigegeben ist,
  muss ihn im Chat mit Namen ansprechen: `Blockmate, komm her`
- **Im Browser:** <http://127.0.0.1:8421>, mit Aufträgen, Gespräch, Inventar und Stopp. „Verlassen“ holt ihn vom
  Server, „Beitreten“ schickt ihn auf den nächsten

Soll er immer erreichbar sein, auch von unterwegs und mit Anmeldung: [Dauerbetrieb](docs/BETRIEB.md).

| Versteht er heute | Kann er noch nicht |
|---|---|
| hol mir 20 Eisen · bring mir 3 Brot · besorg dir Essen | Felder, Kisten, Tiere |
| komm her · folge mir · warte hier · beschütz mich | auf Zuruf angreifen, schlafen, Rüstung anziehen |
| hol 10 Holz, dann komm her · geh nach 100 64 -20 | dich finden, ohne dass du Koordinaten sagst |
| was machst du? · stopp | Betten ins Haus stellen |

Auch das geht, ohne Modell und damit kostenlos:

- **Sets und Besitz:** „hol mir full Eisenrüstung und Werkzeuge“, „gib mir dein ganzes Eisen“, „bring Kai 5 Holz“
- **Orte:** „merk dir das als Basis“, „geh zur Basis“, „geh 100 Blöcke nach Norden“, „geh auf Höhe 11“.
  Orte gelten je Server
- **Nachfassen:** „nochmal“, „mach weiter“, „lieber 20“
- **Warten und herkommen:** „warte hier“ hält die Stelle, bis ein neuer Auftrag oder „stopp“ kommt. Wird er
  weggeschoben, geht er zurück. Sieht er dich bei „komm her“ nicht, fragt er nach deinen Koordinaten, die Antwort
  „100 64 -20“ reicht
- **Beschützen:** „beschütz mich“ oder „pass auf mich auf“. Er bleibt bei dir und greift an, was auf dich losgeht.
  Dich trifft er nie: Steht jemand neben dem Ziel, schlägt er so zu, dass das Schwert nicht rundum trifft
- **Holz in Mengen:** „hol mir 500 Holz“. Wo er einen Baum gefällt hat, pflanzt er danach einen Setzling, auch wenn
  er ihn erst aus dem Laub holen muss. Passt die Menge nicht ins Inventar, bringt er sie in mehreren Touren
- **Bauen:** „bau ein Haus für 2 Personen aus Fichte“. Er zeigt erst den Plan mit Größe und Material und baut erst
  nach „ja“. Ohne „ja“ innerhalb von 5 Minuten baut er nichts
- **Truhen:** „hol mir 3 Eisen aus der Truhe“ nimmt aus der Truhe neben dir genau so viele. Ist sie nicht seine, fragt
  er erst
- **Fragen:** „was hast du dabei?“, „wie viel Holz hast du?“, „wie geht’s dir?“, „wo ist Kai?“

Zu anderen Spielern geht er nur, wenn er sie sieht. 50 wilde Aufträge zum Nachlesen und Durchspielen stehen in
[`brain/test_szenarien.py`](brain/test_szenarien.py).

> **Rücksicht:** Fremde Wände lässt er stehen und geht außen herum ([B19](docs/skilltree/blockmate.md)). Eine fremde
> Truhe öffnet er erst, wenn du „ja“ sagst ([B20](docs/skilltree/blockmate.md)). Ein Backup der Welt ist trotzdem gut.

Freie Sätze wie „mach mir ne ordentliche Spitzhacke, eine aus Stein reicht“ zerlegt DeepSeek Flash in Etappen, für
höchstens 0,1 Cent je Satz. Dafür `DEEPSEEK_API_KEY` setzen, oder der Schlüssel aus opencode wird benutzt. Ohne
Schlüssel fragt er nach. Was er noch nicht kann, lehnt er ab.

## Ausprobieren und testen

Braucht Python 3.10, [ruff](https://docs.astral.sh/ruff/), Java 21 und etwa 6 GB freien Arbeitsspeicher.
Auf Linux ohne Bildschirm zusätzlich `xvfb`. Ein Minecraft-Konto ist nicht nötig, alles läuft lokal.

Vor dem Push prüfen (Ruff, Skilltree und nur die Tests zu geänderten Dateien), dauert Sekunden:

```bash
scripts/check.sh
```

Alle schnellen Unit-Tests auf einmal: `scripts/check.sh --alles`. Den vollen Labortest startet die CI täglich.

Ein Test im echten Spiel, der Bot isst unter Beschuss:

```bash
scripts/check.sh --labor U1.2
```

Dem Bot fünf Minuten in einer frischen Welt zusehen:

```bash
python3 body/lab/lauf.py --minutes 5
```

Selbst mit ihm spielen, alles auf diesem Rechner. Ein Testserver 1.21.1 ohne Anmeldung, beim ersten Mal mit
Zustimmung zur [Minecraft-EULA](https://aka.ms/MinecraftEULA):

```bash
python3 scripts/server.py --eula
```

Im eigenen Minecraft 1.21.1 auf `localhost` gehen. Dann das Gehirn starten, mit deinem Spielernamen:

```bash
BLOCKMATE_CHEFS=DeinName python3 brain/blockmate.py
```

In <http://127.0.0.1:8421> „Neuer Agent“, Server `127.0.0.1`. Er kommt als eigenes Minecraft-Fenster und steht
kurz darauf neben dir. Zusammen mit deinem Spiel und dem Server braucht das 6 bis 8 GB.

## Wo steht was?

| | |
|---|---|
| [CONTRIBUTING.md](CONTRIBUTING.md) | Mitmachen in sieben Schritten, für Menschen und Agenten |
| [AGENTS.md](AGENTS.md) | die Regeln dazu |
| [docs/ROADMAP.md](docs/ROADMAP.md) | Ziel, Entscheidungen, nächste Schritte |
| [docs/skilltree/](docs/skilltree/vanilla.md) | alle Fähigkeiten mit Tests und Ergebnissen |
| [docs/ERKENNTNISSE.md](docs/ERKENNTNISSE.md) | was wir aus dem ersten Anlauf gelernt haben |
| [docs/SPIELWISSEN.md](docs/SPIELWISSEN.md) | Erze, Licht, Bauen, Redstone, Tränke |
| [docs/MODELLE.md](docs/MODELLE.md) | welches Modell wofür, und wie wir Tokens sparen |
| [docs/BETRIEB.md](docs/BETRIEB.md) | Blockmate dauerhaft laufen lassen, mit Anmeldung im Browser |
| [docs/HERMES.md](docs/HERMES.md) | Betrieb auf dem Linux-Rechner |
| [body/](body/README.md) | der Mod und das Testlabor |
| [brain/](brain/README.md) | das Gehirn: verstehen, Auftragsbuch, Prüfen, Oberfläche |

Der erste Anlauf (eigener Server-Mod, eigener Client, Web-Konsole) liegt im Tag `altes-projekt`.

## Lizenz

MIT, siehe [LICENSE](LICENSE) und [NOTICE](NOTICE). Kein Produkt von Mojang oder Microsoft.
