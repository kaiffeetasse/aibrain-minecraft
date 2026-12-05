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
- **Prüfung:** Im Szenario `wood-to-sword` soll die Crafting-Phase vor Schritt 20 beginnen.

## 3. Inventar überlebt keinen Serverneustart — erledigt 2026-12-06

- **Beobachtung:** `aibrain spawn` erzeugt einen neuen Spieler mit leerem Inventar.
- **Fix:** `BotManager.remove()` schreibt das Inventar nach `config/aibrain/<name>-inventory.json`,
  `spawn()` liest es für denselben Namen wieder ein.
- **Beleg:** 3 Erde abgebaut → `aibrain remove` → Datei `{"items":[{"id":"minecraft:dirt","count":3}]}`
  → `aibrain spawn` → NBT zeigt wieder `3 × minecraft:dirt`.

## 4. Guides für Drittmods

- **Ziel:** `scripts/fetch_guides.py` um Kategorien für installierte Fremdmods erweitern
  (`list_mods` liefert die IDs), damit der Agent Mod-Mechaniken nachschlagen kann.
