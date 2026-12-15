# ZIELBILD — Jede Aufgabe, einmal geplant, deterministisch ausgeführt

Aufgaben + Reihenfolge: **[ROADMAP.md](ROADMAP.md)**.

Das absolute Ziel: **Jeder erdenkliche Task** kann als Aufgabe gegeben werden.
Er wird **einmal am Anfang** (LLM) in Subtasks zerlegt — auf Tool-Call-Ebene,
optional mit Entscheidungsknoten (System-One-/Decision-Modelle) für Verzweigungen
— und danach **ohne weitere LLM-Intervention** ausgeführt.

    Aufgabe (Text, z. B. "baue eine 3x3-Huette mit Bett")
        │
        ▼  Planner (LLM, EINMAL)  ── nutzt Katalog + Rezepte + Weltzustand
    Plan (DAG)  =  Tool-Calls + Vorbedingungen + Verifies + Verzweigungen
        │
        ▼  Executor (mcdo.py, 0 LLM)  ── wiederholt: pre-check → tun → verify
    Weltzustand geaendert, jeder Schritt belegt (evidence)
        │
        ├─ Fehler: retry → detour (Alternativliste) → repair → Replan (nur dann LLM)
        └─ Verzweigung: decision_gate (morph/reflex) oder deterministische Regel

## Bausteine (Ist-Stand im Repo)

| Baustein | Was es schon gibt | Was fehlt |
|---|---|---|
| **Tool-Katalog** | `scripts/toolbox.py` (~39 Tools), JSON-Schema, `docs/TOOLS.md` | vollstaendige Vor-/Nachbedingungen + Beweise pro Tool (Vertrag in `docs/TOOLSTRATEGIE.md`) |
| **Plan-Format** | `plans/f176_portal.json`: Schritte mit `action`, `args`, `pre`, `verify`, `skip_if`, `retries`, `script` | DAG-Abhaengigkeiten, Variablen (`$var`), Schleifen (`until`), Verzweigung (`branch`/`decision`), Parameter |
| **Plan-Runner** | `scripts/mcdo.py` (Aktionen job/mine/place/craft/use/hold/goto/bucket/attack/chat/wait/script/smelt, Journal `/tmp/mcdo.jsonl`) | `branch`/`loop`/`var`, Eskalationskette, Replay |
| **Zerleger** | `docs/EPIC-ENDERDRACHE.md`, `plans/*`, `docs/PORTAL-SCHRITTE.md` (handgeschriebene Plaene) | **deterministischer Compiler**: Rezept-/Voraussetzungsgraph (Minecraft-Rezepte) → `obtain(item, n)`, `build(structure)`, `visit(place)`; Makros aus `plans/` |
| **Entscheidungen** | `scripts/decision_gate.py` (morph/reflex, ~0,00002 USD, 0,2–0,8 s) | Decision-Knoten im Planformat + harte deterministische Fallbacks |
| **Qualitaet** | Bench 13 Aufgaben (`scripts/bench_tasks.py`), 42 Tool-Tests, Cron-Selbstverbesserer stuendlich | **Task-Bench**: 50–100 Aufgaben inkl. grosser Ziele; Metrik "LLM-Aufrufe waehrend Ausfuehrung = 0" |
| **Regressionsregel** | Cron: jeder gefundene Fehler wird zuerst ein Bench-Test | — (etabliert seit 15.12.) |

## Die vier Schritte bis zum Zielbild

1. **Plan v2 (DAG + Variablen + Branch/Loop)** — Schema in `docs/schemas/plan_v2.json`,
   `mcdo.py` kann es lesen/ausfuehren; Rückwaertskompatibel zu v1.
   Variablen: `pos`, `inv`, `count(item)`, `result` des letzten Schritts.
   Branch: `{"when": "<ausdruck>", "then": [...], "else": [...]}`;
   Decision: `{"decide": {"question": "...", "options": [...]}, "model": "morph/reflex"}`.
2. **Zerleger (deterministisch, 0 LLM)** — Rezeptgraph aus dem Minecraft-Rezeptbestand:
   `obtain(x, n)` loest auf in: vorhanden? → craften (Rezept) → schmelzen (Ofen)
   → abbauen (Tool + Ortssuche) → handeln/sammeln; jede Aktion ist ein Tool-Call mit
   Vor-/Nachbedingung. Fuer unbekannte Ziele: Planner (LLM) erzeugt denselben
   Plan-JSON-Typ, der Zerleger darf ihn danach umschreiben/vereinfachen.
3. **Executor-Haerten** — Eskalationskette pro Schritt:
   `retry` → `detour` (Liste erlaubter Alternativen) → `repair` (Tool-Fehler beheben,
   z. B. Tisch craften, aus Wasser kommen) → `replan` (LLM nur hier, mit Journal).
   Alles andere: 0 LLM.
4. **Task-Bench (das Massband)** — Aufgaben von "hole 3 Sand" bis "baue ein Haus mit
   Bett und Ofen". Gemessen: Erfolg ja/nein, Dauer, **LLM-Aufrufe nach dem Plan**.
   Ziel: 100 % der "einfachen" und ein Grossteil der mittleren Tasks mit 0 LLM-Aufrufen.

## Definition "geschafft" (auf oberster Ebene)

- Eine beliebige Aufgabe wird angenommen (Text) → Planner erzeugt gueltigen Plan v2
  (Schema-validiert) → Ausfuehrung ohne LLM-Zwischenruf erfolgreich.
- Jeder Tool-Call hat Vorbedingung, Nachbedingung und Beweis (`evidence`).
- Jeder neue Fehler wird ein dauerhafter Test; die Bench laeuft stuendlich gruen.
- Verzweigungen laufen ueber Decision-Modelle (oder deterministische Regeln) —
  das grosse LLM wird nur noch beim Planen und beim Replan-Bedarf gebraucht.
