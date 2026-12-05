# PLAN-FRONTEND — AIBrain Console

Stand: 2026-12-05. Verbindlich vor dem ersten CSS. Drei benannte Stances, eine Entscheidung.

## Drei Alternativen

**A — „Mission Control" (dunkel, Neon).**
Schwarzer Grund, Cyan-Glow, große Statuszahlen, Radar-Optik.
*Verdikt:* verworfen. Das ist die Standard-KI-Dashboard-Ästhetik (Glow, Gradient, Puls) und
behauptet Betriebszustände, die es nicht gibt.

**B — „Werkstatt-Dokumentation" (Papier, Serif, Stempel).**
Creme, Serif-Titel, Stempel-Optik wie ein Prüfprotokoll.
*Verdikt:* verworfen. Passt zum Prüfprotokoll-Gedanken, aber nicht zum Bedienmedium: ein
Live-Kontrollpanel auf dem Bildschirm wirkt damit wie ein Scan von 2005.

**C — „Ops Console" (gewählt).**
Warmes Papierweiß als Fläche, Graphit-Tinte, eine Oxide-Rot-Akzentfarbe, Haarlinien statt Schatten,
Mono für Koordinaten/IDs/Tools, Grotesk für Text. Dichte Listen statt Kartenraster. Ein einziges
lautes Element: die Live-Trace-Zeile mit rotem Quadrat als Zustandsmarker.

## Entscheidung

C. Begründung: Das Produkt ist ein Werkzeug für Leute, die einem Bot bei der Arbeit zusehen. Die
Oberfläche muss Zustände, Koordinaten und Tool-Aufrufe in einer ruhigen, gut lesbaren Fläche zeigen.
Papierweiß + Graphit + Mono liest sich wie ein Servicemanual; der Akzent bleibt für „läuft gerade"
reserviert.

## Tokens

```
--paper      #f5f2ea   Fläche
--surface    #fffdf8   Karten/Panels
--ink        #16181d   Primärtext
--ink-soft   #545a66   Sekundär
--ink-dim    #8a8f99   Tertiär
--line       #e0dbd0   Haarlinie
--accent     #b3362a   Oxide-Rot (nur Live/Aktiv/Primäraktion)
--ok         #1f7a4d   Erfolg
--warn       #b06a1f   Warnung
Radius: 10 (Controls), 14 (Panels)
Schrift: Space Grotesk (UI/Display), JetBrains Mono (Daten, Koordinaten, IDs)
```

Keine Verläufe, keine Glows, keine farbigen Schatten, keine Emojis als Icons. Icons: lucide, 16 px, 1.5.

## Layout

**Landing `/`** — Kopfzeile (Wortmarke, Nav, Live-Punkt) · Hero als asymmetrischer Split
(links: Kicker, H1, ein Absatz, zwei Aktionen, drei Fakten; rechts: Konsolen-Preview mit echten
Tool-Zeilen) · Statusstreifen mit vier Kennzahlen · „Was er kann" als dichte Zweispaltenliste ·
Architektur-Pipeline (4 Schritte, Haarlinien) · Nachweistabelle · Tool-Katalog als Tabelle ·
Fußzeile.

**Console `/dashboard`** — App-Shell: Sidebar 248 px (Status, Navigation, Verbindung), Hauptbereich
mit Bot-Zustand, Task-Composer, letztem Ergebnis und Verlauf. Auf 390 px: Sidebar wird eine
horizontale Statusleiste, Panels stapeln.

## Abnahmekriterien

- Kein Inter, kein Violett-Blau-Verlauf, kein Hero mit Bild-Overlay.
- Kennzahlen in Tabellenziffern; Status ist Punkt + Wort, nie eingefärbter Fließtext.
- Echte Datenform: RCON-Status, sonst ehrlicher Offline-Zustand (kein Fake-„online").
- Kontrast Akzent auf Papier ≥ 4.5:1; Fokusring sichtbar.
- Kein horizontaler Overflow bei 1500 px und 390 px (messien, nicht schätzen).
- Screenshot als Beleg, plus DOM-Messungen für Statusfarben und Overflow.
