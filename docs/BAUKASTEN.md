# BAUKASTEN — was bis morgen 08:00 stehen soll

Basis: Weltspawn und Bot-Standort bei **672 / 70 / -480** (Dschungelrand, 478 Stämme
in Reichweite, Wasser in der Nähe). Client läuft als `aibrain-client.service`.

Reihenfolge ist Pflicht — jedes Ziel baut auf dem vorherigen auf. Nach jedem
Schritt: **Beweis per RCON** (`execute if block …` → „Test passed") und Inventar.

## 1. Werkzeug (Voraussetzung für alles)
- [x] 2–4 Stämme → Planks → Sticks → Tisch → **Holz-Pickaxe** (`scripts/toolchain.py --pickaxe`)
      Beleg 01:04: Inventar `minecraft:wooden_pickaxe: 1` (aus 3 jungle_log), Serverchat
      „Ich habe jetzt eine Holzspitzhacke." — Fixes: jungle_planks-Rezept (Mod), Plank-Budget
      3 Stämme statt 2 (2 Stämme ergaben 2 Planks + 2 Sticks = **Holz-Hacke**), /close nach Craft.
- [ ] Schacht 25–30 Blöcke → **Stein** (`scripts/toolchain.py --stone 10`)
      Stand 01:08: Bot steht in einer Wasserzelle (672/62/-489 = water), Schacht dort = Flutung.
      Erst an Land gehen, dann graben. floor()-Fix für negative Koordinaten ist drin.
      Stand 01:27: zweiter Versuch auf trockenem Gras (672/62/-490) — Säule war trocken
      (Gras/Dirt ab 59 Stein), Schacht lief trotzdem voll und der Bot **ertrank**:
      eine Wasserader grenzte **seitlich** an. Neu im Skript: Prüfung der 4 Nachbarn je
      Etage + Nässe am Spieler = Stopp. Danach Inventar leer (Items am Todesort weg).
      Stand 01:50: Bot aus einer 1-Block-Pfütze nur per RCON-`tp` zu retten (674/63/-490);
      `/move` und `/goto` liefen ins Leere („no path to 668/70/-495"), Mod behält ein
      altes Ziel. Nächster Lauf: Werkzeug neu bauen, dann `--stone` mit dem neuen Guard.
- [ ] Stein-Pickaxe + Holz-Schwert craften
- Beweis: Inventar enthält `wooden_pickaxe` / `stone_pickaxe`; Serverchat „Fertig: …"

## 2. Haus (7×7, Holz, Tür, Dach)
- [ ] Baustelle räumen: Boden auf eine Ebene bringen (Gras/Erde weg, 9×9)
- [ ] Fundament-Ring 7×7 aus Planks auf y = Basis
- [ ] Wände 3 hoch, in einer Wand eine Tür (Eichenholztür, 2 hoch)
- [ ] Dach flach aus Planks (oder Treppen), Lücke für Eingang
- [ ] Fackeln innen (Kohle aus Stein? sonst weglassen)
- Beweis: `execute if block <x> <y> <z> minecraft:oak_planks` an 4 Ecken → passed;
      `execute if block <tür> minecraft:oak_door`

## 3. Farm (5×5, Weizen)
- [ ] Fläche 5×5 als Farmland anlegen: Gras/Erde mit Hacke bearbeiten
- [ ] Wasserquelle in die Mitte (Eimer) oder an bestehendes Wasser grenzen
- [ ] Samen aus Gras (kurzes Gras abbauen) einsammeln
- [ ] Samen auf Farmland pflanzen
- Beweis: `execute if block <mitte> minecraft:water`; 3× `execute if block … minecraft:wheat`

## 4. Nether-Portal (10 Obsidian + Feuerzeug)
Lange Kette — nur starten, wenn 1–3 grün sind:
- [ ] Eisen finden (Schacht auf y ≈ 16–40 vertiefen), 3+ Eisen + Kohle
- [ ] Ofen craften, Eisen schmelzen → 3 Eisenbarren
- [ ] Kies abbauen bis Feuerstein (Flint), `flint_and_steel` craften (1 Eisen + 1 Flint)
- [ ] Eimer craften (3 Eisen), Lava schöpfen, Wasser daneben gießen → Obsidian
      (alternativ: 10 Obsidian mit Diamant-Pickaxe — nur wenn Diamanten gefunden)
- [ ] Rahmen 4×5 aus Obsidian bauen, mit Feuerzeug anzünden
- Beweis: `execute if block <rahmen> minecraft:obsidian`; `execute if block <portal> minecraft:nether_portal`

## Regeln für die Nacht
- Kein `/give`, `/setblock`, `/fill` für Agent-Aufgaben. Admin erlaubt: `tp`, `setworldspawn`,
  `difficulty peaceful`, `time set day` (nur Infrastruktur, nicht Material).
- Kein Pixel-/GUI-Klicken: nur Mod-API (`/job`, `/craft`, `/place`, `/use`, `/hold`, `/move`, `/goto`, `/fight`).
- Bei Sturz/Death: Inventar prüfen, ggf. Werkzeug neu bauen — nicht schönreden.
- Jede Nachtstunde: Zwischenstand committen und hier abhaken.
