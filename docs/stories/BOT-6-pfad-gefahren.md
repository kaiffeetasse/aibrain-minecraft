# BOT-6 · Pathfinding-Gefahren: Lava, Portale, 1-Block-Lücken

| Feld | Wert |
|---|---|
| **Epic** | BOT – Robustheit des Server-Bots |
| **Priorität** | P2 |
| **Horizont** | H1 |
| **Aufwand** | L (3–5 Tage), vier Teil-PRs |
| **Abhängig von** | BOT-5 (5a: Ergebnis-Typ `Plan` mit `outcome`, für Fehlertexte) |
| **Quelle** | KNOWN_ISSUES #8, KNOWN_ISSUES #23 (verwandt) |
| **Status** | offen |

## User Story
Als Spieler möchte ich, dass der Bot nie über Lava „schwebt“, nicht versehentlich durch Portale
läuft und schmale Gräben überspringt wie ein Mensch, damit lange Wege nicht mit Tod oder Umweg enden.

## Ausgangslage (Ist-Zustand)
KNOWN_ISSUES #8 beschreibt das Problem nur qualitativ: „Bot kommt an Portalen, Lavakanten und
1-Block-Lücken nicht weiter“. **Logbelege fehlen.** Die folgenden Hypothesen stammen aus dem Code
und müssen vor jedem Fix per Unit-Test **und** Weltaufbau reproduziert werden.

Code (`bot/Navigator.java`, `bot/NavTerrain.java`):
1. **Horizontale Kanten durch die Luft.** `walkCost` akzeptiert ein nicht begehbares Ziel, wenn
   `fallCost(to) ≥ 0` (fester Boden ≤ 3 darunter). Die Prüfung `dy > 0 && !isStandable(from)` sperrt
   aus einem Luftknoten nur den Aufstieg. Eine Kante `dy = 0` von Luftknoten zu Luftknoten ist
   erlaubt. A* kann also über eine Grube oder einen Lavasee „gehen“, solange darunter innerhalb von
   3 Blöcken etwas Festes liegt. Der Körper fällt dagegen (`AIBrainPlayer.applyMissingGravity`).
2. **`fallCost` prüft keine Gefahr.** Durchfallene Zellen werden nur auf `passable` geprüft. Lava ist
   `passable` (keine Kollision). Ein Fall *durch* Lava auf Stein darunter kostet `0.5 * depth`.
3. **Boden wird nicht auf Gefahr geprüft.** `dangerous` gilt nur für Fuß- und Kopfzelle.
   `MAGMA_BLOCK` und `CAMPFIRE` **unter** den Füßen (Schaden beim Darauftreten) sind erlaubt.
4. **Diagonale Ecken** prüfen nur `passable`. Lava in einer Eckzelle ist `passable` (?), der 0,6
   breite Körper kann die Ecke streifen.
5. **Portale:** `nether_portal`, `end_portal`, `end_gateway` haben keine Kollisionsform und sind damit
   normale Luftzellen. `EnterPortalTask` sagt, dass der Portal-Timer bei einem Fake-Player nicht
   läuft. Seit `AIBrainPlayer.tick()` aber `doTick()` aufruft, ist das ungeprüft (?).
   `end_portal` teleportiert in Vanilla beim Betreten sofort (?).
6. **1-Block-Lücken:** Es gibt keine Sprungkante. Ein Graben, der breiter als 0 und tiefer als
   3 Blöcke ist, liefert `no path`. Ist er ≤ 3 tief, plant A* nach Punkt 1 „durch die Luft“, der
   Körper fällt hinein und braucht danach `digUp`/Re-Plan (`WalkTask`: „left the planned path …
   body X blocks below it“).

## Ziel (Soll-Zustand)
- Kein geplanter Pfad hat einen horizontalen Schritt aus einem Luftknoten.
- Keine geplante Zelle (Füße, Kopf, Boden, durchfallene Zellen, Landezelle) ist gefährlich.
- Portalblöcke werden nur betreten, wenn sie das Ziel sind.
- Lücken von genau einem Block auf gleicher Höhe überspringt der Bot.

