# UX-1 · Ein Einstieg, ein Interface (PO-Entscheidung 2026-12-10)

## Problem (vom PO gemeldet)

„Wir haben quasi 3 verschiedene Webinterfaces, das ist viel too much, alle machen irgendwie das
gleiche/ähnliche." Konkret gab es:

| Was | Wo | Inhalt |
|---|---|---|
| Einfacher Einstieg | `play.kai.gg/` (gleiche App, anderer Host) | Adresse + Aufgabe |
| Konsole | `aibrain.kai.gg/connect` | dasselbe plus Rollen, Guard, Quota, Verlauf |
| Übersicht / Sessions / Läufe | `aibrain.kai.gg/dashboard`, `/sessions`, `/runs` | Status, Session, Labor — alles Daten, die die Startseite auch zeigt |

## Entscheidung

1. **Eine Domain**: `aibrain.kai.gg`. `play.kai.gg` leitet per 308 dorthin um.
2. **Eine Startseite**: `/` ist der Einstieg (Adresse + Aufgabe) und wird nach dem Verbinden zur
   Live-Ansicht (Chat, Aktivität, Ergebnis). Kein Wechsel auf eine zweite Seite nötig.
3. **Alt-Seiten leiten um**: `/dashboard`, `/sessions`, `/runs` → 307 auf `/`.
4. `/connect` bleibt als **„Erweitert"** erreichbar (Rollen, Guard, Kontingent, Verlauf), steht
   aber nicht mehr in der Hauptnavigation. Hauptnavigation: Agent · Erweitert · Preise.

## Akzeptanzkriterien

- [x] `https://play.kai.gg/` → 308 auf `https://aibrain.kai.gg/`
- [x] `/dashboard`, `/sessions`, `/runs` → 307 auf `/`
- [x] Hauptnavigation hat drei Einträge statt fünf
- [x] Startseite erklärt in einem Satz, wo die Server-Adresse steht, und bietet `mc.kai.gg` als
      Klick-Beispiel
- [x] Nach dem Verbinden bleibt man auf `/` und sieht Live-Aktivität (Zustand, Aufgabe, Schritt,
      letzte Ereignisse) statt auf eine zweite Seite zu wechseln
- [x] Läuft eine Aufgabe, erklärt die Konsole das (409 mit Aufgabentext) und bietet „Stoppen"

## Offen (Backlog)

- `/connect` in die Startseite als ausklappbares „Erweitert"-Panel ziehen, damit die Route ganz
  verschwinden kann.
- Läufe/Labor-Daten als Abschnitt unter „Erweitert" statt eigene Seite.
