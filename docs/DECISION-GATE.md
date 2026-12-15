# Entscheidungs-Gate (Jev) — Review + Einbauplan

Stand 15.12.2026. Geprüft: `jev.txt` (TypeSafe-Jev-Vorschlag) gegen unseren Stack
(Fabric-Mod-API :18799, Python-Toolbox, Cron-Jobs, RCON-Beweis).

## 1. Faktencheck (live getestet)
- **Jev existiert** (TypeSafe AI) und ist über **OpenRouter** `/api/v1/decisions` nutzbar.
- **Korrektur: es gibt sie doch, kostenlos — aber nicht bei TypeSafe.** `typesafe/jev-1.14:free`
  ist 404 (*unavailable for free*), und der normale Modell-Katalog zeigt nur Chat-Modelle.
  Die Decisions-Modelle findet man mit **`GET /api/v1/models?output_modalities=decisions`**
  (50 Einträge, davon 9 mit Preis 0). Live getestet am 15.12.2026, `POST /api/v1/decisions`:

  | Modell | Latenz | noul/choice/score | A hp6+2 Zombies → B hp20 | Urteil |
  |---|---|---|---|---|
  | `perplexity/pplx-decider-flash-v1.3:free` | 0,22 s | ja/ja/ja | retreat 0,66→0,22 · danger 1,63→0,28 · Phase 4/4 richtig | **beste Free-Wahl** |
  | `antdigital/lingdt-decision-fast-1.0:free` | 0,66 s | ja/ja/ja | retreat 0,58→0,09 · danger 1,79→0,00 | gut, langsamer |
  | `perplexity/pplx-decider-v1.3:free` | 0,24 s | ja/ja/ja | retreat **0,48→0,60** (verkehrt!) · danger 1,30→0,87 | unbrauchbar für Rückzug |
  | `~perplexity/pplx-decider-flash-latest:free` | 0,22 s | identisch mit flash-v1.3 | Alias, kein eigenes Modell |
  | `respan/span-01-lite:free` | — | nur noul | HTTP 429 (Tages-Free-Limit erschöpft), State muss Message-Format sein | nicht praktikabel |
  | `parallel/decisions-fast` | 0,70 s | ja/ja/ja | brauchbar, aber **kostet 0,001 USD/Aufruf** trotz 0/0-Listenpreis | nicht „free" |

  **Zweiter Lauf mit billigen Bezahl-Modellen** (`scripts/decision_bench.py`, 4 Szenarien A–D,
  `docs/decisions-bench.json`; Kraft = Trennschärfe `retreat A−B`, `danger A−B`, Phase 4/4):

  | Modell | $/M | Latenz | 4 Szenarien kosten | retreat A/B | gap | danger gap | Phase |
  |---|---|---|---|---|---|---|---|
  | `liquid/d1.3-ultra` | 0,04 | 0,29 s | 0,00004 | 0,78/0,02 | **0,765** | 1,787 | 4/4 |
  | `morph/reflex` | 0,04 | 0,58 s | 0,00005 | 0,78/0,02 | 0,761 | 0,983 | 4/4 |
  | `respan/span-02` | 0,01 | 0,82 s | 0,00002 | 0,67/0,02 | 0,649 | 1,302 | 4/4 |
  | `antdigital/…:free` | 0 | 0,79 s | 0 | 0,59/0,09 | 0,499 | 1,791 | 4/4 |
  | `microsoft-decision-1.1` | 0,04 | 0,35 s | 0,00004 | 0,50/0,04 | 0,459 | 1,601 | 4/4 |
  | `pplx-decider-flash-v1.3:free` | 0 | 0,22 s | 0 | 0,66/0,22 | 0,439 | 1,356 | 4/4 |
  | `pplx-decider-flash-v1.2` | 0,01 | 0,23 s | 0,00001 | 0,51/0,10 | 0,417 | 1,332 | 4/4 |
  | `typesafe/jev-1.14` | 0,04 | 0,22 s | 0,00009 | 0,56/0,19 | 0,370 | 1,520 | 4/4 |
  | `cloudflare/clef-flash` | 0,04 | 0,50 s | 0,00006 | 0,42/0,05 | 0,372 | 0,569 | 4/4 |
  | `upstage/solar-decide-flash` | 0,05 | 0,65 s | 0,00025 | 0,42/0,36 | 0,061 | 1,504 | 4/4 |
  | `baseten/joey-1` | 0,01 | 0,29 s | 0,00001 | 0,49/0,48 | 0,018 | 0,444 | 4/4 |
  | `morph/prism` / `tev1-4b` / `scaledown/classify-1` | — | — | — | HTTP 400 (Fragentyp/State-Format passt nicht) | | | |

  Zusatzszenarien (E Hunger 6, F End ohne Wasser, G Portal ohne Obsidian, H hp4 Nether+Lava):
  `morph/reflex` und `liquid/d1.3-ultra` trennen am besten (`eat` 0,86 bzw. 0,78 bei Hunger 6
  gegen <0,06 sonst; `retreat` 0,97/0,90 bei hp4+Lava); `pplx-decider-flash:free` fällt bei
  `eat` ab (0,56), `antdigital:free` bei `retreat` in Szenario H (0,04 — verfehlt!).
  Phase bei Szenario G (Portal fehlt Obsidian) erkennen nur `morph/reflex` & `microsoft` richtig
  (overworld); `d1.3-ultra`, `respan` und `pplx-flash` sagen fälschlich `stronghold_hunt`.

  **Empfehlung:** `morph/reflex` als Gate (beste Balance, 4/4 + richtige Phasen), `liquid/d1.3-ultra`
  als Zweitwahl, `pplx-decider-flash-v1.3:free` als kostenloser Notnagel. Die Modellwahl bleibt
  Konfiguration (`GATE_MODEL`), nicht Code — der Bench (`scripts/decision_bench.py`) läuft als
  Test erneut, wenn ein Modell ausfällt.