## Umsetzung
Ursachenhypothesen, nach Wahrscheinlichkeit für einen **tödlichen** Fehler geordnet. Jede wird
zuerst als roter Unit-Test in `src/test/java/gg/kai/aibrain/bot/NavigatorTest.java` (vorhandenes
`FakeTerrain`, Lava via `lavaCells`) gezeigt, dann gefixt:
1. **H1 Luftkanten** (Punkt 1, betrifft Lava und Lücken). Test: Boden y=0, Lavasee y=1 auf
   x=3..5, Start x=0, Ziel x=8. Erwartet heute: Pfad mit Knoten über x=3..5 auf y=1 bzw. y=2.
2. **H2 Fall durch Gefahr** (Punkt 2). Test: Kante, darunter 1 Block Lava, dann Stein.
3. **H3 gefährlicher Boden** (Punkt 3). Test: `dangerous`-Block als Boden. Für das Fake-Terrain
   braucht es ein neues Set `dangerousFloor`.
4. **H4 Portale** (Punkt 5). Erst live messen: Bot per `aibrain goto` durch ein vorhandenes
   Netherportal schicken, dann `data get entity AIBrain Dimension` nach 10 s.

Fixes (je ein PR, in dieser Reihenfolge):
1. **Fix 1 (H1):** In `Rules.walkCost`: Ist `from` nicht begehbar (`!isStandable(from)` und
   `!isWater(from)`), ist nur `to == from.below()` erlaubt (senkrechter Fall). Sonst `-1`.
2. **Fix 2 (H2 + H3):**
   - `fallCost`: Jede durchfallene Zelle `pos.below(k)` muss `!isDangerous` sein, die Landezelle
     und ihre Kopfzelle ebenfalls.
   - `isStandable(pos)`: zusätzlich `!t.dangerousFloor(pos.below())`.
   - `NavTerrain`: neue Methode `boolean dangerousFloor(BlockPos p)`, in `LevelTerrain`:
     `MAGMA_BLOCK`, `CAMPFIRE`, `SOUL_CAMPFIRE` (lit), `POINTED_DRIPSTONE` (Spitze nach oben), (?)
     `WITHER_ROSE` als Fuß-Gefahr in `dangerous` ergänzen.
   - Diagonale Ecken: `isPassable(...) && !isDangerous(...)` für beide Ecken auf Fuß- und Kopfhöhe.
3. **Fix 3 (H4):** `NavTerrain.portal(BlockPos)` (`NETHER_PORTAL`, `END_PORTAL`, `END_GATEWAY`).
   `walkCost` gibt `-1`, wenn `to` oder `to.above()` Portal ist und `to` nicht das Ziel ist. Das Ziel
   kommt per neuem Feld `Rules.goal` hinein. Dimensionswechsel bleibt explizit beim Tool
   `enter_portal`.
4. **Fix 4 (Lücken):**
   - `Navigator.Step` bekommt `boolean jump`.
   - Neue Kante in `GridAStar`-Nachbarschaft: `World` erweitern um
     `default List<int[]> extraNeighbours(int x, int y, int z)`. `Rules` liefert für jede
     Achsrichtung die Zelle 2 weiter, wenn: Start standable, Ziel standable auf gleicher Höhe oder
     1 tiefer, die Zwischenzelle und ihre Kopfzelle passable und **nicht** standable (Lücke), die Zelle
     über dem Kopf am Start passable (Sprunghöhe), nichts davon gefährlich. Kosten 2,5.
   - `WalkTask`: Bei `step.jump()` ruft sie `BotActions.jumpAcross(bot, waypoint)` auf: 4–5 Ticks
     horizontal 0,28/Tick bei gehaltener y-Höhe (+0,5 auf der Mitte). Dafür neues Feld
     `AIBrainPlayer.suppressGravityTicks` (Setter), das `applyMissingGravity` für die Dauer des
     Sprungs aussetzt. Landet der Körper nicht in der Zielzelle, greift die bestehende
     Divergenz-Prüfung.

## Akzeptanzkriterien
- [ ] AC1: Die vier Unit-Tests (H1–H3, Sprung) sind vor dem jeweiligen Fix rot und danach grün
  (`./gradlew test`, Commit-Paar oder Testprotokoll in LEARNINGS).
- [ ] AC2 (Lava, live): Testaufbau in einem freien Bereich per RCON (`fill X Y-1 Z+2 X Y-1 Z+4
  minecraft:lava`, ringsum Stein, Weg außen herum frei). `aibrain goto X Y Z+7` → Bot kommt an
  (`WalkTask arrived`), `data get entity AIBrain Health` = 20, und im Log steht keine
  Wegpunktzeile mit z in 2..4 und x = X. Der Aufbau wird danach per `fill … air` entfernt und
  dokumentiert.
