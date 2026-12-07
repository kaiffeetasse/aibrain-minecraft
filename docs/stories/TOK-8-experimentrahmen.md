# TOK-8 · Experimentrahmen und Auswertung: Varianten A–E auf dem TOK-1-Benchmark, `docs/EXPERIMENTS.md`

| Feld | Wert |
|---|---|
| **Epic** | TOK – Token-Diät und deterministische Skills |
| **Priorität** | P1 |
| **Horizont** | H2 |
| **Aufwand** | M (1–2 Tage) für Rahmen und Bericht; Laufzeit der Experimente zusätzlich (geschätzt 10–20 h Labor (?)) |
| **Abhängig von** | TOK-1 (Benchmark, `usage.jsonl`). Varianten werden freigeschaltet, sobald die jeweilige Story fertig ist: B ← TOK-4, C ← TOK-5, D ← TOK-6, E ← AI-1; „+Diät" ← TOK-7. Liefert Daten an OPS-5 (Bestenliste) und WEB-6 (Kosten im Dashboard) |
| **Quelle** | Auftrag des Projektinhabers („neue Ansätze ausprobieren und messen, ob sie besser sind"; „später muss der Verbrauch deutlich sinken"); VISION §6 (Bestenliste), §10.3 (Abo-Kalkulation) |
| **Status** | offen |

## User Story
Als Projektinhaber möchte ich verschiedene Ansätze auf denselben Aufgaben gegeneinander laufen lassen
und eine klare Tabelle bekommen: Welche Variante schafft wie viel, mit wie vielen Tokens, zu welchen
Kosten und in welcher Zeit? So entscheide ich anhand von Daten, welcher Ansatz Standard wird.

## Ausgangslage (Ist-Zustand)
- `scripts/lab.py` spielt einzelne Szenarien und schreibt `state/runs.jsonl` und `docs/PROGRESS.md`.
  Varianten, Wiederholungen und Kosten kennt es nicht.
- Nach TOK-1 gibt es `scripts/bench.py` mit 8 Aufgaben, `usage.jsonl` und die Baseline A. Die
  Pipelines (`loop`, `plan`, `rules`, `decision`) entstehen in TOK-4 bis TOK-6. Das Modell-Routing
  kommt aus AI-1.
- `docs/EXPERIMENTS.md` existiert nicht.
- Die Bestenliste (VISION §6; Story OPS-5, parallel) braucht „welches Modell/welcher Ansatz schafft
  welche Aufgabe zu welchen Kosten", belegt per RCON/NBT.

## Ziel (Soll-Zustand)
- `bench.py --variants A,B,C,D,E` stellt die Variante vor jedem Lauf per RCON ein, wechselt die
  Reihenfolge (verschränkt) und schreibt Datensätze mit `variant`.
- `bench.py --report --experiment E-003` erzeugt einen Abschnitt für `docs/EXPERIMENTS.md` mit festen
  Kennzahlen und einer Entscheidungsregel.
- Jede Variante hat eine eindeutige, in Config gegossene Definition, damit Ergebnisse reproduzierbar
  sind.

## Umsetzung
1. **Varianten** `config/bench/variants.json` (neu). Jede Variante ist eine Liste von RCON-Befehlen, die
   vor dem Lauf gesetzt werden:
   | ID | Name | Einstellungen |
   |---|---|---|
   | **A** | Heutiger Agent | `pipeline loop`, `context.diet false`, `routing off`, Modell `llm.model` |
   | **A7** | Heutiger Agent + Diät | wie A, `context.diet true` (TOK-7) |
   | **B** | Makro-Skills + LLM-Plan | `pipeline plan` (TOK-4), Übersetzer-Modell wie A |
   | **C** | Regel-Parser + Makro | `pipeline rules` (TOK-5), Fallback B |
   | **D** | Decision Model + Makro | `pipeline decision` (TOK-6), Provider aus `--decision-provider`, Fallback B |
   | **E** | Günstiges LLM | `pipeline loop`, `context.diet true`, AI-1-Tier `small` für alle Schritte (`routing.forceTier small`) |
   | **S** | Skill direkt (Referenz, nicht im Produkt) | `/aibrain tool <skill_call>` aus `bench_tasks.json` (TOK-2) |
   Befehle dafür: `/aibrain pipeline <name>` (TOK-4), `/aibrain config <key> <value>` (neu hier,
   schreibt nur Laufzeitwerte für die erlaubten Schlüssel `agent.pipeline`, `context.diet`,
   `llm.routing.forceTier`, `decision.provider`, `reflex.enabled`; bei unbekanntem Schlüssel Fehler).
   Nach dem Lauf werden die Ausgangswerte wiederhergestellt.
