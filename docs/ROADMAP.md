# ROADMAP — die eine priorisierte Aufgabenliste

**Single source of truth für „was machen wir, in welcher Reihenfolge, warum".**
Andere Dokumente sind Detail- oder Altbestand und dürfen dieser Datei nicht
widersprechen:

| Dokument | Rolle |
|---|---|
| `docs/ZIELBILD.md` | Wohin es geht (Aufgabe → einmal Plan → deterministisch ausführen) |
| `docs/SIMPLE-THINGS.md` | Messlatte „100 % der einfachen Dinge" (Status je Zeile) |
| `docs/BENCH.md` | Aktueller Ist-Stand (13 Bench-Aufgaben, zuletzt 9/13) |
| `docs/NEXT-TASK.md` | Nächster konkreter Welt-Auftrag der Bau-Crew (17:00) |
| `docs/OFFEN.md` | Befundregister (F-IDs, Belege) — **enthält Doppel/Altlasten**, nur offene Punkte mit Prio hier übernehmen |
| `docs/TODO.md`, `docs/BACKLOG.md`, `docs/VISION.md` | Historie/Produkt (Stand 06.–11.12.) — nicht mehr die Arbeitsreihenfolge |

Regel: Ein Punkt ist fertig, wenn **Test + Beleg** stehen. Jeder neu gefundene
Fehler wird zuerst ein Bench-Test (Cron-Regel). Max. eine In-Flight-Aufgabe pro Track.

## P0 — Jetzt: Fundament für „jede Aufgabe, einmal geplant, ohne LLM ausgeführt"

| ID | Aufgabe | Fertig-Beweis | Stand |
|---|---|---|---|
| R-1 | **Plan v2 in `mcdo.py` ausführen** (`vars`, `after`, `when`/`branch`, `loop`, `decide`, `detour`, `repair`; v1 bleibt gültig) | `scripts/test_mcdo.py` erweitert, Plan mit Branch/Loop offline + live | Schema da (`docs/schemas/plan_v2.schema.json`), Runner fehlt |
| R-2 | **Zerleger `obtain(item, n)`** — Rezept-/Voraussetzungsgraph (planks→stick→table→pickaxe; smelt; mine) | `obtain("minecraft:torch", 2)` und `obtain("minecraft:bread", 2)` erzeugen gültigen Plan v2, Test offline | offen |
| R-3 | **Executor-Eskalation** `retry → detour → repair → replan`; Replan = einziger LLM-Zugriff | Journal `mcdo.jsonl` zeigt Kette; Test: Schritt scheitert → detour greift (0 LLM) | offen |
| R-4 | **Task-Bench** (Großaufgaben) + Zähler „LLM-Aufrufe nach dem Plan" | 30–50 Tasks (Sand … Haus mit Bett/Ofen), `bench` misst Erfolg/Dauer/LLM-Aufrufe | offen |
| R-5 | **Planner (einmalig)** Aufgabe → Plan v2, schema-validiert; nur ein LLM-Call | 5 Beispiel-Aufgaben → gültige Pläne; Ausführung mit 0 LLM-Aufrufen | offen |
| R-6 | **100 % einfache Dinge** (`docs/SIMPLE-THINGS.md`) — Cron-Loop fixt stündlich 1 Aufgabe | 3 volle Bench-Läufe hintereinander alles grün | 9/13; offen: Fackeln(Kohle), Weizen, Brot, Brot in Kiste, Hausweg; 15 „teil", 10 „offen" |
| R-7 | **Selbstverbesserer-Cron** (stündlich): jeder Fehler → erst Test, dann Fix | läuft; jeder Lauf = 1 Fix + 1 Test + Commit | läuft (Commit `935b4c8`, `4a06e4c`) |

## P1 — Danach: Lücken, die die P0-Primitiven blockieren

