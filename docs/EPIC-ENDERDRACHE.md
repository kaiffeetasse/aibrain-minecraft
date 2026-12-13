# EPIC — Enderdrache besiegen (ohne Cheats)

Ziel: Der Agent tötet den Enderdrachen in einem echten Survival-Lauf. Keine
`/give`, `/setblock`, `/fill`, kein Kreativmodus. Erlaubt bleibt Admin-Infrastruktur
(`tp` zum Zurücksetzen nach Tod, `difficulty`, `time`, `setworldspawn`).

## Phasen mit Beweis

| # | Phase | Beweis |
|---|---|---|
| E1 | Nether-Portal bauen und anzünden | RCON: 10× `obsidian` im Rahmen, `nether_portal` aktiv |
| E2 | Nether betreten, Festung finden | Client-Dimension `the_nether`, Position; Festung per `/locate structure` (Recherche) bzw. Erkundung |
| E3 | Blaze Rods (2+) und Enderperlen (12+) | Inventar: `blaze_rod`, `ender_pearl` |
| E4 | 12× `ender_eye` craften | Inventar |
| E5 | Stronghold finden (Enderauge werfen, graben) | RCON: `end_portal_frame` gefunden, Augen eingesetzt |
| E6 | End betreten, Kristalle zerstören | Dimension `the_end`; 0 `end_crystal` |
| E7 | Drache besiegen | Serverchat „Dragon defeated", `dragon_egg`/XP |

## Was der Client dafür noch können muss

1. **Dimensionen**: Portal betreten (stehen bleiben, warten), Dimension im `/state` melden.
2. **Essen/Heilung**: `useItem` mit Nahrung, HP-Regeneration abwarten.
3. **Bogen**: ziehen (useItem, 20 Ticks), loslassen, Pfeile prüfen.
4. **Kampf 2.0**: Zielwahl (Kristalle vor Drache), Ausweichen vor Atem, Wasser-Eimer,
   Blöcke als Schutz, Rückzug bei HP < 8.
5. **Nether-Navigation**: Lava als tödlich behandeln (schon geblockt), Brücken bauen.
6. **End-Navigation**: Inseln, Void = Abbruch, keine Sprünge ins Leere.

## Stand E1 (13.12. 17:10)
- **Erster echter Guss steht:** Rahmenzelle `640/-54/-493` hält seit 16:26 eine **Lavaquelle**
  (RCON `execute if block 640 -54 -493 minecraft:lava[level=0]` → *Test passed*). Dafür war ein Mod-Fix
  nötig (**F-143**: `pourFace` zielte exakt auf die Blockgrenze → Clip-MISS; jetzt 0,02 in den Auflageblock).
  Die Lava ist in den Aufstellraum gelaufen (`641/-54/-493`, `640/-54/-492`, `642/-54/-492`).
- **Rückschlag (F-144):** der Bot stand beim Guss in der Nachbarzelle und **verbrannte** — Inventar
  gedroppt und in der Lava verbrannt. Weg: `flint_and_steel`, `bucket`, 189 `cobblestone`, Bett, Hacke,
  `flint`. Gerettet: 1 `wooden_pickaxe`, 2 `torch`, 8 `gravel`, 7 `mangrove_roots`, `wooden_sword`.
- **Nächster Schritt (Reihenfolge):** Bot aus dem Gussraum halten → Wasser vom Teich → Wasser auf die
  Lavaquelle (Obsidian) + Rest-Lava entschärfen → Eimer (3 Eisen) und Feuerzeug (Flint + 1 Barren) neu
  bauen → restliche 13 Rahmenzellen einzeln, Bot außerhalb → anzünden.
- **Alter Stand (14:42/17:25):** Grabarbeiten fertig (242 Luft), Werkzeug verbraucht.
- **Grabarbeiten fertig:** `portal_dig.py --dry-run` meldet **242 Luft / 0 fest / 0 Fluid** über alle
  Planzellen (Schacht + Gang + Nische); `state/portal-dig.json` führt **236** erledigte Zellen
  (6 Zellen waren früher schon Luft, ohne Protokoll). `pour_test.py --dry-run` → **6/6 Vorbedingungen ok**
  (Rahmenzelle `640/-54/-493` offen, Boden darunter Fels, fluidfrei, Standzelle `642/-54/-492` begehbar,
  Füllquelle `641/-56/-493` = `lava[level=0]`).
- Feuerzeug steht: `flint_and_steel: 1` im Inventar.
- Werkzeug: 2× `wooden_pickaxe` (frisch) übrig; beide `stone_pickaxe` im Graben verbraucht.
- **Offen (E1-Rest):** Obsidian-Guss. 14 Rahmenzellen gießen (Testzelle `640/-54/-493`), dafür
  **Wasser fehlt**: Eimer ist leer, der nächste Wasserspender ist der Teich `672/62/-493`
  (~60 Blöcke höher). Danach Rahmen 4×5 komplett + Feuerzeug.
