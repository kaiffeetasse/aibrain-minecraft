# Blockmate: ein Mitspieler für Minecraft

Ein Kompagnon, den man auf seinen Server einlädt. Er spielt mit und übernimmt, worauf man keine Lust hat
(„bewirtschafte das Feld“, „hol mir 1000 Holz“). Er soll Minecraft auch allein durchspielen können.
Erst Vanilla, später Mods.

*English: an AI companion for your Minecraft server. The body (a fork of AltoClef) plays without any LLM, a language
model only plans. Docs are in German.*

## Fortschritt

<!-- skilltree:start -->
```
Drachen-Run     █████░░░░░░░░░░░░░░░  24 %
Vanilla gesamt  ██░░░░░░░░░░░░░░░░░░   9 %
Blockmate       █░░░░░░░░░░░░░░░░░░░   2 %
Mods            später
```

**Als Nächstes:** M1 Bogenschießen, E9 Kristalle, U8 Genug Essen dabeihaben, U2 Bei wenig Leben in Sicherheit gehen, U3 Sich wehren, auch wenn er essen will

| Bereich | Tests grün | Im echten Spiel geschafft |
|---|---|---|
| [Vanilla](docs/skilltree/vanilla.md) | 0 von 78 | 8 von 26 |
| [Überleben](docs/skilltree/ueberleben.md) | 2 von 31 | zählt bei jedem Drachen-Run mit |
| [Blockmate](docs/skilltree/blockmate.md) | 2 von 51 | 0 von 24 |
| [Mods](docs/skilltree/mods.md) | später | später |
<!-- skilltree:end -->

Den Balken rechnet [ein Skript](scripts/skilltree.py) aus Tests und echten Läufen,
[so wird gezählt](docs/superpowers/specs/2026-12-15-skilltree-design.md#fortschrittsbalken).

## Wie es funktioniert

```
Du:      "Bau mir ein Netherportal neben das Haus"
Gehirn:  teilt in Etappen und prüft das Ergebnis      Python, LLM     (kommt in Schritt 4)
Körper:  läuft, gräbt, baut, kämpft, isst             body/, 0 Tokens (spielt heute schon)
```

## Ausprobieren

Braucht Python 3.10, [ruff](https://docs.astral.sh/ruff/), Java 21 und etwa 6 GB freien Arbeitsspeicher.
Auf Linux ohne Bildschirm zusätzlich `xvfb`. Ein Minecraft-Konto ist nicht nötig, alles läuft lokal.

Alles prüfen, dauert Sekunden:

```bash
scripts/check.sh
```

Ein Test im echten Spiel, der Bot isst unter Beschuss:

```bash
scripts/check.sh --labor U1.2
```

Dem Bot fünf Minuten in einer frischen Welt zusehen:

```bash
python3 body/lab/lauf.py --minutes 5
```

## Wo steht was?

| | |
|---|---|
| [AGENTS.md](AGENTS.md) | Regeln zum Mitarbeiten, für Menschen und Agenten |
| [docs/ROADMAP.md](docs/ROADMAP.md) | Ziel, Entscheidungen, nächste Schritte |
| [docs/skilltree/](docs/skilltree/vanilla.md) | alle Fähigkeiten mit Tests und Ergebnissen |
| [docs/ERKENNTNISSE.md](docs/ERKENNTNISSE.md) | was wir aus dem ersten Anlauf gelernt haben |
| [docs/SPIELWISSEN.md](docs/SPIELWISSEN.md) | Erze, Licht, Bauen, Redstone, Tränke |
| [docs/MODELLE.md](docs/MODELLE.md) | welches Modell wofür, und wie wir Tokens sparen |
| [docs/HERMES.md](docs/HERMES.md) | Betrieb auf dem Linux-Rechner |
| [body/](body/README.md) | der Mod und das Testlabor |

Der erste Anlauf (eigener Server-Mod, eigener Client, Web-Konsole) liegt im Tag `altes-projekt`.

## Lizenz

MIT, siehe [LICENSE](LICENSE) und [NOTICE](NOTICE). Kein Produkt von Mojang oder Microsoft.
