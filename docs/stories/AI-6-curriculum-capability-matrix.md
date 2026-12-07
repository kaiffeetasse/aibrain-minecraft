# AI-6 · Curriculum: Das Labor wählt das nächste Szenario nach dem größten Fähigkeitsloch

| Feld | Wert |
|---|---|
| **Epic** | AI — KI und Lernen |
| **Priorität** | P2 |
| **Horizont** | H2 |
| **Aufwand** | M (1–2 Tage) |
| **Abhängig von** | – (nur `scripts/lab.py`, `state/runs.jsonl`). Nutzt, wenn vorhanden: AI-1/TOK-1 (Kosten je Lauf als Tie-Breaker), AI-4 (Ursachenklasse zur Blockade-Erkennung). Reproduzierbare Läufe (OPS-1) verbessern die Aussagekraft; das Benchmark-Set aus TOK-1 ist eine zweite Szenarioquelle |
| **Quelle** | TODO P2 „Curriculum"; VISION §2 (Stufen S1–S9), §6 (Bestenliste); `docs/CURRICULUM.md`; `docs/CAPABILITIES.md`; BACKLOG 17 |
| **Status** | offen |

## User Story
Als Projektinhaber möchte ich, dass das Stundenlabor jedes Mal das Szenario spielt, das die größte
Lücke in der Fähigkeitsmatrix schließt (und hoffnungslos blockierte Szenarien vorübergehend
überspringt), damit die Laborstunden den Companion möglichst schnell und messbar besser machen.

## Ausgangslage (Ist-Zustand)
- `scripts/lab.py` → `next_scenario(runs)`: das **erste** Szenario der Liste `SCENARIOS`, dessen
  letzter Lauf nicht bestanden hat. Reihenfolge = Listenreihenfolge.
- Folge: `bow-from-spider` lief 10-mal hintereinander (PROGRESS.md „zuletzt offen: bow (10 Läufe)",
  Läufe 01:04 bis 05:19 am 2026-12-07), während `fish-with-rod` und `farm-wheat` „noch nie gelaufen"
  sind. Die Fehlerursache war jedes Mal dieselbe Werkzeug-/Weltgrenze (BACKLOG 15, 17).