- Modell-ID: **`typesafe/jev-1.14`** (Antwort meldet `typesafe/jev-1.14-20261014`).
  - `typesafe/jev-latest` → *does not exist* (nur in der TypeSafe-Doku, nicht auf OpenRouter).
  - `typesafe/jev-router` steht in der Modell-Liste, ist im Decisions-Endpoint aber
    *does not exist*; per Chat-Completions routet er zu `z-ai/glm-5.4` — also keins von beiden nutzen.
- Antwort-Schema (wichtig, weicht von jev.txt ab): **pro Frage** ein Block
  - `noul`: `{"noul": 0.64}` (Wahrscheinlichkeit Ja)
  - `choice`: `{"choice": "...", "probabilities": {...}, "confidence": 0.26}`
    (**confidence = Abstand zur zweitbesten Option**, nicht Erfolgswahrscheinlichkeit)
  - `score`: `{"score": 2.42, "probabilities": {...}, "legend": {...}, "confidence": 0.52}`
  - Es gibt **keine** gemeinsame `confidence` über mehrere Fragen.
- Messung (State = Bot hp6/food12/2 Zombies, 4 Fragen): **0.23 s**, 2,6e-5 USD, 275 Input-Tokens.
  - Gefahr-Score 2,42/3 (gefährlich 0,52 / akut 0,45) bei hp6, sonst 0,09 (entspannt 0,92) —
    plausibel. `should_retreat` 0,75 bei hp6 vs. 0,18 bei hp20 — plausibel, aber 0,75 ist
    **genau** die Schwelle aus jev.txt; für echte Guardrails zu weich.

## 2. Kritik an jev.txt
1. **Falscher Layer:** Unsere Tick-Schleife ist deterministisch (Mod + Skripte). Ein LLM/Jev-Entscheid
   pro Tick ist unnötig; harte Regeln (HP < 12 → essen, im Wasser → raus, Lava < 2 Blöcke →
   nein) gehören als **Python-Threshold in den Guard**, nicht in ein Modell (0 Kosten, 0 Varianz,
   testbar).
2. **„Hohe Konfidenz → ohne LLM"** setzt einen `fast_tool_executor` voraus, den es geben muss.
   Bei uns ist das der deterministische Plan (`plans/*.json` + `mcdo.py`) — der braucht ohnehin
   kein LLM. Jev kann nur entscheiden, **welcher** Plan/Schritt dran ist.
3. **Code-Beispiel fehlerhaft:** `retreat_probability` wird als `decision_confidence` gesetzt
   (Semantik-Mix); ein Noul 0,75 wird als „Entscheidung" behandelt; keine Timeout/Fehlerbehandlung,
   kein Fallback bei API-Ausfall; Schwelle 0,80 ist unkalibriert geraten.
