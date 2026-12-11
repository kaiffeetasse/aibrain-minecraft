# OFFEN — Befundregister (Arbeitsliste für alle Tracks)

**Zweck:** Jeder Befund, der in einem Bericht, Log oder Chat auftaucht, wird hier zu einer
Zeile mit ID. Der Nachtbau und der Kern-Track arbeiten diese Liste **von oben nach unten** ab,
bevor sie neue BAUKASTEN-Punkte anfangen. Ein Befund darf nie nur im Chat leben.

**Regeln**
1. **Wer findet, trägt ein** — Morgenbericht, Nachtbau, Watchdog, Kern-/Produkt-Track. Neue Zeile
   mit ID `F-NNN`, Priorität, Ort (`x/y/z`), Befund, Beweisbefehl und Quelle (Datum).
2. **Priorität:** `P0` = Welt inkonsistent/kaputt (Loch, Verlust, Absturz) · `P1` = blockiert den
   Bauplan (fehlende Fähigkeit, fehlendes Material) · `P2` = Komfort/Schönheit.
3. **Abhaken nur mit Beweis** — Statuszeile bekommt Datum + das RCON-/Test-Kommando, das es belegt
   (`execute if block …` → `Test passed`). Agenten-Prosa zählt nicht.
4. **Erst Lehre, dann Fix** — vor dem Reparieren in `docs/LEARNINGS.md` prüfen, ob dieselbe
   Fehlerklasse schon dokumentiert ist; nach dem Fix die neue Lehre dort ergänzen (eine Regel,
   keine Erzählung).
5. **Nichts löschen** — erledigte Einträge bleiben stehen (Gedächtnis der Schleife).

Status: `offen` · `in Arbeit` · `erledigt` · `verworfen (Grund)`

---

## Offen

