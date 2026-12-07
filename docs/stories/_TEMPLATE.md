# <ID> · <Titel>

| Feld | Wert |
|---|---|
| **Epic** | <Epic-Name> |
| **Priorität** | P0 / P1 / P2 |
| **Horizont** | H1 / H2 / H3 / H4 (siehe `docs/VISION.md`) |
| **Aufwand** | S (≤ ½ Tag) / M (1–2 Tage) / L (3–5 Tage) / XL (> 1 Woche, aufteilen) |
| **Abhängig von** | <Story-IDs oder „–"> |
| **Quelle** | <TODO P1-x, KNOWN_ISSUES #n, BACKLOG #n, VISION §n> |
| **Status** | offen |

## User Story
Als <Rolle> möchte ich <Fähigkeit>, damit <Nutzen>.

## Ausgangslage (Ist-Zustand)
Was heute passiert, mit konkreten Dateien, Klassen, Methoden und Belegen
(Logzeile, Lauf in `state/runs.jsonl`, Known Issue). Warum es nicht reicht.

## Ziel (Soll-Zustand)
Was danach anders ist, aus Sicht des Spielers bzw. Entwicklers.

## Umsetzung
Schritt für Schritt, so konkret, dass ein fremder Entwickler ohne Rückfrage anfangen kann:
1. Datei/Klasse anlegen oder ändern (Pfad), mit Signaturen, Datenformaten, Config-Schlüsseln.
2. …
Schnittstellen (HTTP-Endpunkte, Tool-Namen, JSON-Schemas) ausschreiben.

## Akzeptanzkriterien
Unabhängig prüfbar (RCON, NBT, Weltzustand, HTTP-Antwort, Testergebnis), nie die Agentenantwort:
- [ ] AC1 …
- [ ] AC2 …

## Testplan
- **Unit:** welche Tests in `src/test/java/…` bzw. `connector/mod/src/test/…`, `scripts/test_*.py`.
- **Live:** Szenario/Skript, Befehle, erwartete Ausgabe.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen) | … | … | … |
| B | … | … | … |

**Was wäre, wenn …**
- … <Risiko/Sonderfall> → <Fallback/Reaktion>

## Risiken und offene Fragen
- …

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
