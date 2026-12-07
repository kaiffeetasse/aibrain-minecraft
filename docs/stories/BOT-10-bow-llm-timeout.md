# BOT-10 · `bow-from-spider`: LLM-Timeout sauber einordnen und nach der ersten Spinne weitersuchen

| Feld | Wert |
|---|---|
| **Epic** | BOT – Robustheit des Server-Bots |
| **Priorität** | P2 |
| **Horizont** | H1 |
| **Aufwand** | M (1–2 Tage), drei unabhängige Teile 10a/10b/10c |
| **Abhängig von** | BOT-7a (Usage-Messung, für Anfragegröße), AI-Epic (Prompt/Modellwahl) |
| **Quelle** | BACKLOG #17, `runs.jsonl` Lauf 2026-12-07 02:41 |
| **Status** | offen |

## User Story
Als Labor-Betreiber möchte ich, dass ein Modell-Timeout als Infrastruktur gezählt wird und der Bot
nach einer erlegten Spinne gezielt die nächste sucht, damit `bow-from-spider` nur aus fachlichen
Gründen scheitert.

## Ausgangslage (Ist-Zustand)
- **Beleg** (Lauf 02:41, BACKLOG #17): eine Spinne getötet, `string x2` im Inventar, danach um
  02:40:45 `FAIL agent: model request timed out` nach 158 Schritten. Für den Bogen fehlte ein
  dritter Faden.
- Code:
  - `agent/AgentController.java` (Z. 251): `requestDeadline = now + (timeoutSeconds + 15) * 1000`.
    Z. 193–196: Überschreitung → `fail("model request timed out")`, **ohne Wiederholung**.
  - `agent/LlmClient.java` (Z. 49): HTTP-Timeout `timeoutSeconds` (Config 120 s), `max_tokens` 4096.
    Jede Anfrage trägt die Schemas aller ~30 Tools und bis zu 40 Verlaufsnachrichten.
  - `scripts/lab.py` (Z. 590): Nur `no API key` gilt als Infrastruktur. `bot offline` wird
    ab Z. 603 als `infra` gespeichert. `model request timed out` zählt als normales FAIL.
  - `bot/tasks/AttackTask.findTarget`: Radius 24. Ohne Ziel endet der Task mit „no further
    targets“ und gibt keinen Hinweis auf weiter entfernte Mobs.

## Ziel (Soll-Zustand)
- Ein Modell-Timeout wird einmal wiederholt. Bleibt er bestehen, ist der Lauf `infra` statt FAIL.
- Jede Anfrage loggt Größe und Latenz.
- Nach einem Kill nennt das Ergebnis die nächste Spinne bis Radius 32, damit der Agent nicht
  planlos weiterreist.

## Umsetzung
Ursachenhypothesen für den Timeout, nach Wahrscheinlichkeit geordnet:
1. **Wachsende Anfragegröße** (große Tool-Ergebnisse wie `find_entities` mit Radius 128 und
   `get_state` mit Entity-Liste, dazu 40 Nachrichten) treibt die Antwortzeit über 120 s.
   *Bestätigung:* Teil 10a loggt Zeichen und Latenz je Anfrage. Steigt die Latenz mit der Größe?
2. **Vorübergehende Überlast des Anbieters** (DeepSeek). *Bestätigung:* Timeouts auch bei kleinen
   Anfragen, gehäuft zu bestimmten Uhrzeiten. Eine Wiederholung gelingt meist.
3. **Lange Reasoning-Ausgabe** bis `max_tokens` 4096. *Bestätigung:* `usage.completion_tokens`
   nahe 4096 bei den langsamen Anfragen (braucht BOT-7a).

### 10a – Messen und Einordnen (zuerst)
1. `LlmClient.chat()`: vor dem Senden `body.length()` messen, danach die Latenz. Logzeile
   `LLM request step=… chars=… latency_ms=… status=…`.
2. `AgentController`: Bei Überschreitung von `requestDeadline` **eine** Wiederholung mit
   identischem Verlauf (`retryCount` pro Schritt, max. 1). Erst danach
   `fail("model request timed out (after retry)")`. Die Wiederholung zählt nicht als Schritt.
3. `scripts/lab.py` neben Z. 590: Enthält `final` den Text `model request timed out`, wird der
   Datensatz mit `"infra": "model timeout"` geschrieben (wie `bot offline`). In der Fortschritts-
   rechnung zählt er nicht.

### 10b – Nach dem Kill weitersuchen
1. `AttackTask`: Findet `findTarget` nichts im Radius 24, sucht eine zweite Abfrage im Radius 32
   desselben Typs. Das Ergebnis lautet dann
   `"no target within 24; nearest spider at x,y,z (d=29)"` bzw. `"none within 32"`.
2. Systemprompt-Ergänzung unter Kampf: „After a kill, if more drops are needed, attack the next
   target from the result before travelling elsewhere.“ (Abstimmung mit AI-Epic.)

### 10c – Anfragen verkleinern (nur wenn 10a Hypothese 1 bestätigt)
- `find_entities`-Ergebnis auf 15 nächste Einträge kürzen, `get_state` ohne Entity-Liste
  (nur Anzahl Feinde in 16 Blöcken). Alte Tool-Ergebnisse > 2 000 Zeichen im Verlauf auf eine
  Zusammenfassung kürzen.

## Akzeptanzkriterien
- [ ] AC1: Mit `llm.timeoutSeconds: 1` in der Testkonfig und einer echten Aufgabe zeigt der Log genau
  eine Wiederholung und dann `model request timed out (after retry)`. `lab.py` druckt
  `RESULT: INFRA … model timeout`, und `runs.jsonl` enthält `"infra":"model timeout"`.
- [ ] AC2: In jedem Lab-Lauf hat jede Modell-Anfrage eine Logzeile `LLM request … chars=… latency_ms=…`.
- [ ] AC3: RCON-Aufbau mit zwei Spinnen (`summon minecraft:spider` bei 5 und bei 28 Blöcken
  Abstand, `difficulty normal`, Nacht). Nach `/aibrain attack spider` und dem ersten Kill nennt das
  Ergebnis im Log die zweite Spinne mit Koordinaten.
  `execute if entity @e[type=minecraft:spider]` zählt nach dem Lauf 0.
- [ ] AC4: Drei Läufe `bow-from-spider` ohne Infra-Ergebnis: mindestens 2 PASS (`check_gained`
  `minecraft:bow`, NBT). FAILs nennen eine Ursache, die nicht Timeout ist.

## Testplan
- **Unit:** `RetryPolicyTest` (Deadline überschritten → genau eine Wiederholung, dann Fehler).
  `scripts/test_lab_metrics.py`: Klassifizierung von `model request timed out` als `infra`.
- **Live:** AC1 mit kurzer Testkonfig, AC3 per RCON-Aufbau, AC4 mit
  `python3 scripts/lab.py --id bow-from-spider` dreimal.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen): messen, einmal wiederholen, Timeout als INFRA, Kill-Folgehinweis | Klein, trennt Infrastruktur von Fachlichem | Ursache des Timeouts bleibt erst offen | Standard |
