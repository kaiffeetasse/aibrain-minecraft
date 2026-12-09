# Experimente: Token-Diät und deterministische Skills

> Erzeugt teils von `scripts/bench.py --report`, Deutungen von Hand. Jede Zahl ist aus
> `state/runs.jsonl` reproduzierbar (Filter: `kind=bench`, `variant=A`, `control` nicht gesetzt,
> `infra` leer). Die Rohzeilen je Aufgabe stehen in `testserver-survival/config/aibrain/telemetry/usage.jsonl`.

## Entscheidungsregel

Eine Variante X **schlägt** A, wenn

(a) Erfolgsquote(X) ≥ Erfolgsquote(A) − 5 Prozentpunkte **und** die untere Wilson-Grenze von X
≥ untere Grenze von A − 10 Prozentpunkte,
(b) Median-Tokens(X) ≤ 20 % von A (also ≥ 80 % weniger) **oder** Kosten pro Erfolg ≤ 25 % von A,
(c) Median-Dauer(X) ≤ 1,5 × A.

Urteil je Variante: `besser`, `gleich`, `schlechter` oder `unklar (n zu klein)`.

## Übersicht

| Experiment | Datum | Frage | Varianten | Ergebnis | Entscheidung |
|---|---|---|---|---|---|
| E-000 | 2026-12-08 | Baseline des heutigen Agenten (LLM-Schleife, 34 Tools) | A | siehe unten | Referenz für alle weiteren Experimente |

## E-000 · Baseline heutiger Agent

- **Frage/Hypothese:** Wie viele LLM-Aufrufe, Tokens, Dollar und Sekunden braucht der heutige
  Agent für acht kurze, einzeln geprüfte Aufgaben, und wie oft gelingt jede?
- **Aufbau:** Commit `68372ec` + TOK-1-Arbeitsstand, Modell `deepseek-chat`, kein Decision-Provider,
  Welt `testserver-survival` (Spawn 600,101,600; ohne OPS-1 kein Welt-Reset, Startpunkte aus
  `config/bench/starts.json`, je (Aufgabe, rep) ein anderer), 5 Wiederholungen, Sprache im Wechsel
  de/en, gestartet 2026-12-08 02:16 CET (Off-Peak).
- **Varianten-Config:** A = `pipeline loop`, `context.diet false`, `routing off`, `llm.model`
  aus `config/aibrain/agent.json`.
- **Ergebnis gesamt:**

<!-- E-000:auto:start -->
**Gesamt:** 40 gültige Läufe, 36 davon bestanden (90 %, 95-%-Wilson [77–96]), mittlere Kosten 0,0327 USD je Erfolg, 1,1773 USD für die ganze Baseline.

| Aufgabe | n | Erfolg (95 %-Wilson) | Median Calls | Median Tokens | Median USD | Median Dauer |
|---|---|---|---|---|---|---|
| B1-wood-10 | 5 (+2 INFRA) | 5/5 (100 % [57–100]) | 9 | 72233 | 0.0022 | 80 s |
| B2-stone-10 | 5 | 4/5 (80 % [38–96]) | 17 | 148584 | 0.0039 | 190 s |
| B3-wooden-pickaxe | 5 | 4/5 (80 % [38–96]) | 16 | 120388 | 0.0039 | 50 s |
| B4-kill-zombie | 5 | 5/5 (100 % [57–100]) | 6 | 42373 | 0.0017 | 30 s |
| B5-sand-8 | 5 | 4/5 (80 % [38–96]) | 9 | 68452 | 0.0020 | 90 s |
| B6-torches-8 | 5 (+1 INFRA) | 5/5 (100 % [57–100]) | 32 | 305107 | 0.0069 | 120 s |
| B7-wood-under-attack | 5 | 4/5 (80 % [38–96]) | 9 | 67747 | 0.0030 | 90 s |
| B8-stone-pickaxe | 5 | 5/5 (100 % [57–100]) | 57 | 622927 | 0.0437 | 210 s |

Die Spalte „n“ nennt gültige Läufe; INFRA-Läufe (Anbieter 503/Connection reset) stehen in Klammern und sind nicht in der Quote.

<!-- E-000:auto:end -->

