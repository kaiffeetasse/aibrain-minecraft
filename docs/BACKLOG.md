# Backlog

Offene Punkte, die das Stundenlabor abarbeitet. Reihenfolge = Priorität.
Der Cronjob liest diese Datei und nimmt sich bei einem bestandenen Szenario den obersten Punkt.

## 1. Collect-Schleifen bei unerreichbaren Drops — erledigt 2026-12-06

- **Beobachtung:** Im Lauf `wood-to-sword` (bestanden) lief `collect` dreimal in den Timeout
  (`collect[ticks=188] … [ticks=588]`), weil Drops hinter einem Hindernis lagen.
- **Fix:** `CollectItemsTask` merkt sich Drops, die 80 Ticks lang nicht näher kommen, überspringt sie
  und meldet `ok:false` mit `unreachable`, wenn das Inventar nicht gewachsen ist.
- **Beleg:** Log „skipping unreachable drop minecraft:dirt at 98, 134, -32" und Abschluss nach 179
  Ticks (vorher 600), plus Test mit einem Drop in einem Obsidian-Käfig.

## 2. Planloses Wandern vor dem ersten Crafting

- **Beobachtung:** Zwischen Schritt 9 und 29 lief der Agent kreuz und quer (`planning to 97,134,-27`,
  `planning to 91,126,-26`), obwohl sechs Stämme im Inventar lagen.
- **Ziel:** Wenn das Inventar die Zutaten für den nächsten Schritt bereits enthält, darf kein
  `move_to` mehr als 8 Blöcke entfernt geplant werden; der Agent soll craften.
- **Prüfung:** `first_craft_step` im Lauf-Datensatz soll < 20 liegen (neu: `scripts/lab.py` misst die
  Tool-Aufrufe und den ersten `craft` im Logfenster des Laufs).
- **Stand 2026-12-06:** Systemprompt-Regel ergänzt (Inventar vor weitem `move_to` prüfen) und Messgröße
  gebaut. Lauf `wood-to-sword` 01:51 zeigt `first_craft_step: 35` → Ziel verfehlt. Der Lauf startete
  jedoch mit wiederhergestelltem Inventar in einer Obsidian-Luftasche, taugt also nicht als saubere
  Messung. Punkt bleibt offen, nächste Messung mit leerem Startinventar wiederholen.

## 3. Guides für Drittmods

- **Ziel:** `scripts/fetch_guides.py` um Kategorien für installierte Fremdmods erweitern
  (`list_mods` liefert die IDs), damit der Agent Mod-Mechaniken nachschlagen kann.

## 4. `WalkTask` akzeptiert 2 Blöcke Fehlabstand als Ankunft

- **Beobachtung:** `walk[3/3] -> OK {"arrived":true,"pos":[99,135,-28],"goal":[99,133,-28]}` — der Bot
  stand zwei Blöcke über dem Ziel und meldete Erfolg.
- **Ursache:** `WalkTask.finish()` prüft nur `distance > 2.0`; zwei Blöcke vertikal sind genau 2.0.
- **Ziel:** Ankunft nur bei horizontal ≤ 1,5 Blöcken **und** vertikal ≤ 1 Block; sonst `arrived:false`.

## 5. Labor-Läufe starten nicht reproduzierbar

- **Beobachtung:** Ein Lauf startete mit `Restored 8 inventory stacks`, ein anderer mit leerem Inventar,
  ohne dass der Datensatz das ausweist.
- **Ziel:** `runs.jsonl` soll das Startinventar (`inventory_start`) festhalten; für Szenarien mit
  Werkzeugpflicht vorher bewusst das Inventar zurücksetzen (Testaufbau im Lauf dokumentieren).

## Erledigt

### Inventar überlebt keinen Serverneustart — erledigt 2026-12-06

- **Beobachtung:** `aibrain spawn` erzeugte einen neuen Spieler mit leerem Inventar.
- **Fix:** `BotManager.remove()` schreibt das Inventar nach `config/aibrain/<name>-inventory.json`,
  `spawn()` liest es für denselben Namen wieder ein.
- **Beleg:** 3 Erde abgebaut → `aibrain remove` → Datei `{"items":[{"id":"minecraft:dirt","count":3}]}`
  → `aibrain spawn` → NBT zeigt wieder `3 × minecraft:dirt`.
- **Nachtrag:** Beim Serverstop (`/stop`) wird das Inventar ebenfalls gespeichert; dadurch starten Läufe
  nicht zwangsläufig leer (siehe Punkt 5).
