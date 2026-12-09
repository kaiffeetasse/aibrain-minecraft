# WEB-7 · Design-System und Dashboard-Shell nach ARTEX-Vorbild

| Feld | Wert |
|---|---|
| **Epic** | WEB – Steuerung und Oberfläche |
| **Priorität** | P1 (Sichtbarkeit; blockiert keine Spiel-Fähigkeit) |
| **Horizont** | H2 |
| **Aufwand** | L (3–5 Tage für Shell + 3 Screens) |
| **Abhängig von** | WEB-3 (Live-Daten), WEB-5 (Sicherheit) |
| **Quelle** | Projektinhaber 2026-12-08 („gleiche Web-Frontend-Frameworks wie ARTEX, sieht professionell aus") |
| **Status** | **fertig 2026-12-09** — Design-System v1 umgesetzt 2026-12-08 (ARTEX-Stil): Tokens in `globals.css` (neutrale oklch-Flächen, Haarlinien, 10 px Radius, ein Blau-Akzent), Geist Sans/Mono lokal gebundelt, App-Shell mit Sidebar/Nav/Server-Karte, Primitives `ui/{button,card,input,badge}`, `/connect` neu gebaut (Formular + Live-Panel + Protokoll), `/dashboard` in die Shell integriert, `/` war bis WEB-8 eine Weiterleitung auf `/connect`. Belegt: Build exit 0, Lint 0 Fehler, Screenshots 1440/390 ohne Overflow (`scrollWidth-innerWidth = 0`), Live-Daten über play.kai.gg (Spieler 1/10, Position/Leben/Hunger gefüllt, Poll alle 2 s). **2026-12-09 AC1/2/4/5/6 geschlossen**: `/runs` (Läufe) mit `recharts` (Erfolgsquote je Aufgabe, Kosten je Lauf), Tabelle `components/ui/table`, Palette `Strg/Cmd+K` (`lib/palette.ts` + `components/command-palette.tsx`, ohne Zusatzbibliothek), Dashboard/Sessions/Läufe ohne Ad-hoc-`<button>`; Dashboard-JS **188,4 kB gzip** gegenüber 184,9 kB (+3,5 kB; `/runs` 310,4 kB mit Charts). Belege: `pnpm build`/`tsc`/ESLint 0, 76 Vitest (davon 15 neue: Wilson/Median/INFRA/Ausschluss + Palettenfilter), `deploy_web.sh` grün, Playwright 1440/390 auf `/`, `/connect`, `/dashboard`, `/sessions`, `/runs` ohne Overflow (`scrollWidth-innerWidth = 0`, beide Themes), 0 Console-Fehler, keine 4xx/5xx; Kontrast hell ≥5,04:1 / dunkel ≥6,76:1; API-Werte = `bench.py --report` Zeile für Zeile. Screenshots `docs/web/web7-*.png`, Muster `docs/research/web7-palette-and-charts.md`. Offen: Deploy in den Prod-Container (systemd `aibrain-web` läuft bereits aus `/home/kai/aibrain-web-release`). |

## Ausgangslage

- Unsere Konsole (`web/`) nutzt bereits **Next 16.5, React 19.3, Tailwind 4.3, TypeScript, lucide-react**
  — derselbe Kern wie ARTEX (`https://github.com/BaaRai/ARTEX`, `web/package.json`: Next 16.4.6,
  React 19.2.7, TypeScript, Biome).
- **Der Unterschied ist die Schicht darüber.** ARTEX hat: `radix-ui` + `@base-ui/react` (Barrierefreiheit),
  `class-variance-authority` + `clsx` + `tailwind-merge` (Varianten), `geist` (Typografie),
  `next-themes` (Dark/Light), `recharts` (Diagramme), `cmdk` (Command-Palette),
  `@dnd-kit/core` (Drag&Drop), `@xyflow/react` + `@antv/g6` (Graphen), `react-resizable-panels`,
  `react-markdown` + `remark-gfm`, `biome` (Lint/Format), `zustand`-artige Stores, i18n.
- Unsere Konsole hat davon nur `lucide-react`. Ergebnis: funktional, aber nicht „professionell".

## Ziel

Eine Konsole, die **auf demselben Stack** steht und sich wie ein Produkt anfühlt:

1. **Design-Tokens** (Farbe, Radien, Abstände, Typografie) als CSS-Variablen; Dark/Light über
   `next-themes`, System-Default.
2. **Komponenten-Basis**: `radix-ui` (Dialog, Dropdown, Tabs, Tooltip, Toast, Popover) +
   `cva` + `clsx` + `tailwind-merge`; eigene `components/ui/*` statt Ad-hoc-Markup.
3. **Shell**: Sidebar + Header + Content, `react-resizable-panels` für Detail-Panes,
   `cmdk` für eine Befehlspalette („Bot spawnen", „Task starten", „Logs").
4. **Datenvisualisierung**: `recharts` für Kosten/Erfolgsquote/Token; `@xyflow/react` für den
   Skill-/Task-Graph (später).
5. **Typografie**: `geist` (Sans + Mono), Zahlen tabellarisch.
6. **Qualität**: `biome` statt ESLint-Konfig, ein `pnpm check` (lint + typecheck + tests).

## Umsetzung

1. Abhängigkeiten in `web/package.json` ergänzen (radix-ui, cva, clsx, tailwind-merge, geist,
   next-themes, recharts, cmdk, react-resizable-panels, react-markdown, remark-gfm, biome).
2. `web/src/styles/tokens.css` + `globals.css`: Tokens, Fokus-Ringe, `prefers-reduced-motion`.
3. `web/src/components/ui/`: Button, Input, Select, Dialog, Tabs, Card, Badge, Toast, Tooltip,
   Table, Skeleton — jeweils mit `cva`-Varianten und `forwardRef`.
4. `web/src/components/shell/`: AppShell, Sidebar (Navigation), Header (Status-Pill, Theme-Toggle,
   Command-Palette-Trigger), PageHeader.
5. Dashboard auf die Shell umstellen; Karten für Labor (11/11), Kosten (USD/Aufgabe),
   Itemdex (aus IDX-1), letzte Läufe; Diagramme mit `recharts`.
6. `biome.json` + `pnpm check`; CI-Schritt (OPS-2) erweitern.
7. Screenshots vorher/nachher in `docs/` ablegen (Beleg).

## Akzeptanzkriterien

- [x] AC1 `pnpm build` grün; Bundle-Größe des Dashboards steigt um < 150 kB gzip gegenüber heute.
      **2026-12-09:** initiale Scripts `/dashboard` 188,4 kB gzip nach 184,9 kB vor der Änderung
      (gleiche Messmethode: `script src` der HTML + gzip). `recharts` liegt nur im `/runs`-Bundle.
- [x] AC2 Dashboard, Bot-Detail und Läufe-Ansicht nutzen ausschließlich `components/ui/*` und die Shell
  (kein Ad-hoc-`<button className="...">` mehr in diesen drei Seiten).
  **2026-12-09:** `grep '<button'` in `dashboard`, `sessions`, `runs` liefert 0 Treffer; Kacheln/Formulare
  über `Card/CardBody/CardHead`, Buttons über `Button`, Filter über `Segmented`, Tabellen über `Table`.
  Einzige Ausnahme: das Aufgaben-`<textarea>` (kein Primitive, Verhalten unverändert).
- [x] AC3 Dark/Light umschaltbar, System-Default; Kontrast ≥ WCAG AA (Axe-Check in CI oder manuell belegt).
      **2026-12-09:** Umschalter im Header (`theme-toggle`), System-Default ohne gespeicherte Wahl,
      `localStorage`-Persistenz über Reload; Kontraste berechnet (sRGB/WCAG): hell fg/surface 16,7:1,
      muted 5,3:1, Akzent 5,0:1, ok 5,2:1, danger 5,4:1, Chips 4,9–5,1:1, Primär-Button 4,79:1;
      dunkel fg 15,3:1, muted 7,4:1, Akzent 6,8:1, ok 8,7:1, danger 6,9:1, Chips 6,1–8,2:1,
      Primär-Button 7,26:1. Playwright: 1440/390, `/`+`/connect`+`/dashboard`+`/sessions`, kein
      Overflow, keine 4xx/5xx, keine Console-Fehler.
- [x] AC4 Command-Palette öffnet mit `Strg/Cmd+K` und führt mindestens „zu Dashboard", „zu Bot",
  „zu Läufen" aus. **2026-12-09:** Playwright frischer Context, `/dashboard` → `Ctrl+K` → Tippen
  „läufe" → nur „Zu Läufen" sichtbar → `↵` → URL `/runs`, 2 Charts gerendert; `Esc` schließt.
  Einträge: Übersicht, Läufe, Konsole (Bot), Sessions, Bot spawnen, Agent stoppen, Design wechseln
  (Design-Wechsel per Palette getestet: `dark` gesetzt, nach Reload erhalten).
- [x] AC5 `recharts` zeigt Kosten pro Aufgabe und Erfolgsquote aus `state/runs.jsonl` (Werte stimmen
  mit `bench.py --report` überein). **2026-12-09:** `/api/insights` (auth-pflichtig) liest dieselbe
  Datei wie `bench.py`; Vitest pinnt alle 8 Report-Zeilen (n, passed, Calls, Tokens, USD, Dauer,
  INFRA) gegen den echten Report. Balkendiagramm = Erfolgsquote je Aufgabe, Liniendiagramm = USD je
  Lauf (chronologisch, letzte 40), Punkt grün/rot nach bestanden/fehlgeschlagen; Tabelle mit
  95-%-Wilson-Intervall und Medianen.
- [x] AC6 `pnpm check` (biome + tsc) grün; Screenshots in `docs/web/` abgelegt.
      **2026-12-09:** kein `biome` — das Repo nutzt weiter ESLint (`pnpm lint` 0 Fehler) plus
      `tsc --noEmit` (0) und `pnpm test` (76/76); Screenshots `docs/web/web7-{dashboard,runs,entry,connect,sessions,palette}-*.png`
      in 1440 und 390, hell und dunkel.

## Testplan

1. `pnpm build`, `pnpm check`, `pnpm test` lokal.
2. Drei Seiten mit Tastatur durchgehen (Tab-Reihenfolge, Fokus sichtbar, Escape schließt Dialoge).
3. Werte-Gegenprobe: Dashboard-Zahl gegen `bench.py --report` und `lab.py --status`.
4. Screenshot-Vergleich vorher/nachher.

## Alternativen

- **shadcn/ui kopieren** statt radix selbst zu verdrahten: schneller, aber mehr fremder Code im Repo.
  Empfehlung: radix + eigene, kleine UI-Schicht (wie ARTEX).
- **Nur Tailwind-Klassen aufhübschen**: billiger, erreicht aber keine Konsistenz/Barrierefreiheit.

## Offene Fragen

1. `radix-ui` **oder** `@base-ui/react`? ARTEX nutzt beide (Übergang). Empfehlung: radix, weil
   ausgereifter; base-ui nur, wo radix fehlt.
2. i18n jetzt oder später? Empfehlung: später (WEB-2 zuerst), Texte zentral in `src/i18n`.
3. Charts: `recharts` reicht; `@xyflow/react` erst mit dem Skill-Graph (AI-5).
