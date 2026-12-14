# NEXT-TASK — Stand 14.12.2026 17:05 (Planer/Prüfer, RCON `100.72.111.97:25575`)

Quelle aller Zahlen: RCON `execute if block …`, `data get entity SuperAnii Inventory`, `/state` (17:02–17:05).
Nichts hier ist als erledigt zu lesen, was nicht als „Test passed" belegt ist.

## 1) Nächste Aufgabe: Beet `x675…679 / z−481…−477 / y63` reparieren (F-175, P1)

**Vorbedingung (Admin-Infrastruktur, erlaubt):** Bot steht auf dem Hausdach
(`pos [679.51, 68.00, -487.85]`, darunter `679/67/-488` = `jungle_planks`).
`curl -s localhost:18799/stop` → RCON `tp SuperAnii 679.5 64 -486.5` → nochmal `/stop` → `/state` muss `y≈64` zeigen.
(Der Spawn `679/63/-486` ist frei: `grass_block`, y64/y65 `air`.)

**Ist-Zustand Beet (25 Zellen y63):** 16 `water` (Quelle `677/63/-479` `water[level=0]`), 7 `grass_block`
(`676/−479, 678/−481, 678/−478, 679/−481, 679/−480, 679/−479, 676/−477`), 1 `crafting_table` (`675/63/−478`),
1 `air` (`675/63/−477`), **0 `farmland`, 0 `wheat`** auf y64.

**Schritte (nur Mod-API, jeder Schritt mit RCON-Beweis):**
1. **Hacke craften (Tisch steht im Beet):** 2× `/craft?item=minecraft:jungle_planks&count=1` (2 `jungle_log` → 8 Planks),
   dann `/use` auf `675/63/−478` (warten bis `screen == "CraftingScreen"`), `/craft?item=minecraft:wooden_hoe&count=1`
   (2 Planks + 2 Sticks; 20 Sticks vorhanden).
   Beweis: `data get entity SuperAnii Inventory` → `wooden_hoe` ≥ 1.
2. **Tisch aus dem Beet holen:** `/mine` auf `675/63/−478`, warten bis RCON `execute if block 675 63 -478 minecraft:air`
   → *Test passed*; Zelle danach mit `/place?x=675&y=63&z=-478&item=minecraft:dirt` füllen.
3. **Wasserquelle schließen:** `/hotbar?item=minecraft:dirt` + `/place?x=677&y=63&z=-479&item=minecraft:dirt`.
   Beweis: `execute if block 677 63 -479 minecraft:dirt` → *Test passed*; `execute if block 677 63 -479 minecraft:water`
   → *Test failed*. ~30 s warten, bis alle Fließzellen Luft sind (Stichprobe `execute if block 675 63 -481 minecraft:air` → *passed*).
4. **Leere Zellen füllen:** die 15 abgeflossenen Zellen mit `dirt` auffüllen (`/hotbar` + `/place …&item=minecraft:dirt`;
   36 dirt im Inventar). Zellen außer den 7 `grass_block` und `675/63/−478`.
5. **Eggen:** `python3 scripts/farm.py --x 675 679 --z -481 -477 --y 63` → erwartet `FARMLAND 25/25`.
6. **Pflanzen:** `python3 scripts/plant_wheat.py --x 675 679 --z -481 -477 --y 63` (58 `wheat_seeds` vorhanden).

**Erfolgsbeweis (RCON, alle Zellen):**
`python3 scripts/field_map.py --x 675 679 --z -481 -477 --y 63` → 25× `farmland`; und je Zelle
`execute if block <x> 64 <z> minecraft:wheat` → 24–25× *Test passed* (mindestens 24 Weizen; die Quelle ist ohne Eimer
trockengelegt, Hydrierung kommt erst mit Eimer wieder — nicht dafür extra Wasser einsetzen).

## 2) Zwei Folgeaufgaben

**A) Haustür schließen (F-174), erst nach dem Beet:** Bot auf `676/64/-487` stellen, `/use?x=677&y=64&z=-488`.
Beweis: `execute if block 677 64 -488 minecraft:jungle_door[facing=north,open=false]` → *Test passed*
(heute steht die Tür `open=true`).