- [ ] AC3 (Lücke, live): `fill X Y-1 Z+1 X Y-6 Z+1 minecraft:air` (1 breit, 6 tief), danach
  `aibrain goto X Y Z+2` → `arrived`, `Pos` y = Y, kein Sturzschaden (Health 20). Vorher:
  `no path` (protokolliert).
- [ ] AC4 (Portal): Ein Weg, dessen kürzeste Linie durch ein aktives Netherportal führt, endet in der
  Oberwelt (`data get entity AIBrain Dimension` = `minecraft:overworld`), und die Wegpunkte im Log
  enthalten keine Portalzelle.
- [ ] AC5: Regression `wood-to-sword`, `wooden-pickaxe-stone` PASS; `scripts/survival_test.py` 7/7.

## Testplan
- **Unit:** `NavigatorTest` (+4 Fälle, s. o.), `GridAStarTest` (extraNeighbours wird genutzt,
  Heuristik bleibt zulässig, weil Sprungkosten 2,5 ≥ Distanz 2).
- **Live:** AC2–AC4 per RCON-Testaufbau mit `aibrain goto`, ohne LLM. Danach ein
  `survival_test.py`-Lauf.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen): Planner-Regeln schärfen (Luftkanten, Gefahr beim Fallen/Boden, Portale) + Sprungkante | Fehler werden im Plan verhindert, testbar ohne Spiel | Sprung braucht eine Ausnahme in der Schwerkraft | Standard |
| B: Gefahren nur zur Laufzeit prüfen (`WalkTask` stoppt vor Lava) | Kein Planner-Umbau | Plan bleibt falsch, Re-Plan landet im selben Fehler | nein |
| C: Lücken mit Blöcken überbrücken (`place_block` in die Lücke) | Vanilla-treu, kein Sprung-Kinematik-Hack | Verbraucht Material, braucht Stützfläche | als Fallback, wenn Sprung live scheitert |
| D: Portale als Kanten mit Ziel-Dimension (dimensionsübergreifender Planer) | Vision „Nether-Reisen“ | Groß, braucht Kenntnis beider Welten | eigenes Epic (H2) |

**Was wäre, wenn …**
- … Fix 1 Pfade unmöglich macht, die heute funktionieren (z. B. Abstieg über eine 2-Block-Kante mit
  Diagonale) → der Abstieg bleibt über „Schritt auf Luftknoten, dann senkrecht runter“ möglich. Die
  Regressionsszenarien zeigen es. Bricht `wooden-pickaxe-stone`, den Unit-Test um genau diese
  Geometrie ergänzen.
- … der Sprung live in der Lücke endet → die Divergenz-Prüfung meldet es, `MoveToTask` plant neu
  (`digUp` aus der Grube). Ein zweiter Fehlschlag desselben Sprungs sperrt die Kante für diesen
  Plan (`Set<Long> failedJumps` in `MoveToTask`).
- … Wasser statt Lava in der Lücke steht → Wasser ist standable (`isWater`). Kein Sprung, der Bot
  schwimmt. Unverändert.
- … ein Server Anti-Cheat-Plugins nutzt → betrifft nur den Connector (echter Client), nicht den
  Server-Mod. Der Connector-Pathfinder bekommt dieselben Regeln im CON-Epic.
- … `end_portal` doch nicht teleportiert → Fix 3 schadet nicht. Die Sperre bleibt als
  Sicherheitsregel.

## Risiken und offene Fragen
- (?) H1 ist aus dem Code abgeleitet, nicht aus einem Lauf. Ist der Unit-Test für H1 schon heute
  grün, ist die Hypothese falsch. Dann diesen Fix streichen und das in LEARNINGS notieren.
- Graben durch Spielerbauten (KNOWN_ISSUES #23) ist verwandt, aber eine andere Ursache und nicht
  Teil dieser Story.
- Offene Entscheidung: Ist ein kinematischer Sprung (Schwerkraft kurz aus) akzeptabel, oder soll nur
  Option C (Brücke) gelten?

## Definition of Done
Siehe `docs/TODO.md`. KNOWN_ISSUES #8 mit Belegen je Teilproblem aktualisieren oder schließen.
