# Erkenntnisse

Jede Zeile ist aus einem echten Lauf belegt (RCON-Prüfung oder Log), keine Vermutung.
Der Stunden-Cronjob ergänzt diese Datei.

## 2026-12-05 · Bogen-Angriff serverseitig

- **Erkenntnis:** `releaseUsingItem()` löst bei einem rein serverseitigen Spieler nichts aus; es wird kein Pfeil gespawnt und kein Pfeil verbraucht.
- **Ursache:** Der Vanilla-Bogen wartet auf ein „release use item"-Paket, das nur ein echter Client schickt.
- **Fix:** `ShootTask` erzeugt die `Arrow`-Entity selbst (`new Arrow(level, bot, …)`, `shoot(dx, dy, dz, 2.6f, 0.4f)`) und zieht einen Pfeil aus dem Inventar ab.
- **Beleg:** Blaze getötet, `target health 0.0`, Pfeile 32 → 14, danach kein Blaze-Entity mehr in der Welt.

## 2026-12-05 · Doppelte virtuelle Spieler

- **Erkenntnis:** `aibrain spawn` erzeugte bei jedem Aufruf einen weiteren `ServerPlayer` mit gleichem Namen; bis zu vier „AIBrain" waren gleichzeitig online.
- **Ursache:** Der statische Handle überlebt keinen Serverneustart, die Spielerliste behält die alten Einträge.
- **Fix:** `spawn` entfernt zuerst alle Spieler mit diesem Namen (`getPlayerList().remove`).
- **Beleg:** Drei Spawns hintereinander → `list` zeigt genau einen Spieler; Inventarabfragen liefern wieder echte Werte.

## 2026-12-05 · Falsche Ankunft beim Laufen

- **Erkenntnis:** `move_to` meldete `arrived=true, ticks:1`, ohne dass sich der Bot bewegte.
- **Ursache:** Ein zusammengeklappter Pfad (Start = Ziel) wurde als Ankunft gewertet.
- **Fix:** `WalkTask` prüft die echte Distanz zum Ziel und scheitert, wenn mehr als zwei Blöcke fehlen.
- **Beleg:** Nach dem Fix lief der Bot von x=96.0 nach x=88.0 (acht Blöcke West) und meldete korrekt Erfolg.

## 2026-12-06 · Collect meldete Erfolg ohne Item

- **Erkenntnis:** `collect_items` lief 30 Sekunden in den Timeout und gab `ok:true` zurück, auch wenn nichts aufgesammelt wurde — der Agent wiederholte dieselbe hoffnungslose Suche.
- **Ursache:** Keine Fortschrittsprüfung; `finish()` setzte immer `ok:true`.
- **Fix:** Drops, die 80 Ticks nicht näher kommen, werden übersprungen (`skipping unreachable drop`); `ok` hängt jetzt am Inventar-Delta (`gained`) und wird sonst `false` mit `unreachable`.
- **Beleg:** Log „CollectItemsTask ok after 179 ticks: unreachable drops skipped" statt 600 Ticks Timeout.

## 2026-12-06 · Inventar überlebt Neustart

- **Erkenntnis:** Nach `aibrain remove` + `aibrain spawn` war das Inventar leer.
- **Fix:** `BotManager.remove()` speichert nach `config/aibrain/<name>-inventory.json`, `spawn()` lädt für denselben Namen.
- **Beleg:** 3 Erde → remove → Datei mit `minecraft:dirt ×3` → spawn → NBT wieder `3 × minecraft:dirt`.

## 2026-12-06 · Aufgabe fiel aus dem Kontextfenster

- **Erkenntnis:** Der Agent beendete den Auftrag „6 Stämme → Holzschwert" mit `OK` und der Begründung „No explicit task was given", obwohl er zuvor Stämme abgebaut hatte. Ergebnis: 6 Stämme im Inventar, 0 Stöcke, kein Schwert.
- **Ursache:** `trimmedHistory()` schnitt bei vollem Kontextfenster die ursprüngliche Aufgaben-Nachricht weg; übrig blieben Systemprompt und die letzten Tool-Ergebnisse.
- **Fix:** Systemprompt und Aufgaben-Nachricht werden gepinnt, nur der Verlauf dazwischen rollt (`roleOf`-Hilfsmethode, Tail beginnt nie mit einem verwaisten Tool-Ergebnis).
- **Beleg:** erneuter Lauf von `wood-to-sword` nach dem Deploy.

## 2026-12-05 · Werkzeugpflicht

- **Erkenntnis:** `mine_nearest` lief bei Stein ohne Spitzhacke eine Stunde auf `0/40`.
- **Ursache:** Keine Prüfung, ob das Inventar den Block überhaupt abbauen kann.
- **Fix:** `isCorrectToolForDrops`-Prüfung vor dem Mining plus 20-Sekunden-Stall-Wächter; Abbruch mit „needs a pickaxe".
- **Beleg:** Szenario `wooden-pickaxe-stone` im Stundenlabor.