- Bestandene Szenarien werden nie wiederholt; Rückfälle fallen erst auf, wenn ein anderer Lauf sie
  zufällig berührt (Beispiel `shelter-night`, KNOWN_ISSUES #20).
- Szenarien sind nicht mit Fähigkeiten oder Curriculum-Stufen verknüpft. `docs/CAPABILITIES.md` ist
  eine handgepflegte Tabelle je Tool; `docs/CURRICULUM.md` beschreibt S1–S9 ohne Labor-Szenarien.
- Lauf-Datensätze haben `passed`, `infra`, `checks`, `steps`, teils `commit` (nur
  `survival_test.py`), kein `commit` in `lab.py`-Läufen.
- Der Cron-Job (HANDOVER §5) „ergänzt ein neues Szenario" nach Gefühl.

## Ziel (Soll-Zustand)
- Eine versionierte Fähigkeitsmatrix (`scripts/curriculum.json`) listet Fähigkeiten mit Stufe
  (Basis, S1–S9), Gewicht, Voraussetzungen und zugehörigen Szenarien.
- `lab.py --next` wählt nach einem dokumentierten Score: Lücke × Gewicht × Bereitschaft, mit
  Blockade-Erkennung, Wiederholungsgrenze und Regressionsslots.
- `lab.py --plan` zeigt die Rangliste mit Begründung, ohne etwas zu spielen.
- `docs/PROGRESS.md` zeigt zusätzlich die Matrix (Beherrschung je Fähigkeit) und die größten
  Lücken **ohne** Szenario — das ist die Arbeitsliste für „neues Szenario ergänzen".

## Umsetzung
1. **`scripts/curriculum.json`** (neu, versioniert, von Menschen gepflegt). Schema:
   ```json
   {
     "$schema": "https://json-schema.org/draft/2020-12/schema",
     "title": "AIBrain capability matrix v1",
     "type": "object",
     "required": ["schema", "capabilities"],
     "properties": {
       "schema": {"const": 1},
       "capabilities": {
         "type": "array",
         "items": {
           "type": "object",
           "required": ["id", "stage", "weight", "title"],
           "properties": {
             "id": {"type": "string", "pattern": "^[a-z0-9_.-]+$"},
             "title": {"type": "string"},
             "stage": {"enum": ["base", "S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8", "S9"]},
             "horizon": {"enum": ["H1", "H2", "H3", "H4"]},
             "weight": {"type": "number", "minimum": 0, "maximum": 5},
             "requires": {"type": "array", "items": {"type": "string"}},
             "tools": {"type": "array", "items": {"type": "string"}},
             "curriculum_ref": {"type": "string", "description": "Abschnitt in docs/CURRICULUM.md"}
           }
         }
       }
     }
   }
   ```
   Startbestand (Vorschlag, Gewichte (?)):

   | id | stage | weight | requires | Szenarien heute |
   |---|---|---|---|---|
   | `gather.wood` | base | 3 | – | `wood-to-sword` |
   | `craft.basic` | base | 3 | `gather.wood` | `wood-to-sword`, `wooden-pickaxe-stone` |
   | `gather.stone` | base | 3 | `craft.basic` | `wooden-pickaxe-stone` |
   | `build.shelter` | base | 3 | `gather.wood` | `shelter-night` |
   | `combat.melee` | S8 | 3 | `craft.basic` | `kill-zombie-drops` |
   | `light.torches` | S1 | 2 | `gather.stone` | `torch-light` |
   | `smelt.ore` | S2 | 2 | `gather.stone` | `furnace-smelt` |
   | `combat.hunt_target` | S8 | 2 | `combat.melee` | `bow-from-spider` |
   | `craft.ranged` | S8 | 2 | `combat.hunt_target` | `bow-from-spider` |
   | `food.fishing` | base | 1 | `craft.basic` | `fish-with-rod` |
   | `farm.crops` | S2 | 2 | `craft.basic` | `farm-wheat` |
   | `nav.long_distance` | S5 | 2 | – | – (Lücke) |
   | `mine.branch` | S2 | 2 | `light.torches` | – (Lücke) |
   | `redstone.r1` | S4 | 1 | `craft.basic` | – (Lücke) |

2. **Szenarien verknüpfen** (`scripts/lab.py`, `SCENARIOS`): neues Pflichtfeld
   `"capabilities": ["craft.basic", …]`. Ein Test prüft, dass jede genannte Id in
   `curriculum.json` existiert und jedes Szenario mindestens eine hat.
3. **Commit je Lauf**: `run_scenario()` schreibt `"commit": git rev-parse --short HEAD` (wie
   `survival_test.py`) und, falls AI-4 aktiv, `"cause_category"` aus der Lehre.
4. **Gültige Läufe**: zählen nur Datensätze ohne `infra`, ohne `invalid`/`INVALID`-Kennzeichen,
   mit `checks`. Pro Szenario die letzten `window = 5` gültigen Läufe.
5. **Score** (`scripts/curriculum.py`, neu, reine Funktionen):
   - Szenario-Beherrschung `m_s` = untere Wilson-Grenze (z = 1,0) der Pass-Quote über das Fenster;
     0 Läufe → `m_s = 0`, `untested = true`.
   - Fähigkeits-Beherrschung `m_c` = Maximum über ihre Szenarien `m_s`.
   - Bereitschaft `ready_c` = 1, wenn alle `requires` `m ≥ 0.5`; sonst 0.25 (weich, damit es weitergeht).
   - Lücke `gap_c = weight_c × (1 − m_c) × ready_c`.
   - Szenario-Priorität `prio_s = Σ_{c ∈ caps(s)} gap_c / |caps(s)|`
     + `0.5`, wenn `untested`
     + Regressionsbonus `0.3 × weight`, wenn letzter gültiger Lauf PASS **und** älter als
       `regression_days = 7` oder der Commit seitdem Dateien aus `scripts/curriculum.json` →
       `tools` (Tool-Namen auf Java-Dateien gemappt, grob: `src/main/java/**`) geändert hat (?).
   - **Blockade**: die letzten `block_after = 3` gültigen Läufe sind FAIL **mit demselben Commit**
     (und, falls vorhanden, derselben `cause_category`) → `blocked = true`, Priorität 0, bis sich der
     Commit ändert. Grund: Ohne Codeänderung lernt das Labor nichts Neues (BACKLOG 17).
   - **Wiederholungsgrenze**: wurde dasselbe Szenario in den letzten `max_streak = 3`
     Labor-Läufen gewählt, Priorität × 0,3.
   - Gleichstand: kleinerer Median `llm.total.usd` (AI-1/TOK-1), sonst kleinerer Median `steps`,
     sonst Listenreihenfolge.
6. **CLI** in `scripts/lab.py`:
   - `--next` nutzt `curriculum.pick(runs)`; Flag `--order list` für das alte Verhalten.
   - `--plan [--json]` gibt die Rangliste aus, z. B.:
     ```
     rank scenario          prio  gap  why
     1    fish-with-rod     2.50  1.00 untested; food.fishing m=0.00
     2    farm-wheat        2.40  1.90 untested; farm.crops m=0.00
     3    shelter-night     0.90  0.00 regression: last PASS 2026-12-06 (8 d)
     -    bow-from-spider   0.00  -    BLOCKED: 3 FAIL on 89d4947 (cause navigation)
     ```
   - `--matrix` druckt die Fähigkeitsmatrix.
7. **PROGRESS.md** (`write_progress()`): neuer Abschnitt „Fähigkeitsmatrix" mit Spalten
   Fähigkeit, Stufe, Beherrschung `m_c`, Szenarien, Status (`beherrscht ≥ 0.6`, `lückenhaft`,
   `blockiert`, `ohne Szenario`) und Abschnitt „Größte Lücken ohne Szenario" (Top 3 nach
   `weight × ready`). Diese Liste ist die Eingabe für den Cron-Schritt „neues Szenario ergänzen";
   der Cron-Prompt wird entsprechend angepasst (Hermes-Job `cbe2160c3223`, Änderung durch den
   Projektinhaber).
