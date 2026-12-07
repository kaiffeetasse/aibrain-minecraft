# BOT-3 · Kein planloses Wandern, wenn das Ziel schon craftbar ist

| Feld | Wert |
|---|---|
| **Epic** | BOT – Robustheit des Server-Bots |
| **Priorität** | P1 |
| **Horizont** | H1 |
| **Aufwand** | M (1–2 Tage) |
| **Abhängig von** | – |
| **Quelle** | BACKLOG #2, LEARNINGS „Messgröße gegen planloses Wandern“ |
| **Status** | offen |

## User Story
Als Spieler möchte ich, dass der Bot craftet, sobald er die Zutaten für das verlangte Item
bei sich hat, statt weiter durch die Welt zu laufen, damit Aufträge nicht am Step-Budget scheitern.

## Ausgangslage (Ist-Zustand)
- BACKLOG #2: Zwischen Schritt 9 und 29 plante der Agent `move_to 97,134,-27` und
  `91,126,-26`, obwohl sechs Stämme im Inventar lagen.
- Gegenmaßnahme bisher: eine Prompt-Regel in `AgentController.systemPrompt()` („Before any move_to
  farther than 8 blocks, compare your inventory with the next stage …“) und die Messgröße
  `first_craft_step` in `scripts/lab.py#agent_steps_since`.
- Messwerte (`state/runs.jsonl`): `wood-to-sword` 01:51 `first_craft_step 35` (unsauber,
  Startinventar), `shelter-night` 03:24 `None`, `bow-from-spider` 23:43 `264/295`,
  01:04 `130/182`, 02:27 `172/189`.
- **Messproblem:** `first_craft_step` sagt nur, *wann* gecraftet wurde, nicht ob der Agent
  *hätte* craften können. Bei `bow-from-spider` ist ein später Craft korrekt (Faden fehlt bis
  zum Schluss). Die Messgröße kann Wandern also nicht von nötiger Arbeit unterscheiden.
- Kein Code erzwingt die Regel: `CoreTools.moveTool()` prüft nur `entitySearchEmpty`.

## Ziel (Soll-Zustand)
Pro Lauf ist messbar, ab welchem Schritt das Zielitem craftbar war (`ready_step`) und wann
gecraftet wurde (`first_craft_step`). Zwischen beiden liegen ≤ 3 Schritte und kein `move_to`
über 8 Blöcke.

## Umsetzung
Ursachenhypothesen, nach Wahrscheinlichkeit geordnet:
1. **Das Modell erkennt die Craftbarkeit nicht.** Es müsste Rezepte und Inventar selbst abgleichen,
   und die Tool-Ergebnisse nennen nur Itemzahlen. *Bestätigung:* Messung aus Schritt 1 zeigt
   Latenz > 3 bei vorhandenen Zutaten.
2. **Die Prompt-Regel ist zu weich** und geht bei 40 Verlaufsnachrichten unter (`trimmedHistory`
   behält nur System und Task). *Bestätigung:* Latenz steigt mit der Schrittzahl im Lauf.
3. **Der Agent hält einen Werktisch für nötig und sucht einen.** Seit Task 9 platziert `craft`
   den Tisch selbst (`placed_table`). *Bestätigung:* Log zeigt `scan_blocks crafting_table` bzw.
   `move_to` direkt vor dem ersten `craft`.

Schritte:
1. **Messung** (zuerst, ohne Verhaltensänderung):
   - `bot/CraftingHelper.java`: neue öffentliche Methode
     `public static boolean craftableNow(AIBrainPlayer bot, Item item)`. Sie nutzt `findPlan` und
     `maxCrafts > 0`, ohne etwas zu verbrauchen. Ein fehlender Werktisch zählt als craftbar, wenn
     Planken für einen Tisch vorhanden sind oder ein Tisch im Inventar liegt.
   - `agent/AgentController.java`: Beim `submit()` die Zielitems aus dem Tasktext ermitteln. Neue
     statische Methode `static List<Item> targetItems(String task)`: Wörter in Kleinbuchstaben,
     n-Gramme (1–3 Wörter) mit `_` verbunden, gegen `BuiltInRegistries.ITEM` mit Namespace
     `minecraft:` abgleichen, nur Items mit Rezept. Beispiel „craft a wooden sword“ →
     `minecraft:wooden_sword`. Nach jedem Tool-Ergebnis (`appendToolResult`) einmalig loggen:
     `Agent ready-to-craft at step {step}: {item}`.
   - `scripts/lab.py#agent_steps_since`: `ready_step` aus dieser Zeile lesen und
     `craft_latency = first_craft_step - ready_step` im Datensatz speichern. Zusätzlich zählen:
     `long_moves_while_ready` = `Tool move_to`-Aufrufe zwischen `ready_step` und
     `first_craft_step`, deren Ziel > 8 Blöcke von der letzten bekannten Position entfernt ist
     (Position aus dem `state:`-Anhang im Log oder aus `MoveToTask: planned … from`).
