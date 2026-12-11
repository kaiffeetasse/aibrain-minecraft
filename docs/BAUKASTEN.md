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
- [x] Schacht → **Stein** (`scripts/toolchain.py --stone 10`)
      Beleg 02:38: Schacht 686/-500 von y 63 bis y 58 (RCON `execute if block 686 62 -500 air` und
      `686 60 -500 air` → „Test passed"), Boden Stein (`686 57 -500 stone` → „Test passed"),
      `687 58 -500 stone` → „Test failed" (abgebaut). Gestoppt bei 4 Blöcken Tiefe, weil Stein
      bei y 58 anfing — der Schacht läuft **nicht** 25–30 Blöcke tief, das war für diesmal nicht nötig.
      9 → 8 Cobblestone im Inventar (RCON `data get entity`).
      Wasser-Falle gefunden und im Mod gefixt: `Terrain.supported()` zählte **Wasser als Boden**,
      der Planer schickte den Bot mitten in die Pfütze (01:08, 01:50, 01:56). Jetzt trägt nur ein
      fester Block. Zusätzlich Schwimm-Hilfe (Sprung halten + Geradeaus-Steuerung zum Ufer) — die
      reichte aber nicht, der Bot kam nur bis y 62.8 und nicht aufs Ufer (ehrlich: offen).
      Aus dem Wasser half nur Admin-`tp` (erlaubt, Infrastruktur).
- [x] Stein-Pickaxe craften — Beleg 02:41: RCON-Inventar `stone_pickaxe: 1`
- [x] Holz-Schwert craften — Beleg 02:31: RCON `data get entity SuperAnii Inventory`
      → `minecraft:wooden_sword: 1` (aus 1 jungle_log → 4 jungle_planks, 2 Sticks).
      Dafür fehlte die Mod-Fähigkeit: Rezept-Tabelle kannte kein Schwert
      (`wooden_sword`/`stone_sword` ergänzt, Slots 0/3 Planks + Slot 6 Stick,
      Jar gebaut + deployt, Restart 02:28). Serverchat „Holzschwert ist fertig gebaut."

- **Wichtig:** `/inventory` der Mod ist unzuverlässig (zeigte 3 Planks als 1, Cobblestone als 0).
  Wahrheit nur per RCON `data get entity SuperAnii Inventory`.
- **Wichtig:** `/job` mit `block=minecraft:stone` scheitert („job failed: 0/10") auch direkt neben
  Stein; einzelne `/mine`-Aufrufe funktionieren. Job-Pfad prüfen.
- Beweis: Inventar enthält `wooden_pickaxe` / `stone_pickaxe`; Serverchat „Fertig: …"

## 2. Haus (7×7, Holz, Tür, Dach)
- [x] Baustelle räumen: Boden auf eine Ebene bringen (Gras/Erde weg, 9×9)
      Pad A: x 673…681, z −495…−487, Zielebene y = 62. Beleg 04:20 (RCON `execute if block … air`):
      238 von 243 Zellen in y63–y65 sind Luft; die 5 Reste sind 2× `fern` + 3× `short_grass`
      (Pflanzen, kein fester Block — bleiben wie bei einem echten Spieler). y64 und y65 sind
      vollständig Luft (81/81), alle 81 Boden-Zellen liegen auf y62 (Gras/Erde/1 Werktisch).
      Blätterdecke (50×y63, 40×y64), Ostrand x681 auf y63 und der Stamm `680/64/-487` per
      Mod-`/mine` abgetragen — Werkzeug: `scripts/pad_sweep.py` (neu), `scripts/house_site.py dig`.
      Der Filterfehler von 03:13 ist behoben: Blätter/Stämme/Lianen gelten jetzt als fest.
      **Offen (überragt nur das Dach):** Stammspitze `680/66…73/-487` (RCON `… 66 -487 jungle_log`
      → passed) und Krone ab y70 stehen noch; fällen, wenn Holz fürs Dach gebraucht wird.
- [x] Fundament-Ring 7×7 aus Planks auf y = Basis
      Beleg 04:41: **24/24 Randzellen** `execute if block <x> 63 <z> minecraft:jungle_planks`
      → „Test passed" (Ring x 674…680 / z −494…−488 auf Boden y62, innen 5×5 weiter leer:
      `677 63 -491 air` → passed). Serverchat „Fundament steht: 7×7-Ring aus Dschungelbrettern auf y63."
      Material: 6 jungle_log → 24 jungle_planks (Dschungelrand, kein Eichenholz in Reichweite).
      Werkzeug: `scripts/foundation.py` (neu) legt den Ring in einer Runde und prüft jeden Block per `/block`.
      **Mod-Fähigkeit ergänzt (Jar 04:30):** `/hotbar?item=&slot=` und `/swap?from=&to=` —
      Inventar-Slot-Tausch über echte Container-Klicks (`ContainerInput.SWAP`). Client-seitiges
      `Inventory.setItem()` wird vom Server verworfen (04:20 getestet, Inventar sprang zurück);
      ohne diese Fähigkeit kommt gecraftetes Material nie in die Hotbar und `/place` bleibt blockiert.
- [ ] Wände 3 hoch, in einer Wand eine Tür (Eichenholztür, 2 hoch)
      Teil-Beleg 04:47 (RCON, y64–66): **61 von 70** Wandzellen `minecraft:jungle_planks` →
      „Test passed"; **Tür steht**: `677 64 -488` und `677 65 -488` = `minecraft:jungle_door`
      (beide „Test passed", obere Hälfte automatisch mitgesetzt). Türöffnung in der Südwand bei
      x 677; Material 6 jungle_log → 24 planks für die Tür, Wände aus 21 jungle_log → 84 planks.
      Werkzeug: `scripts/walls.py` (neu) — setzt Ebene für Ebene, prüft jeden Block per `/block`.
      **Offen (9 Zellen):** `675/64–66/-494`, `676/64–66/-488` (Umgebung der Tür — der Block unter
      der Tür bzw. die Tür selbst scheint den Klick zu schlucken) und `674/66/-492…-494`
      (Ranken in den Zellen, `/mine` auf Ranke greift dort nicht, Pfad dorthin fehlt).
      **Mod-Fähigkeit ergänzt (Jar 04:43 deployt):** Rezept-Tabelle kennt jetzt Türen
      (oak/jungle/spruce/birch/acacia/dark_oak, Slots 0,1/3,4/6,7 → 3 Türen).
      **Gelernt:** `/craft` mit 3×3-Rezept braucht ein **offenes** Crafting-Menü
      (`/use` auf den Werktisch, dann `/craft`, sonst `crafting_table_noetig`); `/craft`-`count`
      wird als *gewünschte Itemmenge* gedeutet, bricht aber bei vollem Rucksack-Slot ab.
      `/place` scheitert reproduzierbar, wenn der Bot **in der Zielzelle steht** (die 3er-Säule
      680/-490 ging erst, nachdem er 2 Blöcke weg stand).
- [ ] Dach flach aus Planks (oder Treppen), Lücke für Eingang
- [ ] Fackeln innen (Kohle aus Stein? sonst weglassen)
- Beweis: `execute if block <x> <y> <z> minecraft:jungle_planks` an 4 Ecken → passed (Haus ist
      Dschungelholz, Eichenholz ist hier nicht in Reichweite; Tür bleibt `minecraft:oak_door`, craftbar);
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