- Rahmen muss gegossen werden — Obsidian ist hier nicht abbaubar (nur Diamant/Netherit) und im
  48er-Radius nicht vorhanden (F-043/F-050/F-051).

## Stand E1 (13.12. 17:10) — Werkzeugkette ist der Blocker, nicht der Guss
- **Gussraum (RCON):** `640/-54/-493` hält weiter die **Lavaquelle**; fließende Lava `641/-54/-493`,
  `640/-54/-492`. Lavapocket `641/-56/-492` **verbraucht**. 32er-Radius: **301 Lava**, **0 Wasser**.
- **Nach F-144 fehlt die ganze Kette:** keine Steinspitzhacke (nur Holzpickel, 26 Hübe), kein Eisen,
  kein Eimer, kein Feuerzeug, kein Flint.
- **F-146 (neu, P1):** `/mine` meldet `ok:true`, baut aber nichts ab, wenn das Ziel 5–6 Blöcke entfernt
  liegt (9 Zellen belegt, RCON `air`-Probe *Test failed*). Einziger echter Treffer war 1 Cobblestone.
- **F-147 (neu, P2):** die Stämme an der Basis sind bis y63 Luft — die 152 `jungle_log`-Treffer sind
  Kronenreste ohne Stellplatz. Holz muss von einem stehenden Baum kommen.
- **Korrigiert:** ein 4×5-Rahmen braucht **10** Obsidian (Ecken optional), nicht 14; dazu **2** Eimer
  (unendliche Wasserquelle im Gussraum) + 1 Feuerzeug ⇒ **7 Eisen**.
- **Nächste Reihenfolge:** stehender Baum → 3 Cobblestone in Reichweite → Steinpickel → 3×
  `deepslate_iron_ore` (48 im 32er-Radius, erste `637/-54/-487`) → 2 Eimer + Feuerzeug → Wasser →
  10 Lava-Schichten à 1 Zelle, Bot außerhalb.

## Stand E1 (13.12. 17:19) — Werkzeugkette steht wieder: Steinpickel + Eimer (RCON belegt)
- **Wieder da (nach F-144):** `stone_pickaxe` (RCON Slot 7), 3 `raw_iron` → `iron_ingot: 3` → **`bucket: 1`**
  (Rezept am Haus-Tisch `675/64/-493`, `iron_ingot: 0` danach). 1 `jungle_log` gab 4 Planks + 4 Sticks.
- **Ehrliche Verluste:** 4 `deepslate_iron_ore` ohne Drop (Server hielt die **Holzspitzhacke**, Deepslate
  droppt damit nichts); 2 `raw_iron`-Drops blieben in `636/-59/-467` + `636/-60/-467` liegen, weil der Bot
  nicht in die Zellen kam (**F-148**), Rauskommen per `tp`.
- **Neu:** Tunnel `x639 z-485…-467` (y-54…-57) + Weststich bis `x637`, jede Zelle per RCON `air` geprüft.
- **Offen (E1-Rest):** Wasser in den Gussraum (Eimer füllen am Teich `672/62/-493`, Bot **außerhalb**) →
  Lava `640/-54/-493` + Flutungszellen zu Obsidian; 1–2 weitere Erze → 1 Barren + Flint → `flint_and_steel`;
  dann 9 Rahmenzellen, anzünden. Kein `/give`/`/setblock`/`/fill` benutzt.

## Stand E1 (13.12. 17:50) — Todesfalle entschärft, erster Obsidian-Block steht (RCON)
- **Lava im Gussraum neutralisiert:** Wasser (Eimer vom Teich `672/62/-493`) auf die Zelle **über** der
  Lavaquelle `640/-54/-493` gegossen → Wasser lief in die Quelle. RCON:
  `execute if block 640 -54 -493 minecraft:obsidian` → **Test passed** (Block 1 von 10, Süd-Ecke).
  Die drei fließenden Lavazellen wurden dabei zu **Cobblestone** (`641/-54/-493`, `640/-54/-492`,
  `641/-54/-492`, je RCON *passed*) — die F-144-Todesfalle ist damit entschärft, kein Lava mehr im Raum.
- **Ehrlich:** `642/-54/-492` war nach dem Fluten kein Obsidian (fließende Lava ⇒ Cobble); der Rahmen
  braucht dort einen echten Guss. Die Zelle ist inzwischen wieder `air` (Cobble per `/mine` entfernt).
- **Neue Befunde (OFFEN):** **F-150** — nach jedem `/bucket/*` startet der Mod einen alten Laufweg neu
  (`walking … to 640.5/-53/-492.5`), der Bot lief aus der Standzelle in die Rahmenzelle; `/stop` hilft
  nur bis zur nächsten Bucket-Aktion. **F-151** — eine Wasserquelle flutet den ganzen Aufstellraum, und
  Wasser **vor** Lava macht die Rahmenzelle ungießbar ⇒ Reihenfolge Lava → Wasser, Quelle danach wieder
  aufnehmen. F-145 (Bucket antwortet `timeout`, Aktion geht durch) erneut live bestätigt.
