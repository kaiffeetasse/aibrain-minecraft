# BOT-12 · Beharrlichkeit: Aufgabe erfüllen statt „no path"

| Feld | Wert |
|---|---|
| **Epic** | BOT – Robustheit des Server-Bots |
| **Priorität** | **P0** (Produktregel: ein akzeptierter Auftrag wird erfüllt) |
| **Horizont** | H1 |
| **Aufwand** | M (2–3 Tage) |
| **Abhängig von** | BOT-5 (weite Ziele), TOK-2 (Skills), CMP-13 (Wissensquelle) |
| **Quelle** | Projektinhaber 2026-12-08: „bei 'no path … budget exhausted' soll er länger strategischer suchen … der Agent MUSS die Aufgaben erfüllen" |
| **Status** | offen |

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

- [ ] AC1 **Budget-Retry:** künstlich zu kleines Budget (500) → identischer Auftrag gelingt mit
      Stufe 1; `attempts[0].strategy == "budget_retry"`.
- [ ] AC2 **Etappen:** Ziel 300 Blöcke entfernt in unwegsamem Gelände → Erfolg über Wegpunkte,
      `hops >= 2`, kein `no path` im Endergebnis.
- [ ] AC3 **Umweg:** Mauer/Graben auf der direkten Linie → Bot umgeht sie (Stufe 3) und kommt an.
- [ ] AC4 **Wissen:** Auftrag „fäll 10 Fichten" ab `0,68,0` auf `mc.kai.gg` **ohne Teleport/Cheats** →
      Erfolg, `gained == 10`; `strategies_tried` enthält mindestens `budget_retry` und `waypoints`
      oder `knowledge`.
- [ ] AC5 **BLOCKED mit Beleg:** Ziel in einem See ohne Landweg → `ok:false`, `blocked:true`,
      `scanned_chunks > 0`, `strategies_tried` vollständig; **kein** Freitext-„no path" als Ergebnis.
- [ ] AC6 **Regression:** bestehende Walk-/Skill-Tests grün, ein Versuch bleibt unter 25 000 Knoten und
      unter 120 s (kein Endlos-Suchen).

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