2. **Ablauf in `bench.py`**:
   - `--variants A,B,C` `--tasks all` `--reps 5` `--seed 7` (Zufall nur für Reihenfolge und
     Prompt-Auswahl) `--experiment E-003` `--note "…"`.
   - Reihenfolge verschränkt (`rep` außen, Aufgabe Mitte, Variante innen, jeweils gemischt per Seed),
     damit Tageszeit, API-Last und Weltzustand nicht eine Variante bevorzugen.
   - Gleiche Prompt-Formulierung je (Aufgabe, rep) für alle Varianten.
   - Mit OPS-1: Welt-Reset vor jedem Lauf. Ohne OPS-1: gleicher Startpunkt je (Aufgabe, rep) für alle
     Varianten, frischer Bereich pro rep (`starts.json`).
   - Datensatz wie TOK-1, ergänzt um `experiment`, `variant_config` (Hash der gesetzten Werte),
     `order_index`.
   - Abbruchkriterium Kostenbremse: `--max-usd 5` stoppt das Experiment, wenn die Summe `usage.llm.usd +
     decision.usd` den Wert übersteigt.
3. **Kennzahlen** (`scripts/bench_report.py`, aus `bench.py --report` aufgerufen), pro Variante und
   Aufgabe sowie gesamt (nur gültige, nicht-INFRA-Läufe):
   - Erfolgsquote mit 95-%-Wilson-Intervall;
   - Median und IQR: LLM-Calls, Tokens (prompt + completion), USD, Dauer;
   - Calls in der Ausführung (`by_phase.EXECUTE.calls`), Cache-Trefferquote, Decision-Calls und -USD;
   - **Kosten pro Erfolg** = Summe USD aller Läufe / Anzahl Erfolge;
   - Δ gegenüber A in % (Tokens, USD, Dauer) und Δ Erfolgsquote in Prozentpunkten.
   - Signifikanz: Fisher-Test für Erfolgsquoten (A gegen X), Mann-Whitney-U für Tokens (beides
     mit `scipy`, wenn installiert, sonst nur Intervalle und Hinweis).
4. **Entscheidungsregel** (steht so in `docs/EXPERIMENTS.md` und wird im Bericht automatisch
   ausgewertet): Eine Variante X **schlägt** A, wenn
   (a) Erfolgsquote(X) ≥ Erfolgsquote(A) − 5 Prozentpunkte **und** die untere Wilson-Grenze von X
   ≥ untere Grenze von A − 10 Prozentpunkte,
   (b) Median-Tokens(X) ≤ 20 % von A (also ≥ 80 % weniger) **oder** Kosten pro Erfolg ≤ 25 % von A,
   (c) Median-Dauer(X) ≤ 1,5 × A.
   Ergebnis je Variante: `besser`, `gleich`, `schlechter` oder `unklar (n zu klein)`.