| ID | Aufgabe | Fertig-Beweis | Stand |
|---|---|---|---|
| W-1 | **F-175 Beet**: Dirt sammeln (15), Wasserzellen füllen, eggen, pflanzen, Tür zu | 25× `farmland` + `wheat` per RCON; `NEXT-TASK.md` | offen, nächster Welt-Auftrag |
| W-2 | **F-176 Nether-Portal** (nach Beet): Zelle freimachen, Eisen schmelzen, Eimer + Feuerzeug, 13 Güsse, anzünden | 10+ `obsidian` + `nether_portal` RCON | offen, hängt an W-1 |
| W-3 | **F-174 Haustür** geschlossen halten (wird beim Weg nach draußen wieder geöffnet) | RCON `jungle_door[open=false]` | Cron schließt, geht wieder auf |
| W-4 | **F-183 Brücke** über Wasser/Abgrund (Mod, in Arbeit durch Parallel-Agent) | Pfad über Fluss ohne Nasswerden, Test im Pathfinder | in Arbeit (uncommitted) |
| W-5 | **Wasser als Weg/raus aus Wasser** — Bench-Test dafür (Mod-Fix 15.12.) | neuer Bench-Task „raus aus dem Wasser"; 3× grün | Fix deployt, Test fehlt |
| W-6 | **F-186 Kern-Track**: Abstieg Arena→Taiga (t264, Port 25577) | eigene Kante + Gegenprobe `gather_wood spruce_log` | offen |
| W-7 | **`/smelt` generisch** (nicht nur Eisen) → Glas für Fenster (F-010/F-009) | Rezepte Holz/Kohle/Sand/Eisen, Live-Beleg | offen |
| W-8 | **Werkzeug-Kette** Steinwerkzeug/Pickaxe craften + Haltbarkeit (F-058) | Bench-Task „Steinpicke aus Holz+Stein" | teil |
| W-9 | **Kohle finden ohne Wasserfalle** (`find_coal` mit Wasser-Rettung) | Bench-Task Fackeln grün | offen |

## P2 — Später (aber dokumentiert)

| ID | Aufgabe | Fertig-Beweis |
|---|---|---|
| K-1 | Mobs/Überleben (Reflexe: angreifen → kämpfen → weiterarbeiten) | Bench-Task (friedliche Welt: Testmechanik; härter: Skelett) |
| K-2 | Bett + Wolle (F-063/F-064) | Bench-Task „Bett craften + schlafen" |
| K-3 | Tiere füttern / Ernte Zyklus (Weizen ernten, replant) | Bench-Task |
| K-4 | Kisten: bauen, befüllen, leeren, sortieren | Bench-Task erweitert |
| K-5 | Fluss/See überqueren (schwimmbar, ohne Ertrinken) | Bench-Task |
| K-6 | Bau-Makros: „Haus mit Dach/Tür/Fenster" als Plan v2 aus Plänen | Task-Bench „baue Haus" |
| K-7 | `OFFEN.md` aufräumen (79 offene Checkboxen, Doppel wie F-132, Altlasten 11./12.12.) | nur noch offene, priorisierte F-IDs, je mit Beleg |
| K-8 | Web-UI: Aufgabe eingeben → Plan anzeigen (Schritte, Status, Belege) | Screenshot + E2E-Test |

## Geparkt (bewusst nicht anfassen)

- **Politur** (Bewegung, Animationen, Blickführung) → `docs/POLISH-BACKLOG.md` (erst nach Bauen/Farm/Portal)
- **Produkt/Monetarisierung** (Stripe, Recht, Quoten) → `docs/VISION.md`, `docs/MONETIZATION.md` (PO 11.12.: „erst Funktionen")
- **Skalierung/Kontingente** → `docs/VISION.md`

## Historie (nicht mehr aktiv)

- `docs/TODO.md` (08.12., BOT-12/TOK-2/TOK-3 …) — größtenteils umgesetzt/überholt (26.4-Port, 26.4-Server, Web läuft).
- `docs/BACKLOG.md` (Stundenlabor 06.–07.12.) — alte Lab-Szenarien.
- `docs/EPIC-ENDERDRACHE.md` — Phasenplan bis zum Drachen (Ziel dahinter; Reihenfolge = diese Datei).
