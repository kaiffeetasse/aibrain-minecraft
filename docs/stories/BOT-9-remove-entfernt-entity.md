# BOT-9 · `aibrain remove` nimmt den Spieler wirklich aus der Welt

| Feld | Wert |
|---|---|
| **Epic** | BOT – Robustheit des Server-Bots |
| **Priorität** | P1 |
| **Horizont** | H1 |
| **Aufwand** | S (≤ ½ Tag) + Verifikation der Inventar-Persistenz |
| **Abhängig von** | – (OPS-Epic: reproduzierbare Labor-Starts nutzen `remove`/`spawn`) |
| **Quelle** | BACKLOG #14, LEARNINGS „Prüfungen beschuldigten das Inventar …“ (Nebenfund) |
| **Status** | offen |

## User Story
Als Labor-Betreiber möchte ich, dass `aibrain remove` den virtuellen Spieler samt Entity aus Welt
und Spielerliste entfernt, damit Prüfungen keinen Phantom-Körper lesen und `spawn` keinen
Doppelgänger erzeugt.

## Ausgangslage (Ist-Zustand)
- **Beleg** (BACKLOG #14, 2026-12-06 22:34): Nach `aibrain remove` (Antwort „AIBrain entfernt.“)
  meldet `aibrain status` „Kein AIBrain aktiv.“, aber `list` zeigt weiter
  `1 of a max of 20 players online: AIBrain`. `data get entity AIBrain Inventory` liefert 36 Stacks.
  `kill AIBrain` antwortet „Killed AIBrain“, `Pos` und `Health 20.0f` bleiben unverändert.
  Eine Prüfung fand `minecraft:iron_ingot x3` bei „kein AIBrain aktiv“.
- Code `bot/BotManager.java#remove()`:
  1. `saveInventoryToDisk(removed)` (JSON `config/aibrain/<name>-inventory.json`),
  2. `bot = null`,
  3. `removed.connection.disconnect(...)`,
  4. `removed.discard()`.
  Es fehlt `server.getPlayerList().remove(removed)`.
- `bot/FakeConnection.handleDisconnection()` ist absichtlich leer, mit dem Kommentar „the fake player
  is removed explicitly by BotManager“. Den Disconnect-Pfad von Vanilla (`onDisconnect` →
  `PlayerList.remove`) gibt es also nicht. `discard()` entfernt die Entity nur aus dem Level. Die
  Spielerliste behält sie, und Selektoren per Name (`data get entity AIBrain`) finden sie dort.
- `spawn()` entfernt zwar alte Einträge mit demselben Namen (`getPlayerList().remove(stale)`), aber
  erst beim nächsten Spawn.
- **Nebenrisiko Inventar-Duplikat (?):** `PlayerList.remove()` speichert die Spielerdaten
  (`world/players/data/<uuid>.dat`, LEARNINGS „Spielerdaten überleben den Serverneustart“).
  `placeNewPlayer()` lädt sie beim nächsten Spawn, und `restoreInventoryFromDisk()` **addiert**
  danach den JSON-Inhalt. Hinweis aus `runs.jsonl`: Zwischen zwei Läufen ohne Spielhandlung wuchs der
  Bestand (`inventory_start` 23:43: `iron_ingot 3, torch 14` → 23:54: `iron_ingot 24, torch 64`).
  Ein Duplikat ist eine plausible Erklärung, aber nicht bewiesen.

## Ziel (Soll-Zustand)
Nach `aibrain remove` gibt es keinen Spieler `AIBrain` in `list`, keine Entity, und das Inventar
liegt **genau einmal** auf der Platte. Nach `aibrain spawn` hat der Bot exakt dieses Inventar.

## Umsetzung
Ursachenhypothesen, nach Wahrscheinlichkeit geordnet:
1. **`PlayerList.remove` fehlt in `remove()`** (Code-Lesung, oben). *Bestätigung:* `list` nach
   `remove` (heute: Bot noch gelistet).
2. **`kill` wirkt nicht, weil die entfernte Entity nicht mehr tickt** (`discard`). Der Tod wird nie
   verarbeitet (?). *Bestätigung:* entfällt, wenn nach Fix 1 keine Entity mehr existiert.
3. **Doppelte Inventarquelle** (`.dat` + JSON) beim Spawn. *Bestätigung:* Test aus Schritt 3.

Schritte:
1. **Fix 1** in `BotManager.remove()`:
   ```java
   AIBrainPlayer removed = bot;
   saveInventoryToDisk(removed);
   bot = null;
   respawnAtTick = -1;                       // kein Auto-Respawn eines entfernten Bots
   MinecraftServer owner = removed.level().getServer();
   if (owner != null && owner.getPlayerList().getPlayer(removed.getUUID()) == removed) {
       owner.getPlayerList().remove(removed);  // Vanilla: speichert .dat, entfernt aus Level und Liste, sendet REMOVE-Paket
   }
   if (!removed.isRemoved()) {
       removed.discard();
   }
   ```
   `connection.disconnect(...)` entfällt. Es sendet über die Fake-Verbindung nichts und hat keine
   Wirkung.
2. **Respawn-Konflikt:** `onBotDied` ignoriert Tode, wenn `bot == null` (bereits so). Zusätzlich
   bricht `remove()` einen geplanten Respawn ab (`respawnAtTick = -1`, s. o.).
3. **Inventar-Quelle festlegen (Hypothese 3), eine Variante umsetzen:**
   - Messung zuerst: Bot mit bekanntem Inventar (`reset_inventory` aus `lab.py`: `stick 8`) →
     `aibrain remove` → `aibrain spawn` → NBT. Erwartet `stick 8`. Bei `stick 16` ist das Duplikat
     bewiesen.
   - **Empfohlener Fix bei Duplikat:** In `spawn()` nach `placeNewPlayer` und vor
     `restoreInventoryFromDisk` das Inventar leeren (`player.getInventory().clearContent()`),
     **wenn** eine JSON-Datei existiert. JSON ist dann die einzige Quelle. Das passt zu
     `lab.py#reset_inventory`, das genau diese Datei schreibt.
4. `BotCommands` `remove`: Antwort um die Zahl gespeicherter Stacks ergänzen
   („AIBrain entfernt, 12 Stacks gesichert.“).

## Akzeptanzkriterien
- [ ] AC1: Nach `aibrain remove`: `list` → `0 of a max of 20 players online` (bzw. ohne `AIBrain`),
  `data get entity AIBrain Pos` → „No entity was found“ (BACKLOG #14 Prüfung).
- [ ] AC2: `aibrain remove` → `aibrain spawn` → `list` zeigt genau einen `AIBrain`. Dreimal
  wiederholt bleibt es bei einem.
- [ ] AC3: Inventar-Rundreise: `reset_inventory({"minecraft:stick": 8})` (lab.py-Helfer) →
  `aibrain spawn` → NBT `stick 8`. `aibrain remove` → `aibrain spawn` → NBT weiterhin `stick 8`
  (kein Zuwachs). Wiederholt nach einem Server-Neustart (`docker compose restart mc`).
- [ ] AC4: Ein `lab.py`-Lauf mit `start_inventory` (`bow-from-spider`) zeigt in `inventory_start`
  exakt das gesetzte Inventar.
- [ ] AC5: `farm-wheat`-Infrastrukturtest aus BACKLOG #10 (Bot nach 14 s per `remove` entfernt)
  liefert weiterhin `infra: bot offline (Kein AIBrain aktiv)`, und die Prüfung liest kein Inventar
  mehr (`data get entity` leer).

## Testplan
- **Unit:** schwer ohne Server. `BotDeathTest` erweitern: `respawnPending()` ist nach `remove()` false
  (die Logik der Felder in eine testbare Methode `static void clearRespawn()` ziehen).
- **Live (Docker):** AC1–AC3 per `python3 scripts/rcon.py`. Danach `python3 scripts/lab.py --id bow-from-spider`
  für AC4 (der Szenarioausgang ist egal, nur `inventory_start` zählt).

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen): `PlayerList.remove` + JSON als einzige Inventarquelle | Vanilla-Pfad, Lab-Reset bleibt einfach | `.dat`-Inventar wird ignoriert, sobald JSON existiert | Standard |
| B: `FakeConnection.handleDisconnection()` ruft `PlayerList.remove` (Vanilla-Disconnect simulieren) | Auch Kicks entfernen den Bot sauber | Wird nie getickt (`Connection.tick` läuft nicht), wirkt also nicht ohne weiteren Hook | ergänzend, wenn Kicks auftreten |
| C: `.dat` als einzige Quelle, JSON abschaffen | Vanilla-treu | `lab.py#reset_inventory` müsste NBT schreiben (nur offline möglich) | wenn OPS-Epic Welt-Templates einführt |

**Was wäre, wenn …**
- … `PlayerList.remove` eine Exception wirft, weil die Fake-Verbindung kein Paket senden kann →
  `send` ist überschrieben (no-op). Falls doch: try/catch mit Log und danach `discard()`.
- … der Bot im Nether ist → `PlayerList.remove` nutzt das Level des Spielers. Ein Test im Nether
  gehört ins `blaze_test.py`-Setup.
- … ein Mensch mit gleichem Namen online ist (Offline-Mode, Name `AIBrain`) → die Prüfung
  `getPlayer(uuid) == removed` verhindert, dass ein fremder Spieler entfernt wird.
- … Schritt 3 kein Duplikat zeigt → Hypothese 3 als widerlegt in LEARNINGS notieren. Das
  Inventarwachstum aus `runs.jsonl` braucht dann eine eigene Erklärung, eigener Backlog-Eintrag.

## Risiken und offene Fragen
- (?) Verhalten von `PlayerList.remove` in 26.3 für Spieler ohne echten Netzwerk-Kanal ist ungetestet.
  Zuerst im Docker-Server prüfen.
- Offene Entscheidung: JSON oder `.dat` als maßgebliche Inventarquelle (Alternativen A/C).

## Definition of Done
Siehe `docs/TODO.md`. BACKLOG #14 schließen, HANDOVER §6 „Mehrfaches `aibrain spawn` …“ aktualisieren.