5. **`docs/EXPERIMENTS.md`** (neu anlegen, **Format verbindlich**):
   ```markdown
   # Experimente: Token-Diät und deterministische Skills

   > Erzeugt teils von `scripts/bench.py --report`, Deutungen von Hand. Jede Zahl ist aus
   > `state/runs.jsonl` reproduzierbar (Filter: `kind=bench`, `experiment=<ID>`).

   ## Entscheidungsregel
   <Text aus TOK-8 Schritt 4>

   ## Übersicht
   | Experiment | Datum | Frage | Varianten | Ergebnis | Entscheidung |
   |---|---|---|---|---|---|
   | E-000 | 2026-12-… | Baseline heutiger Agent | A | … | Referenz |

   ## E-001 · <Titel>
   - **Frage/Hypothese:** …
   - **Aufbau:** Commit `<sha>`, Modell(e), Decision-Provider, Welt/Template, Seed, Aufgaben, Wiederholungen, Sprache, Datum/Uhrzeit (Peak/Off-Peak-Preis!).
   - **Varianten-Config:** Hashes aus `variant_config`.
   - **Ergebnis gesamt:**
     | Variante | n | Erfolg (95-%-KI) | Calls (Median) | Tokens (Median) | USD (Median) | USD/Erfolg | Dauer s (Median) | Δ Tokens vs A | Δ Erfolg vs A | Urteil |
     |---|---|---|---|---|---|---|---|---|---|---|
   - **Je Aufgabe:** gleiche Tabelle je B1…B8 (eingeklappt `<details>`).
   - **Auffälligkeiten:** INFRA-Läufe, Ausreißer mit Datensatz-`ts`, typische Fehlerursachen (`stopped`-Codes).
   - **Deutung:** …
   - **Entscheidung / nächste Schritte:** …
   ```
   Der Generator schreibt nur zwischen den Markern `<!-- E-001:auto:start -->` und `<!-- E-001:auto:end -->`.
   Handtext bleibt erhalten.
6. **Geplante Experimente** (Reihenfolge nach Verfügbarkeit):
   | ID | Frage | Varianten | Voraussetzung |
   |---|---|---|---|
   | E-000 | Baseline | A | TOK-1 |
   | E-001 | Was bringen Makro-Skills allein? | A, S | TOK-2 |
   | E-002 | Reflexe ohne LLM bei Angriff (B7, B9, B10) | S mit/ohne `reflex.enabled` | TOK-3 |
   | E-003 | Übersetzer statt Schleife | A, B, (A7) | TOK-4, TOK-7 |
   | E-004 | Regeln vor LLM | B, C | TOK-5 |
   | E-005 | Decision Model als System 1 | C, D (lokal), D (API) | TOK-6 |
   | E-006 | Günstiges Modell reicht? | A, E, B mit `small`-Übersetzer | AI-1 |
   | E-007 | Gesamtsieger, Kosten pro Spielstunde | bester Kandidat vs. A auf B1–B10 + 3 Labor-Szenarien | alles |
7. **Kosten pro Spielstunde** (für VISION §10.3): E-007 rechnet aus den Medianen eine Schätzung
   „USD pro Stunde Companion" mit einem Nutzungsmix aus `config/bench/usage_mix.json` (z. B. 40 %
   Sammeln, 20 % Craften, 20 % Kampf, 20 % komplexe Aufträge) (?). Der Mix ist mit dem Projektinhaber
   abzustimmen.
8. **Anbindung OPS-5 / WEB-6**: `bench.py --export leaderboard` schreibt
   `state/leaderboard.json` (`[{task, variant, model, decision_model, n, success_rate, ci_low, ci_high,
   median_tokens, usd_per_success, median_s, experiment, commit, date}]`). OPS-5 veröffentlicht daraus.
   WEB-6 zeigt Live-Kosten aus `usage.jsonl` und verlinkt die letzte Experimenttabelle. Kein eigener
   Web-Code in dieser Story.

## Akzeptanzkriterien
- [ ] AC1 `scripts/test_bench_report.py`: Wilson-Intervalle, Mediane, Kosten pro Erfolg und
  Entscheidungsregel gegen handgerechnete Fixtures (mindestens je ein Fall `besser`, `gleich`,
  `schlechter`, `unklar`).
- [ ] AC2 `bench.py --variants A,S --tasks B1-wood-10,B6-torches-8 --reps 3 --experiment E-001` läuft
  durch: 12 Datensätze mit `experiment`, `variant`, `variant_config`. Nach dem Lauf stehen die
  Laufzeitwerte wieder auf dem Stand vorher (`/aibrain config` gibt dieselben Werte aus wie vor dem
  Start).
- [ ] AC3 `docs/EXPERIMENTS.md` existiert im vorgegebenen Format mit E-000 (Baseline) und mindestens
  einem Vergleichsexperiment. Ein zweiter `--report`-Lauf ändert keinen Handtext außerhalb der Marker
  (Diff-Prüfung im Test).
