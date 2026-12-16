# Welches Modell wofür

Grundsatz: Der Bot spielt ohne LLM. Modelle planen, lesen und urteilen, sie steuern keine Schritte.

| Aufgabe | Womit | Kosten |
|---|---|---|
| Laufen, graben, kämpfen, essen | Code im Körper | 0 |
| Freie Sätze in Etappen zerlegen | `deepseek-flash`, nur wenn die Regeln nicht reichen | unter 0,001 USD |
| Testen: T1, T2, echte Läufe, Balken | `scripts/check.sh`, `body/lab/` | 0 |
| Urteil mit festen Antworten, etwa „woran ist der Lauf gescheitert?“ | Decision-Modell über `scripts/modelle.py` | 0 bis 0,00002 USD |
| Texte lesen, zusammenfassen, kleine Doku | kostenloses Chat-Modell (`:free`) | 0 |
| Java-Code schreiben, Fehler suchen | ein gutes Modell, **einmal am Tag**, eine Fähigkeit | größter Posten |

## Decision-Modelle

Sie wählen nur aus vorgegebenen Antworten und sagen, wie sicher sie sind. `scripts/modelle.py` fragt sie in dieser
Reihenfolge, das nächste nur, wenn das vorige nicht antwortet:

| Modell | Gemessen am 15.12.2026 |
|---|---|
| `morph/reflex` | 0,6 s, etwa 0,00002 USD, insgesamt am besten |
| `liquid/d1.3-ultra` | 0,3 s, zweite Wahl |

Am 16.12.2026 mit `python3 scripts/modelle.py probe` (zweimal) geprüft: `perplexity/pplx-decider-flash-v1.3:free`
antwortete nur bei U4 richtig, bei U3 und E9 nur „unsicher" (1 von 3). Damit fiel es bei 2 von 3 durch und
wurde aus `MODELS` in `scripts/modelle.py` entfernt. Erster Versuch ist jetzt `morph/reflex` (0,000014 USD),
danach `liquid/d1.3-ultra`.

Nicht geeignet waren `antdigital/lingdt-decision-fast-1.0:free` (wollte bei 2 Herzen weiterarbeiten),
`perplexity/pplx-decider-v1.3:free` und `perplexity/pplx-decider-flash-v1.3:free` (16.12.2026).

- **Unsicher heißt keine Antwort.** Unter 60 % oder bei knappem Abstand kommt `None` zurück. Es wird nie geraten.
- **Tagesbudget 0,05 USD**, danach ist Schluss. Ändern mit `BLOCKMATE_BUDGET_USD`.
- **Nie für Gefahr.** Ein Aufruf dauert so lange wie ein Treffer.

Ob die Modelle mit unseren Fragen zurechtkommen, zeigt dieser Befehl (braucht `OPENROUTER_API_KEY`):

```bash
python3 scripts/modelle.py probe
```

## Freie Sätze verstehen: DeepSeek Flash

`brain/planer.py` zerlegt Sätze, die die festen Regeln nicht verstehen. Gemessen am 16.12.2026 mit 15 solchen Sätzen,
je 4-mal, darunter 6 Wünsche, die er ablehnen muss:

| `deepseek-flash` | Richtig | Zeit (Mitte) | Längste |
|---|---|---|---|
| **mit Denken** (so benutzt) | 60 von 60 | 1,5 s | 7,2 s |
| ohne Denken | 53 von 59 | 0,7 s | 17,1 s |

- Ein Satz kostet etwa 430 Tokens rein und 300 raus, also höchstens 0,0005 USD.
- Gezählt wird gegen dasselbe Tagesbudget wie oben. Ist es leer, kommen nur noch kostenlose Modelle dran.
- Danach noch einmal gegen den echten Katalog des Körpers: 59 von 60. Einmal lehnte es ein Bett ab, statt es zu holen.
- Seitdem darf es ganze Sets und Dimensionen planen, der Auftrag ist länger. Mit dem neuen Auftrag einmal geprüft: 12 von
  12 Szenarien aus `brain/test_szenarien.py`, für 0,006 USD. Die 60 Läufe oben sind nicht wiederholt.
- Die Verbindung hing zweimal bis zum Abbruch. Darum gibt es einen zweiten Versuch.
- An DeepSeek gehen der Satz und das Inventar, keine Spielernamen und keine Serveradresse.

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
