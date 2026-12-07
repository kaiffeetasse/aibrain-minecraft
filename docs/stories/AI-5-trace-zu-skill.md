# AI-5 · Trace→Skill (Voyager-Prinzip): erfolgreiche Tool-Sequenzen als benannte Skills mit Vorbedingungen

| Feld | Wert |
|---|---|
| **Epic** | AI — KI und Lernen |
| **Priorität** | P2 |
| **Horizont** | H2 |
| **Aufwand** | L (3–5 Tage) |
| **Abhängig von** | AI-3 (Trace, Laborurteil, Skill-Format v2, Statistik); TOK-2 (deterministische Makro-Skills: Ausführung und Makroformat liegen dort); AI-1 (Rolle `summarize_skill` → kleines Modell, optional); AI-4 (gemeinsame Kandidaten-Beförderung) |
| **Quelle** | TODO P2 „Trace→Skill"; VISION §5 „Selbstverbesserung"; `docs/RESEARCH.md` (Voyager, Konsequenz 2: „Skills sind persistente, wiederverwendbare Tool-Sequenzen") |
| **Status** | offen |

## User Story
Als Entwickler möchte ich, dass aus jedem vom Labor bestätigten Erfolg automatisch ein sauberer,
benannter Skill mit Vorbedingungen entsteht (ohne Irrwege und Fehlversuche), damit die
Skill-Bibliothek aus echten, geprüften Abläufen wächst statt aus dem, was der Agent am Ende eines
Laufs über sich selbst schreibt.

## Ausgangslage (Ist-Zustand)
- Skills entstehen nur, wenn der Agent selbst `save_skill` aufruft (Systemprompt-Abschnitt
  LEARNING). Inhalt ist eine Erzählung: `survive_and_hunt_hostiles.json` enthält Schritte wie
  „mine_nearest block=minecraft:oak_log (or #minecraft:logs) count=6+ to gather logs by hand" —
  Prosa, keine ausführbaren Argumente, keine Vorbedingungen.
- Der Agent speichert auch dann, wenn die Weltprüfung später scheitert (Selbstmeldung).
- Lange Läufe enthalten viele Irrwege: `wood-to-sword` 01:51 erster `craft` erst bei Schritt 35
  (BACKLOG 2); ein naiver Mitschnitt würde das Wandern mit speichern.
- Nach AI-3 gibt es pro Lauf `config/aibrain/traces/<task_id>.jsonl` mit Start-Inventar,
  allen Tool-Aufrufen inklusive `ok` und Laborurteil (`verdict`).
- Tools mit positionsunabhängigen Argumenten (`craft`, `mine_nearest`, `ensure_item`, `equip`,
  `collect_items`, `eat`, `find_entities`, `attack` mit Typ, `scan_blocks`) und solche mit
  absoluten Koordinaten (`move_to`, `mine_block`, `place_block`, `build_box`, `use_block`) sind in
  `agent/tools/CoreTools.java` definiert.

## Ziel (Soll-Zustand)
- Ein Extraktor wandelt einen bestätigten Erfolgs-Trace deterministisch in eine kompakte
  Schrittfolge um: Fehlversuche, reine Beobachtungs-Wiederholungen und Irrwege entfernt,
  Koordinaten durch Platzhalter ersetzt, Mengen als Parameter.
- Vorbedingungen werden aus Start-/End-Inventar und Trace berechnet, nicht geraten.
- Ein kleines Modell vergibt nur Name, `when_to_use` und Keywords (Übersetzer-Rolle, vgl. TOK-4).
- Dubletten werden über eine Signatur erkannt und zusammengeführt.
- Neue Skills starten als `candidate` und werden nach zwei bestätigten Erfolgen `active`.
- Positionsunabhängige Skills werden zusätzlich im Makroformat von TOK-2 abgelegt, damit TOK-2 sie
  ohne LLM ausführen kann. Die Ausführung selbst gehört zu TOK-2, nicht zu dieser Story.

## Umsetzung
1. **Auslöser** (`learning/SkillExtractor.java`, neues Paket `gg.kai.aibrain.learning`):
   - `/aibrain learn verdict pass …` (AI-3) → `SkillExtractor.onVerifiedSuccess(taskId)`, asynchron.
   - Nur mit Laborurteil `pass` (keine Extraktion aus Selbstmeldung). Ausnahme konfigurierbar:
     `learning.extract.fromSelfReport` (Default `false`).
   - Nicht bei Läufen mit `start_inventory_reset`, deren Prüfung schon vor dem ersten Schritt
     erfüllt war (`INVALID`, BACKLOG 13).
   - Befehl zum Nachholen: `/aibrain learn extract <task_id>`.
2. **Bereinigung** (`learning/TraceCompressor.java`, reine Funktion, unit-testbar):
   1. Nur `tool`-Ereignisse mit `ok == true`.
   2. Reine Beobachtungs-Tools (`get_state`, `inventory`, `list_skills`, `recall_skills`, `recall`,
      `guide_search`, `guide_read`, `list_mods`, `web_search`, `fetch_url`, `github_file`,
      `save_skill`, `remember`, `chat`, `finish`) entfernen. Ausnahme: `scan_blocks`/
      `find_entities`, deren Ergebnis von einem späteren Schritt als Koordinate benutzt wird
      (Schritt 3), bleiben als Bindungsquelle.
   3. Aufeinanderfolgende `move_to` zusammenfassen: nur das letzte vor einer Nicht-Bewegungsaktion
      bleibt.
   4. Wirkungslose Schritte entfernen: Ein `move_to`, nach dem keine Aktion in ≤ 4 Blöcken
      Entfernung folgt, gilt als Irrweg.
   5. Gleiche Aufrufe mit gleichen Argumenten hintereinander → einer mit `repeat: n`.
   6. Ergebnis > 20 Schritte → nicht als ein Skill speichern, sondern an Stufengrenzen teilen
      (Stufe wechselt, wenn das erzeugte Item eines `craft` danach als Zutat/Werkzeug benutzt wird
      oder ein neuer Abschnitt `gather → craft → build → check` beginnt; heuristisch (?)).
3. **Parametrisierung** (`learning/ArgGeneralizer.java`):
   - Absolute Koordinaten in `move_to`/`mine_block`/`place_block`/`use_block`/`build_box`:
     - Stammt der Wert aus dem Ergebnis eines vorigen `scan_blocks`/`find_entities` (gleiche Zahl
       im Ergebnistext) → Bindung `"$scan[<i>].pos"`.
     - Liegt er relativ zur Bot-Position beim Schritt → `"$rel(dx,dy,dz)"`.
     - Sonst ist der Skill **nicht verallgemeinerbar**: Schritt bleibt als `note`, Skill bekommt
       `"portable": false` und wird nur als Text-Hinweis genutzt.
   - Mengen (`count`) → Parameter `"$count"` mit Default = beobachteter Wert, wenn derselbe
     Wert im Aufgabentext steht; sonst Literal.
   - Item-/Block-Ids bleiben literal; Holzarten werden auf Tags verallgemeinert, wenn der Trace
     einen Tag benutzte (`#minecraft:logs`), sonst literal.
4. **Vorbedingungen** (`learning/PreconditionDeriver.java`):
   - `consumed` = Items, deren Zahl zwischen Start- und End-Inventar sank oder die als Zutat in
     einem `craft`-Rezept des Skills vorkommen (Rezept über `CraftingHelper`/RecipeManager).
   - `gathered` = Items, die im Lauf erst durch `mine_*`/`collect_items`/`attack`/`craft` entstanden.
   - `inventory_all` = `consumed ∩ Start-Inventar` minus `gathered` (also was vorher da sein musste),
     mit der verbrauchten Menge.
   - Werkzeuge: wurde mit `equip` oder automatisch ein Werkzeug benutzt, das schon im
     Start-Inventar war → `inventory_any` mit allen Werkzeugen derselben Klasse und höherer Stufe
     (`minecraft:stone_pickaxe` → auch iron/diamond/netherite) (?).
   - `dimension` aus dem `start`-Ereignis; `mods` = Namespaces ≠ `minecraft` in den Argumenten.
5. **Benennung durch kleines Modell** (Rolle `SUMMARIZE_SKILL`, `max_tokens` 200, `temperature` 0):
   ```
   Name a reusable Minecraft bot procedure. Reply JSON only:
   {"id": "lower_snake_case, max 40 chars", "name": "...", "when_to_use": "one sentence",
    "keywords": ["3-8 words a player might use in a task"]}
   Do not change or add steps. TASK: {task text}
   STEPS: {compressed steps as tool(args)}
   PRECONDITIONS: {derived}
   ```
   Validierung: `id` passt zum Muster aus dem AI-3-Schema und kollidiert nicht mit einem
   anderen Skill mit anderer Signatur (sonst Suffix `_2`).
6. **Signatur und Dubletten**: `signature = sha1(join(steps.tool + sorted(literal arg keys/values ohne $-Bindungen)))`.
   - Gleiche Signatur wie ein bestehender Skill → kein neuer Skill; bestehender bekommt
     `provenance.task_ids += task_id` und `verified_pass++` (über AI-3-Statistik).
   - Teilfolge eines bestehenden Skills (≥ 80 % der Schritte in Reihenfolge) → als Variante in
     `notes` vermerken, kein neuer Skill.
7. **Speichern und Befördern**:
   - Neu → `config/aibrain/skills/candidates/<id>.json`, `source: "trace"`, `status: "candidate"`.
   - Beförderung (gemeinsam mit AI-4-Kandidaten, `learning/CandidatePromoter.java`): ein Kandidat
     wird `active` und nach `skills/` verschoben, wenn **2** bestätigte Läufe dieselbe Signatur
     erzeugen oder ein Mensch `/aibrain skills promote <id>` ausführt.
   - Kandidaten verfallen nach `learning.extract.candidateTtlDays` (Default 30) ohne zweiten Beleg.
8. **Übergabe an TOK-2**: Ist der Skill `portable` und enthält nur Tools aus der TOK-2-Freigabeliste
   (voraussichtlich `craft`, `mine_nearest`, `ensure_item`, `equip`, `collect_items`, `eat`,
   `place_block` mit `$rel`, `move_to` mit `$scan`), schreibt der Extraktor zusätzlich das
   TOK-2-Makroformat (Pfad und Schema laut TOK-2 (?)). Ohne TOK-2 bleibt es beim v2-Skill.
9. **`save_skill` des Agenten**: bleibt erlaubt, landet aber nach dieser Story ebenfalls als
   `candidate` (Default `learning.agentSkillsAsCandidate: true`), damit es nur einen Weg in die aktive
   Bibliothek gibt: Beleg. Der Systemprompt-Abschnitt LEARNING wird entsprechend gekürzt („skills are
   extracted automatically from verified runs; call save_skill only for a procedure that is not
   visible in your tool calls").
10. **Befehle**: `/aibrain learn extract <task_id>`, `/aibrain skills candidates`,
    `/aibrain skills promote|drop <id>`, `/aibrain skills diff <id>` (zeigt Trace-Schritte vs.
    komprimierte Schritte zum Prüfen).

## Akzeptanzkriterien
- [ ] AC1 Kompression (`TraceCompressorTest`, Fixture = echter Trace eines `torch-light`-PASS):
  Ergebnis enthält keine Tool-Aufrufe mit `ok:false`, keine Beobachtungs-Tools außer gebundenen
  `scan_blocks`, und ≤ 10 Schritte; die Schrittfolge enthält `craft(minecraft:torch)` und
  `place_block(minecraft:torch)`.
- [ ] AC2 Vorbedingungen (`PreconditionDeriverTest`): Für einen Trace mit Start-Inventar
  `{stick: 8}` und gesammelter Kohle steht `minecraft:stick` in `inventory_all`, `minecraft:coal`
  **nicht** (wurde im Lauf gewonnen).
- [ ] AC3 Live: Nach einem Labor-PASS von `torch-light` existiert binnen 60 s eine Datei unter
  `config/aibrain/skills/candidates/` mit `provenance.task_ids` = `task_id` aus `state/runs.jsonl`;
  ein zweiter PASS mit gleicher Signatur befördert sie nach `skills/` (`status: active`), ohne eine
  zweite Datei anzulegen.
- [ ] AC4 Kein Skill aus Fehlschlag oder Selbstmeldung: Ein Lauf mit Agent `success=true`, aber
  Labor `fail`, erzeugt keine Datei unter `candidates/` (Verzeichnis-Diff leer).
- [ ] AC5 Wiederverwendung wirkt: In 3 späteren `torch-light`-Läufen mit aktivem Skill (im Trace
  unter `skills_injected`) ist der Median der Schritte bis zum ersten `craft` (`first_craft_step`
  in `state/runs.jsonl`) kleiner als der Median der letzten 3 Läufe ohne den Skill (?) — Schwelle
  nach OPS-1 (reproduzierbare Welten) festlegen. Prüfung über die Weltprüfung `torch` + Datensatz,
  nicht über die Agentenantwort.
- [ ] AC6 Kosten: Benennung ≤ 1 Aufruf der Rolle `summarize_skill` pro Extraktion, ≤ 1 200
  Prompt-Token (TOK-1-Zählung).
- [ ] AC7 Nicht verallgemeinerbare Abläufe: Ein Trace mit ungebundenen absoluten Koordinaten
  (z. B. `build_box` mit festen Zahlen aus dem Aufgabentext) ergibt `portable: false` und keinen
  TOK-2-Makroeintrag.

## Testplan
- **Unit:** `src/test/java/gg/kai/aibrain/learning/TraceCompressorTest.java`,
  `ArgGeneralizerTest.java` (Bindung an `scan_blocks`, `$rel`, ungebunden),
  `PreconditionDeriverTest.java`, `SignatureTest.java` (Dubletten, Teilfolge),
  `CandidatePromoterTest.java` (2 Belege, TTL, manuelles Promote). Fixtures: 3 echte Traces
  (PASS `torch-light`, PASS `furnace-smelt`, FAIL `bow-from-spider`) unter
  `src/test/resources/traces/`.
- **Live:** `python3 scripts/lab.py --id torch-light` zweimal, dann
  `python3 scripts/rcon.py "aibrain skills candidates"`, `"aibrain skills diff <id>"`; danach drei
  Läufe für AC5.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A Deterministische Kompression + Ableitung, LLM nur für Namen; Beleg durch Labor (empfohlen) | reproduzierbar, billig, keine erfundenen Schritte, Vorbedingungen aus Daten | Heuristiken für Irrwege/Stufen können zu viel oder zu wenig kürzen | jetzt |
| B LLM fasst den ganzen Trace zu einem Skill zusammen (wie heute `save_skill`, nur automatisch) | wenig Code | erfindet/glättet Schritte, teuer bei langen Traces, keine prüfbaren Vorbedingungen | nicht als Hauptweg |
| C Voyager wörtlich: LLM schreibt Skill als Code (JS/Java), der ausgeführt wird | maximal mächtig | widerspricht `docs/RESEARCH.md` Konsequenz 1 („keine freie Codeausführung"); Sicherheitsrisiko auf Servern | nein |
| D Workflow-Induktion über viele Traces (Agent Workflow Memory) | findet gemeinsame Unterabläufe über Aufgaben | braucht viele Erfolgs-Traces; komplexer | ab ~50 bestätigten Erfolgen als Batch-Job |
| E Nur parametrisierte Makros, keine Text-Skills (alles TOK-2) | schnell, ohne LLM ausführbar | viele Abläufe sind positionsabhängig und nicht verallgemeinerbar | ergänzend: Schritt 8 |

**Was wäre, wenn …**
- … ein Lauf nur durch Glück gelingt (Spinne lief zufällig vorbei) → Kandidat entsteht, wird aber
  erst nach dem zweiten Beleg mit gleicher Signatur aktiv; AI-3-Statistik retired ihn bei
  schlechter Quote.
- … zwei Läufe dasselbe Ziel mit unterschiedlichen Wegen erreichen (Holz per Hand vs. `ensure_item`)
  → zwei Signaturen, zwei Kandidaten; Retrieval (AI-3) wählt nach bestätigter Quote.
- … der Trace Recherche-Schritte enthält, ohne die der Erfolg nicht möglich war (Rezept nachlesen)
  → Recherche wird entfernt; das Wissen steckt im `craft`-Schritt. Kommt das Rezept aus einer Mod,
  erhält der Skill `preconditions.mods` (AI-2-Guides bleiben die Wissensquelle).
- … der Bot im erfolgreichen Lauf starb und respawnte → Schritte vor dem Tod, deren Ergebnis durch
  den Tod verloren ging, werden entfernt, wenn das Inventar nach dem Respawn sie nicht mehr enthält;
  sonst bleiben sie. Kennzeichen `had_death: true` in `notes`.
- … der Körper `remote` ist (Connector, KNOWN_ISSUES #22) → Skill bekommt `notes: body=remote`;
  Ausführbarkeit über TOK-2 nur, wenn alle Tools remote unterstützt sind (Abhängigkeit zu CON-4).

## Risiken und offene Fragen
- Stufen-Teilung (Schritt 2.6) und Irrweg-Erkennung sind Heuristiken (?); `/aibrain skills diff`
  macht Fehler sichtbar.
- Ohne reproduzierbare Welten (OPS-1, KNOWN_ISSUES #10) ist AC5 verrauscht.
- Abstimmung mit TOK-2 vor Beginn: Wer besitzt das Makroformat, wer die Freigabeliste der Tools?
  Empfehlung: TOK-2 besitzt beides, AI-5 liefert nur Daten.
- Offene Entscheidung: Sollen vom Agenten gespeicherte Skills künftig nur Kandidaten sein
  (Schritt 9, Empfehlung) oder weiterhin sofort aktiv?

**Quellen:** Voyager, Wang et al. 2023, arXiv:2305.16291 (Skill-Bibliothek aus erfolgreichen,
selbstverifizierten Programmen); Agent Workflow Memory, Wang et al. 2024, arXiv:2409.07429
(Workflows aus erfolgreichen Trajektorien induzieren); `docs/RESEARCH.md` (Altoclef: deterministische
Beschaffungspläne robuster als LLM-Improvisation).

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
TODO P2 „Trace→Skill" abhaken.