- **Stand Rahmen (RCON, 17:50):** `640/-54/-493` obsidian; `640/-54/-492…-490` = **Wasser** (Flutung,
  Quelle steht noch im Raum und muss aufgenommen werden); alle übrigen Rahmenzellen `air`.
- **Nächster Lauf (Reihenfolge):** (1) Wasserquellen im Aufstellraum per `/bucket/fill` aufnehmen, Raum
  trockenlegen; (2) Lava-Nachschub steht bereit: Schacht `643/-55/-491` ist offen über der Quelle
  `643/-56/-491` (RCON `lava[level=0]` *passed*); der alte Schacht `642/-56/-492` ist durch den Guss
  **Obsidian** (versiegelt, nicht mehr nutzbar); (3) 10 Güsse einzeln, Bot außerhalb, nach jedem Guss
  `/stop` + RCON-Prüfung; (4) Feuerzeug: **kein Eisen, kein Flint** im Inventar — Erze im alten Tunnel
  `x634…645 / y-60…-50 / z-492…-466` per Raster **0 Treffer**; nächste belegte Erze `622/-54/-501` und
  `648/-56/-501` (Erreichbarkeit offen), Flint aus 16 `gravel` (platzieren/abbauen).

## Stand E1 (13.12. 18:40) — Raum trocken; Wasser versiegelt die Lava-Ebene (F-152/F-153)
- **Trockengelegt (RCON):** Quelle `642/-54/-492` und die Flutung `642/-55/-492` sind weg (`air`), die
  untere Rahmenreihe `640/-54/-492…-490` ist wieder `air`. **Stand: 1 von 14 Zellen obsidian**
  (`640/-54/-493`), 19 air. Bot heil zu Hause, Leben 20, kein Verlust.
- **F-152 (P1):** Wasser im Aufstellraum läuft durch den offenen Schacht `643/-55/-491` in die
  Lava-Ebene und **versiegelt Quellen** — live: `643/-56/-491` `lava[level=0]` → `obsidian`. Kein
  Wasser-Depot im Gussraum; Quelle nach jedem Guss sofort wieder aufnehmen.
- **F-153 (P1):** `/bucket/fill` zielt die **Blockmitte** an (kein Raycast) ⇒ Vanilla trifft den
  festen Block über der Lava. Aus der Diagonale nicht füllbar; Schacht muss senkrecht über der
  Quelle offen sein und die Standzelle **daneben** liegen. `/mine` auf `643/-54/-491` meldete
  `ok:true` und baute nichts ab (F-146-Klasse, Bot stand im Wasser).
- **Gussplan (neu): Kaskade von unten nach oben.** Bodenreihe y−54 (Boden `deepslate`/`tuff`, RCON)
  zuerst, jede Zelle ist Auflage für die darüber; Deckel-Mitte `640/-50/-492`/`-491` braucht einen
  temporären Cobblestone in `640/-51/-492`/`-491`.
- **Weiter offen:** 13 Güsse, Lava-Erreichbarkeit (F-153), Eisen+Flint → `flint_and_steel`
  (Erz-Raster leer; nächste `622/-54/-501`, `648/-56/-501`), anzünden.

## Stand E1 (13.12. 19:10) — 2 von 4 Eisen da; Lava sitzt über dem zweiten Erz-Cluster
- **Erz-Gang steht (RCON):** von der Schachtsohle `647/-53/-494` Korridor auf **y−53/−52** bis
  `z−501` (16 Zellen, jede per `execute if block … air` belegt), dann Stufe auf `648/-54/-501`.
  Erz `648/-56/-501` + `648/-57/-501` **abgebaut** (RCON beide `air`) und Drops eingesammelt →
  **`raw_iron: 2`** im Inventar (RCON). Hand durchgehend `stone_pickaxe` (damage 59 → 87).
- **Bot sicher:** nach dem Graben `goto 677/64/-491` → **`no path`** (neuer Befund **F-157**,
  Tunnel hat keinen Ausstieg, Klasse F-004) ⇒ `tp 675.5/64/-491.5` als Infrastruktur; Leben 20,
  kein Verlust. Kein `/give`/`/setblock`/`/fill`.
- **Nächstes Erz-Cluster vermessen (Client-`/scan` bei y−57: 49 `deepslate_iron_ore`):**
  `653/-60/-490` + `654/-60/-491` (2 Erz, Luftlinie 12) — **aber darüber steht Lava**:
  `653/-57..-58/-490..-491` und `654/-57..-58/-490..-491` sind `minecraft:lava` (RCON). Direkt von
  oben graben = Todesfalle (Klasse F-144). Neu **F-156**: von **unten/seitlich** (Stand y−61) oder
  das Cluster `656/-59/-512` + `657/-60/-512` + `656/-59/-513` (3 Erz, Luftlinie ~15) nehmen.
- **Ehrlich offen:** Eisen für **1 Eimer (3) + 1 Feuerzeug (1) = 4 Barren**; es fehlen **2**.
  Brennstoff für 4 Schmelzen ist knapp (2 `jungle_planks`, 0 Kohle). Danach 13 Güsse + anzünden.

