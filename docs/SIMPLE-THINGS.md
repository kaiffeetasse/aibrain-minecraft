# Einfache Alltags-Aufgaben (Ziel: 100% ohne LLM, deterministisch)

Ziel des Projekts: Der Bot erledigt **alle einfachen Dinge in Minecraft**
ohne LLM, deterministisch, wiederholbar. Diese Liste ist die Richtschnur;
jeder Punkt, der offen oder „teil" ist, wird zu einer Bench-Aufgabe
(`scripts/bench_tasks.py`) und dann gefixt.

Regel: **Jede Ursache, die beim Arbeiten auffaellt** (Haenger, falsche
Fehlermeldung, Zufallsfehler), wird zuerst als Bench-Aufgabe festgeschrieben
(ohne Admin-Tricks, ohne Teleport) und dann generisch gefixt. Ein Fehler,
der keinen Test hat, kommt zurück.

Status: ✅ = Bench-Aufgabe gruen · teil = geht manchmal / Tool existiert aber kein Test · offen = fehlt

| # | Bereich | Aufgabe | Bench | Status |
|---|---|---|---|---|
| 1 | lesen | Zustand + Inventar lesen | 1 | ✅ |
| 2 | sammeln | 3 Sand abbauen | 2 | ✅ |
| 3 | sammeln | 2 Holz abbauen | 3 | ✅ |
| 4 | craften | Bretter (Stamm -> Planken, richtige Sorte) | 4 | ✅ |
| 5 | craften | Stöcke | 5 | ✅ |
| 6 | craften | Werkbank (auch ohne Tisch in der Naehe) | 6 | ✅ |
| 7 | craften | Fackeln (Kohle selbst finden) | 7 | offen |
| 8 | farmen | Acker bauen + Samen besorgen + pflanzen | 8 | ✅ |
| 9 | farmen | Weizen ernten (reif) | – | offen |
| 10 | craften | 2 Brot backen (ohne Tisch -> Tisch craften) | 9 | offen (Weizen fehlt) |
| 11 | lagern | Brot in Kiste legen | 10 | offen (Folge von 10) |
| 12 | laufen | Zum Haus laufen / zurueckfinden | 11 | offen (→ Tuer, Wasser) |
| 13 | bauen | 3x2-Wand bauen | 12 | ✅ |
| 14 | graben | 2 Bloecke Stollen | 13 | ✅ |
| 15 | laufen | Aus Wasser befreien (Sumpf/Pfuetze) | – | teil (Mod-Fix 15.12., noch kein Test) |
| 16 | craften | Werkstation/Tisch ohne Tisch-Item craften + platzieren | – | teil (Test offline, kein Bench-Test) |
| 17 | craften | Steinwerkzeuge (Ofen, Stein-, Eisenpicke) | – | offen |
| 18 | schmelzen | Erz schmelzen (Ofen + Kohle/Brennstoff) | – | offen |
| 19 | sammeln | Kohle finden (find_coal, ohne im Wasser zu stranden) | – | teil |
| 20 | essen | Essen (eat) bei Hunger | – | teil (nur Offline-Test) |
| 21 | laufen | Tueren oeffnen/schliessen auf dem Weg | – | teil |
| 22 | kisten | Kiste bauen + befuellen/leeren | – | teil |
| 23 | laufen | Treppen hoch/runter, Absaetze (A*) | – | teil |
| 24 | bauen | Bruecke ueber Wasser/Abgrund | – | in Arbeit (F-183) |
| 25 | mobs | Einfache Mobs abwehren (Zombie/Skelett, friedlich = keine) | – | offen |
| 26 | werkzeug | Werkzeug wechseln/equippen, Haltbarkeit beachten | – | offen |
| 27 | tiere | Tier füttern / Weizen sammeln (Kuh/Schaf) | – | offen |
| 28 | bett | Bett craften + schlafen (Nacht) | – | offen |
| 29 | fluss | Fluss/Pfuetze ueberqueren (schwimmbar, ohne Ertrinken) | – | teil |
| 30 | portal | Nether-Portal-Rahmen (Obsidian) — Stufe davor | – | offen |

## Definition „100% der einfachen Dinge"
- Jede Zeile hat eine deterministische Bench-Aufgabe (0 Tokens, ohne Cheats).
- 3 volle Bench-Laeufe hintereinander: alle Zeilen gruen.
- Kein manueller Admin-TP/Reset noetig, um den Test zu starten.