- [ ] **F-009** (P0) **Haus ist außen ein Haus, innen eine Baustelle** (Kai 11.12.: „keine Fenster,
      kein Boden, random 2 Blöcke an der Decke"). Box `674/63/-494 … 680/67/-488`.
      **Befund (`bauabnahme.py`, Exit 1):** 23 fehlende Bodenfelder (Gras statt Boden), 0 Fenster
      auf allen vier Seiten, 2 lose `jungle_planks` innen bei `675/66/-491` und `677/66/-490`.
      Grün sind: Wände dicht, Dach geschlossen, 3 Lichtquellen, Tür 2 hoch.
      **Auftrag:** Boden legen (Planks, 7×7 innen), Fenster je Seite auf Augenhöhe (Sand → Glas →
      Scheiben), die 2 Blöcke abbauen und ins Inventar, Dach mit 1 Block Überstand.
      **Abnahme:** `python3 scripts/bauabnahme.py --box 674 63 -494 680 67 -488` → Exit 0, alle
      Regeln aus `docs/BAUORDNUNG.md` grün.
      Quelle: Kai 11.12.

- [ ] **F-008** (P1) **Wasser ist für den Planer kein Weg — obwohl der Client schwimmen kann.**
      `Terrain.java:50` (jede `FluidState` → kein Boden) und `Pathfinder.walkable` (`Pathfinder.java:206/213`)
      werfen Wasserzellen komplett aus dem A*-Graphen. `ConnectorClient.java:1646` kann nur noch
      **heraus** (Sprung halten + geradeaus zum nächsten trockenen Knoten) — nicht **hinüber**.
      Folge: 3-Block-Pfütze = Umweg oder `no path`; Ziele/Kies hinter Wasser unerreichbar.
      **Spec:** Wasserzellen als Knoten mit Kosten ×3 zulassen, wenn (a) Tiefe ≤ 2 (Füße + Kopf im Wasser),
      (b) ein trockener `supported()`-Exit ≤ 4 Blöcke entfernt liegt, (c) Sauerstoff > 50 % — sonst sofort
      zum nächsten Ufer. Im Wasser Sprung halten, Blick leicht nach oben, nur auf festen Knoten landen.
      Tiefes Wasser (> 3) bleibt verboten (Ertrinken 01:27 belegt). Blöcke setzen im Wasser weiter gesperrt.
      **Beweis:** Bot überquert `672/62/-489` → Ufer `674/63/-490` ohne `tp`; Position und Sauerstoff
      während der Überquerung per RCON/`/state` dokumentiert.
      Quelle: Kai 11.12. („der Client kann doch schwimmen").

- [x] **F-001** (P0) **Westwand hatte ein 2-Block-Loch.** `674/63/-489` und `674/64/-489` waren Luft,
      `674/65/-489` stand. **Erledigt 11.12. 11:16** — beide Zellen per Mod-`/place` als
      `minecraft:jungle_planks` gesetzt. Beweis (RCON): `execute if block 674 63 -489 minecraft:jungle_planks`
      → *Test passed*, ebenso für `674 64 -489`; Vollring-Probe y63–66 (96 Zellen) = **94 Planks + 2 Türen,
      0 Luft**. Material: 1 `jungle_log` (Baum bei `695/65/-448`) → 4 Planks, 2 verbaut, 2 übrig (RCON).
      Quelle: Morgenbericht 11.12.
- [ ] **F-002** (P1) **`flint_and_steel` fehlt.** 1 Eisenbarren nötig, die 3 Barren stecken im Eimer;
      Erz nur `697/57/-433` + `697/56/-433` (40er-Radius). `/smelt` nimmt nur Kohle (liegt unter der
      Kiesfläche `676…679/57/-462…-465`). Mod-Rezept (Eisen Slot 0, Flint Slot 1) fehlt noch.
      Quelle: NACHT-LOG 10:19.
- [ ] **F-003** (P1) **`/scan` liefert Untergrund zuerst.** `scripts/flint_hunt.py` nahm die 24 nächsten
      Kies-Treffer → 11× `no path`, 0 Kies. Höhenfilter `y >= Oberfläche` fehlt.
      Quelle: NACHT-LOG 10:19.
- [ ] **F-004** (P1) **Kein Weg aus dem Tunnel.** Bot strandet bei `669/56/-474`; echte Treppe bauen,
      `tp` ist nur Notnagel. Quelle: NACHT-LOG 10:19.
- [ ] **F-005** (P2) **Kies am Ufer ist eine Falle** — nach dem Abbau läuft Wasser nach (RCON: Zelle
      liest `minecraft:water`). Nächste Quelle: Reihe `z−465` (Erde dahinter) oder Binnenland.
      Quelle: NACHT-LOG 10:19.
- [ ] **F-006** (P1) **Nether-Portal: nichts.** Kein Obsidian, kein Feuerzeug, BAUKASTEN §4 hängt.
      Beweis: `/inventory` → `obsidian: 0`, `flint_and_steel: 0` (11.12.). Quelle: Morgenbericht 11.12.
- [ ] **F-007** (P1) **`/craft` prüft die Ziel-ID nicht: `jungle_planks` wurden aus `mangrove_log` gebaut.**
      `GET /craft?item=minecraft:jungle_planks` → `craft/status {wanted:1, made:3, "3x minecraft:jungle_planks"}`,
      danach RCON-Inventar: `mangrove_log` 3→0, `mangrove_planks` 0→**12**, `jungle_log` unverändert 1.
      Erst der zweite Aufruf (einziger Log = jungle_log) lieferte 4 `jungle_planks`. Die Rezeptsuche
      behandelt offenbar die Plank-Familie als austauschbar; Folge: Wandmaterial kann unbemerkt die
      falsche Holzart sein. Beweis: `data get entity SuperAnii Inventory` (11.12. 11:15).
      Quelle: Nachtbau 11.12. 11:15.

## Erledigt

- [x] **F-100** (P0) **Beet war unbepflanzt** (22 Zellen leer, `wheat_seeds: 0`).
      Erledigt 11.12. 10:04 · `451df6a` — 22 Samen aus Kurzgras, Beet 24/24 bepflanzt (RCON-belegt).
      Quelle: Morgenbericht 11.12. → vom Nachtbau noch am selben Vormittag geschlossen.