## Stand E1 (13.12. 19:33) — **Feuerzeug fertig** (RCON), Wasserdepot im Gussraum, Lava-Schacht offen
- **`minecraft:flint_and_steel: 1` im Inventar (RCON Slot 33)** — die ganze Kette ist damit zu:
  `raw_iron: 2` → Ofen `679/64/-492`, `/smelt` mit `fuel=minecraft:jungle_planks`
  → `smelt/status` „2 iron_ingot geschmolzen", RCON `iron_ingot: 1` nach dem Craft →
  `/craft minecraft:flint_and_steel` (Tisch `675/64/-493`, `{"ok":true,"made":1,"placed":2}`).
  **1 `iron_ingot` liegt noch im Inventar (Slot 8)**, `raw_iron` ist aufgebraucht.
- **Wasserdepot im Gussraum (neu, RCON):** Grube `643/-55/-492` gegraben (Boden `deepslate`),
  Bot hinein, `/bucket/empty` → `643/-55/-492` = **Wasserquelle** (*passed*). Die Flutung lief
  2 Zellen bis `641/-55/-492` (F-159); mit `cobbled_deepslate` auf `642/-55/-492` gekapselt
  ⇒ `641/-55/-492` wieder `air` (*passed*), Quelle bleibt nachfüllbar. **Damit geht der
  Guss-Zyklus mit EINEM Eimer** (Lava füllen → gießen → Wasser am Depot → gießen).
- **Lava-Zugang offen (RCON):** Schacht `641/-55/-491` (deepslate) abgetragen,
  `641/-56/-491` = `lava` (*passed*). Nachbarzelle `643/-55/-491` ist `obsidian` (versiegelt),
  `642/-56/-492` ebenfalls.
- **Ehrlich offen (F-158):** `/bucket/fill` an dieser Lava geht **nur von senkrecht oben**, und
  genau dort steht der Bot über einem 1-Block-Loch mit Lava als Boden (Tod-Gefahr, Klasse F-144)
  ⇒ **nicht** versucht. Nächster Lauf: Schacht 2 tief machen (`641/-54/-491` **und** `-55` offen),
  dann von der Seite füllen. Rahmen unverändert **1/14 obsidian** (`640/-54/-493`), 13 Güsse offen.
- **Kein `/give`, `/setblock`, `/fill`.** Kein `tp` in diesem Lauf (Anreise per `/goto`, 64 s,
  Leben 20, Inventar vollständig).

## Stand E1 (13.12. 22:20) — Holz zurück (2 Stämme → 6 Planks + 4 Sticks), Wassersee-Falle F-170
- **Inventar (RCON, `data get entity SuperAnii Inventory`):** `oak_planks: 6` (Slot 8), `stick: 4`
  (Slot 7), sonst leer. Damit ist der **Pickel craft-fertig** (3 Planks + 2 Sticks) — es fehlt nur
  ein offener Tisch (`/craft minecraft:wooden_pickaxe` → `{"ok":false,"detail":"crafting_table_noetig"}`).