- [ ] AC4 Verschränkung: In jedem Experiment unterscheidet sich die mittlere Startzeit der Varianten
  um weniger als 15 % der Gesamtdauer (Prüfung im Bericht, Warnung sonst).
- [ ] AC5 Zielbild des Epics, nachweisbar in E-007: Die beste Produktvariante erreicht auf B1–B8 eine
  Erfolgsquote ≥ A − 5 Prozentpunkte bei **≥ 80 % weniger Median-Tokens** und **≥ 75 % weniger USD pro
  Erfolg**. B1 und B6 laufen mit **0 LLM-Calls in der Ausführung**. Wird das Ziel verfehlt, ist das ein
  gültiges Ergebnis, sofern es dokumentiert ist und die Ursache benennt.
- [ ] AC6 `state/leaderboard.json` validiert gegen `docs/schemas/leaderboard.schema.json` (neu).

## Testplan
- **Unit:** `scripts/test_bench_report.py`, `scripts/test_bench_variants.py` (Laden und Hash der
  Varianten, Wiederherstellung der Werte mit gemocktem RCON).
- **Live:** E-000 und E-001 wie in AC2, danach `python3 scripts/bench.py --report --experiment E-001`
  und Sichtprüfung von `docs/EXPERIMENTS.md`.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen) Eigenes `bench.py` mit Varianten-Config, verschränkter Reihenfolge, fester Entscheidungsregel | passt zu RCON-Prüfungen und `runs.jsonl`; reproduzierbar | eigener Code für Statistik | jetzt |
| B Varianten nacheinander in Blöcken laufen lassen | einfacher | Zeit- und Weltdrift verfälscht Vergleich | nur für schnelle Vorversuche |
| C Externes Eval-Framework (z. B. Inspect, promptfoo) | Reporting fertig | kennt keine Minecraft-Weltprüfungen; Adapter nötig | wenn Textaufgaben ohne Welt verglichen werden (z. B. TOK-5-Korpus) |
| D Nur Offline-Datensätze (TOK-6) | billig, schnell | sagt nichts über echten Erfolg in der Welt | als Vorfilter vor Live-Läufen |

**Was wäre, wenn …**
- … eine Variante wegen Bugs fast nur INFRA erzeugt → Der Bericht zeigt `n gültig` je Variante. Unter
  n = 3 lautet das Urteil `unklar`. Kein Vergleich auf Basis von INFRA-Läufen.
- … die Kosten trotz Makros steigen (z. B. viele Reparaturen in B, `other_llm` in D) → Der Bericht
  zerlegt USD nach Phase (`TRANSLATE`, `REPAIR`, `VERIFY`, `LOOP`, `DECISION`). Die teuerste Phase
  wird in „Auffälligkeiten" genannt, mit den drei häufigsten `stopped`-Codes als Ursache.
- … die Welt zwischen Läufen verarmt (Bäume weg) und spätere Varianten benachteiligt → Verschränkung
  und gleicher Startpunkt je (Aufgabe, rep) mildern das. Ohne OPS-1 wird `world_reset:"none"` im
  Bericht als Einschränkung genannt.
- … der Anbieter Preise oder Peak-/Off-Peak-Zeiten ändert → Rohtokens bleiben die Hauptkennzahl.
  USD werden mit den Preisen zum Laufzeitpunkt gerechnet; `usage_from_log.py --reprice` macht Vergleiche
  über Zeiträume möglich.
- … ein Decision-Model-Anbieter ausfällt → Variante D fällt auf B zurück. Gezählt als
  `decision_fallback`. Liegt der Anteil über 20 %, gilt das Ergebnis für D als `unklar`.

## Risiken und offene Fragen
- Laufzeit: 5 Varianten × 8 Aufgaben × 5 Wiederholungen = 200 Läufe à 2–10 min (?). Deshalb erst kleine
  Experimente (E-001 bis E-004) und dann E-007.
- Die Schwellen der Entscheidungsregel (5 Prozentpunkte, 80 %, 1,5×) sind Vorschläge (?). Mit dem
  Projektinhaber nach E-000 bestätigen.
- Statistische Aussagekraft bei n = 5 ist begrenzt. Die Wilson-Intervalle machen das sichtbar.

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