| B: `timeoutSeconds` auf 300 | Sofort | Verdeckt das Problem, Läufe hängen länger | nur zur Diagnose |
| C: Streaming-Antworten | Fortschritt sichtbar, kein harter Timeout | Größerer Umbau von `LlmClient` | wenn 10a lange Generierung zeigt |
| D: Spinnen per Setup nah spawnen | Szenario stabil | Testet die Suche nicht mehr | nein |

**Was wäre, wenn …**
- … auch die Wiederholung scheitert und das gehäuft (> 20 % der Läufe) → Anbieter- bzw. Modellfrage
  für das AI-Epic (Modellwechsel, kleineres Kontextfenster). Hier nur das INFRA-Ergebnis.
- … die Wiederholung den Zustand verdoppelt (das Modell hat die erste Antwort doch noch geschickt)
  → die alte HTTP-Future wird vor der Wiederholung mit `cancel(true)` beendet. Eine verspätete
  Antwort wird über die Anfrage-ID verworfen.
- … in 32 Blöcken keine Spinne ist → Ergebnis `none within 32`. Der Agent soll dann reisen, wie
  bisher. Ob nachts weiter gesucht wird, entscheidet der Prompt.
- … die Spinne auf einen Baum klettert (unerreichbar) → `AttackTask` meldet bereits „unreachable“.
  Der Folgehinweis nennt dann die nächste erreichbare Spinne (Pfadprüfung über `Navigator`, Budget
  2 000 Knoten) (?).

## Risiken und offene Fragen
- (?) Ob der Timeout von der Anfragegröße kommt, ist ungeprüft. 10c erst nach Messung.
- Offene Entscheidung: Zählt ein INFRA-Timeout im Fortschrittsbericht als „nicht gelaufen“ oder
  als eigene Kategorie?

## Definition of Done
Siehe `docs/TODO.md`. BACKLOG #17 schließen, Messwerte (Latenz gegen Größe) in LEARNINGS.