**B) Portal-Material E1 (F-176), erst nach Tür + Beet:**
1. `641/-54/-493` freimachen (`cobblestone`, `/mine`, Beweis `execute if block 641 -54 -493 minecraft:air` → *Test passed*)
   → `pour_test.py --dry-run` muss **6/6** melden.
2. 4 `iron_ingot` besorgen (0 im Inventar; Erz-Cluster `656/-59/-512`, `657/-60/-512`, `656/-59/-513`, Decken-Check F-165)
   → `/smelt` am Ofen `679/64/-492` → `/craft bucket` + `/craft flint_and_steel` (`flint: 1` ist da).
   Beweis: RCON `data get entity SuperAnii Inventory` → `bucket` 1, `flint_and_steel` 1.
3. 13 Obsidian-Güsse nach `pour_test.py`-Plan (Testzelle `640/-54/-493`, Füllquelle `641/-56/-493`, Stand `642/-54/-492`),
   nach jedem Guss `/stop` + RCON (`execute if block <x> -54 <z> minecraft:obsidian`), dann anzünden
   (`execute if block … minecraft:nether_portal` → *Test passed*).

## 3) Was ausdrücklich NICHT zu tun ist

- **Kein Portal-Guss und kein Anzünden vor Tür + Beet** (Reihenfolge Tür → Beet → Portal; E1 hängt an 4 Eisen).
- **Kein Obsidian-Guss ohne `bucket` + `flint_and_steel`** — beides 0 im Inventar; Eisen 0.
- **Kein Wasser-Depot im Aufstellraum, kein Guss von der Kante über Lava** (F-151/F-152/F-158); Wasser nur mit
  Eimer und Quelle sofort wieder aufnehmen.
- **Kein Wasser mehr ins Beet leiten/fluten**; keine zweite Quelle anlegen (F-175).
- Kein `/give`, `/setblock`, `/fill`, kein Kreativmodus. `tp` nur als Infrastruktur (Rettung/Standzelle, hier Dach).
- Kein `/place`/`/job`, solange ein Job läuft (erst `/stop`), nach jedem `/place`/`bucket` `/state` prüfen (F-150/F-172).
- Keine Tool-/Bench-Umbauten in derselben Sitzung (F-177); die 8 `jungle_log` nur für die Hacke/Planks verbrauchen.

## 4) Material-Engpass (Inventar 14.12. 17:05, `/inventory` + RCON bestätigt)

| Engpass | Ist | Fehlt für |
|---|---|---|
| Eisen (`iron_ingot`, `raw_iron`) | **0** | `bucket` (3) + `flint_and_steel` (1) = **4 Eisen** für E1 |
| `bucket` / `flint_and_steel` | **0 / 0** | erster Guss (`flint: 1` vorhanden, `gravel: 9`) |
| Obsidian / `nether_portal` | **0 / 0** (Rahmen 1/14: `640/-54/-493`; 2 Altlasten `642/-56/-492`, `643/-56/-491`) | 13 Rahmenzellen + Zünden |
| `coal` | **0** | Fackeln (Bench „2 Fackeln") |
| `wooden_hoe` / `wooden_axe` / Hacke | **0** | Beet eggen (Holz + 2 Planks-1 Klick machbar: 8 `jungle_log` da) |
| Werkzeug-Hübe | `stone_pickaxe` 1 (Schaden 90 → 41 Hübe), `wooden_pickaxe` 1 (Schaden 33 → 26 Hübe) | Graben nur mit Reserve |
| Bestand | `dirt` 36, `sand` 23, `gravel` 9, `cobblestone` 1, `oak_planks` 1, `stick` 20, `jungle_log` 8, `crafting_table` 1, `wheat_seeds` 58, `wheat` 2, `cocoa_beans` 6, `firefly_bush` 1 | — |
| Beet-Ertrag | **0 Weizen auf dem Beet** | Nahrung/Brot-Kette (Bench „2 Brot") |