8. **Konfiguration** im Kopf von `scripts/curriculum.json` oder als Konstanten in `curriculum.py`:
   `window=5, block_after=3, max_streak=3, regression_days=7, mastery_threshold=0.6`.
9. **Web/Bestenliste**: `lab.py --plan --json` und `--matrix --json` liefern maschinenlesbare
   Ausgaben für die Web-Konsole (Anzeige: WEB-3) und die Bestenliste (OPS-5).

## Akzeptanzkriterien
- [ ] AC1 Unit (`scripts/test_curriculum.py`, synthetische `runs.jsonl`): (a) nie gelaufene
  Szenarien mit erfüllten Voraussetzungen stehen vor einem Szenario mit 1/5 PASS; (b) 3 FAIL auf
  demselben Commit → `BLOCKED`, auf neuem Commit wieder wählbar; (c) INFRA- und INVALID-Läufe
  ändern keinen Score; (d) PASS älter als 7 Tage erhält Regressionsbonus; (e) dasselbe Szenario wird
  höchstens 3-mal in Folge gewählt, wenn eine Alternative mit Priorität > 0 existiert.
- [ ] AC2 Mit dem echten `state/runs.jsonl` vom 2026-12-07 zeigt `python3 scripts/lab.py --plan`
  `bow-from-spider` als `BLOCKED` und `fish-with-rod` oder `farm-wheat` auf Rang 1.
- [ ] AC3 Validierung: `python3 scripts/curriculum.py --validate` Exit 0; ein Szenario mit unbekannter
  Fähigkeit oder ein Zyklus in `requires` → Exit 1 mit Meldung.
- [ ] AC4 Live: Fünf aufeinanderfolgende `python3 scripts/lab.py --next` spielen mindestens drei
  verschiedene Szenarien (sichtbar in `state/runs.jsonl`, Felder `id`, `ts`, `commit`).
- [ ] AC5 `docs/PROGRESS.md` enthält nach einem Lauf die Abschnitte „Fähigkeitsmatrix" und „Größte
  Lücken ohne Szenario"; jede Fähigkeit aus `curriculum.json` erscheint genau einmal.
