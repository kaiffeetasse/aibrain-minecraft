# AI-7 · Playbooks aus `docs/CURRICULUM.md` als Wissensbasis: Format, Auswahl nach Aufgabe, Pflege

| Feld | Wert |
|---|---|
| **Epic** | AI — KI und Lernen |
| **Priorität** | P2 |
| **Horizont** | H2 (Playbooks für S1, S2, S5, S8-Grundlagen); weitere Stufen mit H3/H4 |
| **Aufwand** | M (1–2 Tage) für Format, Auswahl, Pflege-Check und 4 Start-Playbooks |
| **Abhängig von** | AI-3 (PromptBuilder, Retrieval-Bausteine, Trace-Feld `playbooks_injected`); TOK-7 (Kontext-Budget); TOK-1 (Token-Messung). Abgrenzung: feste Gewohnheiten („immer Fackel setzen") gehören laut VISION §2 in Code (CMP-4 Gute Gewohnheiten, TOK-6 Decision Models), Techniken als Werkzeuge in CMP-5 (Stripmining) und TOK-2; Playbooks decken Urteil und den Übergang ab, bis diese Werkzeuge existieren |
| **Quelle** | `docs/CURRICULUM.md` Kopf („dient später auch als Wissensbasis für den Bot (Playbooks)"); VISION §2 „Drei Arten von Können" (Urteilsvermögen: „LLM mit Spielerwissen (Playbooks)") |
| **Status** | offen |

## User Story
Als Spieler möchte ich, dass der Companion bei einer Aufgabe das passende Spielerwissen (z. B.
„Diamanten auf Y −54, Branch-Mining mit 5–6 Blöcken Wand") kurz und richtig im Kopf hat, damit er
wie ein guter Spieler vorgeht, ohne dass jedes Mal das ganze Lehrbuch Token kostet.

## Ausgangslage (Ist-Zustand)
- `docs/CURRICULUM.md` (382 Zeilen, Deutsch) beschreibt S1–S9 mit Wissen, Verhalten, Prüfung und
  markiert unsichere Werte mit (?). Es ist ein Dokument für Menschen; der Bot sieht es nie.
- Der Bot hat zwei Wissensquellen: den festen Systemprompt (`AgentController.systemPrompt()`,
  Englisch) und die Wiki-Guides (`GuideStore`, `guide_search`/`guide_read`, Rohtext aus
  minecraft.wiki, bis 12 000 Zeichen je Guide). Guides sind Fakten, keine Vorgehensweisen.
- Kein Mechanismus wählt Wissen nach Aufgabe aus; der Agent muss selbst `guide_search` aufrufen.
- Es gibt kein Labor-Szenario, das S1/S2-Verhalten (Fackelabstand, Branch-Mining) prüft.
- Viele Regeln im Curriculum sind noch nicht im Labor belegt („Jede Regel muss vor der Umsetzung im
  Labor gegengeprüft werden; erst dann gilt sie als belegt").

## Ziel (Soll-Zustand)
- Playbooks sind kurze, englische, maschinenlesbare Regelsätze je Technik, abgeleitet aus einem
  Abschnitt von `docs/CURRICULUM.md`, mit Quelle (Abschnitt + Hash), Status je Regel
  (`verified`/`unverified`) und Auslösern.
- Der PromptBuilder wählt pro Aufgabe höchstens 2 Playbooks in einem festen Budget aus; der Agent
  kann weitere mit `playbook_read` nachladen.
- Ein Pflege-Check erkennt, wenn sich ein Curriculum-Abschnitt ändert und das Playbook nicht
  nachgezogen wurde.
- Wirkung wird im Labor mit Weltprüfungen gemessen (A/B mit und ohne Playbook).

## Umsetzung
1. **Ablage** (versioniert im Repo): `playbooks/<id>.json`, plus generierter Index
   `playbooks/index.json`. Beim Serverstart kopiert/liest die Mod sie aus
   `config/aibrain/playbooks/` (Deployment wie `guides/` → `config/aibrain/guides/`; das
   Kopieren übernimmt das bestehende Setup bzw. `docker/` (?)).
2. **Format** (JSON statt Markdown mit Front-Matter, weil die Mod Gson hat und keinen YAML-Parser):
   ```json
   {
     "$schema": "https://json-schema.org/draft/2020-12/schema",
     "title": "AIBrain playbook v1",
     "type": "object",
     "required": ["schema", "id", "stage", "title", "triggers", "rules", "source"],
     "properties": {
       "schema": {"const": 1},
       "id": {"type": "string", "pattern": "^s[1-9]-[a-z0-9-]+$"},
       "stage": {"enum": ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8", "S9"]},
       "title": {"type": "string"},
       "kind": {"enum": ["technique", "judgement"], "description": "habits belong in code, not here"},
       "triggers": {
         "type": "object",
         "properties": {
           "keywords": {"type": "array", "items": {"type": "string"}},
           "items": {"type": "array", "items": {"type": "string"}, "description": "ids in task or inventory"},
           "tools": {"type": "array", "items": {"type": "string"}},
           "dimensions": {"type": "array", "items": {"type": "string"}}
         }
       },
       "rules": {
         "type": "array", "minItems": 1, "maxItems": 12,
         "items": {
           "type": "object",
           "required": ["id", "text", "status"],
           "properties": {
             "id": {"type": "string"},
             "text": {"type": "string", "maxLength": 220, "description": "imperative English, numbers included"},
             "status": {"enum": ["verified", "unverified"]},
             "evidence": {"type": "string", "description": "lab scenario id + run ts, required if verified"},
             "tools_hint": {"type": "string", "description": "which existing tool call implements it"}
           }
         }
       },
       "checks": {"type": "array", "items": {"type": "string"}, "description": "how the lab verifies it (RCON)"},
       "source": {
         "type": "object",
         "required": ["file", "section", "sha1"],
         "properties": {
           "file": {"const": "docs/CURRICULUM.md"},
           "section": {"type": "string", "description": "exact heading, e.g. '### Stripmining / Branch-Mining'"},
           "sha1": {"type": "string", "description": "sha1 of the section text at last sync"}
         }
       },
       "lab_scenarios": {"type": "array", "items": {"type": "string"}},
       "updated": {"type": "string", "format": "date"}
     }
   }
   ```
   Beispiel `playbooks/s2-branch-mining.json` (Auszug):
   ```json
   {"schema":1,"id":"s2-branch-mining","stage":"S2","title":"Branch mining for ores","kind":"technique",
    "triggers":{"keywords":["diamond","diamonds","ore","mine","tunnel","strip"],"items":["minecraft:diamond","minecraft:iron_ore"],"tools":["mine_nearest","mine_block"]},
    "rules":[
     {"id":"diamond-y","text":"For diamonds dig at y=-54: between -63 and -55 cave air turns into lava.","status":"unverified"},
     {"id":"spacing","text":"Main tunnel 2 high; side tunnels at right angles with 5-6 blocks of wall between them.","status":"unverified"},
     {"id":"no-vertical","text":"Never dig straight down; dig a staircase.","status":"unverified","tools_hint":"mine_block one step forward and down"},
     {"id":"veins","text":"When you hit an ore vein, mine all connected ore blocks before moving on.","status":"unverified"}],
    "checks":["torches in tunnel cells >= length/12","bot y never dropped more than 1 per step"],
    "source":{"file":"docs/CURRICULUM.md","section":"### Stripmining / Branch-Mining","sha1":"…"},
    "lab_scenarios":["tunnel-torches"],"updated":"2026-12-07"}
   ```
3. **Start-Playbooks** (aus CURRICULUM, nur Techniken und Urteil, keine Gewohnheiten):
   `s1-cave-safety` (Kies/Sand, Lava, nie senkrecht, Rückweg), `s2-branch-mining`,
   `s2-ore-heights`, `s8-basic-combat` (Creeper-Abstand, Endermen nicht ansehen, Rückzug an
   Engstellen). Weitere Stufen erst, wenn passende Tools existieren (S3 Bauen nach Metriken, S4
   Redstone), sonst sind die Regeln nicht ausführbar.
4. **Index-Generator und Pflege-Check** `scripts/build_playbooks.py`:
   - liest alle `playbooks/*.json`, validiert gegen das Schema, schreibt `playbooks/index.json`
     (id, stage, title, triggers, geschätzte Token je Playbook).
   - `--check`: berechnet für jedes `source.section` den SHA-1 des Abschnitts in
     `docs/CURRICULUM.md` (Text von der Überschrift bis zur nächsten Überschrift gleicher oder
     höherer Ebene, Whitespace normalisiert). Abweichung → Exit 1 mit „playbook <id> stale: section
     '<section>' changed". Fehlende Überschrift → Exit 1.
   - `--sync <id>`: aktualisiert nur `source.sha1` und `updated` (nachdem ein Mensch die Regeln
     angepasst hat).
   - Regel mit `status: verified` ohne `evidence` → Exit 1. `evidence` muss einen PASS-Datensatz
     in `state/runs.jsonl` mit diesem Szenario benennen (Prüfung per `id`+`ts`).
   - Optional `--draft <section>`: erzeugt mit einem LLM einen Entwurf (englische Regeln aus dem
     deutschen Abschnitt, alle `unverified`) nach `playbooks/_drafts/`; Mensch prüft und verschiebt.
     Werte mit (?) im Curriculum werden im Entwurf mit „(uncertain)" übernommen.
5. **Laden in der Mod** (`memory/PlaybookStore.java`, analog `GuideStore`): `load()` aus
   `config/aibrain/playbooks/index.json` + Dateien; `List<Playbook> select(String task,
   Map<String,Integer> inventory, String dimension, int maxCount, int maxTokens)`.
6. **Auswahl** (deterministisch):
   - Score = 3 × Treffer in `triggers.items` (Ids im Aufgabentext **oder** im Inventar beim Start)
     + 2 × Treffer in `triggers.keywords` (Tokenisierung und Stoppwörter wie AI-3)
     + 1, wenn die Dimension passt (sonst Ausschluss, wenn `dimensions` gesetzt ist).
   - Mindestscore 3, höchstens `maxCount = 2` Playbooks, Gesamtbudget `maxTokens = 400`
     (Teilbudget im PromptBuilder; Gesamtbudget regelt TOK-7).
   - `triggers.tools` dient nicht der Erstauswahl, sondern dem Nachladen: Ruft der Agent erstmals
     ein Tool aus `triggers.tools` eines nicht geladenen Playbooks auf, hängt `AgentController` an
     das Tool-Ergebnis `"hint":"playbook available: s2-branch-mining (playbook_read)"` (einmal pro
     Playbook und Lauf). Der Systemprompt bleibt dabei unverändert (Präfix-Cache, AI-1).
   - Regeln mit `status: unverified` werden mit dem Präfix `(unverified)` ausgegeben;
     `learning.playbooks.includeUnverified` (Default `true`) schaltet sie ab.
7. **Prompt-Baustein** (PromptBuilder-Block PLAYBOOKS, vor SKILLS):
   ```
   PLAYBOOKS (expert player knowledge for this task; rules marked (unverified) are advice,
   your tool results always win):
   [s2-branch-mining] Branch mining for ores
   - For diamonds dig at y=-54 … (unverified)
   - Main tunnel 2 high; side tunnels … (unverified)
   ```
8. **Tools** (`agent/tools/PlaybookTools.java`): `playbook_list(stage?)` → id, Titel, Stage;
   `playbook_read(id)` → alle Regeln. Beide `immediate`.
9. **Trace**: `start`-Ereignis enthält `playbooks_injected`; nachgeladene Playbooks als
   `tool`-Ereignis `playbook_read` (AI-3-Trace). So lässt sich die Wirkung je Playbook auswerten.
10. **Labor**: neues Szenario `tunnel-torches` in `scripts/lab.py`:
    - Aufgabe: „Dig a 1x2 tunnel 24 blocks long towards +x from {x} {y} {z} at your current height
      and keep it safe to walk back." (Platzhalter wie `shelter-night`), Startinventar
      `{"minecraft:stone_pickaxe":1,"minecraft:torch":8}`.
    - Prüfungen per RCON: (a) mindestens 2 Fackeln in den Tunnelzellen
      (`execute if block <x+i> <y> <z> minecraft:torch` oder `wall_torch` für i = 0..24); (b) mindestens
      20 der 24 Zellen sind Luft (Tunnel existiert); (c) Bot lebt (`check_alive`).
    - `capabilities: ["mine.branch","light.torches"]` (AI-6).
    - A/B: `lab.py --id tunnel-torches --config learning.playbooks.enabled=false` (neuer Schalter,
      setzt den Config-Wert über RCON `aibrain config set …` (?) oder Datei + Neustart).
11. **Pflege-Prozess** (in `docs/HANDOVER.md` §7 ergänzen):
    Curriculum ändern → `python3 scripts/build_playbooks.py --check` schlägt fehl → Regel im
    Playbook anpassen → `--sync <id>` → Index neu. Regel im Labor belegt → `status: verified`,
    `evidence` eintragen. Der Check läuft in CI (OPS-2) und vor jedem Cron-Lauf.

## Akzeptanzkriterien
- [ ] AC1 `python3 scripts/build_playbooks.py --check` Exit 0 auf dem Stand nach Umsetzung; nach
  einer Änderung eines Satzes in `### Stripmining / Branch-Mining` Exit 1 mit
  `playbook s2-branch-mining stale`.
- [ ] AC2 Auswahl (`PlaybookStoreTest`): „dig a tunnel and find diamonds" → `s2-branch-mining`
  (und ggf. `s2-ore-heights`); „build a 3x3 shelter" → keines der vier; „kill the zombie" →
  `s8-basic-combat`; „say hello in chat" → keines; nie mehr als 2.
- [ ] AC3 Budget: Für alle Aufgabentexte aus `scripts/lab.py` ist der PLAYBOOKS-Block ≤ 400
  geschätzte Token; live (TOK-1) ist `prompt_tokens` der ersten Anfrage mit/ohne Playbook um
  höchstens 450 Token verschieden.
- [ ] AC4 Wirkung im Labor (Weltprüfung, nicht Agentenantwort): `tunnel-torches` je 3 Läufe mit und
  ohne Playbooks; mit Playbooks besteht Prüfung (a) in mindestens so vielen Läufen wie ohne, und
  die mittlere Fackelzahl im Tunnel ist höher (?) — Schwelle nach Messung festlegen.
- [ ] AC5 Unverified sichtbar: Im Trace bzw. Debug-Dump des Systemprompts (`/aibrain agent prompt`
  (?)) trägt jede Regel ohne Beleg den Präfix `(unverified)`; mit `includeUnverified=false` fehlt sie.
- [ ] AC6 Belegpflicht: Ein Playbook mit `status: verified` ohne passenden PASS in
  `state/runs.jsonl` lässt `--check` mit Exit 1 scheitern.
- [ ] AC7 Nachladen: In einem Lauf mit Aufgabe „collect 10 cobblestone" (kein Playbook vorab) und
  erstem `mine_nearest`-Aufruf enthält das Tool-Ergebnis genau einmal den Playbook-Hinweis; der
  Systemprompt-Text bleibt über den Lauf byte-gleich (Unit-Test über `PromptBuilder`).

## Testplan
- **Unit:** `src/test/java/gg/kai/aibrain/memory/PlaybookStoreTest.java` (Laden, Auswahl, Budget,
  Dimension, unverified-Schalter), `PromptBuilderTest.java` (Reihenfolge PLAYBOOKS vor SKILLS,
  Stabilität), `PlaybookHintTest.java` (einmaliger Hinweis).
- **Unit Python:** `scripts/test_build_playbooks.py` (Schema, Hash eines Abschnitts, stale, fehlende
  Überschrift, Belegpflicht gegen Fixture-`runs.jsonl`).
- **Live:** Playbooks nach `docker/mc-data/config/aibrain/playbooks/` kopieren,
  `docker compose restart mc`, `python3 scripts/lab.py --id tunnel-torches` (je 3× mit/ohne),
  Trace `playbooks_injected` prüfen, RCON-Prüfungen aus Schritt 10.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A Kurze englische JSON-Playbooks, abgeleitet aus Abschnitten, Hash-Check, deterministische Auswahl (empfohlen) | wenige Token, testbar, Pflege erzwungen, Status je Regel | Doppelpflege Deutsch/Englisch | jetzt |
| B `docs/CURRICULUM.md` direkt als Guide in `guide_search` aufnehmen | keine Doppelpflege | deutscher Fließtext, viele Token, Agent muss selbst suchen, unbelegte Werte nicht markiert | als Ergänzung für Rückfragen (`guide_read curriculum/S2`), nicht als Hauptweg |
| C Playbooks vollständig per LLM aus dem Curriculum generieren, ohne Review | schnell | Fehler und Halluzinationen werden zu Regeln; widerspricht „erst im Labor belegt" | nur als `--draft` mit menschlicher Prüfung |
| D Wissen als Code (Gewohnheiten/Techniken als Tools, z. B. `stripmine(y, länge, abstand)`) | zuverlässig, kein Prompt nötig | Aufwand je Technik; Urteil lässt sich nicht codieren | für Gewohnheiten (CMP-4) und häufige Techniken (CMP-5, TOK-2); Playbooks bleiben für Urteil und Übergang |
| E Embedding-Auswahl der Playbooks | Synonyme | siehe AI-3 Option B | erst bei > 50 Playbooks |

**Was wäre, wenn …**
- … eine Playbook-Regel einem Tool-Ergebnis widerspricht (Erz auf anderer Höhe gefunden) →
  Prompt sagt „your tool results always win"; AI-4 kann eine Lehre mit Kategorie `knowledge_gap`
  erzeugen, die auf das Playbook verweist; Mensch korrigiert Curriculum + Playbook.
- … eine Regel ein Tool voraussetzt, das es nicht gibt (z. B. Schild-Timing ohne `block`-Tool) →
  Regel nicht aufnehmen oder `tools_hint: "not executable yet"`; `build_playbooks.py` warnt, wenn
  `tools_hint` ein unbekanntes Tool nennt (Liste aus `CoreTools` per Regex).
- … zwei Playbooks sich widersprechen (S1 „nie senkrecht graben" vs. eine Lehre „grab nach unten zur
  Spinne") → Playbook mit `verified` gewinnt gegen Lehren (AI-4); unter Playbooks gilt die höhere
  Stufe nicht automatisch, der Check meldet Regeln mit gegensätzlichen Schlüsselwörtern nicht —
  Review-Aufgabe (?).
- … Minecraft-Versionen Zahlen ändern (Erzhöhen) → Curriculum-Abschnitt wird angepasst, Hash-Check
  zwingt zur Playbook-Pflege; `updated` zeigt das Alter.
- … der Companion mit einer Persönlichkeit spricht (CMP-3) → Playbooks sind reine Sachregeln in
  Englisch; Ton bleibt Sache des Persona-Bausteins.

## Risiken und offene Fragen
- Doppelpflege Deutsch (Curriculum) und Englisch (Playbooks): Hash-Check fängt Abweichungen nur
  grob (jede Satzänderung löst ihn aus). Alternative wäre, Curriculum direkt zweisprachig zu führen —
  Entscheidung des Projektinhabers.
- Lizenz: Curriculum-Inhalte sind aus Wiki/Community in eigenen Worten zusammengefasst
  (CURRICULUM.md „Quellen"); Playbooks übernehmen nur eigene Formulierungen.
- Wirkungsmessung braucht reproduzierbare Welten (OPS-1); A/B mit 3 Läufen ist schwach.
- `aibrain config set` als RCON-Befehl existiert noch nicht (?); sonst Datei ändern + Neustart.

**Quellen:** `docs/CURRICULUM.md` (S1, S2, S5, S8), `docs/VISION.md` §2; Voyager, Wang et al. 2023,
arXiv:2305.16291 (Wissen und Skills getrennt von der Planung); minecraft.wiki-Seiten laut
CURRICULUM-Quellenliste.

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
Zusätzlich: `scripts/build_playbooks.py --check` in den Cron-Ablauf bzw. CI aufgenommen.
