# ROADMAP — Ziel, Aufgaben, Status (einzige Aufgabenliste)

**Diese Datei + `docs/HANDBUCH.md` sind die gesamte Projekt-Doku.** Alles andere
wurde am 15.12. geloescht (Altlasten/Dopplungen; Historie in `git log`).
Maschinen-Dateien bleiben: `docs/BENCH.md`, `docs/bench.json` (vom Bench erzeugt),
`docs/waypoints.json`, `docs/decisions-bench.json`, `docs/schemas/`.

## Vision (Kai, 15.12.2026)

**Blockmate: ein Mitspieler, den man auf seinen Server einlaedt.** Er spielt mit und
uebernimmt, worauf man keine Lust hat („bewirtschafte das Feld", „farm mir 1000 Holz").
Er muss das Spiel auch allein durchspielen koennen; das ist eine Faehigkeit, nicht der Zweck.

- **Spielt wie ein echter Spieler:** keine Cheats. Guides, Wikis und Handbuecher lesen ist erlaubt.
- **Reihenfolge:** erst Vanilla. **Mods spaeter** (Mekanism, IndustrialCraft, BuildCraft;
  Beispiel „baue einen Atomreaktor" mit Recherche in Mod-Wiki, Reddit und Mod-Quellcode).
  Entscheidungen fuer Vanilla sollen diesen Weg nicht verbauen.

### Entschieden

| Thema | Entscheidung |
|---|---|
| Faehigkeiten | Viele kleine, einzeln testbare Faehigkeiten („Baum faellen", „Eimer craften") als Skilltree. Das LLM setzt daraus grosse Aufgaben zusammen |
| Planung | Das LLM plant **pro Etappe neu**. Innerhalb einer Etappe laufen die Schritte deterministisch |
| Tests | Low-Level-Tools deterministisch testen, moeglichst ohne grosses Client-/Server-Setup |
| Fortschrittsbalken (README) | Eine Faehigkeit zaehlt ueber **Test + echten Lauf** in einer frischen Welt |
| 100 % Vanilla | Drachen-Run: frische Welt, Auftrag „besiege den Enderdrachen", in einem Run geschafft. Dazu 16 Meisterstuecke (Handel, Redstone, Farmen, Traenke, ...) |
| Version und Welt | Minecraft-Version frei waehlbar; die Welt auf `mc.kai.gg` darf neu generiert werden |

### Stand der Umsetzung

- **Unterbau (entschieden 15.12.):** AltoClef wird der Koerper, unser Gehirn plant darueber.
  Grundlage sind zwei Testlaeufe. Keine grossen Umbauten mehr an Client-Mod und Toolbox.
  Testlauf 1 am 15.12. (AltoClef 0.19, MC 1.21.1, frische Welt, `easy`, `@gamer`, 0 LLM, 1 Lauf):
  Diamanten nach 24 min, Nether nach 35 min, Lohenruten nach 50 min, 14 Enderaugen nach 53 min,
  Festung richtig angepeilt. Danach in Lava gestorben, alles verloren; Drache nicht erreicht,
  nach 72 min und 3 Toden beendet. Schwachpunkt ist das Ueberleben, nicht der Spielablauf:
  Essen wird vom Schild abgebrochen (Ursache belegt, Patch vorhanden), keine Gegenwehr waehrend
  er essen will, keine Routine zum Bergen der Sachen nach dem Tod, kein Schutz der Enderaugen.
  Testlauf 2 am 15.12. (wie Lauf 1, andere Welt, mit Ess-Fix): Diamanten nach 13 min, Nether nach
  22 min, Lohenruten nach 34 min, **im End nach 54 min, bis dahin kein Tod**. 32 Bissen, keiner vom
  Schild abgebrochen. Dann 53 min Drachenkampf ohne Wirkung: Drache am Ende bei 200 von 200 Leben,
  8 Endkristalle standen noch, alle 10 Betten waren nach 11 min verbraucht, kein Bogen dabei. Nach
  40 min war das Essen leer, nach 53 min starb er im Drachenatem. Danach Neustart ohne Sachen und
  Stillstand ab 23:37 (10 min bei 5 Leben, Ursache offen). Schwachpunkt ist jetzt der Drachenkampf.
  Zwei Laeufe in zwei Welten: dass der Ess-Fix den Unterschied macht, ist damit nicht bewiesen.
- **Skilltree, Balken, Testaufbau, Recherche (freigegeben 15.12.):**
  [Entwurf](superpowers/specs/2026-12-15-skilltree-design.md),
  [Plan fuer Schritt 1](superpowers/plans/2026-12-15-skilltree-und-recherche.md).
- **Koerper (Schritt 2, 16.12.):** AltoClef liegt mit Ess-Fix in [`body/`](../body/README.md), dazu Logik-Tests (T1)
  und ein Testlabor mit echtem Spiel (T2), beides in der CI bei jeder Aenderung an `body/`.
  U1.2 im Labor: 16 von 16, mit abgeschaltetem Fix 0 von 6.
  [Plan fuer Schritt 2](superpowers/plans/2026-12-16-koerper-und-labor.md). Als Naechstes Schritt 3, der Drachenkampf.

## Ziel (ZIELBILD der Ausfuehrung)

    Auftrag -> Etappen (LLM) -> je Etappe: Plan v2 (LLM, schema-validiert)
            -> mcdo.py (0 LLM): pre-check -> tun -> verify -> bei Fehler retry/detour/repair
            -> Etappe fertig oder festgefahren: naechste Etappe neu planen (LLM)

**Geschafft heisst:** beliebiger Auftrag -> Etappen -> schema-gueltiger Plan v2 je Etappe ->
innerhalb der Etappe 0 LLM-Zwischenrufe; jeder Tool-Call mit Vorbedingung, Nachbedingung,
Beweis; jeder neue Fehler wird ein dauerhafter Test.

## Priorisierte Aufgaben

### P0 — Jetzt: Fundament „jede Aufgabe, pro Etappe geplant, dazwischen ohne LLM"

| ID | Aufgabe | Fertig-Beweis | Stand |
|---|---|---|---|
| R-1 | **Plan v2 in `mcdo.py`** (`vars`, `after`, `when`/`branch`, `loop`, `decide`, `detour`, `repair`; v1 bleibt) | `scripts/test_mcdo.py` erweitert; Branch/Loop offline + live | Schema da (`docs/schemas/plan_v2.schema.json`), Runner fehlt |
| R-2 | **Zerleger `obtain(item, n)`** — Rezept-/Voraussetzungsgraph (planks→stick→table→pickaxe, smelt, mine) | `obtain("minecraft:torch",2)`, `obtain("minecraft:bread",2)` erzeugen gueltigen Plan v2 (offline) | offen |
| R-3 | **Executor-Eskalation** `retry → detour → repair → replan` (Replan = einziger LLM-Zugriff) | Journal `mcdo.jsonl` zeigt Kette, Test: Fehler → detour greift ohne LLM | offen |
| R-4 | **Task-Bench** (Grossaufgaben) + Zaehler „LLM-Aufrufe nach Plan" | 30-50 Tasks (Sand … Haus mit Bett/Ofen), Erfolg/Dauer/LLM-Aufrufe | offen |
| R-5 | **Planner (pro Etappe)** Aufgabe → Etappen → Plan v2, schema-validiert | 5 Beispiel-Aufgaben → gueltige Plaene, Ausfuehrung mit 0 LLM-Aufrufen | offen |
| R-6 | **100 % einfache Dinge** (Tabelle unten) — Cron fixt stuendlich 1 Aufgabe | 3 volle Bench-Laeufe in Folge gruen | 9/13 (rot: 2 Fackeln/Kohle, 2 Weizen, 2 Brot, Brot in Kiste, Hausweg) |
| R-7 | **Selbstverbesserer-Cron** (stuendlich): jeder Fehler → erst Test, dann Fix | laeuft; 1 Fix + 1 Test + Commit je Lauf | laeuft |

### P1 — Danach: Luecken, die die P0-Primitiven blockieren

| ID | Aufgabe | Fertig-Beweis | Stand |
|---|---|---|---|
| W-1 | **F-175 Beet** (naechster Welt-Auftrag, Details unten) | 25x `farmland` + `wheat` per RCON | offen |
| W-2 | **F-176 Nether-Portal** (nach Beet) | 10+ `obsidian` + `nether_portal` RCON | offen |
| W-3 | **F-174 Haustuer** geschlossen halten | RCON `jungle_door[open=false]` | Cron schliesst, geht wieder auf |
| W-4 | **F-183 Bruecke** ueber Wasser/Abgrund (Mod, Parallel-Agent) | Pfad ueber Fluss ohne Nasswerden, Test im Pathfinder | in Arbeit |
| W-5 | **Wasser-Test** (raus aus Wasser, Mod-Fix 15.12.) als Bench-Task | neuer Bench-Task, 3x gruen | Fix deployt, Test fehlt |
| W-6 | **F-186 Kern-Track**: Abstieg Arena→Taiga (t264, Port 25577) | eigene Kante + `gather_wood spruce_log` | offen |
| W-7 | **`/smelt` generisch** (nicht nur Eisen) → Glas fuer Fenster | Rezepte Holz/Kohle/Sand/Eisen, Live-Beleg | offen |
| W-8 | **Werkzeug-Kette** Steinpicke/Haltbarkeit (F-058) | Bench-Task „Steinpicke" | teil |
| W-9 | **Kohle finden ohne Wasserfalle** (`find_coal`) | Bench-Task Fackeln gruen | offen |

### P2 — Spaeter

| ID | Aufgabe | Fertig-Beweis |
|---|---|---|
| K-1 | Mobs/Ueberleben (Reflexe: angreifen → kaempfen → weiterarbeiten) | Bench-Task (friedliche Welt: Mechanik; haerter: Skelett) |
| K-2 | Bett + Wolle (F-063/F-064) | Bench-Task „Bett craften + schlafen" |
| K-3 | Tiere fuettern / Erntzyklus (Weizen ernten, replant) | Bench-Task |
| K-4 | Kisten: bauen, fuellen, leeren, sortieren | Bench-Task erweitert |
| K-5 | Fluss/See ueberqueren (schwimmbar, ohne Ertrinken) | Bench-Task |
| K-6 | Bau-Makros: „Haus mit Dach/Tuer/Fenster" als Plan v2 | Task-Bench „baue Haus" |
| K-7 | `OFFEN`-Liste (unten) durchgehen: Altlasten nur mit Beleg schliessen | jede Zeile geprueft/entfernt |
| K-8 | Web-UI: Aufgabe eingeben → Plan anzeigen (Schritte, Status, Belege) | E2E-Test |

### Geparkt (bewusst nicht anfassen)

- **Politur** (Bewegung, Animationen, Blickfuehrung) — erst nach Bauen/Farm/Portal
- **Produkt/Monetarisierung** (Stripe, Recht, Quoten) — PO 11.12.: „erst Funktionen"
- **Skalierung/Kontingente**

## Simple Things — Messlatte „100 % einfache Dinge"

> Gilt nur noch fuer den bisherigen Client-Mod. Der Fortschritt steht jetzt im Skilltree: [README](../README.md#fortschritt),
> [Vanilla](skilltree/vanilla.md), [Ueberleben](skilltree/ueberleben.md), [Blockmate](skilltree/blockmate.md).

| # | Bereich | Aufgabe | Bench | Status |
|---|---|---|---|---|
| 1 | lesen | Zustand + Inventar lesen | 1 | ✅ |
| 2 | sammeln | 3 Sand abbauen | 2 | ✅ |
| 3 | sammeln | 2 Holz abbauen | 3 | ✅ |
| 4 | craften | Bretter (Stamm -> Planken, richtige Sorte) | 4 | ✅ |
| 5 | craften | Stöcke | 5 | ✅ |
| 6 | craften | Werkbank (auch ohne Tisch in der Naehe) | 6 | ✅ |
| 7 | craften | Fackeln (Kohle selbst finden) | 7 | ✅ |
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

Definition: jede Zeile hat eine deterministische Bench-Aufgabe; 3 volle Bench-Laeufe
hintereinander gruen; kein manueller Admin-TP noetig.

## Naechster Schritt (Welt) — Stand 15.12. 21:57, Bot 23:48 im Wasser

- F-175 Beet (P1): Naechster Welt-Auftrag.
- F-179 (P1): Bot steht im Wasser (23:48: pos 691.7/62/-505.3, detail "im Wasser fest: Ufer nicht erreichbar") — Ausstieg blockiert Eggen/Pflanzen.
- 15.12. 23:59 Cron (F-175): Ausstieg aus Wasser bei 691.7/62/-505.3 versucht, Beet-Fuellung NICHT begonnen. Belegt per /block: Dirt-Stufen 690/62/-505 + 690/63/-505 placed, Dirt 692/63/-505 abgebaut (air), Grass-Decke 691/64/-507 abgebaut (air, Drop dirt +1). Danach Bot eingefroren in detail="walking 0.8 blocks to (691.5, 63.0, -506.5)" (pos 691.70/62.20/-505.70 unveraendert ueber >60 s, auch nach /stop+/goto+/move) — naechster Lauf: erst diesen Approach-Stuck loesen (ggf. Mine-Job abbrechen/Client pruefen), dann Beet-Zellen fuellen. Quelle 676/64/-483 bleibt geschlossen (21:57-Beweis), Tuer bleibt zu.
- F-178 (P0): Ertrinkungstod 04:19, Inventar weg.
- Danach: F-176 Nether-Portal (641/-54/-493).

<!-- next-task:start -->
**F-175 Beet (P1)** — Quelle geschlossen, Beet-Fuellung offen (Stand 15.12. 21:57, RCON/field_map): Beet y63 x675..679/z-481..-477: 8 `farmland`, 1 `dirt` (677/-479), 1 `grass_block` (678/-481), 15 `air`, 0 `water`; y64 0 `wheat`.

Erledigt 21:57: Wasserquelle `676/64/-483` mit `dirt` y62+y63+y64 geschlossen; Beweis `execute if block 676 64 -483 minecraft:dirt` = Test passed, `… minecraft:water[level=0]` = Test failed.

1. 15 Zellen auf y63 mit `dirt` fuellen: 676/-481, 677/-481, 675/-480, 676/-480, 677/-480, 678/-480, 675/-479, 676/-479, 678/-479, 679/-479, 676/-478, 677/-478, 677/-477, 678/-477, 679/-477 (677/-479 ist schon `dirt`).
2. Ranken auf 675/64/-481 und 679/64/-481 entfernen; von Beet-Mitte 677/63/-479 eggen (`wooden_hoe` per `/hotbar`), nicht auf Farmland `/goto`en.
3. Reifen Weizen 676/64/-477 (`age=7`) ernten, Samen pflanzen.
4. Blockiert solange der Bot nicht am Beet steht (F-179: 23:48 im Wasser, 691.7/62/-505.3).

Beweis: 25x `execute if block <x> 63 <z> minecraft:farmland` = Test passed; `wheat` je bepflanzter Zelle; Tuer zu (`677 64 -488 minecraft:jungle_door[open=false]` = Test passed).
<!-- next-task:end -->

## Offene Befunde (Auswahl, Stand 15.12.)
- F-175 (15.12. 21:57 RCON): Wasserquelle `676/64/-483` geschlossen (bottom-up `dirt` y62+y63+y64, Inventar dirt 39→36); `execute if block 676 64 -483 minecraft:dirt` = Test passed, `… minecraft:water[level=0]` = Test failed; Beet y63 danach 0 `water` (field_map: 8 farmland / 1 dirt / 1 grass_block / 15 air statt 14 water um 21:47). Beet-Fuellung (15 Zellen) + Eggen/Pflanzen offen. Tuer zu (Test passed).

Altbestand aus 11.-15.12.: bei Bearbeitung zuerst pruefen, ob noch reproduzierbar
(viele sind laengst gefixt, aber nie abgehakt). Format: `- [ ] **F-NNN** (Prio Datum) Titel [Koordinaten]`.

- [ ] **F-134** (P1) portal_dig.py grub die erste Zelle gar nicht: /move antwortet ok:true und läuft als Pfad weiter (/state.path=16), der Bot stand 30 Blöcke weg — und /mine antwortet aus di [647/20/-494]
- [ ] **F-132** (P1) Jeder Craft mit cobblestone wird serverseitig verworfen: der Client füllt Grid und Ergebnis-Slot und zählt die Klicks, das Server-Inventar bleibt aber unverändert — der z [675/64/-493, 1/2/3, 58/61/15]
- [ ] **F-096** (P1) Der 242-Zellen-Grabplan aus F-095 hatte keinen Ausführer: portal_access.py rechnet die Zellen, aber kein Skript hat sie gestellt, gemint und per RCON belegt — der nächste
- [ ] **F-095** (P1) Der Guss-Test (F-088/F-092) ist eine Etappe zu früh geplant: die Standzelle 642/−54/−492 ist noch Fels — der 60-Zellen-Aufstellraum wurde nie gegraben, ein Client-Lauf wü
- [ ] **F-092** (P1) Die portable Wasser-Mechanik des Guss-Plans ist reine Rechnung: sie trägt nur, wenn /bucket/empty das Wasser so setzt, dass es NICHT in die Lavazelle selbst läuft — im Sp [672/62/-493]
- [ ] **F-088** (P1) Der Guss-Plan ist geometrisch nicht ausführbar: alle 14 Rahmenzellen liegen hinter der Gangwand x=640 — aus der Standzelle 641/−54/−492 ist keine einzige Zelle sichtbar; 
- [ ] **F-063** (P2) Bett fehlt (einziger offener Einrichtungs-Punkt im Haus) — und Wolle ist 243 Blöcke entfernt: im 96er-Radius um die Basis lebt kein passives Tier, das nächste Plains-Biom
- [ ] **F-064** (P1) Der Weg zum Dorf-Bett (F-063) ist als Luftlinie durch ein Gewässer blockiert — Umweg oder Brücke sind unvermessen. Befund 12.12. 11:20 (RCON, echte Läufe, Client aus): 63 [612/620/624, 576/77/16]
- [ ] **F-048** (P0) Der Client kommt seit 19:22 nicht mehr auf den Server — der Microsoft-Access-Token ist abgelaufen (kein Mod-Fehler). Befund 11.12. 19:22–19:29 (journald + Serverlog pils 
- [ ] **F-053** (P1) ms_login.py startete den Device-Code gar nicht — falsche Authority für den öffentlichen Xbox-Client; der Morgen-Fix des Menschen wäre sofort gescheitert. Befund 11.12. 23
- [ ] **F-057** (P2) Beet ist real 20 Weizen statt 24 — vier Zellen des dokumentierten 5×5-Felds tragen keine Pflanze, drei davon sind nie Farmland gewesen. Befund 12.12. 01:55 (RCON-Raster x [676/678/679, 675/677/678]
- [ ] **F-058** (P1) Das einzige Werkzeug für den 85-Block-Abstieg ist praktisch verbraucht: wooden_pickaxe mit Schaden 57 von 59 — der Client-Lauf würde nach 2 Blöcken ohne Hacke dastehen. U [0/1/2, 675/64/-493, 673/62/-488]
- [ ] **F-051** (P1) Die Tiefenseen mit ≥10 Lavaquellen sind vollständig von Stein umschlossen — ohne gegrabenen Zugang gibt es keinen Standplatz, also keinen Guss. Befund 11.12. 22:36 (RCON)
- [ ] **F-052** (P1) Die Lufttasche aus F-051 hat Lava als Boden — im vermessenen Fenster gibt es keinen trockenen Standplatz am Tiefensee. Befund 11.12. 23:20–23:25 (RCON, echte Läufe): Fens [651/31/-493, 663/57/-488, 656/-8/-467]
- [ ] **F-056** (P1) Der Guss-Plan rechnet mit 10 Eimern, im Inventar liegt genau einer — 10 Güsse kosten 30 Eisen oder 10 Pendelfahrten, beides ist nicht eingeplant. Befund 12.12. 00:52 (Rec [650/28/-493]
- [ ] **F-045** (P1) /bucket/empty kann nur Wasser ausgießen — Lava gießen ist im Mod unmöglich, der Guss-Plan (F-043) ist damit nicht ausführbar. Befund 11.12. 19:29 (echter Lauf): mit lava_ [7/32/-492, 650/28/-493, 657/-8/-468]
- [ ] **F-046** (P1) /bucket/empty leert in eine Nachbarzelle statt in die angeforderte — Wasser lief in die Lavakammer und hat die einzige Quelle zu Obsidian gemacht. Befund 11.12. 19:31 (RC [651/32/-493, 651/31/-493]
- [ ] **F-047** (P2) /bucket/fill reicht nicht bis zur Lava: 4,4 Blöcke = zu weit weg. Beleg 19:28: Bot 651.30/31/-492.5, Quelle 650/28/-493 (Distanz ~3,3 horizontal, 3 y) → {"ok":false,"deta [30/31/-492, 650/28/-493, 651/30/-493]
- [ ] **F-043** (P1) Obsidian ist mit dem vorhandenen Werkzeug nicht abbaubar — der Portalrahmen kann nicht „gebaut" werden, nur vor Ort gegossen. Befund 11.12. 18:50: beste Werkzeuge sind wo [650/28/-493, 650/29/-493]
- [ ] **F-044** (P1) Obsidian-Vorrat fehlt: der y28-Pool hat genau 1 Lavaquelle — für einen 10-Zellen-Rahmen braucht es den tiefen Lavasee (y−8), und der ist noch nicht erschlossen. Befund 11 [650/28/-493, 657/-8/-468, 651/31/-493]
- [ ] **F-040** (P1) Wasserzelle über einer Sandzelle lässt sich nicht trockenlegen — der Teich fließt sofort nach; Sand nur unter Wasser erreichbar. Beleg 11.12. 17:18: /bucket/fill 685/62/- [685/62/-502, 685/61/-502]
- [ ] **F-037** (P2) Drop eines abgebauten Blocks bleibt im Block darunter stecken und ist nicht einsammelbar. Beleg 11.12. 15:31: nach /mine 681/64/-486 (Block auf Gras) liegt die Item-Entit [681/64/-486, 681/63/-486]
- [ ] **F-035** (P1) Bei den F-034-Tests wurden zwei Südwandzellen Luft — Ursache offen (F-023-Klasse). Zeitlinie: bauabnahme --box 674 63 -494 680 67 -488 meldete 15:05 „Wände dicht: 0 offen [679/64/-488, 679/65/-488, 679/64/-487]
- [ ] **F-030** (P2) /state kehrt nie auf idle zurück — safe_restart.sh verweigerte deshalb Deploys. Beleg 11.12. 13:52: Mod setzt lastDetail = "idle" nur beim Join (ConnectorClient:1575); na
- [ ] **F-021** (P1) Haustür war verschwunden (beide Türzellen Luft), Ursache offen. Befund 11.12. 12:22: bauabnahme meldete „Wände dicht: 677/64/-488 + 677/65/-488" rot, „Tür 2 hoch: 0 Türsp [677/64/-488, 677/65/-488]
- [ ] **F-023** (P1) /goto//mine greifen fremde Zellen an — Ostwand und Ufer beschädigt. Zwei belegte Fälle: (a) nach /goto 688 64 -511 meldete /state detail: digging 680,64,-490; die Ostwand [680/64/-490, 680/65/-490, 679/64/-490]
- [ ] **F-024** (P1) Sand am Teichufer ist Wasserfalle — 0 Sand, Drops weg. /mine 690/62/-510 und 690/62/-511 (trockene Strandzellen, y63 Luft) → beide Zellen danach minecraft:water (RCON), I [690/62/-510, 690/62/-511]
- [ ] **F-025** (P1) RCON aus dem Cron-Kontext nicht erreichbar; Env-Namen passen nicht zu scripts/rcon.py. Befund 11.12. 12:46: 100.72.111.97:25575 (Wert aus ~/.secrets/aibrain-mc.env) → „Co
- [ ] **F-027** (P2) /goto antwortet ok:true, bevor der Bot ankommt; /mine direkt danach läuft ins Leere. Beleg 13:0x: /goto 676 64 -493 → {"ok":true}, /mine 677 65 -494 → {"ok":true}, die Ze
- [ ] **F-017** (P1) Client startet viel zu oft neu — 33 Neustarts am 11.12. alone. journalctl -u aibrain-client | grep -c "Started aibrain-client" = 33, mit Crash-Schleifen um 00:18–00:26 (f
- [ ] **F-016** (P0) Dienst-Restart wirkt wie ein Teleport. Belegt 11.12.: Client-Restart um 11:55 und 12:03 (Jar-Deploy im Lauf 11:53), Position vor/nach identisch 678.50/64/-491.50 — der Bo [50/64/-491, 79/64/-490]
- [ ] **F-014** (P0) Einrichtung fehlt, Ofen steckt im Boden. Haus 674/63/-494 … 680/67/-488: furnace steht auf 675/63/-491 in der Bodenebene (Kai: „kein Ofen, der im Boden steckt"), Truhe, W [674/63/-494, 680/67/-488, 675/63/-491]
- [ ] **F-009** (P0) Haus ist außen ein Haus, innen eine Baustelle (Kai 11.12.: „keine Fenster, kein Boden, random 2 Blöcke an der Decke"). Box 674/63/-494 … 680/67/-488. Befund (bauabnahme.p [674/63/-494, 680/67/-488, 675/66/-491]
- [ ] **F-010** (P1) /smelt kann nur Eisen — Glas für die Fenster (F-009) ist unbaubar. ConnectorClient.planSmelt liest fest minecraft:raw_iron (Slot 0) und minecraft:coal (Slot 1); ein item= [685/62/-502, 679/57/-462, 679/64/-492]
- [ ] **F-015** (P1) /hotbar und /place melden ok:true, während die Server-Hand leer ist. Nach mehreren /place in Folge (Boden/Wand) meldete /hotbar?item=…&slot=0 moved:true, /place je {"ok": [680/64/-493, 680/65/-493, 675/63/-491]
- [ ] **F-011** (P2) Eigener Schaden: 1-breite Treppe bei 671/-490…-483 bis y56 und angeschnittenes Wasser-Pocket. Beim Steinholen für den Boden hat scripts/stairs.sh (bzw. Mod-/goto, das dur [671/62/-490, 671/61/-489, 671/60/-488]
- [ ] **F-013** (P1) /mine auf unerreichbares Ziel gräbt fremde Blöcke. /mine?x=675&y=66&z=-491 (Deckenkante innen, 3 Blöcke über dem Bot) lief los und meldete digging 674,64,-490 — die Westw [677/63/-489]
- [ ] **F-008** (P1) Wasser ist für den Planer kein Weg — obwohl der Client schwimmen kann. Terrain.java:50 (jede FluidState → kein Boden) und Pathfinder.walkable (Pathfinder.java:206/213) we [672/62/-489, 674/63/-490]
- [ ] **F-003** (P1) /scan liefert Untergrund zuerst. scripts/flint_hunt.py nahm die 24 nächsten Kies-Treffer → 11× no path, 0 Kies. Höhenfilter y >= Oberfläche fehlt. Quelle: NACHT-LOG 10:19
- [ ] **F-004** (P1) Kein Weg aus dem Tunnel. Bot strandet bei 669/56/-474; echte Treppe bauen, tp ist nur Notnagel. Quelle: NACHT-LOG 10:19. Beleg 11.12. 14:21 (neuer Tunnel 700…698 / y57 /  [669/56/-474]
- [ ] **F-005** (P2) Kies am Ufer ist eine Falle — nach dem Abbau läuft Wasser nach (RCON: Zelle liest minecraft:water). Nächste Quelle: Reihe z−465 (Erde dahinter) oder Binnenland. Quelle: N
- [ ] **F-006** (P1) Nether-Portal: nichts. Kein Obsidian, kein Feuerzeug, BAUKASTEN §4 hängt. Beweis: /inventory → obsidian: 0, flint_and_steel: 0 (11.12.). Quelle: Morgenbericht 11.12. Stan [650/28/-493, 649/28/-493, 650/29/-493]
- [ ] **F-019** (P1) Live-Log zeigt noch nicht die LLM-/Tool-Spur der Hermes-Cronläufe. /logs speist sich aus state/agent-*.jsonl (Client-Agent connector_agent.py), state/motion-*.jsonl, stat
- [ ] **F-020** (P2) Web-Agent-Läufe scheitern teils mit „Connection refused". Im Live-Log stehen [tool] get_block … {'error': '<urlopen error [Errno 111] Connection refused>'} — der Agent sp
- [ ] **F-041** (P2) Der Schutz eigener Bauten (Terrain.OWN_BLOCKS) lebt nur im Client-Prozess — nach jedem Restart sind nur noch die Blocktypen geschützt. Beleg 11.12. 17:58: die Ostwand-Fli
- [ ] **F-144** (P0) Bot in der eigenen Lava-Gusszelle verbrannt — Inventar verloren (13.12. 16:27). Befund: nach dem Lavaguss in 640/-54/-493 lief die Quelle in die Nachbarzelle 641/-54/-493 [640/-54/-493, 641/-54/-493]
- [ ] **F-143** (P1) pourFace() zielte exakt auf die Blockgrenze → „keine Flaeche fuer den Guss" für jede Richtung. Befund 13.12. 16:22: /bucket/empty 640 -54 -493 4× {"ok":false,"detail":"ke
- [ ] **F-145** (P2) /bucket/fill|empty antwortet {"error":"timeout"}, obwohl die Aktion durchgeht. Beleg 13.12. 16:22/16:26: Antwort {"error":"timeout"} (onClientThread-Timeout), danach Serv
- [ ] **F-146** (P1) /mine antwortet ok:true, baut aber nichts ab, wenn das Ziel außer Reichweite liegt. Beleg 13.12. 17:05 (echte Welt, :18799, RCON 100.72.111.97:25575): 9 Zellen je {"ok":t [680/69/-487, 671/68/-488, 671/67/-487]
- [ ] **F-147** (P2) Holz-Stellplatzsuche scheitert an schwebenden Kronen; Stämme an der Basis sind bis y63 abgetragen (680/63/-487 = air). 152 jungle_log-Treffer im 24er-Radius sind Kronenre [680/63/-487, 671/63/-487, 671/67/-487]
- [ ] **F-148** (P1) Bot bleibt „onGround" auf Luft stehen; /goto findet keinen Pfad (stuck … no progress). Beleg 13.12. 17:19 (:18799, RCON): nach /mine 637 -59 -467 (Standfläche weg) meldet [636/-59/-467, 636/-60/-467]
- [ ] **F-149** (P2) Client-/scan und /block sind nach Abbauten stale — nur RCON ist Wahrheit. Beleg 13.12. 17:06–17:10: /scan block=minecraft:jungle_log radius=32 meldete 340 Treffer (6 Säul [670/67/-487, 671/67/-488]
- [ ] **F-150** (P1) Nach jeder Bucket-Aktion startet der Mod einen alten Laufweg neu — der Bot läuft während des Gusses aus der Standzelle weg (Richtung 640.5/-53/-492.5). Beleg 13.12. 17:41 [5/-53/-492, 640/-54/-491]
- [ ] **F-151** (P1) Wasser aus einem Eimer flutet den ganzen Aufstellraum; ein Guss braucht zwingend „Quelle wieder aufnehmen" (/bucket/fill), sonst steht die Rahmenzelle unter Wasser und La [644/-54/-492, 642/-55/-492, 640/-53/-492]
- [ ] **F-152** (P1) Wasser im Aufstellraum läuft durch den offenen Schacht in die Lava-Ebene und versiegelt dort Quellen. Beleg 13.12. 18:20–18:32: ein Wasser-Depot bei 642/-54/-492 (Quelle) [642/-54/-492, 642/-55/-492, 643/-55/-491]
- [ ] **F-153** (P1) /bucket/fill ist aus der Diagonale nicht möglich: der Mod zielt die Blockmitte an (kein Raycast), Vanilla trifft den festen Block darüber. Beleg 13.12. 18:22–18:30: /buck [642/-54/-492, 643/-55/-491, 643/-54/-491]
- [ ] **F-154** (P1) /mine meldet Erfolg ohne Wirkung, wenn kein Pickel in der Hand liegt. Live 13.12. 18:41: Hand = 10 gravel (RCON SelectedItem), Ziel 648/-55/-501 deepslate; /mine → Antwor [648/-55/-501]
- [ ] **F-155** (P2) /move hebt den Bot beim Auto-Graben 2 Blöcke über die Zielebene und lässt ihn dort stuck. Live: /move 648.5/-54/-500.5 aus 647.5/-54/-492.1 → /state [648.45,-50.88,-493.7 [5/-54/-500, 5/-54/-492, 648/-53/-494]
- [ ] **F-156** (P1) Über dem Erz-Cluster 653/-60/-490 + 654/-60/-491 steht Lava — von oben graben ist eine Todesfalle. Befund (RCON 13.12. 19:05): execute if block 653 -57 -491 minecraft:lav [653/-60/-490, 654/-60/-491, 656/-59/-512]
- [ ] **F-157** (P2) Aus dem tiefen Erz-Gang gibt es keinen Weg zurück (Klasse F-004). Befund (13.12. 19:08): GET /goto?x=677&y=64&z=-491 von 652.15/-57/-500.5 → {"ok":true} und danach /state [15/-57/-500, 5/64/-491]
- [ ] **F-158** (P1) /bucket/fill an der Lava geht nur von *senkrecht oben* — und dort ist der Schacht eine Todesfalle. Befund (13.12. 19:29, RCON): Schacht 641/-55/-491 (deepslate) freigeleg [641/-55/-491, 641/-56/-491, 642/-55/-492]
- [ ] **F-159** (P2) Wasserdepot im Gussraum: eine Quelle wandert 2 Zellen weit bis an den Lavaschacht (F-152 live bestätigt). Befund (13.12. 19:25, RCON): Quelle 643/-55/-492 (Bot stand in d [643/-55/-492, 642/-55/-492, 641/-55/-492]
- [ ] **F-161** (P0 13.12. 20:01) Treppen-Abbau direkt neben einer Lavaquelle: die Quelle läuft in die frische Zelle, der Bot fällt hinein — dritte Inventar-Wipe des Tages. Befund (belegt): scripts/deep_o [-59/-60/-492, 649/-55/-492, 649/-56/-492]
- [ ] **F-162** (P1 13.12. 20:30) Holz-Vorrat an der Basis: 369 jungle_log im Radius, aber fast nur unerreichbare Kronen. /scan?block=minecraft:jungle_log&radius=48&limit=32&y0=60&y1=75 → count 647; niedr [691/65/-493, 687/65/-493]
- [ ] **F-163** (P1 13.12. 20:29) toolchain.ensure_table() craftet einen neuen Tisch, statt den vorhandenen zu suchen — kostet 4 Planks (hier das ganze Eichenholz). Live: Tisch stand bei 688/66/-489, Bot  [688/66/-489, 5/67/-489, 697/64/-495]
- [ ] **F-164** (P2 13.12. 20:35) Drops gehen verloren, wenn /move in die abgebaute Zelle scheitert. Von 7 abgebauten stone (RCON alle air) kamen nur 4 cobblestone ins Inventar; /move in die Zellen meldet
- [ ] **F-165** (P0 13.12. 20:55) Kopf-Zelle über einer Lavaquelle: deep_ore.py prüft nur die Seiten der Laufzelle (F-161-Fix), nicht die Zelle über der Kopfzelle. Live: Korridor y−60 bis 653/-60/-491; do [653/-60/-491, 653/-59/-491, 653/-58/-491]
- [ ] **F-166** (P1 13.12. 21:00) Korridor-Ebene y−54 auf z−501 ist ab x635 ein Lavasee. RCON-Maske x623…647 / z−501 / y−54: Luft über Lava in 635…638 (Boden dort lava), x623…634 und x639…647 sind fest mi [621/-54/-502, 622/-54/-501]
- [ ] **F-168** (P1 13.12. 21:50) toolchain.ensure_wood() läuft nie zu einem Baum: ein /scan-Treffer in der Krone (y≥68) genügt, damit find_block() truthy ist und seek_wood() übersprungen wird; /job skipp [683/69/-501]
- [ ] **F-169** (P2 13.12. 21:52) /mine auf 705/66/-480 antwortete {"ok":true}, der Block blieb stehen (/scan danach unverändert 4 oak_log in 705/66…69/-480) — Distanz ~4,8, Blick diagonal nach oben. Klas [705/66/-480, 5/63/-479, 705/67/-480]
- [ ] **F-170** (P1 13.12. 22:00) Der Wassersee am Eichenstamm (702…704 / y62 / -478…-481, RCON-Box 24 water) fängt den Bot: /move lief hinein, danach state.detail = "im Wasser: raus zu 705,63,-481" und d [702/63/-478]
- [ ] **F-171** (P1 13.12. 22:12) Der Server verweigert Abbaupakete auf 705/61/-481 und 705/62/-481 (client-seitig Luft, dann „failed: block restored"), während 706/62/-480 direkt daneben normal abgebaut  [705/61/-481, 705/62/-481, 706/62/-480]
- [ ] **F-172** (P1 13.12. 22:27) Ein alter /goto-Job läuft nach tp und /stop weiter. Live: nach tp SuperAnii 679.5 64 -486.5 stand state.detail sofort wieder auf walking 13.1 blocks to (695.5, 63, -487.5
- [ ] **F-173** (P2 13.12. 22:27) /mine antwortet {"ok":true} ohne Wirkung, solange der Bot noch läuft. Live: 10 /mine-Aufrufe (Treppenstufen 694/64…60/-479…-483) meldeten alle ok:true, RCON fand danach k
- [ ] **F-174** (P1 14.12. 06:05) Die Haustür ist weg: beide Türzellen 677/64/-488 + 677/65/-488 sind air, der Rahmen (677/63 und 677/66) steht. bauabnahme.py fällt deshalb auf „Ergebnis: 2 Regel(n) verle [677/64/-488, 677/65/-488, 676/64/-487]
- [ ] **F-175** (P1 14.12. 06:08) Das Beet ist leer und zur Hälfte zertrampelt: auf x675…679 / z−481…−477 / y63 sind nur noch 15 von 24 Zellen farmland, 8 Zellen grass_block (675/−478, 675/−477, 676/−477, [677/63/-479, 675/63/-481, 679/63/-478]
- [ ] **F-176** (P1 14.12. 06:12) Nether-Portal: Rahmen 1/14 Obsidian, 0 nether_portal-Blöcke — und der Nachtlauf (13.12. 22:27 → 14.12. 04:27) hat am Portal nichts gebaut: die Commits sind ausschließlich [640/-54/-493, 642/-56/-492, 643/-56/-491]
- [ ] **F-177** (P2 14.12. 06:15) Die neue generische Werkzeugschicht hat den Bench nicht besser gemacht: 13 Aufgaben, 6/13 (02:26) → 5/13 (04:27). Rot sind weiter „2 Holz abbauen" (kein Baum), „Bretter/W
- [ ] **F-178** (P0 15.12. 04:19) Der Bot ist im Wasser ertrunken (712/61/-483), komplettes Inventar weg — RCON-Inventar nur noch `sand: 10`, `keep_inventory=false`, Drops nach 2h45m despawned; Ursache des Wasserwegs unbelegt. [712/61/-483]
- [ ] **F-179** (P1 15.12. 06:04) Bot stand 06:03 im Wasser (719.94/62.2..62.9/-484.33, onGround=false, detail="Halt: Abgrund, Wasser oder Lava voraus"), kein Ausstieg (Klasse F-170), wenige Bloecke neben der Todesstelle F-178. [719/62/-484]
- [ ] **F-186** (P1 15.12. 22:07 Kern-Track) Abstieg Arena→Taiga (t264) mit v5-Jar live GEPRUEFT, weiter BLOCKED: `aibrain goto 935 62 850` von 942,90,838 → „search budget exhausted after 120000 nodes (31 blocks to the goal)“, tried=[direct,budget_retry,waypoints,digout]; Langziel 930,62,850 endet nach 12 Beinen bei 948,90,832 (38 Blöcke). RCON-Belege: Arena-Westkante x940 Bedrock y89 bis hierher, x939/90/850=air; 935/62/850=minecraft:water (Ziel im Wasser, kein Standplatz). Klippen-Fallkante (Navigator.fallCost/WalkTask-Fixes) greift live noch nicht — Planner exploriert die Plateau-Flaeche statt der Fallkante. [935/62/850]
- [ ] **F-187** (P1 15.12. 22:07) Fall-in-Wasser muss Planer-Kante mit Land-Ausstieg sein: Zielpruefung vor Budget-Suche (Ziel im Wasser → naechstes trockenes Landziel westlich waehlen), Fallkante x940→Wasser z≤855 explizit als Etappenziel ansteuern statt 120k-Knoten-Suche auf der Arena. Place/Pillar bleibt Fallback fuer versiegelte Mauern (z860–900 fester Seegrund). [940/62/855]
- [x] **F-189** (P0 16.12. 00:43) Holz-Tasks zaehlten nur 4 von 8 Holzsorten (oak/jungle/birch/spruce), und `t_craft("oak_planks")` bog auf `available_planks()` um, das auch eine Sorte ohne vorhandenen Stamm waehlte (`fehlt: minecraft:oak_log`). Fix: `bench_tasks.py` leitet Holz-/Bretter-Listen aus `tb.LOGS` ab (alle 8 Sorten); `toolbox.py` biegt nur auf eine Sorte mit echtem Stamm im Inventar um. Beleg: Bench 3 OK 20.0s (3/2 jungle), Bench 4 OK 4.1s (Planks 0->4, jungle_planks); test_toolbox_w2 6/6, test_mcdo 6/6.
- [x] **F-188** (P2 15.12. 23:04) `t_get_seeds` lief fuer jeden Grass-Halm 20 Bloecke weit mit 8s-Timeout an (10 Gras in 120s -> 1 Same, Bench 8 FAIL 159.8s) und der Weizen-Fallback brach nach dem ersten Fehlschlag ab. Fix: Bueschel in Griffweite in einem Halt abraeumen + Drops gezielt abholen, distanzabhaengiger Approach-Timeout, Fallback mit `tried`-Set; `t_make_farm` pflanzt was es hat statt bei 1 Same aufzugeben. Beleg: `t_get_seeds(10)` 97s 18 Gras + 1 Weizen -> 4 Samen, Bench 8 OK 43.2s.

## Historie

Alte Doku (HANDOVER, BACKLOG, LEARNINGS, KNACHT-LOG, stories/, web/, research/, VISION,
MONETIZATION, LEGAL, CURRICULUM, KNOWN_ISSUES, BAUORDNUNG, BAUKASTEN, ...) wurde am
15.12.2026 geloescht — vollstaendig in `git log -- docs/`. Kernwissen steht in
`docs/HANDBUCH.md`.