- [ ] AC6 `--order list` reproduziert das alte Verhalten (Unit-Test gegen `next_scenario`).

## Testplan
- **Unit:** `scripts/test_curriculum.py` (Score, Wilson-Grenze gegen handgerechnete Werte,
  Blockade, Streak, Regression, Validierung), `scripts/test_lab_progress.py` (Matrix-Abschnitt aus
  Fixture-Läufen).
- **Live:** `python3 scripts/lab.py --plan`, danach fünfmal `python3 scripts/lab.py --next` (bzw.
  fünf Cron-Stunden), dann `python3 scripts/lab.py --status` und `docs/PROGRESS.md` prüfen.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A Fähigkeitsmatrix + Lücken-Score + Blockade + Regression (empfohlen) | transparent, deterministisch, testbar, stoppt Endlosschleifen | Gewichte sind Handarbeit | jetzt |
| B Liste wie heute | einfach | 10 sinnlose Wiederholungen, keine Regression | nur als `--order list` |
| C LLM-Curriculum wie Voyager (Modell schlägt nächste Aufgabe vor) | entdeckt neue Aufgaben selbst | nicht reproduzierbar, Kosten, kann Prüfungen nicht selbst erfinden (Projektregel: unabhängige Prüfung) | später zum **Vorschlagen** neuer Szenarien inkl. RCON-Prüfung, Mensch gibt frei |
| D Multi-Armed Bandit (z. B. Thompson Sampling über Lernfortschritt) | optimiert Lernfortschritt automatisch | braucht viele Läufe je Arm; 24 Läufe/Tag sind wenig | ab ~30 Szenarien |
| E Feste Rotation (Round-Robin) | fair, Regression automatisch | ignoriert Lücken und Voraussetzungen | als Fallback, wenn alle Scores 0 sind |

**Was wäre, wenn …**
- … alle Szenarien blockiert oder beherrscht sind → `--next` meldet „nothing to learn: add a
  scenario for <größte Lücke ohne Szenario>" und spielt die älteste Regression; Exit-Code 3, damit
  der Cron den Schritt „neues Szenario ergänzen" ausführt.
- … ein Szenario eine Fähigkeit nur teilweise prüft (`bow-from-spider` prüft den Bogen, nicht das
  Jagen) → zwei Fähigkeiten verknüpfen; die Beherrschung von `combat.hunt_target` kann später über
  eine eigene Prüfung (`kills` aus dem Server-Scoreboard wie in `survival_test.py`) genauer werden.
- … ein Blockade-Commit nur Doku ändert → Commit wechselt, Blockade fällt, Szenario läuft erneut
  vergeblich. Verfeinerung: Blockade nur aufheben, wenn der neue Commit Dateien unter `src/` oder
  `scripts/` ändert (`git diff --name-only <alt>..HEAD`).
- … Szenarien nicht reproduzierbar sind (KNOWN_ISSUES #10) → Wilson-Untergrenze dämpft Zufallstreffer;
  `window` erst nach OPS-1 verkleinern.
- … ein neues Szenario ohne `capabilities` eingecheckt wird → `--validate` und der Unit-Test schlagen
  fehl; der Cron bricht ab (Exit 1), statt still nach Liste zu wählen.

## Risiken und offene Fragen
- Gewichte und Schwellen sind Vorschläge (?); der Projektinhaber legt die Gewichtung der Stufen fest
  (z. B. ob S8-Kampf vor S2-Farmen kommt).
- Die Matrix verdoppelt teilweise `docs/CAPABILITIES.md`. Empfehlung: `CAPABILITIES.md` bleibt die
  Tool-Sicht, `curriculum.json` die Fähigkeits-Sicht; ein Abschnitt in PROGRESS verbindet beide.
- Änderung des Cron-Prompts liegt außerhalb des Repos (Hermes).

**Quellen:** Voyager, Wang et al. 2023, arXiv:2305.16291 (automatisches Curriculum nach
Fähigkeitsstand); Wilson 1927, „Probable inference, the law of succession, and statistical
inference" (Konfidenzgrenze für Anteile); `docs/CURRICULUM.md` (Stufen S1–S9).

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
TODO P2 „Curriculum" abhaken.