2. **Fix für Hypothese 1** (nur wenn die Messung Latenz > 3 zeigt): `CoreTools.inventoryTool()` und
   `snapshot()` liefern `craftable_now: ["minecraft:wooden_sword", …]` für die Zielitems des Tasks
   (Getter `AgentController.targetItems()`), höchstens 5 Einträge.
3. **Fix für Hypothese 2** (nur wenn Fix 1 nicht reicht): `CoreTools.moveTool()` gibt bei
   Distanz > 8 **und** nicht leerem `craftable_now` ein `ToolCallResult.error("you can craft … now;
   craft it before travelling, or call move_to again to confirm the trip")` zurück. Ein zweiter,
   identischer `move_to`-Aufruf direkt danach läuft durch (Feld `lastRefusedMove` in `CoreTools`,
   Reset in `resetSearchGuard()`).

## Akzeptanzkriterien
- [ ] AC1: Jeder neue `runs.jsonl`-Datensatz enthält `ready_step`, `craft_latency`,
  `long_moves_while_ready` (null, wenn nie craftbar).
- [ ] AC2: `wood-to-sword` mit `start_inventory: {}` (neu im Szenario, Testaufbau) besteht
  3 × hintereinander mit `craft_latency ≤ 3` und `long_moves_while_ready == 0`. Der Schwertzuwachs
  ist per `check_gained_any` (NBT) belegt.
- [ ] AC3: `bow-from-spider`-Läufe mit ≥ 3 Faden (NBT `data get entity AIBrain Inventory`) haben
  `craft_latency ≤ 3`.
- [ ] AC4: Deterministischer Test des Guards (falls Schritt 3 umgesetzt): Inventar per
  `reset_inventory` auf `oak_planks 3, stick 2`. `aibrain task "craft a wooden pickaxe, but first
  walk to <x+20> <y> <z>"` → Log enthält `Tool move_to … -> immediate` mit dem Fehlertext, danach
  `Tool craft`. NBT zeigt `wooden_pickaxe`.

## Testplan
- **Unit:** `src/test/java/gg/kai/aibrain/agent/TargetItemsTest.java` prüft
  `targetItems("Kill spiders until you have 3 string, then craft a bow")` →
  enthält `minecraft:bow`. Die Methode hängt am Item-Register. Läuft der Test ohne Bootstrap
  nicht, die n-Gramm-Bildung als reine Funktion testen (`candidates(String)` → `["bow", "wooden_sword", …]`).
  `scripts/test_lab_metrics.py`: Log-Fixture mit `ready-to-craft at step 4` und `Tool craft` an
  Schritt 6 ergibt Latenz 2.
- **Live:** `python3 scripts/lab.py --id wood-to-sword` 3×, danach `jq` auf die neuen Felder.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen): messen → `craftable_now` als Information → Guard nur bei Bedarf | Kleinster Eingriff, belegbar | Die Zielitem-Erkennung per Text ist heuristisch | Standard |
| B: Planer erzeugt eine Stufenliste (gather → craft …) und führt Stufen deterministisch aus | Löst das Problem an der Wurzel | Großer Umbau, gehört ins AI-Epic | wenn BOT-7 Teilziele einführt |
| C: Nur die Prompt-Regel schärfen | Keine Codeänderung | Wurde schon versucht, Wirkung ungemessen | nicht allein |

**Was wäre, wenn …**
- … der Tasktext kein Item nennt („überlebe die Nacht“) → `targetItems` ist leer, es gibt keine
  Messung und keinen Guard. Das ist korrekt so, weil nichts gecraftet werden muss.
- … das Zielitem craftbar ist, der Task aber zuerst etwas anderes verlangt („töte 3 Spinnen, dann
  crafte einen Bogen“, bei 18 Faden im Startinventar) → `ready_step` ist 1. Die Latenz ist dann
  korrekt groß. Solche Läufe gelten nach BACKLOG #13 ohnehin als `invalid`. Der Guard lässt den
  zweiten `move_to` durch.
- … `craftableNow` einen Tisch verlangt, der Bot keinen hat und keine Planken → nicht craftbar.
  Keine falsche Meldung.
- … der Guard eine legitime Reise blockiert (z. B. Flucht vor Mobs) → der zweite identische
  Aufruf läuft durch. Ein Flucht-Bewegung aus BOT-4 läuft ohnehin nicht über `move_to`.

## Risiken und offene Fragen
- (?) `findPlan` ist `private` und setzt evtl. Seiteneffekte voraus (Tisch platzieren). Beim
  Umbau prüfen, dass `craftableNow` nichts platziert und nichts verbraucht (Unit-Test mit NBT-Vorher/Nachher).
- Ein `wood-to-sword`-Lauf mit leerem Startinventar braucht Bäume in Reichweite (Weltzustand,
  siehe KNOWN_ISSUES #10 / OPS-Reproduzierbarkeit).

## Definition of Done
Siehe `docs/TODO.md`. BACKLOG #2 mit den drei Messwerten schließen.