- **Auffälligkeiten:**
  - INFRA getrennt gezählt (API 503 „Service is too busy", `Connection reset`, Timeout): solche
    Läufe sind keine Agenten-Ergebnisse und gehen nicht in die Quoten ein.
  - Die Startpunkte liegen ohne OPS-1 in einem bereits abgeholzten Waldstück; einzelne B1-Läufe
    starteten neben Baumstümpfen. Das ist der in TOK-1 genannte Vorbehalt gegen Startpunkte ohne
    Welt-Reset.
- **Deutung:** folgt mit der vollständigen Tabelle.
- **Entscheidung / nächste Schritte:** E-000 ist die Referenz. Die nächsten Experimente
  (E-001 Makro-Skills, E-003 Übersetzer, E-004 Regeln, E-006 günstiges Modell) vergleichen gegen
  diese Mediane.

## E-002 · Rollenvergleich (BIZ-2 AC4) — Stand 2026-12-09

**Frage:** Kostet eine Spezialisten-Rolle bei gleicher Aufgabe weniger als der Alleskönner?
**Daten:** `telemetry/usage.jsonl` auf `testserver-survival` (DeepSeek-Flash, Modellpreise aus `aibrain.json`),
eingetragen in die Web-Ledger-Zeile über `taskId` (BIZ-1 AC5), ausgelesen mit `scripts/usage_reconcile.py`.

| Rolle | Aufgabe | LLM-Aufrufe | USD | Dauer | Tool-Aufrufe | Ergebnis |
|---|---|---|---|---|---|---|
| farmer | Geh 3 Blöcke nach vorne und bleib stehen | 4 | 0,00169 | 11,6 s | 4 (`get_state`→`finish`) | OK, Position verifiziert |
| allrounder | Geh 3 Blöcke nach vorne und bleib stehen | 8 | 0,00198 | 19,4 s | 9 (3× `move_to` „no path“) | OK nach Wiederholung |
| farmer | pflanze 2 Fichten-Setzlinge auf Gras neben dir | 6 | 0,00262 | 13,2 s | 6 (`place_block` 2×, `scan_blocks` 2×) | OK, beide Setzlinge per Scan bestätigt |
| angler | Geh 3 Blöcke nach vorne und bleib stehen | 3 | 0,001739 | 14,0 s | 3 | OK |
| alchemist | Geh 3 Blöcke nach vorne und bleib stehen | 3 | 0,001806 | 4,1 s | 3 | OK |
| builder | Geh 3 Blöcke nach vorne und bleib stehen | 4 | 0,002151 | 10,6 s | 4 | OK |
| miner | Geh 3 Blöcke nach vorne und bleib stehen | 5 | 0,002174 | 8,6 s | 5 | OK |
| prospector | Geh 3 Blöcke nach vorne und bleib stehen | 5 | 0,002210 | 6,8 s | 5 | OK |
| lumberjack | Geh 3 Blöcke nach vorne und bleib stehen | 6 | 0,002367 | 8,2 s | 6 | OK |
| guard | Geh 3 Blöcke nach vorne und bleib stehen | 6 | 0,002462 | 8,6 s | 6 | OK |

- **Deutung (vorsichtig, 2026-12-09 04:32):** über alle neun Geh-Läufe **Median 0,002151 $**,
  min 0,001690 $ (farmer), max 0,002462 $ (guard); Median 5 LLM-Aufrufe (3–8). Gegen den
  Allrounder (8 Calls, 0,00198 $) sind nur farmer, angler und alchemist billiger; builder (+8,6 %),
  miner (+9,8 %), prospector (+11,6 %), lumberjack (+19,6 %) und guard (+24,3 %) liegen darüber.
  „Spezialist“ heißt also **nicht automatisch billiger** — der Rollen-Prompt und die Zufallswege
  der Welt kosten mehr als die kleinere Tool-Liste spart.
- **Grenze:** **n = 1 je Zelle**, verschiedene Startpositionen; das ist ein geordneter Startpunkt,
  keine Messung im statistischen Sinn.
- **Offen:** je Rolle dieselbe Aufgabe mit n ≥ 5 auf zurückgesetzter Welt (OPS-1), plus Erfolgsquote.
  AC4 ist mit je einem echten, per `role`-Feld zugeordneten Lauf je Beruf belegt; die belastbare
  Matrix bleibt ein Folgeschritt.

**Nachtrag 2026-12-09 02:20–02:45 (Rollen-Attribution + Anbieterstörung):**
`telemetry/usage.jsonl` schreibt seit diesem Lauf ein Feld `role` (Default `allrounder`,
gesetzt in `AgentController.setRole`, Test in `UsageMeterTest`) — damit ist jeder Lauf ohne
Handbuch-Zuordnung einer Rolle zuzuordnen.

- `gather_wood` unter `lumberjack` (RCON, `count 20`): **llm_calls 0** (Routine, kein Modell),
  aber `wanted 20 / have_before 6 / gained 35`, `floating_logs_left 79`, `trees_abandoned 10`,
  `failed_breaks 164`, 302 s. Die 79 hängenden Stämme stammen aus früheren Läufen (Welt nicht
  zurückgesetzt, OPS-1); der Überschuss kommt von „Baum zu Ende fällen“ (17er-Baum bei 24/26).
  → AC2 bleibt offen: 0-LLM-Teil belegt, „sauberer 20-Holz-Lauf“ nicht.
- `Geh 3 Blöcke nach vorne` unter `farmer`, 5 Dispatches (02:27–02:44): **1× OK**
  (6,5 s, 4 Calls, 0,000817 $, `role=farmer` im Datensatz), **4× FAIL** mit `0` Calls und 150 s
  `model call failed: request timed out` (zwei weitere Timeouts 02:31/02:33 unter `allrounder`-Rest).
  Das ist eine Anbieterstörung (DeepSeek), keine Rollen-Eigenschaft — die FAIL-Zeilen sind ehrlich
  (0 Calls, 0 $, kein erfundener Erfolg), taugen aber nicht als Messpunkt.
- **Konsequenz:** Die Matrix n ≥ 5 je Rolle wartet auf ein stabiles API-Fenster und eine
  zurückgesetzte Welt; die Attribution ist jetzt technisch sauber.

**Nachtrag 2026-12-09 04:17–04:32 (sauberer 20-Holz-Lauf + alle acht Berufe):**
- Die Welt trug noch Altlasten aus früheren Läufen; der Bot stand auf dem alten Spawn (600,101,600)
  und hatte 82 Stämme im Inventar. Für den sauberen Lauf per `tp` in einen unberührten Wald bei
  **344,101,600** versetzt (256 Blöcke vom Spawn, `locate biome minecraft:forest`).
- `aibrain tool gather_wood {"count":20,"radius":48}` unter `lumberjack`: **`gained 20`**
  (82→102), **`floating_logs_left 0`**, `trees_felled 3` (5+7+8 Stämme), `trees_abandoned 0`,
  `failed_breaks 0`, `columns_built 3 / column_left 0`, **`llm_calls 0`**, 2738 Ticks ≈ **137 s**.
  → AC2 erfüllt: 20 Holz, keine hängenden Stämme, kein Modellaufruf.
- Dieselbe Geh-Aufgabe danach unter allen acht Presets (je 1 Lauf, Rollenwechsel nur im Idle):
  Calls 3–6, USD 0,00169–0,00246, 4–14 s, alle **OK**; Rohdaten in `telemetry/usage.jsonl`
  (`role`-Feld), Tabelle oben.

## Geplant: E-001 · Decision Models als „System 1" (TOK-6)

- **Frage:** Treffen günstige Decision Models (Option wählen, kein freier Text) dieselbe
  Entscheidung wie der heutige LLM-Agent — bei welchen Kosten und welcher Latenz?
- **Daten:** 30 Entscheidungszustände aus E-000-Läufen (Tool-Liste + Zustand + gewählte Aktion
  + Ergebnis), Optionen je Zustand in zufälliger Reihenfolge.
- **Varianten:** R = Regeln (TOK-5) · D = DeepSeek-Tool-Call (heute) · M = Microsoft Decision-1
  (OpenRouter, 0,042 $/1 M Input) · optional S = Strands Decider lokal (2B, CPU).
- **Metrik:** Übereinstimmung mit der erfolgreichen Aktion, Erfolgsquote bei gleicher Aufgabe,
  Kosten und Median-Latenz; Urteil nach der Entscheidungsregel oben.
- **Voraussetzung:** TOK-3 und TOK-5 (Vergleichsarme), TOK-8 (Auswertung). Kein Produktivcode,
  bis E-001 „besser" oder „gleich" mit klarem Kosten-Vorteil zeigt.
- **Risiko:** Default-Option-Bias (97,5–99,9 % in der Literatur) → Reihenfolge randomisieren.
- **Vorab verifiziert (2026-12-08):** OpenRouter-Alpha-Endpoint antwortet HTTP 200,
  `microsoft/microsoft-decision-1-20261009`; Schema: `questions` als Objekt, `criteria` als
  Alternativen-Map; 398 ms und 0,0000032 USD pro Entscheidung (76 Input-Tokens).