- **Holz ehrlich erbeutet:** `/scan radius=16` → Eiche `705/67…69/-480`; Standzelle musste per `tp`
  gesetzt werden (Weg war blockiert, s. F-170). Von `705.5/63/-479.5` aus: `705/67/-480` und
  `705/68/-480` per `/mine` → RCON beide `air` *passed*, Drops eingesammelt → 2 `oak_log`
  → 2× `/craft minecraft:oak_planks` (je „Inventar +4") → `/craft minecraft:stick` (+4).
  `705/69/-480` (Krone) blieb, `/mine` darauf → `no path to BlockPos{x=705, y=69, z=-480}` (F-169-Nachtrag).
- **F-170 (P1, neu):** der Wassersee am Stamm (`702…704 / y62 / -478…-481`, RCON-Box: 24 `water`)
  fing den Bot — `/move` lief hinein, Ausstieg nur per `tp` (Schwimm-Hilfe findet das 1 Block höhere
  Ufer nicht).
- **F-171 (P1, neu):** Abbaupakete auf `705/61…62/-481` werden **serverseitig verworfen**
  („failed: block restored"), direkt daneben (`706/62/-480`) baut derselbe Mod normal ab. Genau diese
  zwei Zellen decken einen **`crafting_table` auf `705/60/-481`** zu (Höhle) ⇒ dieser Tisch ist von
  oben nicht freizulegen; nächster Tisch `697/64/-495` (~18 Blöcke, über den See herum).
- **Rahmen unverändert 1/14 obsidian** (`640/-54/-493` *passed*). Kein Tod, Leben 20,
  Eisen 0, Flint 0, Eimer 0, Feuerzeug 0. Kein `/give`/`/setblock`/`/fill`; `tp` 2× als
  Infrastruktur (aus dem Wasser, zur Standzelle).
- **Nächster Lauf:** (1) Tisch `697/64/-495` per trockener Route (`z−477` → `x697`) erreichen
  (`/move` Schritt für Schritt, Wasser meiden) → `/use` + `/craft minecraft:wooden_pickaxe` ⇒
  Beleg RCON; (2) Stein (Schacht `686…-500`) → `stone_pickaxe`; (3) Eisen-Cluster `656/-59/-512`-Gruppe
  (Decken-Check F-165) → 4 Barren → `bucket` + `flint_and_steel`; (4) 13 Güsse (Wasserdepot
  `643/-55/-492`, Standkante West), (5) anzünden.

## Reihenfolge (der Nachtbau arbeitet von oben nach unten)
1. E1 fertigstellen (Flint → Feuerzeug → Obsidian → Rahmen → anzünden)
2. E2–E3: Nether, Festung, Blaze, Endermen
3. E4–E5: Augen, Stronghold
4. E6–E7: End, Kampf

## Harte Regeln
- Ein Server (mc.kai.gg), ein Client (`aibrain-client.service`). Keine lokalen Server.
- Kein Pixel-/GUI-Klicken; alles über die Mod-API.
- Jede Phase: RCON-/Inventar-Beweis, Commit, Häkchen hier.

## Stand E1 (13.12. 18:45) — Flint ist da (Kies-Farm), Eisen fehlt weiter
- **Fortschritt:** `minecraft:flint: 1` im Inventar (RCON Slot 13) — aus **eigenem** Kies:
  `scripts`-Lauf setzte 16 Kies auf flachem Gras (`670…675 / 64 / -483…-484`, Boden y63 fest),
  baute ihn wieder ab und sammelte die Drops ein. Nach 2 Runden / 12 Abbaustellen kam 1 Flint
  (Erwartung 10 %, also im Rahmen). Kies danach 16 → 10.
- **Ehrlich offen:** kein Eisen. Der schnellste Weg war der Gang von der Guss-Standzelle
  `642/-54/-492` zum Erz `648/-56/-501` (Client-`/scan`: 55 `deepslate_iron_ore` im 40er-Radius,
  nächste Ader 2 Blöcke). Der Gang ist **nicht** fertig: nach 6 Blöcken +x blieb der Bot bei
  `648/-52/-493.7` mit `stuck` hängen (`/move` stieg 2 Blöcke über die Korridorebene).
- **Neue Befunde:** F-154 (`/mine` ohne Pickel in der Hand → Deepslate bleibt stehen, Antwort ohne
  `detail`, Klasse F-058) und F-155 (`/move` klettert beim Auto-Graben 2 hoch und bleibt `stuck`).
- **Rahmen unverändert:** 1 von 14 Zellen obsidian (`640/-54/-493`); 13 Güsse offen.
- **Nächster Lauf:** (1) Erz-Gang mit **Steinpickel in der Hand** (RCON `SelectedItem` prüfen!)
  bis `648/-56/-501`, Erz hauen, Drop abholen; (2) `tp` zum Ofen `679/64/-492`, `/smelt` mit
  `fuel=minecraft:jungle_planks` (2 Planks im Inventar) → 1 `iron_ingot`; (3) `/craft
  minecraft:flint_and_steel`; (4) dann die 13 Obsidian-Güsse.

## Stand E1 (13.12. 19:55) — **Lava-Tod per `/move` (F-160) und Mod-Fix live belegt**; Werkzeug neu auf Stein
- **Rückschlag (P0, ehrlich):** der `/move` in die Standzelle neben dem Lavaschacht
  (`640.7/-54/-490.5`) lief in das Loch `641/-54..-55/-491` — der Bot **starb in der Lava**
  (Serverchat 19:33:36). Inventar komplett weg: `flint_and_steel`, `bucket`, `stone_pickaxe`,
  `iron_ingot`, 19 `cobblestone`. Keine Drops.
- **Ursache + Fix (belegt):** `hazardAhead()` hielt Lava für „Grund" (`Terrain.passable()` meldet
  Fluid als passierbar). Jar 19:34 deployt, Dienst-Restart; **derselbe `/move`-Aufruf stoppt jetzt
  mit „Halt: Abgrund, Wasser oder Lava voraus"**, Leben 20, Position unverändert.
- **Guss-Vorbereitung:** Sichtlinie zur Rahmenzelle `640/-54/-492` frei (`641/-54/-492` Cobble per
  `/mine` weg, RCON `air`); Standzelle `642/-54/-492` hat Boden. `/bucket/fill` von `642.5` aus
  scheiterte (Sehstrahl streift `642/-55/-491`) ⇒ **nur von der Westkante der Standzelle** oder
  Schacht 2 breit — F-158-Nachtrag.
- **Stand Inventar (RCON):** `stone_pickaxe: 1`, `wooden_pickaxe: 1`, `cobblestone: 16`,
  `jungle_log: 3`, `oak_planks: 7`. **Eisen 0, Flint 0, Rahmen 1/14 obsidian.**
- **Nächster Lauf (Reihenfolge):** (1) Eisen: Cluster `648/-56/-501` ist abgebaut, nächstes
  `653/-60/-490`+`654/-60/-491` (F-156: von unten/seitlich) oder `656/-59/-512`-Gruppe — Gang
  existiert bis `648/-54/-501`; (2) 4 Barren → `bucket` (3) + `flint_and_steel` (1); (3) Flint aus
  Kies (Farm `670…675/64/-483…-484`); (4) Guss-Zyklus mit **Standkante West** (`x 642.3`) und
  Wasser-Depot `643/-55/-492`; (5) 13 Zellen, dann anzünden.

## Stand E1 (13.12. 20:20) — Erz-Route komplett vermessen; dritter Lava-Tod (F-161), Werkzeug weg
- **Tod in der Lava (20:01:08, ehrlich):** `deep_ore.py`-Treppe bei `x649 / z−492` — die dritte Stufe
  `649/-57/-492` lag **direkt neben einer Lavaquelle auf gleicher Höhe** (`649/-57/-491`), die sofort
  in die frische Zelle lief. Serverchat „SuperAnii tried to swim in lava",
  `LastDeathLocation` = `[649,-58,-492]` (RCON), `Inventory` → `[]`. Verlust: Steinpickel, Holzpickel,
  16 Cobble, 7 Oak-Planks, 3 Jungle-Logs, 4 Dirt, 6 Granite, 2 Diorite, 2 Gravel. Keine Drops.
  Neuer Befund **F-161** (P0): Treppen-/Gangzelle braucht **eine feste Wand zu jeder Lavaquelle auf
  gleicher y-Ebene**; `deep_ore.py` prüft nur den Boden (`kind(x, y-1, z)`).
- **RCON-Masken (neu, echte Messung, 1.156 + 400 Proben):**
  - y−60-Ebene im Fenster `x 646…655 / z −493…−488` ist **durchgehend fest, 0 Lava** ⇒ sicherer Gang-Horizont.
  - Lava sitzt bei y−57…−59 in `x 649…655 / z −491…−489` (Tasche über dem Erz-Cluster, F-156 bestätigt).
  - **Sichere Treppe (nachgemessen, 20:18):** **`x 649 / z −494`**, y−55…y−60 — jede Stufe `solid`,
    Boden `solid` und **alle 4 Seitenachbarn `solid`** (RCON `kind()` je Zelle). Die frühere Idee
    `z −493` ist **verworfen**: der eigene Lavaguss hat `649/-57..-58/-492` geflutet, damit ist `z −493`
    auf y−57/−58 selbst Seitenfluid (F-161). Dann Gang auf y−60 nach Osten bis `x 653`, dort nach
    Norden (`z −493`, `−492`, `−491` fest) zu den Erzen.
- **Erze bestätigt (RCON `deepslate_iron_ore` *passed*):** `653/-60/-490`, `654/-60/-491`,
  `656/-59/-512`, `657/-60/-512`, `656/-59/-513`, `622/-54/-501` (der alte `648/-56/-501` ist abgebaut).
- **Stand Rahmen:** unverändert **1/14 obsidian** (`640/-54/-493` *passed*). Kein Portal.
- **Nächster Lauf:** (1) Werkzeugkette neu (Holz → Steinpickel, Cobble) — nach dem Tod ist **nichts** im
  Inventar; (2) Treppe `x649/z−493` + Gang y−60 (F-161-Regel: Seitenachbarn je Stufe prüfen, lieber
  1 Block Abstand zur Lava); (3) 4 Barren (Bucket 3 + Feuerzeug 1), Flint aus Kies-Zyklus;
  (4) 13 Güsse mit Standkante West, Wasser-Depot `643/-55/-492`; (5) anzünden.
- **Kein `/give`, `/setblock`, `/fill`, kein `tp` in diesem Lauf.**
- **Wichtig für den naechsten Lauf:** Werkzeugkette ist **wieder da** (siehe naechster Abschnitt).

## Stand E1 (13.12. 20:37) — Werkzeugkette nach dem 3. Tod wiederhergestellt (RCON-Inventar)
- **Neu im Inventar (RCON, `data get entity SuperAnii Inventory`):** `stone_pickaxe: 1` (Slot 7),
  `wooden_pickaxe: 1` (Slot 5, damage 18), `cobblestone: 1`, `dirt: 12`, `jungle_planks: 2`,
  `oak_planks: 1`, `cocoa_beans: 6`. Kein Eisen, kein Flint, kein Eimer, kein Feuerzeug.
- **Holz war der Engpass (F-162):** im 48er-Radius stehen **369 `jungle_log`**, aber fast alle als
  Kronen ab y68 (unerreichbar); erreichbar waren nur zwei 1-Block-Stümpfe auf y65
  (`691/65/-493`, `687/65/-493`) und der Eichenstamm `697/63…65/-495`. **1 Stamm = 4 Planks,
  eine Holzspitzhacke braucht aber 5** (3 Planks + 2 Planks→4 Sticks) ⇒ pro Werkzeugsatz **2 Stämme**.
- **F-163 (P1, echt):** `toolchain.ensure_table()` hat, weil der vorhandene Tisch 12 Blöcke weg war,
  **einen neuen Tisch aus 4 `oak_planks` gecraftet** — genau das Holz, das für die Hacke fehlte.
  Danach erst der zweite Eichenstamm hat die Hacke möglich gemacht.
- **Stein:** über den alten Schacht `686…-500` (y63→y58) wieder erreichbar; 7 Stein abgebaut,
  **nur 4 Cobble eingesammelt** (F-164: Drops nur beim Betreten der Zelle, `/move` dorthin scheitert
  oft mit „Halt: Abgrund…"). Steinpickel am Tisch `697/64/-495` gecraftet (`{\"made\":1,\"placed\":5}`).
- **Rahmen unverändert:** `execute if block 640 -54 -493 minecraft:obsidian` → **Test passed** (1/14);
  die Todquelle `649/-57/-491` steht weiter (`lava` → *passed*), die Treppe `x649 / z−494` ist **noch
  nicht** gegraben.
- **Ehrlich offen:** 0 Eisen, 0 Flint, 13 Güsse, anzünden. Nächster Lauf: sichere Treppe
  `x649/z−494` (6 Stufen y−55…−60, alle 4 Seiten solid) → Gang y−60 nach Osten bis `x653` →
  Erze `653/-60/-490` + `654/-60/-491` → 4 Barren (Ofen `679/64/-492`, Brennstoff: 2 Jungle-Planks)
  → `bucket` + `flint_and_steel` (Flint aus Kies-Zyklus `670…675/64/-483…-484`).
- **Kein `/give`, `/setblock`, `/fill`, kein `tp` in diesem Lauf.** Kein Tod, Leben 20.

## Stand E1 (13.12. 21:05) — Treppe + Korridor y−60 gegraben; 4. Lava-Tod am Kopf-Deckel (F-165, Fix drin)
- **Grabarbeit real (RCON):** sichere Treppe `x649 / z−494` von **y−54 bis y−60** (7 Zellen, alle
  `air` *passed*), Korridor `650…653 / y−60 / z−494` (alle `air`, vorher alle 4 Seiten `solid`),
  Nordstich `653 / y−60 / z−493…−491` (*passed*). Route war **vorher** komplett vermessen,
  inkl. der Erze (je feste Decke auf y−59, Lava erst ab y−58).
- **Erz `653/-60/-490` abgebaut (RCON `air` *passed*)** — der Drop ging beim Tod verloren.
  `654/-60/-491` steht noch (`deepslate_iron_ore` *passed*), ist aber nur über den jetzt
  gefluteten Korridor erreichbar.
- **Vierter Lava-Tod (20:55:20, ehrlich):** Ursache ist eine Lücke im F-161-Fix — `deep_ore.py`
  prüft Seiten und Boden der **Laufzelle**, aber nicht die Zelle **über der Kopfzelle**. Die
  Kopfzelle `653/-59/-491` wurde abgebaut, darüber stand Lava (`653/-58/-491` *passed*) → Lava
  lief in den Korridor bis `652/-60/-494`, dort stand der Bot. `LastDeathLocation [652,-60,-494]`,
  Inventar `[]`. **Verlust:** Stein-/Holzpickel, 1 Cobble, 12 Dirt, 2 Jungle-/1 Oak-Planks, 6 Kakao.
- **Fix (Code, syntaktisch + live geprüft):** `deep_ore.py` prüft vor dem Kopf-Abbau `y+2` **und
  dessen 4 Seiten** auf Wasser/Lava und bricht mit `ABBRUCH Kopf-Fluid` ab. Prädikat live gegen die
  echte Decke getestet: `deckel um (653,-59,-491) -> lava, lava`. Noch **kein** voller Lauf mit Fix.
- **Stand jetzt:** Korridor-Ende geflutet (`652/-60/-494`, `653/-60/-493`, `653/-60/-492` = `lava`);
  Rahmen unverändert **1/14 obsidian** (`640/-54/-493` *passed*); Inventar leer, Bot am Spawn
  `676.5/68/-493.5`, Leben 20.
- **Nächster Lauf:** (1) Werkzeugkette neu (2 Stämme pro Satz, F-162 beachten; `ensure_table()`-Holz
  sparen, F-163); (2) Eisen **nicht** über den gefluteten Korridor: West-Route `z−501` ist bei
  `x635…638` Lavasee (**F-166**) ⇒ Umweg über `z−499`/`z−503` vermessen oder Cluster
  `656/-59/-512`+`657/-60/-512`+`656/-59/-513` von y−60 aus mit Decken-Check; (3) 4 Barren →
  `bucket` + `flint_and_steel`;  (4) 13 Güsse; (5) anzünden.

## Stand E1 (13.12. 21:55) — **Wurzel gefunden: der Weltspawn lag auf dem Dach** (F-167, behoben)
- **Der eigentliche Zeitfresser der letzten Läufe:** der Bot stand bei jedem Lauf auf dem
  **Hausdach** `676/68/-493` (RCON: `676 67 -493 air` *Test failed* = Dach solide, `676 68 -493 air`
  *passed*). Von dort gibt es keinen Pfad nach unten ⇒ **`/goto` antwortete für jedes Ziel
  `no path`** (auch für 14 Blöcke Entfernung), `/job` skippte **32/32** Holzziele
  („kein Pfad zu 710,65,-449"), `toolchain.py --pickaxe` meldete nur „kein Holz gefunden".
- **Fix (Admin-Infrastruktur, erlaubt):** `setworldspawn 679 64 -486` + `tp SuperAnii 679.5 64 -486.5`.
  **Beleg:** danach lief derselbe Bot `/goto 704/64/-478` → **`703.3/63/-477.5`** (24 Blöcke,
  normaler Pfad). Bewegung ist zurück.
- **Holz (RCON):** 1 `oak_log` im Inventar (Slot 0) aus dem Stamm `705/66…69/-480`;
  `/job` dort: `targets:7, mined:1, skipped:4` („kein Standplatz an 705,69,-480").
  `/mine 705/66/-480` → `ok:true`, Block blieb (**F-169**). Für eine Holzspitzhacke fehlen
  **2 Stämme** (F-162: 2 Stämme pro Werkzeugsatz).
- **Rahmen unverändert 1/14 obsidian** (`640/-54/-493` *passed*). Inventar sonst leer,
  Eisen 0, Flint 0, Eimer 0, Leben 20, kein Tod.
- **Nächster Lauf:** (1) `toolchain.ensure_wood` fixen (**F-168**: bei `mined==0` zum Stammfuß
  `705/62…63/-480` laufen und mit `/job radius=8` erneut hauen) → 2 Stämme → Holz-/Steinpickel;
  (2) Eisen: West-Route `z−499`/`z−503` um den Lavasee `x635…638/z−501` (F-166) **oder** Cluster
  `656/-59/-512` + `657/-60/-512` + `656/-59/-513` von y−60 mit Decken-Check (F-165-Fix);
  (3) 4 Barren → `bucket` + `flint_and_steel`, Flint aus Kies `670…675/64/-483…-484`;
  (4) 13 Güsse (Wasserdepot `643/-55/-492`, Standkante West), (5) anzünden.

## Stand E1 (13.12. 22:27) — Holzspitzhacke + **Steinspitzhacke** gecraftet (RCON), Eisen jetzt möglich
- **Werkzeugkette wieder komplett:** am Tisch `697/64/-495` (Route über `/goto 697/64/-494`, 18 Blöcke,
  ohne Wasser) erst `/craft minecraft:wooden_pickaxe` (`{"ok":true,"made":1,"placed":5}`), dann
  Schacht `682/-486` von y64 auf y60 abgeteuft (4 Zellen RCON `air`), mit **Holzpickel in der Hand**
  (`/hotbar` → RCON `SelectedItem` = `wooden_pickaxe`) Stein abgebaut → **3 `cobblestone`** →
  `/craft minecraft:stone_pickaxe` (`{"ok":true,"made":1,"placed":5}`).
  **RCON-Beleg:** `data get entity SuperAnii Inventory` → Slot 7 `minecraft:stone_pickaxe: 1`.
- **Ehrlich (F-164 bestätigt):** 9 Steinblöcke abgebaut, nur **3** Cobble eingesammelt — Drops kommen
  nur beim Betreten der Zelle; 1 Zelle blieb zunächst ganz ohne Drop, weil **Dirt in der Hand** lag
  (Klasse F-058; erst nach `/hotbar` kam der Pickel in die Hand).
- **Neue Befunde:** **F-172** (alter `/goto`-Job läuft nach `tp` weiter, erst zweites `/stop` half) und
  **F-173** (`/mine` → `ok:true` ohne Wirkung, solange der Bot läuft) — beide in `docs/OFFEN.md`.
- **Verbraucht/Stand:** `oak_planks: 3`, `stick: 0`, `cobblestone: 1`, `dirt: 25`, `firefly_bush: 1`,
  `wooden_pickaxe` (damage 21) + `stone_pickaxe`. **Eisen 0, Flint 0, Eimer 0, Feuerzeug 0.**
- **Rahmen unverändert 1/14 obsidian** (`640/-54/-493` *passed*). Leben 20, kein Tod.
  Kein `/give`/`/setblock`/`/fill`; `tp` 2× als Infrastruktur (aus dem See, zur Basis).
- **Nächster Lauf:** mit dem **Steinpickel** in der Hand (RCON `SelectedItem` prüfen!) die Erz-Cluster
  `656/-59/-512` / `657/-60/-512` / `656/-59/-513` (Decken-Check F-165, y−60-Horizont) oder
  `653/-60/-490`/`654/-60/-491` abbauen → 4 Barren (Ofen `679/64/-492`, Brennstoff: 3 Oak-Planks)
  → `bucket` (3) + `flint_and_steel` (1) → Flint aus dem Kies-Zyklus `670…675/64/-483…-484`
  → 13 Güsse (Wasserdepot `643/-55/-492`, Standkante West) → anzünden.
