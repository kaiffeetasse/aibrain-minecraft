# Welches Modell wofür

Grundsatz: Der Bot spielt ohne LLM. Modelle planen, lesen und urteilen, sie steuern keine Schritte.

| Aufgabe | Womit | Kosten |
|---|---|---|
| Laufen, graben, kämpfen, essen | Code im Körper | 0 |
| Testen: T1, T2, echte Läufe, Balken | `scripts/check.sh`, `body/lab/` | 0 |
| Urteil mit festen Antworten, etwa „woran ist der Lauf gescheitert?“ | Decision-Modell über `scripts/modelle.py` | 0 bis 0,00002 USD |
| Texte lesen, zusammenfassen, kleine Doku | kostenloses Chat-Modell (`:free`) | 0 |
| Java-Code schreiben, Fehler suchen | ein gutes Modell, **einmal am Tag**, eine Fähigkeit | größter Posten |

## Decision-Modelle

Sie wählen nur aus vorgegebenen Antworten und sagen, wie sicher sie sind. `scripts/modelle.py` fragt sie in dieser
Reihenfolge, das nächste nur, wenn das vorige nicht antwortet:

| Modell | Gemessen am 15.12.2026 |
|---|---|
| `perplexity/pplx-decider-flash-v1.3:free` | kostenlos, 0,2 s, gut bei Spielphasen, schwach bei „jetzt essen?“ |
| `morph/reflex` | 0,6 s, etwa 0,00002 USD, insgesamt am besten |
| `liquid/d1.3-ultra` | 0,3 s, zweite Wahl |

Nicht geeignet waren `antdigital/lingdt-decision-fast-1.0:free` (wollte bei 2 Herzen weiterarbeiten) und
`perplexity/pplx-decider-v1.3:free`.

- **Unsicher heißt keine Antwort.** Unter 60 % oder bei knappem Abstand kommt `None` zurück. Es wird nie geraten.
- **Tagesbudget 0,05 USD**, danach ist Schluss. Ändern mit `BLOCKMATE_BUDGET_USD`.
- **Nie für Gefahr.** Ein Aufruf dauert so lange wie ein Treffer.

Ob die Modelle mit unseren Fragen zurechtkommen, zeigt dieser Befehl (braucht `OPENROUTER_API_KEY`):

```bash
python3 scripts/modelle.py probe
```

## Kostenlose Chat-Modelle

Am 16.12.2026 führte OpenRouter 14 davon, unter anderem `z-ai/glm-5.3:free`, `nvidia/nemotron-3-ultra-550b-a55b:free`
und `google/gemma-4-31b-it:free`. Alle melden Werkzeug-Unterstützung, **von uns getestet ist noch keines**.

- Sie sind oft ausgelastet (HTTP 429). Immer ein zweites Modell angeben.
- Anbieter dürfen Eingaben meist speichern. Nur Inhalte schicken, die ohnehin öffentlich sind.

## Was Tokens spart

1. Dem Modell den kurzen Bericht geben (`body/run/lauf/bericht.md`), nie ganze Protokolle.
2. Eine Aufgabe je Lauf, höchstens drei Versuche.
3. Kein Modell wecken, wenn sich nichts geändert hat.
4. Höchstens 15 Werkzeuge anbieten.
