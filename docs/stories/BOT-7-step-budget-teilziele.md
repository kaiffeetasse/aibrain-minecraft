# BOT-7 · Step-Budget messen, pro Aufgabe setzen und an geprüfte Teilziele koppeln

| Feld | Wert |
|---|---|
| **Epic** | BOT – Robustheit des Server-Bots |
| **Priorität** | P1 |
| **Horizont** | H1 |
| **Aufwand** | L (3–5 Tage), drei Teil-PRs (7a Messung, 7b Budget pro Aufgabe, 7c Teilziele) |
| **Abhängig von** | – (AI-Epic, falls dort ein Planer entsteht; WEB-Epic für die Kostenanzeige) |
| **Quelle** | KNOWN_ISSUES #7, KNOWN_ISSUES #20 (Step-Limit), TODO P0-4 („Step-Budget ≥ 250“), TODO P2 „Kosten“ |
| **Status** | offen |

## User Story
Als Projektinhaber möchte ich wissen, wie viele Schritte und Tokens eine Aufgabe kostet, das Budget
pro Aufgabe festlegen und lange Aufgaben in geprüfte Teilziele zerlegen, damit der Agent nicht
mitten in einer Survival-Aufgabe abbricht und ich Kosten gegen Nutzen abwägen kann.

## Ausgangslage (Ist-Zustand)
- `config/AIBrainConfig.maxSteps()`: Default im Code **24** (Konfig-Neuanlage schreibt ebenfalls
  24). KNOWN_ISSUES #7 nennt „Default 60“, die Doku ist also veraltet. Die Docker-Konfig
  (`docker/mc-data/config/aibrain.json`) setzt `agent.maxSteps: 200`.
- Zwei Definitionen von „Schritt“:
  - `AgentController.sendRequest()` zählt **Modell-Anfragen** (`step++`). Eine Anfrage kann mehrere
    Tool-Calls enthalten.
  - `scripts/lab.py#agent_steps_since` zählt **Tool-Zeilen** im Log.
  - Deshalb stehen in `runs.jsonl` Läufe mit `steps: 255/256/268` und gleichzeitig
    `step limit reached (200)`.
- Belege für das Limit: `shelter-night` 2026-12-06 03:24, 05:58, 06:15, 07:41, 09:03, 09:22,
  10:38, 10:51, 11:18, 17:59, 18:07, 20:17 enden alle mit `FAIL agent: step limit reached (200)`.
  Der PASS 21:20 brauchte dagegen **30** Schritte. Das Budget wurde also von Fehlern verbraucht,
  nicht von nötiger Arbeit.
- Kosten: `agent/LlmClient.chat()` liest `usage` aus der Antwort nicht aus. Token-Verbrauch ist
  unbekannt. KNOWN_ISSUES #7 will den Default erst anheben, „sobald Token-Kosten gemessen sind“.
- Kontext: `maxHistoryMessages` 40. `trimmedHistory()` pinnt System und Task, alles dazwischen
  rollt. Erledigte Stufen gehen aus dem Kontext verloren (vgl. LEARNINGS „Aufgabe fiel aus dem
  Kontextfenster“).

## Ziel (Soll-Zustand)
- Jeder Lauf protokolliert Modell-Anfragen, Tool-Calls, Prompt- und Completion-Tokens.
- Das Budget ist pro Aufgabe setzbar (Lab-Szenario, Survival-Test, Befehl).
- Optional zerlegt der Agent die Aufgabe in Teilziele mit **maschinell geprüftem** Abschluss. Jedes
  geprüfte Teilziel bringt Zusatzbudget und wird als kurze Zusammenfassung im Kontext gepinnt.

## Umsetzung
Ursachenhypothesen für „Agent bricht mitten ab“, nach Wahrscheinlichkeit:
1. **Budget wird durch Fehlschleifen verbraucht** (gleiche Fehler, Umwege). *Bestätigung:* Anteil
   der Tool-Calls mit `ok:false` je Lauf (7a). Bei > 40 % hilft mehr Budget nicht.
2. **Budget zu klein für mehrstufige Aufgaben** (Survival braucht laut KNOWN_ISSUES ~200).
   *Bestätigung:* Läufe, die mit `step limit` enden, aber im letzten Viertel noch neue Stufen
   abschließen (Inventarzuwachs im Log).
3. **Kontextverlust** führt zu Wiederholungen. *Bestätigung:* gleiche Tool+Argument-Paare mit
   großem Abstand (> 40 Nachrichten) im Log.

### 7a – Messung (zuerst)
1. `LlmClient.chat()`: `usage.prompt_tokens` und `usage.completion_tokens` aus der Antwort lesen
   (falls vorhanden). `AgentController` summiert pro Aufgabe (`tokensIn`, `tokensOut`, `requests`,
   `toolCalls`, `toolFailures` = Ergebnisse mit `"ok":false`).
2. Beim Ende (`finishAgent`/`fail`) eine Logzeile
   `Agent usage: requests=… tool_calls=… failures=… tokens_in=… tokens_out=…` und dieselben Werte in
   `lastResult` anhängen (`… [usage requests=…]`).
3. `scripts/lab.py` und `scripts/survival_test.py` parsen die Zeile und schreiben
   `"usage":{…}` in `runs.jsonl`.
4. `KNOWN_ISSUES #7` korrigieren (Default 24, zwei Zähldefinitionen).

### 7b – Budget pro Aufgabe
1. `AgentController.submit(String task, int maxSteps)` (Overload, `-1` = Config). Das Budget zählt
   weiter Modell-Anfragen, der Name wird aber eindeutig: `requestBudget`.
