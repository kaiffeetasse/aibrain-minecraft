# BAUKASTEN — was bis morgen 08:00 stehen soll

Basis: Weltspawn und Bot-Standort bei **672 / 70 / -480** (Dschungelrand, 478 Stämme
in Reichweite, Wasser in der Nähe). Client läuft als `aibrain-client.service`.

Reihenfolge ist Pflicht — jedes Ziel baut auf dem vorherigen auf. Nach jedem
Schritt: **Beweis per RCON** (`execute if block …` → „Test passed") und Inventar.

> **Vor jedem neuen Punkt: `docs/OFFEN.md` lesen.** Dort stehen die offenen Befunde
> (Löcher, fehlende Fähigkeiten, Materialengpässe) mit Priorität und Beweisbefehl.
> P0 geht vor, `erledigt` gibt es nur mit RCON-Beleg. Neue Befunde dort eintragen,
> nicht nur im Chat melden.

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
- **Wichtig (13.12. 01:00, F-106):** die Tisch-Kette (`/hotbar` → `/use` → `/craft` am Tisch) ist im Dev-Stack **live belegt**
  (4 `birch_planks` → `crafting_table`, RCON Slot 6; `/hotbar?item=&slot=0` → `SelectedItem` = `crafting_table`;
  `/use` → `screen=CraftingScreen`; `/craft?item=minecraft:wooden_pickaxe` → `{"ok":true,"placed":5}`, RCON `wooden_pickaxe: 1`).
  `ensure_table()` holt den Tisch jetzt per `/hotbar` (nicht `/hold`, das sieht nur Hotbar 0..8) und nimmt die Position aus dem
  **`/scan`**, weil `/place` in dieser Welt eine Zelle zu tief setzt und dabei `ok:false` meldet — die Antwort ist kein Beweis.
  **Korrektur 13.12. 01:07 (F-106/F-107):** der Platzier-Versatz war **nicht reproduzierbar** — `/place` traf in vier Läufen exakt die
  angeforderte Zelle (`-18/73`, `-18/74`, Originalbefehl `-17/73`, RCON je *Test passed*, eine Zelle tiefer *Test failed*). Die
  y72-Tisch-Zelle kam aus einem y72-**Ziel**. Echt war ein anderer Fehler am selben Endpoint: `/place` prüfte das Hand-Item erst
  **nach** dem Anlaufen (Stick in der Hand → 73-Knoten-Pfad, 9,3 Herzen Fallschaden, Tod); jetzt antwortet der Endpoint vorher
  `{"ok":false,"detail":"in der Hand liegt kein Block (…)"}`. Die `/scan`-Regel bleibt: Position nie aus der Antwort ableiten.
  **Nachtrag 13.12. 01:19 (F-108):** der Versatz **existiert doch**, aber nur bei **Lücke** unter dem Ziel — `supportHit()` visierte die
  ersetzbare Zelle unter dem Ziel an, Vanilla ersetzt die Klickzelle ⇒ Block in y−1 (live: Ziel `-37/75/-16` mit y74 = air → Block auf y74;
  Kontrolle mit fester Auflage y74 → exakt). Jetzt gibt `supportHit()` in dem Fall `null` zurück, `/place` antwortet
  „kein Auflageblock direkt unter dem Ziel" und setzt **nichts** (Jar 01:19, belegt an `-30/75/-17` und `-35/75/-17`).

- **Wichtig:** auch das **Hand-Item** kann client-/serverseitig auseinanderlaufen. Vor jedem `/mine`
  mit Werkzeugpflicht: RCON `data get entity SuperAnii SelectedItem` prüfen, sonst droppt der Block
  nichts (07:1x: 2× coal_ore verpufft, weil serverseitig Planks in der Hand lagen).
- **Wichtig:** `/job` mit `block=minecraft:stone` scheitert („job failed: 0/10") auch direkt neben
  Stein; einzelne `/mine`-Aufrufe funktionieren. Job-Pfad prüfen.
- **Wichtig (13.12. 01:35, F-103):** jedes Bau-Skript nimmt jetzt **`--port`** (Default `AIBRAIN_PORT`, sonst 18799)
  und ruft vor der ersten Aktion `connector_target.require_client()` auf — ohne `inGame` **Exit 3** mit Port und Detail
  („kein Client im Spiel auf http://127.0.0.1:18800"): Dev-Läufe also `--port 18800`, nicht mehr blind auf 18799.
- **Wichtig (13.12. 06:03, F-116/F-117):** `tool_prep.py --execute` braucht **beides**: `--host 127.0.0.1` (RCON-Inventar) **und** `--port 18800`
  (Mod-Client); es setzt `toolchain.set_port()` jetzt selbst. `/craft` läuft nur bei **offenem** `CraftingScreen` — `toolchain.open_table()`
  wird vor jedem Stück aufgerufen (nach dem Craft schließt der Mod das Menü). Dev-Stack: `:18800` / RCON `:25576`.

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
- [x] Wände 3 hoch, in einer Wand eine Tür (Dschungeltür, 2 hoch)
      **Voll-Beleg 05:33 (RCON):** **64 von 64** Wandzellen y64–66 `execute if block <x> <y> <z>
      minecraft:jungle_planks` → „Test passed" (Ring x674…680 / z−494…−488, Türzellen ausgenommen);
      Tür `677 64 -488` + `677 65 -488` = `minecraft:jungle_door` (beide passed); Innenraum
      `677 63 -491 air` und `677 64 -491 air` → passed. Serverchat „Waende sind fertig: 3 hoch
      rundum, 64 von 64 Zellen aus Dschungelbrettern, Tuer im Sueden steht."
      Werkzeug: `scripts/walls.py` (Ebenen) + `scripts/walls_finish.py` (neu, Stellposition im
      Innenraum je Zelle).
      **Korrektur 12.12. 06:05 (F-061):** der Ring hat **70** Zellen (3 Ebenen × 24 Randzellen − 2 Türzellen),
      nicht 64. RCON-Gegenmessung: 58 `jungle_planks`, 4 `glass` (Fenster y65), 3 `diorite`, 2 `cobblestone`,
      3 `mangrove_planks` (Rest von F-007) — **0 Luft**, Wand also dicht, aber die Zahl „64/64 planks" ist falsch.
      **Die 9 „Offenen" waren zwei Fehler, beide behoben:**
      1. **Zwei Türen steckten in den Wandzellen** `675/64–65/-494` und `676/64–65/-488` (aus dem
         04:47-Lauf, unbemerkt). Ursache: der Client hielt in Hotbar-Slot 0 Dschungelbretter, der
         Server dort Türen → `/place` platzierte serverseitig die Tür, Client sah „failed".
         Per `/mine` abgetragen (Türen wieder im Inventar), Zellen mit Planks geschlossen.
      2. **Ranken** in `674/66/-494` und `676/66/-488` — `walls_finish.py` räumt sie per `/mine`
         vor dem Platzieren weg.
      **Mod-Fix (Jar 05:2x deployt, Restart):** Slot-Mapping Inventar↔Container-Menü war falsch
      (Inventar-Index 0..35 wurde als Menü-Slot benutzt; Menü 0 = Crafting-Ergebnis → Server
      verwarf den Klick, Client behielt die Vorhersage = Desync). Jetzt `menuSlot()`:
      Hotbar 0..8 → 36..44, Rucksack 9..35 → 9..35; `/swap` nutzt SWAP-Klick bzw. PICKUP-Kette.
      `/place` meldet jetzt zusätzlich, welcher Block tatsächlich in der Zelle steht.
      **Gelernt:** `/inventory` und Client-Inventar können lügen; nach Inventar-Desync hilft
      Dienst-Restart (voller Sync) oder ein akzeptierter Container-Klick.
      **Korrektur 12.12. 06:30 (F-061/F-062, ein Kommando statt Kandidatenraten):** der Ring ist mit
      `scripts/block_probe.py --at <70 Zellen>` **namentlich** gemessen — **58 `jungle_planks`, 4 `glass`
      (Fenster y65: `674/65/-490`, `676/65/-488`, `677/65/-494`, `680/65/-490`), 3 `diorite`
      (`676/64/-488`, `680/64-65/-491`), 2 `cobblestone` (`679/64-65/-494`), 3 `mangrove_planks`
      (`680/64-65/-493`, `680/64/-490`), 0 `air`, 0 Fehler.** Die Zahl „64/64 Wandzellen planks" ist damit
      endgültig ersetzt (70 Zellen, 12 fremdes Material aus F-033/F-035/F-007); die Wand ist **dicht**.

- [x] Dach flach aus Planks (oder Treppen), Lücke für Eingang
      **06:52 FERTIG, 49/49 per RCON belegt:** alle Zellen x674…680 / z−494…−488 auf y67
      `execute if block <x> 67 <z> minecraft:jungle_planks` → 49× „Test passed", 0 failed.
      Serverchat „Dach ist fertig: 49 von 49 Zellen …". Material: 8 Stämme → 32 Planks zu den
      19 vorhandenen. Bauordnung wie geplant: Ring (Auflage y66) → 5×5 → 3×3 → Mitte, per
      `scripts/roof.py` (neu); ein Streu-Plank innen auf y66 (`677/66/−491`, Altlast) per `/mine` entfernt.
      **Drei echte Mod-/Skript-Fehler dabei gefunden:**
      1. `/place` pfadet zum Zielblock, wenn der Abstand > 3.5 ist → „no path" (Dachzelle y67 ist
         unerreichbar). Neu: 4.2 (Jar 06:40), Server akzeptiert es; Reichweite war nie das Problem,
         nur die Client-Schwelle.
      2. Stellposition muss **eng** sein (≤0.7 Block), sonst liegt sie trotz „goto ok" ausserhalb
         der Reichweite; `/move`-Ziel mindestens 1 Block hinter den Wunschpunkt legen („arrived"
         schon bei <1.2 Restweg).
      3. `scripts/log_gather.py` (neu) ersetzt den 9er-Radius-Scan von `log_probe.py` — 5.300
         `/block`-Aufrufe brauchten >180 s; gezielte Kandidaten + y−1-Stellplatz fanden die
         Rankenstämme sofort (3+2 Stämme in ~4 min).
- [x] Fackeln innen (Kohle aus Stein? sonst weglassen)
      **07:12 FERTIG, 3/3 per RCON belegt:** `execute if block <x> 64 <z> minecraft:wall_torch`
      → passed für `675/64/-492` (Westwand), `679/64/-490` (Ostwand), `676/64/-493` (Nordwand).
      Serverchat „Innen brennen jetzt drei Fackeln …". Kohle kam aus dem Erzgang direkt unter dem
      Pad bei `669…670 / 57…58 / -486…-488` (Client-`/scan` block=coal_ore: 179 Blöcke im 32er-Radius,
      höchstes y=58). 2 Kohle gemint, 1 davon + 1 Stick → `/craft torch` = 4 Fackeln; 3 verbaut, 1 übrig.
      **Der eigentliche Blocker war wieder ein Desync:** die ersten beiden `coal_ore` wurden abgebaut
      (Server: air) und **fielen weg** — der Server hatte `jungle_planks` in der Hand
      (RCON `data get entity SuperAnii SelectedItem`), nicht die Spitzhacke. Ohne passendes Werkzeug
      droppt `coal_ore` nichts (Dirt/Mud droppen immer — deshalb fiel es nicht auf). Nach
      `/hotbar?item=minecraft:stone_pickaxe` + RCON-Gegencheck von `SelectedItem` kam sofort Kohle.
      → **Regel: vor jedem `/mine` per RCON prüfen, was der Server als Hand-Item sieht.**
      Mod-Fähigkeit ergänzt (Jar 07:02): Rezept `minecraft:torch` (Slot 0 Kohle/Holzkohle, Slot 3 Stick).
- [x] Einrichtung komplett: Truhe, Werkbank, Ofen, Bett (alle frei auf y64, nie in der Bodenebene)
      **13.12. 12:22 ABGENOMMEN (RCON, echtes Haus):** `bauabnahme.py --box 674 63 -494 680 67 -488 --rcon` → **„Ergebnis: bestanden", Exit 0**
      (alle 11 Regeln ok: Boden dicht/cobblestone, Wände dicht, Fenster je Seite, Innenraum ohne Fremdblöcke, Decke 0 Löcher, 2 Lichtquellen,
      Tür 2 hoch, **Möbel nicht im Boden 0**, **„Einrichtung vorhanden … fehlt: nichts"**, Möbel erreichbar, 0 unbekannt);
      `task_review.py --box 674 63 -494 680 67 -488 --rcon --y-above 3 --time-budget 400` → **„Ergebnis: bestanden", Exit 0**.
      Bett (`orange_bed`) liegt auf `677/64/-491` + `-492` (RCON `execute if block … minecraft:orange_bed` → *Test passed*).
      **Warum vorher rot:** nicht die Welt, sondern der RCON-Kanal — zwei gleichzeitige Verbindungen bekamen die Antworten der anderen (F-126);
      seither serialisiert `rcon.console_lock()` (flock auf `state/rcon.lock`) jeden RCON-Zugriff, und `block_probe` kennt `#minecraft:beds`.
      **13.12. 12:02 — Bett steht jetzt (aus dem Dorf geholt), Abnahme trotzdem rot:** `orange_bed` bei `575/72/4` gemint
      (RCON `execute if block 575 72 4 minecraft:air` *Test passed*), im Haus per `/place` auf **`677/64/-491`**
      (`execute if block 677 64 -491` + `-492` `minecraft:orange_bed` → **beide *Test passed***, Nachbarzellen *failed*).
      **Aber** `bauabnahme.py --box 674 63 -494 680 67 -488 --rcon` sagt „fehlt: Bett", liest dort `podzol`/`unbekannt`
      und meldet zusätzlich 1 offene Wandzelle (`674/66/-489`), 2 Dachlöcher (`680/67/-494`, `677/67/-489`) — Werkzeug-Read
      gegen `execute if block` (**F-126**). Punkt bleibt offen, bis die Abnahme wieder grün ist; Wand/Dach ungeprüft.
      **12.12. 14:05 — Haus jetzt als Ganzes abgenommen (neu `bauabnahme.py --rcon`, ohne Client):**
      `python3 scripts/bauabnahme.py --box 674 63 -494 680 67 -488 --rcon` (245 Zellen, 0 unbekannt) → **10 von 11
      Regeln ok** (Boden 25 Zellen `cobblestone` ohne Loch, Wände dicht, Fenster je 1 pro Seite, Innenraum 0 Fremdblöcke,
      Dach 0 Löcher, 2 Lichtquellen/2 nötig, Tür `[[1, 2]]`, Möbel frei) — **einziger roter Punkt: „fehlt: Bett"**, Exit 1.
      Damit ist der Einrichtungs-Punkt exakt das Bett (F-063), alles andere ist belegt. Werkzeug-Beleg: F-073.
      **12.12. 17:31 — Pflicht-Review des Hauses zum ersten Mal vollständig gelaufen (F-085 gefixt, ein Raster statt zwei):**
      `python3 scripts/task_review.py --box 674 63 -494 680 67 -488 --rcon --time-budget 470` → 637 Zellen, 0 unbekannt, 13 y-Ebenen,
      **Bau 10× ok, 1× `FEHL Einrichtung vorhanden … fehlt: Bett`**, Umgebung **„keine schwebenden Baublöcke"**, **„kein Möbel draußen"**, **Exit 1**.
      ⇒ Haus ist bis auf das Bett abgenommen; der Punkt bleibt offen, weil das Bett fehlt (Wolle-Route F-064, Client F-048).
      **12.12. 17:57 — zweiter Voll-Review mit flacherem y-Fenster (F-086):** `task_review.py --box 674 63 -494 680 67 -488 --rcon --y-above 3 --time-budget 400`
      → **490 Zellen 7×10×7** (10 Ebenen y61…70, 0 unbekannt) statt 637/13 Ebenen, Ergebnis identisch: **Bau 10× ok, 1× `fehlt: Bett`**,
      Umgebung „keine schwebenden Baublöcke" / „kein Möbel draußen", Kopfzeile „Umkreis 0, nur Hauskörper". Reale Rate dabei **1,21 s/Zelle** (F-087).
      **12.12. 06:45 per RCON nachgezählt (Haus-Innenraum 100 Zellen, `block_probe.py --box 675 63 -493 679 66 -489`):**
      `crafting_table` `675/64/−493`, `wall_torch` `676/64/−493`, `chest` `677/64/−493` (**leer**, `data get block` → `Items: []`),
      `furnace` `679/64/−492`, `torch` `679/64/−490`; Boden y63 = 25× `cobblestone`, 20 Zellen y64 Luft.
      ⇒ **3 von 4 Möbeln stehen, nur das Bett fehlt** — und Wolle ist weit: kein passives Tier im 96er-Radius
      (forceload 110 Chunks, `execute if entity` → *Test failed* für sheep/cow/pig/chicken), nächste Plains
      `768/63/−266` = **243 Blöcke** (F-063). Bett = 3 Wolle + 3 Planks (1 `jungle_log` → 4 Planks).
      **Korrektur 12.12. 06:53:** an dieser Plains-Koordinate stehen **0 Schafe** (88-Chunk-`forceload`, Zählung
      je Art per Scoreboard; auch cow/pig/chicken 0, nur 1 `horse`). Alternativen gemessen: `village_savanna`
      **499 Blöcke** (Dorf = Bett), `mineshaft` **249 Blöcke** (Truhen → String). Route erst entscheiden.
      **12.12. 11:15 nachgemessen (F-063):** `locate structure` liefert **absolute** Koordinaten — Dorf
      `576/0`, Mineshaft `880/−352`. Etappen-Zensus auf beiden Routen (Ost x700…1260, Dorf-Route 672/−480 → 576/0):
      sheep/cow/pig/chicken **überall 0**, am Dorf je 1 `villager` ⇒ Wolle nur über Dorf-Bett (499 NNW) oder
      Mineshaft-Truhen, kein Tier auf dem Weg (`state/bett-route-census-2026-12-12.json`).
      **12.12. 11:20 — die Luftlinie ist kein Weg (F-064):** 63 Stichproben alle 8 Blöcke lesen auf y62 vier
      Wasserpunkte (`666/−449` … `661/−425`); die y62-Maske über x648…674 / z−465…−415 ist **112 von 154 Zellen Wasser**
      (`state/route-water-mask-2026-12-12.txt`). Der See beginnt ~20 Blöcke nördlich der Basis, und der Bot kann nicht
      aus Wasser klettern ⇒ Bett-Ausflug erst nach vermessenem Umweg/Brücke.
      **12.12. 11:50 — Korridor-Raster (neu `scripts/route_mask.py`):** x520…700 / z−480…0, Schritt 8 →
      **349/1.464 Fußzellen Wasser**; Basis-Insel 76 Zellen, Dorf-Verbund 977, Lücke scheinbar 1 Zelle bei
      x600…632 / z−392…−376. Bei Schritt 2 ist der Anmarsch dorthin **nicht** trocken (13 nasse Punkte z−460…−402,
      `--route` Exit 1) ⇒ Weg noch nicht belegt, Bett bleibt offen (F-063/F-064).
      **12.12. 12:00 — Schritt 1 sagt: das Band ist durchgehend, es braucht eine Brücke (F-064):** Maske Schritt 2
      (x560…700 / z−480…−340, 5.041 Zellen) **1.896 Wasser**; BFS ab Basis → 942 Zellen, **max z −406**. Schritt-1-Maske
      (x590…660 / z−416…−380, 2.627 Zellen) **1.441 Wasser**, BFS ab `606/−408` → **max z −405**, z−404 fast durchgehend
      Wasser ⇒ die „1 Rasterzelle Lücke" der 8er-Maske ist ein Rasterartefakt. Brücke in `cobblestone` (78 im Inventar),
      **12.12. 12:20 auf Schritt 1 durchgerechnet: genau 5 Brückenzellen** `606/−415`, `607/−404`, `607/−403`,
      `607/−402`, `608/−401` (Dijkstra mit Wasserkosten ab `672/−478`, 285 Wegpunkte bis z−380; echte Route-Prüfung
      285 Punkte / 5 nass / y63 trocken). **Höhe korrigiert 13:05 (F-064): die Wasserzellen liegen auf y62
      (`water[level=0]`), y63 ist `air` bzw. `vine` → gesetzt wird auf y62 in die Wasserzelle**, sonst stünde die
      Brücke 1 Block über dem Ufer (`mangrove_roots` auf y62 bei `608/−402`). Bei `606/−415` und `607/−404`
      steht oben eine `vine` — vor dem Setzen abbauen; die 5 Zellen liegen in **3 Gruppen** (1 + 3 + 1).
      Danach Route mit `route_mask.py --route … --route-step 1 --forceload` belegen (Nordteil x590…600 / z−380…0 fehlt noch).
      **12.12. 12:55 — Begehbarkeit mit `scripts/route_ground.py` gemessen (F-066):** Nordweg **413 Punkte, 0 Löcher,
      0 Sprünge > 1, Exit 0** (Boden + Stufe belegt); Westanmarsch **285 Punkte, 0 Löcher, aber 13 Kanten +2/+3, Exit 1**
      (F-067 — dort erst Umweg/Trittstufe, dann Brücke). Die 5 West-Brückenzellen sind weiterhin genau
      `606/−415`, `607/−404`, `607/−403`, `607/−402`, `608/−401`; Nord kommen `608/−380…−373`, `608/−363` (Wasser auf
      y64) und `576/−81` dazu.
      **12.12. 13:10 — West-Anmarsch repariert (F-067 erledigt, F-070 neu):** `scripts/route_repair.py` hat alle
      13 Sprungkanten mit Umwegen um die 1-Block-Säulen ersetzt, ohne einen Block zu setzen; neue Kette
      `state/route-west-step1-fixed-2026-12-12.txt` (**311 Punkte**) und unabhängige Gegenprobe
      `route_ground.py … --forceload` → **Exit 0, 0 Löcher, 0 Sprünge > 1**. Nasse Zellen jetzt **7** statt 5
      (`+608/−425`, `+622/−440`) ⇒ Brückenbedarf West **7 `cobblestone`**, Gesamtweg **12** (F-070).
      Der Weg ist **noch nicht gegangen** (Client fehlt, F-048) — F-064 bleibt offen.
      **12.12. 13:37 — Gesamtweg als eine Kette gemessen (F-071):** `state/route-base-village-2026-12-12.txt`
      (311 West-Punkte + 22 Nord-Wendepunkte), `route_ground.py --forceload` → **725 Punkte, 0 Löcher,
      0 Kanten > 1 Block, Exit 0**; nasse Zellen **14 verschiedene**: West 7 (`606/−415`, `607/−404`, `607/−403`,
      `607/−402`, `608/−401`, `608/−425`, `622/−440`), **Naht 1 (`607/−380`)**, Nord 6 (`608/−380…−373`,
      `608/−363`, `576/−81`). Alle 14 liegen auf **y62 `water level=0`**, gesetzt wird also auf y62; Ranken auf y63
      vorher weg bei `606/−415`, `607/−404`, `608/−425`. Bruchstein-Bedarf **14** von 78 im Inventar (F-058).
      **12.12. 14:30 — das Bett selbst ist jetzt belegt und liegt 11 Blöcke über dem Routenende (F-074):**
      `scripts/bed_hunt.py` (neu, Block-Tag `#minecraft:beds` per RCON) findet **`572/77/15` + `573/77/15`**
      (Fuß+Kopf, ein Bett) im Savannen-Dorf; Hausboden dort `acacia_planks` auf **y76**, `villager` steht auf y78.0.
      Die 725-Punkte-Route endet bei `576/0` mit **level 65**, am selben Punkt ist y74…78 aber Luft — Boden y71/72
      ⇒ das Dorf liegt **7–11 Blöcke höher** als das Routenende, und die letzte Etappe (576/0 → 572/15) hat
      +5/−5/+4/+4-Kanten (`route_ground.py --up 14`, Exit 1). Der Weg ist also **nicht** bis zum Bett gemessen.
      **12.12. 14:44 FERTIG gemessen (F-074) — die letzte Etappe braucht keine Treppe, nur einen Umweg:**
      mit dem neuen `route_ground.py --canopy` (Krone ≠ Boden) ist die gerade Linie `576,0 → 574,8 → 572,15`
      **2× +4** (`576/1→2`, `573/10→11`, Krone in 0 Zellen = echter Hang), aber Nord-Süd-Linien an acht x-Positionen
      zeigen `x566`, `x568`, `x588` mit **0 Kanten > 1**. Begehbarer Weg (echte Läufe, Exit 0, nichts gebaut):
      **`576,0 → 568,0 → 568,16 → 572,15` = 29 Punkte, 0 Löcher, 0 Kanten > 1** (Pegel 72 → 73 → 74 → 75 → 76 → 77,
      natürliche Rampe), Ost-Variante über `588` = 45 Punkte, ebenfalls Exit 0. Bett-Gegenprobe 14:45:
      `execute if block 572 77 15 #minecraft:beds` → *Test passed*. **Offen bleibt nur das Gehen selbst** (Client fehlt,
      F-048) und der Hauseingang am Bett (per `route_ground` nicht prüfbar).

- Beweis: `execute if block <x> <y> <z> minecraft:jungle_planks` an 4 Ecken → passed (Haus ist
      Dschungelholz, Eichenholz ist hier nicht in Reichweite; Tür bleibt `minecraft:oak_door`, craftbar);
      `execute if block <tür> minecraft:oak_door`
      **13.12. 06:02 — Morgen-Nachmessung ohne Client (RCON `100.72.111.97:25575`, Voller Raster statt Stichprobe):**
      Dach y67 **49/49 `jungle_planks`**; Fundament-Ring y63 **24/24**; Wände y64–66 **72 Zellen, 0 Luft**
      (58 `jungle_planks`, 4 `glass` = Fenster y65, 3 `diorite`, 3 `mangrove_planks`, 2 `cobblestone`, 2 `jungle_door`);
      Boden y63 innen **25/25 `cobblestone`**. Möbel: `crafting_table 675/64/−493`, `chest 677/64/−493` (leer), `furnace 679/64/−492`.
      **Licht: nur 2** — `wall_torch 676/64/−493` und `torch 679/64/−490`; die dritte Fackel `675/64/−492` ist **Luft** (neu **F-123**, P2).
      **Bett: keins** (`#minecraft:beds` an vier Innenzellen → *Test failed*) ⇒ F-063 unverändert der einzige rote Punkt.
      Quelle: Morgenbericht 13.12. 06:02.

## 3. Farm (5×5, Weizen)
- [x] Fläche 5×5 als Farmland anlegen: Gras/Erde mit Hacke bearbeiten
      **09:32 FERTIG und HALTEND, 24/24 per RCON belegt:** Feld = **x675…679 / z−481…−477 auf y63**
      (5×5, Wassersäule in der Mitte `677/63/−479`). Nach dem Eggen `execute if block <x> 63 <z>
      minecraft:farmland` → **24 von 24** (25. Zelle ist Wasser) „Test passed"; **nach 125 s erneut
      geprüft: weiterhin 24/24** — das ist der Gegenbeweis zum alten Befund „ohne Wasser nach <90 s
      wieder dirt". Serverchat per `/chat` gesendet (`ok:true`): „Das Beet steht: 5x5 Farmland mit
      Wasserquelle in der Mitte, zwei Weizen gepflanzt."
      **Warum diese Fläche:** das alte 5×5 (z−484…−480) liegt unter dem Teich-Überlauf
      (`676…677 / y64 / z−483…−482`) — Zellen mit Wasser **über** sich lassen sich nicht eggen.
      `z−477` war Hangstufe (Oberfläche y64) → 5 Blöcke (`675…679 / 64 / −477`) per `/mine` abgetragen;
      am Ostrand lagen zusätzlich 2 Grasblöcke auf y64 (`678…679 / 64 / −479`), ebenfalls weg.
      **Neue Hacke:** die alte war zerbrochen; aus 2 `oak_planks` + 2 `stick` am Tisch `673/62/−488`
      gecraftet (RCON `wooden_hoe`, damage 14 nach 26 Nutzungen). Der Tisch muss per `/use` geöffnet
      sein, sonst antwortet `/craft` mit `crafting_table_noetig` — der Mod prüft `CraftingMenu`.
      Werkzeug: `scripts/farm.py` (skip Wasser/Plantagen) + **neu** `scripts/field_map.py`
      (Geländekarte per RCON `execute if block`, eine Verbindung).
- [x] Wasserquelle in die Mitte (Eimer) oder an bestehendes Wasser grenzen
      **09:31 FERTIG, per RCON belegt:** Wasser **als Quelle**, nicht als Rinnsal —
      `execute if block 677 63 -479 minecraft:water[level=0]` → „Test passed" (vorher war der Eimer-
      Eintrag am Teichrand in den Überlauf gelaufen und las `level=8`).
      Ablauf: Eimer am Pond-Quellblock `672/62/−493` gefüllt (`/bucket/fill` → `water_bucket`,
      RCON `SelectedItem`), Beet-Mitte `677/63/−479` per `/mine` ausgehoben (RCON `air`),
      `/bucket/empty` dort → `water[level=0]`, Eimer danach wieder leer (`bucket`).
      Hydrierung deckt 5×5 (Radius 4), deshalb hält das Farmland jetzt (siehe oben, 125-s-Test).
      **Historie (überholt):** **07:48 technisch gekonnt, aber NICHT haltbar (ehrlich):** Eggen funktioniert — 25/25 Zellen
      x675…679 / z−484…−480 (y63) waren `minecraft:farmland` (RCON „Test passed"), Serverchat
      „Beet ist fertig …". **Aber ohne Wasser ist das Farmland nach <90 s wieder `dirt`** (07:58
      gemessen: 3 Zellen frisch geeggt → +90 s alle drei `dirt`; 07:57 waren von 25 nur noch 9
      übrig). Unhydriertes Farmland revertiert per Random-Tick — der Schritt ist also erst sinnvoll,
      wenn Wasser daneben liegt. Fläche bleibt als gemähtes, flaches 5×5-Feld (x675…679 / z−484…−480,
      y63) liegen; Hacke steht im Hotbar-Slot 0.
      **Damit ist §3 hinter §4 (Eisen → Eimer) blockiert.** Stand 08:32 ist der **Eimer gecraftet**
      (3 Eisen verbraucht) — aber Wasser-Schöpfen mit `/use` funktioniert noch nicht (§4, offen).
      Alternative ohne Eimer: Beet auf y62
      direkt an den Teich (Wasser bei `672/62/−492…−493`) — dort ist aber keine 5×5-Fläche frei
      (nur 3 Spalten Gras, x669…671 / z−491…−486), also Terrainarbeit.
      **Mod-Fähigkeit ergänzt (Jar 07:37):** Rezept `minecraft:wooden_hoe` (Planks 0/1, Sticks 4/7).
      Werkzeug: `scripts/farm.py` (neu; Pflanzen weg, Hacke in die Hand, n× `/use`, RCON-Zählung).
      **Zwei echte Mod-/Skript-Fehler dabei gefunden und behoben:**
      1. `queueCraft` löste alle Zutaten **vor** dem Klicken auf denselben Inventar-Slot auf. Bei
         2× `planks` aus einem 1er-Stack (1 `jungle_planks` + 3 `oak_planks`) fand der zweite
         PICKUP den Slot leer → Grid `1 plank + 2 sticks`, „kein Ergebnis" (07:33). Fix: Zutaten
         nach Quell-Slot gruppieren (PICKUP → alle Rechtsklicks → zurücklegen) und Slots mit
         `count − bereits verplant` wählen; reicht der Bestand nicht, kommt „fehlt: …" statt
         stillem Fehlschlag.
      2. Erster Standort x676…680 war an `680/64/−480` **kein** Gras auf y63, sondern y64
         (Hangstufe, RCON) → Fläche auf x675…679 verschoben.
      **Nebenbei:** beim Kurzgras-Abbau 1 `wheat_seeds` gedroppt (Inventar Slot 10) — 24 fehlen.
      **Regel gelernt:** Eggen ohne Wasser ist verlorene Arbeit; erst Wasser, dann Hacke.
      **Historie (überholt):** **Blocker:** Eimer braucht 3 Eisen → §4. Ohne Wasser hält kein Farmland (siehe oben).
      **09:0x Eimer-Füllen gelöst (Mod):** `/bucket/fill?x=&y=&z=` und `/bucket/empty?x=&y=&z=`
      (Jar 08:52 deployt). Ursache des alten Fehlschlags: `BucketItem` füllt/leert nur in
      `Item.use()` per **eigenem** Raycast; `/use` (`useItemOn`) läuft nie in diese Logik.
      Die neuen Endpunkte zielen per `/look` auf die Zelle und schicken einen echten Rechtsklick
      (`gameMode.useItem`). Beleg: `bucket → water_bucket` (RCON `SelectedItem`),
      Ausgießen in `677/63/−482` → RCON `execute if block 677 63 -482 minecraft:water` „Test passed",
      danach wieder `bucket`.
      **Damals offen (jetzt gelöst):** Beet-Geometrie am Teich-Überlauf (`676…677 / y64 / z−484…−482`),
      dadurch 4 Zellen nicht eggbar; `677/63/−482` las `water[level=8]`; Hacke zerbrach; bei `z=−478`
      Oberfläche y64. → Feld nach Süden auf `z−481…−477` verschoben und Wasser als **Quelle** in die
      Mitte gesetzt (siehe oben).
- [x] Samen aus Gras (kurzes Gras abbauen) einsammeln
      **09:55 FERTIG, per RCON belegt:** 22 `wheat_seeds` aus **173 abgebauten `short_grass`**
      gesammelt (Drop-Rate gemessen ≈ 1/7,9 — passt zu 1/8). Vorgehen: Client-`/scan`
      block=minecraft:short_grass (166 Treffer im 16er-Radius, kein `tall_grass`), dann je Block
      `/mine` + **auf die abgebaute Zelle laufen** (sonst despawnt der Drop); Werkzeug
      `scripts/seed_hunt.py` (neu). Inventar (RCON) vorher 0 Samen, nachher 22.
      Einige Ziele blieben offen (`arrived`/`stuck`, Hangstufe y66 bzw. „no progress") — nicht
      verschüttet, nur unerreichbar; egal, die Rate reichte.
- [x] Samen auf Farmland pflanzen
      **09:59 FERTIG, 24/24 per RCON belegt:** `execute if block <x> 64 <z> minecraft:wheat`
      → **24 von 24** „Test passed" (0 failed) auf x675…679 / z−481…−477; Wasserzelle
      `677/63/−479` weiter `water[level=0]` (passed). Werkzeug `scripts/plant_wheat.py` (neu):
      `/hotbar?item=minecraft:wheat_seeds&slot=0`, dann `/use` je Zelle (Oberseite), Prüfung per
      RCON; die letzte Zelle `679/64/−477` war von der Beet-Mitte „zu weit weg" → Bot auf
      `678/64/−478` gestellt, dann gepflanzt. 0 Samen übrig. Serverchat „Das Beet ist voll:
      24 von 24 Zellen mit Weizen bepflanzt …" (`ok:true`).
- Beweis: `execute if block <mitte> minecraft:water`; 3× `execute if block … minecraft:wheat`
  **Nachtrag 12.12. 01:55 (RCON): real stehen 20 Weizen, nicht 24** — `676/64/−477`, `678/64/−478`,
  `679/64/−478` sind Luft über `grass_block` (nie Farmland), `679/64/−481` ist eine `vine`. Wasser
  `677/63/−479` weiter `water[level=0]`. Details/F-Zeile: F-057 in `docs/OFFEN.md`; keine Pflanze
  verloren, der Feldzuschnitt war zu groß angenommen.

## 4. Nether-Portal (10 Obsidian + Feuerzeug)
Lange Kette — nur starten, wenn 1–3 grün sind (3 ist hinter dieser Kette blockiert, also erlaubt):

> **13.12. 13:21 — Material für den Guss liegt jetzt im Inventar (F-129):** `bucket 1`, `flint_and_steel 1`, `flint 1`,
> `crafting_table 1`, 137 `cobblestone`, 21 `stick` (RCON-Inventar, Identität `2e744f06…`, siehe `state/identity.json`).
> Es fehlt nur noch das Graben/Gießen selbst: `tool_prep.py --execute` (Steinpickel) → `portal_dig.py --execute` →
> `pour_test.py --dry-run` → `--execute`. Kein Obsidian im Raster (Morgenbericht 06:05), kein Portal.
> **Stand 13:36:** **F-131 ist erledigt** (Jar md5 `4dbbaf9a…`): `/craft` meldet `ok:true` nur noch bei belegtem Inventar-Zuwachs und
> der Fehlerfall ist live reproduziert (`stone_pickaxe` → `ok:false, "Server hat den Craft nicht verbucht"`); Kontrollen
> `mangrove_planks` +4 und `wooden_pickaxe` +1 liefen mit `"Inventar +N belegt"` durch. Damit steht weiter **1** von 2 Steinpickeln:
> der zweite scheitert an **F-132** (Server verwirft jeden Craft mit `cobblestone`; Planks/Stick-Rezepte gehen). Vor `portal_dig --execute` fehlt also
> ein Steinpickel oder der F-132-Fix.

> **13.12. 14:20 — Werkzeug-Budget falsch gezählt (F-133): der Schacht ist mit dem vorhandenen Werkzeug grabbar.**
> `tool_prep.py`/`portal_dig.py --dry-run` sagen „1× stone_pickaxe = 131 Hiebe fuer 242 Zellen — reicht NICHT", weil sie **nur** Steinpickel zählen.
> Im Inventar liegen zusätzlich **2 frische `wooden_pickaxe`** (Slots 6 + 33, je 59 Hiebe) ⇒ **2×59 + 131 = 249 ≥ 242**. Also nicht auf den zweiten Steinpickel (F-132) warten:
> erst die Holzpickel ins Budget rechnen, dann `portal_dig.py --execute` starten (Holz gräbt langsamer, droppt aber `cobblestone` wie Stein).
>
> **13.12. 14:42 — F-133 erledigt, das Graben hat begonnen: 16 von 242 Zellen sind im Schacht weg (y30 → y20).**
> `tool_prep.py --dry-run` sagt jetzt `3× wooden_pickaxe (153) + 1× stone_pickaxe (131) = 284 Hiebe fuer 242 Zellen — reicht` (Exit 0);
> `portal_dig.py --execute --budget 120` grub 15 Zellen in Folge mit der **Holzspitzhacke** in der Server-Hand (RCON `SelectedItem`,
> damage 24→58). Luft-Gegenprobe: `execute if block 648 28 -494 minecraft:air`, `647 27 -494`, `648 25 -494`, `647 22 -493`,
> `648 21 -494`, `647 20 -494` → je *Test passed*. Dafür waren zwei Fixes nötig (F-134: `/move` und `/mine` antworten vor der Welt;
> Warten auf RCON-Position, Distanzcheck, 12-s-Poll auf `replaceable`). **Offen: F-135** — `/move` meldet „arrived" bei `647/19/-494`,
> während die Server-Position `647.30/23.00/-493.05` bleibt; ohne diesen Fix kommt der Schacht ab y20 nicht weiter.
>
> **Vor dem ersten `/mine` (F-058, 12.12. 01:58):** das einzige Werkzeug ist `wooden_pickaxe` mit **Schaden 57/59**,
> also 2 Nutzungen. Material für Ersatz liegt bereit (78 `cobblestone`, 6 `stick`, `crafting_table` im Inventar):
> erst `tisch setzen → /use → /craft?item=minecraft:stone_pickaxe`, RCON `Inventory` prüfen — dann graben.
> **Budget 06:03:** 208 Grabzellen ÷ 131 Nutzungen (Vanilla) ⇒ **zwei** Steinspitzhacken craften (6 Cobblestone + 4 Sticks),
> sonst steht der Bot nach der Hälfte des Schachts ohne Werkzeug da.
>
> **Reihenfolge bis zum ersten Guss (F-056, gemessen 12.12. 05:05):** Schacht `650/30` → y−54 (~84 Blöcke),
> 2-hoher Gang `x649 → 640` auf `z−492/−493`, **Standtasche** `640/−54…−53/−492` (heute `deepslate` — ohne sie
> steht der Bot im Fels), erst dann die 20 Nischen-Zellen bei x639 schneiden und je Zelle Lava + sofort Wasser.
> Budget ~105–110 Grabblöcke, nicht 20.
>
> **21:22 (F-095) — Reihenfolge vor dem Guss:** `scripts/pour_test.py --dry-run` ist der Vortest (RCON, ohne Client):
> Rahmenzelle fest/fluidfrei, Boden unter der Standzelle, Füllquelle `lava[level=0]` — **rot ist derzeit die Standzelle
> `642/−54/−492`: sie ist Fels, der 60-Zellen-Aufstellraum ist nie gegraben worden.** Also erst Nische graben
> (`portal_access.py`-Plan, 242 Zellen), dann `--dry-run` → Exit 0, dann `--execute` (ein Kommando für den Ein-Zellen-Guss).
>
> **22:55 (F-099) — Werkzeug vorher craften:** `python3 scripts/tool_prep.py --execute` rechnet Hiebe gegen Zellen,
> prüft Material (3 `cobblestone` + 2 `stick` je Steinpickel) und craftet die fehlenden Stücke am Tisch; ohne genug
> Werkzeug bleibt `portal_dig.py --execute` bei Exit 5 stehen und verweist auf diese Zeile.
>
> **21:34 (F-096) — das Graben ist jetzt ein Kommando:** `python3 scripts/portal_dig.py --execute` arbeitet die 242 Zellen
> in Plan-Reihenfolge ab, belegt jede mit RCON (`SelectedItem` vor dem Mine, `#minecraft:replaceable` danach), setzt nach
> Zeitbudget/Absturz in `state/portal-dig.json` fort. Stand 21:34 (Trockenlauf): **3 Luft / 239 fest / 0 Fluid**, Exit 0.
>
> **Korrektur 18:34 (F-088):** Nische jetzt **3 Ebenen tief** — Molde `x640` (Rahmen), Aufstellraum `x641`/`x642`,
> Rücken `x639` bleibt Fels, Stand `642/−54/−492`, **kein Pfropfen**. Belege: `portal_site.py --reach` → 14/14 sichtbar,
> reach max 4,04 (Exit 0); `portal_site.py --probe --depth 3 --plane 640` → 112 Zellen, alle fest, 0 Fluid (Exit 0).
> Grabplan **242 Zellen** (Schacht 168 + Gang 18 + Nische 60, 103 Auflagen). Der Guss selbst ist ungetestet (Client, F-048):
> **eine** Testzelle `640/−54/−493` gießen, RCON `obsidian` prüfen, dann die restlichen 13.
>
> **Korrektur 05:30 (F-059):** der Anmarsch ist gerechnet: **208 Grabzellen** (Schacht 2×2-Spirale 168, Gang 20,
> Nische 20) + 98 Auflagen — und **17 Zellen sind schon Luft (y9, y−16…−24), 6 Auflagen fehlen**. Der Beleg
> „783/783 fest" (00:22) ist widerlegt. Vor dem Graben `python3 scripts/portal_access.py --probe` (Exit 0 = Weg frei).
- [x] Eisen finden, 3+ Eisen + Kohle
      **08:07 belegt:** Treppenschacht + Tunnel von der Oberfläche `663/64/-476` bis `663/57/-483`
      (7 Stufen) und weiter südlich bis `663/57/-491`, alles per `/mine` (2–3 hoch), RCON-Gegenprobe
      `execute if block 663 60 -481 minecraft:air` → „Test passed", `663 57 -488 air` → passed.
      4 `iron_ore` abgebaut, RCON `execute if block <x> <y> <z> minecraft:air` → passed für
      `663/57/-475`, `663/56/-475`, `664/57/-493`, `666/55/-491`. Inventar (RCON):
      **`raw_iron: 3`**, `cobblestone: 33`, `coal: 1`, stone_pickaxe (damage 68).
      Werkzeug: `scripts/iron_hunt.py` (Treppe+Tunnel+Erz) und `scripts/iron_tunnel.py` (Tunnel weiter).
      **Echte Fehler dabei:**
      1. **Drops müssen abgeholt werden.** `/mine` baut auch auf Distanz ab (Server: air), aber der Bot
         läuft nicht über die Zelle → das Item bleibt liegen und despawnt (5 min). Die ersten beiden
         Erze bei `663/57…56/-475` gaben so nur 1 statt 2 `raw_iron`; erst nach `…/clear_cell` +
         hinstellen kamen die 3 zusammen. Regel: **nach jedem Erz sofort auf die Erz-Zelle laufen.**
      2. **`count_item` las den falschen count** — im NBT steht `count:` **vor** `id:`; der Parser
         meldete 3 `raw_iron` als 1 (07:55). Fix in `scripts/iron_hunt.py` (Regex pro NBT-Eintrag).
      3. Der 1×1-Schacht von 07:1x bleibt verboten: 2–3 hohe Stufen mit festem Boden, sonst fällt
         der Bot in sein eigenes Loch („no path").
      Wasser-Grenze: bei `x662 / z-492…-493` steht Wasser an der Tunnelwand (Guard hat gestoppt),
      das Erz `663/56/-492` blieb deshalb stehen — nicht verschüttet, nur noch nicht geholt.
- [x] Ofen craften, Eisen schmelzen → 3 Eisenbarren
      **08:29 FERTIG, per RCON belegt:** Ofen aus 8 Cobblestone am Tisch (`673/62/−488`) gecraftet
      (Mod-Rezept `minecraft:furnace` ergänzt, Jar 08:25, Restart), platziert bei `675/63/−491`
      im Haus — RCON `execute if block 675 63 -491 minecraft:furnace` → „Test passed".
      **Neue Mod-Fähigkeit `/smelt?x=&y=&z=&count=`** (+ `/smelt/status`): öffnet den Ofen per
      `useItemOn`, legt 1 Kohle in Slot 1 und n raw_iron in Slot 0 über echte Container-Klicks,
      wartet die Brennticks ab und holt das Ergebnis per QUICK_MOVE (Shift-Klick) ab.
      Ablauf im Lauf: `phase 2 → 0/3, 1/3, 2/3` → `detail: „3 iron_ingot im Inventar"`.
      RCON-Gegenprobe: `minecraft:iron_ingot: 3` in Slot 0; `raw_iron` und `coal` verbraucht
      (Kohle war der Brennstoff). Serverchat „Ofen steht im Haus … drei Eisenbarren …".
      **Desync dabei:** direkt nach dem Furnace-Craft meldete `/hotbar` `moved:true` (Client: Ofen
      in Hotbar 0), der Server hatte ihn aber noch in Slot 32 — Folge: Platzieren hätte das falsche
      Item genommen. Wie dokumentiert half der **Dienst-Restart** (voller Inventar-Sync); danach war
      `SelectedItem` = `minecraft:furnace` und `/place` setzte den Ofen. Regel bleibt: nach Craft +
      Hotbar-Swap `SelectedItem` per RCON prüfen, bei Abweichung Restart.
      Nebenbefund: der Bot stand nach dem Eisen-Lauf im Tunnel (`665/57/−490`) und fand keinen Pfad
      zur Oberfläche („no path to 674/63/−488") — Ausstieg fehlt weiterhin, `tp` (Infrastruktur)
      half. Der Tunnel braucht eine Treppe nach oben (offener Punkt, nicht in diesem Lauf).
- [x] Kies abbauen bis Feuerstein (Flint), `flint_and_steel` craften (1 Eisen + 1 Flint)
      **11.12. 14:23 FERTIG, per RCON belegt:** Eisen für den letzten Barren aus der Ader
      `697/56–57/-433` geholt — neuer Treppen-/Tunnelweg von der Ostflanke
      (Sumpf, trockene Mud-Spalten `x699…701 / z−435…−436`, kein Wasser in den Stufen):
      Stufen `700/62/-436 → 701/61/-436 → 700/60/-435 → 701/59/-435 → 700/58/-435 → 701/57/-435`,
      Tunnel y57 `700 → 699 → 698/-435 → 698/-434 → 698/-433`. Werkzeug `scripts/deep_ore_tunnel.py`
      (Wrapper: setzt RCON auf den lokalen Tunnel um, F-025). Belege: beide Erz-Zellen per
      `execute if block … minecraft:air` → *Test passed*; Inventar `raw_iron: 0 → 1`;
      `/smelt … item=minecraft:raw_iron&fuel=minecraft:mangrove_roots` →
      `{"ok":true,…,"result":"minecraft:iron_ingot"}`, danach `1 iron_ingot`, `mangrove_roots` 3 → 2;
      `/craft?item=minecraft:flint_and_steel` → `{"ok":true,"placed":2}`, Status
      `{"made":1,…"detail":"1x minecraft:flint_and_steel"}`, RCON-Inventar
      `{count: 1, id: "minecraft:flint_and_steel"}` (Flint 2 → 1, Eisenbarren weg).
      **Zwei echte Fehler dabei:** (a) Vanilla-Rezept ist *shaped* (`["I ", " F"]`) — der Mod legte
      Flint in Grid-Slot 1 → `kein Ergebnis` ohne Fehlermeldung (F-032, gefixt). (b) Der Bot kam
      aus dem eigenen Tunnel nicht heraus: `/goto` meldete `arrived` für jede Stufe, die Position
      blieb aber `y=57` (F-004, Beweis dort); Ausstieg nur per Admin-`tp` (Infrastruktur).
      **Ehrlich:** von den zwei Erz-Blöcken kam nur **1** `raw_iron` ins Inventar (zweiter Drop weg);
      für das Feuerzeug reichte es genau.
      **Flint steht (10:30, RCON):** Inventar `minecraft:flint: 1` (+ 2 `gravel`) nach **4 geminten
      Kies** (Rate 1/4, theoretisch 1/10). Fläche: Oberflächen-Kies unter dem Teich-Nordrand,
      `677/62/-464` und `674/62/-464` per Mod-`/mine` abgebaut, Bot lief jeweils auf die Zelle
      (Drops sonst weg). Werkzeug `scripts/flint_hunt.py` (neu) — der erste Ansatz scheiterte, weil
      `/scan` die **unterirdischen** Kies-Ansammlungen bei y55 (aus dem alten Eisentunnel) zuerst
      lieferte: 11× `no path`/`stuck`. Filter `y ≥ Oberfläche` fehlt noch.
      **Ehrlich:** die zwei Zellen sind jetzt **Wasser** (RCON `/block` → `minecraft:water`) — der
      Kies war die Uferböschung des Teichs, beim Abbau lief Wasser nach. Kein Schaden (Bot lief
      rechtzeitig raus, Leben 20), aber Kies am Teichrand ist die falsche Stelle; sicherer ist die
      Reihe `z−465` mit Erde dahinter.
      **Rezept ist drin (10:46, Jar deployt + Restart):** `minecraft:flint_and_steel` in der
      Mod-Rezept-Tabelle (Slot 0 `iron_ingot`, Slot 1 `flint`, 2×2 — kein Tisch nötig).
      Beleg ohne Material: `/craft?item=minecraft:flint_and_steel` → `{"ok":false,
      "detail":"fehlt: iron_ingot"}` (Flint = 1 im Inventar, also fehlt nur das Eisen).
      **Rest des Punkts offen:** 1 **Eisenbarren** fehlt (Eimer hat die 3 verbraucht). Erz:
      `697/57/-433` + `697/56/-433` (einzige `iron_ore` im 40er-Radius). Brennstoff: Kohle liegt
      direkt unter der Kiesfläche (`676…679/57/-462…-465`, 11 `coal_ore` per RCON bestätigt) —
      `/smelt` akzeptiert aber **nur Kohle** als Slot-1-Brennstoff.
      **Eisenader liegt unter einem Wasser-Pocket (10:55 gemessen, RCON):** in der Säule
      `697/-433` stehen Wasserzellen bei **y60…62** (dazu Andesit/Dirt), das Erz sitzt erst bei
      y55…57 — echte Tiefe unklar, weil die Zeichenspalte der Probe durch 2-stellige Blöcke
      verrutscht (Schätzung: Erz y55/56 statt y57/56). Ein Stufen-Abstieg von oben läuft in das
      Wasser und wurde beim 2. Abstieg abgebrochen (`697/61/-433` = Wasser). Der 1. Anlauf
      scheiterte schon am Anmarsch: `walk` blieb bei `696/65/-435` hängen („stuck … no progress"),
      0 Zellen gehauen.
      **Nächster Versuch:** seitlich (von x699/700 oder z-436) unter dem Pocket durch, **oder**
      Kohle/Kies zuerst und den Eisenbarren aus einem anderen Erz — Erz dort nur mit
      Wasser-Check je Zelle (`scripts/deep_ore.py` bricht bei Fluid selbst ab).
- [ ] Eimer craften (3 Eisen), Lava schöpfen, Wasser daneben gießen → Obsidian
      **19:38 — Gieß-Mechanik bewiesen, aber der Eimer-Pfad im Mod ist es nicht (F-045/F-046/F-047):**
      Wasser auf `650/28/-493` hat wirklich `minecraft:obsidian` erzeugt (RCON *Test passed*), doch
      `/bucket/empty` nimmt nur `water_bucket` (Lava nicht ausgießbar) und setzt die Quelle in die
      **Nachbarzelle**. Vor dem nächsten Guss F-045/F-046 fixen; der y28-Pool hat keine Quelle mehr
      (F-043-Stand 19:35), also Rahmen am tiefen See (F-044) gießen. Leerer Eimer liegt im Inventar.
      **18:20 Lava gefunden (statt „kein Lava", siehe F-042):** Quelle `650/28/-493`, RCON
      `execute if block 650 28 -493 minecraft:lava[level=0]` → *Test passed*; 88 Lavazellen im
      Radius 48 / y −40…40. Darüber (`650/29`) Stein, bei `649` offene Oberfläche (y29+y30 Luft).
      Profil `z=-493`, y27…33: x690…660 durchgehend Stein → Stollen auf y30 von x≈690 bis x651 ist
      reines Naturstein-Graben. Plan: Treppe (2 hoch je Stufe) → Stollen y30 → Lava freilegen →
      `/bucket/fill` → Wasser auf die Oberfläche → Obsidian zählen (10) → Rahmen + Feuerzeug.
      **Eimer steht (08:32, RCON):** Rezept `minecraft:bucket` (Slots 0/2/4, 3 `iron_ingot`) in die
      Rezept-Tabelle ergänzt (Jar 08:30), am Tisch `673/62/−488` gecraftet; RCON-Inventar
      `minecraft:bucket: 1` in Slot 0, die 3 Barren sind verbraucht.
      **Aber Wasser-Schöpfen geht mit `/use` nicht:** 8 Versuche (beide Quelle-Blöcke
      `672/62/−492` und `−493`, beide per RCON `water[level=0]` bestätigt; Abstand 1,9–3,8 Blöcke,
      Sneak per `/stop` gelöst, nach Dienst-Restart voller Inventar-Sync) — der Eimer bleibt leer
      (RCON `SelectedItem` = `minecraft:bucket`, Inventar unverändert). Diagnose offen: `/use`
      übergibt einen konstruierten `BlockHitResult` (Center + `Direction.UP`); der Client sagt die
      Benutzung des `BucketItem` damit offenbar nicht vorher und der Server füllt nicht. Nächster
      Ansatz: im Mod einen echten Spieler-Raycast (`player.pick(reach, 1.0, false)`) verwenden oder
      einen dedizierten `/bucket/fill`-Pfad (Wasserzelle → Ziel-Block-Lookup) — dann Eimer füllen,
      Beet-Mitte `677/63/−482` ausheben und dort ausgießen.
      (alternativ: 10 Obsidian mit Diamant-Pickaxe — nur wenn Diamanten gefunden)
      **18:57 — Zubringer-Treppe FERTIG (37/37) und Decke offen, aber der Pool hat nur 1 Lavaquelle:**
      `scripts/lava_stairs.py` hat die letzten 18 Zellen in 106 s gegraben, `done=37/37`; RCON `air` für
      `686/66`, `676/56`, `669/49`, `660/40`, `655/35`, `652/32`, `651/31`, `650/30` (je z=−493) → *Test passed*,
      Endkammer-Fußzelle ist damit erreicht. Deckenblock `650/29/-493` per `/mine` entfernt (Bot blieb auf
      `651/31` stehen, health 20), RCON `650/29` → air, `650/28` → `lava[level=0]` *Test passed*,
      Auflage `650/27` = Stein.
      **Ehrlich: der Guss-Plan aus F-043 trägt so nicht.** Im y28-Fenster x645…653 / z−498…−488 gibt es
      **genau 1 Quelle** (`650/-493`), 8 Zellen sind fließend — fließende Lava + Wasser ergibt Bruchstein,
      nicht Obsidian. 10 Obsidian brauchen 10 Quellen. Quellen-Vorrat in Reichweite: y−40…10 →
      `count: 104` (erster `657/-8/-468`), y10…27 → `count: 0`. Also: neue Treppe zum tiefen Lavasee (F-044).
      **Werkzeug wieder da:** Holzspitzhacke war zerbrochen (F-043-Befund) — neu gecraftet am Tisch im Tunnel
      (`668/48/-492`, 1 `jungle_log` → 4 Planks + 6 Sticks → `wooden_pickaxe`), RCON `SelectedItem` =
      `wooden_pickaxe` (damage 55). Die 18 Stufen liefen damit in 106 s statt handgraben ~7 s/Block.
- [ ] Rahmen 4×5 aus Obsidian bauen, mit Feuerzeug anzünden
- Beweis: `execute if block <rahmen> minecraft:obsidian`; `execute if block <portal> minecraft:nether_portal`

## Regeln für die Nacht
- **Neustart/Wartung nur über `scripts/safe_restart.sh --reason "…"`** (Gate: `path=0` **und**
  `detail=idle`; schreibt Position vorher/nachher nach `state/restart.jsonl`). Direktes
  `systemctl restart` im laufenden Task wirkt wie ein Teleport (F-016) und zählt in F-017.
- Kein `/give`, `/setblock`, `/fill` für Agent-Aufgaben. Admin erlaubt: `tp`, `setworldspawn`,
  `difficulty peaceful`, `time set day` (nur Infrastruktur, nicht Material).
- Kein Pixel-/GUI-Klicken: nur Mod-API (`/job`, `/craft`, `/place`, `/use`, `/hold`, `/move`, `/goto`, `/fight`).
- Bei Sturz/Death: Inventar prüfen, ggf. Werkzeug neu bauen — nicht schönreden.
- Jede Nachtstunde: Zwischenstand committen und hier abhaken.
