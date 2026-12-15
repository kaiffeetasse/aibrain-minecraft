# BOT-12 · Beharrlichkeit: Aufgabe erfüllen statt „no path"

| Feld | Wert |
|---|---|
| **Epic** | BOT – Robustheit des Server-Bots |
| **Priorität** | **P0** (Produktregel: ein akzeptierter Auftrag wird erfüllt) |
| **Horizont** | H1 |
| **Aufwand** | M (2–3 Tage) |
| **Abhängig von** | BOT-5 (weite Ziele), TOK-2 (Skills), CMP-13 (Wissensquelle) |
| **Quelle** | Projektinhaber 2026-12-08: „bei 'no path … budget exhausted' soll er länger strategischer suchen … der Agent MUSS die Aufgaben erfüllen" |
| **Status** | **in Arbeit (2026-12-10 18:15)** — Eskalationsleiter Stufe 1–3 + Befreiungsstufe (`digout`) in `Navigator.ladder`, Etappen-Budget für das Graben reserviert; 223 Unit-Tests grün; live auf 26.4 (RCON 25577): Bot in einem 118×118-Becken (6 Blöcke hoher Rand) → `strategies [direct,budget_retry,waypoints,digout]`, 2 Randblöcke gegraben (per RCON als `air` geprüft), `arrived:true` bei 620,90,500. AC1/AC2/AC3/AC5 belegt (AC3 live 2026-12-15, s. u.); AC4-Code umgesetzt + live teilbelegt 2026-12-15 (Wissensstufe + Exaktfilter, s. u.); der LLM-Auftrag „fäll 10 Fichten" auf `mc.kai.gg` als End-to-End-Beweis bleibt offen. Neu gefunden: auf der schwebenden Spawn-Plattform (600,101,600) kann der Bot gar nicht loslaufen — jede Kante ist ein >3-Block-Fall, `digout` hilft dort nicht (eigener Punkt, s. HANDOVER). |

## User Story

Als Spieler will ich, dass der Agent einen angenommenen Auftrag **erfüllt** — auch wenn der erste
Pfad scheitert. Statt „no path" soll er das Budget erhöhen, das Ziel in Etappen zerlegen, Umwege
gehen, im Wiki nach Fundorten suchen und in die vielversprechendste Richtung weiterarbeiten.

## Ausgangslage (Ist-Zustand, belegt)

- `Navigator` plant mit `DEFAULT_NODES = 6000` (`src/main/java/gg/kai/aibrain/bot/Navigator.java:30`).
  Ist das Budget erschöpft, endet der Lauf mit `no path … search budget exhausted` — der Auftrag gilt
  als gescheitert, obwohl das Ziel erreichbar wäre.
- Live-Beleg 2026-12-08 auf `mc.kai.gg`: Auftrag „Geh zu einem Wald und fälle 10 Fichten" endete nach
  mehreren `arrived=false`-Läufen; der Bot hatte unterwegs 25 Sand abgebaut und gab dann auf, obwohl
  ein Wald in Reichweite lag.
- Der Agent hat `guide_search` (51 Guides) und `scan_blocks`, nutzt sie in dieser Situation aber nicht
  strategisch; er wiederholt ähnliche `move_to`-Aufrufe.

## Produktregel

**Ein akzeptierter Auftrag endet mit `OK` oder mit `BLOCKED` + Beleg.** „No path" ist kein Ergebnis,
sondern ein Zwischenstand. `BLOCKED` ist nur zulässig, wenn die Eskalationsleiter vollständig
durchlaufen und dokumentiert ist.

## Eskalationsleiter (in dieser Reihenfolge, jeder Schritt wird protokolliert)

