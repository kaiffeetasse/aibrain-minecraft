# Dark Mode ohne Bibliothek: Muster und Entscheidung (WEB-7 AC3)

Stand 2026-12-09. Frage: Wie bauen vergleichbare Konsolen (Vercel, GitHub, Linear) einen
Dark Mode, der beim ersten Pixel schon stimmt — und was brauchen wir dafür?

## Beobachtungen

**Tailwind CSS v4** empfiehlt für klassengesteuerte Themes genau eine Zeile CSS:
`@custom-variant dark (&:where(.dark, .dark *));`. Die Farben bleiben als CSS-Variablen
definiert; `@theme inline` mappt sie auf Utilities. Damit genügt eine Klasse am `<html>`,
und jede Komponente liest dieselben Tokens.
Quelle: https://tailwindcss.com/docs/dark-mode (Abschnitt „Toggling dark mode manually“).

**next-themes** (der De-facto-Standard für Next.js) löst dasselbe Problem mit einem
blockierenden Inline-Skript vor dem ersten Paint und `suppressHydrationWarning`; die
Bibliothek kostet dafür zusätzliche KB und einen Provider-Baum.
Quelle: https://github.com/pacocoursey/next-themes („How it works“, `ThemeProvider`).

**Next.js 16 ohne Bibliothek** ist ein dokumentiertes Muster: ein kurzes Inline-Skript liest
`localStorage` bzw. `prefers-color-scheme` und setzt die Klasse, bevor React hydratisiert;
der Umschalter schreibt nur noch `localStorage` und die Klasse. Flash-of-wrong-theme tritt
dann nicht auf, weil das Skript vor dem Body-Paint läuft.
Quellen: https://dev.to/nandot12/dark-mode-in-nextjs-16-with-no-flash-tailwind-css-4-one-inline-script-no-library-ilg ·
https://stackoverflow.com/questions/71277655/prevent-page-flash-in-next-js-12-with-tailwind-css-class-based-dark-mode

**Eine dritte Variante** ist rein CSS (`color-scheme: light dark` + `light-dark()`), die dem
System folgt, aber keinen expliziten Umschalter und keine per-Nutzer-Wahl kennt.
Quelle: https://mohitphogat.medium.com/why-your-dark-mode-flashes-white-and-the-small-script-that-fixes-it-a6e8fb48652e

## Entscheidung für Blockmate

| Muster | Quelle | Umsetzung |
|---|---|---|
| Tokens bleiben die einzige Farbquelle | Tailwind v4 | `:root` (hell) und `.dark` (dunkel) definieren dieselben Variablennamen; neue abgeleitete Tokens (`--line-strong`, `--placeholder`, `--overlay`, Chip-Flächen) ersetzen die letzten hartkodierten Hell-Werte |
| System ist Default, Wahl wird gemerkt | next-themes, Next-16-Muster | Inline-Skript in `layout.tsx` liest `blockmate-theme`; fehlt der Schlüssel, entscheidet `prefers-color-scheme`. Umschalter `ThemeToggle` schreibt `localStorage` + Klasse |
| Kein Flash beim Laden | Next-16-Muster | Skript läuft vor dem ersten Paint; `suppressHydrationWarning` am `<html>` deckt die nachträgliche Klasse ab |
| Ein Umschalter, überall sichtbar | GitHub/Linear | `ThemeToggle` sitzt im Header der Shell **und** der Einstiegsseite; der Ein-Feld-Einstieg bleibt unverändert (nur ein Icon mehr) |
| Kontrast statt Bauchgefühl | WCAG AA | Paare maschinell geprüft (s. Story): Text/Fläche ≥ 4,5:1, Akzent-Button-Text 4,79:1 hell bzw. 7,26:1 dunkel |

Bewusst **nicht** übernommen: `next-themes` (eine Abhängigkeit für ~40 Zeilen Logik),
`light-dark()` (kein expliziter Umschalter, keine gemerkte Wahl) und ein zweites
Farbsystem neben den Tokens (hätte die Ad-hoc-Hell-Werte konserviert).