2. `command/BotCommands`: `aibrain task` akzeptiert das Präfix `--steps N` (`N` 10–1000).
3. `lab.py`: Szenario-Schlüssel `max_steps` → `aibrain task --steps N …`. `survival_test.py`
   ebenso (Parameter `--steps`, Default 300).
4. Schutz: Der Config-Schlüssel `agent.maxStepsCap` (Default 1000) begrenzt jede Anfrage nach oben.

### 7c – Geprüfte Teilziele (nur wenn 7a Hypothese 2 oder 3 bestätigt)
1. Neue Tools in `agent/tools/CoreTools` (oder eigene Klasse `PlanTools`):
   - `set_plan` mit Schema
     `{"stages":[{"name":"string","check":{"type":"has_item|at_position|block_at","item":"…","count":1,"x":0,"y":0,"z":0,"block":"…"}}]}`
     (max. 8 Stufen). Antwort: `{"ok":true,"stages":n,"budget_per_stage":k}`.
   - `stage_done` mit `{"index":int}`. Java prüft `check` gegen die Welt (`InventoryTools.count`,
     `bot.blockPosition()` ±1, `level.getBlockState`). Nur bei bestandener Prüfung:
     `{"ok":true,"verified":true,"bonus_steps":k}` und `requestBudget += k`
     (Config `agent.stageBonus`, Default 40). Sonst
     `{"ok":false,"verified":false,"error":"check failed: have 2 of 3 minecraft:string"}`.
2. `trimmedHistory()`: Nach System und Task wird eine dritte gepinnte Nachricht
   `"[plan] stage 1 ✓ (verified: wooden_sword x1) · stage 2 … (current)"` eingefügt und bei jeder
   Änderung ersetzt.
3. Systemprompt unter „MULTI-STAGE JOBS“: „For jobs with more than 2 stages call set_plan first and
   stage_done after each verified stage.“

## Akzeptanzkriterien
- [ ] AC1 (7a): Drei neue `runs.jsonl`-Datensätze (Lab und Survival) enthalten `usage` mit
  `requests`, `tool_calls`, `failures`, `tokens_in`, `tokens_out` > 0.
- [ ] AC2 (7b): `aibrain task --steps 5 "…"` endet im Log mit `step limit reached (5)`. Ein
  Lab-Szenario mit `max_steps: 300` zeigt im Log `budget 300`.
- [ ] AC3 (7c): `set_plan` mit Stufe `has_item minecraft:stick 4`. `stage_done` vor dem Craften →
  `verified:false`. Nach dem Craft (NBT bestätigt ≥ 4 Stöcke per `data get entity`) →
  `verified:true` und `bonus_steps`. Beides im Log.
- [ ] AC4: `survival_test.py` mit 7c besteht 2 von 3 Läufen 7/7. Die Token-Summe pro Lauf steht in
  `runs.jsonl` und wird in `docs/PROGRESS.md` bzw. `KNOWN_ISSUES #7` als Richtwert genannt.

## Testplan
- **Unit:** `AgentUsageTest` (Summierung aus Fake-Antworten mit/ohne `usage`), `StageCheckTest`
  (reine Prüffunktion `check(type, inventoryCounts, pos, blockAt)`), `TrimmedHistoryTest`
  (Plan-Nachricht bleibt bei 100 Nachrichten erhalten; Tail beginnt nie mit `tool`).
  `scripts/test_lab_metrics.py`: Parser der `Agent usage`-Zeile.
- **Live:** AC2 per RCON. AC3 mit einer kurzen Agent-Aufgabe („craft 4 sticks, use set_plan“). AC4
  über drei Survival-Läufe.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen): messen → Budget pro Aufgabe → geprüfte Teilziele mit Bonus | Budget wächst nur mit belegtem Fortschritt, Kosten sichtbar | Zwei neue Tools, Prompt-Änderung | Standard |
| B: Default global auf 300 | Sofort | Fehlschleifen kosten mehr Tokens, kein Erkenntnisgewinn | nur als Übergang für Survival |
| C: Externer Planer (zweites Modell zerlegt die Aufgabe) | Saubere Trennung | Doppelte Kosten, neues Fehlerbild | AI-Epic, wenn 7c nicht reicht |
| D: Budget in Zeit statt Schritten | Näher an „Nacht überleben“ | Modell-Latenz verfälscht | nein |

**Was wäre, wenn …**
- … das Modell `stage_done` ohne Erfüllung spammt → jede Ablehnung zählt als Schritt, und der
  Loop-Guard (4 identische Calls) greift. Bonus gibt es nur bei `verified:true`.
- … die Antwort kein `usage` enthält (anderes Gateway) → Felder `null`, Log `usage unavailable`.
  Keine Exception.
- … eine Stufe sich nicht maschinell prüfen lässt („überlebe die Nacht“) → `check` ist optional. Ohne
  `check` gibt es keinen Bonus. Erlaubte Typen werden bei Bedarf ergänzt (`time_of_day`, `alive`).
- … der Agent den Plan nicht nutzt → 7a/7b wirken trotzdem. 7c wird nach drei Läufen ohne
  `set_plan` als „nicht angenommen“ in LEARNINGS dokumentiert.

## Risiken und offene Fragen
- (?) DeepSeek liefert `usage` laut OpenAI-kompatiblem Schema. Vor 7a mit einer Antwort im Log prüfen.
- Kostenbudget in Euro bzw. Token-Grenze pro Tag: Entscheidung des Projektinhabers (OPS/WEB).
- Offene Entscheidung: Ob TODO P0-4 (≥ 250) per Szenario-`max_steps` umgesetzt wird oder entfällt
  (siehe BOT-1).

## Definition of Done
Siehe `docs/TODO.md`. KNOWN_ISSUES #7 mit gemessenen Richtwerten (Schritte, Tokens) aktualisieren.
