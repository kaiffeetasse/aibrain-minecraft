# WEB-7 · Befehlspalette und Labor-Diagramme: Mustervergleich

**Datum:** 2026-12-09 · **Entscheidung:** eigene, abhängigkeitsfreie Palette; `recharts` nur auf der Läufe-Seite.

## Befehlspalette

| Muster | Quelle | Was wir übernehmen |
|---|---|---|
| Tastatur-zuerst, `Strg/Cmd+K` als globaler Einstieg | VS Code: Quick Open (`Ctrl+P`) und Command Palette (`Ctrl+Shift+P`) sind getrennte Modi; die Doku empfiehlt kurze, tastaturzentrierte Wege — <https://code.visualstudio.com/docs/getstarted/tips-and-tricks> | Ein Shortcut, der überall in der Shell gilt; eigenes Suchfeld statt Browser-Suche |
| Fuzzy-Suche über Titel **und** Stichwörter, ein Treffer pro Zeile | `cmdk` (Paco) — Referenzimplementierung für Command Menus, <https://cmdk.paco.me/> | Token-Suche (jedes Wort muss in Label oder Keywords vorkommen, Reihenfolge egal) |
| Aktionen und Navigation in einer Liste, `↵` führt aus | wie oben; zusätzlich Raycast Quicklinks als Muster „ein Feld für alles" — <https://www.raycast.com/core-features/quicklinks> | Gruppen „Gehe zu" / „Aktion" in einer Liste |

**Warum keine Bibliothek:** `cmdk@1.1.1` kostet laut Bundlephobia **16,7 kB gzip** (49,6 kB min) —
<https://bundlephobia.com/package/cmdk@1.1.1>. Die benötigte Logik (Filter, Cursor mit Wrap,
Escape/Enter, Fokus) sind ~40 Zeilen und liegen in `web/src/lib/palette.ts` (mit Tests). Das spart
eine Abhängigkeit im Shell-Bundle, das jede Seite lädt.

## Diagramme

| Muster | Quelle | Entscheidung |
|---|---|---|
| Client-Charts nur dort laden, wo sie gebraucht werden | Next.js: „Optimizing package bundling" empfiehlt, große Client-Libs in die Route zu legen, die sie nutzt — <https://nextjs.org/docs/app/guides/package-bundling> | `recharts` ausschließlich auf `/runs`; Dashboard/Shell bleiben unverändert schlank |
| Responsive Container statt fester Pixelbreite | recharts README/`ResponsiveContainer` — <https://github.com/recharts/recharts> | `ResponsiveContainer` mit `min-w-0`-Eltern (sonst sprengt die gemessene SVG-Breite das Grid auf 390 px) |
| Zahlen exakt wie das Messskript, nicht „ähnlich" | eigene Regel aus den CLAIMS | Aggregation 1:1 wie `scripts/bench.py --report` (Wilson 95 %, Median, INFRA-Ausschluss), per Vitest gegen die acht echten Report-Zeilen gepinnt |

**Kosten:** `/dashboard` initial **188,4 kB gzip** JavaScript gegenüber **184,9 kB** vor der Änderung
(+3,5 kB, Limit laut AC1: +150 kB). `/runs` liegt bei **310,4 kB**, weil dort `recharts` dazukommt;
`recharts@3.11.3` hat laut Bundlephobia 177,5 kB gzip als Vollpaket, im Baum bleibt nur der genutzte
Teil — <https://bundlephobia.com/package/recharts@3.11.3>.

## Konsequenzen

- Die Palette ist tastaturbedienbar (↑↓, ↵, Esc) und hat einen sichtbaren Trigger im Header.
- Charts tragen ihre Farben aus den CSS-Tokens (`var(--accent)`, `var(--ok)`, `var(--muted-fg)`),
  damit Dark/Light ohne zweite Farbtabelle funktioniert.
- Kein zweites Datenformat: die API liest `state/runs.jsonl` dort, wo auch `bench.py` liest.
