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

  Empfehlung: **`perplexity/pplx-decider-flash-v1.3:free`** als Gate, `antdigital/lingdt-decision-fast-1.0:free`
  als Fallback. `typesafe/jev-1.14` (0,00003 USD/Aufruf) bleibt die teure Referenz, falls die
  Free-Limits/Qualität nicht reichen.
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