4. **„Kalibriert" ist unbelegt:** erst loggen (Entscheidung vs. tatsächliches Ergebnis) und
   Schwellen daraus justieren.
5. **Namens-/Modell-Fallen** (s. o.): jev-latest / jev-router scheitern im Decisions-Endpoint.

## 3. Was ich übernehmen würde (klein und bezahlbar)
Drei Schichten, jede mit einem klaren Job:

| Schicht | Wer | Was | Kosten |
|---|---|---|---|
| 0 Guard | Python (Toolbox) | harte Schwellen: HP, Luft, Lava, Wasser, Inventar leer | 0 |
| 1 Gate | Jev (`typesafe/jev-1.14`) | Phase (choice), Strategie (choice), Gefahr (score), Rückzug (noul) aus kompaktem State | ~0,00003 USD/Aufruf |
| 2 Plan/Prüfung | DeepSeek | Pläne, Sackgassen, Verifikation | Cent-Bereich |
| 3 Ausführung | Skripte + Free-LLM-Cron | Plan-Schritte abarbeiten, RCON-Beweis | 0 |

**Gate-Regeln (aus dem Test abgeleitet, noch zu kalibrieren):**
- `noul` Rückzug ab **0,55** → Guard greift (nicht 0,75).
- `choice` nur akzeptieren, wenn `confidence >= 0.35` **und** Top-Wahrscheinlichkeit >= 0,6,
  sonst Eskalation an DeepSeek.
- `score` >= 2,5 → sofortiger Sicherheitsstopp, egal was der Rest sagt.
- Jeder Aufruf wird in `state/decisions.jsonl` geloggt: Zeit, State-Hash, Antworten,
  tatsächliche Folge (Erfolg/Fehler) → wöchentlich Schwellen nachziehen (Reviewer-Job).
- API-Ausfall/Timeout (2 s) → Gate = „unklar" → DeepSeek-Pfad, niemals raten.

**Neues Tool/Modul:** `scripts/decision_gate.py` (Pure-Python-Wrapper um `/api/v1/decisions`,
State-Aufbau aus `/state` + `/inventory` + `state/quest.json`), Test offline mit Mock +
Live-Probe wie oben. Einbau in den Bau-Job erst wenn W2/W3 (Tools + Tests) stehen.

Nicht übernehmen: LangGraph/LangChain-Middleware, ein separates „retreat"-Node — bei uns ist
Rückzug ein Tool-Aufruf (`flee`/`eat`) in der bestehenden Schleife.


## 4. Stand (eingebaut 15.12.2026)
- `scripts/decision_gate.py`: Guards (HP ≤ 10 → retreat, Hunger ≤ 14 mit Essen → eat, „im Wasser" →
  retreat) + Modell `morph/reflex` (Fallback `liquid/d1.3-ultra`, dann `pplx-decider-flash-v1.3:free`,
  per `GATE_MODEL` überschreibbar), 4 Fragen (phase, should_retreat, should_eat, danger), danach
  Log-Zeile in `state/decisions.jsonl`. Eskalation (`escalate=true`) wenn Phase-Top < 0,6 oder
  Konfidenz < 0,35; `danger ≥ 2,5` erzwingt Rückzug.
- `scripts/test_decision_gate.py`: 3 Offline-Tests (Guards, Schwellen, Modell-Ausfall) → grün.
- Live-Test: `morph/reflex`, 0,8 s, 2,0e-5 USD, phase=overworld_survival (conf 0,97), danger 0,68;
  Guard-Test mit hp6/food10 → retreat=true, eat=true (Gründe `guard:hp=6<=10`, `guard:food=10<=14`).
- Eingebunden: `aibrain_world_state.py` (Cron `aibrain-welt-bau`) druckt das Gate-Ergebnis als
  ersten Block in den Prompt; Prompt sagt: bei retreat/eat zuerst handeln, escalate → selbst
  entscheiden. `aibrain-review`-Prompt nennt Decision-Modelle als erlaubtes Werkzeug für
  Mini-Urteile. Skill `aibrain-operations` dokumentiert API-Fallen und Empfehlung.
