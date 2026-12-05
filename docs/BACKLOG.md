# Backlog

Offene Punkte, die das Stundenlabor abarbeitet. Reihenfolge = Priorität.
Der Cronjob liest diese Datei und nimmt sich bei einem bestandenen Szenario den obersten Punkt.

## 1. Collect-Schleifen bei unerreichbaren Drops

- **Beobachtung:** Im Lauf `wood-to-sword` (bestanden) lief `collect` dreimal in den Timeout
  (`collect[ticks=188] … [ticks=588]`), weil Drops hinter einem Hindernis lagen. Der Bot hat die
  restlichen Schritte mit Suchen verbracht, statt weiterzucraften.
- **Ziel:** `collect_items` gibt nach zwei erfolglosen Anläufen auf, überspringt den Drop und meldet
  ihn als „unerreichbar" — statt in eine neue Collect-Runde zu gehen.
- **Prüfung:** Szenario, bei dem ein Drop absichtlich unerreichbar liegt (z. B. hinter Glas), muss
  innerhalb von 30 Sekunden mit `ok:false, reason:"unreachable"` enden.

## 2. Planloses Wandern vor dem ersten Crafting

- **Beobachtung:** Zwischen Schritt 9 und 29 lief der Agent kreuz und quer (`planning to 97,134,-27`,
  `planning to 91,126,-26`), obwohl sechs Stämme im Inventar lagen.
- **Ziel:** Wenn das Inventar die Zutaten für den nächsten Schritt bereits enthält, darf kein
  `move_to` mehr als 8 Blöcke entfernt geplant werden; der Agent soll craften.
- **Prüfung:** Im Szenario `wood-to-sword` soll die Crafting-Phase vor Schritt 20 beginnen.

## 3. Inventar überlebt keinen Serverneustart

- **Beobachtung:** `aibrain spawn` erzeugt einen neuen Spieler mit leerem Inventar; erspielte Sachen
  sind nach einem Neustart weg.
- **Ziel:** Inventar beim Entfernen/Stoppen in `config/aibrain/<name>-inventory.json` sichern und beim
  Spawn wiederherstellen (nur für denselben Namen).
- **Prüfung:** Szenario `inventory-persist`: Item aufnehmen, Server neu starten, Bot spawnen, Item
  muss noch da sein.

## 4. Guides für Drittmods

- **Ziel:** `scripts/fetch_guides.py` um Kategorien für installierte Fremdmods erweitern
  (`list_mods` liefert die IDs), damit der Agent Mod-Mechaniken nachschlagen kann.
