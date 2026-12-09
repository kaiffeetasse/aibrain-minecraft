# WEB-6 · Wie andere Anbieter Kosten pro Aufgabe zeigen (Recherche 2026-12-09)

Frage vor dem Bau: welche Muster sind bei den Plattformen üblich, deren Nutzer „was hat das gekostet"
wissen wollen — und was davon übernehmen wir in einer Konsole, die weder Konto noch Team hat?

## Beobachtete Muster

| Anbieter | Belegte Eigenschaft | Quelle |
|---|---|---|
| OpenAI | Nutzung im Usage-Dashboard nach Minute/Stunde/Tag umschaltbar (`1m`/`1h`/`1d`), Filter nach Projekt, Schlüssel, Nutzer und Modell; Kosten zusätzlich über einen eigenen `organization/costs`-Endpunkt, getrennt von den Token-Zahlen | help.openai.com „Reviewing API usage and costs"; Community-Ankündigung „Introducing the Usage API" (Dez. 2024) |
| Anthropic | Zwei getrennte Berichte: `usage_report/messages` (Token, `bucket_width=1d\|1h`, `group_by[]=model`) und `cost_report` (Beträge, `group_by[]=workspace_id,description`); Kosten lassen sich **nicht** je Nutzer aufschlüsseln | platform.claude.com „Usage and Cost API"; support.claude.com „Cost and usage reporting in the Claude Console" |

Gemeinsam ist beiden:

1. **Token und Geld sind zwei Ströme.** Anbieter liefern Token live, Beträge nachgelagert und getrennt.
   Wer sie in einer Zeile zeigt, muss sagen, welche Zahl geschätzt ist.
2. **Zeitfenster als primäre Achse** (Tag/Stunde), nicht „Gesamtsumme seit Anbeginn".
3. **Attribution über das, was es gibt** — Projekt/Schlüssel/Modell. Anthropic sagt ausdrücklich, dass
   Nutzer-Aufschlüsselung fehlt; bei uns ist es bis WEB-1 die **Rolle**, nicht das Konto.
4. **Kacheln für Summen, Tabelle für Einzelfälle.** Diagramme ohne Tabelle beantworten „warum war
   gestern teuer?" nicht.

## Entscheidung für Blockmate

- **Eine Quelle, zwei Zeilen:** Unser Mod schreibt Token **und** USD je Aufgabe in dieselbe
  `aibrain.usage/1`-Zeile (TOK-1) — das ist mehr als OpenAI/Anthropic pro Aufgabe liefern. Wir lesen
  deshalb die Telemetrie direkt im Web (`/api/costs`) und sparen den RCON-Umweg der Story-Skizze.
- **Tagesfenster** (heute / 7 Tage, 1–30 wählbar) wie bei beiden Anbietern, lokale Kalendertage.
- **Kein stilles Null:** fehlt `llm.price`, steht „Preis fehlt" und die Aufgabe wird als `unpriced`
  gezählt; geschätzte Beträge tragen „≈" (Vorbild: OpenAIs Kosten-Endpunkt ist nachgelagert, nicht
  punktgenau).
- **Tabelle je Aufgabe** (Zeit, Aufgabe, Rolle, Token ein/Cache/aus, USD, Dauer) plus Kacheln
  „Heute", „7 Tage", „Ø pro Aufgabe", „Ø pro Spielstunde" — die Spielstunde ist unsere Eigenheit,
  weil das Abo fair-use über Spielzeit und nicht über Anfragen rechnet (VISION §4).
- **Dieselbe Zahl in zwei Implementierungen:** `scripts/usage_crosscheck.py --json` rechnet die
  Buckets nach; ein Lauf vergleicht API-Antwort und Skript Feld für Feld (2026-12-09: identisch,
  244 Aufgaben, 1,706464 $, 0,7055 $/Spielstunde).

Bewusst **nicht** übernommen: Minutenauflösung (unsere Aufgabe dauert Sekunden bis Minuten, ein
Minutenraster wäre Rauschen), Diagramme je Modell (Modellwahl ist bis AI-1 fest), Nutzer-Attribution
(kein Konto, s. WEB-1).