| Stufe | Was passiert | Grenze |
|---|---|---|
| 1 | **Budget-Retry:** gleicher Plan mit 4× Knotenbudget (24 000) und 90 s Zeitlimit | 1 Wiederholung |
| 2 | **Etappen:** Ziel in Wegpunkte ≤ 64 Blöcke zerlegen, jeden Wegpunkt einzeln planen; Fortschritt = Distanz zum Endziel sinkt | 8 Etappen |
| 3 | **Umweg:** bei Blockade 8–16 Blöcke **senkrecht** zur Zielrichtung ausweichen, dann neu planen (nicht zurück) | 4 Versuche |
| 4 | **Wissen:** `guide_search` nach Biom/Fundort (z. B. „Fichten", „Taiga", „Wald") + `scan_blocks` mit Radius 32 → 96 → 192 in der laut Guide wahrscheinlichsten Richtung | 3 Scans |
| 5 | **Bilanz:** `BLOCKED` mit Beleg: Koordinaten, bester erreichter Punkt, gescannte Chunks, durchlaufene Strategien, geschätzte Restdistanz | — |

Zusatzregeln:
- Nie dieselbe `move_to`-Anfrage mit identischen Argumenten wiederholen (Agent-Prompt-Regel existiert,
  wird aber nicht erzwungen) → der Task-Runner zählt identische Aufrufe und erzwingt Strategiewechsel.
- Wasser/Lava wird umgangen, nicht durchquert; im Zweifel Stufe 3.
- Zeitbudget pro Auftrag: 10 Minuten (konfigurierbar), danach `BLOCKED` **mit** Beleg — nicht still.

## Ergebnisformat (Erweiterung von `TaskManager.lastResult`)

```json
{
  "ok": true, "skill": "gather_wood", "gained": 10,
  "attempts": [{"strategy": "budget_retry", "nodes": 24000, "result": "no_path"},
               {"strategy": "waypoints", "hops": 4, "result": "ok"}],
  "strategies_tried": ["budget_retry", "waypoints"],
  "distance_best": 37.5, "scanned_chunks": 12, "elapsed_s": 214
}
```

## Akzeptanzkriterien

- [~] AC1 **Budget-Retry:** `Navigator.ladder` versucht nach dem direkten Plan denselben Zielpunkt mit
      `max(4×Budget, 120000)` Knoten. Unit-Beleg: `RouteLadderTest.budgetRetryReachesTheSameGoal`
      (Budget 5 → Erfolg über `budget_retry`). Live-Beleg offen.
- [~] AC2 **Etappen:** `waypoints()` zerlegt in Hops ≤ 48/24/12 Blöcke (Y auf Standfläche geschnappt,
      letztes Ziel exakt), `MoveToTask` läuft Etappe für Etappe und plant nach jeder Etappe neu vom
      echten Standort. Unit-Beleg: `waypointsSplitAGoalBeyondThePlannerRange` (Ziel 200 Blöcke, 4 Hops).
      Live 2026-12-10 16:48–16:50 auf `t264`: 6 Etappen, 640,115,620 → 568,78,602 (72 Blöcke).
- [x] AC3 **Umweg:** `sideways()` tritt 12/24 Blöcke senkrecht zur Ziellinie (erst eine Seite, dann die
      andere) und plant von dort neu. Wird live genommen (Strategie `detour` in jeder Etappe); sauberer Mauer-Test s. u. **Unit-Beleg 2026-12-15:** `RouteLadderTest.detourStepsAsideWhenAWallSealsEveryOtherStage`
      — 1-Block-Mauer bei x=10, unzerbrechlich, versiegelt den Korridor (|z| ≤ 400); Ziel 200 Blöcke östlich
      (außerhalb `MAX_RANGE`, daher `direct`/`budget_retry` per Reichweite abgelehnt, alle Wegpunkt-Erstpunkte
      östlich der Mauer unerreichbar, `digout` wirkungslos). Ergebnis: Route mit `detour`, Bein `0,1,12`
      (+12 senkrecht, Seite +1 zuerst), `rest=[goal]`, 0 Grabungen. Lehre in `docs/LEARNINGS.md` (2026-12-15):
      eine finite Mauer beweist nur `direct` (A* läuft ums Ende). **Live-Beleg 2026-12-15 12:11 auf `t264` (RCON 25577):** Arena x940–1220/z820–1180, Bedrock-Boden, 1-Block-Bedrock-Mauer x=1010 (y90–93) bis an beide Perimeterwaende versiegelt (z821–1179), Start 1000,90,1000, Ziel 1200,90,1000 (200 = ausserhalb `MAX_RANGE`): `MoveToTask: leg 1 to 1000, 90, 1012 (13 waypoints, 0 to dig, strategies [direct, budget_retry, waypoints, digout, detour])` — `detour`-Bein +12 senkrecht wie im Unit-Test, Bot-Pos danach per RCON z≈1024 (zweite Seitenschritt-Etappe), Mauer/Boden per RCON `Test passed` intakt. Gegenprobe davor: Mauer mit 9-Zellen-Luecke am Perimeterende → Bot lief ums Ende (`leg 1 to 1024 … 345 waypoints, strategies [direct, budget_retry, waypoints]`, 0 Grabungen) — genau die Lehre von 2026-12-15; erst die bis an die Perimeterwaende gefuehrte Mauer loest `detour` aus.
- [~] AC4 **Wissen:** Stufe 4 ist jetzt deterministisch in `GatherWoodTask` verdrahtet (Probe 2026-12-15):
      (a) Exaktfilter — ein benannter `log_type` gilt jetzt an Scan, `TreeFeller.collect` und Queue (vorher zählte nur das
      Inventar exakt, gesucht wurde jeder Stamm); (b) Wissensstufe — vor der Waldreise einmalig `GuideStore.search`
      (Query aus dem Holztyp), Treffer landen als `knowledge.guide_hits` im Ergebnis-JSON; (c) Biomziel aus dem Holztyp
      (Fichte → `BiomeTags.IS_TAIGA`, `javap`-geprüft auf der 26.4-Jar, Fallback `IS_FOREST`); (d) die Reise plant per
      `Navigator.findPersistentWalkRoute` (Leiter) statt nur `findPath`, `travel_strategies` im JSON, Ende als `blocked` mit
      Beleg statt `no_path`/`no_source`. Unit: `GatherWoodLogFilterTest` 3/3, `./gradlew build` + `check.sh --quick` grün.
      **Live 2026-12-15 auf `t264` (RCON 25577, Jar `ecb76cb7…`):** Phase A Arena 1080,90,1000 (kein Baum in 96):
      Log `GatherWoodTask knowledge stage: query 'spruce wood forest' -> guide hits [], biome tag is_taiga`, Reiseziel
      824,90,776, Etappe 1 gelaufen (`WalkTask arrived at 1032, 90, 958`), dann `BLOCKED` mit Beleg (Etappen-Suche `legGoal`
      findet abseits der flachen Arena keine Standzelle → **F-184**). Guide-Bibliothek kennt keinen Fichten-Fundort
      (`grep spruce guides/` → nur Erwähnung in `building/shelter.md`) — ehrliche Nullmessung statt erfundener Treffer.
      Phase B Taiga 568/101/568: 8/10 Fichten gefällt (Status-Polls), zwei Bäume komplett (Stämme per RCON `Test failed`
      auf `spruce_log` = Luft), danach OOM-Kill des Labors (**F-185**, Inventar verloren). Phase C: 2→7/12 Logs,
      Playerdata (14:22) enthält `spruce_log` und **keinen** anderen Stamm — Exaktfilter live gehalten. **Durchlauf
      `gained:10` erledigt 2026-12-15 16:15 (Kern-Track):** t264 als eigene User-Unit (`-Xmx1200M`), Auftrag
      `gather_wood {count:10, log_type:spruce_log}` ab 568,101,568 → `gained:32/10, ok:true` (JSON, 3561 Ticks),
      Inventar per RCON: 32× `spruce_log`, kein anderer Stamm. Offen bleibt nur der LLM-Auftrag auf `mc.kai.gg` und
      die Arena→Taiga-Reise über den Klippenabstieg (**F-186**).
- [x] AC5 **BLOCKED mit Beleg:** Live 2026-12-10 16:50:05, Felsschlucht bei 568,78,602:
      `{"arrived":false,"blocked":true,"pos":[568,78,602],"goal":[440,101,620],"distance":131.3,
      "strategies":["direct","budget_retry","waypoints","detour"],…}` — kein Freitext-„no path" mehr.
      `scanned_chunks`/`guide_search` (Stufe 4) fehlen noch. Und der Ausstieg selbst: Live 2026-12-10
      18:13:34 auf `t264` (Jar `f639c81`), Bot bei 557,89,500 in einem 118×118-Becken mit 6 Blöcken
      hohem Rand (per `/fill` gebaut, `forceload` 26–36): `leg 1 to 620, 90, 500 (64 waypoints,
      2 to dig, strategies [direct, budget_retry, waypoints, digout])` → `arrived:true` 18:14:01,
      Randblöcke `559,90,500` und `559,91,500` per RCON `execute if block … air` als `air` geprüft.
- [x] AC6 **Regression:** `./gradlew build` grün (184+ Tests, `RouteLadderTest` 3/3, `NavigatorTest` 16/16,
      `TaskManagerTest` grün); Leiter durch `LADDER_MAX_EXPANDED = 240000` Knoten und 10-min-Zeitbudget
      gedeckelt; `Unit-Test unreachableGoalEndsWithEveryStrategyTried` prüft die Schranke (< 5 s).

## Umsetzung 2026-12-10 (`Navigator.ladder`, `MoveToTask`)

- `Navigator.findPersistentWalkRoute` → `ladder(terrain, start, goal, allowDig, baseBudget)`:
  1. direkter Plan (`budgetFor`), 2. derselbe Punkt mit `max(4×, 120000)`, 3. Wegpunkte (48/24/12,
  Y auf `standingSpot` geschnappt), 4. Umweg ±12/±24 Blöcke senkrecht. Jede Stufe zählt gegen
  `LADDER_MAX_EXPANDED`; `lastTried()` nennt die durchlaufenen Stufen.
- Startkorrektur: ist die Startzelle nicht `passable` (Teilblock unter den Füßen), plant die Leiter
  ab der Zelle darüber — vorher expandierte A* dort 2 Knoten und meldete „no legal move".
- `MoveToTask`: läuft Etappen aus `Route.rest` ab, plant nach jeder Etappe neu, plant nach einem
  fehlgeschlagenen Walk **immer auf das echte Ziel** (nicht auf den Etappenpunkt), 8 frische Pläne,
  `MAX_LEGS = 12`, `MAX_TICKS = 12000` (10 min). Ergebnis-JSON: `arrived`/`blocked`, `pos`, `goal`,
  `distance`, `legs`, `strategies`.
- Live-Beleg (Server `t264`, 26.4, RCON 25577, Welt `world-survival`): `aibrain goto 440 101 620` ab
  `640,115,620` → Etappen 1–6, 72 Blöcke, dann `blocked` in einer Schlucht; Protokoll
  `testserver-264/logs/console.out` (16:48–16:50).

## Nächster Schritt (Fortsetzungspunkt)

Die Befreiungsstufe (`digout`, 2026-12-10 18:00) steht: A* mit Graben, höchstens `MAX_ESCAPE_DIGS = 12`
Blöcke pro Etappe, läuft zwischen Etappen und Umweg; die Walk-Stufen dürfen nur
`LADDER_MAX_EXPANDED - DIG_RESERVE` = 120 000 Knoten verbrauchen, damit das Graben immer noch ein volles
Retry-Budget hat (`Navigator.walkLimit`). Unit-Beleg: `RouteLadderTest.aWideBasinCannotEatTheEscapeBudget`
(gegenprobe: mit `DIG_RESERVE = 0` schlägt der Test fehl), `aBodyInAHoleDigsItselfOut`,
`digOutIsRefusedWhenTheTunnelWouldBeTooLong`, `neverStepsDiagonallyUp`.

Offen bleibt:
- ~~**AC3 Live-Mauer-Test:**~~ erledigt 2026-12-15 12:11 (Live-Beleg s. AC3 oben).
- **AC4:** Wissensstufe steht in `GatherWoodTask` (Guide-Suche + Biomziel + Leiter-Reise, s. o.). Offen: ein
  OOM-freier Durchlauf bis `gained:10` (F-184 `legGoal`-Säulensuche, F-185 t264-Speicher), danach der LLM-Auftrag
  „fäll 10 Fichten" auf `mc.kai.gg` als End-to-End-Beweis.
- **Spawn-Plattform:** `aibrain spawn` setzt den Bot auf eine schwebende 1-Block-Plattform bei
  600,101,600; jede Kante ist ein Fall ins Leere, also verweigert A* jeden Schritt („explored 95 nodes,
  24 blocks to the goal", live 18:11:31). `digout` hilft dort nicht — nötig ist entweder ein
  kontrollierter Abstieg (Schaden kalkulieren) oder eine Spawn-Plattform mit Treppe. Eigener Backlog-Punkt.

## Testplan

1. Unit: `Navigator` mit Budget-Injektion (500/6000/24000) auf Testwelt; Wegpunkt-Zerlegung als
   reine Funktion (Ziel → Liste von Hops).
2. Live (Pflicht): `mc.kai.gg`, Bot ab Spawn, Auftrag „fäll 10 Fichten", Beleg über
   `state/runs.jsonl` + Inventar per RCON (`data get entity AIBrain Inventory`).
3. Live-Gegenprobe: Auftrag in eine Wasserfläche („erreiche x z im See") → sauberes `BLOCKED` mit
   Beleg, keine Endlosschleife.

## Risiken

- Höheres Budget kostet CPU auf dem Server (Pathfinding ist synchron) → Zeitlimit pro Versuch.
- Wegpunkt-Zerlegung kann in Sackgassen führen → Stufe 3 (Umweg) muss davor greifen.
- `scan_blocks` über 192 Blöcke lädt Chunks → nur 3 Scans, jeweils mit Radius-Stufen.

## Nicht Teil dieser Story

- Der Connector-Client (CON-*) nutzt denselben Navigator; die Verbesserung greift dort automatisch,
  eigene Connector-Anpassung erst nach CON-4.
