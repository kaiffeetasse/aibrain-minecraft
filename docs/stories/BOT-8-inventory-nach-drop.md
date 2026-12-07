# BOT-8 · `inventory` und `get_state` zeigen nach `drop` denselben, richtigen Stand

| Feld | Wert |
|---|---|
| **Epic** | BOT – Robustheit des Server-Bots |
| **Priorität** | P2 |
| **Horizont** | H1 |
| **Aufwand** | S (≤ ½ Tag) für Reproduktion und Fix der bestätigten Ursache |
| **Abhängig von** | – (CON-Epic für den Remote-Fall, KNOWN_ISSUES #22) |
| **Quelle** | KNOWN_ISSUES #17, BACKLOG #11 |
| **Status** | offen |

## User Story
Als Agent möchte ich mich darauf verlassen, dass `inventory` direkt nach `drop` den echten
Bestand zeigt, damit ich nicht mit Phantom-Stacks plane und den Rucksack nicht für voll halte.

## Ausgangslage (Ist-Zustand)
- **Einziger Beleg** (BACKLOG #11): Agentenbericht im PASS-Lauf `kill-zombie-drops` 2026-12-06
  18:56: „the inventory tool showed stale counts after drops; get_state gave the true inventory“.
  Das ist eine **Behauptung des Agenten**, keine Messung (Projektregel: Agentennotizen sind
  Hypothesen).
- KNOWN_ISSUES #17 nennt als Ursache „Client-/Server-Inventar-Sync-Timing“. Für den lokalen Körper
  gibt es aber **keinen Client**: Beide Tools lesen direkt `bot.getInventory()` auf dem Server-Thread.
- Code:
  - `CoreTools.inventoryTool()` → `InventoryTools.summary(bot)`.
  - `CoreTools.stateTool()` → `AIBrainConfig.body().state(bot)`. Lokal ist das
    `CoreTools.snapshot(bot)` → ebenfalls `InventoryTools.summary(bot)`. Remote ist es
    `RemoteBody.stateTask()` (Connector-Inventar).
  - `CoreTools.dropTool()`: `count` Default **1**, Obergrenze 256. Der geworfene Stack hat
    `setPickUpDelay(100)` (5 s). Danach kann der Bot ihn per Vanilla-Berührung oder `collect_items`
    wieder aufnehmen (LEARNINGS: „collect_items nimmt den nächstgelegenen Drop, auch den eigenen“).
  - Die `drop`-Antwort nennt nur `dropped`, nicht den Restbestand.

## Ziel (Soll-Zustand)
Die Abweichung ist reproduziert oder widerlegt. Ist sie real, ist die eine bestätigte Ursache
behoben. `drop` meldet den Restbestand, und eigene Abfälle werden nicht stillschweigend wieder
eingesammelt.

## Umsetzung
Ursachenhypothesen, nach Wahrscheinlichkeit geordnet, je mit Bestätigungsweg:
1. **Wiederaufnahme der eigenen Drops nach 5 s.** Der Agent ruft `drop`, danach ein Tool, das ≥ 5 s
   dauert (`collect_items`, `attack`, `move_to` über den Stapel), dann `inventory`. Der Bestand ist
   wieder gestiegen und wirkt „veraltet“. *Bestätigung:* Log zwischen `Tool drop` und `Tool inventory`
   auf `pickupNearbyItems`/`CollectItemsTask` prüfen. Live: `drop 64 dirt`, 6 s neben dem Stapel
   stehen, NBT lesen.
2. **Missverständnis von `count`.** `drop` ohne `count` wirft 1 Item. Der Agent hält den Stack für
   weg, `inventory` zeigt fast denselben Wert. *Bestätigung:* Im Log des 18:56-Laufs die Argumente
   der `drop`-Aufrufe lesen (laut BACKLOG #4: `leaf_litter/dirt/stick`), dazu `dropped` im Ergebnis.
3. **Remote-Körper:** `get_state` kommt vom Connector, `inventory` vom lokalen Fake-Player
   (KNOWN_ISSUES #22). *Bestätigung:* `body.mode` der Konfig zum Laufzeitpunkt. Für 18:56 auf dem
   Linux-Server vermutlich `local` (?).
4. **Client-Sync (KNOWN_ISSUES-Hypothese)**: unwahrscheinlich, weil es keinen Client gibt.
   *Bestätigung:* entfällt, wenn der deterministische Test (Schritt 1) gleiche Werte liefert.

Schritte:
1. **Deterministisches Prüfkommando** (analog `/aibrain craft`): `command/BotCommands`:
   `aibrain drop <item> <count>` ruft dieselbe Logik wie das Tool und gibt das JSON zurück. Dazu
   `aibrain inv`: gibt `InventoryTools.summary` als JSON zurück. Die Drop-Logik dafür aus dem Lambda
   in eine statische Methode `CoreTools.dropItems(AIBrainPlayer, Item, int)` ziehen.
2. **Reproduktion** (ohne LLM): `drop minecraft:dirt 64` → sofort `aibrain inv` und
   `data get entity AIBrain Inventory` vergleichen. Danach 6 s warten (Bot steht neben dem Stapel),
   erneut vergleichen. Ergebnis in `docs/LEARNINGS.md`.
3. **Fix nur für die bestätigte Hypothese:**
   - **H1 bestätigt:** Geworfene Stacks bekommen `entity.setThrower(bot)` (Vanilla-Feld) **und**
     `setPickUpDelay(600)` (30 s). `CollectItemsTask` und `BotActions.pickupNearbyItems` überspringen
     Items mit `getOwner()`/Thrower = Bot, solange deren Alter < 1200 Ticks ist. (Vanilla nimmt sie
     nach 30 s trotzdem auf, wenn der Bot sie berührt. Das ist akzeptiert und dokumentiert.)
   - **H2 bestätigt:** `drop`-Schema: `count` wird Pflicht oder Default „ganzer Stapel“. Empfehlung:
     Pflicht, mit Beschreibung „number of items; use the full count from inventory to empty a slot“.
   - **H3 bestätigt:** Kein Fix hier. Abhängigkeit auf CON-Epic (Inventar über `BodyBackend`).
     Bis dahin bekommt `inventory` im Remote-Modus `"source":"local fake player"`.
4. **Immer:** `drop`-Antwort um `"remaining": <InventoryTools.count>` und
   `"free_slots": <36 - usedSlots>` erweitern. Die `inventory`-Antwort bekommt `free_slots`.

## Akzeptanzkriterien
- [ ] AC1: `aibrain drop minecraft:dirt 64` direkt gefolgt von `aibrain inv` und
  `data get entity AIBrain Inventory`. Alle drei zeigen denselben, um 64 reduzierten Wert
  (BACKLOG #11 Prüfung). Werte und Zeitstempel stehen in LEARNINGS.
- [ ] AC2: 10 s nach dem Drop, Bot unbewegt neben dem Stapel: NBT-Bestand ist weiterhin um 64
  reduziert. `execute if entity @e[type=minecraft:item,distance=..3]` am Bot findet den Stapel noch.
- [ ] AC3: `collect_items radius=8` direkt nach dem Drop sammelt den eigenen Stapel **nicht** ein.
  Das Ergebnis nennt `ignored_own_drops ≥ 1`, NBT unverändert.
- [ ] AC4: Die `drop`-Antwort enthält `remaining` und `free_slots`. Beide Werte stimmen mit NBT überein.
- [ ] AC5: Regression `kill-zombie-drops` PASS (der Drop-Platzmacher-Pfad aus BACKLOG #4 funktioniert weiter).

## Testplan
- **Unit:** `DropItemsTest` mit Fake-Inventar (sofern ohne Bootstrap möglich). Sonst die reine
  Funktion `planDrop(List<int[]> slots, int count)` → welche Slots wie viel abgeben.
  `scripts/test_*`: keine.
- **Live:** AC1–AC4 per RCON (deterministisch), danach `python3 scripts/lab.py --id kill-zombie-drops`.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen): erst deterministisch reproduzieren, dann genau die bestätigte Ursache beheben | Kein Fix für ein Phantom | Ein halber Tag Messung vorab | Standard |
| B: Drops sofort löschen (`discard` statt werfen) | Nie wieder aufgesammelt | Spielfremd, Items verschwinden, auf geteilten Servern unerwünscht | nie |
| C: Abfälle in eine Truhe legen (`container deposit`) | Vanilla-treu | Braucht eine Truhe in der Nähe | als Skill für Basislager |

**Was wäre, wenn …**
- … die Reproduktion keine Abweichung zeigt (H1–H4 widerlegt) → BACKLOG #11 und KNOWN_ISSUES #17
  mit dem Messprotokoll als „nicht reproduzierbar“ schließen und nur Schritt 4 (`remaining`) liefern.
  Der Agentenbericht war dann eine Fehldeutung.
- … `setThrower` in 26.3 anders heißt bzw. `getOwner` nicht existiert → per `javap` auf
  `ItemEntity` den Namen prüfen. Ersatz: eigene `Set<UUID> ownDrops` in `CoreTools` mit
  Zeitstempel.
- … der Bot seinen eigenen Abfall später wirklich braucht (z. B. abgeworfene Erde für `build_box`)
  → nach 60 s (1200 Ticks) gilt er wieder als normaler Drop. Alternativ ein Parameter
  `collect_items include_own=true`.
- … ein Mob den Stapel aufhebt (Zombies sammeln Items) → spielt für die Prüfung keine Rolle, denn
  NBT misst nur den Bot.

## Risiken und offene Fragen
- (?) Der Log des 18:56-Laufs liegt auf dem Linux-Rechner (`testserver-survival/logs`). Ohne ihn
  bleibt H2 nur live prüfbar.
- Offene Entscheidung: Ist `count` als Pflichtfeld akzeptabel (Schema-Änderung für alle Prompts/Skills)?

## Definition of Done
Siehe `docs/TODO.md`. KNOWN_ISSUES #17 mit der tatsächlichen Ursache korrigieren, BACKLOG #11 schließen.
