# Toolstrategie: ~100 kleine, deterministische, generische Tools

Stand 15.12.2026. Grundlage: `scripts/toolbox.py` (36 Tools mit JSON-Schema),
`scripts/test_*.py` (42 Tests), `scripts/bench_tasks.py` (13 End-to-End-Tasks),
91 weitere Einmal-Skripte (z. B. `pour_test.py`, `portal_dig.py`, `flint_hunt.py`).

## Befund
Die Richtung ist richtig — der Bestand ist die halbe Antwort, aber uneinheitlich:

| Wunsch-Tool (portal.txt) | im Repo vorhanden? |
|---|---|
| get_bot_state | `state` |
| scan_environment | `scan` |
| check_safe_to_mine | **fehlt** |
| mine_block_safely | `mine` / `mine_block_at` (ohne Lava-Check) |
| obtain_flint | **fehlt** (nur Einmal-Skript `flint_hunt.py`) |
| ensure_workstation | **fehlt** |
| smelt_and_collect | `smelt` (teilweise) |
| craft_item | `craft` |
| find_portal_site | **fehlt** (nur `portal_site.py`) |
| build_and_ignite_portal | **fehlt** (nur `pour_test.py`) |
| save_waypoint | `waypoint` |

Lücke 1: **kein einheitlicher Vertrag.** Ein Tool liefert mal `ok:true`, mal Text;
Beweis (RCON-„Test passed") wird nicht erzwungen.
Lücke 2: **kein Test pro Tool.** 42 Tests für 36 Tools, aber viele Tools haben keinen;
der Bench testet nur 13 Aufgaben end-to-end (zuletzt 3–8/13).
Lücke 3: **kein Zerleger.** Große Aufgaben stehen als Fließtext im Prompt
(`F-176 Portal: Eisen → Barren → Eimer → Guss → anzünden`), statt als Plan aus Tool-Aufrufen.

## Zielbild
1. **Ein Vertrag pro Tool** (jede Tool-Antwort):
   `{"ok": bool, "value": ..., "evidence": "<rcon-Abfrage oder Messwert>", "error": "<code>", "retryable": bool}`
   Jedes Tool prüft **vorher** seine Vorbedingung (Werkzeug, Inventar, Gefahr) und
   **nachher** den Weltzustand per RCON — `ok:true` ohne `evidence` gilt nicht.
2. **Katalog `docs/TOOLS.md`** (~100 Einträge in Gruppen):
   *Bewegen* (3), *Sehen/Messen* (8), *Abbauen* (10), *Bauen/Platzieren* (8),
   *Craften/Schmelzen* (8), *Sammeln/Beschaffen* (10), *Kampf/Überleben* (10),
   *Inventar/Container* (8), *Portal/Nether* (6), *Farm/Tiere* (6), *Plan/Wegpunkt* (5).
   Jeder Eintrag: Name, Eingabe-Schema, Vorbedingung, Beweis-Abfrage, Fehlercodes.
3. **Ein Test pro Tool** (`scripts/test_tool_<name>.py` oder `tests/` mit pytest):
   läuft gegen den Testserver/Sandbox, prüft Erfolg **und** den Fehlerfall.
4. **Zerleger (DeepSeek, nicht das Free-Modell):** Aufgabe → `plans/<name>.json`
   mit Schritten `{id, tool, args, skip_if, verify, retries}` — genau das Format, das
   `scripts/mcdo.py` schon liest. Free-Modell führt danach nur noch aus.
5. **Verbesserungsschleife:** Bench-Task rot → Fehlercode → Tool fixen → Tool-Test
   grün → Bench grün. Der Reviewer-Job (`aibrain-review`) sieht die Fehlercodes.

## Reihenfolge (kleine Inkremente, jedes einzeln belegt)
1. **W1 Vertrag:** Wrapper `tool_result(ok, value, evidence, error)` einführen, `toolbox.py`
   darauf umstellen, 5 Kern-Tools (`state`, `scan`, `move`, `mine`, `craft`) mit Evidence.
2. **W2 Sicherheit + fehlende Portal-Tools:** `check_safe_to_mine`, `obtain_flint`,
   `ensure_workstation`, `find_portal_site`, `build_and_ignite_portal` als Toolbox-Tools
   (Logik aus den vorhandenen Einmal-Skripten heben, nicht neu schreiben).
3. **W3 Tests:** pro Tool ein Test mit Erfolgs- und Fehlerfall; `make test-tools`.
4. **W4 Zerleger:** F-176 und F-175 als `plans/*.json` schreiben und mit `mcdo.py run`
   abfahren; Prompt im Cron nur noch: „nächsten offenen Plan-Schritt aus führen".
5. **W5 Ausbau:** Katalog-Lücke schließen (Ziel ~100 Tools), Bench-Tasks um je einen
   Tool-Test erweitern.

Nicht-Ziel: das LLM durch mehr Tools zu ersetzen, wo ein Skript schon deterministisch ist.
Die Tools sind die Bausteine; das LLM plant und wählt nur aus.
