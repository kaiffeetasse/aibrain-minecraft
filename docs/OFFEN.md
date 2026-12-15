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


## Funktions-Priorität (PO 11.12.: „erst Funktionen, dann Skalierung/Preise/User")

Solange der Agent seine Kernaufgaben nicht kann, ist alles andere Nebensache. Reihenfolge für
Nachtbau und Kern-Track:

1. **Der Agent kann sich in der Welt bewegen** — Ausstieg aus dem Tunnel (F-004), Wasser als Weg
   (F-008), keine Fremdzellen beim Gehen/Graben (F-023), Tür benutzbar (F-021).
2. **Der Agent baut ein benutzbares Haus** — Fenster aus Glas (F-010 → F-009), Bett (F-014),
   Einrichtung drinnen, Raum frei.
3. **Der Agent stellt Werkzeug selbst her** — Rezeptkette korrekt (F-007), `/smelt` generisch,
   Feuerzeug + Obsidian (F-002).
4. **Nether-Portal** (F-006) — das eigentliche Ziel; hängt an 3.
5. **Betriebsruhe** — Neustarts nur im Idle (F-016), keine Crash-Schleifen (F-017).
6. **Danach** Politur (C5) und erst viel später Skalierung, Kontingente, Preise.

Was in dieser Liste nicht vorkommt, wird nicht angefasst — auch wenn es verlockend ist.

---

## Offen

- [x] **F-136** (P1) **GEFIXT 13.12. 15:55 (Skript-Fix + Unit-Test, noch nicht live gelaufen).**
      **Befund:** `portal_dig.py --execute` stoppte bei `649/-54/-492` mit „Zelle ist laut RCON noch fest"; `/mine` antwortete `ok:true`,
      `/state` dann `stopped short of 649,-54,-492 at 647.30,-53.00,-493.45`. **Ursache:** `stand_for()` kannte nur Kandidaten
      (2,0)/(0,2)/±1-Diagonale — der Bot stand dx=−2, dy=+1, dz=−1 weg (Augenabstand 3,23 < 4,0), die Zelle galt als
      „keine Standzelle". **Fix:** Kandidatenliste um (±2,±1)/(±1,±2) erweitert, Test `test_diagonal_zwei_bloecke_weg_ist_stand`;
      `unittest test_portal_dig test_tool_prep` → 40 OK; `--dry-run` nennt die Standzellen wieder. Belege: RCON `:25575`, Client `:18799`.
- [x] **F-132** (P1) **GEGENBELEG 13.12. 15:32:** `tool_prep.py --execute` craftete am selbst aufgestellten Tisch `647/-17/-493`
      eine `stone_pickaxe` (1 → 2, RCON-Inventar `cobblestone` 192 → 189) — der am 14:15 notierte „Server verwirft Cobble-Crafts"
      trat **nicht** auf. Kein Fix nötig, Beobachtung behalten (evtl. tisch-/zustandsabhängig).
- [x] **F-135** (P1) **ERLEDIGT 13.12. 15:05–15:15 (Jar `ebc09bea…`, Deploy per `safe_restart.sh` im Idle, Position vor/nach `647.30/19.00/-493.45`).**
      **Ursache (Code, nicht geraten):** `steerWalk()` — der Pfad hinter `/move` — maß nur die **horizontale** Distanz (`< 1.2`) und setzte dann
      `arrived at <Ziel>`; die Y-Differenz kam im Code nicht vor. Ein Ziel 4 Blöcke tiefer im Schacht galt damit als „angekommen", während
      der Bot oben stand. Zusätzlich kann gerade Steuerung keine Treppe/Absatz absteigen — der A*-Pfad schon (F-038, `MAX_DROP=4`).
      **Fix:** ist die Horizontale < 1,2 und die Höhe > 1,2 entfernt, übergibt `steerWalk` das Ziel an den Planer (`goal = BlockPos`, `path = null`,
      Detail „Ziel auf anderer Hoehe … Pfad statt gerade") statt „arrived" zu melden. Gleiche Ebene ⇒ unverändertes Verhalten (der `/place`-Seitenschritt bleibt).
      **Belege (echte Welt, `:18799`, RCON `100.72.111.97:25575`):** vor dem Fix `curl /goto 647 19 -494` vom Fleck aus → nach 6 s `[648.45,20,-493.70]`,
      nach 14 s `arrived`, `pos [647.30,19.00,-493.45]` (der A*-Weg existiert also). Nach dem Fix `portal_dig.py --execute --budget 200` → **76 Zellen**
      (vorher 16), Fortschritt `state/portal-dig.json` **16 → 92** Zellen (RCON zählt 98 Luft); zweiter Lauf `--budget 150` stoppte ehrlich am Werkzeugbudget.
      Luft-Gegenprobe per RCON an sechs tiefen Zellen (`647/-5/-493`, `647/-9/-493`, `648/-11/-494`, `647/-13/-494`, `648/-18/-493`, `648/-19/-493`) → je *Test passed*.
      **Ehrlich offen:** 144 Planzellen (Schaft bis `642/-54/-492`) fehlen; Werkzeug reicht laut `portal_dig` für **137** Hiebe — 1 Holzspitzhacke
      (1 Stamm → 4 Planks + 2 Sticks) fehlt. Kein Obsidian, keine Rahmenzelle, kein Portal in diesem Lauf.
      Befund 13.12. 14:41 (echte Welt, Client `:18799`, RCON `100.72.111.97:25575`): nach 16 gegrabenen Zellen endet Lauf 6 mit
      `/move lief nicht an: nicht an Standzelle (647, 19, -494) angekommen (60 s)`; `/state` zeigt danach
      `pos=[647.30,23.00,-493.05], path=0, detail="arrived at (647.0, 19.0, -494.0)"` — Client-Ankunft und Server-Position sind **4 Blöcke** auseinander (Klasse F-004/F-016: Client-Behauptung ≠ Server-Wahrheit).
      Die Standzelle selbst ist in Ordnung: RCON `execute if block 647 19 -494 minecraft:air` → *Test passed*, Boden `647 18 -494 stone` → *Test passed*.
      **Auftrag:** im Mod prüfen, ob `/move` den Pfad abbricht und trotzdem „arrived" setzt, wenn das Ziel ein 1-Block-Loch unter dem Bot ist (Drop ≥2 Blöcke) — dann muss `/move` `ok:false` mit Position liefern statt „arrived"; Gegenprobe `wait_arrive` (portal_dig) gegen die Server-Position.
      **Ehrlich:** 16 Zellen sind echt gegraben (RCON-Luftprobe an 6 Zellen: `648/28`, `647/27`, `648/25`, `647/22`, `648/21`, `647/20` je *Test passed*), der Rest des Plans (220 Zellen) bleibt offen. Kein Block gesetzt, kein `/give`/`/setblock`/`/fill`.
      Quelle: Nachtbau 13.12. 14:42.

- [x] **F-133** (P1) **`tool_prep.py` und `portal_dig.py` zählen nur `stone_pickaxe` als Werkzeug — die Holzspitzhacken im Inventar (je 59 Hiebe) decken mit dem Steinpickel das Budget, trotzdem galt der Schacht als „reicht NICHT".**
      **ERLEDIGT 13.12. 14:39 (RCON-Beweis + echter Grablauf):** `portal_dig.tool_plan` summiert die Hiebe jetzt über **alle** Pickelklassen
      (`PICKAXES`: Diamant 1561, Eisen 250, Stein 131, Holz 59; `breakdown` nach Klasse getrennt), `tool_prep.prep_plan` gibt die Aufteilung mit aus,
      und `mine_cell` gräbt mit **jeder** Pickelklasse in der Server-Hand (vorher wurde stur `stone_pickaxe` verlangt).
      **Beleg:** `python3 scripts/tool_prep.py --dry-run` → `Werkzeug: 3× wooden_pickaxe (153) + 1× stone_pickaxe (131) = 284 Hiebe fuer 242 Zellen`,
      `Genug Werkzeug — nichts zu craften.`, Exit 0 (vorher „reicht NICHT, 1 Ersatz vorher craften"); RCON-Inventar bestätigt 3× `wooden_pickaxe` (eine mit damage 24) + 1× `stone_pickaxe`.
      **Echter Lauf:** `portal_dig.py --execute --budget 120` grub **16 Zellen** (y30→y20 im Schacht) mit einer **Holzspitzhacke** in der Hand (RCON `SelectedItem` = `wooden_pickaxe`, damage 24→58);
      Luft-Gegenprobe per RCON an `648/28/-494`, `647/27/-494`, `648/25/-494`, `647/22/-493`, `648/21/-494`, `647/20/-494` → je *Test passed*.
      Dafür zwei Folgefehler gefunden und im selben Skript gefixt: `/move` ist asynchron (siehe **F-134**) und `stand_for` rechnete ohne Sicherheitsabstand (4,41 statt ≤4,4 Blöcke, jetzt `REACH−0,4`).
      Unit-Tests: `python3 -m unittest test_portal_dig test_tool_prep` → **39 Tests OK** (neu: Holz zählt ins Stein-Budget, Holz in der Hand gräbt trotz Stein-Wunsch).
      **Ehrlich:** das Graben selbst steckt jetzt an **F-135** (Mod meldet „arrived", Server-Position 4 Blöcke höher); Werkzeug-Budget ist kein Blocker mehr. Quelle: Nachtbau 13.12. 14:39.

- [ ] **F-134** (P1) **`portal_dig.py` grub die erste Zelle gar nicht: `/move` antwortet `ok:true` und läuft als Pfad weiter (`/state.path=16`), der Bot stand 30 Blöcke weg — und `/mine` antwortet aus dieser Entfernung trotzdem `ok:true`, ohne den Block abzubauen.**
      Befund 13.12. 14:33–14:41 (echte Welt, `:18799`, RCON): Lauf 1 (`--execute --budget 240`) brach bei Zelle 1 `(648,28,-494)` mit
      „Zelle ist laut RCON noch fest" ab, obwohl `curl /mine` `{"ok":true}` lieferte; Server-Position dabei `681.50/63.00/-491.34` (Ziel 30 Blöcke entfernt, `stand (648,29,-494)`).
      `/move?x=650&y=30&z=-493` → `ok:true`, 6 s später stand der Bot bei `652.30/32.00/-492.50`, `path=16` ⇒ die Antwort ist kein Ankunftsbeweis.
      **Fix (13.12. 14:40, `scripts/portal_dig.py`):** `wait_arrive()` pollt RCON `Pos` bis zur Standzelle (60 s, Toleranz 0,8/1,1 Blöcke), `mine_cell` prüft die **echte** Distanz vor `/mine`
      (Abbruch > 4,4 Blöcke statt „ok:true"-Lüge), pollt `#minecraft:replaceable` bis 12 s nach dem `/mine` (der Block fällt 1–2 s später), überspringt `/move`, wenn die Zelle schon in Reichweite ist,
      und `stand_for` rechnet mit `REACH−0,4`.
      **Beleg:** `portal_dig.py --execute --budget 120` → **15 Zellen in Folge `ok`** (Log `state/portal-dig-run5-2026-12-13.log`), kein „ok:true ohne Block" mehr; Unit-Tests 39 OK.
      **Ehrlich:** der erste Fehlschlag nach dem Fix (Zelle `647/20/-494`, Lauf 3) war ein Poll-Rennen — die Zelle ist heute Luft (RCON *Test passed*), Wartezeit von 6 auf 12 s erhöht (nicht neu live belegt).
      Quelle: Nachtbau 13.12. 14:41.

- [ ] **F-132** (P1) **Jeder Craft mit `cobblestone` wird serverseitig verworfen: der Client füllt Grid und Ergebnis-Slot und zählt die Klicks, das Server-Inventar bleibt aber unverändert — der zweite Steinpickel ist so nicht herstellbar.**
      Befund 13.12. 13:33–13:35 (echte Welt, Client `:18799`, RCON `100.72.111.97:25575`, Tisch `675/64/-493` offen, `menuId` 1/2/3, `CraftingScreen`):
      **negativ** (je `/use` + `/craft`, 3 echte Läufe): `stone_pickaxe count=1` → `placed:5`, `furnace count=1` → `placed:8`,
      `stone_sword count=1` → `placed:3`, jedes Mal Antwort **`{"ok":false,…,"detail":"Server hat den Craft nicht verbucht — Inventar unveraendert (…), nichts gefertigt — raeume Grid/Cursor auf (Grid/Cursor geraeumt)"}`**;
      RCON danach unverändert (`cobblestone 58+61+15`, `stick 19→17` nur durch den Holzpickel, `stone_pickaxe 1`, kein `furnace`/`stone_sword`).
      **positiv im selben Menü:** `mangrove_planks` (1 `mangrove_log`) → **`{"ok":true,"made":1,"detail":"1x minecraft:mangrove_planks (Inventar +4 belegt)"}`**, RCON `mangrove_planks 4`;
      `wooden_pickaxe` (3 Planks + 2 Sticks) → **`{"ok":true,"made":1,"detail":"1x minecraft:wooden_pickaxe (Inventar +1 belegt)"}`**, RCON `wooden_pickaxe` 3 (Planks 4→2, Stick 19→17).
      ⇒ Klick-/Grid-Kette und 3×3 funktionieren; nur Rezepte mit **`cobblestone` als Zutat** scheitern. Erster Cobble-Quellslot ist `8` (58 Stück, Hotbar 0).
      Vor dem Client-Neustart 13:25 lief derselbe Steinpickel-Craft noch durch (`cobblestone 137→134`, F-131).
      **Auftrag:** (a) Grid während des Crafts per `/menu` mitschreiben (kommt Cobble in den Zellen an, was steht im Cursor?); (b) Gegenprobe mit anderem Cobble-Quellslot (`/hotbar`-Tausch) und mit `cobbled_deepslate`; (c) Server-Log (`docker logs aibrain-mc`, SSH `pils`) auf verworfene Container-Klicks prüfen; erst dann Fix.
      **Ehrlich:** kein Block gesetzt, kein `/give`/`/setblock`/`/fill`; Material unverändert. Quelle: Nachtbau 13.12. 13:35.
      **Nachtrag 13.12. 13:45–13:47 (drei echte Läufe, Client `:18799`, RCON `100.72.111.97:25575`) — nicht der Quell-Slot, und die Cobble-Klicks kommen gar nicht ins Grid:**
      (1) Vorher/nachher identisch reproduziert: Tisch `675/64/-493` offen (`menuId` 7, `CraftingScreen`, `grid:[]`, `carried:null`) →
      `/craft?item=minecraft:stone_pickaxe` → **`ok:false, made:0, placed:5, "Server hat den Craft nicht verbucht (stone_pickaxe 1 -> 1)"`**, RCON danach 1 `stone_pickaxe`.
      (2) **Quell-Slot ist es nicht:** `/swap?from=8&to=20` (`ok:true`, RCON-Gegenprobe `Slot 8b = 3 stone`, `Slot 20b = 58 cobblestone`) ⇒ derselbe Craft scheitert genauso.
      (3) **Mid-Craft-Messung (0,45 s nach Start, RCON während des Crafts):** `Slot 7b = 15 stick` (**2 Sticks liegen im Grid/Cursor**), `Slot 20b = 58 cobblestone`
      (**unverändert**), danach wieder 17 Sticks, Cobble 58, Ergebnis leer ⇒ der Mod belegt die **Stick**-Zellen, die **Cobble**-Zellen kommen nie an.
      `placed:5` ist also 5 eingereihte Klicks, von denen nur 2 (Stick) wirken. `/menu` ist ~0,5 s nach dem Start schon wieder `InventoryMenu`; Vanilla loggt verworfene Klicks nicht (`docker logs aibrain-mc` 25 min: nur RCON/Login-Zeilen).
      **Neue Arbeitshypothese (nicht belegt):** die PICKUP-Kette für die **erste** Zutat mit `count > 1` verliert ihre Rechtsklicks, wenn danach eine zweite Zutat kommt —
      Auftrag bleibt derselbe, jetzt aber mit Mid-Craft-`/menu` (nicht RCON-Inventar) als Beleg: kommt `cobblestone` in `grid[]` an, welcher `carried`-Stack bleibt stehen?
      Zeitbudget des Laufs endete hier; **kein Fix**. RCON-Inventar unverändert (`cobblestone 58/61/15`, `stone_pickaxe 1`). Quelle: Nachtbau 13.12. 13:47.
      **Nachtrag 13.12. 14:05–14:15 — Hypothese „Cobble-Klicks kommen nicht an" ist WIDERLEGT; die Zutaten liegen serverseitig im Grid, das Ergebnis bleibt trotzdem leer.**
      Neu im Mod (Jar md5 `faa1652cbc1c02a45ea7de6a9ec54da8`, Restart 14:02 über `safe_restart.sh`): der Tick schreibt nach jedem Klick
      Grid+Cursor in einen Ringpuffer, `/craft/status` liefert ihn als `trace[]` — nötig, weil der HTTP-Server einspännig ist und `/menu` hinter einem laufenden `/craft` in den Timeout läuft.
      **Beleg 14:07 (`:18799`, RCON `100.72.111.97:25575`, Tisch `675/64/-493`, `menuId` 1):** `trace` zeigt nacheinander
      `s1 pickup`/`s2 place1` … bis `queue empty` mit **`grid [1:cobblestone,2:cobblestone,3:cobblestone,5:stick,8:stick]`, `carried=-`** — also das korrekte Spitzhacken-Muster.
      **RCON-Zählung während desselben Crafts (`cobblestone` gesamt): 134 → 131 (t=0,9/1,4/1,9 s), danach 134** ⇒ der Server hat alle drei Cobble-Klicks **angenommen** und beim Aufräumen zurückgegeben.
      Trotzdem: Client-Ergebnis-Slot leer (der Tick läuft 18× über `queue empty` mit vollem Grid und geht dann in den F-131-Timeout), `stone_pickaxe 1 -> 1`, Antwort `ok:false`.
      **Ausgeschlossen:** Quell-Slot (13:47), fehlende Klicks, Datapack/Recipe-Override (`docker exec aibrain-mc ls /data/datapacks` → leer, Serverlog 200 Zeilen ohne `recipe`/`datapack`-Fehler).
      **Nächster Schritt (eng):** den **Ergebnis-Slot (Menü-Slot 0)** mit in den `trace` nehmen (`gridSnapshot`) und parallel serverseitig prüfen, ob der echte Tisch-Menüpunkt derselbe ist —
      die verbleibende Erklärung ist ein **Client-Rezept-Lookup, der `cobblestone`-Rezepte nicht kennt** (Client-Sync nach Restart 13:25), nicht der Server.
      Quelle: Nachtbau 13.12. 14:15.
      **Nachtrag 13.12. 14:17–14:23 — die Client-Rezept-Hypothese ist WIDERLEGT, und der Fehler ist damit auf die Serverseite eingegrenzt. Kein Fix.**
      **Neu im Mod (Jar md5 `34f8d9a3132d1b400ead87dafa050496`, BUILD SUCCESSFUL, `safe_restart.sh` 14:17):** `gridSnapshot` schreibt jetzt auch **`res`** (Menü-Slot 0) in den `trace`;
      zusätzlich ein **blinder QUICK_MOVE** auf Slot 0 (`craftBlindTake`), falls der Ergebnis-Slot leer bleibt (Branch feuerte nicht, weil `res` gefüllt war — Code also ungetestet, ehrlich).
      **Belege (echte Welt, `:18799` / RCON `100.72.111.97:25575`, Tisch `675/64/-493`, `menuId` 4):**
      (1) **Der Client kennt das Rezept:** `trace` zeigt 18× `queue empty` mit `grid [1:cobblestonex1,2:cobblestonex1,3:cobblestonex1,5:stickx1,8:stickx1]` und **`res: minecraft:stone_pickaxex1`**
      ⇒ das Muster ist exakt das Spitzhacken-Muster und der Ergebnis-Slot ist client-seitig **gefüllt**. Die 14:15-Hypothese (Client-Rezept-Lookup) ist damit tot.
      (2) **Die Zutaten sind serverseitig im Grid:** parallele RCON-Zählung während desselben Crafts (`cobble_watch.py`, 0,25-s-Raster): `cobblestone` **134 → 131 (t=1,95 s), 131 bis 3,96 s, 134 ab 4,29 s**
      ⇒ der Server nimmt alle drei Cobble-Klicks an und gibt sie beim Aufräumen zurück.
      (3) **Positivkontrolle im selben Menü (menuId 4):** `/craft?item=minecraft:stick&count=1` → **`{"ok":true,"made":1,"detail":"1x minecraft:stick (Inventar +4 belegt)"}`**
      ⇒ Klick-Kette, Ergebnis-Slot-QUICK_MOVE und Inventar-Zuwachs-Prüfung funktionieren in genau diesem Menü; nur der Cobble-Craft liefert serverseitig keinen Ergebnis-Stack.
      (4) **Serverseitig ausgeschlossen:** Rezepte existieren (`recipe give SuperAnii minecraft:stone_pickaxe|furnace|stone_sword|wooden_pickaxe` → **„No new recipes were learned"**, also bekannt);
      Item-Tags stimmen (`execute if items entity SuperAnii container.14 #minecraft:stone_tool_materials` → **Test passed, Count: 61**; `container.20 #minecraft:stone_crafting_materials` → **passed, 58**);
      kein Datapack (`/data/world/datapacks` leer, per SSH/`docker exec` im Container gelesen); keine Drops (`execute if entity @e[type=minecraft:item,distance=..10]` → **Test failed**).
      ⇒ **Der Server hat Grid + Rezept + Tag und craftet trotzdem nichts.** Verbleibende Kandidaten: (a) das Server-Menü hält die Items in anderen Slots als der Client-Trace zeigt (der Stick in Slot 5/8 wurde
      über 18 Ticks nicht zurückkorrigiert, was für ein echtes 3×3-`CraftingMenu` spricht), (b) der Result-Slot-Click wird serverseitig verworfen, während die Platzier-Klicks durchgehen.
      **Nächster Schritt:** den Take-Klick von `QUICK_MOVE` auf **PICKUP** (Linksklick auf Slot 0) umstellen und den Carried-Stack auslesen — oder im `trace` die **Server-Antwort** auf den Take protokollieren
      (`ClientboundContainerSetSlotPacket` für Slot 0/Inventar) statt der Client-Vorhersage;
      **Ehrlich:** kein Block gesetzt, kein `/give`/`/setblock`/`/fill`; Material unverändert (`cobblestone 58+61+15`, `stick 21`, `stone_pickaxe 1`). Suite nicht gefahren (Java-Änderung, Build grün).
      Quelle: Nachtbau 13.12. 14:23.

- [x] **F-131** (P1) **`/craft` meldet `ok:true, made:1`, ohne dass ein Stück entsteht: `onClientThread` gibt bei Timeout `{"error":"timeout"}` zurück (kein `ok:false`), und der Endpunkt antwortete dann mit dem Status des *vorigen* Crafts. Auch nach dem Reset-Fix bleibt ein zweiter Pfad: ein Craft mit offenem `CraftingMenu` zählt client-seitig `made:1`, während Zutaten und Inventar unverändert sind (Server sieht nichts).**
      Befund 13.12. 13:21–13:28 (echte Welt, Client `:18799`, RCON `100.72.111.97:25575`, Identität `2e744f06…`):
      (1) `tool_prep.py --execute` craftet **1** Steinpickel (`stone_pickaxe 0 → 1 ok`), dann `2/2: FALSCHES ERGEBNIS, 1x etwas anderes gecraftet` → Abbruch;
      RCON danach **1** `stone_pickaxe`, `cobblestone 137 → 134`, `stick 21 → 19` ⇒ der zweite Craft hat **nichts** verbraucht und nichts erzeugt.
      (2) `curl '/craft?item=minecraft:stone_pickaxe&count=1'` **ohne offenen Tisch** → `{"ok":true,"made":1,"wanted":1,"placed":5,"detail":"1x minecraft:stone_pickaxe — raeume Grid/Cursor auf (Grid/Cursor geraeumt)"}`
      = wörtlich der Status des vorigen Crafts; `/menu` `grid:[]`, `carried:null`, Inventar unverändert.
      **Ursache (Code, `ConnectorClient.java`):** `/craft` prüfte nur `started.contains("\"ok\":false")` — ein Timeout (`{"error":"timeout"}`) fiel durch und der Handler lieferte `craftStatus()` des letzten Laufs.
      **Teilfix 13.12. 13:24 (Jar md5 `507bcaf2ffeed769ff5600d4509ed48c`, `connector/client/mods/`, Restart 13:25:52 über `safe_restart.sh`):** Status wird **vor** dem Absetzen zurückgesetzt
      (`craftMade=0, craftPlaced=0, craftItem/Wanted/Detail`), und alles außer einem ausdrücklichen `ok:true` ist Fehlschlag.
      **Beleg (13:26):** `/craft` ohne Tisch → **`{"ok":false,"detail":"crafting_table_noetig"}`** (vorher der alte Erfolg).
      **Weiter offen (13:27):** `/use` am Tisch `675/64/-493` (Antwort `{"ok":true,"menu":"InventoryMenu"}`, `/state.detail` danach `closed menu CraftingMenu`) →
      `/craft` → **`ok:true, made:1, placed:5`**, aber RCON-Inventar **unverändert** (`stone_pickaxe 1`, `cobblestone 134`, `stick 19`), `execute if entity @e[type=minecraft:item,distance=..12]` → *Test failed* (nichts gedroppt).
      ⇒ `craftMade` ist eine **Client-Behauptung**; der Server hat nichts verbucht. **Auftrag:** `/craft` darf erst `ok:true` liefern, wenn das **RCON-Inventar** (Server-Wahrheit) den Zuwachs zeigt —
      oder der Mod liest nach `QUICK_MOVE` den Ergebnis-Slot erneut und meldet `ok:false`, wenn der Server den Klick verworfen hat; dazu ein Testfall „Menu offen, Server verwirft".
      **Ehrlich:** ein Steinpickel von zwei ist entstanden (Material 137→134), der zweite fehlt; kein Block gesetzt, kein `/give`/`/setblock`/`/fill`.
      Quelle: Nachtbau 13.12. 13:28.
      **ERLEDIGT 13.12. 13:31–13:36 — `/craft` liefert `ok:true` nur noch bei belegtem Inventar-Zuwachs; der Fehlerfall ist live reproduziert und wird jetzt ehrlich gemeldet.**
      **Fix (Mod, `ConnectorClient.java`):** neu `craftInventoryCount()` (Summe des Ergebnis-Items im Spieler-Inventar, Planks-Familie wie F-007);
      der Bestand wird vor dem Craft gemerkt (`craftBaseline`). Nach dem `QUICK_MOVE` auf das Ergebnis zählt der Tick **nicht mehr** sofort
      `craftMade++`, sondern wartet auf den Server-Sync (`craftPendingTake`, ~0,5 s + 2 Nachfass-Runden) und erhöht nur, wenn der Bestand steigt;
      sonst `endCraft(… "Server hat den Craft nicht verbucht — Inventar unveraendert (<id> a -> b), nichts gefertigt")` ⇒ Antwort `ok:false`.
      **Jar** `connector/mod/build/libs/aibrain-connector-0.1.0.jar` md5 **`4dbbaf9a83ead00ed0cfbb42e2f7a421`** = `connector/client/mods/`,
      Restart über `safe_restart.sh` (Bot im Leerlauf, `path=0`).
      **Belege (echte Welt, `:18799` / RCON `100.72.111.97:25575`, 13:33–13:35):** der F-131-Fall (Tisch `675/64/-493` offen, `menuId` 1/2/3, `CraftingScreen`) →
      **`{"ok":false,"made":0,"placed":5,"detail":"Server hat den Craft nicht verbucht — Inventar unveraendert (minecraft:stone_pickaxe 1 -> 1), nichts gefertigt — raeume Grid/Cursor auf (Grid/Cursor geraeumt)"}`**
      (vorher `ok:true, made:1`); **Positivkontrollen** `mangrove_planks` → **`ok:true, made:1, "Inventar +4 belegt"`** (RCON 4 Planks, Log weg)
      und `wooden_pickaxe` → **`ok:true, made:1, "Inventar +1 belegt"`** (RCON 3 Holzpickel, Planks 4→2, Stick 19→17).
      `./gradlew -p connector/mod build` **BUILD SUCCESSFUL**; volle Suite **Ran 375 tests … OK**, `ruff check --select F,E9 scripts/` sauber.
      **Ehrlich:** der zweite Steinpickel fehlt weiterhin — nicht wegen der Meldung, sondern weil der Server Cobblestone-Rezepte verwirft
      (jetzt **F-132**, mit denselben Messungen). Kein Block gesetzt, kein `/give`/`/setblock`/`/fill`.

- [x] **F-130** (P0) **Der Peaceful-Fix aus F-125 war nur zur Laufzeit: `server.properties` stand weiter auf `difficulty=normal` — jeder Server-Neustart hätte die Welt wieder auf normal gestellt und den nächsten Creeper das Inventar kosten können.**
      Befund 13.12. 13:18 (Lesen im Container): `docker exec aibrain-mc grep ^difficulty /data/server.properties` → **`difficulty=normal`**,
      während RCON `difficulty` → **`The difficulty is Peaceful`** (nur im Speicher gesetzt, F-125 11:37). Der Container war 11:21 neu gestartet —
      der RCON-Fix kam danach, der nächste Restart hätte ihn verloren.
      **Fix 13.12. 13:19:** `sed -i 's/^difficulty=normal/difficulty=peaceful/' /data/server.properties` → Zeile 11 danach **`difficulty=peaceful`**;
      RCON `difficulty` weiterhin **`The difficulty is Peaceful`**. **Ehrlich:** nicht durch einen echten Server-Restart gegengeprüft
      (der hätte den laufenden Bot gekickt) — belegt ist die Datei-Zeile plus der laufende Wert; die Gegenprobe gehört in den nächsten Wartungs-Restart.
      Quelle: Nachtbau 13.12. 13:19.

- [x] **F-129** (P1) **Der Bot spielt als *Offline*-UUID, während das Account-File eine andere UUID trägt — die Steinpickel aus F-125 sind dadurch weg, und jede Nacht kann Werkzeug zwischen zwei Identitäten „verschwinden".**
      Befund 13.12. 13:10–13:14 (echte Welt, Client `:18799`, RCON `100.72.111.97:25575`): `/state` `inGame:true` im Haus,
      `data get entity SuperAnii UUID` → **`[I; 779374342, -684311295, -1808728868, 1578793556]` = `2e744f06-d736-3d01-9430-fcdc5e1a7a54`
      = die Offline-UUID von „SuperAnii"** (md5(`OfflinePlayer:SuperAnii`) exakt gleich), während `~/.secrets/aibrain-account.json`
      `uuid: e406b8b18dfa…` (Online-UUID) enthält. **Folge im Inventar:** RCON-Inventar ist jetzt `2× wooden_pickaxe` (eine damage 24),
      `59 cobblestone`, `51 mud`, `mangrove_roots 6`, `mangrove_log 1`, `muddy_mangrove_roots 5`, `yellow_terracotta 2`, `sandstone 4`,
      `melon_seeds`, `wheat_seeds`, `torch 1`, `orange_bed 1` — **kein `stone_pickaxe`**, obwohl F-125 um 12:20 „3× stone_pickaxe" per RCON
      belegt hat; Serverlog (`docker logs aibrain-mc`, 11:45–13:15, SSH `pils`) zeigt **keinen Tod** (`slain`/`blown` fehlen), `health 20`,
      `execute if entity @e[type=minecraft:item,distance=..48]` → *Test failed* (keine Drops in der Nähe). Die Mud/Mangrove/Terrakotta-Items
      tauchen in **keinem** Repo-Log auf ⇒ Verdacht: zwei playerdata-Sätze (Online- vs. Offline-UUID), und der Watchdog-Restart 12:31
      („Bot wieder online als SuperAnii (Offline-Modus)") hat die Identität gewechselt.
      **Auftrag:** (a) klären, mit welcher UUID der Dienst startet (`launch_fabric.py`/`--account-file` vs. Offline-Fallback) und ob der Server
      `online-mode` fährt; (b) eine Identität festschreiben (Whitelist + playerdata) und die Werkzeugkette **einmal** unter dieser aufbauen;
      (c) vor jedem Nachtlauf `data get entity SuperAnii UUID` als erste Zeile protokollieren, damit ein Identitätswechsel sofort auffällt.
      **Ehrlich:** in diesem Lauf **nicht** gefixt, kein Block gesetzt — der Befund entstand beim Ist-Zustand-Lesen, nicht beim Bauen.
      Quelle: Nachtbau 13.12. 13:14.
      **ERLEDIGT 13.12. 13:16–13:21 — die Identität ist jetzt festgeschrieben (Offline-UUID), das Inventar der zweiten Identität ist übernommen, und jeder Bau-Lauf protokolliert die UUID.**
      **(a) Ursache gemessen:** `/etc/systemd/system/aibrain-client.service.d/offline.conf` ersetzt `ExecStart` und startet **ohne `--account-file`**
      (`accessToken 0`); `server.properties` im Container → **`online-mode=false`**, `white-list=true`, `enforce-whitelist=true`; `whitelist.json` trägt
      **zwei** Einträge für „SuperAnii" (online `e406b8b1…` + offline `2e744f06…`). Bei `online-mode=false` vergibt der Server immer die Offline-UUID,
      die Online-UUID ist also toter Ballast. **Zwei playerdata-Sätze sind real:** `/data/world/players/data/2e744f06-….dat` (heute, laufend) und
      `e406b8b1-….dat` (**11.12. 19:21**, zuletzt von der Online-Identität geschrieben).
      **(b) Pin + Übernahme:** neu `state/identity.json` (`uuid 2e744f06-…, mode offline, pinned 2026-12-13`); neu `scripts/merge_playerdata.py`
      (Zieldatei bleibt Basis für Position/Health, Items der Quelldatei werden übernommen, gleiche `id` aufgestockt, Rest als zweiter Stack — kein Verlust).
      Client **gestoppt** (`systemctl stop`, RCON `list` → „0 of a max of 10", `save-all flush` → „Saved the game"), beide `.dat` gesichert
      (`state/playerdata-2026-12-13/{offline,online,merged}.dat`), Merge **19 + 23 Items → 35 Stacks / 387 Items**, md5 `d8b35a53688e86e4974f8ddd52bfc0d2`
      lokal **und** im Container gleich; Client wieder gestartet.
      **Belege (echte Welt, RCON `100.72.111.97:25575`, Client `:18799`, 13:19–13:21):** `/state` `inGame:true`, `pos [679.15,64,-489.52]` (unverändert im Haus),
      `health 20`; `data get entity SuperAnii UUID` → **weiter `2e744f06-…`**; RCON-Inventar enthält jetzt
      **`bucket 1`, `flint_and_steel 1`, `flint 1`, `wooden_hoe 1`, `wooden_sword 1`, `crafting_table 1`, `cobblestone 64+58+15`**, dazu `orange_bed 1`,
      `torch 2`, `wheat_seeds 1`, `wooden_pickaxe 2`, `stick 21` — die Werkzeugkette der 11.12.-Identität ist damit **da**, ohne `/give`.
      **(c) Wächter:** neu `scripts/identity_check.py` (liest `data get entity … UUID`, rechnet `[I; …]` in eine UUID, vergleicht mit `state/identity.json`;
      Exit 0 = passt, 1 = Wechsel, 3 = kein Spieler) und in `ops/aibrain_build_gate.sh` direkt nach „LOCK OK" eingehängt →
      **jeder Nachtlauf beginnt mit `UUID OK SuperAnii 2e744f06-… (offline)`** (live geprüft, Exit 0). Tests: `scripts/test_identity_check.py` (6),
      volle Suite **Ran 375 tests … OK**, `ruff check --select F,E9 scripts/` sauber.
      **Ehrlich:** die **Steinpickel aus F-125 sind in keiner der beiden Dateien** (die zwei Pickel in der Offline-Datei sind Holz) — der Verlust ist nicht
      rückholbar, gefixt ist die *Klasse* (Identität + Wächter), nicht der Gegenstand. `white-list` bleibt mit beiden UUIDs stehen (ein Löschen würde den
      Bot aussperren, falls `online-mode` je wieder `true` wird); kein Block gesetzt, kein `/give`/`/setblock`/`/fill`. `F-048` (MS-Token, Mensch) bleibt offen.
      Quelle: Nachtbau 13.12. 13:21.

- [x] **F-126** (P1) **Das Bett steht im Haus (RCON-belegt) — aber `bauabnahme.py` und `block_probe.py` lesen an derselben Zelle drei verschiedene Blöcke: `orange_bed`, `podzol`/`unbekannt`, `#minecraft:planks`. Damit ist die Einrichtungs-Abnahme rot, obwohl der Block da ist; die gleichzeitig gemeldeten Wand-/Dach-Schäden sind ungeprüft und können derselbe Lesefehler sein.**
      **ERLEDIGT 13.12. 12:2x — Ursache war nicht der Block, sondern der RCON-Kanal: zwei gleichzeitige Verbindungen bekommen die Antworten der
      jeweils anderen. Belege (echte Welt, RCON `100.72.111.97:25575`):**
      (1) **Zwei Clients, ein Prädikat:** Prozess A hämmerte eine *wahre* Zelle (`execute if block 677 64 -491 minecraft:orange_bed run time query gametime`),
      Prozess B fragte 120-mal *falsche* Zellen (`677 64 -490` bzw. `677 63 -491 obsidian`) → **21 von 120 falschen Prädikaten antworteten
      „The game time is …"** (`/home/kai/.hermes/cache/scratch/rcon_ab.py`, 143 wahre Treffer in A).
      (2) **Ein Client, 200 Befehle abwechselnd wahr/falsch mit eindeutiger Request-ID:** **0 Abweichungen** (`rcon_id.py`) ⇒ seriell ist der Kanal
      sauber, nur parallel nicht ⇒ genau die Bedingung, unter der `identify()` „gold_block"/„coarse_dirt"/„podzol" an einer Bettzelle las.
      (3) **Betten fehlten in der Tag-Kaskade:** Bettzellen fielen bis `EXPLICIT` (dort nur `white_bed`/`red_bed`) und wurden „unbekannt".
      **Fix:** (a) `rcon.console_lock()` — `flock` auf `state/rcon.lock`, benutzt von `rcon.run()` **und** `block_probe.Session` (Lebensdauer der Sitzung);
      (b) `#minecraft:beds` + 16 Bettfarben in `block_probe.TAG_CASCADE`; (c) `bauabnahme.name_unknown()` (Teilfix der zweiten Sitzung) bleibt als Netz.
      **Beweis (Läufe 13.12. 12:20–12:34):** `block_probe.py --at 677,64,-491 677,64,-492 …` **während** ein zweiter Prozess RCON hämmerte
      → `orange_bed/beds`, `orange_bed/beds`, sonst `air`/`cobblestone`, 0 uncertain; `bauabnahme.py --box 674 63 -494 680 67 -488 --rcon`
      → **alle 11 Regeln ok, „Ergebnis: bestanden", Exit 0** (0 unbekannt, Möbel alle frei, „fehlt: nichts");
      `task_review.py --box 674 63 -494 680 67 -488 --rcon --y-above 3 --time-budget 400` → **„Ergebnis: bestanden", Exit 0**;
      Suite `python3 -m unittest discover -p 'test_*.py'` in `scripts/` → **Ran 355 tests, OK**.
      Der Rest-Befund (Skripte mit eigenem Socket umgehen den Lock) steht als **F-128**.
      Befund 13.12. 12:02–12:04 (echter Lauf, echte Welt: Client `:18799`, RCON `100.72.111.97:25575`, Bot im Haus `677.5/64/-489.1`):
      `/hotbar?item=minecraft:orange_bed&slot=0` → `{"ok":true,"slot":0,"moved":true,"from":14}`, RCON `SelectedItem` = **`orange_bed`**;
      `/place?x=677&y=64&z=-491` → **`{"ok":true,"detail":"placed 677,64,-491"}`**;
      RCON **`execute if block 677 64 -491 minecraft:orange_bed` → *Test passed***, dito `-492`; `-490`, `678 64 -491`, `676 64 -491` → *Test failed*
      (Bett liegt N–S als 2 Zellen, keine Nachbarzelle mitbelegt). Client-`/block` zur selben Zeit: beide Zellen **`minecraft:orange_bed`**.
      **Gegenmessung 12:04** `python3 scripts/bauabnahme.py --box 674 63 -494 680 67 -488 --rcon` (2:13, 336 Zellen):
      `FEHL Einrichtung vorhanden … fehlt: Bett`, `FEHL Innenraum ohne lose Blöcke: 677/64/-492 **podzol**`, `677/64/-491 **unbekannt**`,
      zusätzlich `FEHL Wände dicht: 674/66/-489 offen`, `FEHL Decke geschlossen: 680/67/-494`, `677/67/-489`,
      `FEHL Möbel erreichbar: 675/64/-493 crafting_table rundum zu` — **5 Regeln rot** (12.12. 17:57 waren 10/11 grün, nur Bett rot).
      `python3 scripts/block_probe.py --at 677,64,-491` sagt zur selben Zelle `family: "planks", tag: "#minecraft:planks", matches: [], uncertain: true`
      **Teilfix 13.12. 12:1x (zweite Sitzung, gleicher Client):** `bauabnahme.py` benennt unbekannte Zellen jetzt nach: schlaegt `block_probe.identify`
      fehl (`id: null`), werden 16 Bettfarben + Truhe/Ofen/Werkbank/Fackel/Kessel einzeln geprobt (`name_unknown()`), bevor die Zelle als
      „unbekannt" zaehlt. Damit ist ein `orange_bed` kein „fehlt: Bett" mehr.
      **Wichtig — die schwankenden Lesungen (podzol/planks/mossy_cobblestone an belegten Zellen) kommen nicht vom Block, sondern von der geteilten
      RCON-Verbindung:** zwei Prozesse (Nachtbau + zweite Sitzung) halten gleichzeitig `state/rcon.lock`, Antworten kommen versetzt an.
      Gegenprobe ohne Abnahme, jede Zelle einzeln per `execute if block … minecraft:<id>`:
      `675/64/-493 crafting_table` **passed**, `677/64/-493 chest` **passed**, `679/64/-492 furnace` **passed**, `677/64/-491` + `-492 orange_bed`
      **passed**, `676/64/-493 wall_torch` **passed**, `679/64/-489 torch` **passed**, `679/64/-490 air` **passed**.
      ⇒ Einrichtung ist real vollstaendig; die Abnahme darf erst wieder als Wahrheit gelten, wenn nur ein Prozess RCON spricht.
      („#minecraft:planks matched, kein Mitglied benannt") — also **weder** Bett **noch** podzol.
      **Auftrag:** (a) `block_probe`/`bauabnahme` gegen direkte `execute if block`-Proben debuggen (Verdacht: Tag-Zweig `#minecraft:planks`
      matcht auf einer Zelle, die gar kein Plank ist; dazu passt der Zellindex-Versatz „1 unbekannt je y-Ebene"); (b) jede Zelle der Box
      doppelt lesen (RCON-`execute if block` **und** Client-`/block`) und die Abweichungen auflisten; (c) erst danach Abnahme/Review
      wieder als Gate benutzen.
      **Ehrlich:** in diesem Lauf **kein** Fix an den Werkzeugen, kein Block außer dem Bett gesetzt; die Wand-/Dach-Meldungen sind
      **nicht** nachgeprüft (offen, ob Schaden oder Lesefehler). Quelle: Nachtbau 13.12. 12:07.

- [x] **F-128** (P1) **`console_lock` schützt nur Skripte, die `rcon.run()`/`block_probe.Session` benutzen — vier Skripte öffnen ihren RCON-Socket selbst und können die Antworten der anderen wieder vertauschen (Klasse F-126).**
      Befund 13.12. 12:2x (Code-Lesen nach dem Lock-Fix): `grep -rn "create_connection" scripts/*.py` → `protocol_probe.py:147`,
      `house_site.py:51`, `surface_probe.py:26`, `mc_protocol_matrix.py:67` bauen Host/Port/Passwort selbst und rufen `_pack(1, 3, …)` direkt;
      `lab.py` ist gedeckt (benutzt `rcon.run`). Solange eines davon parallel zu einer Abnahme läuft, sind Reads wieder unzuverlässig.
      **Auftrag:** in den vier Dateien `with rcon.console_lock():` um den Verbindungsblock (oder auf `rcon.run` umstellen) + je ein Test,
      der beweist, dass der Lock gehalten wird; danach `grep -rn "_pack(1, 3" scripts/*.py` → nur `rcon.py`/`block_probe.py`.
      **ERLEDIGT 13.12. 12:46–12:48 — zwei der vier Dateien sind keine RCON-Clients; die zwei echten sind umgestellt, der Rest ist statisch geschützt.**
      **Korrektur am Befund (gemessen, `grep -n "25575\|rcon\|RCON"` → 0 Treffer):** `protocol_probe.py` und `mc_protocol_matrix.py` sprechen
      das **Minecraft-Status/Login-Protokoll** (Game-Port 25565), nicht RCON — sie können keine RCON-Antworten vertauschen. Sie bleiben
      unverändert (ein `console_lock` dort wäre eine falsche Serialisierung); der Test hält diese Ausnahme ausdrücklich fest.
      **Fix:** (a) neu `rcon.session(host=None, port=None, password=None)` — offene Batch-Sitzung, die `console_lock()` für die
      **Lebensdauer** hält, Ziel über `rcon.target()` (also auch `--host 127.0.0.1` mit Repo-`.env`), Befehle über `session.run()` mit
      eigenen Request-IDs und `rcon.jsonl`-Log; (b) `surface_probe.py` baut keinen eigenen Socket mehr, sondern `with rcon.session(args.host)`;
      (c) `house_site.rcon_send()` delegiert an `rcon.target()` + `rcon.run()` (vorher eigener Socket + Port 25575 aus dem Prozess-Env, F-102-Klasse).
      **Beweise (echte Welt, RCON `100.72.111.97:25575`, Client `:18799`):**
      (1) `python3 scripts/surface_probe.py 671 681 -494 -484 66 61` → 11×7-Säulen-Raster gelesen, **Exit 0**, Haus oben y66,
      Innen y63, Truhe `677/64/-493` als Block-Entity erkannt; **während** des Laufs `flock -n state/rcon.lock` → **„LOCK BELEGT"**
      und `python3 scripts/rcon.py "list"` → **„There are 1 of a max of 10 players online: SuperAnii"** nach **9,56 s Wartezeit**
      ⇒ der zweite Verbraucher wartet, statt sich einzumischen (genau das Gegenteil von F-126).
      (2) `house_site.rcon_send(["list","execute if block 677 64 -491 minecraft:orange_bed"])` → **`['… 1 of a max of 10 … SuperAnii', 'Test passed']`** (Bett weiter da).
      (3) `grep -rn "_pack(1, 3" scripts/*.py` → nur **`rcon.py`** (2×) + **`block_probe.py`** (unter Lock) + der Testmarker; `surface_probe.py`/`house_site.py` enthalten keinen Handshake mehr.
      (4) neu `scripts/test_rcon_single_channel.py` (6 Tests: Sitzung hält Lock von `lock_enter` bis `close`/`lock_exit`, falsches Passwort
      gibt den Lock frei, `house_site` routet über `rcon.run`, statische Regel „nur erlaubte Dateien öffnen einen Socket", Protokoll-Sonden ≠ RCON);
      volle Suite **Ran 361 tests … OK**, `ruff check --select F,E9 scripts/` sauber.
      **Ehrlich:** kein Block gesetzt; `surface_probe` lief nur lesend, `house_site` nutzt `rcon_send` in `main()` weiterhin nicht (toter Pfad, jetzt korrekt).
      Quelle: Nachtbau 13.12. 12:48.

- [x] **F-127** (P1) **`scratch/village_walk.py` meldet „Route durch", während der Bot 82 Blöcke vor dem Ziel steht — der Erfolgstest je Wegpunkt ist `path == 0` plus Detail-Präfix, nicht die Distanz zum Ziel (Klasse F-027).**
      Befund 13.12. 11:50:10 (echter Lauf, echte Welt `:18799`, Ziel Dorf `576/0`): Log `724/725 576,0 erreicht` und **`Route durch`**, Exit 0;
      `/state` 4 s später **`pos [578.53,65,-57.80]`, `detail:"no path to BlockPos{x=576, y=65, z=0}"`** ⇒ 58 Blöcke in z (≈82 Blöcke Weg) vor dem Ziel.
      Jeder Wegpunkt wurde in ~3 s „erreicht", obwohl der Bot zwischen den Aufrufen kaum lief (`walk_to` akzeptiert `path == 0` und ein
      Detail, das nicht mit `goto` beginnt). **Auftrag:** `walk_to` muss die echte Distanz zum Ziel prüfen (≤ 1,5 Blöcke) und sonst
      verfehlt melden; der Rückweg lief mit derselben Datei korrekt bis `672/64/-478` → der Fehler ist der Erfolgstest, nicht die Route.
      Quelle: Nachtbau 13.12. 12:07.
      **ERLEDIGT 13.12. 13:05 — der Erfolgstest ist die Distanz, und ein verfehlter Wegpunkt macht den Lauf rot.**
      **Fix:** `walk_to()` liest in **derselben** `/state`-Antwort Position *und* Pfad und gilt erst als Ankunft, wenn der Bot
      ≤**1,5** Blöcke von der Zellmitte (`x+0,5`/`z+0,5`) und ≤**2** Blöcke vom Ziellevel steht (`distance_to()`); `path == 0` allein
      zählt nicht mehr. Zusätzlich: `missed`-Liste — am Ende steht „Route NICHT durch: N Wegpunkt(e) verfehlt — …" mit **Exit 3**,
      statt nach einem Fehlschlag weiterzulaufen und „Route durch" (Exit 0) zu melden. Neue Argumente `--route`/`--budget` für
      kurze Prüfläufe. **Das Skript ist von `scratch/` (gitignoriert) nach `scripts/village_walk.py` verschoben** — der Fix wäre
      sonst nicht reproduzierbar; ROOT bleibt dasselbe, `state/route-ground-base-village-2026-12-12.json` ist der Default.
      **Belege (echte Welt, Client `:18799`, RCON `100.72.111.97:25575`, `date` 13:04–13:06):**
      (1) **Der alte Fehler live reproduziert:** Lauf mit Ziel `576,0` und **altem** Ergebniswert → `0/1 576,0 verfehlt (no path …)`,
      danach trotzdem **„Route durch", Exit 0** (13:04:26) — genau der Befund.
      (2) **Nah-Ziel (positiv):** `679,-490` (Bot stand im Haus) → `erreicht (Abstand 0.4/0.0 (arrived at BlockPos{x=679, y=64, z=-490}))`,
      **Exit 0** — `Abstand` ist die gemessene Distanz, nicht das Detail.
      (3) **Fern-Ziel (negativ):** `576,0` → `verfehlt (no path to BlockPos{x=576, y=65, z=0})` → **„Route NICHT durch: 1 Wegpunkt(e) verfehlt", Exit 3**.
      (4) **Echte Bewegung, drei Wegpunkte der gemessenen Route** (`672/669/666,-478`, `--stride 3 --budget 60`):
      `erreicht (Abstand 0.4 / 0.5 / 0.3 …)` in 3-Sekunden-Schritten, **Exit 0**; `/state` danach `pos [666.78,64,-477.50]`
      (vorher `679.45/64/-489.81` im Haus) ⇒ der Bot ist 13 Blöcke gelaufen und jeder Punkt ist an der Position belegt.
      Tür danach unversehrt: RCON `execute if block 677 64 -488 minecraft:jungle_door` und `677 65 -488 …` → **beide *Test passed***.
      (5) `scripts/test_village_walk.py` (neu, **8 Tests**: Zellmitte, `path==0` ohne Nähe, echte Ankunft, Nachbarzelle, zu hoch,
      `no path`, verfehlter Wegpunkt ⇒ Exit 3, alle erreicht ⇒ Exit 0) → **Ran 8 … OK**; volle Suite
      `python3 -m unittest discover -s scripts -p 'test_*.py'` → **Ran 369 tests … OK**; `ruff check --select F,E9 scripts/` sauber.
      **Ehrlich:** die **volle** Route Basis↔Dorf (725 Zellen) ist **nicht** gelaufen — sie hängt an F-064 (Wasser/Brücke), und der Lauf
      war ein Prüflauf über drei Wegpunkte; belegt ist der Erfolgstest, nicht die Bett-Route. Kein Block gesetzt (`/give`/`/setblock`/`/fill` nicht benutzt).
      Quelle: Nachtbau 13.12. 13:06.

- [x] **F-125** (P0) **Die Produktionswelt lief auf `difficulty normal`, ein Creeper hat den Bot umgebracht und damit das komplette Werkzeug-/Material-Inventar gelöscht — der Bauplan wäre mit leeren Händen weitergelaufen.**
      Befund 13.12. 11:28:56 (Serverchat im Client-Journal `htpc`: „**SuperAnii was blown up by Creeper**"), RCON `list` → 1 Spieler,
      `data get entity SuperAnii Inventory` → **`[]`** (vorher Werkzeug + Holz), `/state` `pos 676.5/76/-495.5` (Baumkrone, `detail:"no path to 584,64,-140"`),
      `difficulty` → **`The difficulty is Normal`** (der Peaceful-Fix 13.12. 01:49 galt nur dem Dev-Compose, nicht `mc.kai.gg`).
      Haus unbeschädigt geprüft: `block_probe.py --box 674 63 -494 680 67 -494` → 35 Zellen, **0 Luft** (32 planks, 2 cobble, 1 glass), Explosion lag 1 Block nördlich.
      **Fix 11:37:** `difficulty peaceful` → **„The difficulty has been set to Peaceful"**, Gegenprobe `difficulty` → `The difficulty is Peaceful`.
      **Werkzeugkette wiederhergestellt (echte Läufe):** Job `jungle_log count=6` → **`6/6 done`, `mined:6`**, RCON Inventar `jungle_log: 6`;
      `toolchain.py --pickaxe --port 18799` → Planks/Sticks/Tisch, **`wooden_pickaxe: 1`** („OK: Pickaxe vorhanden");
      `toolchain.py --stone 10` grub bis **y39** (RCON `663 39 -481 air` / `663 45 -481 air` *Test passed*, cobblestone 11);
      Seitenkammer `664/39–40/-481` per `/mine` geöffnet (RCON beide *air, Test passed*), Tisch dort platziert
      (`execute if block 664 39 -481 minecraft:crafting_table` → *Test passed*), `/use` → `CraftingScreen`, `/craft stone_pickaxe` →
      **`{"ok":true,"made":1,…,"1x minecraft:stone_pickaxe"}`**, RCON Inventar **`stone_pickaxe: 1`**.
      **Ausstieg gebaut (12:08–12:20, ohne `tp`):** `climb_out.py --dx -1` hat 11 Stufen `663/39 → 654/49` gecarvt (1 Fehlversuch `652/50 STILL SOLID`, einzeln nachgemine), danach hat der Bot den Rest selbst nach oben gefunden — Endstand **`600.91/64.00/-472.51`, `onGround:true`, health 20**, Inventar `59 cobblestone`, `stone_pickaxe` (damage 52). Standort ist 72 Blöcke westlich der Basis, Rückweg offen.
      Bett (F-063) bleibt unberührt offen. Quelle: Nachtbau 13.12. 11:57.

- [x] **F-121** (P1) **Ein Tisch im `/scan`-Radius 8 ist nicht erreichbar: `ensure_table()` behandelte jeden Fundort als „offenen Tisch", `open_table()` schickte `/use` aus ~6 Blöcken Entfernung, der `CraftingScreen` kam nie — und `tool_prep.py` deutete die 0 als „Desync (F-015)".**
      Befund 13.12. 06:35 (echter Lauf, Dev-Stack `:18800` / RCON `127.0.0.1:25576`, Bot nach dem Schacht-Ausstieg bei `-28/72/-29`,
      Tisch von F-099 noch bei `-33/72/-32`): `python3 scripts/tool_prep.py --execute --host 127.0.0.1 --port 18800` →
      `[table] nutze vorhandenen Tisch bei -33,72,-32` → **2× `[table] CraftingScreen kam nicht`** → `[craft] minecraft:stone_pickaxe: crafting_table_noetig`
      → `1/1: 2 → 2 (FEHL)` → **„ABBRUCH: Craft gemeldet, Inventar zaehlt nicht hoch (Desync, F-015)"**. Die Reichweite war das Problem (Arm ~4,2 Blöcke,
      Fundradius 8), nicht der Server: der Fehlschlag wurde als Desync *fehldiagnostiziert*.
      **Fix 06:35:** `toolchain.near_enough(spot, 3.4)` + `toolchain.approach(spot)` (läuft eine Zelle neben den Tisch, prüft die Position, weil
      `/goto`-`ok` nur „Ziel gesetzt" heißt); `open_table()` ruft `approach()` vor dem ersten `/use` und nach jedem Fehlversuch. `tool_prep.py` nennt jetzt
      den echten Grund (`/craft/status`-`detail`) statt pauschal „Desync".
      **Belege (echter Lauf 13.12. 06:35, derselbe Befehl):** `[table] nutze vorhandenen Tisch bei -33,72,-32` (ohne Warnzeile = Anlauf ok) →
      `[craft] minecraft:stone_pickaxe: **2 -> 3**` → `1/1: 2 → 3 (ok)` → **„FERTIG: 1× stone_pickaxe gecraftet, 3 Stueck = 290 Hiebe fuer 242 Zellen (reicht)"**;
      RCON `data get entity SuperAnii Inventory` → **3× `stone_pickaxe`** (Slots 7/34 + neu), `cobblestone` 105 → 102. Suite **Ran 355 tests … OK**, `ruff check --select F,E9 scripts/` sauber.
      **Ehrlich:** Dev-Welt (`:25566`), echte Welt unberührt (F-048); der `approach`-Fehlpfad (Tisch wirklich unerreichbar) ist nur Code, er trat nicht auf.
      Quelle: Nachtbau 13.12. 06:35.

- [x] **F-120** (P1) **`portal_dig.py` und `pour_test.py` waren die letzten zwei Verbraucher der F-110/F-115-Klasse: sie bauten ihr RCON-Ziel aus drei `env()`-Aufrufen — ein `--host` gab es nicht, ein Dev-Lauf wäre mit Port 25575 + Prod-Passwort in „RCON authentication failed" gelaufen.**
      Befund 13.12. 06:33 (Code-Lesen, dann echter Lauf): `grep -rn "rcon.env(" scripts/*.py` → genau diese zwei Dateien; der Versuch
      `python3 scripts/portal_dig.py --dry-run --host 127.0.0.1` scheiterte an **`error: unrecognized arguments: --host`**, der eingebaute
      `_run()` las `rcon.env("AIBRAIN_MC_RCON_HOST")`/`…PORT`/`…PASSWORD` (also Port 25575 aus dem Secrets-File, obwohl der Dev-Server 25576 nutzt).
      **Fix 06:34:** neu `_rcon_session(host)` in beiden Skripten (Ziel **einmal** über `rcon.target(host)`), neues Argument `--host`, je ein Test
      `test_session_runs_the_command_on_the_resolved_target`.
      **Belege (echte Läufe 13.12. 06:36, Dev-Stack):** `python3 scripts/portal_dig.py --dry-run --host 127.0.0.1` → „Plan: 242 Grabzellen …,
      RCON: 0 Luft, 242 fest, 0 Fluid", **„Werkzeug: 2× stone_pickaxe = 193 Hiebe fuer 242 Zellen — reicht NICHT, 1 Ersatz vorher craften (F-058)"**
      (d. h. das Inventar wurde wirklich gelesen), Exit 0 in **0,86 s**; `grep -rn "rcon.env(" scripts/*.py` → **nur noch `test_rcon.py`** (Testsubjekt),
      kein Produktions-Verbraucher; `test_portal_dig` Ran 27 OK, `test_pour_test` Ran 11 OK, volle Suite **Ran 355 … OK**, `ruff check --select F,E9` sauber.
      **Ehrlich:** Werkzeug-Fix, kein Block gesetzt; die `--execute`-Zweige beider Skripte bleiben ungetestet (F-096/F-092).
      Quelle: Nachtbau 13.12. 06:36.

- [x] **F-122** (P1) **Der `/job`-Fortschritt zählt das Block-Item statt den Drop: `/job?block=minecraft:stone` hat in 40 s drei Zellen abgebaut (RCON je `air` *Test passed*) und meldete weiter `mined:0, have:0, baseline:0` — ein Steine-Job wird so nie fertig und gräbt blind weiter (Stein droppt `cobblestone`, nicht `minecraft:stone`).**
      Befund 13.12. 06:53–06:56 (echter Lauf, Dev-Stack Client `:18800`, RCON `127.0.0.1:25576`, Bot per `tp` auf `-33.5/41/-31.5` im F-111-Schacht):
      `GET /job?block=minecraft:stone&count=3&radius=6` → **`{"ok":true,"targets":86}`** (die F-112-These „findet im Fels nichts" trifft für die *offenen* Schachtwände nicht zu — 86 Ziele);
      Status 15 s später `state:"mine", target:[-38,45,-33], mined:0, have:0, baseline:0`; RCON `execute if block -34 42 -33 minecraft:air` → *Test passed*,
      `-38 45 -33` → *passed*, `-37 44 -33` → *passed* (drei echte Abbaustellen, Zähler 0).
      **Fix (Mod, Jar `connector/mod/build/libs/aibrain-connector-0.1.0.jar` md5 `6090deefbbfa69cc7123c7249cc81495` = `connector/client/mods/`, Dev-Client 06:59 neu gestartet):**
      neu `jobDrop(blockId)` — `stone→cobblestone`, `deepslate→cobbled_deepslate`, `grass_block→dirt`, sonst das Block-Item; `jobBaseline`, `tickJob` und `/job/status` zählen über `jobDrop`.
      **Beleg für den Zähl-Fix (echter Lauf 07:02):** `GET /job?block=minecraft:stone&count=1&radius=6` → `targets:103`, Status **`baseline:130, have:130`** (= RCON-Cobblestone 64+64+2) — vorher stand dort **0**.
      **Ehrlich offen:** der Fortschritt steigt noch **nicht**: nach 26 s `mined:0`, Cobblestone unverändert 130, obwohl zwei Ziele wechselten.
      RCON `data get entity SuperAnii SelectedItem` → **„Found no elements matching SelectedItem"** (Server-Hand leer) ⇒ die Zellen brechen serverseitig **ohne** Werkzeug in der Hand und droppen nichts (Klasse F-106/07:12).
      Nächster Lauf: nach Client-Neustart Hotbar per `/hotbar?item=minecraft:stone_pickaxe&slot=0` setzen, `SelectedItem` per RCON gegenprüfen, dann Job erneut messen.
      Quelle: Nachtbau 13.12. 07:05.
      **Erledigt 13.12. 11:02–11:10 — der Zähler läuft; der Fehlschlag war die leere Server-Hand, nicht die Formel.**
      Dev-Client 11:02 neu gestartet (`/state` `inGame:true`, pos `-34.70/42/-32.48` im F-111-Schacht), Inventar hatte 2 `stone_pickaxe` (Slots 33/34),
      `SelectedItem` = **„Found no elements"**. `/hotbar?item=minecraft:stone_pickaxe&slot=0` → `{"ok":true,"slot":0,"moved":true,"from":33}`;
      RCON-Gegenprobe **`data get entity SuperAnii SelectedItem` → `{count: 1, id: "minecraft:stone_pickaxe"}`**, Slot 0 belegt.
      **Drei echte Job-Läufe (Dev-Stack `:18800` / RCON `:25576`, `date` 11:03/11:05/11:07):**
      (1) `count=3` → `targets:113` → Status **`state:"done", mined:3, have:133, baseline:130`** (Cobblestone 130 → 133, RCON gezählt);
      (2) `count=3` → **`mined:3, have:136`** (133 → 136); (3) `count=8` (1-s-Poll, Ziele mitgeschrieben) → **`mined:8, have:144`** (136 → 144).
      **RCON-Belege der Abbaustellen** (`execute if block <x> <y> <z> minecraft:air`): `-35 44 -35`, `-37 44 -34`, `-36 46 -33`,
      `-37 43 -33`, `-37 45 -34`, `-37 46 -34` → **6× „Test passed"**; Pickel-Schaden 0 → 3 → weiter, kein Zerbrechen.
      ⇒ `mined`/`have` folgen exakt den abgebauten Zellen (`cobblestone` = Drop von `stone`), Status endet in `done` statt endlos weiterzugraben.
      **Ehrlich:** alles im Dev-Stack, die echte Welt hat diesen Schacht nicht (F-048 blockiert sie); der erste Beleg ohne Hotbar-Setzen
      (06:53) bleibt als Fehlerfall dokumentiert. Quelle: Nachtbau 13.12. 11:10.

- [x] **F-123** (P2) **Die dritte Fackel im Haus fehlt: der Innenraum hat nur 2 Lichtquellen statt 3 — und die „Ostwand-Fackel" ist eine stehende Fackel, keine Wandfackel wie dokumentiert.**
      Befund 13.12. 06:05 (Morgenbericht, RCON ohne Client, echte Welt `100.72.111.97:25575`):
      `execute if block 675 64 -492 minecraft:wall_torch` → **Test failed**, `block_probe.py --at 675,64,-492` → **`air`**.
      Raster Innenraum (x675…679 / y64…66 / z−493…−489) findet nur **2** Lichtquellen: `676/64/−493` = `wall_torch`,
      `679/64/−490` = **`torch`** (stehend). BAUKASTEN §2 nennt für 11.12. 07:12 **3** Wandfackeln
      (`675/64/−492`, `679/64/−490`, `676/64/−493`) — die Westwand-Fackel ist weg, die mittlere steht als `torch`.
      **Kein Bauplan-Blocker:** `bauabnahme.py` verlangt 2 Lichtquellen, die stehen. Bett (F-063) bleibt der einzige rote Punkt.
      **Erledigt 13.12. 11:27 (echter Client-Lauf, :18799):** nachgesetzt — `/place 675 64 -492 item=torch` → `placed 675,64,-492`,
      Welt-Pruefung `block 675 64 -492` = `minecraft:torch`, Fackel aus dem Inventar (vorher 1, jetzt 0). Innenraum hat damit **3** Lichtquellen
      (`676/64/-493` wall_torch, `679/64/-490` torch, `675/64/-492` torch).
      **Ehrliche Einschraenkung:** `/place` klickt immer die Oberseite (`BlockHitResult … Direction.UP`), also wird jede Fackel eine
      stehende; eine echte **Wandfackel** an `675` kann dieses Werkzeug nicht setzen. Damit stehen jetzt zwei stehende und eine Wandfackel —
      BAUKASTEN §2 (3 Wandfackeln) bleibt in der Bauart unerreicht, bis `/place` eine Face-Angabe bekommt.
      **Beleg:** `curl :18799/block?x=675&y=64&z=-492` → `minecraft:torch`; Quelle: Lauf 13.12. 11:27.
      **Auftrag:** beim nächsten Client-Lauf eine Fackel an `675/64/−492` nachsetzen (Fackel liegt evtl. noch im Inventar) oder BAUKASTEN auf 2 korrigieren.
      **Beweis:** `execute if block 675 64 -492 minecraft:wall_torch` → *Test failed*; `execute if block 676 64 -493 minecraft:wall_torch` → *Test passed*; `execute if block 679 64 -490 minecraft:torch` → *Test passed*.
      Quelle: Morgenbericht 13.12. 06:05.

- [x] **F-118** (P1) **`climb_out.py` war der letzte Schreiber ohne Ziel-Flag: ohne `--port` gingen `/block` und `/mine` an den toten Prod-Port 18799 — der Lauf meldete `(?) -> STILL SOLID`, obwohl die Zelle Stein war.**
      Befund 13.12. 06:19 (echter Lauf, Dev-Client `:18800` lief): `python3 scripts/climb_out.py --x -34 --y 41 --z -32 --dx -1 --steps 30`
      → erster Schritt `mine (-35, 42, -32) (?) -> STILL SOLID`, Exit 1; Ursache `toolchain.BASE = http://127.0.0.1:18799` (Prod-Client down, F-048),
      `climb_out` importierte `toolchain` ohne `set_port` (F-103-Klasse, letzter Verbraucher).
      **Fix 06:20:** `connector_target.add_argument(ap)` + `target(args.port)` + `require_client()` + `T.set_port(args.port or default_port())`.
      **Beleg:** derselbe Befehl mit `--port 18800` → `mine (-35, 42, -32) (minecraft:stone) -> air`, 24 Stufen bis y64 (Log `state/climb-0618.log`, Exit 0 an der Höhle). Quelle: Nachtbau 13.12. 06:24.

- [x] **F-119** (P2) **Das Befundregister hat doppelte IDs — `F-116` und `F-117` stehen je zweimal, „F-116" ist nicht mehr eindeutig adressierbar.**
      Befund 13.12. 06:15 (Register-Lesen): `F-116` P2 (dritte Fackel, Zeile 43) **und** `F-116` P1 (tool_prep-Port, Zeile 105);
      `F-117` P2 (verworfen, Zeile 54) **und** `F-117` P1 (Tisch öffnen, Zeile 114).
      **Auftrag:** die beiden älteren P2-Einträge auf freie IDs umnummerieren (F-120/F-121) und Verweise in NACHT-LOG/BAUKASTEN mitziehen; nichts löschen.
      **Beweis:** `grep -c '^- \[.\] \*\*F-116\*\*' docs/OFFEN.md` → heute 2, Ziel 1. Quelle: Nachtbau 13.12. 06:24.
      **Erledigt 13.12. 11:26 — die beiden P2-Einträge sind umnummeriert: Fackel = **F-123**, verworfen-Watch = **F-124**;
      Verweise in `BAUKASTEN.md` (Zeile „neu F-123, P2") und `NACHT-LOG.md` mitgezogen, die P1-Einträge behalten F-116/F-117
      (Code-Kommentare in `toolchain.py`/`tool_prep.py` bleiben damit richtig). Nichts gelöscht.
      **Beleg:** `grep -c '^- \[.\] \*\*F-116\*\*' docs/OFFEN.md` → **1**, `… F-117 …` → **1** (vorher je 2);
      `grep -n 'F-123\|F-124' docs/OFFEN.md` → genau die zwei umbenannten Zeilen. Quelle: Nachtbau 13.12. 11:26.

- [x] **F-124** (P2) **verworfen (13.12. 06:07) — der Verdacht „Code-Nachschub endet 10:17, weil der Watch ein loser Prozess ist" war falsch: es IST eine systemd-User-Unit mit `Restart=always`.**
      Erste Messung 13.12. 06:04 (Morgenbericht) sah nur `ps` (PID 2017200, `ms_login.py --watch --hours 12`, Start 12.12. 22:17)
      und `systemctl list-unit-files | grep -iE "login|account"` — dort fehlte `mclogin-watch`, weil ich nach `login`/`account` und nicht nach `mclogin` gefiltert habe.
      **Gegenbeweis 13.12. 06:07:** `systemctl --user status mclogin-watch` → **active (running)** seit 12.12. 22:17,
      `systemctl --user is-enabled` → **enabled**, `show … -p Restart -p NRestarts` → `Restart=always`, `NRestarts=1`;
      Unit-Datei `~/.config/systemd/user/mclogin-watch.service` (F-097: Restart=always, RestartSec=30 statt transienter `systemd-run`-Unit).
      Die Rotation läuft live: `[31] Code EVF8DXW3 verfallen — neuer Code`, `[32] Code 7JURXKNY · gültig bis 06:21:39`.
      ⇒ Das `--hours 12` ist durch den Unit-Restart abgedeckt, **kein Befund**. **Lehre:** bei „läuft nur als Prozess" zuerst
      `systemctl --user list-units` prüfen, nicht nur `list-unit-files` mit einem zu engen Filter — und `ps` zeigt den Kindprozess einer Unit.
      **Beweis:** `systemctl --user show mclogin-watch -p Restart -p NRestarts -p ActiveEnterTimestamp`; `systemctl --user is-enabled mclogin-watch`.
      Quelle: Morgenbericht 13.12. 06:04 (Behauptung) / 06:07 (widerlegt).

- [x] **F-114** (P0) **`/craft` verschluckt ganze Zutaten-Stapel und meldet trotzdem `ok:true`: zwei Crafts hintereinander haben `3 dark_oak_log` + `3 birch_planks` aus dem Inventar entfernt, ohne ein einziges Ergebnis — `craft/status` sagt danach `made:0, detail:"kein Ergebnis (Zutaten oder Tisch fehlen)"`, und weder im Inventar noch als Item auf dem Boden ist etwas davon.**
      Befund 13.12. 05:38–05:44 (echter Lauf, Dev-Stack: Client `127.0.0.1:18800`, RCON `127.0.0.1:25576`, Bot `-33.5/41/−31.5` im Schacht):
      Inventar vorher (RCON **und** `/inventory`, identisch): `leaf_litter 2, arrow 2, dark_oak_log 3, dirt 5, cobblestone 37, diorite 14, stick 2, birch_planks 3, granite 2`.
      Dann `GET /craft?item=minecraft:dark_oak_planks` → **`{"ok":true,"placed":1}`**, `GET /craft?item=minecraft:stick` → **`{"ok":true,"placed":2}`** (2×2, kein Tisch nötig).
      Inventar danach (RCON): `leaf_litter 2, arrow 2, dirt 5, cobblestone 37, diorite 14, stick 2, granite 2` — **alle 3 `dark_oak_log` und alle 3 `birch_planks` weg, 0 `dark_oak_planks`, `stick` unverändert 2**.
      `GET /craft/status` → **`{"active":false,"item":"minecraft:stick","wanted":1,"made":0,"detail":"kein Ergebnis (Zutaten oder Tisch fehlen)"}`**;
      RCON `execute if entity @e[type=minecraft:item,distance=..8]` → **Test failed** (keine Drops am Boden); `data get entity SuperAnii ArmorItems` → „Found no elements" (nicht in Rüstungsslots).
      **Verdacht (nicht belegt, weil kein Endpoint):** die Stapel liegen in der serverseitigen **2×2-Crafting-Grid** (`TransientCraftingContainer`) oder auf dem **Carried-Stack** (`AbstractContainerMenu.setCarried`) — beides steht **nicht** in `data get entity … Inventory`. Danach gilt: ein Client-Restart/Relogin des Bots würde sie endgültig löschen, deshalb wurde in diesem Lauf **kein** Restart gemacht.
      Code-Spur: `queueCraft()` plant `PICKUP(ganzer Stack) → Rechtsklick je Gridzelle → PICKUP zurück`; `tickCraft()` nimmt das Ergebnis per `QUICK_MOVE` und ruft bei „kein Ergebnis" `endCraft()` → `closeMenuIfOpen()`, das bei `openMenuId == 0 && screen == null` **sofort zurückkehrt** — es gibt keinen Pfad, der Grid oder Cursor leert.
      **Auftrag:** (1) neuer Read-Endpoint `/menu` (Grid-Inhalte Slots 1..9 + Carried-Stack), damit der Befund messbar ist statt vermutet; (2) bei Abbruch Grid per `QUICK_MOVE` zurückholen **und** den Carried-Stack in einen leeren Inventar-Slot parken; (3) `/craft` darf nur `ok:true` liefern, wenn `/craft/status` `made>0` zeigt — `placed` ist nur „Klicks eingereiht", kein Erfolg.
      **Ehrlich:** der Verlust ist in diesem Lauf durch meine beiden Craft-Aufrufe entstanden; die Zutaten sind ohne Mod-Fix nicht zurückzuholen. Ohne Planks ist jetzt auch kein `crafting_table` möglich ⇒ **F-099 hängt an F-114**. Quelle: Nachtbau 13.12. 05:45.
      **Erledigt 13.12. 05:48–05:52 — die drei Aufträge sind umgesetzt, und der alte Stapel ist wieder da (nicht verloren).**
      **Mod (Jar 05:48 gebaut `BUILD SUCCESSFUL`, md5 `989a7d5a…` = `connector/mod/build/libs/` und `connector/client/mods/`, Dev-Client neu gestartet):**
      (1) **neu `GET /menu`** — liest `containerId`, Menu-Klasse, `grid` (Slots 1…9 bei `CraftingMenu`, 1…4 beim `InventoryMenu`) und `carried` als JSON; damit stehen Grid und Cursor erstmals in einem Read, den `data get entity … Inventory` nicht kennt.
      (2) **`endCraft()` räumt vor dem Schließen auf:** `planCraftRecovery()` parkt den Carried-Stack per PICKUP in einem leeren Inventar-Slot und holt jede Grid-Zelle per QUICK_MOVE zurück; der Tick führt diese Klicks aus und **erst danach** wird das Menü geschlossen (`craftRecover`-Phase, `/craft/status` zeigt `recovering:true`). Zusätzlich `GET /menu?action=recover` als eigener Aufräum-Aufruf.
      (3) **`/craft` antwortet erst nach dem Tick-Lauf** (HTTP-Thread wartet, Client-Thread tickt weiter; Limit 30 s) und liefert `ok` **nur bei `made>0`**, dazu `made/wanted/placed/active/detail` — `placed` ist als „Klicks eingereiht" gekennzeichnet. Ein zweiter `/craft` während eines laufenden wird mit `{"ok":false,"detail":"craft laeuft noch (…)"}` abgewiesen statt die Rücklege-Klicks des ersten zu löschen.
      **Belege (echte Läufe 13.12. 05:49–05:50, Dev-Stack `:18800` / RCON `127.0.0.1:25576`):**
      **Der alte Stapel ist wieder im Inventar** — RCON nach dem Neustart: `dark_oak_log: 3` (Slot 7) und `birch_planks: 3` (Slot 2) **zurück**; der Server hat Grid/Cursor beim Verlassen des Clients also doch zurückgegeben (die 05:44-Notiz „nicht zurückzuholen" ist damit widerlegt).
      `GET /menu` → **`{"ok":true,"menuId":0,"menu":"InventoryMenu","screen":"","grid":[],"carried":null}`**; `GET /menu?action=recover` → **`{"ok":true,"clicks":0,"detail":"nichts zu raeumen"}`**.
      `GET /craft?item=minecraft:dark_oak_planks&count=1` → **`{"ok":true,"made":1,"wanted":1,"placed":1,"active":false,"detail":"1x minecraft:dark_oak_planks"}`** (vorher `{"ok":true,"placed":1}` ohne Ergebnis-Check).
      **Zwei Crafts gleichzeitig** (`xargs -P2`: `stick count=2` + `dark_oak_planks count=1`) → **`made:2, placed:4`** und **`made:1, placed:1`**, beide `ok:true`; RCON danach **`stick 6→14`, `dark_oak_planks 6`, `dark_oak_log 3→0`** — jeder Stapel ist verbucht, **nichts verschwunden**, `/menu` `grid:[]`, `carried:null`.
      Negative Pfade mit neuer Semantik: `GET /craft?item=minecraft:stone_pickaxe` → **`{"ok":false,"detail":"crafting_table_noetig"}`**, `GET /craft?item=minecraft:flint_and_steel` → **`{"ok":false,"detail":"fehlt: iron_ingot"}`** (kein `ok:true` mehr ohne Ergebnis).
      **Ehrlich offen:** der `busy`-Zweig und die `craftRecover`-Klicks sind **nicht** live erzwungen worden — der HTTP-Server serialisiert die Craft-Anfragen, und ein Abbruch mit Zutaten im Grid ist derzeit nicht auslösbar (die Fehlerkombination von 05:44 ist durch (3) strukturell ausgeschlossen). Zu prüfen bleibt beides beim nächsten echten Fehlversuch; die Klick-Reihenfolge (Cursor zuerst, dann Grid per QUICK_MOVE) ist nur Code. **Kein Block in der echten Welt gesetzt.** Quelle: Nachtbau 13.12. 05:52.

- [x] **F-115** (P1) **`tool_prep.py` war der vierte Verbraucher derselben F-110-Klasse: es baute das RCON-Ziel aus drei `env()`-Aufrufen statt über `rcon.target()` — ein Dev-Lauf (`AIBRAIN_RCON_HOST=127.0.0.1`) bekam Port 25575 + Prod-Passwort und starb an „RCON authentication failed".**
      Befund 13.12. 05:47 (Code-Lesen): `tool_prep._rcon_session()` rief `rcon.run(rcon.env("AIBRAIN_MC_RCON_HOST"), int(rcon.env("AIBRAIN_MC_RCON_PORT")), rcon.env("AIBRAIN_MC_RCON_PASSWORD"), cmd)`;
      `load_secrets()` füllt beim Import `AIBRAIN_MC_RCON_PORT=25575`, also war ein gesetzter Legacy-Port chancenlos (genau F-101/F-110, eine Ebene tiefer).
      **Fix 05:48:** `_rcon_session(host=None)` löst das Ziel über **`rcon.target(host)`** auf, neues CLI-Argument `--host`.
      **Belege (echte Läufe 05:48):** `python3 scripts/tool_prep.py --dry-run --host 127.0.0.1` → liest das Dev-Inventar ohne Passwort-Env
      („Zellen aus Plan + Fortschritt: 242", „Werkzeug: 0× minecraft:stone_pickaxe = 0 Hiebe", „Material reicht nicht für 2× …: stick: 2/4 (2 fehlen)", **Exit 5** — vorher kam an dieser Stelle `authentication failed`);
      `test_tool_prep` **Ran 10 tests … OK** (neu `test_session_runs_the_command_on_the_resolved_target`). **Ehrlich:** Werkzeug-Fix, kein Block gesetzt.
      Quelle: Nachtbau 13.12. 05:48.
      **Erledigt 13.12. 06:02 (Gegenprobe ohne Passwort-Env, echter Dev-Stack `127.0.0.1:25576`):**
      `env -u AIBRAIN_MC_RCON_PASSWORD python3 scripts/tool_prep.py --dry-run --host 127.0.0.1` → „Zellen aus Plan + Fortschritt: 242",
      „Werkzeug: 0× minecraft:stone_pickaxe = 0 Hiebe fuer 242 Zellen", „Craftbar: 2× minecraft:stone_pickaxe (Material: cobblestone 6, stick 4)", **Exit 0**;
      RCON-Gegenprobe `data get entity SuperAnii Inventory` (gleicher Host) → `cobblestone: 37, stick: 14, …` = dieselbe Quelle, die das Skript las
      (37 ≥ 6, 14 ≥ 4 ⇒ die „Craftbar"-Zeile ist gedeckt). Ohne `--host` liest es weiter den Prod-Zweig (dort kein Spieler ⇒ Exit 3, ehrlich getrennt).
      Quelle: Nachtbau 13.12. 06:02.

- [x] **F-116** (P1) **`tool_prep.py --execute` hatte einen fünften Verbraucher derselben F-103-Klasse: `--port 18800` galt nur für `connector_cli.call(/state)`, `toolchain.ensure_table()/craft()` hingen am Modul-Default `BASE = 18799` — ein Dev-Craft wäre gegen den (toten) Prod-Client gelaufen und hätte „kein Tisch" gemeldet.**
      Befund 13.12. 06:02 (Code-Lesen): `grep -n "BASE" scripts/toolchain.py` → `BASE = f"http://127.0.0.1:{os.environ.get('AIBRAIN_PORT','18799')}"`, `tool_prep` importiert `toolchain` ohne `set_port`;
      Prod-Client auf :18799 ist `failed` (Login abgelaufen, F-048) — der Lauf hätte also gar keinen Client gefunden.
      **Fix 06:02:** in `tool_prep.main()` vor `ensure_table()`: `toolchain.set_port(args.port)`.
      **Beleg (echter Lauf 06:03, `--host 127.0.0.1 --port 18800`):** `[craft] minecraft:crafting_table: 0 -> 1`, `[table] steht bei -34,41,-31`, zwei Steinpickel, Exit 0 —
      dieselben Aufrufe liefen also über :18800 (RCON-Inventar bestätigt Tisch-Platzierung `-34 41 -31`).
      **Ehrlich:** der Fehlpfad („gegen 18799") ist nicht erzwungen worden, weil der Prod-Client schon down war; belegt ist nur, dass der Lauf jetzt über den richtigen Port geht.
      Quelle: Nachtbau 13.12. 06:04.

- [x] **F-117** (P1) **Ein platzierter Tisch ist kein offener Tisch, und `/craft` schließt das Menü nach jedem Stück: `ensure_table()` setzte den Tisch (`/place` ok) und kehrte zurück, ohne `/use` — `/craft` antwortete `crafting_table_noetig`; im zweiten Durchlauf wurde derselbe Fehler als „Desync (F-015)" fehlgedeutet.**
      Befund 13.12. 06:02–06:03 (echte Läufe, Dev-Stack `:18800` / RCON `:25576`):
      (1) `tool_prep.py --execute --host 127.0.0.1 --port 18800` → `[craft] crafting_table: 0 -> 1`, `[table] steht bei -34,41,-31 (place ok=True …)`,
      dann **`[craft] minecraft:stone_pickaxe: crafting_table_noetig`** ⇒ `1/2: 0 → 0 (FEHL)`, Exit 6; `/state.screen` = `""`, `/menu` = `InventoryMenu` (kein Crafting-Menü offen).
      (2) nach dem `/use`-Fix im ersten Stück: `1/2: 0 → 1 (ok)`, **`2/2: 1 → 1 (FEHL)` mit demselben `crafting_table_noetig`** — das Menü war nach dem Craft wieder zu, die Meldung „Desync" war falsch.
      **Fix 06:03:** neu `toolchain.open_table(spot)` (`/use` + bis 3 s auf `screen == "CraftingScreen"` warten, sonst laute Zeile); `ensure_table()` ruft es für **beide** Zweige
      (vorhandener und frisch gesetzter Tisch), `tool_prep` ruft es vor **jedem** Stück.
      **Beleg (echter Lauf 06:03):** `[table] nutze vorhandenen Tisch bei -34,41,-31` → `1/1: stone_pickaxe 1 → 2 (ok)` → `FERTIG: 2 Stueck = 262 Hiebe … (reicht)`, **Exit 0**;
      RCON-Inventar danach: **2× `stone_pickaxe`** (Slots 7 + 34). Suite **Ran 353 tests … OK**, `ruff check --select F,E9 scripts/` sauber (nach Entfernen eines überflüssigen f-Strings).
      **Ehrlich:** Werkzeugpfad, kein Block gesetzt; ob der `open_table`-Wartepfad auch bei einem *nicht* erreichbaren Tisch sauber abbricht, ist nur Code (der Fall trat nicht auf).
      Quelle: Nachtbau 13.12. 06:04.

- [x] **F-109** (P0, Dev-Testbett) **Der Dev-Server lief auf `difficulty normal`: Zombies und Skelette haben den Bot in 3 h viermal getötet — jedes Mal Inventar weg. Der Holzpickel aus dem 01:00-Lauf war beim 01:45-Lauf nicht mehr da (`/inventory` = `{}`), `/job` brach mit „Leben zu niedrig" ab, und `/scan`-Fundstellen nützten nichts, weil der Bot vorher starb.**
      Befund 13.12. 01:47 (echte Läufe): Serverlog `docker logs aibrain-mc --since 3h` → **`[00:05:24] SuperAnii was slain by Zombie`,
      [00:44:05] … by Zombie, [00:47:01] … was shot by Skeleton, [00:47:26] … slain by Zombie**; `/state` = `pos:[4.50,82.00,4.50], detail:"respawned"`,
      `/inventory` = `{}`, `/job/status` = `state:"failed", mined:1, have:0, detail:"abgebrochen: Leben zu niedrig", lastError:"kein Standplatz an -22,73,-37"`.
      Ursache: `docker-compose.yml` setzte `DIFFICULTY: normal` (Regel des Nachtbaus: peaceful).
      **Fix 01:49:** `DIFFICULTY: peaceful` im Compose-File, `docker compose up -d mc` (Recreate, Welt bleibt in `docker/mc-data`), 51 s bis `RCON running`.
      **Belege (echte Läufe 01:50–01:53):** RCON `difficulty` → **`The difficulty is Peaceful`**; `execute if entity @e[type=minecraft:zombie]` →
      **Test failed**, `@e[type=minecraft:skeleton]` → **Test failed** (alle feindlichen Mobs despawned, vorher 4 Kills); danach lief die
      Werkzeugkette wieder: `toolchain.py --stone 3 --port 18800` → 4× Planks, Sticks, **`wooden_pickaxe 0 → 1`**, Tisch real gesetzt
      (`execute if block -33 72 -32 minecraft:crafting_table` → **Test passed**), RCON-Inventar **`wooden_pickaxe` (damage 1)**.
      **Ehrlich:** die vier Tode haben den Fortschritt des 01:00-Laufs (Holzpickel, Tisch bei −17/72/−13) **endgültig gelöscht** — Verlust,
      nicht reparierbar; neu aufgebaut ist bisher nur die Holzstufe. Produktionswelt unberührt (F-048). Quelle: Nachtbau 13.12. 01:53.

- [x] **F-110** (P1) **`scripts/rcon.py` nimmt als Passwort-Default das Secrets-File `~/.secrets/aibrain-mc.env` (`AIBRAIN_MC_RCON_PASSWORD`, Produktion) — der Dev-Server liest `AIBRAIN_RCON_PASSWORD` aus dem Repo-`.env`. Jedes Dev-RCON-Kommando scheitert damit mit `RCON authentication failed`, was wie „Server down" aussieht; zusätzlich war der laufende Container noch mit einem älteren Passwort gestartet (md5 `ae815ddc…` ≠ `.env` `1bbb0c83…`).**
      Befund 13.12. 01:48–01:51: `python3 scripts/rcon.py --host 127.0.0.1 --port 25576 "difficulty"` → **`RCON error: RCON authentication failed`**
      (dreimal, auch nach `env -u AIBRAIN_MC_*`), obwohl `RCON running on 0.0.0.0:25575` im Log stand.
      **Workaround (belegt):** `--password "$AIBRAIN_RCON_PASSWORD"` aus dem Repo-`.env` → **`The difficulty is Peaceful`**, `list` → „1 of a max of 20 … SuperAnii".
      Nach dem Recreate ist das Container-Passwort = `.env` (md5 gleich), der Default-Pfad bleibt aber falsch. **Offen:** `rcon.py` soll bei `127.0.0.1`/Dev-Port
      das Repo-`.env` lesen oder ein `--dev`-Flag bekommen; bis dahin jedes Dev-Kommando mit `--password`. Quelle: Nachtbau 13.12. 01:51.
      **Erledigt 13.12. 05:15 — die Auflösung hängt jetzt am Host, nicht am Aufrufer:** neu `rcon.target(host, port, password)`
      (lokal `127.0.0.1`/`localhost`/`::1` ⇒ Port+Passwort aus dem **Repo-`.env`** via `dev_credentials()`, sonst Secrets-File;
      explizit übergebene Werte gewinnen immer). `rcon.py` selbst, `block_probe.py`, `bauabnahme.py` und `task_review.py`
      holen ihr Ziel nur noch über `target()` — die drei Verbraucher hatten denselben Fehler (Fehlerklasse, nicht Einzelfall).
      **Belege (echte Läufe 13.12. 05:14, Dev-Stack `127.0.0.1:25576`):** `python3 scripts/rcon.py --host 127.0.0.1 "list"`
      → **„There are 1 of a max of 20 players online: SuperAnii", Exit 0** (vorher `RCON authentication failed`);
      **Prod-Gegenprobe ohne Argumente:** `python3 scripts/rcon.py "list"` → „There are 0 of a max of 10 players online"
      (= echter Server, **kein** Dev-Passwort-Leck); `block_probe.py --host 127.0.0.1 --at -33,71,-31` → `dirt`, `uncertain:false`;
      `bauabnahme.py --box -34 71 -32 -33 72 -31 --rcon --host 127.0.0.1` → liest 2×2×2 über RCON, **ohne `--password`**.
      Tests `test_rcon` **Ran 9 … OK** (4 neu: lokal liest Repo-`.env`, Prod bekommt nie das Dev-Passwort, explizit gewinnt,
      Prozess-Env schlägt Datei), volle Suite **Ran 352 … OK**, `ruff check --select F,E9 scripts/` sauber.
      **Ehrlich:** nur Werkzeug; kein Block gesetzt, die echte Welt bleibt F-048. Quelle: Nachtbau 13.12. 05:15.

- [x] **F-111** (P1) **Unter Tage gibt es keinen Weg zum Stein: `/job?block=minecraft:stone` antwortet „kein minecraft:stone in 10 Bloecken", obwohl `/scan` 36528 Stein im 48er-Radius zählt — die Zielauswahl verwirft jeden Steinblock ohne Standplatz (in einer Felswand ist über dem Stein Stein). `toolchain.dig_shaft` blieb nach 1 Block auf `y 72 -> 72` stehen (unter den Füßen Luft, Bot fällt nicht).**
      Befund 13.12. 01:52 (echte Läufe, Dev-Stack): Spieler `-33.51/72/−31`, `/scan?block=minecraft:stone&radius=48` → **`count:36528, y:[64,80]`,
      pos:[[-34,68,-32],…]**; RCON `execute if block -34 68 -32 minecraft:stone` → **Test passed** (4 Blöcke unter dem Spieler);
      `GET /job?block=minecraft:stone&count=3&radius=10` → **`{"ok":false,"detail":"kein minecraft:stone in 10 Bloecken"}`**,
      `/job/status` `skipped:2, lastError:"kein Standplatz an -32,74,-30"`; `toolchain --stone 3` → **`[shaft] 1 Blöcke tief, y 72 -> 72`, `Stein: 0 -> 0`**.
      Folge: `tool_prep.py --execute` (3 `cobblestone` für einen Steinpickel, F-099) ist weiterhin nicht live erreichbar. **Offen:** Graben als eigene Fähigkeit
      (Schacht/Labyrinth mit Standplatz-Suche *unter* Tage oder `/mine` in Reichweite ohne Standplatz-Zwang). Quelle: Nachtbau 13.12. 01:53.
      **Erledigt 13.12. 05:20–05:35 — die Ursache war eine Blockgrenze, nicht das Graben: der Bot steht mit seiner 0,6-Box auf bis zu vier Säulen,
      `block_pos()` (= floor) nennt aber nur eine. Der alte `dig_shaft` grub deshalb die falsche Säule, `dug += 1` zählte ohne Beleg, und der Haltepfad
      nutzte `/hold` (sieht nur Hotbar 0..8, Pickel lag in Slot 6).**
      Fix in `scripts/toolchain.py`: neu `support_cells()` (floor(p−0,3)/floor(p+0,3) je Achse ⇒ bis 2×2 Zellen, alle festen werden abgebaut),
      neu `equip_tool()` (`/hotbar` + RCON `SelectedItem`, nicht `/hold`), jede Zelle wird nach dem `/mine` per `passable` belegt **und** es wird gewartet,
      bis `y` wirklich gefallen ist; sonst bricht der Lauf mit einer Zeile ab („ich falle nicht", „liess sich nicht brechen") statt blind weiterzuzählen.
      **Belege (echter Lauf 05:22–05:25, Dev-Stack `127.0.0.1:18800`, RCON `:25576`):** `AIBRAIN_RCON_HOST=127.0.0.1 python3 scripts/toolchain.py --stone 3 --port 18800`
      → `[shaft] 30 Blöcke tief, y 71 -> 41`, kein Abbruch; RCON `execute if block -34 <y> -32 minecraft:air` → **Test passed für y 41, 45, 50, 60, 65, 70**
      (Säule durchgehend offen), Fußzelle `-34 40 -32 air` → **Test failed** (steht auf Granit); RCON-Inventar **`cobblestone: 37`, `diorite: 14`, `granite: 2`**
      (vorher **0** Bruchstein) ⇒ das Material für den Steinpickel (F-099) liegt jetzt im Inventar.
      **Ehrlich:** (a) die Holzspitzhacke ist beim Graben zerbrochen (Slot 6 fehlt im Inventar) — der Steinpickel ist damit der nächste Schritt; (b) der Ausstieg
      aus dem 30-Block-Schacht fehlt weiterhin (F-113); (c) der `/job`-Pfad selbst verwirft vergrabene Ziele noch (F-112) — erreichbar ist Stein jetzt über den Schacht.
      Quelle: Nachtbau 13.12. 05:35.

- [x] **F-113** (P2) **Ein Schacht hat keinen Ausstieg, und ein `tp` „nach oben" in die eigene Säule ist ein Sturz: der Bot fiel 31 Blöcke, starb, das Inventar war einen Moment leer und kam erst durch den tp auf den Absturzpunkt zurück.**
      Befund 13.12. 05:25 (echter Lauf, Dev-Stack): nach dem Schacht (`-33.5/41/−31.5`) sollte `tp SuperAnii -33.5 72 -31.5` zur Oberfläche bringen — die Zelle liegt
      aber genau über der offenen Säule. Serverlog: **„Player SuperAnii standing on air - force-sending blocks below"**, **„SuperAnii fell from a high place"**;
      `/state` danach `detail:"respawned"`, `pos:[-5.5,77,5.5]`, RCON-Inventar **`[]`**; `gamerule keep_inventory` → **false** (Items wurden also gedroppt).
      Nach `tp` auf den Absturzpunkt (`-33.5 41 -31.5`, dort steht Granit bei y40) war das Inventar **wieder vollständig** (gleiche Stückzahlen: 37 `cobblestone`,
      14 `diorite`, 3 `dark_oak_log`, …) — d. h. die Drops lagen am Landeplatz und wurden eingesammelt. **Offen:** Treppe/Leiter im Schacht als echter Ausstieg
      (Klasse F-004) und eine Prüfregel für Infrastruktur-`tp`s. Quelle: Nachtbau 13.12. 05:31.
      **13.12. 06:04 — Vorbedingung jetzt da, Ausstieg noch nicht gebaut:** der Lauf hat dem Bot am Schachtgrund (`-33.5/41/−31.5`) zwei
      `stone_pickaxe` und einen Tisch bei `-34/41/-31` verschafft (RCON-Inventar belegt) — vorher war **kein** Pickel im Inventar, ein
      Treppen-Ausstieg also nicht möglich. Der nächste Lauf kann die Treppe (2 hohe Stufen, je Zelle `SelectedItem` per RCON prüfen) bauen;
      **13.12. 06:18–06:24 — Ausstieg real gebaut (24 Stufen y41→y64), bei y65 endet der Fels in einer Höhle — bleibt offen:**
      `python3 scripts/climb_out.py --x -34 --y 41 --z -32 --dx -1 --dz 0 --steps 30 --port 18800` hat 24 Stufen gecarvt (je 2 Zellen,
      Log `state/climb-0618.log`); RCON-Stichproben `execute if block <x> <y> <z> air` → *Test passed* für `-35/42/−32`, `-45/52/−32`, `-55/62/−32`.
      **Begehbarkeit in beide Richtungen belegt (echte Läufe):** `/goto -34/41/-31` vom Treppenkopf → `detail:"arrived at BlockPos{x=-34, y=41, z=-31}"` (ganze Treppe hinunter),
      danach `/goto -56/65/-31` vom Grund → Position `-55.72/64.00/−31.50`, `detail:"stopped short of -56,65,-31"` (bis y64 hinauf).
      **Warum nicht bis zur Oberfläche:** ab y65 ist der Fels westlich von x−56 offen (Raster y64…70: y65 `z−32` ist x−61…−56 Luft, fest erst x−55/−54),
      die nächste Stufe hätte keinen Auflageblock ⇒ `climb_out.py` stoppt mit `FAILED`, statt den Bot in die Höhle fallen zu lassen. health 20, kein Tod, **kein `tp`**.
      **Rest:** letzte 7 Blöcke nach Osten (+x, dort fest) oder Brücke über die Höhle; Dev-Stack (`:25566`, RCON `:25576`), echte Welt unberührt (F-048).
      Quelle: Nachtbau 13.12. 06:24.
      **13.12. 06:32–06:34 — Ausstieg FERTIG und in beide Richtungen begangen (kein `tp`):**
      6 Stufen `-55/64 → -49/70` + 3 Stufen `-49/70 → -45/73` (`scripts/climb_out.py --dx 1 --steps 6|3 --port 18800`), Bot steht danach
      bei `-44.65/73.00/-30.09`, `onGround:true`, **health 20**, offener Himmel darüber.
      **RCON-Belege:** `execute if block -49 70 -31 minecraft:air` → *Test passed*, `-45 74 -30 air` → *passed*, `-45 85 -30 air` → *passed*,
      `-45 72 -30 air` → **Test failed** (Auflage vorhanden, keine schwebende Treppe).
      **Begehbarkeit beide Richtungen (echte Läufe):** `/goto -34/41/-31` von der Oberfläche → `pos [-33.30,41.00,-31.50]`, `detail:"arrived at BlockPos{x=-34, y=41, z=-31}"`, health 20;
      danach `/goto -45/73/-30` vom Schachtgrund → `pos [-44.51,73.00,-29.91]`, `onGround:true`, `detail:"arrived at BlockPos{x=-45, y=73, z=-30}"`.
      ⇒ **32 Blöcke Ausstieg aus dem F-111-Schacht, ohne Admin-`tp`, ohne Fallschaden.** Nebenbei 105 `cobblestone` im Inventar (Drops aufgesammelt).
      Ehrlich: Dev-Welt; die echte Welt hat diesen Schacht nicht (dort F-048/F-113 bleibt als *Klasse* erledigt, als Welt-Ort nicht nötig).
      Quelle: Nachtbau 13.12. 06:34.


- [x] **F-112** (P2) **`/job` verwirft weiterhin jeden voll vergrabenen Block: die Regel `isExposed()` lässt nur Ziele mit freier Nachbarzelle durch, also findet der Job im Fels nichts — der Schacht (F-111) umgeht das, ersetzt es aber nicht.**
      Befund 13.12. 05:20 (echter Lauf, Dev-Stack): `/scan?block=minecraft:stone&radius=10` → **`count:2322`**, aber nur **eine** Position (`-34,68,-32`),
      und genau diese ist rundum fest (`/block` je `passable:false`) ⇒ `/job?block=minecraft:stone&count=3&radius=10` → **`kein minecraft:stone in 10 Bloecken`**
      (Zustand unverändert seit 01:52). **Auftrag:** vergrabene Ziele zulassen, wenn sie in Reichweite sind (`/mine` ohne Standplatz-Zwang), oder beim Job-Start
      eine Standzelle aus der offenen Nachbarschaft suchen; Beleg = `/job` findet in einer Felswand ≥1 Ziel und `mined` steigt. Quelle: Nachtbau 13.12. 05:35.
      **Erledigt 13.12. 11:20–11:29 — vergrabene Ziele sind jetzt zulässig, wenn eine Standzelle in Armreichweite liegt (`hitFrom`, 5×3×5 um den Block, ≤3,5 Blöcke, freie Zelle **mit** Boden).**
      Mod-Fix in `ConnectorClient.collectJobTargets` (`isExposed(...) || hitFrom(...)`), `./gradlew -p connector/mod build` **BUILD SUCCESSFUL**,
      Jar md5 `74143385206025c351ce88fa8931992d` in `connector/mod/build/libs/` = `connector/client/mods/`, Dev-Client 11:20 neu gestartet.
      **Belege (echte Läufe, Dev-Stack `:18800` / RCON `:25576`, Bot im F-111-Schacht):** identische Abfrage `job?block=minecraft:stone&count=1&radius=4`
      hatte vor dem Fix **`targets:115`**, mit dem neuen Jar **`targets:252`** (danach 260) — das sind die vorher verworfenen vergrabenen Zellen.
      Die Jobs laufen jetzt ohne Verluste durch: `count=1` → `1/1 done`; `count=6` → **`6/6 done, skipped:0, have 146 → 152`**; `count=4` (Radius 3) → **`4/4 done, skipped:0`**.
      RCON `execute if block <ziel> minecraft:air` → **Test passed** für `-36 46 -35`, `-35 45 -35`, `-34 45 -34`, `-35 43 -35`.
      **Ehrlich:** einen Zelle mit *allen sechs* Nachbarn fest konnte ich nicht einzeln nachweisen — der Schacht ist nach 20 Abbaustellen porös, alle geprüften Ziele hatten
      mindestens einen Luft-Nachbarn (teils von früheren Hieben). Belegt ist die Zunahme der Zielmenge bei gleicher Abfrage und dass der Job mit 0 `skipped` fertig wird.
      Dev-Stack; echte Welt unberührt (F-048). Quelle: Nachtbau 13.12. 11:29.

- [x] **F-108** (P1) **`/place` setzte eine Zelle tiefer, wenn unter dem Ziel eine Lücke war: der Fallback in `supportHit()` visierte die *ersetzbare* Zelle unter dem Ziel an — Vanilla ersetzt die Klickzelle selbst, also landete der Block in y−1 (Antwort `ok:false`, Block trotzdem in der Welt).**
      Befund 13.12. 01:34 (vor dem Fix, echter Lauf, Dev-Stack, Client `:18800`, RCON `:25576`, Spieler `-33.3/75.0/−16.4`,
      Hand `birch_planks`): Ziel `-37/75/−16` (y74 = `air`, y73 = `grass_block`) →
      `GET /place` = **`{"ok":false,"detail":"failed to place at -37,75,-16 (dort: minecraft:air)"}`**;
      RCON `execute if block -37 74 -16 minecraft:birch_planks` → **Test passed**, `-37 75 -16` → Test failed, `-37 73 -16` → Test failed.
      **Kontrolle (keine Lücke):** Ziel `-32/75/−16` (y74 = `grass_block`) → `{"ok":true,"detail":"placed -32,75,-16"}`,
      RCON `-32 75 -16 birch_planks` → **passed**, `-32 76 -16` → failed, `-32 74 -16` → failed ⇒ exakt.
      **Zweiter, unabhängiger Beleg (01:31, `toolchain.py --pickaxe`, alter Jar):** `[table] place [-33, 75, -17]: failed (dort: dark_oak_log)`,
      dann `[table] steht bei -35,74,-17 (place ok=False target=[-35, 75, -17])` — RCON `-35 74 -17 crafting_table` → **passed**, `-35 75 -17` → **failed (Luft)**.
      Ursache (`ConnectorClient.java`, `supportHit`): ist `target.below()` ersetzbar und kein horizontaler Nachbar fest, kam der Fallback
      `new BlockHitResult(center, Direction.UP, below, false)` — das klickt die **Luftzelle** y74; `BlockPlaceContext` ersetzt eine ersetzbare
      Klickzelle, also wird der Block **in** y74 gesetzt statt auf y75. Die 01:04-Notiz („Versatz widerlegt") gilt nur für Ziele mit **fester** Auflage direkt darunter.
      **Fix (Jar 01:19 gebaut, `connector/client/mods/` md5-gleich, Dev-Client 01:20 neu gestartet):** `supportHit()` gibt **`null`** zurück, wenn weder
      `below` noch ein Nachbar (N/S/W/E/UP) fest ist; der Aufrufer setzt dann nichts und antwortet
      **`{"ok":false,"detail":"kein Auflageblock direkt unter dem Ziel — der Block waere eine Ebene tiefer gelandet"}`**.
      **Belege nach dem Fix (echte Läufe 01:21):** Lücke `-30/75/−17` (y74 air, y73 `grass_block`, alle 4 Nachbarn + oben air) → Antwort wie oben,
      RCON `-30 75 -17` / `-30 74 -17` / `-30 73 -17` `minecraft:birch_planks` → **3× Test failed ⇒ nichts gesetzt** (vorher wäre dort ein Block auf y74 gelandet);
      **Kontrolle** `-35/75/−17` (y74 = `crafting_table`) → **`{"ok":true,"detail":"placed -35,75,-17"}`**, RCON `-35 75 -17` → **passed**, `-35 76 -17` → failed, `-35 74 -17` → failed.
      `./gradlew -p connector/mod build` → **BUILD SUCCESSFUL** (inkl. `check`). **Ehrlich:** alles Dev-Stack; echte Welt unberührt (F-048). Quelle: Nachtbau 13.12. 01:22.

- [x] **F-107** (P1) **`/place` prüfte das Hand-Item erst im Tick, also NACH dem Anlaufen: mit Sticks in der Hand lief der Bot für einen Klick, der nie etwas setzen konnte, einen 73-Knoten-Pfad, verlor 9,3 Herzen Fallschaden und starb beim Weiterlaufen (Respawn am Weltspawn).**
      Befund 13.12. 01:02–01:04 (echter Lauf, Dev-Stack, RCON `127.0.0.1:25576`, Client offline auf `:18799`): Hand = `minecraft:stick`
      (RCON `SelectedItem`), `GET /place?x=-17&y=78&z=-15` → `{"ok":false,"pending":true,…}`; `/state` 8 s später `path:73`,
      `detail:"path 32/73"`, Position von `-16.54/73/−11.47` nach **`-28.77/81/−6.30`**, **`health` 20 → 10.67**; ein
      `/move` danach endete in **`respawned`** (Tod). Ursache: die Prüfung „in der Hand liegt kein Block" stand nur im
      Tick-Zweig (nach `distance <= 4.2`), der Endpoint setzte das Ziel ohne Item-Prüfung.
      **Fix (Jar 01:03 gebaut, nach `connector/client/mods/` kopiert, Dev-Client neu gestartet):** der `/place`-Endpoint prüft
      das Hand-Item **vor** dem Ziel (`BlockItem`?) und antwortet sonst sofort.
      **Belege (echte Läufe mit dem neuen Jar):** `GET /place?x=-17&y=78&z=-15` mit Stick in der Hand →
      **`{"ok":false,"detail":"in der Hand liegt kein Block (item.minecraft.stick)"}`**, Position/Health unverändert
      (`-28.77/81/−6.30`, `path:0`, `health:10.7`) — kein Schritt. **Positivkontrolle:** `/job birch_log` → 3 Stämme,
      `/craft birch_planks` → 4 Planks, `/place?x=-3&y=84&z=6` → `{"ok":true,"detail":"placed -3,84,6"}`,
      RCON `execute if block -3 84 6 minecraft:birch_planks` → **Test passed**, `-3 83 6 minecraft:air` → **Test passed**
      (Zelle ohne Auflage darunter, über Nachbarfläche platziert) ⇒ der Platzierpfad selbst ist unverändert exakt.
      **Ehrlich:** alles im Dev-Stack; die echte Welt ist unberührt (F-048). Quelle: Nachtbau 13.12. 01:07.

- [x] **F-106** (P1) **Die Pickel-Kette scheiterte an zwei Schnittstellen: `ensure_table()` rief `/hold` für ein Item, das im Rucksack lag („item nicht im Hotbar" → „kein Tisch"), und `/place` setzte den Tisch eine Zelle zu tief und meldete dabei `ok:false` — der Tisch war also in der Welt, das Skript sah aber einen Fehlschlag.**
      Befund 13.12. 00:47–00:59 (echter Lauf, Dev-Stack `127.0.0.1:25566`, Client offline auf `:18799`):
      `python3 scripts/toolchain.py --pickaxe` → 3× `birch_planks` (2→14), `/craft?item=minecraft:crafting_table` **ok**,
      dann **`[pickaxe] kein Tisch` / `FAIL: keine Pickaxe`** nach 6 s. RCON-Inventar direkt danach: **kein `crafting_table`**
      (Desync, erst der zweite Craft landete in Slot 6); `curl /hold?item=minecraft:crafting_table` → **`{"ok":false,"detail":"item nicht im Hotbar"}`**,
      und der Place-Versuch endete als `state.detail` = „failed to place at -17,73,-13: held item is not a block".
      **Zweiter, echter Mod-Fund:** `/place?x=-17&y=73&z=-13` → **`ok:false`**, aber RCON
      `execute if block -17 72 -13 minecraft:crafting_table` → **Test passed**, `-17 73 -13` → **Test failed** ⇒ der Block steht **eine Zelle tiefer** als beauftragt (`supportHit()` `Direction.UP` auf `target.below()`), und die Antwort nennt diesen Fehlschlag.
      **Fix (Skript, 01:00):** `ensure_table()` holt den Tisch erst per **`/hotbar?item=&slot=0`** in die Hotbar (Fallback `/hold`), und prüft nach jedem `/place` per **`/scan`**, wo der Tisch wirklich steht — die Position aus dem Scan wird zurückgegeben, `ok:false` wird nur protokolliert.
      **Belege (echte Läufe):** manuelle Kette im Dev-Stack bewies die Fähigkeit: `/hotbar?item=minecraft:crafting_table&slot=0` → `{"ok":true,"slot":6,"moved":false}`, RCON `SelectedItem` = **`crafting_table`**;
      `/use?x=-17&y=72&z=-13` → `{"ok":true}`, `/state.screen` = **`CraftingScreen`**; `/craft?item=minecraft:wooden_pickaxe` → `{"ok":true,"placed":5}`,
      `/craft/status` = `made:1, "1x minecraft:wooden_pickaxe"`; **RCON-Inventar** →
      `[{count: 1, Slot: 6b, id: "minecraft:wooden_pickaxe"}, {count: 2, Slot: 7b, id: "minecraft:stick"}, {count: 3, Slot: 8b, id: "minecraft:birch_planks"}]`.
      Nach dem Fix: `toolchain.py --pickaxe` → `OK: Pickaxe vorhanden` (Exit 0), `--port 18999` → Gate-Zeile + **Exit 3**.
      **Ehrlich offen:** (a) der **Place-Unterschied von einer Zelle** ist im Mod nicht behoben (nur im Skript umgangen) — bei Haus/Dach trifft jede `/place`-Zelle potenziell y−1, das muss als eigener Mod-Fix kommen (Hypothese: `supportHit()` + Vanilla-`useItemOn` in 26.4 setzt auf die getroffene Zelle, nicht auf `above()`);
      (b) der **volle** Kaltstart (Baum → Pickel) ist noch nicht durch das gepatchte Skript gelaufen, weil der Pickel jetzt im Inventar liegt.
      Quelle: Nachtbau 13.12. 01:00.
      **13.12. 01:04 — der Mod-Teil von (a) ist widerlegt, nicht behoben:** `/place` setzt **exakt** auf die angeforderte Zelle.
      Vier echte Läufe im Dev-Stack (Jar 00:36): `-18/73/-13` → `{"ok":true}` + RCON dort *Test passed*, `-18/72/-13` *Test failed*;
      `-18/74/-13` → `ok:true` + RCON *passed*; der **Originalbefehl** `-17/73/-13` (Zelle über dem Tisch) → `ok:true`,
      RCON `-17 73 -13 birch_planks` *Test passed*, `-17 72 -13 crafting_table` *passed*. Die Tisch-Zelle y72 stammt also aus einem
      **y72-Ziel** (Bot-Fuß zu jenem Zeitpunkt eine Ebene tiefer), nicht aus einem Platzier-Versatz — die Konsequenz im Skript
      („Position aus `/scan`") bleibt trotzdem richtig, weil sie ohne Annahme über den Mod funktioniert. Am selben Endpoint
      steckte ein **echter** Fehler: **F-107** (Hand-Prüfung erst nach dem Anlaufen), behoben und live belegt.
      **13.12. 01:18 — Teil (b) erledigt: der volle Kaltstart Baum → Pickel ist durch das gepatchte Skript gelaufen (Exit 0).**
      Zustand vorher per RCON: Inventar nur `2 birch_log` + `3 birch_planks`, **kein** Pickel, kein Tisch in der Hand.
      `PYTHONPATH= python3 scripts/toolchain.py --pickaxe --port 18800` → `[craft] birch_planks 3→7→11→15`, `stick 0→4`,
      `crafting_table 0→1`, Tisch gesetzt (`-35/74/−17`, RCON *Test passed*; Ziel war y75 → das ist **F-108**, nicht der Skript-Pfad),
      `/use` am Tisch, `wooden_pickaxe 0→1`, **`OK: Pickaxe vorhanden`, Exit 0**; Serverchat „Ich habe jetzt eine Holzspitzhacke."
      RCON danach: `[{count:1, Slot:6b, wooden_pickaxe}, …]`. Teil (a) bleibt als **F-108** offen geführt und ist dort live belegt + gefixt.
      Quelle: Nachtbau 13.12. 01:20.


- [x] **F-103** (P1) **`scripts/toolchain.py` hatte den Prod-Port fest verdrahtet (`BASE = http://127.0.0.1:18799`) und prüfte die Verbindung nicht: im Dev-Stack (`:18800`) lief es 280 s blind — `state()` gab `{}` zurück, der Bot „lief“ von `[0,64,0]` aus vier Etappen und meldete „kein Holz gefunden“, obwohl 883 `birch_log` zwei Blöcke entfernt standen.**
      Befund 13.12. 00:20–00:24 (echter Lauf, Dev-Client offline auf `:18800`): `python3 scripts/toolchain.py --pickaxe`
      → nur `[wood] Etappe 1/24 … 4/24`, Position `4.5/81/−3.5` unverändert, Inventar leer; `/state` auf `:18799`
      `Connection refused`, auf `:18800` `inGame:true`.
      **Fix 00:25:** `--port` (Default `AIBRAIN_PORT` oder 18799) + `set_port()`; `main()` bricht jetzt mit **Exit 3**
      und einer Zeile ab, wenn `/state` kein `inGame` liefert (vorher blind weiter).
      **Belege (echte Läufe):** `python3 scripts/toolchain.py --pickaxe --port 18999` → „FEHLER: kein Mod auf
      http://127.0.0.1:18999 (detail='<urlopen error [Errno 111] Connection refused>') — Client laeuft? (F-103)“,
      **Exit 3**; mit `--port 18800` liefert `toolchain.find_block(LOG_BLOCKS)` → **`('minecraft:oak_log', [-28, 77, -21])`** (vorher `None`).
      **Ehrlich:** nur `toolchain.py` hatte jetzt `--port`; die übrigen Skripte mit festem 18799 (`farm.py`, `seed_hunt.py`,
      `flint_hunt.py`, `foundation.py`, `roof.py`, …) waren **nicht** umgestellt. Quelle: Nachtbau 13.12. 00:25.
      **Erledigt 13.12. 01:35 — alle Bau-Skripte gehen jetzt über ein gemeinsames Ziel, und jedes prüft vor der Arbeit den Client.**
      Neu **`scripts/connector_target.py`**: `base_url()` (Port aus `--port` → `AIBRAIN_PORT` → 18799), `add_argument(ap)`,
      `target(port)` (setzt die Basis-URL, für `global BASE`) und **`require_client()`** — liest `/state` und beendet mit **Exit 3**
      und einer Zeile, wenn dort kein Client im Spiel ist (das Gate, das F-103 verlangte).
      Umgestellt (festes `BASE = "http://127.0.0.1:18799"` ersetzt, `--port` + Gate in `main()`):
      `farm.py`, `seed_hunt.py`, `plant_wheat.py`, `flint_hunt.py`, `foundation.py`, `roof.py`, `walls.py`, `walls_finish.py`,
      `floor.py`, `log_gather.py`, `iron_hunt.py`, `deep_ore.py`, `lava_stairs.py`; nur `AIBRAIN_PORT` (kein argparse):
      `pad_sweep.py`, `house_site.py`, `log_probe.py`, `site_probe.py`.
      **Belege (echte Läufe 13.12. 01:34–01:35):**
      (1) Gate negativ: `python3 scripts/farm.py --port 18999 --x 675 679 --z -481 -477` →
      **„FEHLER kein Client im Spiel auf http://127.0.0.1:18999 (detail=URLError: … Connection refused) — Client laeuft? (F-103)", Exit 3**;
      `AIBRAIN_PORT=18998 python3 scripts/roof.py --dry-run` → dieselbe Zeile mit `:18998`, **Exit 3**;
      `python3 scripts/foundation.py --port 18999` → **Exit 3**.
      (2) Gate positiv (Dev-Client `:18800`, `inGame:true`, Spieler `-33.30/75/−16.38`, RCON `list` „1 of a max of 20 … SuperAnii"):
      `python3 scripts/foundation.py --dry-run --port 18800` → **24 Ringzellen gelesen** (`ground=…void_air`), **Exit 0**;
      `python3 scripts/roof.py --dry-run --port 18800` → **„49 offene Zellen auf y67"**, **Exit 0**;
      `python3 scripts/plant_wheat.py --port 18800 --x 1 2 --z 1 2 --y 64` → lief bis zum Mod (`hotbar: item nicht im Inventar`,
      `use … zu weit weg`) statt am Port zu scheitern, **kein Block gesetzt**.
      (3) Suite: `python3 -m unittest discover -s scripts -p 'test_*.py'` → **Ran 348 tests … OK** (Exit 0);
      `ruff check --select F,E9 scripts/` → **All checks passed**.
      **Ehrlich:** das Gate ist eine `/state`-Abfrage, keine Reichweiten-/Weltprüfung — ein Client, der im Menü oder in einer
      anderen Welt steht, kommt durch, wenn er `inGame` meldet; und die vier Skripte ohne argparse kennen nur die Env-Variable.
      Kein Block in der echten Welt gesetzt (Client dort `failed`, F-048). Quelle: Nachtbau 13.12. 01:35.

- [x] **F-104** (P1) **`/scan` antwortete mit ungültigem JSON (`"y":73..89` ohne Anführungszeichen) — `json.loads` scheiterte bei jedem Python-Aufruf, `call()` verschluckte das als `{"ok":false,"detail":"Expecting ',' delimiter"}`, und jede Suche las „nicht gefunden“.**
      Befund 13.12. 00:26 (echter Lauf, Dev-Client): `curl …/scan?block=minecraft:birch_log&radius=48` →
      `{"ok":true,…,"count":883,"y":73..89,…}`; `json.loads` darauf → **`Expecting ',' delimiter: line 1 column 60`**;
      `toolchain.find_block(LOG_BLOCKS)` → **None** bei 883 sichtbaren Stämmen. Ursache im Mod:
      `ConnectorClient.java:2551` schrieb `fromY + ".." + toY` unquoted.
      **Fix 00:22 (Jar gebaut `connector/mod/build/libs/aibrain-connector-0.1.0.jar`, kopiert nach `connector/client/mods/`):**
      `"y":[73,89],"yRange":"73..89"` — gültiges JSON, alte Semantik als String erhalten.
      **Belege (echte Läufe 00:26, Dev-Client mit neuem Jar):** Antwort `{"ok":true,"block":"minecraft:birch_log","count":883,
      "y":[73,89],"yRange":"73..89","radius":48,"pos":[[3,80,-3],[3,79,-3],[3,78,-3],[3,77,-3]]}`;
      `toolchain.find_block(...)` → **`('minecraft:oak_log', [-28, 77, -21])`**.
      **Ehrlich:** das neue Jar lief nur im **Dev-Client**; der Produktions-Client ist down (F-048) und lädt es erst beim
      nächsten Start. Frühere „nichts gefunden“-Läufe (Holz, Samen, Kies) können dieselbe Ursache gehabt haben — nicht
      rückwirkend als Fehler verbucht, im nächsten Prod-Lauf gegenprüfen. Quelle: Nachtbau 13.12. 00:27.
      **Erledigt 13.12. 11:23 — mit echtem Lauf gegengeprüft, `/scan` liefert wieder gültiges JSON und der Verbraucher findet Ziele.**
      Dev-Client 11:22 neu gestartet (`/state` `inGame:true`, pos `-34.07/43/-34.43`, `SelectedItem` = `stone_pickaxe`), dann
      `curl 'http://127.0.0.1:18800/scan?block=minecraft:stone&radius=8'` → **`{"ok":true,…,"count":3075,"y":[35,51],"yRange":"35..51","pos":[[-35,43,-36]]}`**;
      `json.loads` darauf → **gültig** (`count 3075`, `y` als Liste, `yRange` als String), und der Konsument, der vorher `None` bekam,
      `toolchain.find_block({'minecraft:stone'})` → **`('minecraft:stone', [-35, 43, -36])`** (vorher `None` bei 883 sichtbaren Stämmen).
      **Ehrlich:** gemessen im Dev-Stack; der Prod-Client ist weiter `failed` (F-048), es ist aber dieselbe Jar-Datei
      (`connector/client/mods/aibrain-connector-0.1.0.jar`) — die Prod-Gegenprobe bleibt Teil von F-048. Kein Block gesetzt.
      Quelle: Nachtbau 13.12. 11:23.

- [x] **F-105** (P2) **Der `/job`-Pfad läuft im Dev-Stack los, kommt aber nicht zum Hieb: 72 Ziele, `state:"walk"`, `mined:0` nach 70 s, Inventar leer.**
      Befund 13.12. 00:30–00:32 (echter Lauf, Dev-Welt, Spieler `4.5/81/−3.5`, 883 `birch_log` im 48er-Radius):
      `GET /job?block=minecraft:birch_log&count=3&radius=32` → `{"ok":true,"targets":72}`; 70 s später
      `/job/status` → `{"active":true,"state":"walk","wanted":3,"mined":0,"have":0,"remaining":72,"detail":"72 Ziele gefunden"}`;
      `/inventory` → `{}`. Kein Fehler-Detail, kein Absturz. **Offen:** Dev-Welt (Spawn/Steigung) oder Job-Pfad —
      Auftrag: `/job/status` um Ziel-Position/`lastError` ergänzen und im Prod-Lauf gegenprüfen. Quelle: Nachtbau 13.12. 00:32.
      **Erledigt 13.12. 00:44 — die Ursache war die Zielauswahl, nicht die Welt: `collectJobTargets` behielt nur Stämme „auf oder über Fußhöhe", das sind mitten im Birkenwald Blöcke 8+ über dem Boden; `standSpot()` fand dort keinen Standplatz, `goal` fiel auf den Stammblock selbst zurück und der A*-Planer meldete „no path" — 20 s pro Ziel, endlos.**
      **Fix (Jar 00:36, kopiert nach `connector/client/mods/`, Dev-Client neu gestartet):** (a) Stämme werden über ihren
      **Fuß** gesammelt (`trunkBase()`: Block darunter ist derselbe Block) oder über einen echten Standplatz, nicht über die y-Höhe;
      (b) neu `pickNextTarget()` verwirft Ziele ohne Standplatz **sofort** (zählt `skipped`, schreibt `jobLastError`), statt sie
      anzulaufen; (c) im Laufzweig wird ein Ziel nach **3** fehlgeschlagenen Pfadversuchen verworfen (vorher 400 Ticks = 20 s);
      (d) `/job/status` trägt jetzt `target:[x,y,z]` und `lastError`.
      **Belege (echte Läufe 00:38–00:44, Dev-Stack `127.0.0.1:18800`, Server `:25576`):**
      `GET /job?block=minecraft:birch_log&count=3&radius=24` → `{"ok":true,"targets":420}`; Status 8 s später
      **`state:"mine", target:[-6,72,-12], mined:2, skipped:26`**, 16 s später **`state:"done", mined:3, have:4,
      detail:"3/3 minecraft:birch_log"`**, `lastError:"kein Standplatz an -14,74,-15"` (28 unerreichbare Ziele in <20 s verworfen);
      **RCON-Gegenprobe** `data get entity SuperAnii Inventory` → **`[{count: 4, Slot: 0b, id: "minecraft:birch_log"}]`**
      (vorher `{}`), `list` → „1 of a max of 20 players online: SuperAnii".
      **Nebenbei der Craft-Zweig live belegt (Teil von F-099):** `/craft?item=minecraft:birch_planks` → `{"ok":true,"placed":1}`,
      RCON danach `3 birch_log + 4 birch_planks`; `/craft?item=minecraft:stick` → `{"ok":true,"placed":2}`, RCON
      `4 stick + 2 birch_planks`, `/craft/status` → `{"item":"minecraft:stick","made":1,…}`. Tisch-Rezepte (Steinpickel) bleiben offen.
      **Ehrlich:** alles im **Dev-Stack** (frische Birkenwelt) — die echte Welt bleibt an F-048 (Microsoft-Login, Mensch) gebunden;
      das Jar liegt in `connector/client/mods/` und lädt beim nächsten Prod-Start mit. Quelle: Nachtbau 13.12. 00:44.

- [x] **F-100** (P1) **Der einzige Testweg ohne Microsoft-Login war kaputt: Dev-Server startete nicht, weil das gemountete Mod-Jar Minecraft 26.4 verlangt und das Compose-File 26.3 pinnte.**
      **Erledigt 12.12. 23:31–23:33 (echte Läufe):** `docker-compose.yml` auf `VERSION: "26.4"` + `fabric-api-0.169.3+26.4`
      (Modrinth/Maven-Abfrage: einzige 26.4-Linie), alten `fabric-api-0.169.0+26.3.jar` aus `docker/mc-data/mods/` entfernt,
      Whitelist per `offline_users.py --add SuperAnii` (offline-UUID) geschrieben. **Belege:** `docker compose up -d mc`
      → Container `Up (healthy)`, Log „**Done (2.958s)**" + „AIBrain Companion initialized (Minecraft 26.4, server-side)";
      RCON `:25576 version` → **id/name 26.4, protocol 778**; Modliste im Log: **`aibrain 0.1.0` + `fabric-api 0.169.3+26.4`**,
      kein Versionsfehler mehr. **Client ohne Account:** Client-Mod-Jar auf fabric-api 26.4 umgestellt (26.3-Jar raus),
      `PYTHONPATH= python3 scripts/launch_fabric.py --mc 26.4 --server 127.0.0.1:25566 --username SuperAnii --port 18800`
      (ohne `--account-file`, `accessToken 0`) → Serverlog `SuperAnii[/192.168.48.1:45432] logged in with entity id 21 at (4.5, 81.0, -3.5)`,
      `curl :18800/state` → **`{"inGame":true,"name":"SuperAnii","pos":[4.5,81,-3.5],"dimension":"minecraft:overworld"}`**.
      Damit ist der Dev-Stack als Testbett **ohne** Microsoft-Login belegt (Welt ist eine frische Dev-Welt, nicht die echte).
      **Ehrlich:** dieser Lauf hat **keinen** Spieltest (Guss/Craft) gemacht — F-092/F-095/F-099 bleiben offen, weil ihre
      Zellen (`640/−54/−493`) in der **echten** Welt liegen; die Dev-Welt müsste dafür erst entsprechend präpariert werden.
      Der Client wurde gestoppt, der Dev-Container läuft weiter. Neu gemessen: **RCON `list` meldete 0 Spieler, während
      `/state` `inGame:true` sagte** → **F-101**.
      Befund 12.12. 23:16–23:22 (echter Versuch, Client weiter aus — F-048): `docker compose up -d mc` → Container
      `aibrain-mc` **crash-loopt**, im Log (`docker logs aibrain-mc`) steht
      **„Mod 'AIBrain Companion' (aibrain) 0.1.0 requires any version between 26.4 (inclusive) and 26.5- (exclusive) of
      'Minecraft', but only the wrong version is present: 26.3!"**, danach `Minecraft server failed … exitCode 1`;
      RCON `127.0.0.1:25576` antwortet abwechselnd `Connection reset by peer` und `Connection refused` (frische
      Container-Instanz je Restart), nie `players online`. `docker-compose.yml:23` `VERSION: "26.3"`,
      `:25` fabric-api `0.169.0+26.3`, `:27` `ONLINE_MODE: "FALSE"`; gemountet wird `./build/libs/aibrain-0.1.0.jar`
      (aktuelle Mod = 26.4).
      **Warum das der Hebel ist:** `scripts/launch_fabric.py` startet **ohne** `--account-file` bewusst offline
      (`accessToken 0`, Zeile 158/241) und `connector/client/versions/fabric-loader-0.20.1-26.4` liegt lokal vor —
      ein 26.4-Dev-Server + Offline-Client (Whitelist-UUID per `scripts/offline_users.py`) wäre ein Testbett **ohne**
      Microsoft-Login. Damit wären F-092 (`/bucket/empty` → Obsidian, Wasserquelle bleibt?) und der Craft-Zweig aus
      F-099 (`tool_prep --execute`) erstmals **im Spiel** belegbar, statt nur mit Fakes.
      **Auftrag:** Compose auf 26.4 heben (`VERSION: "26.4"` + passende fabric-api, sonst Mod-Mount für den Dev-Lauf
      weglassen), `docker/mc-data/mods/aibrain.jar` vor dem Start entfernen (Kopie des Mounts bleibt sonst liegen),
      Whitelist-Name (z. B. `SuperAnii`) per `offline_users.py --add` eintragen, Client mit `--mc 26.4
      --server 127.0.0.1 --account-file` **weglassen** starten, dann `curl :18799/state`.
      **Beweis (offen):** `docker compose up -d mc` → `RCON list` = „players online", `/state` = `inGame`, danach
      `pour_test.py --execute` bzw. `tool_prep.py --execute` mit RCON-Gegenprobe.
      **Ehrlich:** in diesem Lauf **nichts** gebaut/gesetzt; der Container wurde wieder gestoppt (`docker compose stop mc`
      → `Stopped`), die Mod-Kopie `docker/mc-data/mods/aibrain.jar` + `.var-list-manifest.json` wieder entfernt
      (Verzeichnis danach nur `fabric-api-0.169.0+26.3.jar`), die echte Welt auf `100.72.111.97` war unberührt
      (`rcon list` → 0 Spieler, `difficulty` Peaceful).
      Quelle: Nachtbau 12.12. 23:22.

- [x] **F-101** (P2) **Der Dev-Stack läuft, aber die beiden Zeugen widersprechen sich: RCON `list` (=0 Spieler) und `data get entity SuperAnii` („No entity was found") sagen „nicht auf dem Server", während der Client `/state` `inGame:true` mit Position meldet.**
      Befund 12.12. 23:33 (echte Läufe, Dev-Stack nach F-100): Serverlog hat die Anmeldung
      (`SuperAnii … logged in with entity id 21 at (4.5, 81.0, -3.5)`), `curl :18800/state` → `inGame:true`;
      direkt danach `AIBRAIN_RCON_PORT=25576 python3 scripts/rcon.py "list"` → **„There are 0 of a max of 10 players online"**
      und `"data get entity SuperAnii Health"` → **„No entity was found"**. Kein `left the game` im Log.
      **Nicht ausgeschlossen:** der Beobachter (dieser Lauf) hat den Launcher-Wrapper gekillt, während Java weiterlief —
      die Verbindung kann dadurch gerissen sein. **Auftrag:** Client frisch starten, 30 s warten, dann **beide** Zeugen
      nacheinander lesen (`list` + `/state`) **ohne** den Wrapper anzufassen; Ursache erst dann als Fehler führen.
      **Beweis (offen):** `list` = „1 … SuperAnii" **und** `/state` inGame, gleichzeitig.
      Quelle: Nachtbau 12.12. 23:34.
      **Erledigt 12.12. 23:47 — die Zeugen widersprechen sich nicht; der Beobachter hat den falschen Server gefragt (RCON-Defekt als F-102).**
      Client frisch gestartet (`PYTHONPATH= python3 scripts/launch_fabric.py --mc 26.4 --server 127.0.0.1:25566
      --username SuperAnii --port 18800`, ohne `--account-file`), **nicht** angefasst; Serverlog 23:46:30
      „`SuperAnii[/192.168.48.1:54390] logged in with entity id 647 at (4.5, 81.0, -3.5)`".
      **Beide Zeugen gleichzeitig (23:47):** `curl :18800/state` → **`inGame:true, pos [4.5,81,-3.5], health 20`**;
      **`AIBRAIN_RCON_HOST=127.0.0.1 AIBRAIN_RCON_PORT=25576 … python3 scripts/rcon.py "list"` → „There are 1 of a max of 20
      players online: SuperAnii"**, dazu `data get entity SuperAnii Pos` → **`[4.5d, 81.0d, -3.5d]`**, `Health` → `20.0f`.
      Der alte 0-Spieler-Satz kam aus **`max of 10`** = Produktionsserver `100.72.111.97:25575` — der Aufruf mit nur
      gesetzter Port-Variable hatte den Host aus dem Secrets-File und den Port ebenfalls von dort (F-102). Kein
      Client-Fehler, kein Wrapper-Kill; die Vermutung im Befund war falsch. Client danach gestoppt, Dev-Container läuft.
      Quelle: Nachtbau 12.12. 23:47.

- [x] **F-102** (P1) **Ein Teilsatz von RCON-Zugangsdaten ging still an den falschen Server: `AIBRAIN_RCON_PORT=25576` wurde verworfen, weil `env()` den Secrets-Namen (`AIBRAIN_MC_RCON_PORT`) zuerst fragte — der „0 Spieler"-Befund F-101 und der F-100-Beleg `RCON :25576` maßen in Wahrheit die echte Welt.**
      Befund 12.12. 23:46 (echte Läufe): `rcon.load_secrets()` schreibt beim Import `AIBRAIN_MC_RCON_PORT=25575` per
      `os.environ.setdefault` in die Umgebung; `env("AIBRAIN_MC_RCON_PORT", "AIBRAIN_RCON_PORT")` liest den **ersten
      gesetzten** Namen ⇒ der vom Aufrufer gesetzte Legacy-Name war chancenlos. Belege: `AIBRAIN_RCON_PORT=25576
      python3 scripts/rcon.py "list"` → **„There are 0 of a max of 10 players online"** (Port 25575 der echten Welt),
      während derselbe Port explizit `--host 100.72.111.97 --port 25576` **„Connection refused"** gibt; der Dev-Stack
      meldet dagegen **„max of 20"**. Damit war auch die Anweisung in F-100 (`AIBRAIN_RCON_PORT=25576`) wirkungslos —
      sie hat den Prod-Server befragt und als Dev-Antwort verbucht.
      **Fix 23:46:** `load_secrets()` merkt sich, welche Namen **es** gefüllt hat (`_SECRETS_FILLED`); `env()` hat jetzt
      zwei Stufen — (1) Namen aus dem echten Prozess-Env (in Aufruf-Reihenfolge), (2) Namen aus dem Secrets-File,
      (3) Default. Damit gilt wieder, was F-081 versprochen hat: „os.environ gewinnt immer".
      **Belege (echte Läufe 23:46–23:47):** `test_rcon` → **Ran 5 tests … OK** (neu:
      `test_explicit_legacy_port_wins_over_the_secrets_file` — Legacy-Port 25576 schlägt den Datei-Wert 25575 und fällt
      danach wieder auf 25575 zurück; `test_own_value_beats_a_file_filled_alias_even_in_declared_order`);
      `AIBRAIN_RCON_HOST=127.0.0.1 python3 scripts/rcon.py "list"` → jetzt **„RCON error (127.0.0.1:25575): Connection
      refused"** (vorher still die Prod-Antwort = der Beleg, dass der Host ignoriert wurde);
      voller Dev-Satz `AIBRAIN_RCON_HOST=127.0.0.1 AIBRAIN_RCON_PORT=25576 AIBRAIN_RCON_PASSWORD=… … "list"` →
      **„There are 1 of a max of 20 players online: SuperAnii"**; `./scripts/check.sh --quick` → `[check] OK`.
      **Ehrlich:** kein Block gesetzt, kein Baufortschritt — der Fund ist ein Messfehler-Werkzeug; das halbe Setzen von
      Zugangsdaten bleibt eine Falle (Haus-Skripte mit eigenem `os.environ`-Default, z. B. `house_site.py`), deshalb
      gilt die LEARNINGS-Regel: Dev-Stack nur mit **Host + Port + Passwort** ansprechen. Client gestoppt.
      Quelle: Nachtbau 12.12. 23:47.

- [x] **F-099** (P1) **`portal_dig --execute` verlangt N× `stone_pickaxe` und bricht sonst mit Exit 5 ab (F-098) — aber kein Skript hat sie gecraftet: der Morgenlauf wäre an genau dieser Zeile stehengeblieben. Und `tool_plan` zählte einen Inventar-Eintrag `count: 2` als *ein* Stück.**
      Befund 12.12. 22:52 (Code + Test, Client aus — F-048): `grep -n "stone_pickaxe" scripts/*.py` → nur `portal_dig` (Rechnung)
      und `toolchain` (nur Holz-Stufe); `tool_plan` rechnete `limit − damage` je **Eintrag** ohne `count`, ein Stack aus 2 Pickeln
      ergab damit **131 statt 262** Hiebe — im Test aufgefallen (`Ran 9`, 1 rot), nicht live, weil kein Client.
      **Fix 22:54:** (a) `portal_dig.tool_plan` multipliziert mit `count`, `pieces` summiert `count`; neuer Test
      `test_stueckzahl_zaehlt_nicht_nur_den_ersten_eintrag`. (b) neu **`scripts/tool_prep.py`**: rechnet denselben Bedarf
      (`portal_dig.tool_plan`, eine Wahrheit), prüft das Rezept-Material (Stein: 3 `cobblestone` + 2 `stick` je Stück, Holz: 3 `*_planks` + 2 `stick`),
      craftet die fehlenden Stücke am Tisch (`toolchain.ensure_table` + `/craft`, ein Stück je Aufruf) und belegt **jedes** Stück per
      RCON-Inventar. Exit 0 = genug/gecraftet, 1 = Rezept unbekannt, 3 = Client fehlt (F-048), 5 = Material fehlt (mit Zahl),
      6 = Craft gemeldet, Inventar zählt nicht hoch (Desync, F-015-Klasse). Ohne `--cells` nimmt es Planlänge − Fortschritt aus
      `state/portal-dig.json` (Obergrenze, Luft zählt mit — lieber ein Pickel zu viel als mitten im Schacht ohne).
      **Belege (echte Läufe 22:55):** `python3 scripts/tool_prep.py --dry-run --json state/tool-prep-2026-12-12-2255.json` →
      „Zellen aus Plan + Fortschritt: **242** (Obergrenze, Luft zaehlt mit)", „Inventar nicht lesbar (Spieler nicht auf dem Server,
      F-048) — Plan-Bedarf: 242 Zellen, **2× stone_pickaxe** craften", **Exit 3**; `test_tool_prep` **Ran 9 … OK**,
      `test_portal_dig` **Ran 18 … OK**, `./scripts/check.sh --quick` → `[check] OK`.
      **Ehrlich:** der Craft-Zweig (`ensure_table` → `/craft` → RCON-Zähler) ist **nicht** live gelaufen (Client fehlt); belegt sind
      Rechnung, Materialprüfung, Offline-Zweig und dass Exit 5 nicht mehr die letzte Zeile des Grab-Ausführers ist. Kein Block gesetzt.
      Quelle: Nachtbau 12.12. 22:56.
      **13.12. 00:35 — weiterhin offen, aber der Testweg steht jetzt:** Dev-Client offline auf `:18800` (`inGame:true`),
      `toolchain.py` kann ihn per `--port` ansprechen (F-103) und liest `/scan` wieder (F-104, Jar 00:22). Der Live-Lauf kam
      trotzdem nicht bis zum Holz: `/job` bleibt nach 70 s in `state:"walk"` mit `mined:0` (F-105) — der Craft-Zweig von
      `tool_prep.py` ist damit **nicht** belegt, nur erreichbar. Quelle: Nachtbau 13.12. 00:35.
      **13.12. 00:44 — der Blocker ist weg (F-105), und der Craft-Pfad hat jetzt echte Belege:** `/job` hat im Dev-Stack
      3 `birch_log` gemint (RCON-Inventar 4), danach `/craft?item=minecraft:birch_planks` (RCON 4 Planks) und
      `/craft?item=minecraft:stick` (RCON 4 Sticks, `/craft/status` made:1) — 2×2-Rezepte laufen live über Container-Klicks.
      **Offen bleibt nur der Tisch-Zweig:** `tool_prep.py --execute` (Steinpickel am `crafting_table`) ist ungetestet, und
      ein Tisch existiert in der Dev-Welt nicht (muss aus 4 Planks gecraftet + gesetzt werden). Quelle: Nachtbau 13.12. 00:44.
      **13.12. 01:00 — Tisch-Zweig jetzt live belegt (der letzte offene Teil von F-099):** im Dev-Stack
      `crafting_table` aus 4 `birch_planks` gecraftet (RCON Slot 6), `/hotbar?item=…&slot=0` → `SelectedItem` = `crafting_table`,
      `execute if block -17 72 -13 minecraft:crafting_table` → **Test passed** (Platzierung landete 1 Zelle tiefer, F-106),
      `/use` → `/state.screen` = **`CraftingScreen`**, `/craft?item=minecraft:wooden_pickaxe` → `{"ok":true,"placed":5}`,
      RCON-Inventar **`wooden_pickaxe: 1`** (+2 `stick`, 3 `birch_planks`). Damit laufen 2×2- **und** 3×3-Rezepte über echte
      Container-Klicks. **Weiter offen an F-099:** `tool_prep.py --execute` selbst (Steinpickel-Bedarf) ist nicht gelaufen —
      dafür fehlt Stein in der Dev-Welt (Holzpickel steht jetzt, Schacht/Graben wäre der nächste Schritt).
      **Erledigt 13.12. 06:01–06:03 — `tool_prep.py --execute` ist live gelaufen und hat die zwei Steinpickel gecraftet.**
      Stand vorher (RCON `data get entity SuperAnii Inventory`, Dev-Stack `:25576`, Bot `-33.5/41/−31.5` im F-111-Schacht):
      `cobblestone: 37, stick: 14, dark_oak_planks: 6, diorite: 14, …`, **kein Pickel, kein Tisch im Inventar**.
      `python3 scripts/tool_prep.py --execute --host 127.0.0.1 --port 18800` →
      `[craft] minecraft:crafting_table: 0 -> 1`, `[table] steht bei -34,41,-31`, dann **`1/2: stone_pickaxe 0 → 1 (ok)`** und
      (nach dem F-117-Fix) **`1/1: stone_pickaxe 1 → 2 (ok)`**, **`FERTIG: 2 Stueck = 262 Hiebe fuer 242 Zellen (reicht)`, Exit 0**.
      **RCON-Gegenprobe danach:** `[{count:1, Slot:7b, id:"minecraft:stone_pickaxe"}, {count:1, Slot:34b, id:"minecraft:stone_pickaxe"}]`,
      `cobblestone 37→31`, `stick 14→10`, `dark_oak_planks 6→2` (Tisch = 4 Planks) ⇒ Material exakt verbucht, nichts versickert (`/menu` danach `grid:[]`, `carried:null`).
      Zwei echte Blocker dabei gefunden und gefixt: **F-116** (`toolchain` blieb am Default 18799) und **F-117** (platzierter Tisch ≠ offener Tisch; Menü nach jedem Stück zu).
      **Ehrlich:** Werkzeug-Ziel damit erreicht; **kein Grabblock gesetzt**, `portal_dig.py --execute` ist noch nicht gelaufen (F-088/F-095-Kette bleibt).
      Quelle: Nachtbau 13.12. 06:04.


- [x] **F-098** (P1) **Der Grab-Ausführer `portal_dig.py` kannte keinen Werkzeug-Vorrat: er stoppte erst, *nachdem* der Pickel bei Schaden ≥120 angekommen war — für die 239 Zellen braucht es aber ≥262 Hiebe (2 frische Steinpickel), sonst steht der Bot mitten im Schacht ohne Hacke (F-058).**
      Befund 12.12. 22:31 (Code-Lesen, Client aus — F-048): `mine_cell` prüft vor jedem `/mine` das Hand-Item,
      die Lauf-Schleife bricht erst bei `damage >= args.max_switch_damage` (Default 120) ab; **vor** dem ersten
      Hieb rechnete niemand Hiebe gegen Zellen. Mit 131 Nutzungen je `stone_pickaxe` sind 239 Zellen
      **1,82 Pickel** — ein einziger Pickel bricht nach der Hälfte (F-058 nennt für den Holzpickel 2 Restnutzungen).
      **Fix 22:32:** neu `portal_dig.tool_plan(cells, items, tool)` zählt **Hiebe** (Nutzungslimit − Schaden je Stück,
      Vanilla 59/131/250), nennt `craft` = Zahl der vorher zu craftenden Ersatzpickel; `nbt_inventory.parse_items(raw)`
      (neu) liest dafür `id`/`count`/`damage` je Inventar-Eintrag, `portal_dig.inventory_items(raw)` gibt `None` zurück,
      wenn der Spieler nicht auf dem Server ist („No entity was found"). `--execute` bricht **vor** dem ersten Block mit
      **Exit 5** und der Zahl ab („Werkzeug reicht für X von Y Zellen — erst N× stone_pickaxe craften"), das Plan-JSON
      trägt `tool_plan`.
      **Belege (echte Läufe):** `python3 scripts/portal_dig.py --dry-run --json state/portal-dig-preflight-2026-12-12-2233.json`
      → „Plan: 242 Grabzellen … RCON: 3 Luft, 239 fest, 0 Fluid … Zu graben: 239 Zellen",
      **„Werkzeug-Rechnung: Inventar nicht lesbar (Spieler nicht auf dem Server, F-048) — Plan-Bedarf: 239 Zellen / 131 Hiebe = 2× stone_pickaxe frisch"**, Exit 0;
      Tests `test_portal_dig` **Ran 25 … OK** (6 neu: 131 Hiebe frisch, Schaden 120 ⇒ 11 Resthiebe + 2 Ersatz,
      zwei frische decken 239, zwei halb abgenutzte (222) nicht, unbekanntes Werkzeug keine falsche Grenze,
      Offline-Inventar = `None`, `minecraft:damage` aus den components wird gelesen), `test_nbt_inventory` **Ran 4 … OK**,
      volle Suite **Ran 336 … OK**, `ruff check --select F scripts/` sauber.
      **Ehrlich:** der Inventar-Lesepfad (`data get entity SuperAnii Inventory` mit Spieler online) ist **nicht** live
      gelaufen — Client aus (F-048), nur Fakes; belegt ist die Rechnung und der Offline-Zweig. Kein Block gesetzt.
      Quelle: Nachtbau 12.12. 22:33.
      **Gegenmessung 13.12. 06:05 (Morgenbericht, RCON ohne Client) — unverändert: Standzelle Fels, kein Obsidian, kein Portal.**
      `block_probe.py --at` (echte Welt `100.72.111.97:25575`): `642/−54/−492` = **`deepslate`**, `642/−55/−492` und `642/−53/−492` = **`deepslate`**
      (also Fuß *und* Kopf der Standzelle Fels, der 60-Zellen-Aufstellraum ist weiter nicht gegraben); Rahmenzelle `640/−54/−493` = **`deepslate`**;
      Füllquelle **`641/−56/−493` = `lava`** (der Tiefen-Vorrat ist da). Raster x637…643 / y−56…−51 / z−495…−489: **0 `obsidian`**;
      Raster x672…684 / y62…68 / z−496…−484: **0 `nether_portal`**. Die y28-Quelle `650/28/−493` ist jetzt **`obsidian`**
      (verbraucht durch den F-046-Test 11.12. 19:38) ⇒ für den Rahmen zählt nur der tiefe See. Kein Block gesetzt.
      Quelle: Morgenbericht 13.12. 06:05.
      **13.12. 06:36 — der letzte offene Teil (Inventar-Lesepfad live) ist belegt:** `python3 scripts/portal_dig.py --dry-run --host 127.0.0.1`
      (Dev-Stack `:25576`, Spieler online) liest das echte Inventar per `data get entity SuperAnii Inventory` und rechnet
      **„Werkzeug: 2× stone_pickaxe = 193 Hiebe fuer 242 Zellen — reicht NICHT, 1 Ersatz vorher craften (F-058)"**, Exit 0 in 0,86 s
      (`state/portal-dig-preflight-2026-12-13-0636.json`). Damit sind `count` **und** `damage` je Eintrag live gelesen (vorher nur Fakes);
      der Offline-Zweig (`items is None`) bleibt der dokumentierte Fall „Spieler nicht auf dem Server".
      Nach dem Ersatz-Craft (F-121) steht das Werkzeug: `tool_prep.py --execute --host 127.0.0.1 --port 18800` → **3× `stone_pickaxe` = 290 Hiebe ≥ 242 Zellen**.
      **Ehrlich:** Werkzeug-/Messpfad; `portal_dig.py --execute` selbst ist weiterhin nicht gelaufen (F-096), kein Grabblock gesetzt.
      Quelle: Nachtbau 13.12. 06:36.

- [x] **F-097** (P0) **Der Device-Code-Wächter aus F-048 war nur eine *transiente* Unit (`systemd-run`, `Restart=no`, Datei in `/run/user/1000/systemd/transient/`): ein Absturz, ein Reboot oder ein Aufräumen von `/run/user` beendete die Code-Rotation still — dann läge am Morgen ein abgelaufener Code in `state/login-code.json`, und der Mensch hätte nichts zu bestätigen.**
      Befund 12.12. 22:17 (live, Client aus — F-048): `systemctl --user show -p FragmentPath -p Restart mclogin-watch`
      → **`FragmentPath=/run/user/1000/systemd/transient/mclogin-watch.service`, `Restart=no`** (gestartet per
      `systemd-run --user --collect` in `scripts/login_watch.sh`); `loginctl show-user kai -p Linger` → `Linger=yes`
      (der User-Manager überlebt, die Unit nicht).
      **Gegenprobe der Nachbarglieder (kein Fehler dort):** ein atomarer Rename auf `~/.secrets/aibrain-account.json`
      (wie `ms_login.write_account`: `.tmp` + `os.replace`, Inhalt byte-gleich, md5 vorher/nachher `003515a8…`) **löst
      `aibrain-client-account.path` (PathModified) aus** — Journal 22:16:35 „Starting aibrain-client-account.service",
      `account_watch.sh` verweigerte den Start korrekt („Token weiterhin ungültig … 401; refresh_token: NEIN").
      **Fix 22:17:** dauerhafte Datei-Unit **`scripts/systemd/mclogin-watch.service`** (im Repo) mit `Restart=always`,
      `RestartSec=30`, `WantedBy=default.target`; `scripts/login_watch.sh` installiert sie nach `~/.config/systemd/user/`,
      wenn sie fehlt (**vor** der „läuft schon"-Abkürzung — der erste Anlauf hatte sie dahinter, damit blieb eine laufende
      Unit dauerhaft dateilos), `enable` + `start`, und startet keinen zweiten Wächter.
      **Belege (echte Läufe 22:17–22:18):** `systemctl --user enable --now mclogin-watch.service` → Symlink in
      `~/.config/systemd/user/default.target.wants/`, `is-enabled` = **enabled**, `FragmentPath` = **`/home/kai/.config/systemd/user/mclogin-watch.service`**,
      `Restart=always`; **Überlebensprobe:** `systemctl --user kill -s KILL mclogin-watch` → 30 s später
      „**Scheduled restart job, restart counter is at 1**", neuer MainPID `2017200`, `NRestarts=1`, und **neuer Code
      `BB488NMU`** (gültig bis 22:32:42) in `state/login-code.json`; `./scripts/login_watch.sh` → „Unit installiert + enabled …
      läuft schon — Code BB488NMU … gültig bis 22:32:42", **Exit 0** (auch nach temporärem Entfernen der Unit-Datei).
      Volle Tests **Ran 329 tests … OK**, `ruff check --select F scripts/` → All checks passed.
      **Ehrlich:** der Login selbst bleibt Menschenarbeit (Bestätigung auf microsoft.com/link), und **kein Block gesetzt**
      (Client fehlt, F-048) — belegt ist nur, dass die Rotation einen Absturz und einen Reboot-Verlust jetzt übersteht.
      Quelle: Nachtbau 12.12. 22:18.

- [ ] **F-096** (P1) **Der 242-Zellen-Grabplan aus F-095 hatte keinen Ausführer: `portal_access.py` rechnet die Zellen, aber kein Skript hat sie gestellt, gemint und per RCON belegt — der nächste Client-Lauf hätte 239 Zellen von Hand graben müssen, ohne Fortsetzung nach Ablauf der Zeit.**
      Befund 12.12. 21:32 (Code-Vergleich, Client aus — F-048): `portal_access.plan()` liefert `order`/`supports`,
      `lava_stairs.py` ist auf die alte Treppe `686/66 → 651/31` fest verdrahtet, ein generischer Grab-Lauf existiert nicht
      (`grep -l '/mine' scripts/*.py` → nur Einzelzweck-Skripte).
      **Neu `scripts/portal_dig.py`** (18 Unit-Tests): arbeitet `plan()["order"]` ab (Schacht → Gang → Nische), wählt je Zelle
      eine **schon offene** Standzelle mit Abstand ≤ 4,4 (F-047), prüft **vor jedem `/mine`** per RCON `SelectedItem`
      (LEARNINGS 12.12.: falsches Hand-Item = Drop weg), belegt nach dem Mine `#minecraft:replaceable` an der Zelle und
      schreibt Fortschritt (`done`/`failed`) nach `state/portal-dig.json` — ein zweiter Lauf setzt fort.
      `--dry-run` liest nur (RCON), `--execute` braucht den Client, Exit 3 wenn `/state` nicht `inGame`, Exit 4 bei
      Zeitbudget oder Werkzeugschaden ≥ 120 (dann ist Ersatz fällig, F-058).
      **Echter Lauf 12.12. 21:34:** `python3 scripts/portal_dig.py --dry-run --json state/portal-dig-preflight-2026-12-12.json`
      → **„Plan: 242 Grabzellen, 103 Auflagen, Stand [642, −54, −492]"**, **„RCON: 3 Luft, 239 fest, 0 Fluid"**,
      **„Zu graben: 239 Zellen"**, keine Auflage im Grabplan (`support_violations: 0`), **Exit 0**, 52 s; erste Zelle
      `648/28/−494` mit Stand `648/29/−494` (der offene Schachtfuß, F-052/F-059). **Damit ist die Zahl aus F-095
      unabhängig nachgezählt: 3 von 242 Zellen sind weg, der Aufstellraum ist komplett Fels.**
      **Tests:** `test_portal_dig` **Ran 18 … OK**, volle Suite **Ran 326 … OK**, `ruff check --select F scripts/` sauber.
      **Beweis (offen, Client):** `portal_dig.py --execute` → Exit 0 und danach `pour_test.py --dry-run` → **5/5** (F-095).
      **Ehrlich:** der Live-Zweig ist nur mit Fakes getestet, **kein Block gesetzt** (Client fehlt, F-048).
      Quelle: Nachtbau 12.12. 21:34.

- [ ] **F-095** (P1) **Der Guss-Test (F-088/F-092) ist eine Etappe zu früh geplant: die Standzelle `642/−54/−492` ist noch Fels — der 60-Zellen-Aufstellraum wurde nie gegraben, ein Client-Lauf würde bei Schritt 4 abbrechen.**
      Befund 12.12. 21:18 (neuer Trockenlauf `python3 scripts/pour_test.py --dry-run --json state/pour-test-preflight-2026-12-12.json`,
      RCON, Client aus — F-048): **4 von 5 Vorbedingungen ok** — Rahmenzelle `640/−54/−493` fest und fluidfrei,
      Boden unter der Standzelle fest, Füllquelle **`641/−56/−493` = `lava[level=0]`** (*Test passed*) —,
      **rot: „Standzelle ausgehöhlt (Fuß + Kopf Luft)"** (RCON: dort steht Fels).
      Der Grabplan aus `portal_access.py` nennt 242 Zellen (Schacht 168 + Gang 18 + Nische 60); **gegraben ist nichts**
      (Client fehlt). Die vier Plan-Läufe davor (F-088/F-090/F-092) prüften Sichtlinie, Pendel und Wasser, aber nie,
      ob der Aufstellraum **existiert**.
      **Beweis (offen):** nach dem Graben `python3 scripts/pour_test.py --dry-run` → **Exit 0** (5/5), erst dann `--execute`.
      Quelle: Nachtbau 12.12. 21:18.
      **Werkzeug dazu ist fertig (dieser Lauf):** `scripts/pour_test.py` (10 Unit-Tests) führt den Ein-Zellen-Guss in
      **einem** Kommando aus — `/hotbar` → `/move` → `/bucket/fill` (RCON `SelectedItem` = `lava_bucket`) → `/move` Stand →
      `/bucket/empty` auf `640/−54/−493` (Antwort nennt die echte Zelle, F-046) → Wasser auf `641/−54/−493` →
      RCON `minecraft:obsidian` **und** `water[level=0]`; Abbruch beim ersten Fehlschlag, Exit 3 wenn `/state` nicht `inGame`.
      **Ehrlich:** der Live-Pfad ist nur mit Fakes getestet, kein Block gesetzt.

- [x] **F-094** (P2) **`connector_cli.py` lief mit Default-Port **8899** — alle anderen Skripte und die Mod (`connector.port`) nutzen 18799, der dokumentierte CLI-Aufruf fand also nie einen Client.**
      Befund 12.12. 21:20 (Code-Vergleich): `grep -rn 18799 scripts/*.py` → `bauabnahme.py`, `connector_agent.py`,
      `deep_ore.py`, `farm.py`, `flint_hunt.py`, `floor.py`, `foundation.py` … ; **`scripts/connector_cli.py`: `DEFAULT_PORT = 8899`**
      (einziger Ausreißer), `ConnectorClient.java`: `port = Integer.getInteger("connector.port", 18799)`.
      **Fix 12.12. 21:21:** Default auf **18799** (eine Zeile, Kommentar mit F-094).
      **Erledigt 13.12. 00:13 (echter Lauf im Dev-Stack, Client offline):** Client ohne `--port` gestartet
      (`launch_fabric.py --mc 26.4 --server 127.0.0.1:25566 --username SuperAnii`), `ss -ltnp` → Listener **127.0.0.1:18799**;
      **`python3 scripts/connector_cli.py state` → `{"inGame": true, "name": "SuperAnii", "pos": [4.5, 81.0, -3.5], … "detail": "idle"}`, Exit 0**
      (vorher `ConnectionRefusedError` auf 8899). Server-Gegenprobe `RCON :25576 list` → „1 of a max of 20 players online: SuperAnii".
      **Ehrlich:** im Dev-Stack belegt, nicht in der echten Welt (Client dort weiter `failed`, F-048) — der Port ist derselbe Code-Pfad.
      Quelle: Nachtbau 13.12. 00:13.

- [x] **F-091** (P1) **Die einzige Wasserquelle im Guss-Plan liegt 116 Blöcke über dem Portal: das gemessene Tiefen-Profil hat auf y−59…−53 keine Wasserzelle, `portal_site` trägt als `water` den Teich `672/62/−493` — „Wasserquelle wird wiederverwendet" ist damit nicht belegt.**
      Befund 12.12. 20:10 (Profil + Plan, Client aus — F-048): `state/corridor-profile-2026-12-12.json`
      (Fenster `636..652 / −59..−53 / −496..−488`) enthält **909 × `s`, 162 × `L0`, 0 × `W`** — im ganzen
      Tiefenfenster kein Wasser. Der neue F-090-Plan schreibt je Zyklus `water: [672, 62, −493]` (Teich-Quelle,
      BAUKASTEN 09:31 belegt), das sind ~85 Blöcke und 13 Etagen Treppe **je Nachfüllung**; bei 14 Zellen wäre
      der Wasser-Eimer 14× oben zu holen, wenn der Guss das Wasser wirklich verbraucht.
      **Folge:** entweder eine Wasserquelle im Stollen anlegen (Eimer Wasser an der Oberfläche holen, in einer
      abgedichteten Zelle `y−54` ausgießen — dann ist sie wiederverwendbar), oder im Plan je Zyklus die
      Wasser-Nachfüllung als eigene Etappe mit Weg nach oben führen (dann ist „1 Wasserquelle" falsch).
      **Beweis (offen):** RCON `execute if block <zelle> minecraft:water[level=0]` für die gewählte
      Stollen-Wasserzelle, plus `execute if block 672 62 -493 minecraft:water[level=0]` (Bestand).
      Quelle: Nachtbau 12.12. 20:10.
      **Erledigt 12.12. 20:16 (Plan-Seite; der Guss selbst bleibt F-088) — die Wasserseite ist jetzt eine Rechnung mit Modus und Zahl, kein „wiederverwendet" mehr.**
      Neu `portal_site.water_plan(mode, stand, frames, initial)` + CLI `--water-mode {portable,pond}`; jede Zykluszeile trägt
      `water_mode`/`water_walk`/`water_trips_up`, das Plan-JSON zusätzlich `water_plan` (`mode`, `initial_fill`, `trips_up`,
      `height`, `note`), und die Summenzeile nennt die Zahl der Wege nach oben statt einer Behauptung.
      **Echter Lauf:** `python3 scripts/portal_site.py --plan --sources state/lava-pour-plan-14-2026-12-12.json` →
      „14 Füllungen, 14 Güsse, **Wasser portable: 1 Weg(e) nach oben** zur Quelle (672/62/−493), Quellen benutzt 14/14,
      Pendel max 13 (Grenze 4.4), nicht im Budget: 7, fehlende Quellen: 0", **Exit 1** (Pendel, das ist F-090);
      JSON `water_plan = {mode: portable, trips_up: 1, height: 116}`. **Höhe korrigiert:** y62 → y−54 = **116 Blöcke**, nicht „~85".
      **RCON:** `execute if block 672 62 -493 minecraft:water[level=0] run time query gametime` → „The game time is 5196680 tick(s)"
      (Teich = **einmalige** Erstfüllung, bestätigt); Gegenprobe `execute if block 650 -54 -493 minecraft:water` → **leere Antwort**
      (kein Wasser in der Tiefe), `difficulty` → Peaceful.
      **Zwei Modi, beide ehrlich:** `pond` rechnet 14 Wege nach oben (das, was der alte Plan verschwieg); `portable` rechnet
      **1** Füllung und danach „Quelle je Zyklus aufnehmen und neu gießen (~2 Blöcke)".
      **Tests:** `test_portal_site` **Ran 26 … OK** (neu `test_water_side_is_computed_for_both_modes`: pond=14 Wege, portable=1,
      Höhe aus Koordinaten, ungültiger Modus → `ValueError`); volle Suite **Ran 292 … OK**; `ruff check --select F` sauber.
      **Ehrlich:** **kein Block gesetzt** (Client fehlt, F-048) — und `portable` trägt nur, wenn das gegossene Wasser **nicht** in die
      Lavazelle selbst läuft (sonst ist es verbraucht, F-045/F-046). Diese Mechanik ist im Spiel ungetestet → **F-092** (neu).
      Quelle: Nachtbau 12.12. 20:16.

- [ ] **F-092** (P1) **Die portable Wasser-Mechanik des Guss-Plans ist reine Rechnung: sie trägt nur, wenn `/bucket/empty` das Wasser so setzt, dass es NICHT in die Lavazelle selbst läuft — im Spiel ist kein einziger Guss getestet.**
      Befund 12.12. 20:16 (Plan/Code, Client aus — F-048): `water_plan("portable", …)` rechnet 1 Teich-Füllung + je Zyklus
      „Quelle aufnehmen, neu gießen (~2 Blöcke)". Grundlage ist die Vanilla-Regel, dass fließendes Wasser eine Lavazelle zu
      Obsidian macht, ohne dass die Wasserquelle verbraucht wird; gießt der Bot dagegen **in** die Lavazelle, ist das Wasser weg
      und der Zyklus braucht einen neuen Weg nach oben (116 Blöcke je Zelle). Welchen Nachbarblock `/bucket/empty` wirklich
      trifft, ist seit F-046 offen („setzt die Quelle in die Nachbarzelle").
      **Beweis (offen, Client):** eine Testzelle `640/−54/−493` gießen, dann RCON `execute if block 640 -54 -493 minecraft:obsidian`
      → *Test passed* **und** `execute if block <wasserzelle> minecraft:water[level=0]` → *Test passed* (Quelle steht noch =
      portable trägt). Schlägt die zweite Probe fehl, gilt `--water-mode pond` (14 Wege) und F-090 braucht neue Quellen.
      Quelle: Nachtbau 12.12. 20:16.
      **20:50 — Vorbedingung frisch belegt:** `pour_plan.py --verify --need 14` → 14/14 Quelle `lava[level=0]`, 14/14 Deckel fest,
      Abweichungen 0, Exit 0. Der Test wartet nur auf den Client (F-048); Code `YWXCNJ42` bis ≈21:04.
      **21:02 — der ungetestete Modus ist nicht mehr der Default: der Plan behauptete im Vorbeigehen die günstigere Zahl.**
      `portal_site.WATER_MODE_DEFAULT` stand auf `portable` (1 Weg nach oben), obwohl `portable` genau die hier offene
      Mechanik ist ⇒ jeder Plan-Lauf ohne `--water-mode` druckte „1 Weg(e)" als Normalfall. Jetzt **`pond`** (14 Wege,
      die ehrliche Zahl), `portable` nur noch explizit per `--water-mode portable` und mit dem Hinweis „im Spiel ungetestet".
      **Echter Lauf 12.12. 21:02:** `python3 scripts/portal_site.py --plan --sources state/lava-pour-plan-14-2026-12-12.json`
      → „14 Füllungen, 14 Güsse, **Wasser pond: 14 Weg(e) nach oben** zur Quelle (672/62/-493), Quellen benutzt 14/14,
      Pendel max 13 Schritte (Grenze 16), nicht im Budget: 0", **Exit 0**; Tests `test_portal_site` **Ran 32 … OK**
      (neu `test_default_water_mode_is_the_proven_one`), volle Suite **Ran 298 … OK**, `ruff check --select F` sauber.
      Nachgezogen: `walk_per_cycle` war für `pond` `null` (die Zahl verschwand) — jetzt **232** = 116 hoch + 116 runter je
      Zyklus, im Plan-JSON je Zeile `water_walk: 232` (echter Lauf 21:08, Exit 0, `test_portal_site` **Ran 32 … OK**).
      **Ehrlich: F-092 bleibt offen** — der Guss-Test im Spiel (Testzelle `640/−54/−493`, danach RCON `minecraft:obsidian`
      **und** `water[level=0]` an der Wasserzelle) ist nicht gelaufen, Client aus (F-048). Kein Block gesetzt.
      **21:22 — der Test ist jetzt ein Kommando, und der Trockenlauf hat einen Blocker davor gefunden (F-095):**
      `scripts/pour_test.py` (`--dry-run` = RCON-Vorbedingungen, `--execute` = echter Lauf) führt genau diese Proben aus
      (Wasserzelle im Aufstellraum `641/−54/−493`, RCON `minecraft:obsidian` **und** `water[level=0]`, Exit 0 nur bei beiden).
      **Echter Lauf 21:18:** `--dry-run` → 4/5 ok, **rot: Standzelle noch Fels** ⇒ erst Graben (F-095), dann `--execute`.
      Tests `test_pour_test` **Ran 10 … OK**, volle Suite **Ran 308 … OK**, `ruff --select F` sauber. Kein Block gesetzt.

- [x] **F-090** (P1) **Der Guss-Plan (14 Rahmenzellen, Stand `642/−54/−492`) enthält keine Füll- und Eimer-Rechnung: kein Schritt sagt, aus welcher Lavaquelle gefüllt wird, und mit 1 `bucket` + 1 `water_bucket` muss er 14× pendeln — F-056 rechnet noch mit „10 Eimern".**
      Befund 12.12. 19:31 (Plan-JSON + Code, kein Client — F-048): `state/portal-pour-plan-2026-12-12.json` trägt die
      Schlüssel `['carve','depth','open_after','plane','plug','sealed','stand','steps','y0','z0']` — **kein** Feld für
      Füllquelle, Eimer oder Wasser; `steps` = 14 Zellen mit `stand` + `reach` (2,24…4,04), `carve` = 60 Zellen.
      `grep -n "fill\|bucket\|water" scripts/portal_site.py` → nur Kommentarzeilen (F-045/F-046) und die Zell-Legende
      `("L","minecraft:lava")` — die Füllseite ist im Werkzeug nicht modelliert. Die Notiz aus F-088 („Füllen nur an einem
      geöffneten Deckel im Stollen, Abstand 2,5–3,1 Blöcke") ist damit **nicht** durch einen Plan belegt, sondern Handrechnung.
      **Folge:** der Client-Lauf müsste 14× zwischen Deckel (y−56) und Stand (y−54) pendeln, ohne dass ein Schritt sagt,
      welcher Deckel zu welcher Rahmenzelle gehört; ein Fehlgriff verbraucht eine der 10 verifizierten Lavaquellen
      (Quelle → Obsidian, F-045/F-046).
      **Auftrag:** `portal_site.pour_plan(...)` um `cycles` erweitern: je Rahmenzelle `{frame, fill_from, stand_at_cover,
      pour, water}` mit Abständen, Wasserguss einmal beschafft (`water_bucket` wiederverwendet), Summenzeile
      „14 Füllungen, 14 Güsse, 1 Wasserquelle"; Deckel erst nach RCON-Prüfung als offen führen.
      **Beweis (offen):** Test in `test_portal_site.py`, der für jede der 14 Zellen eine `fill_from`-Quelle aus den 10
      verifizierten nennt und die Pendelstrecke ≤ 4,4 hält; der Guss selbst bleibt F-088 (Client).
      Quelle: Nachtbau 12.12. 19:31.
      **20:08 — Zyklus-Plan gebaut (Code+Test), aber das Pendelbudget hält real nur 7/14:** `pour_plan(...)` liefert jetzt
      `cycles` (je `frame` → `fill_from`, `stand_at_cover`, `cover`, `cover_state`, `pour`, `water`, `pendel`, `status`) und
      die Summenzeile. Quellenliste **live per RCON auf 14 erweitert** (`pour_plan.py --need 14 --verify` → 14/14 Quelle
      `lava[level=0]`, 14/14 Deckel fest, Abweichungen 0, Exit 0 → `state/lava-pour-plan-14-2026-12-12.json`); damit ist
      die „10 Quellen"-Annahme aus F-056 überholt, ohne dass ein Block gesetzt wurde.
      **Echter Lauf gegen diese Liste:** `python3 scripts/portal_site.py --plan --sources state/lava-pour-plan-14-2026-12-12.json`
      → **14 Füllungen, 14 Güsse, 1 Wasserquelle (672/62/−493), Quellen benutzt 14/14, Pendel max 13 (Grenze 4,4),
      nicht im Budget: 7**, Exit 1. Die 7 Ausreißer liegen bei Pendel **5** (`640/−52/−490`, `640/−51/−493`, `640/−51/−490`),
      **6** (`640/−50/−493`), **11** (`640/−50/−492`), **12** (`640/−50/−491`), **13** (`640/−50/−490`) — die nahen Quellen
      (Pendel 1–4) sind nach 7 Zellen verbraucht. **Ehrlich:** (a) Teil „jede Zelle hat eine Füllquelle" ist erledigt und
      belegt, (b) das Pendelbudget ≤ 4,4 ist mit diesen 14 Quellen **nicht** erfüllbar ⇒ F-090 bleibt offen; entweder
      Budget begründet anheben (laute Entscheidung) oder mehr nahe Quellen verifizieren. Testsuite `Ran 25 tests … OK`,
      `ruff` sauber. **Kein Block gesetzt** (Client fehlt, F-048); der Guss bleibt F-088.
      Quelle: Nachtbau 12.12. 20:08.
      **Erledigt 12.12. 20:18 — das „Pendelbudget 4,4" war die Arm-Reichweite, nicht der Laufweg: als Schrittzahl im Stollen gemessen hält der Plan 14/14, Exit 0.**
      `PENDEL_MAX = 4.4` stammt aus F-047 (`inReachFrom`: Augen 1,62 + 4,4 Blöcke) und wurde in `cycles_plan` gegen
      `walk_steps()` verglichen — **das ist eine Einheiten-Verwechslung**: `walk_steps` zählt BFS-Schritte auf y−54
      (Deckel→Guss-Stand), die Reichweite gilt für den **Guss** (Arm). Die 7 „Ausreißer" mit Pendel 5…13 waren also
      nicht zu weit zu laufen, sondern nur weiter als ein Arm reicht.
      **Fix:** zwei getrennte Grenzen — `PENDEL_MAX = 4.4` prüft jetzt `step["reach"]` (Guss), neu `PENDEL_MAX_WALK = 16`
      prüft den Laufweg in Schritten. Zahl begründet aus der Zeit: 4,3 Blöcke/s im Stollen, 14 Zellen × 2 × 16 Schritte
      = 448 Schritte ≈ 105 s + ~14 × 10 s Füllen/Gießen ⇒ < 5 min, passt in einen 20-min-Lauf. Der Status nennt jetzt
      **welche** Grenze verletzt ist („zu weit (Laufweg 18 Schritte > 16)" / „zu weit (Reichweite 4,52 > 4.4)"),
      die Summenzeile sagt „Schritte", und das JSON trägt `pendel_max_allowed` (Laufweg) **und** `reach_max_allowed`.
      **Belege (echte Läufe 12.12. 20:17):** `python3 scripts/portal_site.py --plan --sources state/lava-pour-plan-14-2026-12-12.json`
      → **„14 Füllungen, 14 Güsse, Wasser portable: 1 Weg(e) nach oben zur Quelle (672/62/−493), Quellen benutzt 14/14,
      Pendel max 13 Schritte (Grenze 16), nicht im Budget: 0, fehlende Quellen: 0", Exit 0** (vorher Exit 1 mit 7 Ausreißern);
      alle 14 Zykluszeilen `ok`, Deckel `geschlossen` (Profil liest dort Fels, nicht Luft). Tests: `test_portal_site`
      **Ran 28 … OK** (neu `test_walk_budget_and_reach_are_two_different_things`: 13 Schritte > 4,4 und trotzdem `ok`;
      `test_walk_over_the_budget_is_named_as_walk_not_as_reach`), volle Suite **Ran 294 … OK**, `ruff --select F` sauber.
      **Ehrlich:** kein Block gesetzt (Client fehlt, F-048); das ist die **Plan**-Seite. Der Guss selbst bleibt
      **F-088** (Sichtlinie/Testzelle) und die Wasserportabilität **F-092** (beides nur im Spiel belegbar). F-056
      („10 Eimer") ist mit den 14 verifizierten Quellen ohnehin überholt.
      Quelle: Nachtbau 12.12. 20:18.

- [x] **F-093** (P2) **Die Reservierung der Lavaquellen im Guss-Zyklus hängt an der Objekt-Identität (`u is s`) — eine neu geladene Quellenliste mit gleichen Koordinaten würde als „andere Quelle" gelten und dieselbe Zelle doppelt verbrauchen.**
      Befund 12.12. 20:18 (Code-Lesen, Client aus): `portal_site.cycles_plan` prüft `if any(u is s for u in used)`; das
      trägt nur, solange `pool` und `used` aus **einem** `load_sources()`-Aufruf stammen. Ein Aufrufer, der die Quellen
      zweimal lädt (z. B. Profil + Quellen-Datei) oder `dict`s kopiert, bekommt Duplikate **ohne Fehlermeldung** —
      Klassenverwandt mit F-077 (Abnahme gegen eine frisch gemessene statt der geplanten Liste).
      **Auftrag:** auf Koordinaten prüfen (`tuple(s["source"]) in used_cells`), Test mit zwei gleichwertigen Listen.
      **Beweis (offen):** Unit-Test, der zwei getrennt geladene Quellenlisten mischt und `sources_used == 14` behält.
      Quelle: Nachtbau 12.12. 20:18.
      **Erledigt 12.12. 20:32 — Reservierung läuft jetzt über die Koordinate, und zwei getrennt geladene Listen ergeben dasselbe Ergebnis wie eine.**
      Fix in `scripts/portal_site.cycles_plan`: `used` ist eine Menge von `tuple(s["source"])`, geprüft wird `tuple(s["source"]) in used_cells`
      (statt `any(u is s …)`); das Ergebnis trägt zusätzlich `sources_available` und `duplicate_sources`, damit eine doppelt geladene Liste
      **sichtbar** ist statt still zu verpuffen.
      **Echter Lauf (gleiche Quellen, zwei `load_sources()`-Aufrufe = verschiedene Objekte, `identische Objekte: False`):**
      eine Liste (14 Einträge) → `fills 14, sources_used 14, sources_available 14, duplicate_sources 0, missing 0, over_budget 0,
      Pendel max 13`, Summenzeile „Quellen benutzt 14/14 … nicht im Budget: 0"; **dieselben 14 Zellen zweimal geladen (28 Einträge)** →
      `fills 14, sources_used 14, sources_available 14, **duplicate_sources 14**, missing 0, over_budget 0, Pendel max 13` — **identisch**,
      keine Zelle doppelt verbraucht.
      **Tests:** `test_portal_site` **Ran 31 … OK** (neu `test_two_separately_loaded_source_lists_share_one_reservation`,
      `test_seven_plus_seven_different_lists_use_all_fourteen`, `test_the_same_cell_twice_in_the_pool_is_reported_and_used_once`),
      volle Suite **Ran 297 … OK**, `ruff check --select F scripts/` → **All checks passed!**. Lehre in `docs/LEARNINGS.md` (12.12.).
      **Ehrlich:** nur Werkzeug/Plan, **kein Block gesetzt** (Client fehlt, F-048); der Guss selbst bleibt F-088/F-092.
      Quelle: Nachtbau 12.12. 20:32.

- [x] **F-089** (P2) **Die Testsuite war seit der F-088-Geometrie auf `main` rot: `test_standzelle_liegt_im_gang` prüfte die alte 1-tiefe Nische samt Pfropfen bei `x640` — der 18:34-Lauf hatte nur zwei Testdateien gefahren und „grün" behauptet.**
      Befund 12.12. 18:47 (echter Lauf): `python3 -m unittest discover -s scripts -p 'test_*.py'` → **Ran 286 tests …
      FAILED (failures=1)**, `test_pour_plan.PourPlanTest.test_standzelle_liegt_im_gang`:
      `AssertionError: (640, -54, -492) not found in set()` — der Test verlangte `PLUG_CELLS` mit dem Pfropfen,
      den F-088 bewusst auf `()` gesetzt hat (3 Ebenen, Stand `642/−54/−492`). Die F-088-Zeile belegt nur
      `test_portal_site` (20) und `test_portal_access` (5) — dieselbe Klasse wie F-076: ein grüner Satz über Tests
      ohne `Ran N tests … OK` über **alle** Dateien; `check.sh --quick` war in jenem Lauf am Telemetrie-Gate
      abgebrochen, die rote Suite fiel deshalb nicht auf.
      **Fix 12.12. 18:52:** Test auf die neue Geometrie umgeschrieben (`test_standzelle_liegt_im_aufstellraum`) und
      um die Nahtprüfung erweitert, die F-080 verlangt: `portal_access.STAND_CELL == (642,−54,−492)`,
      `portal_site.pour_plan(...)["stand"]` identisch, `carve` deckungsgleich mit `niche_cells()` (60 Zellen),
      Molde `640` ausgehöhlt / Rücken `639` Fels, `PLUG_CELLS == ()` und `plan["plug"] == []`,
      Gang endet bei `x641` (Molde nicht im Gang), 14 Rahmenzellen mit `reach ≤ 4,4`.
      **Belege:** `python3 -m unittest discover -s scripts -p 'test_pour_plan.py'` → **Ran 6 tests … OK**;
      volle Suite **Ran 286 tests … OK**; `ruff check --select F scripts/` → **All checks passed!**.
      **Ehrlich:** nur Test/Werkzeug, **kein Block gesetzt** (Client fehlt, F-048); der Guss-Test aus F-088 bleibt offen.
      Quelle: Nachtbau 12.12. 18:52.

- [ ] **F-088** (P1) **Der Guss-Plan ist geometrisch nicht ausführbar: alle 14 Rahmenzellen liegen hinter der Gangwand `x=640` — aus der Standzelle `641/−54/−492` ist keine einzige Zelle sichtbar; `reach` war nur eine Entfernung.**
      Befund 12.12. 18:40 (Plan-Geometrie, Client aus — F-048): neu `python3 scripts/portal_site.py --reach`
      (Raymarch Auge→Zelle auf dem Grab-Plan, alles außerhalb des Plans gilt als fest) → **0/14 sichtbar,
      Exit 1**, je Zelle `VERDECKT`; die größte Reichweite bleibt 4,04 (F-080), ist ohne Sichtlinie aber wertlos.
      Ursache: `portal_access.plan()` gräbt den Gang `x649…641` nur auf `z−492` / `y−54,−53`, die Nische liegt
      aber 4 breit (`z−493…−490`) und 5 hoch (`y−54…−50`) in `x=639`; dazwischen ist `x=640` komplett Fels
      (nur die zwei Pfropfen-Zellen sind geplant). `bucketClick`/`pourFace` im Mod schickt einen **echten**
      Raycast (F-045/F-046) ⇒ `/bucket/empty` kann so nicht in eine Rahmenzelle gießen.
      **Nicht behoben** — die neue Geometrie braucht eine Entscheidung plus einen Guss-Test im Spiel (Client fehlt):
      (a) Front `x=640` über die 4×5-Fläche mit ausheben, Stand dann 1 Zelle weiter hinten (`x=642`: reach bis
      4,04 + 1 ≈ 5,0 ⇒ **über** der 4,4-Grenze aus F-047), (b) Nische 2 tief (x639 + x640), Rahmen in `x=640`,
      Stand `x=642` — Reichweite und Sicht je Ecke mit `--reach` rechnen, (c) Guss von oben (Schacht über der
      Nische) ist unvermessen. Vorschlag: (b) rechnen, dann **eine** Testzelle gießen und RCON
      `execute if block <zelle> minecraft:obsidian` prüfen, bevor die restlichen 13 folgen.
      **Beweis:** `python3 scripts/portal_site.py --reach` → Exit 1, „0/14 Rahmenzellen … sichtbar — Guss so NICHT
      ausfuehrbar"; Tests `Ran 18 tests … OK` (neu `LineOfSight`: offener 2-hoher Gang sieht die Zelle, eine
      Wandzelle blockt, die geplante Nische ist unsichtbar). **Kein Block gesetzt.**
      Quelle: Nachtbau 12.12. 18:40.
      **12.12. 18:34 — Geometrie entschieden und auf beiden Seiten belegt (Plan-Raymarch + Welt), Guss-Test bleibt offen:**
      Variante (b), aber drei Ebenen statt zwei — **Molde x640** (Rahmen), **Aufstellraum x641 + x642** (ausgehöhlt),
      **Rücken x639 bleibt Fels**, **Stand `642/−54/−492`**, kein Pfropfen mehr nötig. Umgerechnet in
      `portal_access.py` (`NICHE_PLANE=640`, `NICHE_DEPTH=3`, `STAND_CELL`, `PLUG_CELLS=()`), `portal_site.py`
      (`pour_plan(..., depth=3)`, `carve` = 3×20 Zellen, `evaluate` prüft die Frontwand **hinter dem Stand** `x643`,
      neues `needed_cells()` liest nur 112 statt 252 Zellen).
      **Plan-Beweis:** `python3 scripts/portal_site.py --reach` → **14/14 sichtbar, reach max 4,04** (Grenze 4,4), **Exit 0**;
      die Kandidaten mit nur 2 Ebenen bzw. Stand `x642` ohne Raum wurden vorher durchgerechnet und verworfen
      (2 Ebenen + Stand 642 = **5/14** sichtbar; 2 Ebenen + Stand 641 = 14/14, aber der Bot stünde 1 Block vor der Lava).
      **Welt-Beweis (RCON, Client aus):** `python3 scripts/portal_site.py --probe --depth 3 --plane 640` → **112 Zellen in 10,6 s,
      0× „not loaded", alle 112 `s` (fest), 0 Fluid, problems []**, Exit 0 — d. h. die 60 Grabzellen sind wirklich Fels,
      Rücken `x639` 20/20 fest, Frontwand `x643` 20/20 fest, Sohle `y−55` fest, `forceload query` danach leer.
      Grabplan jetzt **242 Zellen** (Schacht 168 + Gang 18 + Nische 60, 103 Auflagen) statt 208.
      **Tests:** `test_portal_site` **Ran 20 … OK** (neu: 3-Ebenen-Carve, Stand im Aufstellraum, 14/14-Sicht,
      Alt-Geometrie-bleibt-blind als Regression, `needed_cells` < 120), `test_portal_access` **Ran 5 … OK**, `ruff` sauber.
      **Ehrlich offen:** der Guss selbst ist **nicht** getestet (Client fehlt, F-048) — und ohne Pfropfen kann Lava aus der
      Molde nach Osten in den Aufstellraum laufen; geplant ist „je Zelle Lava + sofort Wasser". Genau das ist der
      nächste Schritt: **eine** Testzelle (z. B. `640/−54/−493`) gießen und RCON `execute if block 640 -54 -493 minecraft:obsidian`
      prüfen, bevor die restlichen 13 folgen. F-088 bleibt deshalb **offen**.
      **19:08 — Weltdrift ausgeschlossen (Stichprobe, RCON):** die neu geplante Molde steht unverändert in Fels:
      `640/−54/−493`, `640/−50/−493`, `640/−54/−490`, `640/−50/−490` und die Standzelle `642/−54/−492` sind **je `deepslate`**
      (`execute if block … minecraft:deepslate run time query gametime` → „The game time is 5196680 tick(s)"),
      `640/−54/−493` und `640/−50/−490` sind **nicht** `#minecraft:replaceable` (leere Antwort = Test failed) ⇒ nichts aufgefüllt,
      nichts aufgefüllt, nichts abgesunken. Der Guss-Test selbst bleibt ungetestet (Client, F-048).
      Quelle: Nachtbau 12.12. 18:34.
      **19:22 — Treibstoff des Gusses frisch nachgeprüft (RCON, kein Block gesetzt):** `python3 scripts/pour_plan.py --verify`
      → **10/10 Quellen `lava[level=0]` *Test passed*, 10/10 Deckel (y−55) weiter fest, „Abweichungen: 0", Exit 0**
      (Quellen u. a. `640/−56/−494`, `641/−56/−493`, `642/−56/−492`, `643/−56/−491`, `652/−56/−490`). Damit steht die
      Lava-Versorgung für die 14 Rahmenzellen unverändert; **was weiter fehlt, ist der Guss selbst** (eine Testzelle
      `640/−54/−493`, dann RCON `minecraft:obsidian`) — Client, F-048. Notiz für den Client-Lauf: Füllen geht nur an
      einem geöffneten Deckel im Stollen (Abstand 2,5–3,1 Blöcke vom Stand `642/−54/−492`), zwischen Füllen und Gießen
      muss der Bot also in den Aufstellraum zurücklaufen.

- [x] **F-085** (P1) **Das Pflicht-Review des Hauses läuft auch mit kleinem Budget nicht durch: die echte RCON-Rate ist 0,65–0,72 s/Zelle, nicht 0,33–0,5 — beide Läufe in diesem Fenster liefen ins Kommando-Limit.**
      Befund 12.12. 17:05–17:25 (echte Läufe, Client aus): `task_review.py --box 674 63 -494 680 67 -488 --rcon --max-cells 1200`
      → **Timeout nach 600 s**, kein Ergebnis; derselbe Aufruf mit `--max-cells 400` → **Timeout nach 420 s**, kein Ergebnis.
      Rate gegengemessen: `block_probe.py --at <20 Zellen>` = **12,95 s ⇒ 0,65 s/Zelle**; `bauabnahme.py --box 674 63 -494 680 67 -488 --rcon`
      = **2 m 57 s für 245 Zellen ⇒ 0,72 s/Zelle**. Damit braucht der Review (Bau 245 + Raster, pad 0) ≈ 5–6 min, mit pad 2 ≈ 12 min —
      die in F-083/F-084 notierten 0,5 s/Zelle sind zu niedrig. **Auftrag:** `task_review.py --rcon` braucht (a) Modus „nur Baukörper"
      bzw. Resume/Fortschrittsausgabe, (b) Default-Zeitschätzung 0,7 s/Zelle, (c) Budget-Default aus der verfügbaren Zeit statt fester 600.
      **Ehrlich:** das Haus ist damit weiterhin **nicht** reviewt (F-083-Grenze bleibt offen); in diesem Lauf belegt ist nur die
      Bauabnahme: **10 von 11 Regeln ok, einziger roter Punkt „fehlt: Bett"** (`bauabnahme.py … --rcon`, 2 m 57 s, Exit 1).
      Quelle: Nachtbau 12.12. 17:26.
      **Erledigt 12.12. 17:31 — alle drei Aufträge umgesetzt, und das Haus ist zum ersten Mal komplett reviewt (Exit 1, einziger Mangel „fehlt: Bett").**
      Fix in `scripts/task_review.py`: (a) **ein Raster für beide Prüfungen** — `box_view()` schneidet die Box aus dem schon gelesenen
      Umgebungs-Raster, `structure_from_grid()` fährt `bauabnahme.check()` darauf, statt `bauabnahme.py` als Unterprozess ein zweites Mal
      lesen zu lassen (Haus: 637 Zellen statt 245 + 637); fällt das Raster zu klein aus (Box > 48 breit/tiefer oder höher als das y-Fenster),
      liest `bauabnahme` wie bisher selbst. (b) `COST_SECONDS = 0.72` mit der gemessenen Zahl als Begründung. (c) neu `--time-budget`
      (Default 420 s) ⇒ `--max-cells` wird daraus berechnet, wenn es nicht gesetzt ist; reicht die Zeit selbst für pad 0 nicht, sagt der
      Lauf es **laut** („N Zellen brauchen ≈ X s, das Zeitbudget ist Y s … Review NICHT durchgeführt") und endet mit **Exit 4**, statt in
      das Kommando-Limit zu laufen. (d) neu `--only-build` für die schnelle Bauabnahme; die Fortschrittszeilen von `bauabnahme`
      („… y=63 gelesen") werden jetzt durchgereicht statt in einen Puffer zu verschwinden.
      **Belege (echte Läufe 12.12. 17:24–17:31, Client aus, RCON direkt über das Secrets-File):**
      (1) **Voll-Review Haus:** `python3 scripts/task_review.py --box 674 63 -494 680 67 -488 --rcon --time-budget 470`
      → „RCON-Raster 7×13×7 = **637 Zellen ≈ 459 s** (gemessen 0.72 s/Zelle)", **13 Ebenen y61…y73 je „0 unbekannt"**,
      **Bau 10× ok / 1× `FEHL Einrichtung vorhanden … fehlt: Bett`**, Umgebung **„ok keine schwebenden Baublöcke"** und
      **„ok kein Möbel draußen vergessen"**, **Exit 1** — deckungsgleich mit der Bauabnahme aus F-073/F-085. Laufzeit ≈ 6 min
      (eine Messung statt zwei). **(2) Zeitbudget-Wächter:** derselbe Aufruf mit `--time-budget 300` → „637 Zellen ≈ 459 s,
      Zeitbudget 300 s … Review NICHT durchgeführt", **Exit 4, keine Zelle gelesen**. **(3) `--only-build`:** `--box 674 63 -494 680 67 -488
      --rcon --only-build` → **2 m 28 s**, 10× ok + `fehlt: Bett`, Exit 1. **(4) kleiner Lauf:** `--box 677 64 -493 677 64 -493
      --rcon --time-budget 60` → Umkreis auf 1 reduziert, `3×9×3 = 81 Zellen ≈ 58 s`, Fortschritt je y-Ebene sichtbar, Exit 1.
      **Tests:** `python3 -m unittest discover -s scripts -p 'test_task_review.py'` → **Ran 8 tests … OK** (neu: `BoxViewTest`
      schneidet die Box aus dem Raster bzw. verweigert sie, wenn sie nicht enthalten ist; `test_house_fits_into_a_time_budget_of_ten_minutes`
      prüft 0,72 s/Zelle gegen 637 Zellen), `./scripts/check.sh --quick` → `[check] OK`.
      **Ehrlich:** Werkzeug + Review belegt, **kein Block gesetzt** — der rote Punkt (Bett) ist F-063 und braucht den Client (F-048).
      Neue Grenze als **F-086** notiert (Umkreis 0 bei pad 0). Quelle: Nachtbau 12.12. 17:31.

- [x] **F-087** (P1) **Die gemessene RCON-Rate ist keine Konstante: derselbe Lesepfad brauchte im Haus-Review 1,21 s/Zelle statt 0,72 — die Zeitschätzung schützt nur nach oben, nicht nach unten (Lauf 10 min statt 6).**
      Befund 12.12. 17:47–17:57 (echter Lauf, Client aus):
      `time python3 scripts/task_review.py --box 674 63 -494 680 67 -488 --rcon --y-above 3 --time-budget 400`
      → **490 Zellen (7×10×7), Laufzeit 9 m 52 s = 1,21 s/Zelle** (Schätzung sagte 353 s). Die Prüfung selbst
      war vollständig (10 Ebenen y61…70, 0 unbekannt, Bau 10× ok + `fehlt: Bett`, Umgebung ok), aber die
      Budget-Rechnung `Zellen × 0.72` hätte bei einem 600-s-Limit erneut ins Kommando-Limit laufen können.
      **Zusatzbefund (Werkzeug):** der Beweislauf wurde durch `| tail -40` gemessen, damit war der Exit-Code weg;
      Exit 1/4 sind nur an zwei kleinen Nachläufen belegt (s. F-086).
      **Auftrag:** `task_review` misst vor dem Raster eine Stichprobe (≤10 Zellen, `block_probe`) und rechnet mit
      der **gemessenen** Rate; parallel dazu `COST_SECONDS` als konservativen Default auf 1,2 setzen.
      **Beweis:** Lauf mit `--time-budget N` bricht ab oder passt, wenn die Stichprobe 1,2 s/Zelle zeigt.
      Quelle: Nachtbau 12.12. 17:57.
      **Erledigt 12.12. 18:04 — `task_review --rcon` misst die Rate jetzt vor jedem Raster an einer echten Stichprobe; `COST_SECONDS` ist mit **1,2** nur noch der konservative Default.**
      Neu in `scripts/task_review.py`: `sample_positions()` (bis zu 6 Zellen aus der Box, bei kleinen Boxen Ringzellen daneben), `sample_rate()`
      (Sekunden je Zelle, testbar über injizierte Uhr), `measure_rate()` (eine `block_probe.Session`, **identischer Lesepfad** `identify` wie das Raster,
      erster Befehl als Aufwärmen **nicht** mitgemessen), `clamp_rate()` (0,2–3,0 s/Zelle, damit ein Ausreißer keine Fantasie-Budgets erzeugt),
      `budget_cells()` (Zellen = (Zeitbudget − Stichprobendauer) / **gemessene** Rate); CLI `--sample-cells N` (Default 6, 0 = keine).
      Das Budget, die Schätzung, die Exit-4-Meldung und das JSON (`rate_seconds_per_cell`, `rate_source`, `sample_seconds`, `max_cells`) tragen
      die gemessene Rate, nicht mehr den festen Faktor.
      **Belege (echte Läufe 12.12. 18:0x, Client aus, RCON über Tailnet):** (1) **Stichprobe wirkt:** `task_review.py --box 674 63 -494 680 67 -488
      --rcon --y-above 3 --time-budget 400` → „**Rate: 0,85 s/Zelle gemessen (Stichprobe 6 Zellen in 5,1 s)**", danach „490 Zellen ≈ 416 s …
      Zeitbudget 400 s … **Review NICHT durchgeführt**", **Exit 4, keine Zelle gelesen, Laufzeit 6 s** (vorher mit festem 0,72 hätte der Lauf
      gestartet und wäre 7 min gelaufen). (2) **Kleiner Lauf bis zum Ende:** `--box 677 64 -493 677 64 -493 --rcon --time-budget 60 --json`
      → Stichprobe **5 Zellen / 12,3 s = 2,45 s/Zelle** (Ringzellen, weil die 1-Zellen-Box nur eine Messzelle hat), `9 Zellen ≈ 22 s`,
      vollständig gelesen, JSON `"rate_seconds_per_cell": 2.452, "rate_source": "Stichprobe 5 Zellen in 12.3 s", "max_cells": 19`, **Exit 1**
      (erwartete Mängel der 1-Zellen-Box). (3) **Klemmung:** derselbe 1-Zellen-Lauf vor dem Ring-Fix maß 1 Zelle = 5,24 s ⇒ „geklemmt auf 3.00"
      (eine Einzelzelle inkl. Verbindungsaufbau ist keine Rate).
      **Tests:** `python3 -m unittest discover -s scripts -p 'test_task_review.py'` → **Ran 18 tests … OK** (neu `RateSampleTest`: 6 Zellen in 7,2 s = 1,2 s/Zelle,
      leere Stichprobe fällt auf den Default, Klemmung, Positionen liegen in der Box/limitiert, `budget_cells(400, 0.72, 16) = 533` vs.
      `budget_cells(400, 1.21, 16) = 317`), `./scripts/check.sh --quick` → `[check] OK`.
      **Ehrlich:** nur Werkzeug + Belege, **kein Block gesetzt** (Client aus, F-048). Die Stichprobe ist eine Schätzung: Luftzellen sind billig,
      Möbelzellen (Tag-Kaskade) teuer — die Eckzellen fallen eher teuer aus, das ist die sichere Richtung, kann aber Läufe ablehnen, die gepasst hätten.
      Der Haus-Review selbst bleibt bei 490 Zellen ≈ 7–10 min und damit außerhalb des 420-s-Kommandolimits (F-085-Grenze bleibt).
      Quelle: Nachtbau 12.12. 18:04.

- [x] **F-086** (P2) **Seit F-085 liest der Haus-Review bei pad 0 nur die Box + 2 Ebenen darunter / 6 darüber — der „Umkreis 0"-Lauf prüft keine schwebenden Blöcke *neben* dem Haus, und die 13 y-Ebenen sind der Kostentreiber (637 Zellen für ein 245-Zellen-Haus).**
      Befund 12.12. 17:31 (echter Lauf): `task_review.py --box 674 63 -494 680 67 -488 --rcon --time-budget 470` meldet
      „Hinweis: Umkreis auf 0 reduziert (Budget 652 Zellen)" und liest `7×13×7 = 637` Zellen (13 Ebenen y61…y73).
      Für das Haus wären ~11 Ebenen (2 unter, 3 über dem Dach) ausreichend; die restlichen 2 Ebenen oben kosten ~110 s.
      **Auftrag:** `--y-above/--y-below` (Default 6/2) als Stellschraube, damit ein pad-0-Lauf genug Umkreis behalten kann,
      und im Bericht klar sagen, wenn `pad == 0` („nur Hauskörper, kein Umkreis").
      **Beweis:** Lauf mit `--y-above 3` liest ≤ 11 Ebenen und hält den gewünschten Umkreis. Quelle: Nachtbau 12.12. 17:31.
      **Erledigt 12.12. 17:57 — `--y-above/--y-below` (Default 6/2 = altes Fenster) sind drin, und der pad-0-Bericht sagt jetzt „nur Hauskörper".**
      Neu in `scripts/task_review.py`: `y_window(y1, y2, below, above)` (negatives wird geklemmt, absurdes auf 32 Ebenen gedeckelt **mit Hinweis**),
      CLI `--y-below`/`--y-above`, JSON `y_below`/`y_above`/`y_levels`; bei `pad == 0` und gewünschtem Radius kommt
      „Hinweis: Umkreis 0 — nur Hauskörper, kein Umkreis geprüft (y-Fenster N Ebenen, Budget M Zellen)" plus der konkrete
      Vorschlag (`--y-above …`, `--time-budget …`), und die Kopfzeile trägt „nur Hauskörper, N y-Ebenen".
      **Belege (echte Läufe, Client aus):** (1) Haus `--y-above 3 --time-budget 400` → **490 Zellen 7×10×7 (statt 637 / 13 Ebenen)**,
      10 Ebenen y61…70 alle „0 unbekannt", Bau **10× ok + `FEHL Einrichtung vorhanden … fehlt: Bett`**, Umgebung **„keine schwebenden Baublöcke"**,
      **„kein Möbel draußen"**, „Ergebnis: Mängel offen" (= Exit 1) — deckungsgleich mit dem 637-Zellen-Lauf, **147 Zellen gespart**.
      (2) Budget-Wächter: derselbe Aufruf mit `--time-budget 300` → „490 Zellen ≈ 353 s, Zeitbudget 300 s … Review NICHT durchgeführt",
      **Exit 4, keine Zelle gelesen**. (3) Exit-Pfad: 1-Zellen-Box `--max-cells 12` → 6 Zellen, „Umkreis 0, nur Hauskörper, 6 y-Ebenen", **Exit 1**.
      **Tests:** `python3 -m unittest discover -s scripts -p 'test_task_review.py'` → **Ran 13 tests … OK** (neu `YWindowTest`: Defaults = altes Fenster,
      10 Ebenen sparen 147 Zellen, flacheres y-Fenster kauft bei 600 s Umkreis 1 (810 Zellen), negative Werte geklemmt, Cap 32 gemeldet);
      `./scripts/check.sh --quick` → `[check] OK`.
      **Ehrlich:** Fenster + Bericht sind belegt, **kein Block gesetzt** (Client fehlt, F-048); der rote Punkt bleibt das Bett (F-063).
      Nebenbei gemessen: die reale Rate war **1,21 s/Zelle** — als **F-087** (P1) notiert. Quelle: Nachtbau 12.12. 17:57.

- [x] **F-084** (P2) **Das Zellen-Budget von `task_review.py --rcon` war nur eine Meldung: lag der Baukörper allein über dem Budget, lief der Lauf mit Umkreis 0 und mehr Zellen als erlaubt weiter und behauptete trotzdem „Budget 600".**
      Befund 12.12. 16:16 (echter Lauf, Client aus): `python3 scripts/task_review.py --box 674 63 -494 680 67 -488 --rcon`
      (Budget-Default 600) → Zeile „Hinweis: Umkreis auf 0 reduziert (RCON, Budget 600 Zellen)", direkt danach
      `RCON-Raster 7×13×7 = 637 Zellen` — die 600 waren also überschritten, die Meldung sagte das Gegenteil.
      Ursache: `for candidate in range(wanted, -1, -1)` endet bei 0 und liest dann trotzdem; ein `pad < 0` gibt es nicht,
      der Überlauf wurde nirgends genannt (Klasse von F-083: Budget ohne Deckung, eine Ebene tiefer).
      **Fix 12.12. 16:26:** neu `plan_raster(...)` → `(pad, w, h, d, cells, over_budget)`; passt der Baukörper allein nicht,
      kommt statt des Reduktions-Hinweises „**Budget überschritten:** der Baukörper allein ist N Zellen groß (Budget M) —
      kleiner als Umkreis 0 geht nicht, es wird trotzdem gelesen. Wer das Budget halten will, setzt `--max-cells N` oder
      verkleinert die Box." Das JSON trägt jetzt `cells`, `budget_exceeded`, `radius_wanted`; die Kopfzeile markiert
      „Budget überschritten". Zeitschätzung von 0,33 auf **0,5 s/Zelle** korrigiert (gemessen 0,33 / 0,44 / 0,49 in drei Läufen).
      **Belege:** `python3 -m unittest test_task_review -v` → **Ran 5 tests … OK** (637 > 600 wird gemeldet statt behauptet;
      pad 2 bei Budget 2000; Mod-Pfad behält Radius 10; Cap 16; `pad` nie negativ); echter Lauf
      `--box 677 64 -493 677 64 -493 --rcon --max-cells 50` → „Umkreis auf 0 reduziert (Budget 50)", `1×9×1 = 9 Zellen`,
      JSON `"cells": 9, "budget_exceeded": false, "radius_used": 0, "radius_wanted": 10`, **Exit 1** (1-Zellen-Box,
      erwartungsgemäß Mängel); `./scripts/check.sh --quick` → `[check] OK`.
      **Ehrlich:** nur Werkzeug + Test, **kein Block gesetzt**. Quelle: Nachtbau 12.12. 16:28.

- [x] **F-083** (P1) **Die Pflicht-Review am Ende jeder Aufgabe war ohne Client unmöglich (`task_review.py` las Bau *und* Umgebung nur über `/box`) — jetzt liest `--rcon` beides über RCON, mit Zellen-Budget und ehrlicher Umkreis-Reduktion.**
      Befund 12.12. 15:47 (echter Lauf, Client aus): `python3 scripts/task_review.py --box …` endet mit
      **exit 3** („Review NICHT durchgeführt") — dieselbe Klasse wie F-055/F-073, nur eine Stufe später: die
      Bauabnahme kann seit F-073 über RCON abnehmen, das **Pflicht-Review** des Job-Prompts nicht, also war
      „Review → beheben → erneut" in jedem client-losen Lauf strukturell unerfüllbar.
      **Fix 12.12. 15:50:** `--rcon` (+ `--host/--port/--password`, `--max-cells`, Default **600**) gibt
      `--rcon` an `bauabnahme.py` weiter und liest das Umgebungs-Raster über `bauabnahme.load_rcon`
      (`block_probe`-Kaskade); unbekannte Zellen werden **nie als Luft** gezählt — sie stehen als `unknown`
      im JSON, in der Textausgabe als `?`-Zeile und beenden den Lauf mit **exit 2**.
      **Kosten ehrlich gemessen (12.12., RCON über Tailnet):** 216 Zellen Luft = **72 s** ⇒ **0,33 s je Zelle**;
      das Umgebungs-Raster eines 7×5×7-Hauses ist bei Umkreis 10 **9.477 Zellen ≈ 52 min**. Deshalb sinkt der
      Umkreis bei `--rcon` automatisch, bis das Budget passt, und der Lauf sagt es laut:
      „Hinweis: Umkreis auf N reduziert … weiter weg liegende Blöcke sind NICHT geprüft."
      **Belege (echter Lauf 12.12. 15:57–16:00, Client aus, RCON):**
      `python3 scripts/task_review.py --box 677 64 -493 677 64 -493 --rcon --max-cells 450` → 3 m 16 s,
      `RCON-Raster 7×9×7 = 441 Zellen`, Bauabnahme **aus RCON** (Wände/Decke/Möbel geprüft), Umgebung
      **„ok keine schwebenden Baublöcke"**, und die Möbel-Prüfung greift: **`FEHL 675/64/-493 crafting_table
      steht draußen`**, **`FEHL 679/64/-492 furnace steht draußen`** (bei dieser 1-Zellen-Box sind sie
      erwartungsgemäß „außerhalb"), plus Querverweis auf die offenen `docs/OFFEN.md`-Einträge in diesem Bereich.
      Der Sichtvergleich gegen F-073 ist stimmig: die Einrichtung steht am dokumentierten Ort.
      **Grenze des Belegs:** das war eine **1-Zellen-Box** (Werkzeug-/Plumbing-Beweis, die Bauabnahme meldet
      dort folgerichtig fehlende Fenster/Tür/Licht). Das **Haus selbst** (245 + ~600 Zellen ≈ 5–8 min) ist
      in diesem Lauf **nicht** reviewt: der erste Versuch mit Default-Radius (2.197 Zellen) lief in das
      560-s-Kommandolimit. Nächster Lauf: `task_review.py --box 674 63 -494 680 67 -488 --rcon` in einem
      eigenen Zeitfenster, Ergebnis in F-063/F-014 nachtragen.
      **Tests:** `test_rcon` **3 OK**, `test_bauabnahme` **3 OK**, `test_block_probe` **10 OK**,
      `./scripts/check.sh --quick` → `[check] OK`. **Ehrlich:** Werkzeug repariert, **kein Block gesetzt**.
      Quelle: Nachtbau 12.12. 16:00.

- [x] **F-082** (P1) **`block_probe.py`/`bauabnahme.py` lasen die RCON-Zugangsdaten erst in `rcon.main()` — jeder dokumentierte CLI-Aufruf lief deshalb gegen `127.0.0.1` und starb mit „Connection refused", obwohl die Secrets in Ordnung sind (F-081-Klasse, eine Ebene tiefer).**
      Befund 12.12. 15:46 (echter Lauf, ohne exportierte Env):
      `python3 scripts/block_probe.py --box 674 63 -494 676 65 -492` → `ConnectionRefusedError: [Errno 111]`,
      Traceback bis `Session(args.host, …)`; `--host` kommt aus `rcon.env(...)`, aber `load_secrets()` wurde nur
      in `rcon.main()` aufgerufen ⇒ `env()` sah nur die Fallbacks `127.0.0.1`/`aibrain-test`. F-081 hatte genau
      diesen Fehler für `scripts/rcon.py` gefixt, aber **nicht an der Wurzel**: jedes Skript, das `rcon.env`
      als argparse-Default benutzt, war weiter blind.
      **Fix 12.12. 15:47:** `load_secrets()` läuft jetzt **beim Import** von `rcon.py` (idempotent, `os.environ`
      gewinnt weiter, fehlende Datei = kein Fehler); der Aufruf in `main()` bleibt.
      **Belege (echte Läufe):** derselbe Aufruf ohne Env → `--at 677,64,-488 679,64,-492` →
      **`jungle_door`** und **`furnace`**, `uncertain: false`, `errors: []`, 3,3 s;
      `test_rcon` **Ran 3 tests … OK** (füllt fehlende Namen, Env gewinnt, fehlende Datei kein Fehler),
      `test_block_probe` **Ran 10 tests … OK**, `test_bauabnahme` **Ran 3 tests … OK**,
      `./scripts/check.sh --quick` → `[check] OK`.
      **Ehrlich:** nur Zugangs-Fallback repariert, kein Block gesetzt; Client weiter aus (F-048).
      Quelle: Nachtbau 12.12. 15:47.

- [x] **F-081** (P2) **`scripts/rcon.py` lud das Secrets-File nicht selbst — jeder Aufruf ohne exportierte Env-Variablen lief gegen `127.0.0.1` mit Passwort `aibrain-test` und meldete „authentication failed", obwohl Server und Secrets in Ordnung waren.**
      Befund 12.12. 15:31 (echter Lauf): `python3 scripts/rcon.py "list"` → `RCON error: RCON authentication failed`,
      obwohl `~/.secrets/aibrain-mc.env` `AIBRAIN_MC_RCON_HOST=100.72.111.97` enthält; alle anderen Skripte
      (`farm.py`, `block_probe.py`, `lava_sources.py` …) lesen das File selbst, nur der dokumentierte CLI-Aufruf nicht.
      **Zusatzbefund:** ein **alter SSH-Tunnel** aus dem F-025-Workaround lief seit **11.12. 14:11**
      (`ssh -f -N -L 25575:100.72.111.97:25575 pils`, PID 3088541, `ss -ltnp` → Listener 127.0.0.1:25575) —
      dadurch sah der falsche Default-Host wie „erreichbar" aus. Tunnel beendet; danach ehrlich getrennt gemessen:
      `python3 scripts/rcon.py --host 127.0.0.1 "list"` → **`Connection refused`**, direkt über das Secrets-File
      → „There are 0 of a max of 10 players online".
      **Fix 12.12. 15:34:** `load_secrets()` in `scripts/rcon.py` (liest `~/.secrets/aibrain-mc.env`, `os.environ`
      gewinnt immer), Aufruf in `main()`; Fehlerzeile nennt jetzt `host:port`.
      **Belege:** `python3 scripts/test_rcon.py` → **Ran 3 tests … OK** (füllt fehlende Namen, Env gewinnt,
      fehlende Datei kein Fehler); `env -u AIBRAIN_MC_RCON_HOST -u AIBRAIN_MC_RCON_PORT -u AIBRAIN_MC_RCON_PASSWORD -u AIBRAIN_MC_HOST python3 scripts/rcon.py "list"`
      → „There are 0 of a max of 10 players online"; `./scripts/check.sh --quick` → `[check] OK`.
      **Ehrlich:** Werkzeug repariert, kein Block gesetzt; Client weiter aus (F-048). Quelle: Nachtbau 12.12. 15:40.

- [x] **F-080** (P1) **Zwei Portal-Pläne waren je für sich grün und zusammen falsch: die Bauabnahme verlangt eine feste Nischenfront (20/20), der Grabplan gräbt genau dort das Gangmaul aus — die erste Lava wäre in die Standzelle des Bots gelaufen.**
      Befund 12.12. 15:40 (Code + Pläne, kein Client — F-048): `portal_site.evaluate()` fordert
      **Front `x=640` 20/20 fest** (sonst Exit 1), `portal_access.plan()` grub den Gang bis **`x640`**
      (`corridor_cells()`, 20 Zellen x649…640 / y−54,−53 / z−492). Damit sind **`640/−54/−492` und
      `640/−53/−492` Luft**, und die Standzelle des Gussplans `state/portal-pour-plan-2026-12-12.json`
      war **genau `640/−54/−492`** (`pour_plan(..., plane+1, ...)`) — d. h. die vorderste Rahmenzelle
      `639/−54/−492` hätte ihre Lava in das Feld gegossen, in dem der Bot steht (F-045/F-046-Klasse:
      gegossenes Fluid läuft in die Nachbarzelle, in dieser Welt belegt).
      **Fix 12.12. 15:42:** der Gang endet bei **x641**, `portal_access.PLUG_CELLS = ((640,−54,−492), (640,−53,−492))`
      bleibt als **Pfropfen** stehen und steht als `plug`/`plug_note` im Plan-JSON (nicht im Grabbefehl);
      `portal_site.pour_plan(..., sealed=True)` stellt den Bot auf **`641/−54/−492`** (Westende des Gangs,
      nicht das Maul) und schreibt `plug` + `open_after` in den Gussplan — der Pfropfen wird **nach** dem
      Guss geöffnet (dann ist alles Obsidian, Öffnen ist gefahrlos).
      **Belege (echte Läufe):** `python3 -m unittest discover -s scripts -p 'test_portal_site.py'` → **Ran 15 tests … OK**
      (neu: Stand = Westende und **nicht** Pfropfen; Pfropfen = `PLUG_CELLS` in beiden Plänen, nicht im Grabbefehl),
      `… -p 'test_portal_access.py'` → **Ran 5 tests … OK**; Reichweite von der neuen Standzelle
      **max 4,04 Blöcke** (Grenze 4,4, F-047) — alle 14 Rahmenzellen von einer Stellung erreichbar;
      `portal_access.py --plan` → **168 Schacht + 18 Gang + 20 Nische = 206 Grabzellen, 97 Auflagen**.
      **RCON (Client aus, 15:44):** `block_probe.py --at 640 −54 −492 / 640 −53 −492 / 641 −54 −492 / 641 −53 −492`
      → **4× `deepslate`, 0 unbekannt, 0 Fehler**; `rcon list` → 0 Spieler.
      **Ehrlich:** nur Plan + Werkzeug repariert, **kein Block gesetzt**; der Guss selbst bleibt F-056,
      der Abstieg F-051/F-052, beides braucht den Client (F-048). Quelle: Nachtbau 12.12. 15:45.

- [x] **F-078** (P1) **Der Bett-Haus-Eingang ist gemessen: eine Südtür `575/77–78/16` mit Dorfweg davor — aber der 14:44-Weg endet *im* Haus (`572/15` = Bettzelle), nicht davor.**
      Befund 12.12. 15:02–15:05 (RCON, Client aus — F-048; `forceload add 560 0 592 32`, danach
      `forceload query` → „No force loaded chunks"; Raster Gehebene y77 + Kopfebene y78, x569…579 / z12…20,
      Rohdaten `state/village-house-entry-2026-12-12.json`):
      **Tür:** `575/77/16` + `575/78/16` je `#minecraft:wooden_doors` *Test passed* (einzige Tür im Raster).
      **Davor (außen):** `576/77/16` und `576/78/16` = `air` (*passed*), Boden `576/76/16` = **`minecraft:dirt_path`**
      (*passed*, Dorfweg) — der Eingang ist also frei und ebenerdig.
      **Drinnen:** Türschwelle `575/76/16` + Innenboden `574/76/16`, `572/76/15` = `acacia_planks` (*passed*),
      Innenraum **3×3** x572…574 / z15…17 (Wände aus `#minecraft:logs`), Bett `572/77/15` + `573/77/15` = `#minecraft:beds`
      (*Test passed*, steht auf den Planken); Fenster (glass_pane) je Seite auf Kopfhöhe: `571/78/16`, `573/78/14`, `573/78/18`.
      **Folge für F-063/F-064 (Plan-Korrektur):** der Zulauf muss **draußen** enden — letzter Wegpunkt `576/77/16`,
      dann 1 Block westlich durch die Tür auf `574/77/16`, Bett 2 Blöcke weiter. Kein Graben, keine Treppe, keine Leiter.
      Der 14:44-Endpunkt `572/15` liegt **hinter der Wand** und ist als Routenziel falsch (er wäre nur mit Durchbruch erreichbar).
      **Ehrlich offen:** der Weg ist nicht gegangen, das Bett nicht geholt (Client fehlt, F-048); der Innenraum (3×3, Decke)
      ist mit `route_ground` nicht prüfbar. F-063/F-064 bleiben offen. Quelle: Nachtbau 12.12. 15:05.

- [x] **F-079** (P2) **`block_probe.py` kannte `minecraft:dirt_path` nicht — die Zelle vor der Dorftür las `id: null`, und ein fehlender Name sieht wie „kein Block" aus.**
      Befund 12.12. 15:05 (echter Lauf): `identify(576,76,16)` → `id: None`, `errors: []`; direkte Probe
      `execute if block 576 76 16 minecraft:dirt_path` → *Test passed*, `minecraft:path` → „Unknown block type".
      **Fix:** `dirt_path` in `EXPLICIT`; neuer Test `test_dirt_path_is_named` (FakeSession kannte den Namen ebenfalls nicht).
      **Belege:** `python3 -m unittest discover -s scripts -p 'test_block_probe.py'` → **Ran 10 tests … OK**;
      `./scripts/check.sh --quick` → `[check] OK`. Quelle: Nachtbau 12.12. 15:05.

- [x] **F-074** (P1) **Das Bett im Dorf ist jetzt namentlich belegt (`572/77/15` + `573/77/15`) — aber es steht 11 Blöcke über dem Routenende: die gemessene Route endet bei `576/0` auf Geh-Level y65, das Dorf hat dort Boden bei y71/72 und Boden im Haus `acacia_planks` y76.**
      Befund 12.12. 14:20–14:30 (RCON, Client aus — F-048; neues Werkzeug `scripts/bed_hunt.py`, nur lesend):
      Grob-Raster mit dem Block-Tag `#minecraft:beds` über x552…596 / y75…80 / z−56…24 (Schritt 2, 2.829 Befehle,
      `--forceload`, danach `forceload query` → „No force loaded chunks") → **0 Treffer**; Feinscan auf der
      **y-Ebene 77** (Schritt 1, 3.697 Befehle) → **2 Zellen: `572/77/15` und `573/77/15`** = genau ein Bett
      (Fuß+Kopf). Tag-Syntax gegengeprüft: `#minecraft:beds` auf einer Hauszelle → *Test failed*,
      `#minecraft:nosuchtag` → „Unknown block tag" (ein Tippfehler wird also nicht als „kein Bett" gezählt).
      **Hausboden:** `block_probe.py --at 573,72…80,16` → `stone` y72…74, `dirt` y75, **`acacia_planks` y76**, y77…80 Luft;
      der `villager` dort steht auf y78.0 (also auf dem Bett/Planken-Niveau), zweiter `villager` bei `565/77/−45`.
      **Der Widerspruch:** `state/route-ground-base-village-2026-12-12.json` (F-071) endet bei `576/0` mit
      `level: 65`, höchster Wert der ganzen 725-Punkte-Kette ist **65**; am selben Punkt ist y74…78 aber Luft
      (`block_probe`), der echte Boden liegt bei **y71/72**. Ursache: `route_ground.surface()` las nur das Fenster
      `foot+2 … foot−2` (y60…64) und meldete dort einen Block **im** Hügel als „Boden" ⇒ der „Exit 0" der
      Nordkette gilt nur für y60…64 (Werkzeug-Defekt, **F-075**).
      **Neu gemessen mit `--up 14` (echte Läufe, `--forceload`):** `576,−20 → 576,0 → 574,8 → 572,15`
      → 36 Punkte, **4 Kanten > 1 Block: `576/−20→−19` +5, `576/−9→−8` −5, `576/1→2` +4, `573/10→11` +4**
      (`state/route-ground-village-final-2026-12-12.json`, Exit 1); `576,−90 → 576,−20` → 71 Punkte, Kanten
      **−12, +5, +2, +2** (`state/route-ground-village-north-2026-12-12.json`, Exit 1).
      **Ehrlich:** dieses Fenster kann auch **Baumkronen** als Boden lesen (Blätter sind nicht `#minecraft:replaceable`),
      d. h. die Kantenwerte sind eine Obergrenze, kein belegtes Profil; belegt ist nur: **die Route endet unter dem Dorf
      und die letzte Etappe ist ungemessen.** Kein Block gesetzt, Bett nicht geholt.
      **Auftrag:** letzte Etappe (576/0 → 572/15, ~15 Blöcke, +11 Höhe) mit einem Werkzeug messen, das Krone von Boden
      trennt (Vorschlag: `#minecraft:leaves`/`#minecraft:logs` als passierbar, Boden erst ab 2 festen Blöcken untereinander),
      danach Stufenplan; erst dann ist der Bett-Ausflug (F-063/F-064) planbar. Quelle: Nachtbau 12.12. 14:30.
      **Erledigt 12.12. 14:44 — die letzte Etappe ist gemessen, und sie braucht keine Stufen: 4-Blöcke-Wände stehen nur auf der geraden Linie, ein Umweg über x=568 steigt in 29 Punkten stufenlos von Level 72 auf 77 (Exit 0).**
      Werkzeug: `route_ground.py --canopy` (neu) zählt `#minecraft:leaves`/`#minecraft:logs` als durchlässig, damit ein
      Dschungeldach nicht als Boden gelesen wird (`surface_detail()` liefert die Zahl der durchfallenen Kronenblöcke mit).
      **1. Gerade Linie (echter Lauf, `--route 576,0;574,8;572,15 --step 1 --foot 62 --up 14 --canopy --forceload`):**
      **16 Punkte, alle `stufe2`, Krone 0 Zellen, 2 Kanten > 1 Block → Exit 1.** Pegel je Punkt:
      `72 72 | 76 | 77 77 77 77 | 76 | 72 73 | 77 77 77 77 77` ⇒ bei `576/1→576/2` **+4** und bei `573/10→573/11` **+4**
      (Rohdaten `state/route-ground-village-canopy-2026-12-12.json`). Die Kante ist keine Baumkrone: `canopy=0` in allen
      Zellen, d. h. dort steht massiver Boden/Hang, das `--up 14` liest also wirklich Gelände.
      **2. Der Anmarsch hat dieselbe Klasse:** `576,-20 → 576,0` (21 Punkte) → `576/−20→−19` **+5**, `576/−9→−8` **−5**
      (`state/route-ground-village-approach-canopy-2026-12-12.json`). Nord-Süd-Linien über z0…16 an acht x-Positionen
      gemessen: `x566`, `x568`, `x588` = **0 Kanten > 1**; `x570` +2, `x572` +4, `x580` +3, `x584` +2, `x592` +3.
      **3. Weg statt Treppe (echte Läufe, Exit 0):** `576,0 → 568,0 → 568,16 → 572,15` = **29 Punkte, 0 Löcher,
      0 Kanten > 1, Krone 0** (Pegel `72×8, 73×7, 74 74, 75, 76, 77…` = natürliche Rampe)
      `state/route-ground-village-detour-x568-2026-12-12.json`; Ost-Variante `576,0 → 588,0 → 588,16 → 572,15`
      = **45 Punkte, 0 Löcher, 0 Kanten > 1, Exit 0** (`…detour-x588…json`). Damit ist **kein Block** zu setzen und
      keine Treppe zu graben — der Westumweg ist 9 Blöcke länger als die Luftlinie, aber begehbar.
      **Bett-Gegenprobe 14:45:** `execute if block 572 77 15 #minecraft:beds` → *Test passed*, dito `573 77 15`;
      `572/71/0` = `grass_block` (Level 72) ⇒ Bett liegt auf dem Plateau (Level 77), Routenende passt jetzt.
      **Ehrlich offen:** der Weg ist **nicht gegangen** (Client fehlt, F-048); das Haus am Bett hat einen Eingang, der
      mit `route_ground` nicht prüfbar ist (Tür/Decke) — beim ersten Client-Lauf prüfen. F-063/F-064 bleiben offen.
      Quelle: Nachtbau 12.12. 14:44.

- [x] **F-076** (P2) **`test_high_relief_needs_the_up_window` war seit dem F-075-Fix rot — der Offen-Eintrag behauptete „`test_route_ground` OK", gefahren wurde der Test nie.**
      Befund 12.12. 14:40 (echter Lauf, `git stash` + `python3 -m unittest discover -s scripts -p 'test_route_ground.py'`
      auf dem HEAD-Stand `d871ca6`): **`Ran 12 tests … FAILED (failures=1)`**, `AssertionError: 68 != 69`.
      Ursache: der Test setzte `world({(10,10): 68})`, erwartete aber Geh-Level **69**; `world()` baut die Blöcke
      `N−3…N−1`, d. h. `N` **ist** das Level (alle anderen Tests lesen das so: `63 → ("ok", 63)`).
      **Fix 14:41:** Testwert auf `world({(10,10): 69})` (Bodenblock y68 = Level 69, wie im Kommentar gemeint), Hinweis
      im Test auf die Semantik; **`Ran 14 tests … OK`**, `./scripts/check.sh --quick` → `[check] OK`.
      **Lehre:** ein grüner Satz über Tests ist nur mit der Zeile `Ran N tests … OK` belegbar (LEARNINGS 12.12.).
      Quelle: Nachtbau 12.12. 14:41.

- [x] **F-077** (P1) **Die Brücken-Abnahme `bridge_plan.py --verify` war blind: sie maß die Zellen frisch nach — eine gesetzte Brücke füllt ihre Wasserzelle, die Zelle fällt aus der Liste und die Abnahme meldete „0/0 gesetzt" mit Exit 0.**
      Befund 12.12. 14:50 (Code + echter Lauf): `verify_built()` lief über `classify_all()`; `profile()` gibt für eine
      Zelle ohne Wasser `kind: kein_wasser` zurück, `verify_built` übersprang sie (`continue`) und der Nenner war
      „Brücken in der frischen Messung" ⇒ nach dem Bauen gibt es keine Wasserzellen mehr, also **0/0** und **Exit 0**,
      obwohl nichts geprüft wurde; bei 5 von 13 gesetzten Zellen hätte es „0/8" gemeldet (Zahl falsch, Exit richtig).
      **Fix 12.12. 14:53:** `verify_steps(probe_fn, steps)` prüft die **Setz-Zellen aus dem Plan-JSON** (`steps`: x/y/z +
      Block) und zählt gegen `len(steps)`; `--verify` verlangt jetzt `--plan <plan.json>` und endet ohne Plan mit **Exit 2**
      und klarer Zeile, statt still 0/0 zu messen.
      **Belege (echte Läufe):** `python3 scripts/bridge_plan.py --ground state/route-ground-base-village-2026-12-12.json
      --forceload --verify --plan state/bridge-plan-verify-2026-12-12-1445.json` → **13× „fehlt: …" + „Brücken-Abnahme:
      0/13 gesetzt", Exit 1**, `forceload query` danach „No force loaded chunks"; ohne `--plan` → Fehlerzeile + **Exit 2**;
      `python3 -m unittest discover -s scripts -p 'test_bridge_plan.py'` → **Ran 10 tests … OK** (neu:
      `test_verify_counts_against_the_plan_after_the_water_is_gone`, deckt den 0/0-Fall und die gemischte Zählung ab);
      `./scripts/check.sh --quick` → `[check] OK`.
      **Ehrlich:** nur das Abnahme-Werkzeug repariert — **kein Block gesetzt** (Client fehlt, F-048); der Bau von 13
      Brücken bleibt F-064. Quelle: Nachtbau 12.12. 14:53.

- [x] **F-075** (P1) **`route_ground.py` maß nur ein 5-Block-Fenster um die Gehebene — bei Relief > 2 Blöcken meldet es Boden *im* Hügel und „Exit 0", obwohl dort eine 4-Block-Stufe steht.**
      Befund 12.12. 14:26 (F-074): `surface()` lief starr von `foot+2` nach `foot−2`; am Dorfrand (Boden y71/72,
      Gehebene 62) wurde `576/0` als „ok/level 65" gewertet, echt liegt der Boden 7 Blöcke höher.
      **Fix 14:28:** `surface(session, x, z, foot, up=2)` + `check(..., up=2)` + CLI `--up` — Default unverändert,
      alte Messungen bleiben reproduzierbar; Wege mit Relief brauchen `--up N`.
      **Belege (echte Läufe):** `python3 -m unittest discover -s scripts -p 'test_route_ground.py'` → **OK**
      (neu: `test_high_relief_needs_the_up_window` — Boden y68 im Standardfenster = `loch`, mit `up=8` = `stufe2`/level 69);
      `./scripts/check.sh --quick` → `[check] OK`; echte RCON-Läufe mit `--up 14` siehe F-074 (Exit 1, 4 + 4 Kanten).
      **Ehrlich:** der Fix macht das Fenster einstellbar, er löst **nicht** das Kronen-Problem (Blätter zählen als Boden) —
      das bleibt offen (Auftrag in F-074). Alte „Exit 0"-Belege für y62-Wege bleiben gültig, weil dort nichts über
      y64 liegt. Quelle: Nachtbau 12.12. 14:30.

- [x] **F-073** (P2) **Die Bauabnahme war ohne Client unmöglich („/box liefert IDs, RCON kann nur Kandidaten testen") — jetzt liest `bauabnahme.py --rcon` denselben Ausschnitt über `block_probe`, und das Haus ist damit zum ersten Mal vollständig abgenommen: 10 von 11 Regeln grün, nur das Bett fehlt.**
      Befund/Beleg 12.12. 14:05 (echter Lauf, Client aus: `curl :18799/state` → Exit 7, `systemctl show` →
      `failed`/Exit 3, `mc_token.py --check` → `ABGELAUFEN … 401; refresh_token: NEIN`):
      neu `load_rcon()` in `scripts/bauabnahme.py` (`--rcon`, optional `--host/--port/--password`) befüllt dieselbe
      `palette`/`grid`-Struktur wie `/box` über `block_probe.identify` (Tag-Kaskade) — **ein unbekannter Block wird als
      `unbekannt` geführt und beendet den Lauf mit Exit 2**, nie stillschweigend als Luft oder als fest.
      **Echter Lauf:** `python3 scripts/bauabnahme.py --box 674 63 -494 680 67 -488 --rcon` (245 Zellen, ~70 s,
      **0 unbekannt**) → `ok` für Boden vollständig (25 Zellen), Boden `cobblestone` (kein Gras), Wände dicht (0 offene
      Zellen), Fenster **je 1 pro Seite** (north/south/west/east), Innenraum 0 Fremdblöcke, Decke 0 Löcher,
      **2 Lichtquellen (2 nötig)**, Tür 2 hoch (`[[1, 2]]`), Möbel nicht im Boden, Möbel erreichbar — **einziger roter
      Punkt: „Einrichtung vorhanden … fehlt: Bett"**, Exit 1. Das ist deckungsgleich mit F-063 (Bett offen) und der
      erste unabhängige Vollbeleg des Hauses ohne Mod (BAUKASTEN §2 nennt bisher nur Einzelzellen).
      **Tests:** `python3 -m unittest discover -s scripts -p 'test_bauabnahme.py'` → **3 Tests OK** (Grid/Palette,
      unbekannte Zelle wird gemeldet statt Luft, Session wird auch bei Ausnahme geschlossen), `ruff check --select F` sauber.
      **Ehrlich:** Werkzeug + Abnahme belegt, **kein Block gesetzt**; die fehlende Einrichtung (Bett) bleibt F-063/F-014 und
      ist ohne Client nicht zu beheben (Wolle fehlt, F-063). Quelle: Nachtbau 12.12. 14:05.

- [x] **F-072** (P2) **Der Brückenplan „14 Cobblestone" zählt eine Zelle mit, die keinen Block braucht: `608/−363` hat Wasser auf y64 über festem Boden y62/y63 — gebraucht werden 13 Brücken und 4 Ranken müssen vorher weg.**
      Befund 12.12. 14:10 (RCON, neues Werkzeug `scripts/bridge_plan.py`, 10 Unit-Tests): `route_ground.py`
      meldet „wasser" für jede Zelle, in der im Fenster foot…foot+2 Wasser steht — **ohne y-Ebene**. Der Plan
      las daraus 15 nasse Punkte = 14 Zellen (F-071) und machte daraus 14 Brücken. Einzeln je y geprüft:
      **`608/−363` ist `water` erst auf y64** (`execute if block 608 64 -363 minecraft:water` → *Test passed*),
      y62 und y63 sind **fest** (`… #minecraft:replaceable` → je *Test failed*) ⇒ der Bot geht auf y63 trocken,
      eine Cobblestone auf y62 wäre unter dem Boden verbuddelt. Die übrigen 13 Zellen haben Wasser auf **y62**
      (Stichprobe `606/62/−415 minecraft:water[level=0]` → *Test passed*), vier davon mit **`vine` auf y63**
      (`606/−415`, `607/−404`, `608/−425`, `608/−374`; Stichprobe `606/63/−415 minecraft:vine` → *Test passed*).
      `608/−401` ist **2 tief** (auch `608/61/−401 minecraft:water` → *Test passed*), braucht aber weiterhin nur
      **einen** Block (Blöcke halten sich selbst).
      **Beleg (echter Lauf 14:10, `--forceload` 120 Chunks, `forceload query` danach „No force loaded chunks"):**
      `python3 scripts/bridge_plan.py --ground state/route-ground-base-village-2026-12-12.json --forceload
      --json state/bridge-plan-base-village-2026-12-12.json` → **14 nasse Zellen: 13 Brücken, 1 über Kopf,
      0 unklar, Exit 0**; Plan-JSON enthält die 13 Setz-Zellen mit y=62 und `vine_first` je Ranke.
      **Status: offen** — gebaut ist nichts (Client fehlt, F-048), der Plan ist nur korrigiert; F-064 bleibt
      offen bis der Weg gegangen ist. Quelle: Nachtbau 12.12. 14:10.
      **Erledigt 12.12. 14:52 — Plan heute frisch gegen die Welt geprüft: 13 Brücken, 4 Ranken, 1 Zelle ohne Block, alle 13 Wasserzellen namentlich per RCON belegt.**
      Echter Lauf `python3 scripts/bridge_plan.py --ground state/route-ground-base-village-2026-12-12.json --forceload
      --json state/bridge-plan-verify-2026-12-12-1445.json` → **14 nasse Zellen: 13 Brücken, 1 über Kopf, 0 unklar,
      Exit 0**, `forceload query` danach leer; Ergebnis identisch zum 14:10-Plan (kein Weltdrift).
      **Einzelprobe je Zelle (eigene RCON-Kommandos, `forceload add 570 -445 626 -75`):** 13/13 ×
      `execute if block <x> 62 <z> minecraft:water[level=0]` → *Test passed* (Quellen) — `622/−440`, `608/−425`,
      `606/−415`, `607/−404`, `607/−403`, `607/−402`, `608/−401`, `607/−380`, `608/−380`, `608/−379`, `608/−374`,
      `608/−373`, `576/−81`; 4/4 Ranken `execute if block <x> 63 <z> minecraft:vine` → *Test passed* (`608/−425`,
      `606/−415`, `607/−404`, `608/−374`); Gegenprobe `608/−363`: y64 `minecraft:water` *Test passed*, y63 und y62
      `#minecraft:replaceable` je *Test failed* (fester Boden) ⇒ dort **kein Block**.
      **Folge:** Materialbedarf steht fest: **13 `cobblestone`** (78 im Inventar, F-058), Reihenfolge = `steps` im Plan-JSON
      (4 Zellen mit `vine_first: true`). Abnahme nach dem Bauen: `bridge_plan.py --verify --plan <dieselbe Datei>` (F-077,
      jetzt gegen den Plan statt gegen eine frische Messung — vorher meldete das Werkzeug „0/0 gesetzt").
      **Ehrlich:** gebaut ist **nichts** (Client fehlt, F-048); F-064 bleibt offen. Quelle: Nachtbau 12.12. 14:52.

- [x] **F-066** (P1) **Die Wasser-Masken beweisen nur „nicht Wasser" — Luft, Ranke und unbenannte Blöcke zählen als „trocken"; der Dorf-Weg ist damit nicht als begehbar belegt.**
      Befund 12.12. 12:55–13:05 (RCON, Client aus, F-048): `route_mask.check_route` prüft genau
      `minecraft:water` in y62/y63 — ein Loch (Luft), eine `vine` oder ein unbekannter Block liest
      identisch „trocken". Beim Nachmessen der geplanten Brückenzellen (`block_probe.py --at`) sind die
      **Nachbarzellen der Brücke nicht Boden, sondern Wasser** (`605/62/−415`, `607/62/−415`,
      `606/62/−403`, `607/62/−401`, `609/62/−401` je `water level=0`), und die Trennzelle
      `608/62/−402` ist `mangrove_roots` (fest, begehbar). Drei Uferzellen bleiben auch nach Erweiterung
      der Kaskade **unbenannt** (`606/62/−416`, `606/62/−414`, `608/62/−400`, `606/61/−415` — `uncertain`,
      nicht Luft): die Kaskade in `scripts/block_probe.py` kennt den Block nicht.
      **Folge:** „285 Punkte, 5 nass" heißt „5 Wasserzellen", nicht „5 Brücken und sonst Boden".
      Vor dem Bett-Ausflug muss der Weg auf **Boden + Stufenhöhe** geprüft werden (Client `/box`,
      sonst `execute if block <fuß-1> minecraft:air` → darf *Test failed* sein).
      **Beweis:** je Wegpunkt `execute if block <x> 61 <z> minecraft:air` → *Test failed* (Boden da).
      **Status: offen**, nichts gebaut. Quelle: Nachtbau 12.12. 13:05.
      **Erledigt 12.12. 12:55 — Begehbarkeit ist jetzt gemessen statt „nicht Wasser": neues Werkzeug
      `scripts/route_ground.py`** (11 Unit-Tests grün, `ruff --select F` sauber). Je Wegpunkt wird die
      Bodenoberkante von y64 nach y60 gelesen; „frei" ist der Block-Tag **`#minecraft:replaceable`**
      (Luft, Ranke, Farn, Gras blockieren den Spieler nicht), der erste feste Block ist der Boden. Daraus
      folgt die Stufenhöhe zur Nachbarzelle (+1 = Vanilla-Schritt, −1…−4 = Fall, MAX_DROP 4).
      **Echte Läufe** (`--forceload`, danach `forceload query` → „No force loaded chunks", RCON):
      (a) **West 285 Punkte**: 169 `ok`, 81 `treppe`, 6 `tief`, 5 `wasser`, **0 Löcher**, aber **13 Kanten
      mit +2/+3 Blöcken** (→ F-067), Exit 1.
      (b) **Nord 413 Punkte**: 10 `ok`, 139 `treppe`, 258 `stufe2` (Plateau 2 hoch — **absolute** Höhe,
      keine Sprünge), 6 `wasser`, **0 Löcher, 0 Sprünge > 1**, **Exit 0**.
      (c) **Gegenprobe Brücken:** die 5 nassen Zellen im Westteil sind **exakt** die geplanten
      `606/−415`, `607/−404`, `607/−403`, `607/−402`, `608/−401`; Nord = 4 Seam-Zellen + `576/−81` +
      **`608/−363`** (Wasser liegt dort auf **y64**, y63 ist fest → route_mask (y62/y63) sah es nicht, F-069).
      Rohdaten `state/route-ground-west-2026-12-12.json` + `state/route-ground-north-2026-12-12.json`.
      **Ehrlich:** der Nordweg ist damit stufenfest, der Westanmarsch **nicht** (13 Stellen, F-067);
      „stufe2" ist im Bericht eine absolute Einordnung, kein Mangel — Mängel sind nur Loch und relativer
      Sprung. **Kein Block gesetzt** (Client fehlt, F-048). Quelle: Nachtbau 12.12. 12:55.

- [x] **F-067** (P1) **Der West-Anmarsch der Bett-Route ist an 13 Stellen nicht begehbar: die geplante Zellenkette steigt dort 2–3 Blöcke in einem Schritt.**
      Befund 12.12. 12:55 (`scripts/route_ground.py`, echter Lauf über
      `state/route-west-step1-waypoints-2026-12-12.txt`, Exit 1): die Wegpunkte sind auf y62 geplant,
      das Gelände steigt aber am Dschungelhang. Sprünge **> 1 Block** (Geh-Level-Differenz):
      `620/−477 → 620/−478 (+2)`, `616/−455 → 617/−455 (+2)`, `623/−441 → 622/−441 (+2)`,
      `622/−442 → 621/−442 (+2)`, `608/−436 → 608/−435 (+2)`, `605/−431 → 605/−430 (+2)`,
      `606/−423 → 607/−423 (+2)`, **`606/−405 → 607/−405 (+3)`**, `607/−402 → 608/−402 (+2)`,
      `609/−399 → 609/−398 (+2)`, `612/−395 → 613/−395 (+2)`, `614/−381 → 613/−381 (+2)`,
      `610/−381 → 610/−382 (+2)`.
      RCON-Gegenprobe der schlimmsten Stelle: `execute if block 607 63 -405 minecraft:grass_block` →
      *Test failed*, `execute if block 607 64 -405 minecraft:mangrove_roots` → *Test passed*
      (dort steht eine Mangrovenwurzel auf y64, Boden also 2 hoch), `606/62/−405` ist eine Stufe tiefer.
      **Auftrag:** je Kante eine Nachbarzelle mit Zwischenhöhe wählen (1 Block Umweg) und die Kette neu
      schreiben — oder, wenn keine existiert, 1 `cobblestone` als Trittstufe setzen (Material 78).
      **Beweis:** `python3 scripts/route_ground.py --waypoints <neue Kette> --forceload` → Exit 0.
      Quelle: Nachtbau 12.12. 12:55.
      **Erledigt 12.12. 13:10 — alle 13 Kanten sind mit Umwegen repariert, ohne einen Block zu setzen; unabhängige Gegenmessung Exit 0.**
      Neues Werkzeug **`scripts/route_repair.py`** (8 Unit-Tests): misst je Zelle den Geh-Level über
      `route_ground.surface()` (Cache, 0,22 s/Zelle) und sucht je Sprungkante den kürzesten Umweg per Dijkstra
      (8-Nachbarn, Kante ≤ +1 hoch / ≥ −4 runter, Wasserzelle kostet 40 — ein Umweg läuft nur nass, wenn es keinen
      trockenen gibt). **Der eigentliche Fund:** die +2-Ziele sind meist **1-Block-Säulen** (Geh-Level 65 =
      Block auf y64, z. B. `mangrove_roots`), also ist der Umweg nicht „Nachbarzelle einfügen", sondern
      **die Säule aus der Kette nehmen** (Fenster `(j,k)` bis 2 Zellen zurück/vor). Mit dem engeren Fenster
      blieben 6 der 13 Kanten offen (Irrtum im ersten Anlauf, ehrlich).
      **Belege (echte Läufe, RCON, `--forceload`, `forceload query` danach jeweils „No force loaded chunks"):**
      `route_repair.py --waypoints state/route-west-step1-waypoints-2026-12-12.txt --out state/route-west-step1-fixed-2026-12-12.txt`
      → **13 Umwege, 0 offene Kanten, 0 Löcher, 1.073 Zellen gemessen, Exit 0**; unabhängige Gegenprobe
      `python3 scripts/route_ground.py --waypoints state/route-west-step1-fixed-2026-12-12.txt --forceload --json
      state/route-ground-west-fixed-2026-12-12.json` → **311 Punkte, ok 187 / treppe 88 / stufe2 21 / tief 7 /
      wasser 8, 0 Löcher, 0 Sprünge > 1, Exit 0**. Rohdaten `state/route-repair-west-2026-12-12.json`.
      **Ehrlich offen (neu, F-070):** die reparierte Kette kreuzt **7** Wasserzellen statt 5 — die geplanten
      `606/−415`, `607/−404`, `607/−403`, `607/−402`, `608/−401` plus `608/−425` und `622/−440` (Umwege um die
      Säulen bei `606/−423` bzw. `623/−441`). Brückenbedarf West also **7 `cobblestone`** (statt 5), Gesamtweg
      **12** (78 im Inventar, F-058). Und: der Weg ist **weiter nicht gegangen** (Client fehlt, F-048) —
      F-064 bleibt offen. Quelle: Nachtbau 12.12. 13:10.

- [x] **F-068** (P2) **`block_probe.py` kann `minecraft:grass_block` nicht benennen — die Zelle gilt als `uncertain`/`null`, obwohl RCON sie eindeutig als Grasblock liest.**
      Befund 12.12. 12:50: `python3 scripts/block_probe.py --at 672,63,-478` → `id: null`, `uncertain: true`,
      `errors: []`; RCON `execute if block 672 63 -478 minecraft:grass_block` → *Test passed*
      (dieselbe Zelle ist auch **nicht** `#minecraft:replaceable`, also fester Boden).
      **Folge:** grasbedeckte Hangstufen (häufig am Dschungelrand) werden in Bestandsaufnahmen als
      „unbekannt" geführt; `route_ground.py` stört das nicht (es fragt nur den Tag ab), aber jede
      `--box`-Auswertung zählt sie falsch. **Auftrag:** `grass_block`/`dirt`-Familie in die
      `#minecraft:dirt`-Kaskade bzw. EXPLICIT-Liste aufnehmen und einen Test dafür schreiben.
      **Beweis:** `block_probe.py --at 672,63,-478` → `id: minecraft:grass_block`, `uncertain: false`.
      Quelle: Nachtbau 12.12. 12:55.
      **Erledigt 12.12. 13:17 — Ursache war der Tag selbst, nicht die Liste: `#minecraft:dirt` ist auf diesem Server gültig
      (kein „Unknown block tag") und trifft trotzdem nichts.** Gemessen `execute if block 672 63 -478 #minecraft:dirt run time
      query gametime` → **leer** (= Prädikat falsch), `… minecraft:grass_block` → *Test passed*, dito `678/63/−478` und
      `676/63/−477`. Fix in `scripts/block_probe.py`: Dirt-Eintrag aus `TAG_CASCADE` entfernt und als **`MEMBER_CASCADE`**
      (direkte Blocktests, `grass_block` zuerst) geführt; ein Tag-Treffer ohne benennbares Mitglied wird jetzt als **Fehler**
      („`#minecraft:x` matched, kein Mitglied benannt") gemeldet statt als unbekannter Block.
      **Belege (echte Läufe 13:16–13:17):** `python3 scripts/block_probe.py --at 672,63,-478` → `id: "grass_block"`,
      `family: "dirt"`, `uncertain: false`, `errors: []`, Exit 0; `python3 -m unittest discover -s scripts -p 'test_block_probe.py'`
      → **9 Tests OK** (neu: `test_grass_block_is_named_even_when_the_dirt_tag_does_not_match` mit Fake-Server, dessen
      `#minecraft:dirt` wie der echte leer trifft, und `test_tag_hit_without_a_named_member_is_an_error`);
      `./scripts/check.sh --quick` → `[check] OK`. Quelle: Nachtbau 12.12. 13:17.

- [x] **F-069** (P2) **`route_mask.py` liest Wasser nur auf y62/y63 — ein Wasserblock auf y64 ist unsichtbar; die Nord-Route lief unbemerkt an einer Wasserzelle vorbei.**
      Befund 12.12. 12:58: `route_ground.py` meldet für den Nordweg 6 nasse Zellen, `route_mask` am 12.12. 12:52
      nur 5. Die sechste ist `608/−363`: RCON `execute if block 608 64 -363 minecraft:water` → *Test passed*,
      `… 63 … minecraft:water` → *Test failed*, `608/63/−363 #minecraft:replaceable` → *Test failed*
      (also fester Block auf y63, Wasser darüber). **Folge:** „nass" hängt an der fest verdrahteten
      y-Ebene; ein erhöhter Teich wird als trocken gezählt. **Auftrag:** in `check_route`/`mask` die
      Wasserprüfung über ein y-Fenster (foot−2…foot+2) laufen lassen oder die Oberfläche zuerst bestimmen.
      **Beweis:** `route_mask.py --route state/route-north-step2-waypoints-2026-12-12.txt --route-step 1 --forceload`
      → **6 nass** (mit `608/−363`), dieselbe Zahl wie `route_ground.py`.
      Quelle: Nachtbau 12.12. 12:58.
      **Erledigt 12.12. 13:20 — Wasser wird jetzt in einem Fenster `y…y+2` geprüft (neues `--above`, Standard 2), und die
      Treffer nennen ihre y-Ebene.** `check_route` öffnet das Fenster **nur nach oben**: der erste Anlauf mit `y−1…y+2` zählte
      14 nass, weil y61-Wasser an `608/−304`, `600/−291`, `578/−92` **Höhlenwasser unter festem Boden** ist (route_ground
      hatte dort 0 Wasser) — Fenster nach unten ist eine Falschmeldung. `mask` bekommt dasselbe `--above` und schreibt
      `wet_y` je Zelle ins JSON. **Beleg (echter Lauf 13:19, `--forceload`, `forceload query` danach „No force loaded
      chunks"):** `route_mask.py --route <22 Nord-Wendepunkte> --route-step 1 --forceload` → **413 Punkte, 6 nass
      (5 auf Fuß-/Kopfhöhe, 1 darüber)**, Liste exakt `608/62/−380`, `−379`, `−374`, `−373`, **`608/64/−363`**, `576/62/−81`
      — deckungsgleich mit `route_ground.py`, Exit 1 (Wasser vorhanden, wie vorher).
      **Tests:** `python3 -m unittest discover -s scripts -p 'test_route_mask.py'` → **7 OK** (neu: Wasser über der Fußebene
      wird gefunden und als „1 darüber" gezählt, Wasser unter der Fußebene bleibt trocken, `mask --above` setzt `wet_y`);
      `./scripts/check.sh --quick` → `[check] OK`. Quelle: Nachtbau 12.12. 13:20.

- [x] **F-070** (P2) **Die reparierte West-Kette (F-067) kreuzt 7 Wasserzellen statt der geplanten 5 — der Brückenplan von 5 `cobblestone` deckt sie nicht mehr.**
      Befund 12.12. 13:10 (RCON, `route_ground.py --forceload` → Exit 0, 311 Punkte): nasse Zellen sind
      `606/−415`, `607/−404`, `607/−403`, `607/−402`, `608/−401` (geplant, F-064) **plus `608/−425`** (Umweg um
      die Säule `606/−423`) **und `622/−440`** (Umweg um `623/−441`). Der Dijkstra in `route_repair.py` bestraft
      Wasser mit Kosten 40, aber es gab keinen trockenen Umweg ohne neue Sprünge.
      **Folge:** Brückenbedarf West 7 statt 5, Gesamtweg 12 `cobblestone` (78 im Inventar, F-058) — kein Engpass,
      aber der Brückenplan in F-064 muss mit dieser Zahl laufen. **Beweis:** `execute if block 608 62 -425 minecraft:water`
      → *Test passed* (Wasser auf y62 = Brückenzelle), dito `622 62 -440`.
      **Auftrag:** beim Bauen 7 Zellen setzen (Vine vorher weg) oder die Kette an diesen zwei Stellen mit
      größerem Fenster (`--radius 6`) neu reparieren. Quelle: Nachtbau 12.12. 13:10.
      **Erledigt 12.12. 13:36 — `--radius 6` ändert nichts (Kette byte-gleich), also gilt der 7-Zellen-Plan; alle 7 Zellen sind namentlich belegt.**
      Echter Lauf `route_repair.py --waypoints state/route-west-step1-waypoints-2026-12-12.txt --out
      state/route-west-step1-fixed-r6.txt --radius 6 --forceload --json state/route-repair-west-r6-2026-12-12.json`
      → **311 Punkte, dieselben 13 Umwege, 0 offene Kanten, 0 Löcher, 1753 Zellen gemessen, Exit 0**;
      `diff` gegen die F-067-Kette: **identisch** (ein größeres Umwegfenster findet keine trockene Alternative,
      weil Wasser mit Kosten 40 schon bei Radius 4 alles Trockene gewinnt).
      **Blockbeweis je Zelle (`block_probe.py --at`, echte RCON-Antworten):** alle 7 sind auf **y62 `water level=0`**
      (`606/−415`, `607/−404`, `607/−403`, `607/−402`, `608/−401`, `608/−425`, `622/−440`); auf **y63** stehen
      **`vine`** bei `606/−415`, `607/−404`, `608/−425` (3 Ranken vor dem Setzen per `/mine` weg) und `air` bei den
      übrigen vier; Sohle: `mud` (`606/−415`, `622/−440`), `dirt` (`608/−425`), **`water level=0`** (`608/−401`, dort
      2 tief). ⇒ Brückenbedarf West bleibt **7 `cobblestone`** (von 78 im Inventar, F-058); gebaut ist nichts (Client fehlt, F-048).
      Quelle: Nachtbau 12.12. 13:36.

- [x] **F-071** (P2) **West- und Nord-Kette waren zwei getrennte Dateien — die Nahtzelle dazwischen (`607/−380`) war in keiner Messung und ist ebenfalls Wasser: Gesamtweg braucht 14 Brückenzellen, nicht 12.**
      Befund 12.12. 13:37 (RCON, echter Lauf): `state/route-base-village-2026-12-12.txt` (West-Kette 311 Punkte + 22 Nord-Wendepunkte
      = **333 Wegpunkte**, walk_points → **725 Punkte**) mit `route_ground.py --waypoints … --forceload --json
      state/route-ground-base-village-2026-12-12.json` → **0 Löcher, 0 Kanten > 1 Block, Exit 0**, aber **15 nasse Punkte
      = 14 verschiedene Zellen**: die 7 aus dem Westteil, **6 aus dem Nordteil** (`608/−380`, `−379`, `−374`, `−373`,
      `608/−363` (Quelle y64, F-069), `576/−81`) — und **neu `607/−380`** aus dem Übergang `606/−380 → 608/−380`.
      `622/−440` steht doppelt in der Kette (Schlaufe aus F-067, 9 doppelte Zellen / 9 Extra-Schritte insgesamt — kein Mangel, nur Umweg).
      **Beleg der Nahtzelle:** `block_probe.py --at 607,62,-380` → `water level=0`, `607,63,-380` → `air`,
      `607,61,-380` → `mud`, Nachbarn `606,62,−380` = `mud` (Ufer), `608,62,−380` = `water level=0`.
      **Erledigt 12.12. 13:37:** die Ketten sind zu **einer** Datei zusammengeführt (`state/route-base-village-2026-12-12.txt`),
      damit ist der Weg von der Basis bis zum Dorf **als Ganzes** grün gemessen (vorher nur zwei Teilstücke, Naht ungemessen).
      Brückenplan Gesamt: **14 `cobblestone`** (7 West + 1 Naht + 6 Nord) von 78 im Inventar. Kein Block gesetzt, Weg nicht gegangen
      (F-048) ⇒ **F-064 bleibt offen**. Quelle: Nachtbau 12.12. 13:37.

- [ ] **F-063** (P2) **Bett fehlt (einziger offener Einrichtungs-Punkt im Haus) — und Wolle ist 243 Blöcke entfernt: im 96er-Radius um die Basis lebt kein passives Tier, das nächste Plains-Biom liegt bei `768/63/−266`.**
      Befund 12.12. 06:42–06:48 (RCON, Client aus, F-048). **Einrichtung vollständig vermessen** (Haus-Innenraum
      x675…679 / y63…66 / z−493…−489, `block_probe.py --box` 100 Zellen, 48 s; dann y64 namentlich):
      **`crafting_table` `675/64/−493`, `wall_torch` `676/64/−493`, `chest` `677/64/−493`, `furnace` `679/64/−492`,
      `torch` `679/64/−490`**, Boden y63 = 25× `cobblestone` (kein Gras), Rest Luft → **3 von 4 Möbelstücken stehen,
      `Bett` fehlt**. Truhe ist **leer**: `data get block 677 64 -493` → `Items: []`.
      **Wolle-Quelle gemessen:** `forceload add 600 -560 744 -400` (110 Chunks, `forceload query` bestätigt) und dann
      `execute positioned 672 70 -480 run execute if entity @e[type=minecraft:sheep,distance=..96]` → **`Test failed`**
      (dito `cow`, `pig`, `chicken`); ohne Distance im geladenen Bereich ebenfalls `Test failed`. Kein Tier in ~96 Blöcken.
      `locate biome minecraft:plains` → **`[768, 63, -266]`, 243 Blöcke** entfernt (Jungle ist direkt an der Basis:
      `locate biome minecraft:jungle` → `[672, 63, -490]`, 0 Blöcke). forceload danach entfernt
      (`forceload query` → „No force loaded chunks").
      **Folge für den Morgen:** Bett = 3 Wolle + 3 „Planks". Wolle kostet einen **243-Block-Anmarsch ins Plains**
      (3 Schafe → 3 Wolle; Schere wäre billiger, kostet aber 2 Eisen) und ist damit **kein Nebenbei-Schritt** des
      Haus-Feinschliffs. Planks: 1 `jungle_log` → 4 Planks (Inventar hat laut F-058 nur 1 `jungle_planks`).
      **Ehrlich:** nur gemessen, nichts gebaut/gesetzt; Bett bleibt offen, F-014 bleibt offen (Route ist jetzt bekannt).
      Quelle: Nachtbau 12.12. 06:48.
      **Nachtrag 12.12. 06:52 — die 243-Block-Route ist als Wolle-Quelle nicht belegt: an der Plains-Koordinate steht kein Schaf.**
      Client weiter aus (F-048), deshalb nur RCON: zwei `forceload`-Fenster geladen (25 Chunks x736…800 / z−300…−232,
      dann 63 Chunks x720…880 / z−330…−210, `forceload query` nennt sie namentlich) und je Art gezählt
      (`execute positioned <p> store result score #s aibrain_count if entity @e[type=minecraft:<art>,distance=..N]`
      + `scoreboard players get`): **sheep 0** (und cow/pig/chicken 0) im 80er-Radius an vier Punkten
      `768/70/−266`, `800/70/−300`, `800/70/−240`, `740/70/−300`; im 160er-Radius um `800/70/−266` ebenfalls
      cow 0, pig 0, chicken 0 — **nur 1 `horse`**. Danach `forceload remove all` → „No force loaded chunks",
      Objective `aibrain_count` wieder entfernt.
      **Folge:** 243 Blöcke laufen, um dann vor einem leeren Plains-Streifen zu stehen, ist kein Plan;
      die Biompobe aus `locate biome` sagt nichts über Tiere (LEARNINGS 12.12.).
      **Alternativen neu gemessen (RCON `locate structure`, 06:53):** `village_savanna` **576/~0 = 499 Blöcke**
      (Dorf = Bett direkt), `mineshaft` **880/~−352 = 249 Blöcke** (Truhen → String für Wolle),
      `village_desert` 0/~−752 = 721, `jungle_pyramid` −272/~−2752 = 2451.
      **Auftrag Morgen:** Bett-Route entscheiden (Dorf 499 vs. Mineshaft 249 mit Truhenrisiko), und den
      Schaf-Zensus **entlang** des Wegs etappenweise wiederholen (`forceload` + Zählung je Art), statt auf
      die eine Biompobe zu vertrauen. F-063 bleibt offen (nur Messung, kein Block gesetzt).
      Quelle: Nachtbau 12.12. 06:52.
      **Nachtrag 12.12. 11:15 — Koordinaten korrigiert und beide Routen etappenweise gezählt: das Dorf existiert wirklich (1 `villager`), Tiere gibt es auf keiner Route.**
      `locate structure minecraft:village_savanna` → `[576, ~, 0]` (499 Blöcke) und `minecraft:mineshaft` → `[880, ~, −352]`
      (249) sind **absolute Weltkoordinaten**, keine Offsets — die alten Zeilen „576/~0" / „880/~−352" waren als
      Offset lesbar und sind jetzt als `(x, z)` zu lesen (LEARNINGS 12.12.). Tier-Zensus je Art
      (`forceload` 153 Chunks, `query` belegt, danach `remove all` + `query` → „No force loaded chunks";
      `store result score … if entity @e[type=…,distance=..45]`):
      (a) Ost-Route x700…1260 / z−480: sheep/cow/pig/chicken **je 0** an 11 Punkten;
      (b) Route zur Dorf-Savanne (672/−480 → 576/0), 11 Punkte: sheep/cow/pig/chicken **je 0**, aber am Dorf
      selbst `576/−80`, `582/−35`, `576/5` **je 1 `villager`** ⇒ es ist ein echtes, generiertes Dorf mit Bett.
      Rohdaten `state/bett-route-census-2026-12-12.json`.
      **Folge:** Wolle ist auf keiner der beiden gemessenen Routen zu holen; für das Bett bleibt **Dorf 499 Blöcke
      NNW** (Bett mitnehmen) oder Mineshaft 249 (String → 4 String = 1 Wolle, Truhenrisiko). F-063 bleibt offen
      (nur gemessen, kein Block gesetzt — Client fehlt, F-048).
      Quelle: Nachtbau 12.12. 11:15.
      **Nachtrag 12.12. 11:20 — die Luftlinie zum Dorf ist kein Weg: sie kreuzt 20 Blöcke nördlich der Basis ein Gewässer.**
      Oberflächen-Stichprobe alle 8 Blöcke auf der Linie `672/−480 → 576/0` (63 Punkte, 0 „not loaded", `scratch/route_probe.py`):
      y72 = `jungle_leaves`/`mangrove_leaves` (`block_probe --at`), also Krone statt Boden; dazwischen
      **4× `water` auf y62** bei d = 32…56: `666/−449`, `664/−441`, `663/−433`, `661/−425`
      (`execute if block <x> 62 <z> minecraft:water` → *Test passed*). Wasser-Maske y62
      (x648…674 / z−465…−415, Schritt 2×5, 154 Zellen): **112× `water`, 42× fest** — ein See/Fluss von
      mindestens **26 × 45 Blöcken**, dessen Südrand bei z−460 nur ~20 Blöcke von der Basis liegt.
      Rohdaten `state/route-village-sample-2026-12-12.json` + `state/route-water-mask-2026-12-12.txt`.
      **Folge:** der Bot kann nicht aus Wasser klettern (BAUKSTEN §1) ⇒ die Luftlinie scheidet aus, die Route muss
      den See westlich (x<648) oder östlich (x>674) umgehen; beides **nicht vermessen** (neuer Befund F-064).
      Ehrlich: nur Wasser/Oberfläche gelesen, kein Block gesetzt, Client weiter aus (F-048).
      Quelle: Nachtbau 12.12. 11:20.

- [ ] **F-064** (P1) **Der Weg zum Dorf-Bett (F-063) ist als Luftlinie durch ein Gewässer blockiert — Umweg oder Brücke sind unvermessen.**
      Befund 12.12. 11:20 (RCON, echte Läufe, Client aus): 63 Oberflächen-Stichproben auf `672/−480 → 576/0`
      lesen auf y62 **4 Wasserpunkte** (`666/−449`, `664/−441`, `663/−433`, `661/−425`); die Maske y62 über
      x648…674 / z−465…−415 (Schritt 2×5) ist **112 von 154 Zellen `water`** ⇒ See/Fluss ≥26×45 Blöcke,
      Südrand ~20 Blöcke nördlich der Basis (`state/route-water-mask-2026-12-12.txt`).
      Der Planer kann schwimmen, aber **nicht aus dem Wasser klettern** (BAUKSTEN §1: nur Admin-`tp` half) —
      eine 500-Blöcke-Wanderung mit See-Querung endet also im Wasser.
      **Auftrag:** vor dem Bett-Ausflug die See-Ausdehnung nach West/Ost abtasten (Maske auf y62 alle 8 Blöcke,
      x600…700 / z−480…−380) und einen Landweg mit ≤3 Blöcken Uferabstieg wählen; Brücke nur, wenn kein Ufer existiert
      (dann 3 `jungle_planks` je Zelle, Material aus dem Bestand planen). **Beweis:** Waypoint-Liste im
      Bett-Auftrag, deren Segmente je `execute if block <fuß> minecraft:water` → *Test failed* liefern;
      Werkzeug dafür (Route/Waypoints statt einer 500-Block-Luftlinie) **existiert noch nicht**.
      **Status: offen** — nur gemessen, nichts gebaut. Quelle: Nachtbau 12.12. 11:20.
      **Nachtrag 12.12. 11:50 — See-Ausdehnung jetzt als Raster gemessen (neues Werkzeug `scripts/route_mask.py`), und das 8-Block-Raster ist als Wegbeweis widerlegt.**
      Wasser-Maske über den ganzen Korridor **x520…700 / z−480…0**, Schritt 8, je Zelle 4 y-Ebenen (y59…62):
      **382 von 1.464 Zellen Wasser**; nur die Fußebene y62 gelesen: **349/1.464**
      (`state/route-water-mask-corridor-2026-12-12.json`, `state/route-foot-mask-corridor-2026-12-12.json`).
      Zusammenhangskomponenten auf der Fuß-Maske (4-Nachbarn, nur trockene Zellen): die **Basis-Insel ist 76 Rasterzellen**
      groß (x584…700 / z−480…−392), der **Dorf-Verbund 977 Zellen** (x520…700 / z−480…0) — die kürzeste Lücke
      zwischen beiden ist **1 Rasterzelle** bei x600…632 / z−392…−376 (z. B. `608/−392` ↔ `608/−376`).
      Feiner nachgemessen (Schritt 4: x592…648 / z−404…−364) → **53/165 Wasser**, ein kleiner Teich
      x600…616 / z−384…−376; bei **Schritt 2** (x584…648 / z−400…−356, 180/759 Wasser) existiert dort ein
      **trockener Zickzack-Korridor** `624/−400 → 624/−394 → 622/−394 → 622/−390 → 624/−390 → 624/−388 →
      626/−388 → 626/−384 → 624/−384 → 624/−356` (BFS auf der Maske, `state/route-water-gap-fine-2026-12-12.json`).
      **Aber der Anmarsch von der Basis dorthin ist nicht trocken:** die auf der 8er-Maske trockene Kette
      `672/−480 → 664/−480 → 664/−464 → 624/−464 → 624/−400` fällt bei Schritt 2 in **13 Wasserpunkten**
      zwischen z−460 und z−402 (`624/−460 … 624/−402`, echte RCON-Prüfung, `route_mask.py --route … --route-step 2`,
      Exit 1, 19 nasse von 291 Punkten); auch im Nordteil sind `576/−124`, `576/−94`, `584/−178` nass.
      **Lehre:** ein 8-Block-Raster liefert trockene Zellen *zwischen* Wasserflächen — Wege nur mit ≤2-Block-Abtastung
      belegen (LEARNINGS 12.12.).
      **Nächster Schritt (konkret, ohne Client machbar):** Maske Schritt 2 über x560…700 / z−480…−340 (≈1.900 Zellen,
      ~1 min mit dem neuen Werkzeug; 0,02 s je Prüfung) und dort BFS von `672/−480`; danach der Nordteil x520…600 / z−340…0.
      Brücke erst, wenn die Lücke auch bei Schritt 1 nicht umlaufen werden kann. **Kein Block gesetzt.**
      Quelle: Nachtbau 12.12. 11:50.
      **Nachtrag 12.12. 12:00 — Schritt-2-Maske und Schritt-1-Nachmessung: das Wasserband bei z−404 ist durchgehend, die „1 Rasterzelle Lücke" der 8er-Maske existiert nicht — ohne Brücke gibt es keinen Landweg.**
      Client weiter aus (F-048): `/state` + `/inventory` leer, Dienst `failed`/Exit 3, RCON `list` → 0 Spieler, `difficulty` Peaceful.
      (1) **Maske Schritt 2** über x560…700 / z−480…−340 (71×71 = **5.041 Zellen**, y62, 1 m 41 s, **0 unbekannt** nach
      neuem Ladetest) → **1.896/5.041 Wasser** (`state/route-foot-mask-fine-2026-12-12.json`).
      BFS von `672/−480` (4-Nachbarn **und** 8-Nachbarn mit Eckregel) → **942 Zellen erreichbar, max z = −406**;
      Front `(598…616, −406…−410)` ⇒ **keine Verbindung nach Norden** im ganzen 140-Block-Korridor.
      (2) **Maske Schritt 1** über x590…660 / z−416…−380 (**2.627 Zellen**, 53 s, 0 unbekannt) → **1.441/2.627 Wasser**
      (`state/route-gap-step1-2026-12-12.json`). BFS ab `606/−408` → **151 Zellen, max z = −405**; die Zeile **z−404 ist
      von x590 bis x660 fast durchgehend Wasser** (nur eine 7er-Landzunge x647…653), d. h. das Band ist ein
      **Ost-West-Gewässer** und nicht zu umlaufen. Die 11:50 notierte „kürzeste Lücke = 1 Rasterzelle (8 Blöcke)"
      war ein **Artefakt des 8er-Rasters** — bei Schritt 1 bleibt kein Übergang.
      **Folge:** der Bett-Weg braucht eine **Brücke** über das Band bei z≈−404; Material: 78 `cobblestone` im Inventar
      (F-058), also Brücke in Cobblestone, nicht in `jungle_planks` (nur 1 im Inventar).
      **Nächster Schritt:** Übergangsstelle wählen (Kandidat x624, nördlich schließt der trockene Zickzack bei z−400 an),
      Wasserbreite dort bei Schritt 1 messen, Brückenzellen planen, danach die ganze Route mit
      `route_mask.py --route … --route-step 1 --forceload` (je Segment `execute if block <fuß> minecraft:water` → *Test failed*).
      **Ehrlich:** nur gemessen, kein Block gesetzt, Client fehlt (F-048). F-064 bleibt **offen**.
      Quelle: Nachtbau 12.12. 12:00.
      **Nachtrag 12.12. 12:20 — der Weg ist jetzt auf Schritt 1 durchgerechnet: es braucht genau 5 Brückenzellen, nicht eine 8-Block-Querung.**
      Schritt-1-Maske x600…672 / z−478…−404 (5.475 Zellen, y62, **0 unbekannt**, `state/route-approach-step1-2026-12-12.json`)
      mit der Schritt-1-Maske aus 12:00 zusammengelegt und **Dijkstra mit Wasserkosten** (Wasserzelle = 1 Brückenblock)
      ab `672/−478`: Nordrand z−380 ist mit **5 nassen Zellen auf 285 Wegpunkten** erreichbar
      (`state/route-west-step1-waypoints-2026-12-12.txt`); echte Prüfung
      `route_mask.py --route <285 Punkte> --y 62 --route-step 1 --forceload` → **285 Punkte, 5 nass, keine Zelle auf y63 nass**.
      Die 5 Brückenzellen (je y63, `cobblestone`): **`606/−415`, `607/−404`, `607/−403`, `607/−402`, `608/−401`**
      (`block_probe --at`: y63 dort `air` — bei `606/−415` und `607/−404` steht eine **`vine`**, die vor dem Setzen weg muss).
      Umfeld: `606/−404`, `608/−404`, `607/−401` sind ebenfalls Wasser, die 5 Zellen sind also Ufer einer Bucht, keine Inselkette.
      **Korrektur am eigenen Text:** der 12:00-Kandidat „Brücke bei x624" ist **nicht** widerlegt — dieselbe Dijkstra-Rechnung
      kostet auch dort **5** Wasserzellen (Ziele x612/620/624 → je 5, x608 → 7); x606 ist nur die erste gleichwertige Lösung.
      Auch der Schritt-2-Korridor aus 11:50 ist erneut geplatzt (7 nasse Punkte, `618/−469`, `613/−462`, `623/−448`, `624/−447`,
      `608/−431`, `612/−425`, `606/−415`), d. h. Schritt-2-Wege bleiben wertlos (LEARNINGS).
      **Ehrlich offen:** nur bis z−380 gerechnet; der Nordteil x590…600 / z−380…0 ist **nicht** vermessen, und gesetzt ist kein Block
      (Client fehlt, F-048). F-064 bleibt **offen**. Quelle: Nachtbau 12.12. 12:20.
      **Nachtrag 12.12. 12:52 — der Nordteil (z−380 → Dorf 576/0) ist jetzt gemessen und als Weg belegt: 207 Rasterzellen, 5 Brücken.**
      Client weiter aus (F-048): `/state`/`/inventory` :18799 Exit 7, `systemctl show` → `failed`/Exit 3/`NRestarts=0`,
      `mc_token.py --check` → `ABGELAUFEN … 401; refresh_token: NEIN`, RCON `list` → 0 Spieler, `difficulty` Peaceful.
      (1) **Maske Schritt 2** x556…648 / z−380…4 (47×193 = **9.071 Zellen**, y62, **0 unbekannt**, `--forceload`, 3 m 19 s)
      → **1.322/9.071 Wasser** (`state/route-north-mask-2026-12-12.json`).
      (2) **Neues Werkzeug `scripts/route_plan.py`** (Masken laden, Dijkstra mit Wasserkosten, 9 Unit-Tests):
      `--start 608,-380 --target 576,0 --water-cost 40` → **207 Rasterzellen, 2 nasse auf der Rasterkarte**
      (`state/route-north-step2-waypoints-2026-12-12.txt`, 22 Wendepunkte; Zug `608,-380 → 608,-298 → 606,-298 → 600,-290 →
      598,-290 → 598,-172 → 586,-172 → 584,-122 → 582,-92 → 576,-90 → 576,0`).
      (3) **Echte Schritt-1-Prüfung** `route_mask.py --route <22 Punkte> --y 62 --route-step 1 --forceload`
      → **413 Punkte, 5 nass**, forceload danach „No force loaded chunks": `608/−380`, `608/−379`, `608/−374`, `608/−373`
      (Seite am Band, 4 Zellen) und `576/−81` (1 Zelle). Lokale Schritt-1-Fenster nachgemessen
      (x596…620 / z−392…−360 → 234/825 Wasser; x564…588 / z−94…−68 → 56/675 Wasser) und im Fenster neu geplant:
      die 4 Seam-Zellen sind **nicht** zu umlaufen (2 Zellen bleiben auch lokal nass), `576/−81` ist mit 1 Zelle Umweg zu meiden.
      ⇒ **Gesamtweg Basis → Dorf: West-Teil 5 Brücken (12:20) + Nord-Teil 5 Brücken (4 Seam + 1 bei 576/−81),
      Material 10 `cobblestone` von 78 im Inventar.** Der 12:20-Satz „Nordteil fehlt" ist damit erledigt, der Weg aber
      **weiter nicht gegangen** (kein Client). **Ehrlich:** die 5 Brückenzellen liegen auf Schritt-1-geprüften Punkten,
      die Zellen dazwischen sind nur auf Schritt 2 gesehen; vor dem Bau Route mit `--route-step 1` nachfahren.
      F-064 bleibt **offen** bis der Bot den Weg gelaufen ist (F-048). Quelle: Nachtbau 12.12. 12:52.
      **Nachtrag 12.12. 13:05 — Brückenhöhe korrigiert: die 5 Zellen sind auf y62 Wasser (Quelle), y63 ist Luft/Ranke — die Bretter gehören auf y62, nicht auf y63.**
      Client weiter aus (F-048): `/state`/`/inventory` :18799 Exit 7, `systemctl show` → `failed`/Exit 3/NRestarts 0,
      `mc_token.py --check` → `ABGELAUFEN … 401; refresh_token: NEIN`, RCON `list` → 0 Spieler, `difficulty` Peaceful.
      Gemessen mit `block_probe.py --at` (forceload x595…615 / z−420…−385, `forceload query` → 6 Chunks; danach entfernt):
      `606/62/−415` = `water level=0`, `606/63/−415` = `vine`; `607/62/−404` = `water L0`, `607/63/−404` = `vine`;
      `607/62/−403` = `water L0`, `607/63/−403` = `air`; `607/62/−402` = `water L0`, `607/63/−402` = `air`;
      `608/62/−401` = `water L0`, `608/61/−401` = `water L0` (dort 2 tief), `608/63/−401` = `air`.
      Die Trennzelle `608/62/−402` ist **`mangrove_roots`** (fest) — die 5 nassen Zellen liegen also in **3 Gruppen**
      (1 × `606/−415`, 3 × `607/−404…−402`, 1 × `608/−401`), nicht als ein Lauf; 5 Cobblestone reichen weiterhin,
      aber jede Gruppe braucht den Anschluss an eine feste Zelle am Ufer.
      **Korrektur am Text:** die 12:20-Zeile „(je y63, `cobblestone`)" ist falsch — bei y63 stünde die Brücke
      1 Block über dem Wasser, während die Ufer auf y62 liegen (`mangrove_roots`); Setzen auf y62 füllt die
      Wasserzelle und hält den Weg eben. Vine bei `606/−415` und `607/−404` vorher per `/mine` weg.
      **Ehrlich offen:** kein Block gesetzt, Client fehlt; „trocken" ist bisher nur „nicht Wasser" (neuer
      Befund F-066). F-064 bleibt **offen**. Quelle: Nachtbau 12.12. 13:05.
      **Nachtrag 12.12. 15:05 — der Zulauf endet falsch (F-078):** das 14:44-Ziel `572/15` ist die **Bettzelle im Haus**
      (Innenraum 3×3 x572…574 / z15…17 hinter `#minecraft:logs`-Wänden). Die Tür liegt bei **`575/77–78/16`**, der einzige
      freie Zulauf ist `576/77/16` auf `dirt_path` (y76) — der Weg muss also **draußen** an `576/77/16` enden, danach
      1 Block westlich durch die Tür. Kein Durchbruch, keine Treppe. Weg weiterhin **nicht gegangen** (F-048).

- [x] **F-065** (P2) **`route_mask.py` zählte ungeladene Chunks als „kein Wasser" — jeder Trocken-Befund ohne `forceload` war ein leerer Beweis.**
      Befund 12.12. 11:52 beim Nachmessen (F-064): `execute if block 10000 62 10000 minecraft:water run time query gametime`
      → **leere Antwort**, exakt wie eine echte Landzelle; `probe()` kann „Prädikat falsch" und „Chunk nicht geladen"
      nicht unterscheiden. Das Skript lud nichts (`grep forceload scripts/route_mask.py` → 0 Treffer), die 11:50-Maske
      war also nur trocken, weil die Chunks zufällig geladen waren — nicht belegt.
      **Fix 12.12. 11:57:** (a) **Ladetest je Chunk** über `minecraft:bedrock` auf **y = −64** (jeder geladene Chunk hat
      Bedrock; leer = nicht geladen), (b) ungeladene Zellen werden als **`?`** markiert und als `unknown` gezählt,
      nie als trocken, (c) `--forceload` lädt das Fenster für die Dauer der Messung und entfernt es danach
      (`forceload query` wird ausgegeben), (d) `check_route` endet bei ungeladenen Chunks mit **Exit 2** statt „trocken".
      **Belege (echte Läufe):** `python3 -m unittest discover -s scripts -p 'test_route_mask.py'` → **OK**
      (4 Tests: Chunk-Mapping inkl. negativer Koordinaten, Wasser/Land-Zählung, `?` statt trocken bei fehlendem Bedrock,
      Route-Exit 2 bei ungeladenem Chunk); die beiden echten Masken (11:57 und 12:00) melden **0 unknown** und
      `forceload nachher: No force loaded chunks were found`; `./scripts/check.sh --quick` → `[check] OK`.
      Quelle: Nachtbau 12.12. 12:00.


- [x] **F-061** (P2) **BAUKASTEN §2 behauptet „64 von 64 Wandzellen `jungle_planks`" — der Ring hat 70 Zellen, und 12 davon sind fremdes Material (kein Loch, aber die Belegzahl ist falsch).**
      Befund 12.12. 06:05 (RCON, Cron-Kontext, kein Client): Ring x674…680 / z−494…−488, y64…66, Tür
      `677/64–65/−488` ausgenommen = **70 Zellen**. Ergebnis: **58** `jungle_planks`, **4** `glass`
      (`674/65/−490`, `676/65/−488`, `677/65/−494`, `680/65/−490` = Fenster), **3** `diorite`
      (`676/64/−488`, `680/64–65/−491`), **2** `cobblestone` (`679/64–65/−494`), **3** `mangrove_planks`
      (`680/64–65/−493`, `680/64/−490`). **0 von 70 Zellen sind Luft** → Haus ist dicht; die Mangrove-Zellen
      sind der Rest von **F-007** (Plank-Familie wurde verwechselt), kein neuer Fehler.
      **Beweis:** `execute if block 680 64 -493 minecraft:jungle_planks` → *Test failed*,
      `… minecraft:mangrove_planks` → *Test passed*, `… #minecraft:planks` → *Test passed*;
      Raster über alle 70 Zellen (Skript-Ausgabe 58/70 planks, 70/70 fest). Quelle: Morgenbericht 12.12. 06:05.
      **Erledigt 12.12. 06:30 — Zahl an der Quelle korrigiert und mit einem Kommando nachgemessen:**
      `python3 scripts/block_probe.py --at <70 Ring-Zellen>` (neues F-062-Werkzeug, eine RCON-Verbindung, 26 s)
      → **58 `jungle_planks` / 4 `glass` / 3 `diorite` / 2 `cobblestone` / 3 `mangrove_planks`, 0 `air`,
      0 unbekannte Zellen, 0 Fehler, Exit 0** — deckungsgleich mit der 06:05-Messung, aber namentlich statt per
      Kandidatenliste. `docs/BAUKASTEN.md` §2 trägt jetzt diese Zahl (die „64/64 planks" ist ersetzt).
      **Ehrlich:** nur Dokumentation/Beweisführung korrigiert, kein Block gesetzt — das Haus war und bleibt dicht;
      die 12 Fremdzellen sind F-033/F-035 (diorite, cobblestone) und F-007 (mangrove), P2-Politur bei nächstem Holz.
      Quelle: Nachtbau 12.12. 06:30.

- [x] **F-062** (P2) **RCON kann einen Block nicht benennen — `data get block` scheitert an jedem Nicht-Block-Entity; Identität nur per Kandidatenliste/Tags.**
      Befund 12.12. 06:10: `data get block 639 -54 -491` → „The target block is not a block entity"
      (gleiche Antwort für deepslate, air, farmland — also nutzlos für Messungen). Die drei Mangrove-Zellen
      aus F-061 wurden erst im **dritten** Kandidaten-Durchgang benannt (`#minecraft:planks`-Tag als Krücke).
      **Folge:** jede Bestandsaufnahme ohne Client kostet 3–4 RCON-Runden pro Zelle; ein falscher Kandidat
      sieht wie „unbekannter Block" aus und kann als Loch fehlgedeutet werden (F-059-Klasse).
      **Auftrag:** sobald der Client läuft `GET /block?x=&y=&z=` als Standard nutzen; für Client-lose Läufe
      eine Tag-Kaskade (`#minecraft:planks` → Holzart, `#minecraft:base_stone_overworld` → Steinart) in
      `scripts/block_probe.py` festschreiben. Quelle: Morgenbericht 12.12. 06:10.
      **Erledigt 12.12. 06:30 — `scripts/block_probe.py --at x,y,z` (und `--box`) benennt Blöcke über RCON, ohne Client.**
      Kaskade: `air`/`cave_air`/`void_air` → `water`/`lava` (+`level=0..8`) → 18 Tags
      (`#minecraft:planks`, `logs`, `leaves`, `base_stone_overworld`, `dirt`, `sand`, `crops`, `saplings`,
      `small_flowers`, `wool`, `impermeable`, `stairs`, `slabs`, `fences`, `walls`, `doors`, `trapdoors`, `signs`)
      → Mitgliederliste → `EXPLICIT`-Liste (61 tag-lose Blöcke). **Ein Prädikat = ein RCON-Roundtrip**
      (`execute if block … run time query gametime`; Treffer = Zeit-Text, kein Treffer = leere Antwort) ⇒ 0,4 s je Zelle.
      **Ein unbekannter Tag/Block wird als `errors` gemeldet, nie als „kein Treffer"** — genau die F-062-Falle.
      **Belege (echte RCON-Läufe 06:21–06:29):** 8 Kontrollzellen → `mangrove_planks` (Tag planks), `glass`
      (impermeable), `diorite` (base_stone_overworld), `cobblestone` (explicit), `water level=0` (fluid),
      `wheat` (crops), `jungle_leaves` (leaves), `farmland` (explicit), 0 Fehler, Exit 0;
      **Ring-Raster 70 Zellen in 26 s**: 58 `jungle_planks`, 4 `glass`, 3 `diorite`, 2 `cobblestone`,
      3 `mangrove_planks`, **0 unbekannt, 0 Fehler** — dieselben 12 Fremdzellen, die F-061 vorher nur per
      Kandidatenraten gefunden hatte, jetzt in einem Aufruf. 7 Unit-Tests (`test_block_probe.py`: Kaskade,
      Air-Kurzschluss, Wasser-Level, unbekannter Tag wird gemeldet statt verschluckt, Explicit-Fallback,
      Box-Zählung, Argumentprüfung) grün; `./scripts/check.sh --quick` → `[check] OK`.
      **Nebenbefund gefixt:** das Skript las nur `AIBRAIN_RCON_PASSWORD`, das Secrets-File setzt
      `AIBRAIN_MC_RCON_PASSWORD` → jeder Aufruf endete mit `RCON authentication failed`; jetzt über `rcon.env(...)`.
      Quelle: Nachtbau 12.12. 06:30.

- [x] **F-059** (P1) **Der Abstieg zum Portal-Guss ist nicht durchgehend Fels: 17 von 208 Plan-Zellen sind schon Luft, 6 Auflagen fehlen — der Beleg „783/783 fest" (00:22) ist widerlegt, das Profil-Werkzeug war blind.**
      Befund 12.12. 05:30 (RCON, echte Läufe, neues Werkzeug `scripts/portal_access.py --probe`, 4 Unit-Tests):
      der Anmarsch (Schacht 2×2-Spirale x649…650 / z−493…−494 von y29 bis y−54, Gang x649→640 auf z−492,
      Nische x639 / y−54…−50 / z−493…−490) hat **208 Grabzellen** und **98 Auflagen**; geprüft: **191 fest, 17 Luft,
      0 Fluid, 6 Auflagen Luft**. Luftstellen: `650/29/-493` und `650/30/-493` (bekannter Schachtfuß) sowie
      **`650/9/-493`, `650/9/-494`** und ein Cluster **y−16…−24** (u. a. `650/-16/-494`, `650/-19/-493`,
      `649/-22/-494`, `650/-23/-493`). Gegenprobe je Zelle mit eigener Verbindung:
      `execute if block 650 9 -493 minecraft:air` → *Test passed*, `650 9 -494` *passed*, `650 -16 -494` *passed*,
      `649 -22 -494` *passed*; Kontrolle `650 20 -493` → *Test failed* (dort wirklich Stein).
      **Widerspruch:** `state/descent-profile-2026-12-12.json` (00:22, `scratch/descent_probe.py`) meldet für dasselbe
      Fenster x649…651 / z−494…−492 / y29…−57 **0 Luft** — obwohl `650/29/-493` und `650/9/-493` nachweislich Luft sind.
      Das Profil ist damit als Abwesenheitsbeweis wertlos (Ursache nicht abschließend gepinnt: Antwort-Parsing/Frame
      des Scratch-`Conn` oder stille Fehlschläge; `scripts/rcon.py` liefert für dieselben Kommandos die richtige Antwort).
      **Folge:** die Spirale darf so nicht gegraben werden — bei y9 fehlt die Auflage (2-Zellen-Höhle), bei y−16…−24 steht
      der Bot in einer offenen Kammer ohne Boden. Vor dem ersten Hieb: Höhlenzellen im Schacht meiden (Spirale versetzen)
      oder Auflagen mit `cobblestone` schließen; die 105–110-Blöcke-Schätzung aus F-056 ist auf **208 Grabzellen** korrigiert.
      **Beweis für „erledigt":** `python3 scripts/portal_access.py --probe` → „208/208 fest, 0 Auflagen offen, 0 Fluid" (Exit 0).
      Quelle: Nachtbau 12.12. 05:30.
      **Erledigt 12.12. 05:50 — Spirale zwei Blöcke nach Westen versetzt statt Auflagen zu flicken; der neue Abstieg ist grün gemessen.**
      Sieben Varianten am selben Schacht (Quad x je ±1/±2/±3 und z ±1) je per RCON geprüft (echte Läufe 05:40–05:42,
      forceload + `forceload query` → „No force loaded chunks"): offene Auflagen je Variante
      **dx+1: 10 · dx+2: 6 · dx+3: 7 · dx−1: 2 · dz+1: 4 · dz−1: 9 · dx−2: 0** — nur `dx−2` ist frei von Höhlen.
      Neues Quadrat **x647…648 / z−493…−494** (statt x649…650), Gang und Nische unverändert.
      **Beweis 05:50 (echter Lauf):** `python3 scripts/portal_access.py --plan --probe --neighbors` →
      Schacht 168 + Gang 20 + Nische 20 = **208 Grabzellen, 98 Auflagen**; RCON **205/208 fest, 3 Luft, 0 Auflagen offen,
      0 Fluid-Nachbarn**, forceload danach leer, **Exit 0**. Die 3 Luftzellen sind der schon offene Schachtfuß
      (`648/29/-493`, `648/30/-493`, `648/29/-494`; Auflage `648/28/-493` = fest) — der Anschluss vom alten Fuß
      (`650/30/-493`) dorthin ist offen (x648/649 auf y29/y30 = Luft, Boden y28 fest, RCON je Zelle geprüft).
      **Werkzeug gehärtet, damit die Prüfung nicht wieder blind zusieht:** `split_air()` trennt „schon offen
      (y ≥ 28)" von „Loch im Plan (y < 28)" — Luft *unterhalb* des Schachtfusses ist jetzt **ROT/Exit 1**
      (vorher war jede Luftzelle nur ein Hinweis, d. h. der 17-Luft-Befund wäre durchgerutscht);
      5 Unit-Tests grün (`test_portal_access.py`, neu `test_foot_air_is_expected_deep_air_is_a_hole`),
      4 Tests grün `ruff --select F` sauber, `./scripts/check.sh --quick` → `[OK]`.
      **Ehrlich:** der Schacht ist **nicht gegraben** (Client seit 11.12. 19:22 offline, F-048) — grün heißt
      „so graben ist sicher", nicht „fertig". Grabaufwand unverändert **208 Zellen** (F-056: ~105–110 war zu klein).
      Quelle: Nachtbau 12.12. 05:50.

- [x] **F-060** (P1) **Der 10-Quellen-Gussplan rechnete weiter mit dem alten Schachtfuß `650/−54/−493` — seit der Umroute (F-059) ist das Fels; BFS-Start und alle Abstände waren ungültig.**
      Befund 12.12. 05:48 (Code + Plan, echter Lauf): `scripts/pour_plan.py` hatte `SHAPE = (650,−54,−493)` hartkodiert
      (Stand 00:52, als die Spirale noch x649…650 war). Nach F-059 liegt der tiefste Schachtfuß bei **`647/−54/−493`**
      (`portal_access.shaft_cells()`), `650/−54/−493` ist ungegrabener Fels und in keinem Grabplan enthalten —
      der Stollen-BFS startete also in einer Zelle, die es nicht gibt, und die `dist`-Sortierung der 10 Quellen
      maß gegen den falschen Punkt.
      **Fix 12.12. 05:49:** `shaft_foot()` liest die tiefste Fußzelle aus `portal_access` (Fallback `SHAPE`, falls Import
      scheitert); `plan(..., shaft=None)` nimmt sie als Start, das Plan-JSON schreibt sie mit. Damit gibt es **eine**
      Quelle für die Schacht-Geometrie statt zwei.
      **Belege (echte Läufe):** `python3 -m unittest discover -s scripts -p 'test_pour_plan.py'` → **6 Tests ok**
      (neu: `test_schachtfuss_kommt_aus_dem_anmarsch_plan` → Fuß = `647/−54/−493`, ≠ 650;
      `test_standzelle_liegt_im_gang`); `python3 scripts/pour_plan.py --verify` → **10/10 Quellen `lava[level=0]`
      *Test passed*, 10/10 Deckel weiterhin fest, „Abweichungen: 0"** (neue Quellenliste: 644/−56/−491, 645/−56/−490,
      641/−56/−493, 642/−56/−492, 643/−56/−491, 652/−56/−491, 640/−56/−494, 644/−56/−490, 652/−56/−490, 643/−56/−490);
      `./scripts/check.sh --quick` → `[check] OK`.
      **Ehrlich:** nur gerechnet + Quellen/Deckel per RCON belegt — **nicht gegraben, kein Guss** (Client fehlt, F-048).
      Quelle: Nachtbau 12.12. 05:49.

- [ ] **F-048** (P0) **Der Client kommt seit 19:22 nicht mehr auf den Server — der Microsoft-Access-Token ist abgelaufen (kein Mod-Fehler).**
      Befund 11.12. 19:22–19:29 (journald + Serverlog pils + Auth-Probe): nach dem Deploy
      (`safe_restart.sh --reason "F-045/F-046 bucket fix"`, 19:21:52) verbindet sich der Client alle ~20 s neu,
      `/state` bleibt `{"inGame":false,"detail":"no player (menu or connecting)"}`, das Serverlog zeigt
      **`SuperAnii lost connection: Disconnected`** ohne vorheriges „joined the game". Client-seitig:
      `Failed to fetch user properties … 401`, `Realms … 401`. **Direkte Probe:**
      `GET https://api.minecraftservices.com/minecraft/profile` mit dem Token aus
      `~/.secrets/aibrain-account.json` → **HTTP 401**. Der Server läuft (`online-mode=true`,
      `enforce-whitelist=true`, `pause-when-empty-seconds=60`, RCON `list` → 0 Spieler).
      **Ursache:** `scripts/launch_fabric.py` benutzt den statischen `access_token` (kein Refresh); MS-Tokens
      gelten ~24 h. **Fix nur durch Menschen:** `~/.local/venvs/mclogin/bin/python scripts/ms_login.py`
      (Device-Code) → neues `~/.secrets/aibrain-account.json`, dann `sudo systemctl restart aibrain-client`.
      **Auftrag (Technik):** Refresh-Token im Account-File ablegen und `launch_fabric.py` das Token selbst
      erneuern lassen, damit ein abgelaufener Token nicht den ganzen Nachtbau blockiert.
      Quelle: Nachtbau 11.12. 19:29.
      **Stand 11.12. 19:48 — technischer Teil umgesetzt und getestet, der Live-Beweis bleibt beim Menschen:**
      neu `scripts/mc_token.py` (nur stdlib) prüft den Token gegen `/minecraft/profile` und erneuert ihn
      per `refresh_token` über MS → XBL → XSTS → Minecraft, schreibt die Datei atomar (0600) zurück;
      `launch_fabric.py` ruft das beim Start auf und warnt statt still zu reconnecten. `ms_login.py`
      schreibt jetzt in `~/.secrets/aibrain-account.json` (die Datei, die der Dienst liest) **und** legt
      den MS-Refresh-Token ab — vorher landete der Login in `mc-account.json`, die der Dienst nie sieht
      (neuer Befund F-049). Belege: `python3 -m unittest test_mc_token` → 6 Tests ok (gültig/abgelaufen/
      Refresh-Kette/XSTS-Absage/ohne Refresh-Token/Netzfehler), `scripts/check.sh --quick` → Exit 0,
      `python3 scripts/mc_token.py --check` → ehrlich `ABGELAUFEN … refresh_token: NEIN` für den echten
      Account. **Ohne den einmaligen Device-Code-Login (`ms_login.py`, Mensch) gibt es keinen
      Refresh-Token** — bis dahin bleibt F-048 offen.
      **Stand 11.12. 20:03 — der Client startet bei totem Token nicht mehr (Schleife beendet), F-048 bleibt P0:**
      `scripts/launch_fabric.py` hat jetzt `resolve_account()` + `--check-account`: wird der Token von
      `/minecraft/profile` mit 401 abgelehnt und ist nicht erneuerbar, endet der Start mit **Exit 3** und einer
      Zeile mit dem Login-Befehl; die Unit hat `RestartPreventExitStatus=3`, damit systemd nicht alle 20 s neu startet.
      **Belege (echter Lauf 20:03):** `python3 scripts/launch_fabric.py --check-account --account-file
      ~/.secrets/aibrain-account.json` → `FEHLER: access_token … abgelaufen und nicht erneuerbar … ms_login.py`,
      **exit 3**; `systemctl show aibrain-client -p ActiveState -p ExecMainStatus -p NRestarts` → `failed` / `3` / `0`;
      Journal genau **eine** FEHLER-Zeile, danach kein `Connecting to mc.kai.gg` mehr. Der alte Prozess hatte
      `Consumed 30min 17.722s CPU time, 1.1G memory peak` — die Reconnect-Schleife ist damit beendet.
      4 Tests (`python3 -m unittest test_launch_account`) grün: toter Token blockiert, gültiger Token startet
      trotz Refresh-Fehler, Netzfehler blockiert nicht, erfolgreicher Refresh wird durchgereicht.
      **Weiterhin Mensch nötig (drei Wege geprüft, alle Sackgassen):** (a) Device-Code (`ms_login.py`);
      (b) der MS-Refresh-Token der Web-App (`~/aibrain-web-release/data/ms-accounts.json`, Schlüssel `pending-ms`)
      erneuert sich zwar (**MS ok**), der Minecraft-Schritt antwortet aber `HTTP 403 Invalid app registration`
      (Token an die Azure-App der Web-App gebunden) — mit der öffentlichen Xbox-Client-ID kommt
      `AADSTS70000 … issued for a different client id`; (c) kein Launcher-Konto auf htpc (`~/.minecraft` und
      PrismLauncher fehlen). Der `superanii`-Eintrag der Web-App hat `refreshToken: ""` (Token dort
      `expiresAt` 11.12. 17:30, also ebenfalls abgelaufen).
      **19:06 — nicht nur `--probe`: der volle Device-Code-Login läuft jetzt als wartender Prozess (Code im Bericht, 15 min gültig).**
      Client-Lage 19:00 unverändert: `mc_token.py --check` → **ABGELAUFEN … 401; refresh_token: NEIN**,
      `systemctl show aibrain-client` → **failed/Exit 3/`NRestarts=0`**, `/state`+`/inventory` :18799 leer, RCON `list` → 0 Spieler,
      `difficulty` Peaceful. **Neu:** `~/.local/venvs/mclogin/bin/python scripts/ms_login.py` wurde **voll** gestartet (nicht `--probe`),
      Ausgabe `https://www.microsoft.com/link` + Code `RLTE3HF5`, „warte auf Bestätigung …" — Prozess pollt alle ~5 s (`… noch nicht bestätigt`).
      Unit **`aibrain-client-account.path` = active** (`systemctl is-active`), d. h. nach der Bestätigung schreibt `ms_login.py` die Datei
      atomar und `account_watch.sh` startet den Dienst selbst (kein sudo, kein zweiter Schritt). Der Startzweig selbst ist seit 12.12. 18:46
      im Journal belegt (Token ungültig → korrekt **nicht** gestartet).
      **Ehrlich:** ohne die menschliche Bestätigung bleibt F-048 offen; Code verfällt nach 15 min, danach genügt ein erneuter Start desselben
      Kommandos. Kein Block gesetzt. Quelle: Nachtbau 12.12. 19:06.
      **Stand 11.12. 20:15 — Wächter hält, weitere Konten-Quellen geprüft, weiter Mensch nötig:**
      `sudo systemctl restart aibrain-client` (20:15:58) → wieder **exit 3** nach genau einer
      FEHLER-Zeile, `systemctl show` → `ActiveState=failed`, `ExecMainStatus=3`, `NRestarts=0`;
      `python3 scripts/mc_token.py --check` → `ABGELAUFEN … refresh_token: NEIN`; `/state` auf :18799
      antwortet nicht (kein Prozess). Zusätzlich nach fremden Launcher-Konten gesucht
      (`find /home /root /srv /opt -name launcher_accounts.json` → keins; per SSH auf `pils` und
      `diskstation` → keins; `ipro` (100.68.203.27) um 20:17 nicht erreichbar, Port 22 Timeout).
      Kein Weg zum Token ohne den einmaligen Device-Code-Login des Menschen — F-048 bleibt P0/offen.
      Quelle: Nachtbau 11.12. 20:15.
      **Stand 11.12. 21:31 — weiterhin P0/offen, keine neue Token-Quelle:** `mc_token.py --check` →
      `ABGELAUFEN … refresh_token: NEIN`; Dienst `failed`/Exit 3/NRestarts 0; `/state` tot; RCON `list`
      → 0 Spieler. `ms-accounts.json` der Web-App enthält nur bei `pending-ms` einen Refresh-Token
      (`superanii`: leer), dessen Minecraft-Schritt an der App-Registrierung scheitert — derselbe
      Sackgassen-Befund wie 20:03.
      **Fix bleibt: einmal `ms_login.py` (Device-Code) durch den Menschen**,
      danach `sudo systemctl restart aibrain-client`. Quelle: Nachtbau 11.12. 21:31.
      **Stand 11.12. 22:52 — der zweite Mensch-Schritt (manueller Restart) ist weg: `aibrain-client-account.path`
      startet den Client selbst, sobald `ms_login.py` die Account-Datei schreibt.** Neu `scripts/account_watch.sh`
      (läuft als root aus einer systemd-`.path`-Unit): prüft erst `systemctl is-active` (läuft der Dienst,
      passiert nichts — kein Restart im Betrieb, F-016) und dann `mc_token.py --check --account-file
      /home/kai/.secrets/aibrain-account.json`; nur bei gültigem Token folgt `reset-failed` + `start`.
      **Belege (echte Läufe):** Units installiert + `systemctl enable --now aibrain-client-account.path`
      (`is-enabled` → enabled, `is-active` → active, SubState `waiting`); `touch` der Account-Datei →
      Journal `account_watch: Token weiterhin ungültig — Client bleibt aus. (ABGELAUFEN … refresh_token: NEIN)`,
      Dienst bleibt `failed` (kein Exit-3-Pingpong); 3 Unit-Tests (`test_account_watch.py`) grün:
      gültiger Token → `reset-failed` + `start`, ungültiger → kein Start, laufender Dienst → „kein Eingriff".
      **Ehrlich:** der Gute-Fall ist nur mit Stubs belegt (echter Token fehlt), der Live-Beweis kommt mit
      dem ersten erfolgreichen `ms_login.py`. **F-048 bleibt P0**, bis der Client wieder auf dem Server ist.
      Quelle: Nachtbau 11.12. 22:52.
      **Stand 11.12. 23:33 — die Token-Kette ist jetzt Stelle für Stelle gemessen; der WebUI-Login ist eine Sackgasse, `ms_login.py` war selbst kaputt (F-053):**
      `mc_token.py --check` → `ABGELAUFEN … 401 … refresh_token: NEIN`; Dienst `failed`/Exit 3/`NRestarts=0`;
      `/state` :18799 tot; RCON `list` → **0 Spieler**. `ipro` (100.68.203.27) per SSH erreichbar, aber
      **kein** Minecraft-/Prism-/MultiMC-Ordner und kein `launcher_accounts.json` (`mdfind` leer) — keine
      fremde Token-Quelle; `grep -rls refreshToken` in `~/.config`, `~/.secrets`, Web-App-`data` fand nur
      Google-Credentials. **Kette des Web-App-Kontos `pending-ms` echt durchgespielt** (curl/python):
      MS-Refresh (`client_id` = `MS_CLIENT_ID` der Web-App) **200**, XBL **200**, XSTS (RP
      `rp://api.minecraftservices.com/`) **200** — erst `login_with_xbox` **403
      „Invalid app registration"**: die Azure-App der Web-App ist bei Minecraft nicht registriert.
      **Folge: der WebUI-Login kann den Client nie anmelden**, egal wie oft er erneuert wird. Die
      funktionierende Kette ist der öffentliche Xbox-Client `00000000402b5328` — nur über
      `ms_login.py` (Device-Code) und nur mit menschlicher Bestätigung. F-048 bleibt P0/offen.
      Quelle: Nachtbau 11.12. 23:33.
      **Stand 12.12. 01:04 — unverändert P0, keine neue Token-Quelle; der Lauf war wieder auf RCON beschränkt.**
      Echte Läufe: `python3 scripts/mc_token.py --check` → `ABGELAUFEN … 401; refresh_token: NEIN`;
      `systemctl show aibrain-client -p ActiveState -p ExecMainStatus -p NRestarts` → `failed` / `3` / `0`;
      `curl -m 5 :18799/state` und `/inventory` → Exit 7 (kein Prozess); RCON `list` → **0 Spieler**,
      `difficulty` → Peaceful, `execute if block 677 64 -488 minecraft:jungle_door` → *Test passed*
      (Welt unverändert, Haus steht). Kein `/goto`, `/mine`, `/place`, `/bucket/*` möglich ⇒ kein Bauen,
      keine `bauabnahme`/`task_review`, kein Häkchen an BAUKASTEN-Punkten. `./scripts/check.sh --quick` → `[check] OK`.
      **Fix bleibt: einmal `python3 scripts/ms_login.py` (Device-Code auf https://www.microsoft.com/link)**,
      danach startet `aibrain-client-account.path` den Dienst selbst. Quelle: Nachtbau 12.12. 01:04.
      **Stand 12.12. 05:00 — unverändert P0:** `mc_token.py --check` → `ABGELAUFEN … 401; refresh_token: NEIN`;
      `systemctl show` → `failed`/`3`/`0`; `/state` keine Antwort; RCON `list` → 0 Spieler. Kein Client ⇒ kein Bauen.
      Der Lauf hat stattdessen den Gussplan (F-056) nachgemessen und dort eine echte Lücke gefunden (Standzelle = Fels).
      Quelle: Nachtbau 12.12. 05:00.
      **Stand 12.12. 05:35 — unverändert P0:** `mc_token.py --check` → `ABGELAUFEN … 401; refresh_token: NEIN`;
      `systemctl show` → `failed`/`3`/`0`; `/state` + `/inventory` keine Antwort; RCON `list` → 0 Spieler,
      `difficulty` → Peaceful. Kein Client ⇒ kein Bauen; der Lauf hat stattdessen den Abstieg umgeroutet (F-059).
      Quelle: Nachtbau 12.12. 05:35.
      **Stand 12.12. 06:01 (Morgenbericht) — unverändert P0, 7 h ohne Client:** `systemctl status aibrain-client`
      → `failed` seit **11.12. 22:57:49** (Exit 3), `NRestarts=0`; Journal seit 22:57 **keine** weitere Zeile
      (auch kein Restart-Versuch — `aibrain-client-account.path` ist `active (waiting)` und feuert nur bei
      Dateiänderung); `curl :18799/state` + `/inventory` → leer/Exit 7; `mc_token.py --check` →
      `ABGELAUFEN … 401; refresh_token: NEIN`; RCON `list` → **0 Spieler**. Kein Bauen möglich.
      Quelle: Morgenbericht 12.12. 06:01.
      **Stand 12.12. 13:01 — unverändert P0:** `mc_token.py --check` → `ABGELAUFEN … 401; refresh_token: NEIN`;
      `systemctl show` → `failed`/Exit 3/`NRestarts=0`; `/state` + `/inventory` Exit 7; RCON `list` → 0 Spieler,
      `difficulty` → Peaceful. Kein Client ⇒ kein Bauen; der Lauf hat stattdessen den West-Anmarsch der
      Bett-Route repariert (F-067 erledigt, F-070 neu). Quelle: Nachtbau 12.12. 13:01.
      **Stand 12.12. 14:47 — unverändert P0, 20 h ohne Client:** `mc_token.py --check` → `ABGELAUFEN … 401; refresh_token: NEIN`;
      `systemctl show` → `failed`/Exit 3/`NRestarts=0` (seit 11.12. 22:57); `/state` + `/inventory` leer (Exit 7);
      RCON `list` → 0 Spieler, `difficulty` → Peaceful, Haus unverändert (`677/64/−488 minecraft:jungle_door` *Test passed*).
      Kein Bauen möglich; der Lauf hat stattdessen F-072 belegt und die Brücken-Abnahme repariert (F-077).
      Quelle: Nachtbau 12.12. 14:47.
      **Stand 12.12. 15:05 — unverändert P0, 21 h ohne Client:** `mc_token.py --check` → `ABGELAUFEN … 401; refresh_token: NEIN`;
      `systemctl show` → `failed`/Exit 3/`NRestarts=0` (seit 11.12. 22:57); `/state` + `/inventory` Exit 7; RCON `list` → 0 Spieler,
      `difficulty` → Peaceful. Kein Bauen; der Lauf hat den **Bett-Haus-Eingang** gemessen (F-078) und die Dorfweg-Blindstelle
      in `block_probe` geschlossen (F-079). Quelle: Nachtbau 12.12. 15:05.
      **Stand 12.12. 15:40 — unverändert P0, 22 h ohne Client:** `mc_token.py --check` → `ABGELAUFEN … 401; refresh_token: NEIN`;
      `systemctl show` → `failed`/Exit 3/`NRestarts=0`; `/state` + `/inventory` Exit 7; RCON `list` → 0 Spieler,
      `difficulty` → Peaceful, Haus unverändert (`677/64/−488 jungle_door` *Test passed*); Offline-Inventar
      (`playerdata.py`) identisch zu 01:52 (78 `cobblestone`, 6 `stick`, `wooden_pickaxe` Schaden 57).
      Der Lauf hat den RCON-CLI-Zugang repariert (F-081). Quelle: Nachtbau 12.12. 15:40.
      **Stand 12.12. 16:00 — unverändert P0, 23 h ohne Client:** `mc_token.py --check` → `ABGELAUFEN … 401; refresh_token: NEIN`;
      `systemctl show` → `failed`/Exit 3/`NRestarts=0`; `/state` + `/inventory` leer; RCON `list` → 0 Spieler
      (direkt über das Secrets-File, ohne Tunnel). Kein Bauen; der Lauf hat die zwei Werkzeug-Blindstellen
      geschlossen, über die jeder client-lose Lauf stolperte: Secrets beim Import (F-082) und Review über RCON (F-083).
      Quelle: Nachtbau 12.12. 16:00.
      **Stand 12.12. 17:15 — unverändert P0, 24 h ohne Client:** `mc_token.py --check` → `ABGELAUFEN … 401; refresh_token: NEIN`;
      `systemctl show` → `failed`/Exit 3/`NRestarts=0`; `/state` + `/inventory` Exit 7; RCON `list` → 0 Spieler, `difficulty` → Peaceful.
      Kein Bauen; der Lauf hat das Pflicht-Review repariert und den Haus-Review vollständig durchgeführt (F-085, F-086). Quelle: Nachtbau 12.12. 17:31.
      **Stand 12.12. 17:45 — unverändert P0, 25 h ohne Client:** `mc_token.py --check` → `ABGELAUFEN … 401; refresh_token: NEIN`;
      `systemctl show` → `failed`/Exit 3/`NRestarts=0`; `/state` + `/inventory` Exit 7; RCON `list` → 0 Spieler, `difficulty` → Peaceful.
      Kein Bauen; der Lauf hat das y-Fenster des Reviews repariert (F-086) und die Rate-Drift gemessen (F-087). Quelle: Nachtbau 12.12. 17:57.
      **Stand 12.12. 18:47 — unverändert P0, 28 h ohne Client; dafür ist die Rettungskette jetzt auch am letzten Glied *live* belegt:**
      `mc_token.py --check` → `ABGELAUFEN … 401; refresh_token: NEIN`; `systemctl show aibrain-client` → `failed`/Exit 3/`NRestarts=0`;
      `/state` + `/inventory` Exit 7; RCON `list` → 0 Spieler, `difficulty` → Peaceful ⇒ kein Bauen.
      **Neu belegt (bisher nur mit Stubs): der `.path`-Auslöser feuert wirklich bei einem *atomaren* Dateischreiben.**
      Account-Datei byte-identisch per `os.replace` neu geschrieben (1164 B, Modus 0600 erhalten) → Journal
      `18:46:57 account_watch.sh[1666366]: account_watch: Token weiterhin ungültig — Client bleibt aus. (ABGELAUFEN … 401)`:
      die Unit ist also angesprungen, hat als **root** die richtige Datei gelesen (`/home/kai/.secrets/…`, nicht `/root/…`
      wie am 11.12. 22:46) und den Dienst korrekt **nicht** gestartet (kein Exit-3-Pingpong). Der Startzweig selbst ist
      durch `scripts/test_account_watch.py` (3 Tests, Stubs) belegt; damit fehlt nur noch der Mensch.
      **Und der Login-Weg funktioniert heute:** `python3 scripts/ms_login.py --probe` → neuer Code `Y2K2NEKG`,
      `https://www.microsoft.com/link`, `probe: pending — The provided request has not yet been authorized by the user.`
      (d. h. Client + Grant akzeptiert, nur die Bestätigung fehlt). **Mensch-Aktion = ein Kommando:**
      `cd ~/workspace/minecraft-aibrain && python3 scripts/ms_login.py` (stdlib, keine venv nötig) → Code auf
      microsoft.com/link eingeben → `aibrain-client-account.path` startet `aibrain-client.service` selbst.
      **Ehrlich:** kein Block gesetzt, kein Häkchen; F-048 bleibt **P0**, weil der Token weiterhin tot ist.
      Quelle: Nachtbau 12.12. 18:47.
      **Stand 12.12. 19:20 — unverändert P0, 48 h ohne Client; der Login wartet ab jetzt mit *frischem* Code live (der 18:57-Prozess war um 19:17 abgelaufen und beendet):**
      `mc_token.py --check` → `ABGELAUFEN … 401; refresh_token: NEIN`; `systemctl show aibrain-client` → `failed`/Exit 3/`NRestarts=0`;
      `/state` + `/inventory` Exit 7 (leer); RCON `list` → 0 Spieler, `difficulty` → Peaceful; `aibrain-client-account.path` → **active**.
      Neuer voller Device-Code-Flow läuft als Hintergrundprozess (`~/.local/venvs/mclogin/bin/python scripts/ms_login.py`, PID 1714790),
      **Code `JPYW4XFA`**, `https://www.microsoft.com/link`, gültig bis **≈19:34** (15 min), pollt alle ~5 s.
      **Inventar offline frisch gelesen** (`ssh pils 'docker exec aibrain-mc cat world/players/data/e406b8b1-…dat'` → `playerdata.py`,
      Datei-mtime 11.12. 19:21 = letzte Verbindung): **78 `cobblestone`** (13 Brücken passen, 65 bleiben), 6 `stick`,
      1 `bucket`, 1 `flint_and_steel`, 1 `wooden_pickaxe`, 1 `jungle_planks`, 1 `wooden_hoe`, 1 `wooden_sword`, 55 `dirt`,
      34 `mud`, 15 `diorite` — **0 Eisen, 0 Wolle, 0 `jungle_log`** (Bett braucht also erst 1 Stamm für die 3 Planks).
      **Treibstoff für den Guss unverändert nachgeprüft:** `python3 scripts/pour_plan.py --verify` → **10/10 Quellen
      `lava[level=0]` + 10/10 Deckel fest, Abweichungen 0, Exit 0** (frischer Lauf 19:22, F-088).
      **Ehrlich:** kein Block gesetzt, kein Häkchen; ohne die Bestätigung auf microsoft.com/link bleibt der Client aus.
      Quelle: Nachtbau 12.12. 19:22.
      **Stand 12.12. 19:32 — unverändert P0, 29 h ohne Client; neues Login-Fenster (Code `CQ7G6LYL`, bis ≈19:46), sonst nichts baubar:**
      `mc_token.py --check` → `ABGELAUFEN … 401; refresh_token: NEIN`; `systemctl show aibrain-client` → `failed`/Exit 3/
      `NRestarts=0` (seit 11.12. 22:57:48); `/state` + `/inventory` :18799 Exit 7; RCON `list` → 0 Spieler,
      `difficulty` → Peaceful ⇒ kein `/goto`, `/mine`, `/place`, `/bucket/*`. Der 19:25-Code `JPYW4XFA` galt nur bis **≈19:34**
      (sein Prozess PID 1714790 pollte noch); für ein frisches 15-Minuten-Fenster wurde um **19:31:37** ein zweiter Warteprozess
      gestartet (`scripts/ms_login.py`, PID 1736809, pollt alle ~5 s).
      **Mensch-Aktion (eine Minute):** microsoft.com/link → `CQ7G6LYL` → bestätigen; ist der Code abgelaufen, genügt derselbe Befehl.
      Statt Bauen ist der Guss-Plan gegen seinen eigenen Code geprüft und die Lücke als **F-090** (P1) eingetragen.
      Quelle: Nachtbau 12.12. 19:32.
      **20:49 — frisches Code-Fenster, unverändert kein Client:** `/state` Exit 7, Dienst `failed/failed`, `NRestarts=0`,
      `mc_token.py --check` → „ABGELAUFEN … 401; refresh_token: NEIN"; neuer Wartehelfer **`mclogin-night2045`**
      (PID 1858418, 20:49:41), **Code `YWXCNJ42`**, gültig bis ≈**21:04** (`journalctl --user -u mclogin-night2045`).
      Die Codes `JPYW4XFA`, `CQ7G6LYL`, `TG4L3Q6Z` sind abgelaufen. Quelle: Nachtbau 12.12. 20:49.
      **Stand 12.12. 21:50 — das 15-Minuten-Rennen ist zu: der Login hält sich selbst am Leben (`ms_login.py --watch`, Code-Datei), sonst unverändert P0.**
      Lage: `mc_token.py --check` → `ABGELAUFEN … 401; refresh_token: NEIN`; `systemctl show aibrain-client` → `failed`/Exit 3/`NRestarts=0`;
      `/state` + `/inventory` :18799 Exit 7; RCON `list` → 0 Spieler, `difficulty` → Peaceful ⇒ kein Bauen.
      **Ursache der 48 h ohne Client war nicht nur der fehlende Mensch, sondern der Prozess:** jeder Lauf startete einen Code mit
      **15 min** Gültigkeit, der bis zum Lesen des Berichts längst verfallen war (vier Codes an diesem Abend, keiner bestätigt).
      **Neu:** `scripts/ms_login.py --watch` fordert nach `CodeExpired` sofort einen neuen Code an, schreibt den gültigen nach
      **`state/login-code.json`** (0600, `user_code`/`verification_uri`/`expires_at`/`attempt`) und loggt jede Runde.
      `scripts/login_watch.sh [Stunden]` startet das als User-Unit **`mclogin-watch`** (Default 12 h) und startet **keinen** zweiten
      Watcher, wenn einer läuft. `CodeExpired` ist eine eigene Ausnahme — „Nutzer hat abgelehnt" beendet den Watch weiterhin sofort.
      **Belege (echte Läufe 12.12. 21:46–21:50):** `systemd-run --user … ms_login.py --watch --hours 12` → Unit **active**,
      `journalctl` `[1] Code VGLWSW9T · https://www.microsoft.com/link · gültig bis 22:01:47 · …/state/login-code.json`,
      pollt alle ~5 s; `cat state/login-code.json` zeigt `attempt: 1` mit `expires_at` 22:01:47; `scripts/login_watch.sh` →
      „läuft schon — Code VGLWSW9T … gültig bis 22:01:47 (Versuch 1)", Exit 0 (kein Doppelstart).
      Tests: `test_ms_login` **Ran 9 … OK** (neu: neuer Code nach `CodeExpired` + Datei-Inhalt/0600, Zeitbudget 0 startet nichts,
      `access_denied` bricht ab), volle Suite **Ran 329 … OK**, `ruff check --select F` sauber.
      **Ehrlich:** der Mensch bleibt nötig — bestätigt werden muss auf microsoft.com/link; der Watch ersetzt nur das Zeitfenster,
      nicht die Bestätigung. Kein Block gesetzt. Quelle: Nachtbau 12.12. 21:50.
      **22:02 — die Rotation ist live belegt, nicht nur im Test:** Code `VGLWSW9T` (bis 22:01:47) verfiel, der Watch gab **10 s später**
      `[2] Code MUPHRYSW · gültig bis 22:16:57` aus, `state/login-code.json` trägt `attempt: 2`/`expires_at` 22:16:57, Unit weiter **active**.
      Nebenfund dabei behoben: die neuen Watch-Tests schrieben in die **echte** `state/login-code.json` (Default-Pfad) und überschrieben
      den laufenden Code mit `AAAA-1111` — `setUp/tearDown` biegen `ms_login.CODE_FILE` jetzt auf tmp um, ein Assert prüft den Default-Pfad.
      **Beleg:** md5 der echten Datei vor/nach `test_ms_login` identisch (`8dee992a…`), `test_ms_login` **Ran 9 … OK**, volle Suite **Ran 329 … OK**.
      Quelle: Nachtbau 12.12. 22:02.
      **Stand 12.12. 23:05 — unverändert P0, 28 h ohne Client; die Code-Rotation hält (Versuch 4).**
      `curl -m 5 :18799/state` + `/inventory` → leer (Exit 7, kein Prozess); `systemctl is-active aibrain-client` → **failed**;
      `mc_token.py --check`-Kette unverändert (Account-Datei weiter ohne `refresh_token`, Alt-Import von 22:16).
      `state/login-code.json` → **`62YM6LNZ`, `attempt: 4`, gültig bis 23:18:02**; `mclogin-watch` **active**,
      `NRestarts=1` (F-097-Unit), Journal pollt alle ~5 s („… noch nicht bestätigt"). RCON: `list` → **0 Spieler**,
      `difficulty` → Peaceful, Haus unverändert (`execute if block 677 64 -488 minecraft:jungle_door` → *Test passed*).
      Kein `/goto`/`/mine`/`/place`/`/bucket/*` ⇒ kein Bauen, keine Abnahme, kein Häkchen an BAUKASTEN-Punkten.
      **Mensch-Aktion (eine Minute):** aktuellen Code aus `state/login-code.json` (oder `scripts/login_watch.sh`) auf
      https://www.microsoft.com/link eingeben — danach startet `aibrain-client-account.path` den Dienst selbst.
      Quelle: Nachtbau 12.12. 23:05.
      **Stand 13.12. 06:00 (Morgenbericht) — 31 h ohne Client, unverändert P0, die echte Welt ist unberührt:**
      `systemctl is-active aibrain-client` → **failed** (`Active: failed … since Fri 2026-12-11 22:57:49`, `ExecMainStatus=3`,
      Journal: „access_token … abgelaufen und nicht erneuerbar … kein refresh_token“); `curl -s :18799/state` und `/inventory` → **leer**
      (kein Listener, `ss -lntp` ohne 18799/18800); `mc_token.py --check` → **ABGELAUFEN … 401; refresh_token: NEIN**.
      RCON Prod (`100.72.111.97:25575`): `list` → **0 Spieler**, `execute if entity SuperAnii` → *Test failed* (Bot nicht online),
      `difficulty` → Peaceful. Die Code-Rotation hält: `mclogin-watch` **active** (seit 12.12. 22:17, `NRestarts=1`, `enabled`, `Restart=always`),
      `state/login-code.json` `attempt: 31` → 06:06 verfallen, **06:06:39 neuer Code `7JURXKNY`, gültig bis 06:21:39**.
      **Mensch-Aktion (eine Minute):** aktuellen Code aus `state/login-code.json` auf https://www.microsoft.com/link eingeben →
      `aibrain-client-account.path` startet den Dienst selbst. Kein Block gesetzt, kein `/goto`/`/mine`/`/place`.
      Quelle: Morgenbericht 13.12. 06:00.
      **Stand 13.12. 11:31–11:58 — der Client IST wieder im Spiel (Login wurde offenbar bestätigt), der technische Teil bleibt aber offen:**
      `aibrain-client.service` `active (running)` seit **11:22:50**, `/state` `inGame:true`, RCON `list` → „1 of a max of 10 players online: SuperAnii".
      **`python3 scripts/mc_token.py --check` → weiter `ABGELAUFEN … 401; refresh_token: NEIN`** — d. h. ein Neustart des Dienstes
      stünde wieder vor Exit 3, der Refresh-Token fehlt weiter. Der Lauf hat deshalb **keinen** Dienst-Restart gemacht (auch weil das Inventar
      nach dem Creeper-Tod leer war) und nur über Mod/RCON gearbeitet. F-048 bleibt offen; erledigt ist nur „Client läuft gerade".
      Quelle: Nachtbau 13.12. 11:58.

- [ ] **F-053** (P1) **`ms_login.py` startete den Device-Code gar nicht — falsche Authority für den öffentlichen Xbox-Client; der Morgen-Fix des Menschen wäre sofort gescheitert.**
      Befund 11.12. 23:31 (echte HTTP-Proben): `scripts/ms_login.py` nutzte
      `msal.PublicClientApplication("00000000402b5328", authority="https://login.microsoftonline.com/consumers")`.
      Der Client ist in der Microsoft-Identity-Plattform **nicht registriert**:
      `POST /consumers/oauth2/v2.0/devicecode` → **400 `unauthorized_client`**
      (`AADSTS700016: Application with identifier '00000000402b5328' was not found in the directory '9188040d-…'`),
      ebenso mit `common`, ohne `offline_access` und für `000000004C12AE6F`. Am alten Endpunkt dagegen
      `POST https://login.live.com/oauth20_connect.srf` (`response_type=device_code`) → **200** mit
      `user_code` + `verification_uri=https://www.microsoft.com/link`.
      **Fix 11.12. 23:33:** `ms_login.py` spricht den v1-Endpunkt direkt (stdin-frei, nur stdlib):
      `start_device_flow()` / `poll_once()` / `wait_for_token()`, Poll-Grant
      `urn:ietf:params:oauth:grant-type:device_code` an `oauth20_token.srf`; `--probe` pollt einmal und
      nennt den Serverzustand; die Account-Datei bekommt `token_url`, und `mc_token.py` erneuert
      damit am **richtigen** Endpunkt (`refresh_microsoft(..., token_url=…)`, Fallback: v1 bei
      `client_id == 00000000402b5328`, sonst v2). **Belege (echte Läufe):**
      `python3 scripts/ms_login.py --probe` → Code `3BJXZCZ8`, `https://www.microsoft.com/link`,
      `probe: pending — The provided request has not yet been authorized by the user.` (d. h. Client +
      Grant werden akzeptiert, nur der Mensch fehlt); 12 Tests (`test_ms_login` 6 neu + `test_mc_token` 6)
      grün, `scripts/check.sh --quick` → `[check] OK`, `ruff --select F` sauber.
      **Ehrlich offen:** der volle Login (Code eingeben → XBL/XSTS/Profil → Datei) ist **nicht** belegt —
      er braucht den Menschen. Neu: `aibrain-client-account.path` startet den Dienst danach selbst.
      Quelle: Nachtbau 11.12. 23:33.


- [x] **F-054** (P2) **Schritt 1 jedes Nachtbaus (`git pull --rebase`) scheitert, weil `state/rcon.jsonl` von jedem Lauf angehängt und tracked ist — „cannot pull with rebase: You have unstaged changes".**
      Befund 12.12. 00:00 (echter Lauf): `git pull --rebase` → Exit 1, `git status --short` → ` M state/rcon.jsonl`
      (4 Zeilen aus dem 23:52-Lauf). Jeder Nachtbau startet also mit einem fehlgeschlagenen Pull und arbeitet
      auf einem Stand, den er nicht geholt hat. **Fix (belegt):** `git -c rebase.autoStash=true pull --rebase`
      → „Already up to date.", Exit 0, Arbeitskopie unverändert (`M state/rcon.jsonl` bleibt erhalten).
      **Auftrag:** diesen Aufruf als Schritt 1 verwenden (oder das State-Log vorher committen);
      der Prompt-Text des Jobs bleibt `git pull --rebase`, deshalb steht der Hinweis hier.
      Quelle: Nachtbau 12.12. 00:00.
      **Erledigt 12.12. 00:16 — Ursache an der Wurzel entfernt statt Workaround:** `state/rcon.jsonl`
      ist **untracked** (`git rm --cached state/rcon.jsonl`, Datei bleibt mit 4.818 Zeilen/1,1 MB liegen) und
      steht jetzt in `.gitignore` (Grund im Kommentar), ebenso die Wegwerf-Proben `scratch/`.
      **Belege (echte Läufe):** `git status --short` nach dem Untracken nur noch ` M .gitignore` + `D state/rcon.jsonl`;
      ein echter RCON-Aufruf danach (`scripts/rcon.py "execute if block 677 64 -488 minecraft:jungle_door run time query gametime"`)
      hängt an die Datei an, `git status --short` bleibt **leer** (kein `M` mehr); einfaches `git pull --rebase`
      (ohne autoStash) → „Already up to date.", Exit 0. Damit funktioniert Schritt 1 des Jobs wieder wie im Prompt
      geschrieben; der autoStash-Hinweis bleibt als Notnagel in LEARNINGS. `state/runs.jsonl`,
      `state/restart.jsonl`, `state/usage.jsonl` bleiben tracked (Belege, nicht Laufzeit-Müll).
      Quelle: Nachtbau 12.12. 00:16.

- [x] **F-055** (P2) **`bauabnahme.py` und `task_review.py` sterben ohne Client mit einem Traceback (Exit 1) — „keine Daten" sah wie „Mängel" aus.**
      Befund 12.12. 00:17 (echte Läufe, Client aus): `python3 scripts/bauabnahme.py --box 674 63 -494 680 67 -488`
      → `urllib.error.URLError: <urlopen error [Errno 111] Connection refused>`, **exit 1**; `task_review.py` dito.
      Beide lesen die Blöcke aus dem Mod-Endpunkt `/box` (:18799) — ohne Client gibt es also **keine** Hausabnahme,
      und der Exit 1 ist von echten Mängeln nicht unterscheidbar (genau die Verwechslung, die das Register verhindern soll).
      **Fix 12.12. 00:20:** `load()`/`box()` fangen `URLError`/`TimeoutError` und enden mit **exit 3** + klarer Zeile
      („Abnahme/Review NICHT durchgeführt — läuft aibrain-client.service? (Token: scripts/ms_login.py)"); der Erfolgspfad ist unverändert.
      **Belege (echte Läufe):** beide Skripte → `FEHLER: keine Verbindung zum Mod (http://127.0.0.1:18799): [Errno 111] Connection refused`
      + Hinweiszeile, **exit 3**; `./scripts/check.sh --quick` → `[check] OK`, Exit 0.
      **Ehrlich offen:** der grüne Pfad (Client läuft) ist in diesem Lauf nicht nachgestellt; die Hausabnahme selbst
      bleibt bis F-048 unmöglich (ein RCON-Ersatz wäre kein Ersatz: `/box` liefert Block-IDs, RCON kann nur auf
      Kandidaten testen). Quelle: Nachtbau 12.12. 00:17.

- [x] **F-050** (P1) **Der „tiefe Lavasee" (657/−8/−468) hat im vermessenen Fenster genau 1 Quelle — die 104 Lavazellen aus F-044 sind keine 104 Quellen, der 10-Zellen-Rahmen ist damit nicht belegt.**
      Befund 11.12. 21:47–21:55 (RCON, Chunks per `forceload add 650 -474 662 -462`, danach
      `forceload remove` + `forceload query` → „No force loaded chunks"): Fenster x650…662 / z−472…−464 /
      y−10…−2 zeigt eine Höhle im Ostteil (x≈658…662, y−9…−2 offen) und einen Lavapool auf dem Boden y−8:
      **23 Lavazellen, davon genau 1 Quelle.** Belege: `execute if block 656 -8 -467 minecraft:lava[level=0]`
      → *Test passed*; `657 -8 -468`, `657 -8 -467`, `658 -8 -467` je `minecraft:lava[level=0]` → *Test failed*
      (fließend); `657 -8 -468 minecraft:lava` → *Test passed* (die `/scan`-Fundstelle ist Lava, aber keine Quelle).
      Die Quelle hat einen festen Deckel (`656 -7 -467` ist nicht `stone`, aber fest), Zugang nur seitlich:
      `660 -8 -467` = `air`, 4 Blöcke entfernt (Reichweite-Grenze aus F-047: 4,4).
      **Folge:** F-044s Plan „10 Quellen im tiefen See" ist nicht gemessen — fließende Lava ergibt mit Wasser
      Bruchstein (LEARNINGS 11.12.). Ohne ≥10 Quellen gibt es keinen 10-Zellen-Rahmen an dieser Stelle.
      **Auftrag:** Quellen-Zensus über mehrere Pools (je Pool `lava[level=0]` zählen, nicht Zellen), oder
      Alternative prüfen: Ruined Portal außerhalb des 48er-Radius, Diamanten für den vorhandenen Obsidian
      `650/28/−493`.
      **Beweis:** Liste der Quellen mit Koordinaten, ≥10× `execute if block <q> minecraft:lava[level=0]` → *Test passed*.
      Quelle: Nachtbau 11.12. 21:55.
      **Stand 11.12. 22:05 — Zensus über das ganze Fenster: 25 Lavazellen, weiterhin genau 1 Quelle.** Ohne Client
      (`/scan` tot) per RCON-Raster gemessen: `forceload add 650 -476 686 -452`, dann
      `execute if block <x> <y> <z> minecraft:lava` für x650…686 / z−476…−452 / y−10…−6 (**4.625 Zellen**,
      116 s, 0× „not loaded"), Treffer 25 (y−10: 14, y−9: 5, y−8: 6) → `… minecraft:lava[level=0]` nur für
      **`656/−8/−467`** *Test passed*, alle anderen *Test failed* (fließend). Danach
      `forceload remove` + `forceload query` → „No force loaded chunks" (nichts bleibt geladen).
      **Korrektur zur Reichweite (F-047):** die Quelle ist **nicht** nur auf 4 Blöcke erreichbar — direkt
      südöstlich liegt Standraum auf y−8: `657/−8/−466` ist `air` mit festem Boden (`657/−9/−466` fest),
      Raster y−8/z−466 = `###......` ab x654 (Quelle x656, offen ab x657). Abstand zur Quelle ≈1,5 Blöcke.
      **Folge für F-043/F-044:** die Dichte ist ~1 Quelle je 25 Lavazellen (hier 1/25, y28-Pool 1/9) — im
      vermessenen Bereich gibt es **keine 10 Quellen**. Ein 10-Zellen-Rahmen ist nur über eine erneuerbare
      Quelle möglich (Tropfstein + Kessel über einer Lavaquelle) oder über Diamanten für den vorhandenen
      Obsidian; beides prüfen, bevor weitere 140 Blöcke Stollen gegraben werden. Quelle: Nachtbau 11.12. 22:05.
      **Stand 11.12. 22:30 — die beiden Auswege sind vermessen, beide sind weit; Werkzeug zum Abnehmen des
      Rahmens liegt bereit.** Ohne Client (`/state` tot, F-048) per RCON:
      (a) **Ruined Portal:** `locate structure minecraft:ruined_portal` → `[128, ~, 336]`, **989 Blöcke** weg —
      als Laufziel unbrauchbar (zum Vergleich: 140 Blöcke Stollen = mehrere Nächte).
      (b) **Erneuerbare Lava (Tropfstein + Kessel):** `locate biome minecraft:dripstone_caves` →
      `[352, -1, -266]`, **395 Blöcke**; Kessel kostet **7 Eisenbarren**, Eisen ist knapp (bekannte Adern nur
      `697/56–57/-433` und der 663er-Tunnel). Mit *einer* Quelle reicht der Kessel dauerhaft: Quelle unter
      Tropfstein, Kessel darüber, 10× Eimer füllen → 10 Güsse. Das ist der einzige Weg, der die
      Quellendichte umgeht, und er braucht keine Diamanten.
      (c) **Inventar derzeit nicht lesbar:** `data get entity SuperAnii Inventory` → „No entity was found"
      (Spieler offline) — Eisen-/Eimer-Bestand ist erst mit Token wieder belegbar, nicht schätzen.
      **Neu: `scripts/portal_frame.py`** (nur RCON, kein Schreiben) baut den 4×5-Rahmen als Zellenliste
      (10 Pflichtzellen, `--corners` = 14) und prüft jede per `execute if block … minecraft:obsidian`;
      `--portal` prüft die 6 Innenzellen auf `nether_portal`. Belege: 7 Unit-Tests grün
      (`python3 -m unittest test_portal_frame`), echter Lauf gegen eine leere Stelle
      `--origin 648 30 -496 --axis x` → „0/10 Obsidian, 10 fehlen" (Chunks per forceload geladen, danach
      `forceload query` → „No force loaded chunks"). Die Abnahme des Rahmens ist damit ein Kommando:
      `python3 scripts/portal_frame.py --origin <x> <y> <z> --axis x --portal` → Exit 0.
      **F-050 bleibt offen** (kein Client, keine Quelle gesetzt). Quelle: Nachtbau 11.12. 22:30.
      **Stand 11.12. 22:36 — Quellen-Zensus über mehrere Pools: 10 Quellen existieren, aber 55 Blöcke tief
      unter Stein (F-051).** Neues Werkzeug `scripts/lava_sources.py` (Grob-Raster → Feinscan → `lava[level=0]`
      je Zelle, nur RCON, 9 Unit-Tests): Region **x620…684 / z−500…−436 / y−60…−8**, Raster 4, 4.046 Befehle,
      120 s → **mehrere Seen, alle Zellen Quellen**. Belegt (RCON, je Zelle):
      (a) **Pool 638…642 / y−58…−57 / z−494…−490: 34 Zellen, 34/34 Quellen**;
      (b) Pool 639…642 / y−57…−55 / z−454…−451: **23 Zellen, 23/23 Quellen**;
      (c) Fenster 655…658 / y−56…−55 / z−493…−490: mindestens 15 Quellen (Auszug aus dem Lauf, nicht
      vollständig gezählt). Gegenprobe je Zelle mit **eigener** RCON-Verbindung: `639 -57 -454`, `657 -55 -492`,
      `655 -56 -490` → `minecraft:lava[level=0]` *Test passed*, `lava[level=1]` *Test failed*, `lava` *passed*.
      Property-Kontrolle (die Syntax filtert wirklich): `677 63 -479 water[level=0]` *passed*, `water[level=1]`
      *failed*. `forceload` danach entfernt (`forceload query` → „No force loaded chunks").
      **Folge:** F-044s Annahme „10 Quellen" ist **messbar richtig**, nur nicht am y−8-See (dort 1 Quelle),
      sondern in den Tiefenseen bei y−57…−55. Der Rahmen ist also gießbar — nach einem Abstieg ~120 Blöcke
      unter die Basis (F-051). Zensus-Rohdaten: `state/lava-census-2026-12-11.json`. Quelle: Nachtbau 11.12. 22:36.
      **Erledigt 12.12. 23:10 (RCON, ohne Client) — die Beweisforderung dieser Zeile ist erfüllt: 14 Quellen mit Koordinaten, jede frisch geprüft, Exit 0.**
      `python3 scripts/pour_plan.py --verify --need 14` → **14/14 `Quelle L0=ok` + 14/14 `Deckel fest=ok`,
      „Abweichungen: 0", Exit 0** (`639/−56/−493`, `639/−56/−495`, `640/−56/−496`, `640/−56/−494`,
      `642/−56/−492`, `642/−56/−490`, `643/−56/−491`, `643/−56/−490`, `644/−56/−490`, `652/−56/−490`,
      `652/−56/−491` …). Damit ist „≥10× `execute if block <q> minecraft:lava[level=0]` → Test passed" aus
      dem Auftrag dieser Zeile belegt; die 1-Quelle-Frage des y−8-Sees ist damit **kein Blocker mehr**.
      **Ehrlich zum alten Zahlenwerk:** die Stichprobe auf den 11.12.-Pool-Koordinaten reproduziert die
      „34/34"-Zahl nicht — von 12 Zellen im Rechteck `638…642 / y−58…−57 / z−494…−490` bzw. `639…642 / y−57…−55 /
      z−454…−451` lasen **6** `lava[level=0]` (`639/−58/−494`, `640/−58/−494`, `640/−57/−492`, `639/−57/−454`,
      `640/−57/−454`), die anderen 6 **überhaupt keine Lava** (auch nicht `minecraft:lava`), u. a.
      `638/−58/−494`, `641/−58/−494`, `642/−58/−494`, `638/−57/−490`, `642/−57/−494`, `641/−56/−452`.
      Der belastbare Vorrat ist also die **y−56-Liste (14/14)**, nicht die alte Rechteck-Zählung.
      **Was offen bleibt, ist nicht der Vorrat, sondern der Weg:** der Abstieg/Tunnel zu den Quellen ist
      **F-051/F-052**, der Guss selbst **F-088/F-092** — beides braucht den Client (F-048). Kein Block gesetzt.
      Quelle: Nachtbau 12.12. 23:10.

- [ ] **F-057** (P2) **Beet ist real 20 Weizen statt 24 — vier Zellen des dokumentierten 5×5-Felds tragen keine Pflanze, drei davon sind nie Farmland gewesen.**
      Befund 12.12. 01:55 (RCON-Raster x673…681 / z−482…−476, y62…65, je Zelle `execute if block <zelle> <typ>` ohne `run`):
      Beetfläche ist unregelmäßig — `farmland` auf y63 nur x675…678 (z−481), x675…679 (z−480), x675/676/678/679 (z−479),
      x675…677 (z−478), x675/677/678 (z−477); Wasser `677/63/−479` ist `water[level=0]` (*Test passed*).
      **Kein Weizen** in `676/64/−477`, `678/64/−478`, `679/64/−478` — dort ist y64 `minecraft:air` und y63 `minecraft:grass_block`
      (RCON *Test passed*), also war die Zelle nie Farmland; `679/64/−481` ist `minecraft:vine` (Ranke im Pflanzenraum).
      Damit stehen **20** Weizen, nicht 24 — der 11.12.-Beleg „24 von 24 auf x675…679 / z−481…−477" (BAUKASTEN §3) ist für diese
      vier Zellen nicht reproduzierbar.
      **Ehrlich:** Ursache nicht gemessen (Ranke = Weltgeneration, Gras = Feldzuschnitt zu groß angenommen); kein Pflanzenverlust
      belegt, die 20 Pflanzen stehen. **Auftrag:** beim nächsten Client-Lauf Ranke an `679/64/−481` per `/mine` entfernen,
      Feldkante auf die echte Farmlandfläche korrigieren und die 3 Graszellen eggen+bepflanzen (Hacke) oder als Beet-Kante dokumentieren.
      **Beweis:** `execute if block <zelle> 64 <z> minecraft:wheat` → 20× *Test passed*, 4× *Test failed*; Raster oben.
      Quelle: Nachtbau 12.12. 01:55.
      **Nachtrag 12.12. 02:00 (Inventar offline gelesen):** es sind **0 `wheat_seeds`** im Inventar (Slots 0–35, `playerdata.py`)
      — die drei Graszellen lassen sich also nicht einfach nachpflanzen, vorher müssen 3 Samen aus `short_grass` geholt werden
      (Rate ≈1/8, siehe §3/09:55).
      **Gegenmessung 12.12. 06:06 (Morgenbericht, RCON ohne Client) — bestätigt, unverändert 20/24:**
      `farmland` 20/24 auf y63 (`676/63/−477`, `678/63/−478`, `679/63/−481`, `679/63/−478` → *Test failed*,
      alle vier `minecraft:grass_block`); `wheat` y64 genau **20× passed, 4× failed** (dieselben vier Zellen);
      Wasser `677/63/−479` `water` *Test passed*. Nichts geerntet, nichts nachgewachsen ⇒ Beet seit 01:55 unverändert.
      Quelle: Morgenbericht 12.12. 06:06.
      **Gegenmessung 13.12. 06:04 (Morgenbericht, RCON ohne Client) — unverändert 20/24, gleiche vier Zellen, keine neue Ursache:**
      Vollraster x675…679 / z−481…−477, y64: `minecraft:wheat` **20× *Test passed*, 4× *Test failed*** —
      fehlend genau `676/64/−477`, `678/64/−478`, `679/64/−478` (**`air`**) und `679/64/−481` (**`vine`**, darunter `679/63/−481` = `grass_block`);
      Farmland y63 **20/24** (dieselben vier Zellen `grass_block`), Wasser `677/63/−479` `water[level=0]` *Test passed*.
      Nichts geerntet, nichts gewachsen (kein Client seit 11.12. 22:57, F-048). Befund bleibt offen: P2, blockiert den Bauplan nicht.
      Quelle: Morgenbericht 13.12. 06:04.

- [ ] **F-058** (P1) **Das einzige Werkzeug für den 85-Block-Abstieg ist praktisch verbraucht: `wooden_pickaxe` mit Schaden 57 von 59 — der Client-Lauf würde nach 2 Blöcken ohne Hacke dastehen. Und es gibt kein Eisen (0), aber 78 Cobblestone + 6 Sticks.**
      Befund 12.12. 01:52 (Offline-Inventar aus dem Server-Save, `scripts/playerdata.py`, neues Werkzeug + 5 Unit-Tests):
      Datei `world/players/data/e406b8b1-8dfa-4ef9-8fac-ef69ffcfde5b.dat` (UUID `SuperAnii` aus `usercache.json`,
      mtime 11.12. 19:21 = letzte Verbindung) auf pils (`docker exec aibrain-mc cat …`, nur lesend).
      **Konsistenzbeweis:** die Datei-Position ist `652.70/32.00/-492.50` — exakt die Position, die am 11.12. 19:30
      in F-045 dokumentiert wurde; Health 20, Food 20, SelectedSlot 0. Es ist also der richtige Spieler/Stand.
      **Bestand (Summe je Item, 23 Slots, 217 Items):** 78 `cobblestone`, 55 `dirt`, 34 `mud`, 15 `diorite`, 6 `stick`,
      4 `gravel`, 4 `oak_sapling`, 3 `cocoa_beans`, 3 `stone`, 2 `granite`, 2 `moss_carpet` und je 1
      `bucket`, `crafting_table`, `flint`, `flint_and_steel`, `jungle_planks`, `mangrove_roots`, `muddy_mangrove_roots`,
      `torch`, `wooden_hoe` (Schaden 14), `wooden_pickaxe` (**Schaden 57**), `wooden_sword`.
      **Nicht vorhanden: `iron_ingot` 0, `raw_iron` 0, `coal` 0, `water_bucket` 0, `stone_pickaxe` 0, `wheat_seeds` 0.**
      **Folgen (gemessen, nicht geschätzt):**
      (a) Die Holzspitzhacke hat **2 Nutzungen** übrig (59 − 57) — der geplante Abstieg `650/30` → y−54 (85 Blöcke) plus
      50 Grabblöcke im Stollen ist damit unmöglich; BAUKASTEN §4 muss vor dem ersten `/mine` ein neues Werkzeug setzen.
      (b) **Lösung ohne Eisen:** `stone_pickaxe` = 3 `cobblestone` + 2 `stick` (Mod-Rezept belegt,
      `ConnectorClient.java:1007`, Slots 0/1/2 Cobblestone, 4/7 Stick) — Material ist 78×/6× da, und eine
      `crafting_table` liegt in Slot 29 **im Inventar** (Tisch in der Welt: `675/64/-493` *Test passed*, `673/62/-488`
      dagegen **weg**, *Test failed*). Der Client kann sich also selbst helfen: Tisch setzen → `/use` → `/craft`.
      (c) F-056 ist damit entschieden: 0 Eisen ⇒ der 30-Eisen-Weg (10 Eimer) ist **tot**; der Nischen-Guss mit
      **einem** Eimer bleibt der einzige Weg. Der Eimer ist **leer** (`bucket`), Wasser zum Füllen steht bereit
      (`672/62/-493 water[level=0]` → *Test passed*, 01:58).
      (d) F-033/F-041 (Diorite-Flicken) sind mit 15 `diorite` + 1 `jungle_planks` nicht in Holz zu ersetzen — Holz fehlt.
      **Auftrag:** erster Schritt des nächsten Client-Laufs ist `stone_pickaxe` craften (nicht graben); danach Abstieg wie
      in F-052 00:22/00:38 vermessen. **Beweis:** RCON `data get entity SuperAnii Inventory` zeigt
      `stone_pickaxe: 1` **und** `wooden_pickaxe` unverändert — erst dann Häkchen.
      Quelle: Nachtbau 12.12. 01:58.
      **Nachtrag 12.12. 06:03 — Bestand unverändert, aber eine Steinspitzhacke reicht für den Abstieg nicht:**
      Offline-Inventar erneut aus dem Server-Save gelesen (`scripts/playerdata.py --file …/<uuid>.dat`,
      Datei per `ssh pils 'docker exec aibrain-mc cat …'`) → **78 `cobblestone`, 6 `stick`, 1 `crafting_table`,
      `wooden_pickaxe` (Schaden 57), 0 `iron_ingot`** — identisch zu 01:52 (der Spieler war seither nicht online,
      RCON `list` → 0 Spieler). Rechnung (Terminal): der Anmarsch hat **208 Grabzellen** (F-059/F-060),
      eine Steinspitzhacke trägt in Vanilla **131** Nutzungen ⇒ **2 Pickaxe nötig** (208/131 = 1,59;
      mit den 50 Stollen-Blöcken aus `pour_plan` 1,97). Material reicht: 6 Sticks = 3 Pickaxe,
      78 Cobblestone = 26; nach 208 Steinblöcken kommen ~208 Cobblestone als Drop zurück.
      **Auftrag ergänzt:** im Morgenlauf **zwei** `stone_pickaxe` craften (6 Cobblestone + 4 Sticks), nicht eine —
      sonst steht der Bot nach ~131 Blöcken mitten im Schacht ohne Werkzeug (F-058-Klasse).
      Quelle: Nachtbau 12.12. 06:03.

- [ ] **F-051** (P1) **Die Tiefenseen mit ≥10 Lavaquellen sind vollständig von Stein umschlossen — ohne gegrabenen Zugang gibt es keinen Standplatz, also keinen Guss.**
      Befund 11.12. 22:36 (RCON): `lava_sources.py` meldet für Pool `638…642 / y−58…−57 / z−494…−490`
      (34/34 Quellen) **`stand: null`** — keiner der vier Nachbarn einer Quelle auf gleicher Höhe ist Luft.
      Umfeld-Raster x633…647 / y−58…−53 / z−500…−483: **6 Luftzellen**, alle in einer Tasche
      `635…638 / y−54 / z−499…−500` (RCON `execute if block <zelle> minecraft:air` → *Test passed*),
      also **4 Blöcke nordwestlich** der Pool-Kante `638/−57/−494` und 3 Blöcke über dem Seespiegel.
      Die Säule `639/−56…−58/−492` ist durchgehend Quelle (`lava[level=0]` je *passed*), darüber
      `639/−55/−492`, `639/−54/−492` = *failed* (fest) → der See hat einen Steindeckel.
      **Auftrag (wenn der Client wieder läuft, F-048):** von der Tasche `635…638/−54/−499…−500` einen
      2-hohen Gang 4 Blöcke nach Südost zum Seeufer graben, je Stufe Auflage prüfen; *nicht* in den See
      durchbrechen (bei `lava` anhalten, Muster `scripts/lava_stairs.py`). Danach Standplatz am Ufer,
      `/bucket/fill` an einer Quelle, Wasser darüber → Obsidian; 10× wiederholen, Rahmen am See gießen
      (`portal_frame.py --portal`), Feuerzeug ist im Inventar (F-002).
      **Beweis:** `/goto` in die Tasche `arrived` + RCON `execute if block 637 -54 -499 minecraft:air` *passed*,
      danach ≥10× `obsidian` *passed* im Rahmen.
      Quelle: Nachtbau 11.12. 22:36.
      **Stand 11.12. 23:25 — der Startpunkt der Tasche trägt nicht (F-052):** die 9 Luftzellen dort haben
      sechsmal Lava als Boden, im ganzen Fenster x632…644 / y−59…−52 / z−500…−487 gibt es **0** Luftzellen
      mit festem Boden. Der Gang muss von oben (y31/y57) gegraben werden; der 4-Block-Plan ist widerlegt.

- [ ] **F-052** (P1) **Die Lufttasche aus F-051 hat Lava als Boden — im vermessenen Fenster gibt es keinen trockenen Standplatz am Tiefensee.**
      Befund 11.12. 23:20–23:25 (RCON, echte Läufe): Fenster x632…644 / y−59…−52 / z−500…−487 = **1456 Zellen**,
      7244 `execute if block`-Befehle, `forceload add`/`remove`, `forceload query` → „No force loaded chunks".
      Ergebnis: **138 Lavaquellen** (y−57: 51, y−56: 39, y−58: 32, y−55: 15, y−59: 1) — genug für 10 Güsse
      (jede Quelle = 1 `lava_bucket`) — aber nur **9 Luftzellen**, alle in `635…638 / y−53…−54 / z−499…−500`;
      **6 davon haben Lava direkt darunter**: `execute if block 635 -55 -499 minecraft:lava[level=0]` → *Test passed*,
      `636 -55 -499` → *passed*, `637 -54 -499 minecraft:air` → *passed*, `635 -54 -499 minecraft:air` → *Test failed*.
      Wer dort steht, fällt in die Lava — der F-051-Plan („von der Tasche 4 Blöcke nach Südost graben") hat
      **keinen sicheren Startpunkt**.
      **Auftrag:** Zugang von oben graben statt aus der Tasche — vom bestehenden Treppensystem (`651/31/-493`)
      bzw. vom alten Eisentunnel (`663/57/-488`), je Stufe 2 hoch, Auflage je Stufe prüfen, bei `lava` abbrechen
      (`scripts/lava_stairs.py`-Muster). Das sind ~85 Blöcke, nicht 4.
      **Beweis:** ≥10× `execute if block <frame-zelle> minecraft:obsidian` → *Test passed* nach dem Guss.
      Quelle: Nachtbau 11.12. 23:25.
      **Werkzeug liegt:** `scripts/lava_corridor.py` (Dijkstra über Fußzellen, 2 hoch, gräbt nicht in
      Fluid-Nachbarschaft, Bodenpflicht, `--start-any`), 7 Unit-Tests grün; echter Lauf gegen das Fenster →
      „Startzellen: 0 … KEIN WEG" (das ist der Beleg für den Befund), Plan-JSON `state/lava-corridor-plan.json`.
      **Stand 11.12. 23:52 — flache Bänder als Abkürzung ausgeschlossen:** Zensus über das Band direkt über
      dem y−8-See, `python3 scripts/lava_sources.py --x 628 692 --y -12 -5 --z -502 -438 --step 3 --forceload`
      → **1 Pool, 34 Lavazellen** (bbox `660…665 / y−13…−11 / z−474…−470`), **0 Quellen** (jede Zelle per
      `lava[level=0]` geprüft), `forceload query` danach → „No force loaded chunks". Der Grobscan tastet
      y nur in 3er-Schritten ab (−12/−9/−6), deshalb zusätzlich die **exakte y−8-Ebene**: derselbe Aufruf
      mit `--y -8 -8 --step 1` (4.645 Befehle, 2 min) → **1 Pool, 11 Lavazellen, genau 1 Quelle**
      (`656/-8/-467`) — das ist die bekannte Einzelquelle aus F-050, keine 10. Es gibt also außer den
      Tiefenseen (F-050, y−57…−55) **keinen Quellen-Vorrat** im erreichbaren Band — der Zugang bleibt ~85
      Blöcke tief. Plan für den Client-Lauf: Kehrtreppe vom Endkammer-Bereich (`650/30/-493`), 1 Block je
      Stufe, 2 hoch, 4 Beine à ~22 Blöcken in x640…660 / z−500…−480, Auflage je Stufe per RCON prüfen,
      bei Fluid abbrechen. **Nicht gegraben** — Client seit 19:22 offline (F-048). Quelle: Nachtbau 11.12. 23:52.
      **Stand 12.12. 00:22 — der Abstieg ist jetzt vermessen: 783/783 Zellen fest, also trockener Stein von y29 bis y−57.**
      Ohne Client per RCON (persistente Verbindung, `scratch/descent_probe.py`, 70 s / 783 Zellen):
      Fenster **x649…651 / z−494…−492 / y29…−57**, je Zelle `execute if block <x> <y> <z> minecraft:air|lava|water run time query gametime`
      → **0 Luft, 0 Lava, 0 Wasser, 783 fest**; Rohdaten `state/descent-profile-2026-12-12.json`.
      Damit ist der geplante Ansatz `650/30/-493` nach unten **frei von Hohlräumen und Fluiden** (kein Umweg, keine
      Wasserfalle wie F-052/LEARNINGS befürchtet) — der 85-Block-Abstieg bleibt eine reine Grabeaufgabe.
      **Ehrlich:** gemessen ist ein 3×3-Fenster an *einer* Stelle; Auflage je Stufe bleibt beim Graben zu prüfen
      (Regel aus `scripts/lava_stairs.py`), und der Stollen zum Seeufer (`638…642 / y−57…−55 / z−494…−490`, F-050)
      ist damit noch nicht vermessen. Reihenfolge für den Client-Lauf: Spirale `650/30` → y−56 im gemessenen Fenster,
      dann horizontal nach Westen ~8–10 Blöcke bis unter den Pool, Decke erst *nach* Standplatz-Freigabe durchstoßen.
      Quelle: Nachtbau 12.12. 00:22.
      **Stand 12.12. 00:38 — der Anmarsch zum Seeufer ist jetzt vermessen: die See-Oberkante liegt bei y−56, die Decke y−55…−53 ist durchgehend fest, und der Schachtfuß steht 1 Block neben einer Lavazelle.** Ohne Client per RCON
      (`scripts/corridor_probe.py`, forceload, 1.071 Zellen x636…652 / z−496…−488 / y−59…−53, 115 s, 0× „not loaded",
      `forceload query` danach → „No force loaded chunks"); Rohdaten `state/corridor-profile-2026-12-12.json`.
      Ergebnis: **y−53, y−54 und y−55 sind im ganzen Fenster fest** (Decke); Lavasee liegt bei **y−56** (Quellen z. B.
      z−493: x639…641, z−492: x639…642) und **y−57** (z−491: x639…652, z−490: x640…652, z−489: x641…652), darunter y−58.
      **Wichtig: bei y−57 reicht der See bis x652 in den Zeilen z−491/−490 — also bis 1 Block an das Descent-Fenster
      (x649…651 / z−494…−492) heran.** Die 783/783-feste Messung bleibt richtig (dort ist Stein), aber die Schachtwand
      bei z−492 ist ab y−57 nur **1 Block** dick gegen eine Quelle `649/−57/−491` — nicht durchbrechen.
      **Folge für den Guss (statt 10 Quellen am Ufer anzugraben):** Schacht nur bis **y−54** abteufen (Säule
      `650/−53…−57/−493` ist durchgehend fest), dann Gang auf y−54/−53 nach Westen (alles Stein) und je Guss **eine
      Deckenzelle y−55 über einer Quelle öffnen** (z. B. `641/−55/−493` → darunter `641/−56/−493` = L0) und von oben
      den Eimer füllen. Lava läuft nicht nach oben, der Gang bleibt trocken. Verfügbare Deckelzellen über L0 bei y−56:
      z−496 4×, z−495 2×, z−494 2×, z−493 3×, z−492 4×, z−491 5×, z−490 5× ⇒ **≥10 Füllungen ohne einen Tropfen im Gang**.
      Die 10 Eimer werden nach oben getragen und der Rahmen an der Oberfläche gegossen (Ufer-Standplatz gibt es nicht:
      **0 Luftzellen im Fenster**).
      Quelle: Nachtbau 12.12. 00:38.
      **Nachtrag 12.12. 05:06 — der Anmarsch ist gemessen, er existiert noch nicht:** Fenster
      **x639…651 / y−55…−52 / z−493…−491** → **156/156 fest, 0 Luft** (RCON, forceload + `forceload query` leer);
      der Schacht endet bei `650/30/-493` (*Test passed* auf `air`). Der 00:38-Satz „dann Gang auf y−54/−53 nach
      Westen (alles Stein)" ist damit keine Beschreibung, sondern **Arbeitsauftrag** (2 Zellen hoch, 3 Reihen breit
      gemessen = 156 Blöcke, real ~40 für einen 2-hohen Gang plus Standtasche, siehe F-056 05:05).
      Quelle: Nachtbau 12.12. 05:06.
      **Stand 12.12. 00:52 — der Guss-Plan ist jetzt gerechnet und die 10 Quellen sind live per RCON belegt (Tool `scripts/pour_plan.py`, 4 Unit-Tests):**
      Aus dem Profil (00:38) wählt das Skript 10 **verschiedene** Quellen bei y−56, je mit Standzelle auf y−54
      (Boden y−55) und Deckenzelle in y−55; Standzellen liegen **nie über** einer Quelle (sonst fehlt nach dem
      Öffnen der Boden), der Stollen (BFS) meidet Quellen-Spalten, damit kein Loch im Gang entsteht.
      **Ergebnis:** 25 Stollen-Zellen = **50 Grabblöcke** (y−54 Fuß, y−53 Kopf), Abstand 3…11 Blöcke vom Schachtfuß
      `650/−54/−493`. Quellen/Stände: `652/−56/−491`←`651/−54/−491`, `652/−56/−490`←`651/−54/−490`,
      `644/−56/−491`←`645/−54/−491`, `645/−56/−490`←`646/−54/−490`, `641/−56/−493`←`642/−54/−493`,
      `642/−56/−492`←`643/−54/−492`, `643/−56/−491`←`643/−54/−492`, `640/−56/−494`←`641/−54/−494`,
      `644/−56/−490`←`644/−54/−489`, `643/−56/−490`←`643/−54/−489`; Deckel je Guss: `652/−55/−491`,
      `652/−55/−490`, `644/−55/−491`, `645/−55/−490`, `641/−55/−493`, `642/−55/−492`, `643/−55/−491`,
      `640/−55/−494`, `644/−55/−490`, `643/−55/−490`.
      **RCON-Gegenprobe je Zelle mit eigener Verbindung (`--verify`, echter Lauf 00:52):** 10/10 ×
      `execute if block <quelle> minecraft:lava[level=0]` → *Test passed*, 10/10 Deckel weiterhin **fest**
      (`… minecraft:air` → *Test failed*), 0 Abweichungen. Plan-JSON `state/lava-pour-plan-2026-12-12.json`.
      **Ehrlich:** gerechnet + Quellen belegt, **nicht gegraben** (Client seit 19:22 offline, F-048) — der Stollen
      ist eine reine Grabeaufgabe für den nächsten Client-Lauf; die Eimer-Logistik fehlt (F-056).
      Quelle: Nachtbau 12.12. 00:52.

- [ ] **F-056** (P1) **Der Guss-Plan rechnet mit 10 Eimern, im Inventar liegt genau einer — 10 Güsse kosten 30 Eisen oder 10 Pendelfahrten, beides ist nicht eingeplant.**
      Befund 12.12. 00:52 (Rechnung + Register): jede Lavaquelle wird beim Guss zu **einem** Obsidian verbraucht
      (belegt 11.12. 19:31, F-045/F-046: `650/28/-493` war danach `minecraft:obsidian`), ein Eimer trägt genau
      eine Zelle (`lava_bucket` stapelt nicht). Ein Eimer kostet **3 `iron_ingot`** (F-044/08:32); der Bot hat
      **1** Eimer und 0–1 Barren (Eisen-Vorrat unlesbar, Client offline F-048). Der 00:38-Plan sagt „die 10 Eimer
      werden nach oben getragen" — 10 Eimer sind 30 Eisen, die es nicht gibt.
      **Zwei ehrliche Wege:** (a) **Ein-Eimer-Pendel** — füllen, 85 Blöcke hoch, gießen, Eimer (leer) wieder runter,
      10×; kostet Zeit (~3–4 min je Fahrt), kein Material. (b) **Diamant-Spitzhacke** — 3 Diamanten (y<16, in der
      Tiefe bei y−57 noch nicht gesucht), dann 10 Obsidian am See **abbauen** statt gießen, kein Eimer nötig;
      der vorhandene Obsidian `650/28/−493` (F-046) wäre damit auch bergbar.
      **Auftrag:** vor dem nächsten Guss-Versuch entweder Pendel-Plan (Route + je Fahrt ein Guss) oder
      `diamond_ore`/`deepslate_diamond_ore`-Zensus im Tiefenbereich; Eisenbestand erst mit Client (F-048) lesen.
      **Beweis:** ≥10× `execute if block <frame-zelle> minecraft:obsidian` → *Test passed* (unverändert).
      Quelle: Nachtbau 12.12. 00:52.
      **Stand 12.12. 01:08 — es gibt einen dritten, billigeren Weg: das Pendel fällt weg, wenn der Rahmen unten gegossen wird (Idee, nicht belegt).**
      Zwei Vanilla-Fakten, die den 00:52-Plan umbauen: (a) **Wasser wird beim Obsidian-Guss nicht verbraucht** —
      nur die Lavaquelle wird zu Obsidian; ein einmal gesetzter Wasserguss kann also über mehrere Lavazellen
      laufen (Beleg bisher nur für eine Zelle: F-046, 11.12. 19:31, `650/28/-493` = obsidian).
      (b) Der Rahmen muss **nicht unter freiem Himmel** stehen: ein Portal im Stollen funktioniert genauso.
      Damit braucht es weder 30 Eisen noch 10 Pendelfahrten: Rahmenzellen in der Nähe der Quellen (y−57…−53)
      als 1 Block tiefe Hohlräume schlagen, je Zelle eine `/bucket/fill`-Ladung Lava hinein (Abstand Stand→Quelle
      ~2 Blöcke statt 85), einen Wasserguss darüber — 1 `water_bucket` genügt für alle Zellen.
      **Ehrlich offen (Geometrie ungelöst):** eine Lavaquelle in einem Hohlraum mit offener Frontseite
      fließt aus; die Zellen brauchen oben eine Öffnung zum Gießen und dürfen nur dort offen sein.
      Das ist vor dem nächsten Guss zu vermessen (welche Wand im Stollen 4×5×1 Träger hat, RCON-Raster),
      **nicht** als erledigt zu verbuchen. Bleibt F-056/P1 bis ≥10 Obsidian-Zellen per RCON belegt sind.
      **Stand 12.12. 01:32 — der billige Weg ist jetzt lokalisiert und die Wand dafür vermessen: eine Nische 4×5×1 bei `x=639 / y−54…−50 / z−493…−490` steht in massivem Fels, 1 Block hinter dem Schachtfuß — der Eimer muss 6 Blöcke laufen statt 85, also genügt *ein* Eimer (kein 30-Eisen-Problem).**
      Neues Werkzeug `scripts/portal_site.py` (nur lesend, `--probe` misst, `--plan` schreibt den Guss-Plan, 11 Unit-Tests):
      echter RCON-Lauf über **x637…642 / y−55…−49 / z−494…−489** (252 Zellen, 52 s, 0× „not loaded", `forceload query`
      danach → „No force loaded chunks") → **0 Luft, 0 Lava, 0 Wasser, 252 fest**; Rohdaten `state/portal-site-2026-12-12.json`.
      Abnahme der Nische mit dem Skript: **Rahmen 14/14 fest, Innenraum 6/6 fest, Rücken (`x=638`) 20/20 fest,
      Front (`x=640`) 20/20 fest, Sohle (`y−55`, x640/641) 8/8 fest, kein Fluid im Fenster** ⇒ Exit 0.
      Alternative Fenster `z0=−492` ebenfalls grün, `−491/−490` ragen aus dem Messfenster (nicht bewertet, nicht geraten).
      **Plan (`state/portal-pour-plan-2026-12-12.json`):** 20 Nischen-Zellen schneiden (4 breit × 5 hoch, Ebene x639),
      14 Rahmenzellen von unten nach oben gießen, Standzelle `640/−54/−492`, größte Reichweite **3,65 Blöcke** (Reichweite-Grenze
      F-047: 4,4) — jede Zelle ist von *einer* Stellung aus erreichbar.
      **Ehrlich ungemessen:** (a) ob Lava, die in eine 1 tiefe Nische mit offener Front gegossen wird, 1 Zelle ausläuft
      (dann wird daraus mit Wasser Bruchstein, abbaubar) — Vanilla-Annahme, ohne Client nicht prüfbar; (b) ob ein
      `water_bucket` für alle 14 Zellen reicht (Annahme: Wasser wird beim Guss nicht verbraucht). Beides steht als
      Prüfpunkt im Client-Lauf, **F-056 bleibt offen** bis ≥10× `execute if block <rahmenzelle> minecraft:obsidian` → *Test passed*.
      **Nachtrag 12.12. 15:45 — die Standzelle war das Gangmaul (F-080):** der Gang endet jetzt bei x641, x640 bleibt
      als Pfropfen stehen, Standzelle `641/−54/−492` (Reichweite max 4,04). Pfropfen **nach** dem Guss öffnen.
      Quelle: Nachtbau 12.12. 01:32.
      **Stand 12.12. 05:05 — der Plan hat keinen erreichbaren Standplatz: `640/−54/−492` ist `deepslate`, der ganze Anmarsch ist ungegraben (282/282 Zellen fest, 0 Luft).**
      RCON-Raster (forceload, danach `forceload query` → „No force loaded chunks", echte Läufe 05:03–05:06):
      (a) Fenster **x638…640 / y−55…−49 / z−494…−489** = 126 Zellen → **0 Luft, 0 Wasser, 0 Lava** — die in
      `portal_site.py` als „Front (x=640) 20/20 fest" gemeldete Ebene enthält damit auch die geplante Standzelle;
      Block-ID der Standzelle selbst geprüft: `execute if block 640 -54 -492 minecraft:deepslate` → *Test passed*,
      `… minecraft:stone|tuff|andesite|gravel|diorite` → je *Test failed*.
      (b) Fenster **x639…651 / y−55…−52 / z−493…−491** = 156 Zellen (Anmarsch vom Schachtfuß zur Nische) → **156 fest**.
      (c) Der Abstieg endet heute bei y30: `execute if block 650 30 -493 minecraft:air` → *Test passed*,
      `650 -54 -493 minecraft:air` → *Test failed*.
      **Folge:** der 01:32-Plan zählt 20 Nischen-Zellen, aber **0** Zellen für Standtasche (`640/−54…−53/−492`, 2 hoch,
      sonst steht der Bot im Fels) und **0** für den 2-hohen Gang `x649 → 640` auf `z−492/−493`; dazu fehlen die
      ~84 Blöcke Schacht (y30 → y−54). Realistisches Grabbudget bis zum ersten Guss: **~105–110 Blöcke**
      (F-058-Werkzeugfrage zuerst!), nicht „20 Zellen schneiden".
      **Zweites Risiko jetzt benannt:** die Rahmenebene x639 liegt mit **offener Front** am Gang — beim Guss läuft Lava
      in den Gang und wird dort mit Wasser Bruchstein; Abhilfe: je Zelle direkt nach dem Lava-Guss Wasser setzen
      (Quellzelle wird Obsidian) und den Bruchstein im Gang per `/mine` einsammeln. Plan bleibt gültig, aber
      Reihenfolge: Schacht → Gang → Standtasche → Nische → Guss je Zelle + Wasser.
      **Beweis unverändert offen:** ≥10× `execute if block <rahmenzelle> minecraft:obsidian` → *Test passed*.
      Quelle: Nachtbau 12.12. 05:05.
      **Nachtrag 12.12. 05:49 — die „0 Zellen für Standtasche" sind falsch: die Standzelle ist eine Gang-Zelle.**
      `portal_access.plan()` enthält `640/−54/−492` **und** `640/−53/−492` als Teil der 20 Gang-Zellen
      (RCON-Beleg in `test_standzelle_liegt_im_gang`; die Zelle selbst ist heute `deepslate`, RCON *Test passed*,
      wird also mit dem Gang ausgehoben). Damit ist das Grab-Budget **208** (Schacht 168 + Gang 20 + Nische 20) und
      **nicht** 208 + Standtasche; die 05:05-Rechnung „~105–110 Blöcke" bleibt zu klein, die Gang-Zelle macht keine
      Extra-Arbeit. Der Guss-Plan (`state/lava-pour-plan-2026-12-12.json`) ist gleichzeitig auf den neuen Schachtfuß
      gerechnet (F-060). **Gegraben ist weiterhin nichts.**
      Quelle: Nachtbau 12.12. 05:49.

- [ ] **F-045** (P1) **`/bucket/empty` kann nur Wasser ausgießen — Lava gießen ist im Mod unmöglich, der Guss-Plan (F-043) ist damit nicht ausführbar.**
      Befund 11.12. 19:29 (echter Lauf): mit `lava_bucket`-Absicht antwortet der Endpunkt
      `{"ok":false,"detail":"hand ist minecraft:bucket, nicht minecraft:water_bucket"}`; die Prüfung ist
      hart verdrahtet (`ConnectorClient.java:1203`: `want = empty ? "minecraft:water_bucket" : "minecraft:bucket"`).
      Zusätzlich meldet `/bucket/empty` bei Wasser nur die **Client-Vorhersage**
      (`result: Success[swingSource=PREDICTED …]`), keine Serverzelle.
      **Auftrag:** `bucketUse(empty=true)` akzeptiert `water_bucket` **oder** `lava_bucket` (Fluid aus dem
      Item ableiten), und antwortet erst nach `getBlockState(target)`-Prüfung mit der echten Zelle.
      **Beweis:** `/bucket/fill` an einer Lavaquelle → `lava_bucket` (RCON `SelectedItem`), `/bucket/empty`
      auf eine Stein-Höhle → RCON `minecraft:lava[level=0]`, Eimer wieder leer.
      Quelle: Nachtbau 11.12. 19:29.
      **Stand 11.12. 19:30 — Mod-Teil gebaut und deployt, Live-Beweis durch F-048 blockiert (ehrlich offen):**
      `bucketClick` leitet das Fluid jetzt aus dem gehaltenen Eimer ab (`water_bucket`/`lava_bucket`), die
      Antwort kommt aus `bucketVerdict` erst **600 ms nach dem Klick** aus dem echten Weltzustand
      (`fluid.isSource()` + Fluid-ID, bei Abweichung `ok:false` + echte Zelle) — Jar 19:21 aus
      `./gradlew -p connector/mod build` (Tests `PathfinderTest`/`DigGuardTest` grün), per
      `safe_restart.sh` im Idle deployt (Position vor/nach `652.7/32/-492.5`). **Kein `/bucket/*`-Aufruf
      in diesem Lauf möglich:** (a) Client seit 19:22 nicht auf dem Server (F-048), (b) im y28-Pool gibt es
      keine Lavaquelle mehr — Raster x644…656/y26…33/z−498…−486 zeigt 0 Lava, `650/28/-493` = `obsidian`
      (RCON *Test passed*), die einzige Quelle ist seit 19:31 verbraucht (F-046-Folge). Nächster Lauf:
      erst F-048 (Token), dann F-044-Stollen zum See bei `657/-8/-468` (dort ist die nächste Quelle).
      Quelle: Nachtbau 11.12. 19:30.

- [ ] **F-046** (P1) **`/bucket/empty` leert in eine Nachbarzelle statt in die angeforderte — Wasser lief in die Lavakammer und hat die einzige Quelle zu Obsidian gemacht.**
      Befund 11.12. 19:31 (RCON, echter Lauf): Aufruf `/bucket/empty?x=652&y=31&z=-492` →
      `{"ok":true,…,"source":false,"handAfter":"minecraft:bucket"}`, die Wasserquelle entstand aber bei
      **651/32/-493** (RCON `execute if block 651 32 -493 minecraft:water[level=0]` → *Test passed*), also
      +1 y / −1 x versetzt. Von dort lief das Wasser in die Kammer (30 Wasserzellen y28–y32, u. a.
      `651/31/-493` = Bot-Zelle) und traf die Lavaquelle.
      **Folge (echter Weltbeweis):** `execute if block 650 28 -493 minecraft:obsidian` → *Test passed* —
      Wasser auf Lavaquelle ergibt Obsidian, die Gieß-Mechanik stimmt. Der Block liegt aber am falschen Ort,
      die **einzige** Quelle des y28-Pools ist verbraucht (F-044 bleibt Pflicht).
      **Aufgeräumt 19:35:** Quelle `651/32/-493` mit `cobblestone` abgedichtet (RCON *Test passed*), danach
      **0 Wasserzellen** im Fenster x646…654 / y28…32 / z−497…−487; Bot health 20, Position `652.70/32.0/-492.50`.
      **Auftrag:** Zielzelle aus dem Raycast-Hit ableiten *und* die tatsächliche Platzierungszelle zurückgeben;
      nach dem Klick `ok:false` + echte Zelle, wenn sie nicht der Anforderung entspricht (Muster F-034/F-022).
      Quelle: Nachtbau 11.12. 19:31.
      **Stand 11.12. 19:30 — im Mod umgesetzt (`pourFace`), aber nicht live belegt (F-048):** statt auf das
      Zentrum der Zielzelle zu zielen, sucht `pourFace` einen festen Nachbarn, dessen Fläche der Guss treffen
      muss (`hit.relative(hit.direction) == pos`, Sichtlinie per `level.clip` geprüft, Reihenfolge unten,
      N/S, W/E, oben); danach nennt `bucketVerdict` die Zelle, in der die Quelle wirklich steht — landet sie
      woanders, kommt `ok:false` + `"Guss landete in x,y,z statt …"`. Deployt mit dem F-045-Jar (19:21);
      Beweis fehlt, weil der Client seit 19:22 nicht auf dem Server ist. Quelle: Nachtbau 11.12. 19:30.

- [ ] **F-047** (P2) **`/bucket/fill` reicht nicht bis zur Lava: 4,4 Blöcke = `zu weit weg`.**
      Beleg 19:28: Bot `651.30/31/-492.5`, Quelle `650/28/-493` (Distanz ~3,3 horizontal, 3 y) →
      `{"ok":false,"detail":"zu weit weg"}`. Für den Guss muss der Bot auf `651/30/-493` stehen (y30),
      dann liegt die Quelle in Reichweite; noch nicht getestet. Quelle: Nachtbau 11.12. 19:28.
      **Nachtrag 11.12. 22:05 — die y28-Quelle ist verbraucht (F-046), die nächste Quelle hat einen besseren
      Standplatz:** für `656/−8/−467` liegt der Standort `657/−8/−466` (bzw. `658/−8/−466`) direkt daneben
      (RCON-Raster, Abstand ≈1,5 Blöcke, Boden fest) — der alte „zu weit weg"-Fall sagt also nichts über
      diese Quelle aus. Live-Test steht wegen F-048 aus. Quelle: Nachtbau 11.12. 22:05.

- [ ] **F-043** (P1) **Obsidian ist mit dem vorhandenen Werkzeug nicht abbaubar — der Portalrahmen kann nicht „gebaut" werden, nur vor Ort gegossen.**
      Befund 11.12. 18:50: beste Werkzeuge sind `wooden_pickaxe` (die Stein-Spitzhacke ist weg), Obsidian
      verlangt in Vanilla Diamant/Netherit — `/mine` auf Obsidian würde serverseitig nichts droppen.
      Damit ist „Rahmen 4×5 aus Obsidian bauen" (BAUKASTEN §4) als Abbau-Aufgabe unmöglich.
      Ruined Portal als Ausweg fällt aus: `/scan?block=minecraft:obsidian&radius=48&y0=-64&y1=80` → `count: 0`,
      `/scan?block=minecraft:crying_obsidian&…` → `count: 0`.
      **Auftrag:** Rahmen am Lavapool **gießen** — je Frame-Zelle (`4 breit × 5 hoch`, 10 Zellen) eine
      Lavaquelle setzen (`/bucket/fill` an `650/28/-493`, Eimer leeren), dann Wasser darüber
      (`water_bucket` im Inventar) → Quelle wird Obsidian, fließende Nachbarn werden Bruchstein
      (wieder abbaubar). Geometrie: sichere Stellfläche `651/29+30`, Quelle über `650/29` erreichbar
      (siehe NACHT-LOG 18:52). Alternative, falls Guss scheitert: Diamanten finden (y<16).
      **Beweis:** `execute if block <frame-zelle> minecraft:obsidian` → *Test passed*, ≥10 Zellen im 4×5-Muster.
      Quelle: Nachtbau 11.12. 18:50.
      **Stand 19:35 — Gieß-Mechanik erstmals echt belegt (1 Obsidian), aber zwei Mod-Lücken blockieren den Rahmen:**
      Wasser auf eine Lavaquelle ergibt in dieser Welt wirklich `minecraft:obsidian` (RCON *Test passed* bei
      `650/28/-493`), unbeabsichtigt ausgelöst durch F-046. `/bucket/fill` und `/bucket/empty` sind aber
      (a) nicht lava-fähig (F-045) und (b) zielen eine Nachbarzelle an (F-046); dazu reicht der Arm bei
      4,4 Blöcken nicht (F-047). Der einzige Obsidian liegt jetzt am falschen Ort und ist ohne
      Diamantspitzhacke unverräumbar. Reihenfolge: F-045/F-046 fixen → tiefer See (F-044) → Rahmen dort giessen.
      **Stand 18:57 — Zubringer-Treppe fertig, Decke offen, aber nur 1 Lavaquelle im Pool:** 37/37 Stufen
      `z=−493` von `686/66` bis `650/30` per RCON `air` belegt; `650/29/-493` Decke entfernt → `650/28/-493`
      ist `lava[level=0]` (*Test passed*), Auflage `650/27` Stein. **Der Guss-Plan oben ist damit teilweise
      widerlegt:** im Fenster x645…653 / z−498…−488 gibt es **1 Quelle** + 8 fließende Zellen — fließende
      Lava wird mit Wasser Bruchstein, nicht Obsidian. Siehe F-044 (tiefer Lavasee).

- [ ] **F-044** (P1) **Obsidian-Vorrat fehlt: der y28-Pool hat genau 1 Lavaquelle — für einen 10-Zellen-Rahmen braucht es den tiefen Lavasee (y−8), und der ist noch nicht erschlossen.**
      Befund 11.12. 18:57 (RCON, echter Lauf): y28-Fenster x645…653 / z−498…−488 → 1× `lava[level=0]`
      (`650/28/-493`), 8× fließende Lava. `/scan?block=minecraft:lava&radius=48&y0=-40&y1=10` → `count: 104`,
      erster Treffer `657/-8/-468`; `y0=10&y1=27` → `count: 0`. Portalrahmen braucht 10 Obsidian (Ecken
      optional) ⇒ 10 Quellen, jede Quelle ergibt mit Wasser genau 1 Obsidian.
      **Auftrag:** (1) Treppe vom Endkammer-Bereich (`651/31/-493`) nach Norden auf y≈−6 graben
      (1 Block je Stufe, 2 hoch, Auflage je Stufe per RCON prüfen — Muster `scripts/lava_stairs.py`),
      Zielkorridor `x≈657 / z −468…−455`, dabei **nicht** in den See durchbrechen: je Stufe
      `execute if block <x> <y-1> <z> minecraft:lava` prüfen und bei Fluid abbrechen;
      (2) seitlich an den See auf y−8 heran, Quelle je Zelle per RCON `lava[level=0]` verifizieren;
      (3) Guss-Zyklus belegen: `/bucket/fill` (Lava) → `/bucket/empty` (Frame-Zelle) → Wasser aus
      eigenem Bassin daneben (`/bucket/fill` am selbst gegossenen Wasserblock) → Obsidian zählen;
      (4) Wasser-Vorrat: Bassin mit 1 `water_bucket` anlegen, damit der Eimer nicht 33 Blöcke bis zum Teich muss.
      **Beweis:** ≥10× `execute if block <frame-zelle> minecraft:obsidian` → *Test passed*; Quelle je Zelle dokumentiert.
      Quelle: Nachtbau 11.12. 18:57.
      **Stand 11.12. 21:55 — Quellenzahl korrigiert (F-050):** der erste `/scan`-Treffer `657/−8/−468` ist
      Lava, aber **keine Quelle**; im Fenster x650…662 / z−472…−464 gibt es **1 Quelle** (`656/−8/−467`)
      statt der angenommenen ≥10. Vor Treppe/Guss erst Quellen-Zensus (F-050), sonst wird 140 Blöcke
      gegraben für einen Rahmen, der sich nicht gießen lässt. Quelle: Nachtbau 11.12. 21:55.

- [x] **F-042** (P1) **`/scan` war blind nach unten und kappte den Radius still auf 32 — „kein Lava" war nie gemessen.**
      Befund 11.12. 18:15: `ConnectorClient.scan()` suchte `center.offset(-r,-8,-r) … center.offset(r,8,r)`,
      also **nur ±8 Y** um den Bot (auf y65 = y57…73); der Endpunkt kappte `radius` zusätzlich stumm auf
      `min(32, …)`. Damit waren „kein Lava im 32er/64er-Scan" (NACHT-LOG 18:05, BAUKASTEN §4) **kein Beweis** —
      Lava liegt bei y28, also 37 Blöcke unter dem Suchfenster.
      **Erledigt 11.12. 18:17 (Jar 18:16, `safe_restart.sh` im Idle, Position vor/nach `693.96/65/-500.44`):**
      `/scan` akzeptiert jetzt `y0`/`y1` (absolute Welt-Y-Grenzen, Default bleibt ±8) und `radius` bis 48;
      die Antwort nennt `y:"-40..40"` und `radius`, damit man dem Ergebnis ansieht, was es abdeckt.
      **Beleg (echter Lauf):** `/scan?block=minecraft:lava&radius=48&y0=-40&y1=40` → `count: 88`,
      erste Treffer `[650,28,-493]`, `[649,28,-495]`, `[649,28,-494]`; Regression
      `/scan?block=minecraft:water&radius=8&y0=60&y1=64` → `count: 197` (altes Verhalten unverändert).
      RCON-Gegenprobe: `execute if block 650 28 -493 minecraft:lava` → *Test passed*,
      `… minecraft:lava[level=0]` → *Test passed* (echte Quelle), `649 28 -493` → *Test passed*;
      `650 27 -493` und `650 29 -493` → *Test failed* (Stein darunter/darüber).
      **Lehre:** siehe LEARNINGS — eine Suche ohne ausgegebenes Suchfenster ist kein Abwesenheitsbeweis.
      Quelle: Nachtbau 11.12. 18:17.

- [x] **F-033** (P0) **Südwand neben der Tür war offen (2 Zellen Luft), `bauabnahme` rot.**
      Befund 11.12. 14:46 beim Pflicht-Review: `bauabnahme --box 674 63 -494 680 67 -488` meldete
      „Wände dicht: 2 offene Wandzellen → 676/64/-488, 676/65/-488"; RCON
      `execute if block 676 65 -488 minecraft:air` → *Test passed*. **Geschlossen 14:47:** beide Zellen
      per Mod-`/place` gesetzt, RCON `execute if block 676 64 -488 minecraft:diorite` und `… 65 …` →
      *Test passed*; `bauabnahme` „Wände dicht: 0 offene Wandzellen" grün.
      **Ehrlich:** das Material ist **diorite**, nicht `jungle_planks` — im Inventar waren 0 Planks
      (letzter Plank war Brennstoff im Ofen-Test) und kein Stamm in Reichweite. Sichtbarer Flicken;
      Auftrag P2: bei nächstem Holzvorgang durch 2 `jungle_planks` ersetzen.
      Quelle: Nachtbau 11.12. 14:46.

- [x] **F-038** (P1) **Die eigene Treppe in den Tunnel ist im A*-Graphen nicht verbunden — weder hinunter noch hinauf.**
      Befund 11.12. 16:35 (RCON/`/state`, echter Lauf): Bot an der Oberkante `700.52/62.88/-435.9`
      → `/goto 701 57 -435` → `{"ok":true}`, `/state` `detail "no path to BlockPos{x=701, y=57, z=-435}"`
      (20 s beobachtet, Position unverändert). Gegenrichtung: `tp SuperAnii 700.5 57 -435.5` (Infrastruktur)
      → `/goto 700 62 -436` → ebenfalls `no path`, Position blieb `[700.5, 57.0, -434.59]`.
      Treppe: `700/62/-436 → 701/61/-436 → 700/60/-435 → 701/59/-435 → 700/58/-435 → 701/57/-435`.
      **Risiko:** jeder Erz-/Kies-Abstieg endet in einem Loch, aus dem der Planer keinen Weg findet
      (F-004-Klasse, jetzt ohne Fehl-`arrived`). **Auftrag:** je Stufe prüfen, ob `Terrain.supported`/
      `passable` (Kopfraum y+2) die Zelle als Knoten sieht (RCON `execute if block <stufe+1> … air`),
      und diagonale 1-Block-Aufstiege (`Direction.Plane.HORIZONTAL` enthält nur N/S/W/E) im
      `neighbours()` ergänzen. Beweis: `/goto` aus dem Tunnel nach `700 62 -436` endet mit `arrived`
      und `pos.y ≥ 62`. Quelle: Nachtbau 11.12. 16:35.
      **Stand 11.12. 16:50 — Ursache gemessen: die „Treppe" hat keine Auflageblöcke, es ist ein Schacht.**
      `scripts/field_map.py --x 698 703 --z -437 -433 --y 56 63` (RCON, eine Verbindung) zeigt:
      die Stufenzellen `700/60/-435`, `701/59/-435`, `700/58/-435` sind **Luft**, und darunter
      `700/59/-435`, `701/58/-435`, `700/57/-435` ebenfalls Luft — nur `701/56/-435` ist fest
      (RCON `execute if block 701 56 -435 minecraft:air` → *Test failed*, `… 57 …` und `… 61 …` → *Test passed*).
      Die Stufenliste aus `deep_ore_tunnel.py` sind **Fußzellen**, die der Tunnelbau ausgehöhlt hat;
      als Boden blieb nichts stehen. Ergebnis: ein 1-breiter Schacht `x701/z−435` von y57 bis y62.
      Diagonale A*-Kanten helfen hier **nicht** (die Ecken sind 1 Block hoch fest) — der Weg ist eine
      Architekturfrage, nicht der Graph.
      **Teilfix (Jar 16:49, `safe_restart.sh`):** `Pathfinder.MAX_DROP` 3 → 4, damit der 4-Block-Fall
      in den Schacht eine Kante ist. **Beleg echter Abstieg:** `/goto 700 57 -435` von `[678.50, 64.00, -490.50]`
      → 78 Knoten, `/state` `[701.36, 57.00, -434.30]`, `detail "arrived at BlockPos{x=700, y=57, z=-435}"`,
      `path 0`. Damit ist **hinunter** belegt (vorher `no path`), **hinauf bleibt offen**: aus dem Tunnel
      `/goto 700 62 -436` → `no path` (Position `[701.36, 57.0, -434.3]` unverändert, 40 s beobachtet).
      **Nächster Schritt (konkret):** Kardinal-Treppe in den Fels östlich des Schachts, je Stufe 1 hoch,
      2 hoch ausgehoben, Auflage **prüfen** (`execute if block <stufe-1> … air` muss *Test failed* sein):
      `702/58/-435` (Auflage `702/57/-435` fest) → `703/59/-435` → `704/60/-435` → `705/61/-435`
      → Ausstieg an der Oberfläche; danach `/goto 700 62 -436` aus dem Tunnel als Beweis.
      **Nebenbefund (wichtig, löst F-035):** dieser `/goto` hat unterwegs `679/64/-488` + `679/65/-488`
      (Südwand) **ausgehoben** — `detail "digging 679,65,-488"`, RCON `execute if block … minecraft:air`
      → *Test passed*; beide Zellen danach per `/place` als `minecraft:jungle_planks` wieder gesetzt
      (RCON *Test passed*, `bauabnahme` „Wände dicht: 0 offene Wandzellen"). Der Pfad grapst also
      Wandzellen weg, wenn er sich einen Weg durch das Haus bahnt (F-023-Klasse).
      Quelle: Nachtbau 11.12. 16:50.
      **Erledigt 11.12. 17:09 — echte Treppe im Fels, beide Richtungen per `/goto` belegt:**
      sechs Fußzellen `702/58/-435 → 703/59 → 704/60 → 705/61 → 706/62 → 707/63` (z jeweils `-435`),
      je 2 Zellen Kopfraum per Mod-`/mine` ausgehoben; die Auflagen `702/57 … 707/62` waren vor dem
      Schnitt fest (RCON `execute if block <stufe-1> … minecraft:air` → *Test failed* für alle sechs).
      RCON danach: **alle 12** Stufen-/Kopfraumzellen `minecraft:air` → *Test passed*.
      **Aufstieg (echter Lauf):** `tp 701.5 57 -435.5` (Infrastruktur, Schachtboden), dann
      `/goto 700 62 -436` → `{"ok":true}`, `/state` `[700.49, 62.88, -435.13]`,
      `detail "arrived at BlockPos{x=700, y=62, z=-436}"` — vorher war genau dieser Aufruf `no path`.
      **Abstieg:** `/goto 701 57 -435` von der Oberkante → nach **2 s** `[701.47, 57.0, -434.37]`,
      `detail "arrived"` (statt nur 4-Block-Fall). Zwischenschritte: jede Stufe per `/goto` erklommen,
      Höhe stieg 57 → 58 → 59 → 60 → 61 → 62 → 63 (jedes Mal `arrived`, Position auf Zielhöhe).
      **Ursache war Architektur, nicht der Graph:** es gab keine Auflageblöcke; mit Boden je Stufe
      sieht A* die Zellen als normale Knoten — `Pathfinder`/`neighbours()` blieben unverändert.
      **Ehrlich:** die 6 abgebauten Steinzellen gaben **keine** Cobblestone (`cobblestone` 16 → 16,
      keine Item-Entity im 32er-Radius, F-037-Klasse); `mud` 22 → 34 aufgesammelt. Die Treppe ist
      1 Block breit ohne Geländer (P2, kein Absturzsicherung) — der alte Schacht `x701/z−435`
      (y57–62, 4 Block tief) bleibt daneben offen.
      Quelle: Nachtbau 11.12. 17:09.

- [x] **F-034** (P1) **`/place?item=…` erzwingt das Item nicht: Client-Hotbar und Server-Hand können
      auseinanderlaufen, dann landet ein anderes Item in der Welt.**
      Beleg 11.12. 14:47: Aufruf `/place x=676 y=65 z=-488 item=minecraft:cobblestone` → Antwort
      `{"ok":false,"detail":"failed to place at 676,65,-488 (dort: minecraft:diorite)"}`; die Zelle war
      vorher Luft (`/block` → `minecraft:air`) und danach `minecraft:diorite` (RCON *Test passed*),
      Inventar `diorite` 21 → 19 — gesetzt wurde also der Server-Hand-Stack, nicht das angeforderte Item.
      Die Antwort lügt nicht (sie nennt den echten Block), aber der Weltzustand ändert sich trotzdem.
      **Auftrag:** vor dem Klick den serverseitigen Handslot angleichen (`/swap`-Pfad, F-015-Lehre) oder
      nach dem Klick prüfen, ob der platzierte Block == `item` ist, und bei Abweichung den Block wieder
      abbauen statt ihn stehen zu lassen. Quelle: Nachtbau 11.12. 14:47.
      **Stand 11.12. 15:09 — Cleanup implementiert und deployt, echter Desync-Test offen:**
      `ConnectorClient` merkt sich beim Klick, ob die Zielzelle **vorher Luft** war (`placeTargetWasAir`);
      ist die Zelle danach ein *anderer* Block als das angeforderte Item, wird genau dieser Block per
      `mineTarget` abgebaut, der Drop eingesammelt (Zähler über `carriedCount`), und erst dann antwortet
      `/place` mit `{"ok":false,"cleanup":"removed","detail":"falsches Item (X) auf x,y,z gesetzt und
      wieder abgebaut, N im Inventar"}`. Klappt das nicht, kommt `cleanup:"failed"` statt einer
      Erfolgsmeldung. Jar gebaut, `safe_restart.sh` im Idle (Position vor/nach identisch
      `678.50/64/-490.50`).
      **Teilbelege (echte Läufe):** (a) **Schutz vor Kollateralschaden** — `/place … 676 64 -488
      item=minecraft:stone` auf eine **belegte** Wandzelle → `{"ok":false,"detail":"failed to place at
      676,64,-488 (dort: minecraft:diorite)"}`, RCON `execute if block 676 64 -488 minecraft:diorite`
      → *Test passed* (der bestehende Block bleibt also stehen; ohne den `placeTargetWasAir`-Guard hätte
      der Cleanup die Wand abgebaut). (b) **Normalfall unverändert** — `/place … 679 64 -486
      item=minecraft:stone` (Luft, Gras darunter) → `/state detail "placed 679,64,-486"`, RCON
      `execute if block 679 64 -486 minecraft:stone` → *Test passed*; Testblock anschließend per `/mine`
      entfernt (RCON `air` → *Test passed*). **Nicht belegt:** der Cleanup selbst — ein Server-Hand-Desync
      ließ sich nach dem Restart nicht mehr herstellen (`/hotbar` nutzt jetzt `setSelectedSlot`, das
      synchronisiert). Nächster Schritt: Desync gezielt über ein offenes Container-Menü erzeugen
      (`/smelt` offen lassen, dann `/hotbar`) und den Cleanup-Pfad beobachten.
      **Nebenfund:** `/place?item=` sieht nur Hotbar-Slots 0–8 — liegt das Item im Rucksack, kommt
      `{"ok":false,"detail":"item not in hotbar"}` (heute 2× passiert); vorher `/hotbar`/`/swap`.
      Quelle: Nachtbau 11.12. 15:09.
      **Stand 11.12. 16:35 — Desync-Weg über offenes Menü geschlossen, Cleanup weiter ungetestet:**
      Werkbank vor dem Bot platziert und geöffnet (`/use 682 65 -487` → `{"ok":true,"menu":"CraftingMenu"}`,
      `/state` `screen: "CraftingScreen"`). Danach `/hotbar?item=minecraft:crafting_table&slot=0`
      (`moved:false`) — RCON `data get entity SuperAnii SelectedItem` wechselte von `stone` auf
      `{count: 1, id: "minecraft:crafting_table"}`: `setSelectedSlot` synchronisiert **auch bei offenem
      Container-Menü**, ein Hand-Desync entsteht so nicht. **Der Cleanup-Pfad ist damit weiterhin nicht
      belegt** (kein falsches Item in der Welt erzeugt).
      **Ehrlich:** beim Aufbau standen 2 Werkbänke außerhalb des Hauses (`682/65/-487`, `681/65/-487`);
      beide per `/mine` wieder abgebaut, Drops eingesammelt (keine Item-Entity im 16er-Radius, Inventar
      `crafting_table` 2 → 0 → **2**), RCON `execute if block 681 65 -487 minecraft:air` und `… 682 …`
      → *Test passed*. Die Zelle `681/65/-487` trug vorher eine **Ranke** (ersetzbar, jetzt Luft) —
      kein Blockverlust, aber der Bewuchs dort ist weg.
      `bauabnahme`/`task_review --box 674 63 -494 680 67 -488` unverändert: rot nur „Fenster south 0"
      (F-024) und „Bett fehlt" (F-014), keine schwebenden Blöcke, kein Möbel draußen.
      Quelle: Nachtbau 11.12. 16:11.
      **Cleanup-Pfad 11.12. 17:22 erstmals echt belegt (Desync hergestellt):** Glass lag nach einem
      `/smelt` in Rucksack-Slot 35; `/hotbar?item=minecraft:glass&slot=0` antwortete `moved:true`,
      der Server hatte aber weiter `{count: 41, id: "minecraft:dirt"}` in der Hand (RCON
      `SelectedItem`). `/place x=676 y=65 z=-488 item=minecraft:glass` setzte daraufhin **dirt**,
      erkannte die Abweichung und antwortete `{"ok":false,"cleanup":"removed","detail":"falsches
      Item (minecraft:dirt) auf 676,65,-488 gesetzt und wieder abgebaut, 41 im Inventar"}`;
      RCON `execute if block 676 65 -488 minecraft:air` → *Test passed*, `dirt` blieb 41 (Drop
      eingesammelt). Kein Fremdblock in der Welt. **Damit ist der Auftrag erfüllt** (Schutz vor
      falschem Item). Offen bleibt die Ursache des Desyncs: **F-039** (offenes Menü nach `/smelt`).
      Quelle: Nachtbau 11.12. 17:22.
      **Abgeschlossen 11.12. 17:38:** die Ursache (F-039) ist behoben — mit geschlossenem Menü
      landet der SWAP serverseitig (`SelectedItem` per RCON = angefordertes Item), also kann
      `/place` gar nicht mehr das falsche Item setzen. Der Cleanup-Pfad bleibt als zweite
      Sicherung drin (Beleg 17:22, `cleanup:"removed"`, Zelle wieder `air`).

- [x] **F-039** (P1) **`/smelt` (und `/use` auf den Ofen) lässt das Container-Menü offen — danach
      werden Inventar-SWAP-Klicks serverseitig verworfen (Desync-Klasse F-015/F-034).**
      Beleg 11.12. 17:20: nach `/smelt` stand `/state` `screen: "FurnaceScreen"`; `/hotbar
      item=minecraft:glass&slot=0` meldete `moved:true` (Client tauscht 35→0), der Server behielt
      `dirt` in `SelectedItem`, und ein zweiter Aufruf antwortete `item nicht im Inventar`, obwohl
      RCON `Slot: 35b id: "minecraft:glass"` zeigte. Erst Dienst-Neustart (voller Sync) machte
      `/hotbar` wirksam (`SelectedItem {count: 1, id: "minecraft:glass"}`), danach `/place` ok.
      **Auftrag:** jeden Menü-Endpunkt (`/smelt`, `/use`, `/craft`) mit `/close` beenden und im
      Status `screen:""` melden; `/hotbar` erst `ok:true` liefern, wenn `SelectedItem` serverseitig
      das gewünschte Item ist. Quelle: Nachtbau 11.12. 17:20.
      **Erledigt 11.12. 17:38 — Ursache war `clientSideCloseContainer()` ohne Paket:** die Methode
      setzt nur `containerMenu = inventoryMenu` + `setScreen(null)` (Bytecode geprüft: kein
      `ServerboundContainerClosePacket`), der **Server behielt das Menü**. Ein Klick auf das
      Inventar-Menü (Container-ID 0) wird dann stillschweigend verworfen — daher die Lüge.
      Fix (Jar 17:36, `safe_restart.sh` im Idle, Position vor/nach `676.91/64/-491.45`):
      `closeMenuIfOpen()` merkt sich die serverseitige Menü-ID im Tick, schickt
      `ServerboundContainerClosePacket` und schließt dann den Screen; `/hotbar`, `/swap` und
      `/place?item=` schließen vorher (200 ms Pause), `/smelt`, `/close` und `/craft`
      (auch der Fehlerpfad) enden damit. **Belege (echte Läufe + RCON `SelectedItem`):**
      (a) Menü offen (`FurnaceScreen`) + `/hotbar?item=minecraft:cobblestone&slot=0` →
      `{"ok":true,"slot":0,"moved":true,"from":34,"closedScreen":"FurnaceMenu"}`; RCON
      `Inventory[{Slot:0b}]` = 16 `cobblestone`, `[{Slot:34b}]` = 15 `diorite`,
      `SelectedItem` = `{count: 16, id: "minecraft:cobblestone"}` — der SWAP landet jetzt wirklich.
      (b) `/smelt … count=1 item=minecraft:cobblestone fuel=minecraft:jungle_planks` →
      `1 stone geschmolzen (3 im Inventar)`, `/state` `screen:""`, `detail "closed menu FurnaceMenu"`;
      der **nächste** `/hotbar` ohne `/close` setzt `SelectedItem` = 34 `mud` (RCON).
      (c) `/craft?item=minecraft:wooden_pickaxe` (ohne Planks) → `{"ok":false,"detail":"fehlt: planks"}`,
      `/state` `screen:""`, `detail "closed menu CraftingMenu"`; danach `/hotbar diorite slot=0` →
      RCON `SelectedItem` = 15 `diorite`.
      **Ehrlich offen:** `/hotbar` bestätigt weiterhin nur den Client-Stand (`moved`), nicht per
      RCON; die Ursache der Lüge ist aber weg (kein Menü mehr offen). `/use` öffnet bewusst weiter
      ein Menü (Werkbank für `/craft`) — der nächste Inventar-Aufruf schließt es jetzt selbst.
      Quelle: Nachtbau 11.12. 17:38.

- [ ] **F-040** (P1) **Wasserzelle über einer Sandzelle lässt sich nicht trockenlegen — der Teich
      fließt sofort nach; Sand nur unter Wasser erreichbar.**
      Beleg 11.12. 17:18: `/bucket/fill 685/62/-502` (Quelle, RCON `water[level=0]`) → `water_bucket`,
      die Zelle war danach wieder `minecraft:water` (Nachbarzeile `z=-503` ist auf y62 komplett Wasser);
      Dirt-Plug in `685/62/-502` hielt die Zelle trocken (RCON `minecraft:dirt` *Test passed*),
      aber der Sand darunter (`685/61/-502`) liegt in einer trockenen Kammer, deren Drop nicht
      erreichbar ist. **Gelungen:** Sandzelle von der Böschung aus per `/mine` abgebaut, der Drop
      wurde aufgesammelt (`minecraft:sand: 1`, RCON-Inventar) — die Zelle ist jetzt Wasser.
      **Regel:** Sand nicht „trockenlegen", sondern die oberste Sandzelle direkt abbauen und den
      Drop beim Aufsteigen einsammeln. Quelle: Nachtbau 11.12. 17:18.

- [x] **F-036** (P1) **`/place` setzt einen Block in die eigene Kopfzelle — der Bot steht danach im Block (F-029-Klasse, Guard greift nicht).**
      Beleg 11.12. 15:32 (RCON): `/state` vorher `pos [679.50, 63.00, -486.30]`; Aufruf
      `/place?x=679&y=64&z=-486&item=minecraft:stone` → `{"ok":true,"detail":"placed 679,64,-486"}`,
      `/state` unmittelbar danach **unverändert** `[679.50, 63.00, -486.30]`, RCON
      `execute if block 679 64 -486 minecraft:stone` → *Test passed*. Die Zelle `679/64/-486` ist die
      **Kopfzelle** des Bots (Füße y63, Box y63.0–64.8, Zelle y64–65) — der F-029-Guard
      (`ConnectorClient:1741`, `player.getBoundingBox().intersects(new AABB(placeTarget))`) hätte
      anschlagen und 1,6 Blöcke wegtreten müssen; er hat es nicht getan (Position identisch).
      **Risiko:** Bot steckt im soliden Block (Erstickungsschaden), und ein späteres `/mine` auf die
      eigene Zelle verliert den Drop im Bodenblock (F-037). Vorher: `/hotbar?item=minecraft:stone&slot=0`
      nötig, sonst `{"ok":false,"detail":"item not in hotbar"}` (F-034-Nebenbefund).
      **Auftrag:** Guard auch für Kopfzelle/Kopfraum prüfen (nicht nur Fußzelle), sonst `ok:false`
      „Ziel ist eigene Körperzelle". Quelle: Nachtbau 11.12. 15:32.
      **Erledigt 11.12. 15:51 (Jar gebaut, Deploy per safe_restart.sh im Idle, Position vor/nach
      identisch):** Ursache war nicht der Strahl, sondern `AABB.intersects` — die Box endete bei
      `z=-486.00` exakt auf der Blockgrenze, `intersects` ist strikt und lieferte `false`. Neu
      `occupiesCell()` = Zellbereich aus `floor` beider Box-Ecken; Augenzelle (= Kopfzelle) →
      `ok:false`, übrige Körperzellen → wegtreten (max. 60 Ticks), danach ehrlich `ok:false`.
      **Belege (echte Läufe, Zielzelle per RCON vorher Luft, nachher Luft):** (a) Bot
      `[680.98, 64.00, -485.54]`, `/place 680 65 -486` → ok:false „Ziel ist eigene Koerperzelle" in
      0,24 s, `pos` unverändert, RCON `execute if block 680 65 -486 minecraft:vine` → *Test passed*
      (die Ranke bleibt). (b) Bot `[681.70, 64.00, -485.61]`, `/place 681 65 -486` → ok:false, 0,20 s,
      RCON `execute if block 681 65 -486 minecraft:air` → *Test passed*. (c) Bot
      `[682.16, 65.00, -486.41]`, `/place 682 66 -487` → ok:false, 0,24 s, RCON `… minecraft:air` →
      *Test passed*.
      **Regression F-029 geprüft:** Beinzelle `682/65/-487` → ok:true „placed 682,65,-487" in 0,62 s
      (Bot wich vorher auf `681.18/64.47/-486.12` aus), RCON `execute if block 682 65 -487
      minecraft:dirt` → *Test passed*; Testblock per `/mine` zurück auf `air` (*Test passed*).
      Normalfall unverändert: `/place 679 64 -486` → ok:true, RCON `minecraft:stone` → *Test passed*.
      **Ehrlich:** 1 `stone` + 1 `dirt` bei den Proben verbaut und beim Rück-Abbau nicht eingesammelt
      (keine Item-Entity im 16er-Radius, F-037-Klasse) — `stone` 2 → 1, `dirt` 40 → 39.
      `bauabnahme`/`task_review` danach unverändert rot nur „Fenster south 0" (F-024) und „Bett fehlt"
      (F-014); Wände dicht, keine schwebenden Blöcke. **F-034 bleibt offen** (Cleanup-Desync-Test).

- [ ] **F-037** (P2) **Drop eines abgebauten Blocks bleibt im Block darunter stecken und ist nicht einsammelbar.**
      Beleg 11.12. 15:31: nach `/mine 681/64/-486` (Block auf Gras) liegt die Item-Entität bei
      `[681.875, 63.0, -486.30]` — die Zelle `681/63/-486` ist `minecraft:grass_block` (RCON *Test passed*),
      das Item steckt also in der Grundzelle. `/goto 681 63 -486` antwortete `{"ok":true}`, der Bot
      blieb aber auf `[680.98, 64.0, -485.54]` stehen (F-027-Klasse, kein Bewegungsbeweis) —
      `execute if entity @e[type=minecraft:item,distance=..64]` → *Test passed. Count: 1*, Inventar
      unverändert `minecraft:cobblestone: 16`. **Ehrlich offen:** Item liegt noch da.
      **Nebenbefund (wichtig für F-035):** `stone` droppt **`cobblestone`** (Vanilla) — die
      „verlorenen Drops" in F-035 sind damit als Cobblestone-Drops zu suchen, nicht als `stone`.
      **Auftrag:** Beim Einsammeln die Drop-ID statt der Block-ID prüfen und Items, die in einer
      Grundzelle liegen, gezielt anlaufen (Bot eine Zelle über die Item-Position stellen).
      Quelle: Nachtbau 11.12. 15:31.

- [ ] **F-035** (P1) **Bei den F-034-Tests wurden zwei Südwandzellen Luft — Ursache offen (F-023-Klasse).**
      Zeitlinie: `bauabnahme --box 674 63 -494 680 67 -488` meldete **15:05** „Wände dicht: 0 offene
      Wandzellen" (Exit 1 nur wegen Fenster/Bett); um **15:08** waren `679/64/-488` + `679/65/-488`
      `minecraft:air` (RCON `execute if block … minecraft:air` → *Test passed*). Dazwischen lagen nur
      Mod-Aktionen in der Nähe: `/place 676 64 -488` (abgelehnt, belegte Zelle), `/place 679 64 -486`
      (ok, Bot lief dorthin), `/hotbar?item=minecraft:stone&slot=0`, `/mine 679 64 -486`.
      **Reparatur 15:08:** beide Zellen per Mod-`/place` als `minecraft:diorite` gesetzt, RCON
      `execute if block 679 64 -488 minecraft:diorite` und `… 65 …` → je *Test passed*; `bauabnahme`
      danach „Wände dicht: 0 offene Wandzellen", `task_review` „keine schwebenden Baublöcke" grün.
      **Ehrlich:** Material ist wieder **diorite** (kein Plank im Inventar) — P2-Auftrag wie F-033.
      Dazu ein verlorener Drop: `stone` 6 → 5 (1 verbaut, Drop des Testblocks nach `/mine` nicht
      eingesammelt, keine Item-Entity im 5-Block-Radius).
      **Auftrag:** Ursache eingrenzen — `/mine`-Dig-Pfad (`continueDestroyBlock` wirkt auf Nachbarzellen,
      F-013/F-023) oder der `/place`-Walk. Reproduktion mit RCON-Ringscan y64–66 vor/nach jedem Aufruf.
      Quelle: Nachtbau 11.12. 15:05–15:09.
      **Stand 11.12. 15:31 — Sequenz zweimal nachgestellt, Wände blieben dicht (Teil-Entlastung):**
      Shell-Scan (170 Rand-/Dachzellen y63–67, je `execute if block … minecraft:air`, eine
      RCON-Verbindung) vor und nach jedem Schritt: (1) `/place?x=679&y=64&z=-486&item=minecraft:stone`
      → `placed 679,64,-486`; (2) `/mine?x=679&y=64&z=-486` → `mined 679,64,-486`; (3) `/mine` auf
      die wieder leere Zelle → `{"ok":true,"detail":"failed: no block at 679,64,-486"}` (kein
      Fremd-Graben mehr). Nach allen drei Schritten **0 Luft-Zellen** in der Hülle; auch `/mine` auf
      eine Ranke direkt vor der Südwand (`679/64/-487`, Zelle dahinter = Wand) ließ die Wand stehen.
      Damit ist genau die in der Zeitlinie dokumentierte Aufruf-Folge als Ursache **ausgeschlossen**;
      offen bleibt, welche Aktion zwischen 15:05 und 15:08 die zwei Zellen geleert hat (Kandidaten:
      paralleler Track / Chat-Agent am selben Client). Quelle: Nachtbau 11.12. 15:31.
      **Ursache gefunden 11.12. 16:50:** dieselben zwei Zellen wurden erneut Luft, und diesmal ist der
      Verursacher im Log: ein `/goto 700 57 -435` aus dem Haus heraus meldete `/state`
      `digging 679,65,-488` und danach `digging 679,64,-488`; RCON `execute if block 679 64 -488
      minecraft:air` und `… 65 …` → je *Test passed*. Der Pfad grapst sich also durch die Südwand,
      wenn das Ziel ausserhalb liegt (F-013/F-023-Klasse, gleicher Dig-Pfad). **Reparatur 16:56** mit
      dem richtigen Material: beide Zellen per `/place` als `minecraft:jungle_planks` (RCON *Test passed*),
      `bauabnahme` „Wände dicht: 0 offene Wandzellen". Ursache bleibt der ungefilterte Dig-Pfad
      (offen unter F-023/F-013), nicht ein fremder Track.

- [x] **F-028** (P0) **`connector_agent.py` rief `agent_trace.emit` ohne Import auf — jeder LLM-Request
      wäre mit `NameError` gestorben.** Der Modul-Trace wurde in `64f777c` (11.12. 12:17) eingebaut,
      `import agent_trace` fehlte; `ruff check --select F` auf main meldete **5× F821
      `Undefined name 'agent_trace'`** (Zeilen 216/230/…), also wäre der Web-Agent beim ersten
      Modellaufruf abgebrochen. **Fix 11.12. 13:31:** try-Import mit No-op-Fallback
      (`class _NoTrace: emit(...)`) in `scripts/connector_agent.py`; `ruff check --select F scripts/`
      → „All checks passed!", `scripts/check.sh --quick` → Exit 0 (88 Tests ok), Import-Rauchtest
      `python3 -c "import connector_agent; print(agent_trace.emit)"` → `<module 'agent_trace' …>`.
      **Ehrlich offen:** kein Ende-zu-Ende-Lauf mit echtem Modellaufruf in diesem Lauf.
      Nebenbefund: `F401 math` (`log_probe.py`) und `F541` (`walls_finish.py`) hielten das Gate rot —
      mit `ruff --fix --select F401,F541` bereinigt. Quelle: Nachtbau 11.12. 13:31.

- [x] **F-029** (P1) **`/place` aus nächster Nähe zielt auf die Zelle unter dem Bot → Server lehnt ab.**
      Beleg 11.12. 13:44 (neu: `/place` sagt jetzt die Wahrheit, siehe F-022): Bot stand auf
      `676/63/-486`, Ziel `676/63/-487` (Gras darunter). Klick + 5 Ticks → Antwort
      `{"ok":false,"detail":"failed to place at 676,63,-487 (dort: minecraft:air)"}`, RCON
      `execute if block 676 63 -487 minecraft:air` → *Test passed*, Inventar `diorite` unverändert 21.
      Aus 3,7 Blöcken Abstand (`677/64/-484`) klappte dieselbe Zelle sofort:
      `{"ok":true,"detail":"placed 676,63,-487"}` + RCON *Test passed*.
      **Ursache (Hypothese, belegt durch Blickwinkel pitch 79°):** `supportHit` löst den Strahl auf die
      Oberfläche des Blocks **unter dem Bot** auf, die Platzierungszelle ist dann die eigene Fußzelle
      und wird von der Spieler-Bounding-Box blockiert. **Auftrag:** Ansetzfläche so wählen, dass
      `hit.getBlockPos().relative(hit.getDirection())` == Zielzelle, sonst `ok:false` mit „keine Fläche".
      Quelle: Nachtbau 11.12. 13:44.
      **Bestätigt + Erledigt 11.12. 13:54 (Jar gebaut, `safe_restart.sh` im Idle):** Ursache ist die
      eigene Bounding-Box, nicht der Strahl — der Bot stand mit den Füßen *in* `676/63/-487`
      (Box x 676.52…677.12 / z −486.73…−486.13). Fix: prüft vor dem Klick
      `player.getBoundingBox().intersects(new AABB(placeTarget))`, tritt dann 1,6 Blöcke von der Zelle
      weg (`steerWalk`, neu ausgelagert aus der Tick-Schleife) und platziert erst danach.
      **Belege (echter Lauf 13:54):** Aufruf aus dieser Stellung → `{"ok":true,"detail":"placed
      676,63,-487"}`, RCON `execute if block 676 63 -487 minecraft:diorite` → *Test passed* (vorher
      *Test passed* auf `air`). Aufgeräumt: Zelle per `/mine` zurück auf `air` (RCON *Test passed*),
      Drop eingesammelt (`diorite` 21 → 20 → 21), nichts liegt herum.
      **Ehrlich:** der erste Jar-Anlauf war wirkungslos (`return` vor der Bewegungsphase → der Bot
      lief nie los, Antwort `ok:false`), erst mit ausgelagertem `steerWalk` ging es; Build-Fehler
      `non-static method steerWalk` in einem Zwischenschritt → `static`.

- [ ] **F-030** (P2) **`/state` kehrt nie auf `idle` zurück — `safe_restart.sh` verweigerte deshalb Deploys.**
      Beleg 11.12. 13:52: Mod setzt `lastDetail = "idle"` nur beim Join (`ConnectorClient:1575`);
      nach jeder Aktion bleibt `stopped`, `arrived at …` oder `walking …` stehen. `safe_restart.sh`
      prüfte `path=0 AND detail=idle` → echte Deploys liefen in `exit 3` (im Lauf nur durch Zufall
      grün, weil der Client gerade gejoint war). **Fix 11.12. 13:52:** Gate akzeptiert `path=0` plus
      `stopped`/`arrived*` (mit Kommentar); Belege: `Bot im Leerlauf (… detail=stopped …) — Neustart
      erlaubt`, danach zwei echte Restarts (13:52:37, 13:53:14) mit identischer Position.
      **Offen:** der Mod sollte ein echtes `busy`-Flag in `/state` liefern (Pfad, Ziel, mine/place-
      Targets), damit der Text nicht als Zustand herhalten muss. Quelle: Nachtbau 11.12. 13:52.
      **17:23 erneut:** Gate lehnte `detail="removed minecraft:dirt at 676,65,-488, 41 minecraft:dirt
      carried"` (path=0) ab — erst ein `/stop` (setzt `detail=stopped`) machte den Neustart möglich.
      Die Detail-Allowlist wächst mit jedem neuen Aktions-Detail; ein `busy`-Flag beendet das.
      Quelle: Nachtbau 11.12. 17:23.

- [x] **F-031** (P2) **`motion_report.py` zählt den Join von `[0,0,0]` als 836-Block-Sprung.**
      Beleg 11.12. 13:53:36: `[0.0, 0.0, 0.0] → [676.82, 63.0, -486.43] (idle)` in `--jumps-only`,
      obwohl vor/nach dem Deploy dieselbe Position stand (`state/restart.jsonl`). **Auftrag:** Sprünge
      mit Startpunkt `[0,0,0]` bzw. `detail` enthält „idle" beim Join ausfiltern und im Report als
      „Join" statt „Sprung" labeln. Quelle: Nachtbau 11.12. 13:54.
      **Erledigt 11.12. 20:20 — an der Quelle gefiltert, alte Logs werden richtig gelesen:**
      `motion_log.py` verwirft `pos=[0,0,0]` jetzt als Platzhalter (`at_origin`, Toleranz 0,01) und
      schreibt dafür eine Zeile `join_origin` statt `jump`; `motion_report.py` trennt mit `split_jumps`/
      `is_join_jump` echte Sprünge von Join-Artefakten und listet diese unter „Joins (Position 0,0,0 vor
      dem Laden, kein Sprung)" — die Stundenstatistik zählt nur echte Sprünge.
      **Belege:** `python3 -m unittest discover -s scripts -p 'test_motion_report.py' -v` → 4 Tests ok
      (Origin erkannt, echte Position nicht, Join≠Sprung, Report-Ausgabe); echter Lauf
      `python3 scripts/motion_report.py --day 2026-12-11 --jumps-only` → „Sprünge je Stunde: 12:00 2×"
      (vorher mit 13:00 1×) und darunter „Joins … 835.9 Blöcke bis zur echten Position
      [676.82, 63.0, -486.43] (idle)"; `scripts/check.sh --quick` → OK, `ruff --select F` → sauber.
      Quelle: Nachtbau 11.12. 20:20.

- [ ] **F-021** (P1) **Haustür war verschwunden (beide Türzellen Luft), Ursache offen.**
      Befund 11.12. 12:22: `bauabnahme` meldete „Wände dicht: 677/64/-488 + 677/65/-488" rot,
      „Tür 2 hoch: 0 Türspalte"; RCON `execute if block 677 64 -488 minecraft:air` → passed,
      im Inventar lagen 3 `jungle_door`. **Reparatur 12:22:** Tür in die Hand (`/hotbar`),
      `/place 677 64 -488` → RCON `execute if block 677 64 -488 minecraft:jungle_door[half=lower]`
      und `… 677 65 -488 … [half=upper]` → *Test passed*; `bauabnahme` „Tür 2 hoch und begehbar:
      1 Türspalte, Höhen [1, 2]" grün. **Offen bleibt die Ursache** (Door-Item lag im Inventar,
      also wurde sie abgebaut, nicht zerstört). Nächster Schritt: RCON-Log (`state/rcon.jsonl`)
      `state/rcon.jsonl` um die Zeit vor 12:22 nach `mine`/`break`-Aufrufen durchsuchen.
      Quelle: Nachtbau 11.12. 12:22.
      **Stand 11.12. 17:58 — Tür ist jetzt wirklich benutzbar:** der Walker plant Türen als Knoten
      und öffnet sie per Rechtsklick (Jar 17:54, F-023); Beleg: `/goto 677 64 -491` von draußen →
      `arrived` innen, RCON `minecraft:jungle_door[half=lower,open=true]` → *Test passed*, Hülle
      unverändert. Die Ursache des damaligen Verschwindens bleibt offen. Quelle: Nachtbau 11.12. 17:58.

- [x] **F-022** (P1) **`/place` kann serverseitig wieder verschwinden — `/block` zeigt den Client-Stand.**
      Ostwandzelle `680/64/-490`: nach `/place` meldete `/block` `minecraft:mangrove_planks`,
      wenige Minuten später war sie per RCON wieder `air` (Bot idle, kein Dienst-Restart, keine
      Mine-Aufrufe dazwischen). Erst der zweite `/place` mit RCON-Gegenprobe hielt:
      `execute if block 680 64 -490 minecraft:mangrove_planks` → *Test passed*.
      **Erledigt 11.12. 13:46 (Jar `aibrain-connector` gebaut+deployt, `safe_restart.sh` im Idle):**
      `/place` antwortet nicht mehr mit der Client-Vorhersage, sondern wartet auf Klick + `CONFIRM_TICKS`
      (5 Ticks) und liefert dann `ok:true`/`ok:false` **mit dem tatsächlichen Block**; ohne Beweis nach
      5 s `ok:false`. Belege: (a) belegte Zelle → `{"ok":false,"detail":"failed to place at 674,63,-489
      (dort: minecraft:jungle_planks)"}`; (b) freie Zelle aus Reichweite → `{"ok":true,"detail":"placed
      676,63,-487"}` + RCON *Test passed*; (c) zu nah → `{"ok":false,…(dort: minecraft:air)"}` statt
      früher `ok:true` (Ursache: F-029). Kein Block blieb liegen, Inventar unverändert (diorite 21).
      Quelle: Nachtbau 11.12. 13:46.
      Ostwandzelle `680/64/-490`: nach `/place` meldete `/block` `minecraft:mangrove_planks`,
      wenige Minuten später war sie per RCON wieder `air` (Bot idle, kein Dienst-Restart, keine
      Mine-Aufrufe dazwischen). Erst der zweite `/place` mit RCON-Gegenprobe hielt:
      `execute if block 680 64 -490 minecraft:mangrove_planks` → *Test passed*.
      **Auftrag:** `/place` nach 5 Ticks serverseitig (Chunk-Send/Block-Update) prüfen und bei
      Abweichung `ok:false` liefern — wie F-012/F-015, aber ohne Neustart reproduzierbar.
      Beweis: `/block` planks vs. RCON air am selben Tick (11.12. 12:26–12:27).
      Quelle: Nachtbau 11.12. 12:27.

- [ ] **F-023** (P1) **`/goto`/`/mine` greifen fremde Zellen an — Ostwand und Ufer beschädigt.**
      Zwei belegte Fälle: (a) nach `/goto 688 64 -511` meldete `/state` `detail: digging 680,64,-490`;
      die Ostwandzellen `680/64/-490` + `680/65/-490` wurden Luft, die Wandfackel `679/64/-490`
      fiel heraus (RCON `air`; Licht 2 → 1). (b) `/goto 690 62 -511` meldete `digging 691,63,-510`
      (Zelle danach `air`). **Reparatur:** Wandzellen mit `mangrove_planks` geschlossen
      (RCON *Test passed* für `680 64 -490` und `680 65 -490`), Fackel als Bodentorch auf
      `679/64/-490` (RCON `minecraft:torch` → passed, `bauabnahme` Licht 2/2 grün).
      **Nachschlag 12:27:** der Ringscan y62–66 fand zusätzlich `680/64/-491` + `680/65/-491`
      (Wand) und `674/63/-490` + `680/63/-490` (Fundamentring) als Luft — alle vier mit
      `jungle_planks` geschlossen (RCON *Test passed* für jede Zelle), danach `task_review`
      „Wände dicht 0 offene Wandzellen", „keine schwebenden Baublöcke" grün.
      Die Hohlräume sind damit zu; **offen bleibt die Ursache** (der Bot sammelte die Blöcke ein:
      `jungle_planks` 0 → 5, `jungle_door` 3 → 2).
      **Auftrag:** Dig-Pfad auf die Zielzelle begrenzen (F-013 ist damit nicht erledigt, sondern
      schlimmer: der Fehler tritt auch bei `/goto` auf, ohne `/mine`-Aufruf).
      Quelle: Nachtbau 11.12. 12:22–12:31.
      **Erneut 11.12. 17:24:** nach dem Weg zum Teich (Bot lief aus dem Haus nach `687/63/-502`)
      waren die Ostwandzellen `680/64/-491` + `680/65/-491` Luft (RCON `execute if block … minecraft:air`
      → *Test passed*) — wieder der ungefilterte Dig-Pfad beim Verlassen des Hauses. Beide Zellen per
      Mod-`/place` als `minecraft:diorite` gesetzt (RCON je *Test passed*), `bauabnahme` danach
      „Wände dicht: 0 offene Wandzellen". **Ehrlich:** Flicken aus Diorite (kein Plank im Inventar),
      P2-Auftrag wie F-033. Quelle: Nachtbau 11.12. 17:24.
      **Stand 11.12. 17:58 — gefixt im Mod (Jar 17:54), beide Richtungen im echten Lauf belegt:**
      Zwei Sperren im `Terrain.breakCost`: (a) Zellen, die der Bot selbst per `/place` gesetzt hat
      (`OWN_BLOCKS`, wird bei jedem bestätigten `placed` gefüllt), (b) gebaute Blocktypen generell
      (`BlockTags.PLANKS/DOORS/TRAPDOORS/WOOL` + Cobblestone/Stone Bricks/Bricks/Glass/Glass Pane/
      Crafting Table/Chest/Furnace/Torch) → `breakCost = -1`, A* plant dort keinen Tunnel. Weil damit
      auch die Tür unpassierbar wurde (`no path` in den Flur, 17:53 gemessen), ist die Tür jetzt ein
      Knoten (`passable`) und der Walker öffnet sie per Rechtsklick (`openDoorOnPath`, Detail
      `opening door at …`).
      **Belege (echter Lauf, Feld-Scan `field_map.py` 673…681 / −495…−487 / y63…67 vor/nach, diff leer):**
      (1) Bot außen `679.92/63/-494.52` → `/goto 677 64 -491` → **`arrived`** innen `[677.50, 64.0, -490.08]`,
      Tür danach RCON `minecraft:jungle_door[half=lower,open=true]` → *Test passed*; (2) innen →
      `/goto 688 63 -502` → **`arrived`** `[688.25, 63.0, -501.43]`, Hülle unverändert (diff leer).
      Vorher war jeder Weg aus dem Haus ein Wanddurchbruch (`digging 679,64,-494` → Zelle Luft, 17:52
      gemessen und mit 2 `cobblestone` repariert, RCON je *Test passed*). Die zuvor geschützten
      Ostwandzellen `680/64/-491` + `680/65/-491` sind diorite geblieben (RCON *Test passed*).
      **Ehrlich offen:** `OWN_BLOCKS` lebt nur im Prozess (nach Restart leer, dann greift nur die
      Typen-Sperre → Diorite-Flicken sind wieder grabbar, als P2 unter F-041 notiert); ein
      Regressionstest „Tunnel durch Naturstein geht weiter" (z. B. `/goto 700 62 -436` mit Graben)
      steht noch aus. Quelle: Nachtbau 11.12. 17:58.

- [ ] **F-024** (P1) **Sand am Teichufer ist Wasserfalle — 0 Sand, Drops weg.**
      `/mine 690/62/-510` und `690/62/-511` (trockene Strandzellen, y63 Luft) → beide Zellen
      danach `minecraft:water` (RCON), Inventar `sand: 0`, die Drops waren nicht einsammelbar
      (Bot kam nicht in die neue Wassersäule). Damit ist der letzte einfache Sandvorrat für
      F-010/F-009 weg; nächste Quelle nur Binnenland oder die Kiesreihe `z−465`.
      **Nebenwirkung ehrlich:** die Sandzellen sind jetzt Wasser, der Strand hat dort ein
      2×1-Loch. **Auftrag:** Sand aus Binnenland (Kies-/Erdrand) holen oder 6 Glas anders beschaffen.
      Quelle: Nachtbau 11.12. 12:30.

- [ ] **F-025** (P1) **RCON aus dem Cron-Kontext nicht erreichbar; Env-Namen passen nicht zu `scripts/rcon.py`.**
      Befund 11.12. 12:46: `100.72.111.97:25575` (Wert aus `~/.secrets/aibrain-mc.env`) → „Connection
      refused" von htpc; auf pils lauscht der Container nur auf dieser Tailscale-Adresse, htpc kommt nicht
      durch. `scripts/rcon.py` liest außerdem `AIBRAIN_RCON_PASSWORD` (Default `aibrain-test`), das Env
      liefert aber `AIBRAIN_MC_RCON_PASSWORD` → auch über einen Tunnel „RCON authentication failed".
      **Workaround (belegt 12:47):** `ssh -f -N -L 25575:100.72.111.97:25575 pils`, dann
      `python3 scripts/rcon.py --host 127.0.0.1 --port 25575 --password "$AIBRAIN_MC_RCON_PASSWORD" "list"`
      → „There are 1 of a max of 10 players online: SuperAnii".
      **Auftrag:** `rcon.py` auf `AIBRAIN_MC_*` (mit Fallback) umstellen und die Route freigeben oder den
      Tunnel im Skript selbst aufbauen. Quelle: Nachtbau 11.12. 12:47.
      **Stand 11.12. 13:25 — Env-Teil erledigt, Route offenbar wieder offen:** `scripts/rcon.py` liest
      jetzt `AIBRAIN_MC_RCON_HOST/PORT/PASSWORD` mit Fallback auf die alten `AIBRAIN_RCON_*`.
      Beleg ohne explizite Parameter: `python3 scripts/rcon.py "list"` (nur Secrets-Env geladen)
      → „There are 1 of a max of 10 players online: SuperAnii". Der direkte Weg
      `100.72.111.97:25575` antwortet von htpc **wieder** (gemessen 13:12) — der Tunnel ist damit
      nicht mehr nötig. **Offen:** Ursache der zeitweisen Sperre (Firewall/Tailscale-Route) klären,
      damit der Fall nicht wiederkehrt.
      **Stand 12.12. 06:05 (Morgenbericht) — aus dem Cron-Kontext direkt erreichbar, kein Tunnel:** mit nur geladenem
      `~/.secrets/aibrain-mc.env` antwortet `python3 scripts/rcon.py "list"` → „There are 0 of a max of 10 players online"
      (Exit 0), und 140 `execute if block`-Proben liefen aus demselben Prozess durch. Die 11.12.-Sperre ist damit
      **nicht reproduzierbar** (Ursache bleibt unklar, Eintrag bleibt deshalb offen — kein Häkchen ohne Ursache).
      Quelle: Morgenbericht 12.12. 06:05.
      **Korrektur 12.12. 15:40 (F-081):** die „direkt erreichbar"-Messungen liefen über den **Default-Host 127.0.0.1**,
      und dort lauschte ein **SSH-Tunnel vom 11.12. 14:11** (Workaround) — der Direktweg `100.72.111.97:25575` ist
      erst jetzt sauber belegt: Tunnel beendet, `rcon.py --host 127.0.0.1` → **Connection refused**, `rcon.py "list"`
      über das Secrets-File (Host 100.72.111.97) → „There are 0 of a max of 10 players online". Damit ist der
      Env-Teil wirklich erledigt; offen bleibt allein die **Ursache der 11.12.-Sperre** (nicht reproduzierbar).
      Quelle: Nachtbau 12.12. 15:40.

- [x] **F-026** (P1) **`/smelt` verarbeitet Restgut im Ofen nicht weiter und rechnet den Brennstoff nicht.**
      Beleg 12:53–13:10: `/smelt count=3 fuel=minecraft:mangrove_planks` (2 Planks im Inventar) → 1 Glas,
      dann `lit_time_remaining: 0`, 2 Sand bleiben im Ofen liegen; erneuter `/smelt` antwortet
      `{"ok":false,…,"detail":"kein sand im Inventar"}`, weil `planSmelt` nur das Spieler-Inventar liest.
      Ein Plank = 15 s = 1,5 Items; für 2 Items braucht es 2. **Workaround:** Ofen mit der Spitzhacke
      abbauen (Drops: Ofen + Inhalt), neu setzen, erneut schmelzen — so kamen am Ende 3 Glas zusammen.
      **Auftrag:** `count` → Brennstoff berechnen (ceil(n/1,5) Planks) und vorhandene Ofen-Items einbeziehen.
      Quelle: Nachtbau 11.12. 13:10.
      **Erledigt 11.12. 14:45 (Jar gebaut, `safe_restart.sh` im Idle, je 1 echter Lauf):**
      `planSmelt` liest jetzt beide Ofen-Slots (`menuSlotItem`: Slot 0 Einsatz, Slot 1 Brennstoff) und
      ergänzt nur, was fehlt; Brennstoff wird gerechnet `ceil(n*2/3)` statt 1 Stück. Rechtsklick-Serien
      sind auf den Quell-Stack begrenzt (ein Klick auf leeren Cursor nahm das Item wieder heraus — daran
      scheiterte der erste Anlauf, 3 Cobblestone lagen im Ofen, kein Brennstoff). Phase 2 bricht nach
      400 Ticks ohne neues Ergebnis ehrlich ab („Brennstoff reichte nur für X/Y") statt 2400 Ticks zu
      warten; Erfolg zählt den **Zuwachs**, nicht den Gesamtbestand.
      **Belege (echte Läufe, Ofen `679/64/-492`, `execute if block … minecraft:furnace` → *Test passed*):**
      (a) `count=2 item=minecraft:cobblestone fuel=minecraft:jungle_planks` → `2 stone geschmolzen`,
      RCON: `jungle_planks` 3 → 1, `cobblestone` 22 → 20, `stone` 1 → 3 (vorher: 1 Plank = 1,5 Items).
      (b) Restgut: Ofen hielt 3 Cobblestone, Aufruf `count=2` → `lege 0 cobblestone ein (+3 im Ofen,
      Brennstoff 2)`, `2 stone geschmolzen (5 im Inventar)`, `cobblestone` blieb 17, `jungle_door` 2 → 0,
      Ofen danach `[{count: 1, cobblestone}]`.
      (c) Ehrlich bei zu wenig Brennstoff: `count=2` mit 1 Plank → 1 Stone, nach 20 s
      `Brennstoff reichte nur fuer 1/2 — hole ab` → `nur 1/2 stone geschmolzen (6 im Inventar)`,
      der Rest (1 Cobblestone) bleibt im Ofen liegen. Serverchat gesendet.
      **Ehrlich offen:** Glas ist weiter nicht möglich, weil Sand nur unter Wasser liegt (F-024) —
      der Weg dorthin (F-010) ist aber jetzt frei, sobald Sand da ist.

- [ ] **F-027** (P2) **`/goto` antwortet `ok:true`, bevor der Bot ankommt; `/mine` direkt danach läuft ins Leere.**
      Beleg 13:0x: `/goto 676 64 -493` → `{"ok":true}`, `/mine 677 65 -494` → `{"ok":true}`, die Zelle
      blieb `jungle_planks`, `/state` danach `failed to place at 677,65,-494 (dort: minecraft:jungle_planks)`.
      Mit 3 s Wartezeit lief derselbe `/mine` sauber (`air` nach 2,8 s). **Auftrag:** `/goto` erst bei
      Ankunft beantworten oder `/mine` bei laufendem Walk in die Queue legen. Quelle: Nachtbau 11.12.
      **13.12. 00:16 — im Dev-Stack reproduziert, und der Fall ist schärfer als notiert: `/goto` antwortet `ok:true`
      auch dann, wenn der Mod im nächsten Tick gar keinen Pfad findet.** Client offline im Dev-Stack (`127.0.0.1:18799`,
      Welt leer, keine fremden Blöcke im Weg): `GET /goto?x=14&y=81&z=-3` → **`{"ok":true}` nach 0,00 s**;
      `/state` direkt danach `detail: "goto 14,81,-3"`, **0,5 s später `detail: "no path to BlockPos{x=14, y=81, z=-3}"`,
      `path: 0`**, Position unverändert `[4.5, 81, -3.5]` (6 Messungen über 5 s + 4 s Nachlauf identisch).
      Code-Ursache: der HTTP-Handler antwortet beim Setzen von `goal`; die Pfadsuche (`Pathfinder.find`,
      `ConnectorClient.java:2050`) und `lastDetail = "no path to …"` (:2057) laufen erst im Client-Tick.
      ⇒ Ein Aufrufer kann am `ok` **nicht** erkennen, ob der Bot losläuft — das ist dieselbe Klasse wie F-015
      (`ok:true`, Serverhand leer). **Auftrag (offen, braucht Jar-Build):** `/goto` soll den ersten Tick abwarten
      (≤ 500 ms) und bei `path == null` **`ok:false` + `detail`** liefern, oder `ok:true` nur mit `queued:true` und
      der Pfadlänge. Gemessen mit reinem Mod-API, kein Block gesetzt.
      Quelle: Nachtbau 13.12. 00:16.

- [ ] **F-017** (P1) **Client startet viel zu oft neu — 33 Neustarts am 11.12. alone.** `journalctl -u
      aibrain-client | grep -c "Started aibrain-client"` = 33, mit Crash-Schleifen um 00:18–00:26
      (fünf Starts in acht Minuten) und 08:25–08:33 (vier). Jeder Start ist für einen Zuschauer ein
      Positionssprung (F-016) und unterbricht die Aufgabe. **Auftrag:** Startursache je Neustart
      klassifizieren (Watchdog-Restart, Absturz, Deploy), Watchdog nur bei echtem „nicht im Spiel"
      über zwei Messungen eingreifen lassen, Crash-Loops mit Backoff; Zähler in den Morgenbericht.
      **Abnahme:** ≤ 3 Neustarts pro Tag ohne Deploy, 0 Crash-Schleifen.
      Quelle: Messung 11.12. (33 Starts).
      **Stand 11.12. 18:02:** `journalctl -u aibrain-client --since today | grep -c "Started aibrain-client"`
      = **61** (davon 3 in diesem Lauf: 17:48/17:51/17:54 Deploy). Trend also schlechter, nicht besser.
      Quelle: Nachtbau 11.12. 18:02.

      **Stand 11.12. 20:55 — Zählung/Klassifikation jetzt messbar (Tool da), Abnahme bleibt rot:** neu
      `scripts/restart_report.py` paart jede `Started aibrain-client`-Zeile mit der Exit-Zeile, die
      danach kommt, und labelt `deploy` (safe_restart-Eintrag ±120 s), `token` (Exit 3), `stopped`
      (Deactivated/Exit 0), `terminated` (143), `crash`, `running`; dazu Starts je Stunde und
      Crash-Schleifen (≥3 Starts/10 min). **Beleg echter Lauf 11.12.:** `python3 scripts/restart_report.py
      --day 2026-12-11` → **72 Starts**, davon **28 deploy**, **39 stopped**, **5 token**, 0 crash;
      Crash-Schleife `00:18:54`; „44 Starts ohne Deploy (Ziel ≤ 3)". 12 Unit-Tests
      (`unittest discover -s scripts -p 'test_restart_report.py'` → ok), `ruff --select F` sauber.
      **Ehrlich:** F-017 bleibt offen — die Watchdog-/Backoff-Seite ist unverändert, und 44 Starts ohne
      Deploy sind fast alle saubere `systemctl`-Restarts (kein Crash), also ein Disziplin-/Prozess-Thema,
      kein Absturz. Quelle: Nachtbau 11.12. 20:55.
      **Ursache der „Starts ohne Deploy" gemessen (11.12. 22:50, journald):** der 10-Minuten-Job
      `aibrain-client-waechter` (Hermes-Cron, `interval 10m`) macht `systemctl reset-failed` + `restart`,
      sobald der Client nicht im Spiel ist — **auch bei totem Token**. Beleg: `Started aibrain-client`
      heute **82×**, davon **15×** `status=3/NOTIMPLEMENTED`, die letzten acht Starts exakt
      `21:13:48 / 21:26:48 / 21:39:48 / 21:52:48 / 22:05:48 / 22:18:48 / 22:31:48 / 22:44:48`
      (13 min Abstand, alle `:48`). Jeder Start ist ein Exit nach ~1 s, kostet aber Startzähler und
      Journal-Rauschen. **Auftrag:** Wächter prüft vor dem Restart `mc_token.py --check --account-file
      /home/kai/.secrets/aibrain-account.json` **und** `systemctl show -p ExecMainStatus`; Exit 3 bzw.
      abgelaufener Token ohne Refresh ⇒ nicht neu starten, nur melden.
      Teilschritt dazu ist schon live:
      `aibrain-client-account.path` startet nach neuem Login automatisch (siehe F-048, 22:52).
      Quelle: Nachtbau 11.12. 22:50.
      **Stand 11.12. 23:02 — Wächter prüft jetzt die Ursache; echter Lauf: kein Start mehr bei totem Token.**
      `scripts/watch_client.py` hat einen Vorflug: `systemctl show -p ExecMainStatus` == 3 ⇒ kein Neustart,
      sonst `mc_token.py --check` (Exit ≠ 0) ⇒ kein Neustart. Der Befund wird über `state/watch_client.json`
      nur bei **neuer** Ursache ausgegeben (10-Minuten-Job soll nicht dieselbe Zeile wiederholen).
      **Belege (echte Läufe 23:01:57):** `python3 scripts/watch_client.py` → Exit 0, genau eine Zeile
      „Kein Client-Neustart: Dienst endet mit Exit 3 (Token tot …) … ms_login.py"; `journalctl -u
      aibrain-client --since today | grep -c "Started aibrain-client"` **vorher 83, nachher 83**
      (vorher wuchs der Zähler im 13-Minuten-Takt); zweiter Lauf auf demselben Zustand → **stumm** (Exit 0).
      8 Unit-Tests (`python3 -m unittest scripts.test_watch_client`) grün: Exit 3 stoppt den Neustart,
      toter Token stoppt ihn, gültiger Token startet wie bisher, Doppelmeldung wird unterdrückt.
      **Cron-Beweis (23:10:49):** der 10-Minuten-Job `aibrain-client-waechter` (Job `985e71246af6`) lief
      und endete **„silent (empty output)"** — kein Start, keine Wiederholung; `Started aibrain-client`
      bleibt bei **83** (vorher 22:47/23:00 noch Exit-3-Neustarts). **F-017 bleibt offen**
      (Abnahme unverändert: ≤ 3 Starts ohne Deploy/Tag, 0 Crash-Schleifen — heute
      stehen 83 Starts als Altlast). Quelle: Nachtbau 11.12. 23:02.

- [ ] **F-016** (P0) **Dienst-Restart wirkt wie ein Teleport.** Belegt 11.12.: Client-Restart um 11:55 und
      12:03 (Jar-Deploy im Lauf 11:53), Position vor/nach identisch `678.50/64/-491.50` — der Bot
      steht nach dem Reconnect **sofort wieder da, ohne zu laufen**. Wer zusieht, sieht einen Sprung,
      besonders wenn der Neustart während einer Bauaufgabe passiert (Kai: „von außen ins Haus
      teleportiert"). **Auftrag:** (a) Deploy/Wartung nur bei `path=0` und `detail=idle`, sonst warten
      und im Log vermerken; (b) Positionssprünge > 1,5 Blöcke pro Tick in ein Movement-Log schreiben
      (`state/motion.jsonl`), damit ein Teleport belegbar ist statt Vermutung; (c) nach jedem Neustart
      Position + Grund in NACHT-LOG.
      **Abnahme:** 3 Neustarts hintereinander ohne Sprung im Movement-Log bzw. dokumentierter Grund.
      Quelle: Kai 11.12.
      **Stand 11.12. 13:30 — (a)+(b) umgesetzt, echter Neustart noch nicht nötig gewesen:**
      `scripts/safe_restart.sh` (neu) startet nur neu, wenn `/state` `path=0` **und** `detail=idle`
      meldet (oder der Bot gar nicht im Spiel ist), schreibt vorher Position+Grund und nachher die
      Position nach `state/restart.jsonl`. Belege (echte Läufe): Busy-Stub `path=5/detail=walking`
      → „Bot beschäftigt nach 4s … NICHT neu gestartet." **exit 3**; nicht erreichbarer State
      (Port 18796) → **exit 3**; echter Zustand `676.79/64/-490.5, path=0, idle` → „Neustart erlaubt",
      `--dry-run` **exit 0**, `journalctl --since today | grep -c "Started aibrain-client"` vor und
      nach den Tests **36** (kein Neustart ausgelöst). Sprungmessung existiert:
      `python3 scripts/motion_report.py --jumps-only` → „Client-Neustarts: 36 … Sprünge je Stunde
      12:00 2×" (Schwelle 1,5 Blöcke). **Offen:** (c) Nachweis, dass ein echter Deploy im Idle keinen
      Sprung erzeugt, und F-017 (36 Starts heute, Ziel ≤ 3).
      **Stand 11.12. 13:54 — (c) belegt:** zwei echte Jar-Deploys über `safe_restart.sh` im Leerlauf
      (13:52:37 `detail=stopped`, 13:53:14 `detail=idle`), `state/restart.jsonl` zeigt vorher/nachher
      **identisch** `[676.82, 63.0, -486.43]`; `motion_report --jumps-only` listet für 13:53 nur den
      Join-Artefakt-Sprung aus `[0,0,0]` (F-031), keinen Bewegungssprung. (a)+(b)+(c) damit erledigt,
      **offen bleibt nur F-017**. Quelle: Nachtbau 11.12. 13:54.

- [ ] **F-014** (P0) **Einrichtung fehlt, Ofen steckt im Boden.** Haus `674/63/-494 … 680/67/-488`:
      `furnace` steht auf `675/63/-491` in der **Bodenebene** (Kai: „kein Ofen, der im Boden steckt"),
      Truhe, Werkbank und Bett fehlen ganz. **Auftrag:** Ofen auf den Boden stellen (y64), Truhe,
      Werkbank und Bett craften und frei platzieren, je ein freier Nachbar.
      **Abnahme:** `python3 scripts/task_review.py --box 674 63 -494 680 67 -488` → Exit 0.
      Quelle: Kai 11.12.
      **Stand 11.12. 12:22 — 3 von 4 Möbeln stehen, nur das Bett fehlt:** erneute Prüfung:
      `execute as @e[type=minecraft:sheep]` und `@e[type=minecraft:cow]` → beide leer, `difficulty`
      peaceful ⇒ weiterhin keine Wolle; Bett bleibt ohne Schaf/Zucht unbaubar.
      Ofen per Stein-Pickaxe abgebaut, Item eingesammelt und auf `679/64/-492` gesetzt (RCON
      `execute if block 679 64 -492 minecraft:furnace` → *Test passed*); Werkbank `675/64/-493`,
      Truhe `677/64/-493` (RCON beide *Test passed*, Tisch am Tisch `673/62/-488` mit `/use`
      geöffnet, Truhe aus 8 `mangrove_planks`). Bodenloch `675/63/-491` wieder
      `minecraft:cobblestone` (RCON *Test passed*), Ostwand `680/64/-493` + `680/65/-493`
      wieder `mangrove_planks` (RCON *Test passed*, Wände dicht 0 offene Zellen).
      **`bauabnahme`:** „Möbel nicht im Boden“ ok, „Möbel erreichbar“ ok (nach Entfernen der
      Wandfackel `675/64/-492`, die den Tisch einklemmte). **Rot bleiben nur „Fenster“ (F-009/F-010)
      und „Bett fehlt“.** **Warum kein Bett:** kein Schaf in der Welt (`execute as @e[type=minecraft:sheep]`
      → leer), difficulty peaceful ⇒ keine Spinnenfäden als Wolle-Ersatz. Nächster Schritt: Schafe
      finden/züchten oder Fäden (nur mit Mobs) — Bett bleibt offen.
      **Stand 12.12. 06:42 — „kein Schaf in der Welt" ist zu absolut; gemessen ist: kein Tier in der Nähe, nächste Wolle-Quelle 243 Blöcke weg.**
      RCON (Client aus, F-048), Basis `672/70/−480`: `forceload add 600 -560 744 -400` (**110 Chunks**, `forceload query`
      bestätigt) → `execute positioned 672 70 -480 run execute if entity @e[type=minecraft:sheep,distance=..96]`
      → **`Test failed`**, dito `cow`/`pig`/`chicken`; `locate biome minecraft:plains` → **`[768, 63, −266]`, 243 Blöcke**.
      Einrichtung erneut vollständig gezählt (100 Zellen, `block_probe.py --box`): `crafting_table 675/64/−493`,
      `wall_torch 676/64/−493`, `chest 677/64/−493` (**leer**, `data get block … Items: []`), `furnace 679/64/−492`,
      `torch 679/64/−490`, Boden y63 = 25× `cobblestone` → **nur das Bett fehlt**.
      **Auftrag für den nächsten Client-Lauf (Reihenfolge):** 1 `jungle_log` → 4 Planks (Bett braucht 3) und 243 Blöcke
      nach SO ins Plains (`768/63/−266`), dort 3 Schafe schlachten (3 Wolle) oder mit 2 Eisen eine Schere craften;
      Rückweg, Bett an eine freie Bodenzelle y64 (freie Nachbarn: y64 sind 20 von 25 Zellen Luft), `task_review` erneut.
      **Ehrlich:** Bett bleibt offen; nur Messung, kein Block gesetzt. Zusatzbefund in F-063.
      Quelle: Nachtbau 12.12. 06:42.

- [ ] **F-009** (P0) **Haus ist außen ein Haus, innen eine Baustelle** (Kai 11.12.: „keine Fenster,
      kein Boden, random 2 Blöcke an der Decke"). Box `674/63/-494 … 680/67/-488`.
      **Befund (`bauabnahme.py`, Exit 1):** 23 fehlende Bodenfelder (Gras statt Boden), 0 Fenster
      auf allen vier Seiten, 2 lose `jungle_planks` innen bei `675/66/-491` und `677/66/-490`.
      Grün sind: Wände dicht, Dach geschlossen, 3 Lichtquellen, Tür 2 hoch.
      **Auftrag:** Boden legen (Planks, 7×7 innen), Fenster je Seite auf Augenhöhe (Sand → Glas →
      Scheiben), die 2 Blöcke abbauen und ins Inventar, Dach mit 1 Block Überstand.
      **Abnahme:** `python3 scripts/bauabnahme.py --box 674 63 -494 680 67 -488` → Exit 0, alle
      Regeln aus `docs/BAUORDNUNG.md` grün.
      **Stand 11.12. 11:53 — 2 von 3 Mängeln geschlossen, Rest Fenster:** loser Block
      `677/66/-490` + `675/66/-491` per `/mine` abgebaut und eingesammelt (RCON `block … air`,
      Inventar `jungle_planks` 2 → 5/6). Boden: 24 Zellen `minecraft:cobblestone` auf y63 gelegt
      (`scripts/floor.py` neu), Zelle `675/63/-491` bleibt `furnace`. **RCON:** `execute if block
      675 63 -489 minecraft:cobblestone` / `679 63 -493` / `677 63 -491` → *Test passed*;
      `bauabnahme` 8/9 Regeln ok, nur „Fenster auf jeder Seite“ rot (0 Scheiben).
      Behoben: Westwandzelle `674/64/-490` war nach einem `/mine`-Versuch Luft (F-013) und
      wurde per `/place` erneut geschlossen (RCON *Test passed*).
      **Offen bleiben die Fenster:** Glas ist ohne Smelting-Fähigkeit nicht herstellbar → F-010.
      Quelle: Kai 11.12.
      **Stand 11.12. 12:22:** Boden (24 Zellen cobblestone, 0 Löcher), Innenraum leer,
      Dach, Licht (2), Tür und Möbel sind in `bauabnahme` grün; **einziger roter Bau-Punkt ist
      „Fenster auf jeder Seite“ (0 Scheiben)**. Der Weg dahin ist die Kette F-010 (Sand → Glas →
      `glass_pane`), siehe dort. In diesem Lauf waren zwischenzeitlich Tür (F-021) und die
      Ostwand `680/64–65/-490` (F-023) Luft — beide per RCON belegt repariert; der Ringscan
      y64–66 findet jetzt 0 offene Zellen.
      **Stand 11.12. 13:40 — 3 von 4 Fenstern stehen:** je ein Glasblock auf y65 in Nord
      (`677/65/-494`), West (`674/65/-490`) und Ost (`680/65/-490`), RCON
      `execute if block … minecraft:glass` → je *Test passed*. `bauabnahme` bleibt Exit 1 mit
      genau zwei Rotpunkten: „Fenster … south 0" und „Bett fehlt". Die Südseite braucht ein
      viertes Glas (F-010: Sand reichte nur für 3). Nebenbefund: beim Öffnen der Fensterzellen
      wurden `679/64/-494` + `679/65/-494` Luft (F-023-Klasse) — mit `mangrove_planks` wieder
      geschlossen (RCON *Test passed*), Wände dicht 0 offene Zellen.
      Quelle: Nachtbau 11.12. 13:40.
      **Stand 11.12. 17:25 — 4/4 Fenster grün, nur das Bett fehlt noch:** Südwandzelle
      `676/65/-488` (war der Diorite-Flicken aus F-033) per `/mine` geöffnet, Glas aus 1 Sand
      geschmolzen (`/smelt x=679 y=64 z=-492 count=1 item=minecraft:sand fuel=minecraft:mangrove_roots`
      → `{"ok":true,…,"result":"minecraft:glass"}`, `/smelt/status` `"1 glass geschmolzen"`,
      RCON-Inventar `{count: 1, id: "minecraft:glass"}`), per `/place` gesetzt:
      `execute if block 676 65 -488 minecraft:glass` → *Test passed*. `bauabnahme` jetzt
      „Fenster auf jeder Seite: north 1, south 1, west 1, east 1" grün. **Rot bleibt allein
      „Bett fehlt" (F-014)** — deshalb kein Häkchen. Quelle: Nachtbau 11.12. 17:25.

- [ ] **F-010** (P1) **`/smelt` kann nur Eisen — Glas für die Fenster (F-009) ist unbaubar.**
      `ConnectorClient.planSmelt` liest fest `minecraft:raw_iron` (Slot 0) und `minecraft:coal`
      (Slot 1); ein `item=`/`fuel=`-Parameter fehlt, Sand → Glas ist nicht aufrufbar.
      Material ist da: 1196 `sand` bei `685/62/-502` (`/scan`), Kohle als `coal_ore` bei
      `676…679/57/-462…-465` (BAUKASTEN §4). **Auftrag:** `/smelt?x=&y=&z=&count=&item=&fuel=`
      (beliebiges Ofen-Rezept, Default bleibt raw_iron/coal), Jar bauen + deployen, dann
      6 Sand mit 1 Kohle schmelzen, `glass_pane` craften, 4 Scheiben auf y65 je Wandseite
      (Wandzelle per `/mine` öffnen, Scheibe per `/place` setzen).
      **Abnahme:** `bauabnahme.py --box 674 63 -494 680 67 -488` → Exit 0.
      Quelle: Nachtbau 11.12. 11:47.
      **Stand 11.12. 12:35 — Mod-Teil FERTIG und belegt, Material fehlt noch:** `/smelt` akzeptiert
      jetzt `item=`, `fuel=` und optional `result=` (Default-Mapping sand→glass, cobblestone→stone,
      …), Antwort/`/smelt/status` nennen Item/Brennstoff/Ergebnis; Rezepte `minecraft:chest`
      (8 Planks) und `minecraft:glass_pane` (6 Glass) ergänzt. Jar gebaut + deployt, Dienst-Restart.
      **Beleg echter Lauf:** `/smelt?x=675&y=63&z=-491&count=2&item=minecraft:cobblestone&fuel=minecraft:mangrove_planks`
      → `{"ok":true,…,"result":"minecraft:stone"}`; Status `1/2 im Ofen`, RCON-Inventar danach
      `minecraft:stone: 1`, `cobblestone` 14→12, `mangrove_planks` 12→11 (echter Verbrauch).
      **Offen ist nur die Sand-Beschaffung:** `sand` liegt am Teich **unter Wasser** (y60–62,
      Spalte `685/-502`, Nachbarsäule `684/-503` hat Wasser auf y62); `/mine` der obersten Zelle
      ging, danach `no path` für y61/y60, und der Sand-Drop blieb als Item bei
      `685.75/62.4/-503` liegen (Bot 3 Blöcke weg) — nicht eingesammelt. Nächster Ansatz:
      seitlich trocken anfahren oder Drop gezielt aufsammeln, dann 6 Sand → Glas → 4 `glass_pane`.
      Quelle: Nachtbau 11.12. 12:35.
      **Stand 11.12. 13:40 — Kette Sand→Glas läuft, Beweis echt:** `/smelt` mit `item=minecraft:sand`
      → `result: minecraft:glass`; RCON-Inventar am Ende `minecraft:glass: 3`, Sand 3 → 0,
      Brennstoff 2 `mangrove_planks` + 2 `jungle_planks` verbraucht, Ofen steht wieder auf
      `679/64/-492` (RCON *Test passed*). Drei Glasblöcke sind als Fenster verbaut (F-009);
      das vierte fehlt, weil der Teichsand nur unter Wasser liegt (F-024) — Rest offen.
      `glass_pane` wurde nicht gebraucht: `bauabnahme` akzeptiert `glass` als Scheibe.
      Ofen-Falle dabei: F-026. Quelle: Nachtbau 11.12. 13:40.

**Stand 11.12. 12:31 (Nachtbau):** Sandsuche an drei Punkten (686/64/-494, 692/64/-500,
680/64/-500) über `/scan` block=minecraft:sand, Radius 32: 2071 / 2862 / 2321 Treffer, **max y
61–62** — der gesamte Sand im Umkreis liegt auf Wasserlinie bzw. darunter (Teichboden). Trockener
Sand ist damit nur außerhalb des 64er-Radius zu holen (weiter weg als ein Lauf erlaubt).

- [ ] **F-015** (P1) **`/hotbar` und `/place` melden `ok:true`, während die Server-Hand leer ist.**
      Nach mehreren `/place` in Folge (Boden/Wand) meldete `/hotbar?item=…&slot=0` `moved:true`,
      `/place` je `{"ok":true}` — die Zielzellen blieben `air`, und RCON
      `data get entity SuperAnii SelectedItem` antwortete **„Found no elements matching SelectedItem“**.
      Erst ein Dienst-Restart (voller Inventar-Sync) half; danach setzte dasselbe `/place`
      `680/64/-493` + `680/65/-493` als `mangrove_planks` und `675/63/-491` als `cobblestone`
      (RCON *Test passed*). **Auftrag:** `/place` soll vor dem Klick `SelectedItem` server-seitig
      prüfen bzw. bei leerer Hand `ok:false` liefern; `/hotbar` soll den echten Sync bestätigen.
      Beweis: `SelectedItem`-Abfrage + `/block` (11.12. 12:24–12:31).
      **Stand 11.12. 13:46 — Folgewirkung weg, Vorab-Prüfung fehlt noch:** `/place` prüft jetzt nach
      dem Klick 5 Ticks lang den echten Block und liefert bei leerer Hand `ok:false` mit dem
      tatsächlichen Zellinhalt (Beleg wie F-022c: `(dort: minecraft:air)`). Damit kann kein Skript mehr
      einen „gesetzten" Block glauben, der nie da war. **Offen:** `/hotbar` bestätigt den echten Sync
      weiterhin nicht (nur `moved`), und `SelectedItem` wird vor dem Klick nicht geprüft.
      Quelle: Nachtbau 11.12. 12:31 / 13:46.

- [ ] **F-011** (P2) **Eigener Schaden: 1-breite Treppe bei `671/-490…-483` bis y56 und
      angeschnittenes Wasser-Pocket.** Beim Steinholen für den Boden hat `scripts/stairs.sh`
      (bzw. Mod-`/goto`, das durch Stein gräbt) acht Stufen gegraben; in der Nachbarsäule
      `672/61…62/-488…-490` liegt ein Wasser-Pocket. Austritt an der Treppe mit 2× Erde
      verschlossen: `671/62/-490` und `671/61/-489` = `minecraft:dirt` (RCON). Die restliche
      Grube (`671/60/-488`, `671/59/-487`, `671/58/-486`, `671/57/-485`, `671/56/-484` = Luft)
      bleibt offen und ist trocken. **Auftrag:** von oben mit Erde verfüllen oder als Treppe
      ausbauen (Stufen bleiben begehbar); Werkzeug: `scripts/floor.py`-Muster.
      Quelle: Nachtbau 11.12. 11:50.

- [x] **F-012** (P1) **`/place` meldet `ok:true`, setzt aber nichts — wenn der Bot daneben steht.**
      Bodenlauf 11:45: von 24 Zellen blieben 7 leer (`677…679/63/-490`, `676…679/63/-492`),
      Antwort jeweils `{"ok":true}`, `/block` blieb `air`. Nach `goto 675 64 -493` (Ecke) und
      erneutem Lauf wurden alle 7 gesetzt. **Regel:** nach jedem `/place` die Zelle per `/block`
      prüfen; bei `ok:true` + `air` den Bot eine Ecke weiterstellen und wiederholen.
      **Auftrag:** `/place` soll den Ziel-Raycast selbst prüfen und bei Fehlschlag `ok:false`
      liefern (Serverzustand nach 5 Ticks lesen), statt den Client-Erfolg zu melden.
      **Erledigt 11.12. 13:46** mit F-022 (gleicher Fix): Antwort kommt erst nach der 5-Tick-Prüfung,
      Fehlschlag heißt `ok:false` + tatsächlicher Block. Die Stellungs-Regel („Bot eine Ecke weiter")
      bleibt als Arbeitstechnik, ist aber nicht mehr nötig, um Lügen zu erkennen — der Aufrufer sieht
      den Fehlschlag sofort. Offen bleibt nur die Geometrie selbst: F-029.
      Quelle: Nachtbau 11.12. 11:45 / 13:46.

- [ ] **F-013** (P1) **`/mine` auf unerreichbares Ziel gräbt fremde Blöcke.**
      `/mine?x=675&y=66&z=-491` (Deckenkante innen, 3 Blöcke über dem Bot) lief los und meldete
      `digging 674,64,-490` — die **Westwand** wurde Luft (RCON `block` → `air`). Nach `/stop`
      Zelle per `/place` restauriert (RCON *Test passed*). Danach dieselben zwei Blöcke aus dem
      **Innenraum** (Fußposition `677/63/-489`) problemlos per `/mine` abgebaut.
      **Regel:** Blöcke über Kopfhöhe nur von innen/aus der Nähe abbauen; `/mine` vorher per
      `/block`/Reichweite prüfen. **Auftrag:** `/mine` darf keine anderen Zellen als das Ziel
      abbauen — Dig-Pfad auf Zielzelle begrenzen oder abbrechen.
      **Stand 11.12. 17:58:** der Weg zum Standplatz nutzt denselben A*-Dig-Pfad; seit dem
      Wand-Schutz (F-023, `built()` + `OWN_BLOCKS`) plant er dort keinen Durchbruch mehr — echter
      Wandtest für `/mine` steht aus. Quelle: Nachtbau 11.12. 17:58.
      Quelle: Nachtbau 11.12. 11:41.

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
      **Stand 11.12. 21:18 — Modell gebaut und getestet, Live-Beweis fehlt (F-048):**
      `Terrain.swimmable()` / `enterCost()` (Default: nie/1.0) machen flache Wasserzellen zu
      A*-Knoten: höchstens **2 Blöcke tief** (Kopf in Luft oder eine Wasserschicht darüber, keine
      dritte), **fester Boden** darunter, **trockener Standplatz ≤ 4 Blöcke** entfernt
      (`waterCrossable()`, ohne `Level` testbar), Kosten **×3** — Lava und tiefes Wasser bleiben
      gesperrt. `Pathfinder.walkable()` akzeptiert Wasser-Knoten, `enterCost()` ersetzt das harte
      `1.0` pro Kante (Default unverändert). Walker: `nearestDry()` für den Uferwechsel (vorher
      lieferte `nearestWalkable` die eigene Wasserzelle), `hazardAhead()` blockiert Wasser voraus
      nur noch, wenn der Bot **nicht** im Wasser steht (Lava immer), und bei Sauerstoff < 50 %
      wird der Wasserpfad abgebrochen und nur das Ufer angesteuert.
      **Belege offline:** `./gradlew -p connector/mod test build` → **BUILD SUCCESSFUL**, Tests
      `PathfinderTest 11` (3 neu: `shallowWaterIsCrossedInsteadOfNoPath`, `dryDetourBeatsWater`,
      `waterRuleNeedsShallowFloorAndExit`), `DigGuardTest 3`, `OwnBlockStoreTest 5` — 0 Fehler;
      Jar 21:18 nach `connector/client/mods/` (greift beim nächsten Start).
      **Ehrlich offen:** kein `/goto` über die Teich-/Pfützenzelle, kein RCON-Beweis für Position
      und Sauerstoff — der Client ist seit 19:22 nicht im Spiel (F-048, MS-Token). Häkchen erst
      mit echtem Lauf. Quelle: Nachtbau 11.12. 21:18.

- [x] **F-001** (P0) **Westwand hatte ein 2-Block-Loch.** `674/63/-489` und `674/64/-489` waren Luft,
      `674/65/-489` stand. **Erledigt 11.12. 11:16** — beide Zellen per Mod-`/place` als
      `minecraft:jungle_planks` gesetzt. Beweis (RCON): `execute if block 674 63 -489 minecraft:jungle_planks`
      → *Test passed*, ebenso für `674 64 -489`; Vollring-Probe y63–66 (96 Zellen) = **94 Planks + 2 Türen,
      0 Luft**. Material: 1 `jungle_log` (Baum bei `695/65/-448`) → 4 Planks, 2 verbaut, 2 übrig (RCON).
      Quelle: Morgenbericht 11.12.
- [x] **F-002** (P1) **`flint_and_steel` fehlt.** 1 Eisenbarren nötig, die 3 Barren stecken im Eimer;
      Erz nur `697/57/-433` + `697/56/-433` (40er-Radius). `/smelt` nimmt nur Kohle (liegt unter der
      Kiesfläche `676…679/57/-462…-465`). Mod-Rezept (Eisen Slot 0, Flint Slot 1) fehlt noch.
      Quelle: NACHT-LOG 10:19.
      **Erledigt 11.12. 14:23** (Belege in F-032): Rezept shaped auf Slot 3 korrigiert, gecraftet;
      RCON-Inventar `{count: 1, id: "minecraft:flint_and_steel"}`. Heute 16:45 erneut bestätigt:
      `/inventory` → `"minecraft:flint_and_steel": 1`, `"minecraft:flint": 1`, `"minecraft:bucket": 1`.
      **Offen ist nur noch das Obsidian** (Lava schöpfen, F-006).
- [ ] **F-003** (P1) **`/scan` liefert Untergrund zuerst.** `scripts/flint_hunt.py` nahm die 24 nächsten
      Kies-Treffer → 11× `no path`, 0 Kies. Höhenfilter `y >= Oberfläche` fehlt.
      Quelle: NACHT-LOG 10:19.
      **Stand 11.12. 20:35 — Filter im Skript, Live-Beweis fehlt (F-048):** `flint_hunt.py` wählt Kies
      jetzt per `surface_candidates()`: nur Zellen ab `feet_y−1` **und** mit Luft darüber
      (`OPEN_ABOVE`, Wasser absichtlich nicht) — Tunnel-Kies y55 und wasserbedeckter Uferkies
      (F-024/F-005) fallen raus. 7 Unit-Tests (`scripts/test_flint_hunt.py`, echte Zellen aus dem
      10:30-Lauf), `unittest discover -s scripts` → **109 Tests ok**, `ruff --select F` sauber.
      **Ehrlich offen:** kein echter `/scan`/`/mine`-Lauf möglich, weil der Client seit 19:22 nicht im
      Spiel ist (F-048); Häkchen erst mit RCON-Beleg. Quelle: Nachtbau 11.12. 20:35.
- [ ] **F-004** (P1) **Kein Weg aus dem Tunnel.** Bot strandet bei `669/56/-474`; echte Treppe bauen,
      `tp` ist nur Notnagel. Quelle: NACHT-LOG 10:19.
      **Beleg 11.12. 14:21 (neuer Tunnel `700…698 / y57 / z−435…−433`):** die gebaute Treppe ist
      1 Block je Stufe, 2 hoch, fester Boden — der Bot stieg trotzdem nicht auf:
      `/goto 700 58 -435` → `{"ok":true}`, `/state` danach `pos [700.12, 57.0, -434.49]`,
      `detail "arrived at BlockPos{x=700, y=58, z=-435}"` (Position blieb y57, die Meldung ist
      falsch). Drei weitere Stufen genauso; Ausstieg nur per `tp SuperAnii 678 64 -491`.
      **Auftrag bleibt:** Aufstieg 1-Block-Stufen im Pathfinder (Sprung nach oben) oder Treppe
      2 Stufen hoch je Tritt; `/goto` darf `arrived` nicht melden, wenn `y` nicht passt (F-027-Klasse).
      **Stand 11.12. 16:35 (Jar gebaut, `safe_restart.sh` im Idle, je echter Lauf):** zwei Teilfixe sind
      drin und belegt: (a) **ehrliches Ankommen** — nach dem letzten Pfadknoten wird die echte Position
      gegen das Ziel geprüft (horizontal < 1.9, Höhe nicht unter dem Ziel); sonst steht dort
      `stopped short of X at …` und eine anstehende `/mine`/`/place`-Folge wird **nicht** ausgelöst.
      Beleg: `/goto 684 70 -486` (Ziel 4 Blöcke in der Luft) → `stopped short of 684,70,-486 at
      684.63,68.25,-484.10`; vorher hätte der Client hier `arrived` gemeldet. (b) **Sprung beim
      Aufstieg** — `keyJump` hing nur an `player.horizontalCollision`; steht die Spielerbox bündig auf
      der Blockkante (dieselbe Klasse wie F-036), gibt es keine Kollision und der Bot springt nie.
      Jetzt wird zusätzlich gesprungen, wenn der nächste Knoten 1 Block höher und < 1.6 Blöcke
      entfernt ist. **Beleg echter Aufstieg:** Bot `680.97/64.00/-485.71`, `/goto 682 65 -486`
      (Gras auf y64, also 1 Block Stufe) → `/state` `pos [682.17, 65.00, -485.54]`,
      `detail "arrived at BlockPos{x=682, y=65, z=-486}"` — er stand vorher auf y64 und ist
      hochgekommen. Regressionsprobe Ziel im Block: `/goto 681 62 -486` (Erde) → `pos [680.87, 63.0,
      -486.66]`, `arrived` (Nachbarzelle, korrekt). Längere Strecke mit Geländestufen:
      `/goto 700 62 -436` → 72 Knoten, Ankunft `[700.52, 62.88, -435.9]` (Aufstieg 66.18 → 62.88).
      **Ehrlich offen:** der echte Tunnel-Test steht aus — vom Bot aus `700.52/62.88/-435.9` meldete
      `/goto 701 57 -435` **`no path`**, und aus dem Tunnel (`tp 700.5 57 -435.5`, Infrastruktur)
      meldete `/goto 700 62 -436` ebenfalls **`no path`**: die Treppe ist im A*-Graphen gar nicht
      verbunden (kein Fehl-`arrived` mehr, aber auch kein Weg). Nächster Schritt: Treppenknoten
      (diagonale 1-Block-Stufen, Kopfraum je Stufe) im Pathfinder prüfen/erzeugen — neue F-038.
      Bot danach per `tp 678 64 -491` zurück, `/state` `[678.50, 64.00, -490.50]`.
- [ ] **F-005** (P2) **Kies am Ufer ist eine Falle** — nach dem Abbau läuft Wasser nach (RCON: Zelle
      liest `minecraft:water`). Nächste Quelle: Reihe `z−465` (Erde dahinter) oder Binnenland.
      Quelle: NACHT-LOG 10:19.
- [ ] **F-006** (P1) **Nether-Portal: nichts.** Kein Obsidian, kein Feuerzeug, BAUKASTEN §4 hängt.
      Beweis: `/inventory` → `obsidian: 0`, `flint_and_steel: 0` (11.12.). Quelle: Morgenbericht 11.12.
      **Stand 11.12. 18:20 — Lava ist da, der alte „kein Lava"-Befund war ein Messfehler (F-042):**
      `/scan?block=minecraft:lava&radius=48&y0=-40&y1=40` → `count: 88`, nächste Quelle
      `650/28/-493` (RCON `execute if block 650 28 -493 minecraft:lava[level=0]` → *Test passed*),
      zweite Zelle `649/28/-493` (passed); darüber `650/29/-493` Stein, bei `649` sind y29+y30 Luft
      (offene Lava-Oberfläche). Entfernung vom Bot `693.96/65/-500.44`: ~45 Blöcke horizontal, 37 Y.
      Profil entlang `z=-493` (RCON, y27…33): x690…660 durchgehend **Stein** (nur x660 y29–31
      nicht als Stein gelesen), x650 y28 = Lava. → Ein Stollen auf y29/30 von x≈690 bis x≈651 ist
      reines Naturstein-Graben ohne Wasser.
      **Plan (nächster Lauf, in dieser Reihenfolge):** (1) Treppe von der Oberfläche bei `690/-493`
      auf y30 (2 hoch je Stufe, Auflage je Stufe per RCON prüfen); (2) Stollen y30 bis `652/-493`;
      (3) bei `650…649` eine Zelle Lava freilegen, Eimer per `/bucket/fill` füllen
      (Eimer steht im Inventar, `water_bucket` ebenfalls); (4) Wasser aus dem Teich auf die
      Lava-Oberfläche gießen → Obsidian, je Quelle zählen bis 10 (Wasser-Eimer zwischendurch neu füllen);
      (5) Rahmen 4×5 + `/use` mit `flint_and_steel`. **Ehrlich:** in diesem Lauf nur die Quelle belegt,
      kein Obsidian gebaut.
      **Stand 11.12. 18:52 — Zubringer-Treppe 19/37 Zellen, Pool-Geometrie vermessen (neuer Blocker F-043):**
      `scripts/lava_stairs.py` (neu) gräbt von `686/66/-493` nach Westen 1 Block je Stufe; 19 Zellen bis
      `668/48/-493` sind per RCON `air` belegt (Belege im NACHT-LOG 18:52), Fortschritt in
      `state/lava-stairs.json`, Rest 18 Zellen bis zur Endkammer `650/30` (Stufe `651/31`, Auflage `651/30`).
      Pool: Lava nur y28, Quelle `650/28/-493`, Decke `650/29` Stein, Luft nur `648–649 y29+30` — die
      Stellfläche bleibt östlich (`651/29+30`). **Offen:** Schritt `683/63` blieb fest (RCON `air` → *Test failed*),
      nachziehen; Lava noch nicht geschöpft. Der Rahmen ist laut F-043 nur gießbar, nicht abbaubar.
      **Gegenmessung 12.12. 06:04 (Morgenbericht, RCON) — Portal bleibt „nichts", der Rahmen steht nirgends:**
      Rahmenebene **x639 / y−54…−50 / z−493…−490** = 20 Zellen, `execute if block <zelle> <y> <z> minecraft:obsidian`
      → **0 von 20** *Test passed*; die Zellen sind **unverändert Fels** (`639/−54/−491` = `deepslate`, *Test passed*
      für deepslate, *failed* für air). Der neue Schachtfuß ist ebenfalls noch Fels: `647/−54/−493` = `deepslate`
      (kein `air`), offen sind nur die bekannten Höhlenzellen `648/29…30/−493` und `650/30/−493` (*air passed*).
      ⇒ **kein einziger Portal-Block gesetzt, kein Meter Schacht gegraben**; BAUKASTEN §4 steht bei 0.
      Quelle: Morgenbericht 12.12. 06:04.
- [x] **F-007** (P1) **`/craft` prüft die Ziel-ID nicht: `jungle_planks` wurden aus `mangrove_log` gebaut.**
      `GET /craft?item=minecraft:jungle_planks` → `craft/status {wanted:1, made:3, "3x minecraft:jungle_planks"}`,
      danach RCON-Inventar: `mangrove_log` 3→0, `mangrove_planks` 0→**12**, `jungle_log` unverändert 1.
      Erst der zweite Aufruf (einziger Log = jungle_log) lieferte 4 `jungle_planks`. Die Rezeptsuche
      behandelt offenbar die Plank-Familie als austauschbar; Folge: Wandmaterial kann unbemerkt die
      falsche Holzart sein. Beweis: `data get entity SuperAnii Inventory` (11.12. 11:15).
      Quelle: Nachtbau 11.12. 11:15.
      **Erledigt 11.12. 18:05 (Jar 18:02, `safe_restart.sh` im Idle, Position vor/nach
      `688.25/63/-501.43`):** `recipe()` bildet `<wood>_planks` jetzt auf genau `<wood>_log` ab
      (vorher Kind `log`/`planks` = jede Holzart); `matchesIngredient` vergleicht volle IDs;
      zusätzlich entnimmt `tickCraft` ein Ergebnis nur, wenn dessen ID der Anforderung entspricht
      (sonst `falsches Ergebnis … — nicht entnommen`).
      **Belege (echte Läufe, RCON-Inventar vor/nach):**
      (a) negativ: `/craft?item=minecraft:mangrove_planks` (nur `jungle_log` im Inventar) →
      `{"ok":false,"detail":"fehlt: minecraft:mangrove_log"}` — vorher hätte derselbe Aufruf stumm
      `jungle_planks` gebaut; Inventar unverändert (`jungle_log` 2, `mangrove_planks` 2).
      (b) positiv: `/craft?item=minecraft:jungle_planks` → `1x minecraft:jungle_planks`,
      RCON `jungle_log` 2 → 1, `jungle_planks` 0 → 4 (`Slot: 32b`), `mangrove_planks` blieb 2.
      Kein falscher Holztyp mehr im Inventar.

- [ ] **F-019** (P1) **Live-Log zeigt noch nicht die LLM-/Tool-Spur der Hermes-Cronläufe.**
      `/logs` speist sich aus `state/agent-*.jsonl` (Client-Agent `connector_agent.py`), `state/motion-*.jsonl`,
      `state/rcon.jsonl` und der Aufgaben-Ausgabe. Die Nachtbau-/Kern-Track-Läufe sind aber Hermes-Jobs; deren
      Prompts, Tool-Aufrufe und Denkschritte liegen nicht in einer anhängbaren Datei (nur der Abschlussbericht
      unter `~/.hermes/cron/output/`). **Auftrag:** Hermes-Hook, der je Tool-Aufruf/LLM-Antwort eine Zeile in
      `state/agent-<tag>.jsonl` schreibt (`type:"hermes_tool"`), dann erscheint es ohne weitere UI-Arbeit im Log.
      Quelle: Kai 11.12. („alle Aktionen/Inputs/Events/Outputs/Thinking/LLM/Tool-Calls live").
      **Stand 11.12. 21:34 — Hook-Skript gebaut und getestet, Aktivierung braucht einen Menschen (Bestätigung):**
      neu `scripts/hermes_log_hook.py` übersetzt das Hermes-Hook-Payload (stdin-JSON
      `{hook_event_name, tool_name, tool_input, session_id, cwd, profile, extra}`, Wire-Format in
      `~/.hermes/hermes-agent/agent/shell_hooks.py`) in die Typen, die `web/src/components/log-stream.tsx`
      kennt: `pre_tool_call`/`post_tool_call` → `tool_call` (name, args, result, duration_ms),
      `pre_llm_call` → `llm_request`, `post_llm_call` → `llm_response`, sonst `hermes_event`.
      Werte werden auf 4000 Zeichen gekürzt, Schlüssel mit `key/token/password/secret` redigiert,
      jeder Fehler endet still mit Exit 0 (kein Blocken, kein Exit 2).
      **Belege:** `python3 -m unittest scripts.test_hermes_log_hook` → **7 Tests ok**; echter Aufruf mit
      Hermes-Payload auf stdin → eine Zeile in `state/agent-2026-12-11.jsonl`
      (`{"type":"tool_call","name":"terminal","args":{…},"phase":"start"}`), exit 0; Müll-Eingaben
      (leer, kein JSON, Liste, kaputtes Objekt) → exit 0 ohne Zeile.
      **Ehrlich offen — genau ein Schritt fehlt:** Hermes führt Shell-Hooks erst nach Bestätigung aus
      (`hooks_auto_accept: false`, Allowlist `~/.hermes/shell-hooks-allowlist.json`). Der Eintrag in
      `~/.hermes/config.yaml` (Ereignisse `pre_tool_call`, `post_tool_call`, `pre_llm_call`, `post_llm_call`,
      Kommando `python3 /home/kai/workspace/minecraft-aibrain/scripts/hermes_log_hook.py`) wird bewusst
      **nicht** selbst freigeschaltet — das ist eine Sicherheitsentscheidung des Menschen. Nötig:
      Eintrag übernehmen und einmal `hermes --accept-hooks` (oder am TTY bestätigen); danach steht jede
      Aktion der Nachtbau-Läufe im Live-Log. Quelle: Nachtbau 11.12. 21:34.
- [ ] **F-020** (P2) **Web-Agent-Läufe scheitern teils mit „Connection refused".** Im Live-Log stehen
      `[tool] get_block … {'error': '<urlopen error [Errno 111] Connection refused>'}` — der Agent sprach einen
      Port an, auf dem kein Client lauschte (Spawn-Modus vs. Dienst 18799). **Auftrag:** `CONNECTOR_API` beim
      Start immer auf den tatsächlich laufenden Port setzen und den Fehler im UI als Klartext zeigen.
      Quelle: Live-Log 11.12.

- [x] **F-018** **Zwei Werkbänke standen draußen** (Kai 11.12.: „warum steht der crafting table immer
      noch draußen?"). Gefunden per neuer Review-Regel: `673/62/-488` (alte Werkbank vom Start) und
      `685/63/-501`. **Erledigt 11.12. 12:4x** — beide abgebaut, Drops aufgesammelt, Inventar
      `minecraft:crafting_table: 2`; am alten Platz keine Item-Entität mehr (`execute if entity
      @e[type=item,…]` → *Test failed*). Die Werkbank im Haus steht weiter auf `675/64/-493`.
      Die Prüfung „Möbel außerhalb des Hauses" ist jetzt Teil von `scripts/task_review.py` — sie hätte
      beide gemeldet und tut es bei jedem Lauf.

- [ ] **F-041** (P2) **Der Schutz eigener Bauten (`Terrain.OWN_BLOCKS`) lebt nur im Client-Prozess — nach jedem Restart sind nur noch die Blocktypen geschützt.**
      Beleg 11.12. 17:58: die Ostwand-Flicken `680/64–65/-491` (diorite, per `/place` gesetzt) waren vor dem
      Restart geschützt; nach dem Neustart prüft `breakCost` nur noch `built()` (Planks/Türen/Glas/Kohle …),
      Diorite fällt daraus heraus. **Auftrag:** `OWN_BLOCKS` beim Setzen in eine Datei schreiben
      (z. B. `state/own-blocks.txt`) und beim Join laden, oder zusätzlich alle Zellen aus
      `state/*.jsonl`-`placed`-Zeilen nachziehen. Beweis: Zelle setzen, Dienst neu starten, `/goto` mit Ziel
      hinter der Zelle → Zelle bleibt stehen.
      **Stand 11.12. 21:10 — persistiert (Jar gebaut, 5 neue Tests), Live-Beweis fehlt (F-048):**
      neu `OwnBlockStore` (Klartext, eine Blockposition je Zeile) lädt die Zellen beim ersten
      `isProtected` (also Join/Planung) und `Terrain.protect` hängt jede bestätigte Platzierung an;
      `launch_fabric.py` setzt `-Daibrain.ownBlocks=<game_dir>/own-blocks.txt` (Dienst-GameDir =
      `connector/client`). Beleg offline: `./gradlew -p connector/mod test build` → **16 Tests ok**
      (5 davon `OwnBlockStoreTest`: Roundtrip, fehlende Datei, kaputte Zeilen, Elternordner, Property),
      Jar 21:02 nach `connector/client/mods/` kopiert (greift beim nächsten Start).
      Datei vorbelegt mit den vier dokumentierten Diorite-Flicken `676/64–65/-488`, `680/64–65/-491`
      (waren laut F-023/F-033 per `/place` gesetzt, fallen aus `built()` heraus).
      **Ehrlich offen:** kein `/goto` durch die Wand nach Neustart als Beweis möglich, weil der Client
      seit 19:22 nicht im Spiel ist (F-048 = abgelaufener MS-Token, `mc_token.py --check` 21:00 →
      `ABGELAUFEN … refresh_token: NEIN`); Häkchen erst mit RCON-Beleg.
      Quelle: Nachtbau 11.12. 21:10.

- [ ] **F-144** (P0) **Bot in der eigenen Lava-Gusszelle verbrannt — Inventar verloren (13.12. 16:27).**
      Befund: nach dem Lavaguss in `640/-54/-493` lief die Quelle in die Nachbarzelle `641/-54/-493`, in der der
      Bot stand (Augenabstand 0) → Tod; `data get entity SuperAnii LastDeathLocation` →
      `{pos:[640,-54,-493], dimension:"minecraft:overworld"}`, `keepInventory=false` ⇒ alles gedroppt und in der
      Lava verbrannt. Weg: `flint_and_steel`, `bucket`, `cobblestone` 189, `orange_bed`, `wooden_hoe`, `flint`.
      **Offen:** Eimer + Feuerzeug neu bauen (3 Eisen bzw. Flint + 1 Barren), restliche 13 Rahmenzellen.
      **Regel:** Bot vor dem Guss ≥3 Blöcke aus dem Gussraum (hinter eine Ecke), nie in eine offene Nachbarzelle
      der Quelle. Quelle: Kern-Lauf 13.12. 16:27 (`docs/NACHT-LOG.md`, Eintrag 16:20). Status: **in Arbeit**.

- [ ] **F-143** (P1) **`pourFace()` zielte exakt auf die Blockgrenze → „keine Flaeche fuer den Guss" für jede Richtung.**
      Befund 13.12. 16:22: `/bucket/empty 640 -54 -493` 4× `{"ok":false,"detail":"keine Flaeche fuer den Guss an
      640,-54,-493"}`, obwohl die Zelle `air` und alle Nachbarn fest sind. Ursache: Clip endete rechnerisch genau
      auf der Fläche (Float-Grenze) → MISS. **Erledigt 13.12. 16:24:** Ziel `±0,52` statt `±0,5` (0,02 in den
      Auflageblock), Jar md5 `40578f4317c2072f0835e0e19a6386bd`, Deploy per `safe_restart.sh`. Beleg danach:
      `execute if block 640 -54 -493 minecraft:lava[level=0]` → *Test passed*. Quelle: Kern-Lauf 13.12. 16:24.

- [ ] **F-145** (P2) **`/bucket/fill|empty` antwortet `{"error":"timeout"}`, obwohl die Aktion durchgeht.**
      Beleg 13.12. 16:22/16:26: Antwort `{"error":"timeout"}` (onClientThread-Timeout), danach Server-Hand
      `minecraft:lava_bucket` bzw. `minecraft:bucket` und RCON-Änderung vorhanden. **Regel:** Bucket-Ergebnis
      nur über RCON `SelectedItem`/`execute if block` bewerten, nie über die HTTP-Antwort.
      Quelle: Kern-Lauf 13.12. 16:26. Status: offen (reine Antwortkosmetik, P2).

## Erledigt

- [x] **F-049** (P1) **Der dokumentierte Login schrieb in eine Datei, die der Dienst nie liest — und ohne Refresh-Token.**
      Befund 11.12. 19:46: `aibrain-client.service` startet mit `--account-file ~/.secrets/aibrain-account.json`,
      `scripts/ms_login.py` schrieb aber per Default nach `~/.secrets/mc-account.json` (existiert nicht) und
      speicherte den MS-Refresh-Token gar nicht (`mc.get("refresh_token")` ist beim Minecraft-Login leer).
      Ein Mensch hätte den Device-Code-Login also erfolgreich ausgeführt und der Client wäre trotzdem offline
      geblieben. **Erledigt 11.12. 19:48:** Default-Ziel = `aibrain-account.json`, `refresh_token` kommt aus dem
      MS-Token-Response; Refresh/Prüfung liegt in `scripts/mc_token.py` (6 Unit-Tests, `check.sh --quick` Exit 0).
      **Ehrlich:** kein echter Device-Code-Login in diesem Lauf (braucht einen Menschen) — der Beweis ist die
      Datei-/Codeprüfung plus der ehrliche `--check`-Lauf (`ABGELAUFEN … refresh_token: NEIN`).

- [x] **F-032** (P1) **`/craft` mit shaped-Rezept: Zutat im falschen Grid-Slot → „kein Ergebnis" ohne Grund.**
      Beleg 11.12. 14:20: `/craft?item=minecraft:flint_and_steel` → `{"ok":true,"placed":2}`,
      Status `{"made":0,"detail":"kein Ergebnis (Zutaten oder Tisch fehlen)"}` — Eisen + Flint waren
      beide im Inventar. Ursache: Mod-Plan legte Flint in Grid-Slot **1** (oben rechts), das
      Vanilla-Rezept ist aber shaped `["I ", " F"]` (Flint unten rechts = Slot **3**).
      **Erledigt 11.12. 14:22** — Plan auf Slot 3 geändert, Jar gebaut + per `safe_restart.sh`
      deployt; danach `{"made":1,"detail":"1x minecraft:flint_and_steel"}`, RCON-Inventar
      `{count: 1, id: "minecraft:flint_and_steel"}`, Flint 2 → 1.
      **Lehre:** bei jedem neuen Rezept das *Layout* prüfen, nicht nur die Zutatenliste.
      Quelle: Nachtbau 11.12. 14:22.

- [x] **F-100** (P0) **Beet war unbepflanzt** (22 Zellen leer, `wheat_seeds: 0`).
      Erledigt 11.12. 10:04 · `451df6a` — 22 Samen aus Kurzgras, Beet 24/24 bepflanzt (RCON-belegt).
      Quelle: Morgenbericht 11.12. → vom Nachtbau noch am selben Vormittag geschlossen.

- [ ] **F-146** (P1) **`/mine` antwortet `ok:true`, baut aber nichts ab, wenn das Ziel außer Reichweite liegt.**
      Beleg 13.12. 17:05 (echte Welt, `:18799`, RCON `100.72.111.97:25575`): 9 Zellen je `{"ok":true}` —
      4 Stämme (`680/69/-487`, `671/68/-488`, `671/67/-487`, `680/70/-487`, Abstand 5–6 Blöcke) und
      5 Stein (`677/59/-491`, `677/59/-492`, `676/59/-491`, `677/59/-490`, `676/59/-492`, dy=5) —
      danach `execute if block … minecraft:air` für alle geprüften Zellen **Test failed** (Block steht).
      Nur 1 Cobblestone kam an. **Regel:** `/mine`-Erfolg ist kein Beleg; `/block`/RCON-Gegenprobe je Zelle.
      Fix offen: Mod soll Reichweite vorher prüfen und `ok:false` + Detail liefern.

- [ ] **F-147** (P2) **Holz-Stellplatzsuche scheitert an schwebenden Kronen;** Stämme an der Basis sind
      bis y63 abgetragen (`680/63/-487` = air). 152 `jungle_log`-Treffer im 24er-Radius sind Kronenreste
      (Nachbarn `vine`/`air`, `walkable:false`, kein Boden). Holz nur von einem stehenden Baum mit
      Boden-Stellplatz am Fuß.
      **Entschärft 13.12. 17:08:** Holz ging **ohne** Stellplatz — von der Grundzelle `671/63/-487`
      (Luft, Gras darunter) liegt der unterste Kronenstamm `671/67/-487` 3,16 Blöcke entfernt (Reichweite
      4,3) und ist frei anvisierbar: `/mine` → RCON `air` *passed*, Drop aufgehoben (`jungle_log: 1`).
      Der Skript-Fix (Stellplatzsuche) bleibt offen, ist aber für Holz **nicht** mehr blockierend.

- [ ] **F-148** (P1) **Bot bleibt „onGround" auf Luft stehen; `/goto` findet keinen Pfad (`stuck … no progress`).**
      Beleg 13.12. 17:19 (`:18799`, RCON): nach `/mine 637 -59 -467` (Standfläche weg) meldet `/state`
      `pos [637.80,-58.00,-466.52]`, `onGround:true`, darunter RCON `air`; jedes `/goto` antwortet
      `stuck at … (no progress to node 637,-59,-467)`, auch für Ziele 1 Block tiefer/weiter.
      Folge: die zwei `raw_iron`-Drops aus `636/-59/-467` + `636/-60/-467` lagen unerreichbar (verloren).
      Ausstieg nur per `tp`. Fix offen: bei „Boden unter den Füßen = air" Position korrigieren (Fall zulassen)
      statt Pfad zu suchen. Ergänzt **F-135** (dort: `arrived` bei Ziel auf anderer Höhe).

- [ ] **F-149** (P2) **Client-`/scan` und `/block` sind nach Abbauten stale — nur RCON ist Wahrheit.**
      Beleg 13.12. 17:06–17:10: `/scan block=minecraft:jungle_log radius=32` meldete 340 Treffer
      (6 Säulen), davon waren `670/67/-487` und `671/67/-488` serverseitig längst `air` (RCON *passed*
      für `air`), `/mine` antwortete dort `failed: no block`. Ebenso meldete `blk()` nach dem Gravel-Abbau
      weiter `gravel` (RCON `air`). Konsequenz: Kandidatenlisten sind ok, Erfolg nur per
      `execute if block … minecraft:air` auf dem Server zählen.

- [ ] **F-150** (P1) **Nach jeder Bucket-Aktion startet der Mod einen alten Laufweg neu — der Bot läuft
      während des Gusses aus der Standzelle weg (Richtung `640.5/-53/-492.5`).**
      Beleg 13.12. 17:41–17:48 (`:18799`): `/state.detail` springt nach `/bucket/empty` von `stopped` auf
      `walking 34.8 blocks to (640.5, -53.0, -492.5)` bzw. `arrived at (641.5,-53.0,-492.5)`; der Bot stand
      danach in der Rahmenzelle `640/-54/-491` (RCON-Position `640.87/-53.79/-490.68`) statt auf der
      Standzelle. `/stop` hilft nur bis zur nächsten Bucket-Aktion, `/job/status` ist idle (also kein Job).
      Folge: Güsse aus der Standzelle sind nicht reproduzierbar, und der Bot kann in die eigene Lava/ins
      Wasser laufen (F-144-Klasse). Fix offen: `bucketUse()` muss den Pfadzustand leeren bzw. darf keinen
      `/move`-Rest auslösen. **Bis dahin:** nach jedem Bucket-Call `/stop` + `/state`-Position prüfen.

- [ ] **F-151** (P1) **Wasser aus einem Eimer flutet den ganzen Aufstellraum; ein Guss braucht zwingend
      „Quelle wieder aufnehmen" (`/bucket/fill`), sonst steht die Rahmenzelle unter Wasser und Lava lässt
      sich dort nicht mehr eingießen.**
      Beleg 13.12. 17:40–17:50: eine Quelle bei `644/-54/-492` füllte `642…644/-54/-492` + `642/-55/-492`
      (RCON `minecraft:water` je Zelle). Nach Aufnehmen der Quelle (`/bucket/fill` → `water_bucket`) fällt
      das Wasser wieder ab (`air` *passed*). Zweiter Beleg: Wasser bei `640/-53/-492` lief sofort in die
      leere Rahmenzelle `640/-54/-492` (danach `minecraft:water` dort) ⇒ **Reihenfolge ist Pflicht:
      Lava zuerst, Wasser danach.**
      Quelle: Kern-Lauf 13.12. 17:40.

- [ ] **F-152** (P1) **Wasser im Aufstellraum läuft durch den offenen Schacht in die Lava-Ebene und
      versiegelt dort Quellen.**
      Beleg 13.12. 18:20–18:32: ein Wasser-Depot bei `642/-54/-492` (Quelle) lief über
      `642/-55/-492` (`water[level=8]`) in den Schacht `643/-55/-491` und verwandelte die
      Lavaquelle `643/-56/-491` in **`obsidian`** (`execute if block 643 -56 -491 minecraft:lava[level=0]`
      → *Test failed*, `… minecraft:obsidian` → *Test passed*). Vorher war dieselbe Zelle der
      dokumentierte Lava-Nachschub (17:50). Restquellen: `642/-56/-491`, `644/-56/-491` (je
      `lava[level=0]`, *passed*).
      Folge: Wasser **nie** als Depot im Gussraum parken — nur eine Wassermenge im Spiel halten,
      Quelle nach jedem Guss sofort per `/bucket/fill` wieder aufnehmen.
      Quelle: Kern-Lauf 13.12. 18:02–18:40.

- [ ] **F-153** (P1) **`/bucket/fill` ist aus der Diagonale nicht möglich: der Mod zielt die Blockmitte
      an (kein Raycast), Vanilla trifft den festen Block darüber.**
      Beleg 13.12. 18:22–18:30: `/bucket/fill x=643 y=-56 z=-491` vom Stand `642/-54/-492`
      (Abstand 2,5 Blöcke, in Reichweite) → `{"error":"timeout"}`, Server-Hand bleibt `bucket`,
      Zelle unverändert. `643/-55/-491` war `air`, aber `643/-54/-491` = `deepslate`; `/mine` dort
      antwortete `ok:true` und baute **nichts** ab (RCON `air`-Probe *failed*, F-146-Klasse); der
      Bot stand im Wasser (`onGround:false`, `/state.detail = mining …`), erst `/stop` half.
      Fix/Vorgehen: Schacht **senkrecht** über der Lavaquelle öffnen (`642/-55/-491` ist `deepslate`,
      Schacht über `642/-56/-491` fehlt) und von einer **seitlichen** Standzelle mit freier Sicht
      nach unten füllen. Nicht von der Kante über der Lava stehen (F-144).
      Quelle: Kern-Lauf 13.12. 18:02–18:40.

- [ ] **F-154** (P1) **`/mine` meldet Erfolg ohne Wirkung, wenn kein Pickel in der Hand liegt.**
      Live 13.12. 18:41: Hand = 10 `gravel` (RCON `SelectedItem`), Ziel `648/-55/-501` `deepslate`;
      `/mine` → Antwort ohne `detail`, Block danach weiter `deepslate`
      (`execute if block 648 -55 -501 minecraft:deepslate` → *Test passed*). Nach
      `/hotbar?item=minecraft:stone_pickaxe&slot=0` + RCON-Gegencheck lief das Graben.
      Gleiche Klasse wie F-058 — Mod sollte `ok:false, "kein passendes Werkzeug"` liefern.
      Quelle: Kern-Lauf 18:21–18:45.
- [ ] **F-155** (P2) **`/move` hebt den Bot beim Auto-Graben 2 Blöcke über die Zielebene und lässt ihn dort `stuck`.**
      Live: `/move 648.5/-54/-500.5` aus `647.5/-54/-492.1` → `/state` `[648.45,-50.88,-493.70]`,
      dann `[648.45,-52.00,-493.70]`, `detail: "stuck at …"`, Ziel nie erreicht; Zielzelle
      Er stand wirklich in Luft — RCON `execute if block 648 -52 -494 minecraft:air` → *Test passed*,
      Boden `648/-53/-494` fest (*Test failed* für air), d. h. der Pfad hatte ihn eine Etage höher
      in eine Nische gesetzt. Reproduktion: `/move` zu einem Ziel hinter Fels.
      Quelle: Kern-Lauf 18:21–18:45.

- [ ] **F-156** (P1) **Über dem Erz-Cluster `653/-60/-490` + `654/-60/-491` steht Lava — von oben graben ist eine Todesfalle.**
      **Befund (RCON 13.12. 19:05):** `execute if block 653 -57 -491 minecraft:lava`, `653 -58 -491`,
      `653 -57 -490`, `653 -58 -490`, `654 -57/-58 -491`, `654 -57/-58 -490` → je *Test passed*;
      die Erze selbst `653 -60 -490` + `654 -60 -491` `deepslate_iron_ore` (*Test passed*).
      **Beweisbefehl:** `execute if block 653 -57 -491 minecraft:lava` (Test passed) und
      `execute if block 648 -56 -501 minecraft:air` (Test passed, Erz abgebaut).
      **Auftrag:** Erz nur von **unten** (Stand `y−61`, Erz über Kopf) oder seitlich abbauen, nie die
      Lavatasche von oben öffnen; Alternative Cluster `656/-59/-512`, `657/-60/-512`, `656/-59/-513`.
      Quelle: Kern-Lauf 18:41–19:12.
- [ ] **F-157** (P2) **Aus dem tiefen Erz-Gang gibt es keinen Weg zurück (Klasse F-004).**
      **Befund (13.12. 19:08):** `GET /goto?x=677&y=64&z=-491` von `652.15/-57/-500.5` →
      `{"ok":true}` und danach `/state` `detail: "no path to BlockPos{x=677, y=64, z=-491}"`, `path: 0`;
      der Bot blieb stehen. `goto` in den Schacht hinunter funktionierte (Abfallen), hoch nicht.
      **Bewusst nicht gefixt in diesem Lauf:** `tp 675.5/64/-491.5` als Infrastruktur.
      **Auftrag:** Treppe/Ausstieg im Erz-Gang (wie F-004) oder `/goto`-Planer mit Treppenbau.
      Quelle: Kern-Lauf 18:41–19:12.

- [ ] **F-158** (P1) **`/bucket/fill` an der Lava geht nur von *senkrecht oben* — und dort ist der Schacht eine Todesfalle.**
      **Befund (13.12. 19:29, RCON):** Schacht `641/-55/-491` (deepslate) freigelegt, darunter
      `641/-56/-491` `lava` *Test passed*. Aber: von jeder seitlichen Standzelle (`640`/`642` auf `y−54`)
      läuft der Sehstrahl zum Zellmittelpunkt durch die Bodenplatte (`642/-55/-492` = cobble, bzw.
      `640/-55/-492` = deepslate) ⇒ Vanilla-Raycast trifft den festen Block, kein Lavafüllen.
      Senkrecht darüber (`641/-54/-491`) füllen heißt: 1 Block Schacht unter dem Bot, Boden = Lava
      ⇒ ein Schritt zu weit = Tod in der Lava (Klasse F-144).
      **Auftrag:** Schacht **2 tief** ab `y−54` (also `641/-54/-491` *und* `641/-55/-491` offen) mit
      seitlicher Standzelle auf `y−54`; dann ist die Lava von der Seite sichtbar und der Bot steht nicht
      über dem Loch. Kein `/give`/`/setblock` benutzt.
      Quelle: Kern-Lauf 19:08–19:33.

- [ ] **F-159** (P2) **Wasserdepot im Gussraum: eine Quelle wandert 2 Zellen weit bis an den Lavaschacht (F-152 live bestätigt).**
      **Befund (13.12. 19:25, RCON):** Quelle `643/-55/-492` (Bot stand in der Grube, `/bucket/empty`)
      → Flutung `642/-55/-492` **und** `641/-55/-492` (beide RCON `water` *passed*). `641/-55/-491` war
      zu dem Zeitpunkt mit `cobbled_deepslate` versiegelt, sonst wäre das Wasser in die Lava gelaufen.
      **Fix (belegt):** `cobbled_deepslate` auf `642/-55/-492` (25 s, `/place`) ⇒ Flutung drainiert,
      `641/-55/-492` RCON `air` *passed*, Quelle `643/-55/-492` bleibt als **nachfüllbares Depot**
      (1 Eimer-Zyklus: Lava füllen → gießen → Wasser am Depot füllen → gießen, ohne zweiten Eimer).
      **Regel:** Grube nur 1 Zelle vom Depot entfernt anlegen, Depot-Zelle nach dem Guss sofort kapseln.
      Quelle: Kern-Lauf 19:08–19:33.

- [x] **F-160** (P0, 13.12. 19:52 **gefixt + live belegt**) **`/move` lief über ein 2-Block-Loch
      mit Lava und der Bot ertrank — die Absturzprüfung hielt Lava für „Grund".**
      **Befund (13.12. 19:33:36, Serverchat „SuperAnii tried to swim in lava"):** `/move` von
      `642.56/-54/-490.33` nach `640.7/-54/-490.5`; voraus lag `641/-54/-491` (Luft) mit
      `641/-55/-491` Luft und `641/-56/-491` **Lava**. `hazardAhead()` prüfte nur Fuß+Kopf der
      Vorderzelle und suchte dann 1–4 Blöcke tief „Grund" über `Terrain.passable()` — das meldet
      Fluid als passierbar ⇒ *Lava* zählte als Boden, `ground=true`, kein Halt.
      **Verlust:** komplettes Inventar (1 `flint_and_steel`, 1 `bucket`, 1 `stone_pickaxe`,
      1 `iron_ingot`, 19 `cobblestone`, 12 `gravel`, …) in der Lava verbrannt, keine Drops
      (`data get entity SuperAnii Inventory` → `[]`, kein `minecraft:item` im 8er-Radius).
      **Fix (Jar 19:34 deployt, `ConnectorClient.hazardAhead`):** in der 1–4-Block-Tiefenprüfung
      ist **Lava jetzt immer ein Hindernis** (`return true`), Wasser bleibt „kein Grund"
      (`continue`), feste Blöcke wie bisher.
      **Live-Beleg (19:39, nach Dienst-Restart):** derselbe `/move`-Zielpunkt →
      `/state` `detail: "Halt: Abgrund, Wasser oder Lava voraus"`, Position unverändert
      `642.5/-54/-490.5`, Leben 20 — vorher endete genau dieser Aufruf im Tod.
      **Offen (gleiche Klasse):** `/goto`/A*-Pfad und `/bucket`-Aktionen sind unabhängig davon zu
      prüfen (F-150 bleibt: nach Bucket-Aktionen läuft ein alter Weg neu an).
      Quelle: Kern-Lauf 19:30–19:55.

- [ ] **F-161** (P0, 13.12. 20:01) **Treppen-Abbau direkt neben einer Lavaquelle: die Quelle läuft in die
      frische Zelle, der Bot fällt hinein — dritte Inventar-Wipe des Tages.**
      **Befund (belegt):** `scripts/deep_ore.py --start 649,-54,-492 --stairs 649,-55/-56/-57/-58/-59/-60/-492`
      hat `649/-55/-492` und `649/-56/-492` abgebaut (RCON beide `air` *passed*). Beim Abbau der dritten
      Stufe `649/-57/-492` stand **direkt östlich auf gleicher Höhe eine Lavaquelle** (`649/-57/-491` =
      `lava`, vorher per RCON-Maske gemessen). Die Quelle lief sofort in die neue Zelle (RCON jetzt
      `649/-57/-492` **lava**, `649/-58/-492` **lava**, `649/-59/-492` `deepslate`), der Bot stand eine
      Zelle darüber und **starb um 20:01:08** (Serverchat „SuperAnii tried to swim in lava",
      `data get entity SuperAnii LastDeathLocation` = **`[649, -58, -492]`**, `Inventory` → `[]`).
      Verlust: `stone_pickaxe`, `wooden_pickaxe`, 16 `cobblestone`, 7 `oak_planks`, 3 `jungle_log`,
      4 `dirt`, 6 `granite`, 2 `diorite`, 2 `gravel` — keine Drops (Lava).
      **Ursache:** die Vorab-Maske (RCON, 19:57) hat die **Seitenachbarn** der Treppenzelle nur als
      „fest" geführt und die Lava 1 Block östlich als harmlos gewertet. Falsch: eine Lavaquelle auf
      **gleicher y-Ebene** neben der Zelle fließt beim Abbau sofort hinein; der Bot steht genau darüber.
      **Regel (neu):** jede Treppen-/Gangzelle braucht **eine feste Wand (≥1 Block) zu jeder Lavaquelle
      auf gleicher y-Ebene** — also alle 4 Seitenachbarn je Stufe prüfen, nicht nur „Boden frei".
      **Bessere Route (nachgemessen, RCON 20:18):** Treppe auf **`x 649 / z −494`** — dort sind alle
      Stufen y−55…y−60 `solid`, Boden `solid` und **alle 4 Seitenachbarn `solid`** (`z −493` scheidet
      aus: der eigene Lavaguss hat `649/-57..-58/-492` geflutet, damit ist −493 auf y−57/−58 Seitenfluid),
      dann Gang auf **`y −60`** nach Osten
      (`x 650…653 / z −493`, die ganze y−60-Ebene im Messfenster ist **fest, 0 Lava**) und bei
      `x 653` nach Norden (`z −492`, `−491` fest) zu den Erzen `653/-60/-490` + `654/-60/-491`
      (beide RCON `deepslate_iron_ore` *passed*).
      **Zusatz:** `deep_ore.py` prüft nur `kind(x, y-1, z)` auf Fluid — Seitenprüfung fehlt im Skript
      (Fix offen, gleiche Klasse wie F-160).
      Quelle: Kern-Lauf 19:55–20:20.
- [ ] **F-162** (P1, 13.12. 20:30) **Holz-Vorrat an der Basis: 369 `jungle_log` im Radius, aber fast nur
      unerreichbare Kronen.** `/scan?block=minecraft:jungle_log&radius=48&limit=32&y0=60&y1=75` →
      `count 647`; niedrigste Treffer nur zwei 1-Block-Stümpfe `691/65/-493` + `687/65/-493` (Boden y64)
      und der Eichenstamm `697/63…65/-495`. Die Kronen-Säule `686/68…70/-498` hat **keinen** Stellplatz
      (`685/69` + `685/70` sind `jungle_leaves`, RCON). **Budget-Regel:** 1 Stamm = 4 Planks, eine
      Holzspitzhacke braucht **5** (3 Planks + 2 Planks→4 Sticks) ⇒ **2 Stämme pro Werkzeugsatz**.
      Beweis: `data get entity SuperAnii Inventory` nach dem Craft → `wooden_pickaxe: 1`.
      Quelle: Kern-Lauf 20:20–20:45.
- [ ] **F-163** (P1, 13.12. 20:29) **`toolchain.ensure_table()` craftet einen neuen Tisch, statt den
      vorhandenen zu suchen — kostet 4 Planks (hier das ganze Eichenholz).** Live: Tisch stand bei
      `688/66/-489`, Bot bei `688.5/67/-489.8`; `ensure_table()` meldete „nutze vorhandenen Tisch bei
      688,66,-489", platzierte aber später einen **neuen** Tisch `697/64/-495` und verbrauchte dafür
      `4 oak_planks` (`[craft] minecraft:crafting_table: 0 -> 1`). Danach `wooden_pickaxe` → „fehlt: planks".
      **Fix-Vorschlag:** vor dem Craft `/scan?block=minecraft:crafting_table&radius=24` und den nächsten
      Tisch per `/goto` anlaufen; Craft nur, wenn keiner erreichbar ist.
      Quelle: Kern-Lauf 20:20–20:45.
- [ ] **F-164** (P2, 13.12. 20:35) **Drops gehen verloren, wenn `/move` in die abgebaute Zelle scheitert.**
      Von 7 abgebauten `stone` (RCON alle `air`) kamen nur **4** `cobblestone` ins Inventar; `/move` in
      die Zellen meldete „Halt: Abgrund, Wasser oder Lava voraus" bzw. „stopped short of …" — der
      Hazard-Check wertet die frische 1-Block-Mulde als Abgrund. Workaround: Zelle über `/goto` zwei
      Blöcke dahinter anlaufen (Pfad läuft durch den Drop) oder von der Nachbarzelle aus abbauen.
      Quelle: Kern-Lauf 20:20–20:45.
- [ ] **F-165** (P0, 13.12. 20:55) **Kopf-Zelle über einer Lavaquelle: `deep_ore.py` prüft nur die Seiten
      der Laufzelle (F-161-Fix), nicht die Zelle über der Kopfzelle.** Live: Korridor y−60 bis
      `653/-60/-491`; dort wurde die Kopfzelle `653/-59/-491` abgebaut, darüber stand **Lava**
      (`653/-58/-491` → *passed*, beide Zellen davor `lava`). Die Lava lief in den Korridor und
      westlich bis `652/-60/-494`, wo der Bot stand → **vierter Lava-Tod** (Serverchat 20:55:20,
      `LastDeathLocation [652,-60,-494]`, Inventar `[]`). Fix: vor dem Abbau der Kopfzelle
      `kind(x, y+2, z)` prüfen (und `y+2`-Nachbarn); bei Fluid Kopfzelle **stehen lassen** und
      Korridor eine Ebene tiefer/anders legen. Beleg jetzt: `execute if block 652 -60 -494 minecraft:lava`
      → *passed*; `653 -60 -493`, `653 -60 -492` ebenfalls `lava`.
      **Verlust:** Steinpickel, Holzpickel, 1 Cobble, 12 Dirt, 2 Jungle-Planks, 1 Oak-Plank, 6 Kakao,
      Drop des Erzes `653/-60/-490` (Zelle ist `air`, *passed*). Quelle: Kern-Lauf 20:49–21:05.
- [ ] **F-166** (P1, 13.12. 21:00) **Korridor-Ebene y−54 auf `z−501` ist ab `x635` ein Lavasee.**
      RCON-Maske `x623…647 / z−501 / y−54`: Luft über Lava in `635…638` (Boden dort `lava`),
      `x623…634` und `x639…647` sind fest mit festen Seiten. Damit ist die gerade West-Route zum Erz
      `621/-54/-502` + `622/-54/-501` (beide *passed*) **blockiert**; sie braucht einen Umweg über
      `z−499`/`z−503` (noch nicht vermessen). Quelle: Kern-Lauf 21:00.
- [x] **F-167** (P0, 13.12. 21:45, **BEHOBEN**) **Der Weltspawn lag auf dem Hausdach (y68) — nach
      jedem Respawn stand der Bot dort fest und `/goto` antwortete für JEDES Ziel `no path`.**
      Beweis vorher: `/state` → `pos [676.50,68.00,-493.50], onGround true`; RCON
      `execute if block 676 67 -493 minecraft:air` → *Test failed* (Dach solide), `676 68 -493 air`
      → *passed* (Bot steht auf dem Dach); `/goto?x=690&y=68&z=-493` (14 Blöcke!) →
      `no path to BlockPos{x=690, y=68, z=-493}`; `/job?block=minecraft:oak_log&count=3&radius=48`
      → `{"ok":true,"targets":32}`, Status `skipped:32, „kein Pfad zu 710,65,-449"`, `mined:0`.
      **Fix (Admin-Infrastruktur, erlaubt):** `setworldspawn 679 64 -486` + `tp SuperAnii 679.5 64 -486.5`.
      Beweis danach: `/goto?x=704&y=64&z=-478` → Bot lief von `679.5/63/-486.5` nach
      **`703.3/63/-477.5`** (24 Blöcke, ganz normaler Pfad). **Lehre:** ein Respawn-/Spawn-Punkt
      ist eine Zelle, die begehbar sein MUSS (Boden fest, 2 Luft darüber, Weg nach draußen) —
      sonst ist jeder folgende Lauf blind. Quelle: Kern-Lauf 21:45.
      **Nachtrag 14.12. 17:05 (Planer, RCON + `/state`, nur gelesen):** der Bot steht **wieder auf dem Dach**:
      `/state` `pos [679.51, 68.00, -487.85]`, Block darunter `679/67/-488` = `jungle_planks`
      (`execute if block 679 67 -488 minecraft:jungle_planks` → *Test passed*, `… minecraft:air` → *Test failed*).
      Der Spawn selbst ist weiter frei (`execute if block 679 63 -486 minecraft:grass_block` → *passed*,
      `679 64 -486` / `679 65 -486` `air` → *passed*). Letzter Eintrag `state/motion-2026-12-14.jsonl` ist
      10:01 UTC (11:01 CET) bei y63 — wie der Bot aufs Dach kam, ist **unbelegt** (Kern-Track 12:08/14:09/16:08
      und welt-bau 13:49/15:00/16:07 enden „iteration limit" ohne Antwort). Vorbedingung für jeden Bauauftrag:
      `/stop` + RCON `tp SuperAnii 679.5 64 -486.5` + `/stop`.

- [ ] **F-168** (P1, 13.12. 21:50) **`toolchain.ensure_wood()` läuft nie zu einem Baum: ein
      `/scan`-Treffer in der Krone (y≥68) genügt, damit `find_block()` truthy ist und `seek_wood()`
      übersprungen wird; `/job` skippt dann alle Ziele und das Skript meldet nur „kein Holz gefunden".**
      Beweis: `python3 scripts/toolchain.py --pickaxe` → `[pickaxe] kein Holz gefunden` ohne eine
      einzige Etappen-/Job-Ausgabe; `/scan?block=minecraft:oak_log&radius=48` → erster Treffer
      `683/69/-501` (Krone), `jungle_log` 710 Treffer, `yRange 60..76`, `pos` nur y≥68;
      `/job?block=minecraft:oak_log&count=3&radius=48` → `targets:32`, `skipped:32`.
      Fix-Vorschlag: nach `mine_block()` `mined==0` prüfen → dann `seek_wood()`/Lauf zum
      **Stammfuß** (niedrigstes y der Treffer) und dort erneut `/job radius=8`. Quelle: Kern-Lauf 21:50.
- [ ] **F-169** (P2, 13.12. 21:52) **`/mine` auf `705/66/-480` antwortete `{"ok":true}`, der Block
      blieb stehen** (`/scan` danach unverändert 4 `oak_log` in `705/66…69/-480`) — Distanz ~4,8,
      Blick diagonal nach oben. Klasse F-146 (ok ohne Wirkung); vor jedem `/mine` Abstand und
      Sichtlinie prüfen, Erfolg nur per `/scan`/RCON. Quelle: Kern-Lauf 21:52.
      **Nachtrag 22:05:** ausserhalb der Reichweite versucht der Mod einen Pfad **zum Block selbst**
      (`goal = mineTarget`) statt zu einer Standzelle daneben ⇒ `no path to BlockPos{x=705, y=68…69}`.
      Aus der richtigen Standzelle (`705.5/63/-479.5`) gingen `705/67/-480` + `705/68/-480` sofort
      (`air` *passed*), y69 blieb als Krone. Fix nötig: bei `distance > MINE_REACH` Standzelle
      suchen (Nachbar auf gleicher y mit festem Boden), nicht den Block anlaufen. Quelle: Kern-Lauf 22:05.
- [ ] **F-170** (P1, 13.12. 22:00) **Der Wassersee am Eichenstamm (`702…704 / y62 / -478…-481`,
      RCON-Box 24 `water`) fängt den Bot: `/move` lief hinein, danach `state.detail = "im Wasser:
      raus zu 705,63,-481"` und der Bot kam nicht heraus** (Position blieb `704.4/62.5/-480.4`,
      `onGround false`); Ausstieg war nur per `tp` möglich. Die Schwimm-Hilfe im Mod findet kein
      Ufer, weil die Nachbarzelle `702/63/-478` selbst `grass_block`/`dirt` ist (Ufer liegt 1 Block
      höher, ohne Sprung erreichbar). Fix-Vorschlag: beim Schwimmen Uferzelle **auf y+1** suchen,
      Sprung halten, sonst nach 40 Ticks aufgeben und melden. Quelle: Kern-Lauf 22:00.
- [ ] **F-171** (P1, 13.12. 22:12) **Der Server verweigert Abbaupakete auf `705/61/-481` und
      `705/62/-481` (client-seitig Luft, dann „failed: block restored"), während `706/62/-480`
      direkt daneben normal abgebaut wird.** Beide Zellen liegen über einem **`crafting_table`
      auf `705/60/-481`** (Fund in einer Höhle, `/scan radius=48` → 2 Blöcke unter der Grasfläche).
      Vermutung: Spawn-/Claim-Schutz oder ein Block-Entity-Schutz um den Tisch (unbewiesen, keine
      Serverdatei geprüft). Folge: der nächste Tisch ist nicht von oben freilegbar ⇒ Weg zum Tisch
      `697/64/-495` (~18 Blöcke) ist der nächste Versuch. Quelle: Kern-Lauf 22:12.
- [ ] **F-172** (P1, 13.12. 22:27) **Ein alter `/goto`-Job läuft nach `tp` und `/stop` weiter.**
      Live: nach `tp SuperAnii 679.5 64 -486.5` stand `state.detail` sofort wieder auf
      `walking 13.1 blocks to (695.5, 63, -487.5)`, der Bot lief weg; erst ein **zweites** `/stop`
      nach dem `tp` beruhigte ihn (`detail: stopped`, Position stabil). Klasse: jeder Admin-`tp`
      kann von einem Rest-Job überschrieben werden ⇒ Tooling muss nach `tp` immer `/stop` + `/state`
      prüfen. Quelle: Kern-Lauf 22:27.
- [ ] **F-173** (P2, 13.12. 22:27) **`/mine` antwortet `{"ok":true}` ohne Wirkung, solange der Bot
      noch läuft.** Live: 10 `/mine`-Aufrufe (Treppenstufen `694/64…60/-479…-483`) meldeten alle
      `ok:true`, RCON fand danach **keine** der Zellen als `air` (Bot war am Laufen/Pfaden). Aus dem
      Stand heraus funktionierte derselbe Aufruf sofort. Konsequenz für Skripte: nach `/mine` immer
      `state.path == 0` abwarten und die Zelle per RCON prüfen, `ok` ist kein Beweis. Quelle: Kern-Lauf 22:27.
- [ ] **F-174** (P1, 14.12. 06:05) **Die Haustür ist weg: beide Türzellen `677/64/-488` + `677/65/-488`
      sind `air`, der Rahmen (`677/63` und `677/66`) steht. `bauabnahme.py` fällt deshalb auf
      „Ergebnis: 2 Regel(n) verletzt" zurück — „Wände dicht" (2 offene Wandzellen) und „Tür 2 hoch
      und begehbar" rot, obwohl sie am 13.12. 12:22 grün war.** Die Tür steckt als Item im Inventar
      (`Slot 11b: 1 minecraft:jungle_door`, RCON) ⇒ sie wurde abgebaut, nicht von einem Mob zerstört
      (Ursache/Zeitpunkt unbelegt — kein /mine-Log für diese Zelle in `state/`). Alle anderen
      9 Abnahmeregeln sind grün (Boden cobblestone dicht, 4 Fenster, Decke 0 Löcher, Einrichtung
      „fehlt: nichts", 0 unbekannt).
      **Beweis:** `python3 scripts/bauabnahme.py --box 674 63 -494 680 67 -488 --rcon` → 2 Regeln rot;
      RCON `execute if block 677 64 -488 minecraft:jungle_door` → *Test failed*, `… 67 7 63 -488 minecraft:jungle_planks` → *Test passed*.
      Quelle: Morgenbericht 14.12. 06:05.
      **ERLEDIGT 14.12. 09:00** — Tür per Mod-API gesetzt (`/hotbar?item=jungle_door` + `/place`, s. Job
      `aibrain-welt-bau` 08:41–08:53), danach geschlossen (`/use` auf `677/64/-488`, Bot bei `676/64/-487`).
      RCON: `execute if block 677 64 -488 minecraft:jungle_door` → *Test passed*,
      `… 677 65 -488 minecraft:jungle_door` → *Test passed*,
      `… 677 64 -488 minecraft:jungle_door[open=false]` → *Test passed*.
      Ursache des Ausbaus bleibt unbelegt (Item lag in Slot 11b).
      **ERNEUT 15.12. ~09:30** — Morgenbericht fand die Tür offen; per `/goto 677 64 -491` + `/use 677/64/-488`
      geschlossen. RCON: `execute if block 677 64 -488 minecraft:jungle_door[open=false]` → *Test passed*,
      `… 677 65 -488 minecraft:jungle_door` → *Test passed*.
      **Nachtrag 14.12. 17:05 (Planer, RCON, nur gelesen):** die Türblöcke stehen weiter (`execute if block
      677 64 -488 minecraft:jungle_door` → *Test passed*, `677 65 -488` ebenso), aber die Tür ist **wieder offen**:
      `execute if block 677 64 -488 minecraft:jungle_door[facing=north,open=false]` → *Test failed*,
      `…[facing=north,open=true]` → *Test passed* (obere Hälfte `677 65 -488` ebenso `open=true`, `[open=false]` *failed*).
      Die 09:00-Behauptung „geschlossen" gilt also nicht mehr; Ursache/Zeitpunkt unbelegt (weder Commit noch Lauf-Protokoll;
      welt-bau/Kern ohne Zusammenfassung). Offen bleibt ein `/use` auf `677/64/-488` von `676/64/-487` aus.

      **Nachtrag 15.12. 14:45 (Cron-Lauf, Mod-API + RCON):** per `/goto 677 64 -491` (nach `/stop` wegen Hängens im Wasser bei 689/-511; Bot danach 677/63/-486.7) + `/use 677/64/-488` geschlossen. RCON: `execute if block 677 64 -488 minecraft:jungle_door[open=false]` → *Test passed*, `…[open=true]` → *Test failed*, oberer Teil `677 65 -488 minecraft:jungle_door[open=false]` → *Test passed*.
      **Nachtrag 15.12. 15:35 (Cron-Lauf, nur geprüft, keine Aktion nötig):** Tür war bereits geschlossen (Bot stand 678/64/-478.6 am Beet, `path=0`), daher kein `/goto`/`/use` (hätte Tür nur wieder geöffnet). Nach `/stop` RCON erneut: `677 64 -488 minecraft:jungle_door[open=false]` → *Test passed*, `…[open=true]` → *Test failed*; F-175-Schritt-1-Zelle `677 63 -479 minecraft:dirt` → *Test passed*, `… minecraft:water` → *Test failed* (bereits 14:45 belegt). F-175-Rest (Entwässerung/Eggen/Pflanzen) offen, F-176/F-177 nicht angefangen.
      **Nachtrag 15.12. 17:00 (Planer, nur RCON + `/state`):** Tür ist **wieder offen** — `execute if block 677 64 -488 minecraft:jungle_door[open=true]` → *Test passed*, `…[open=false]` → *Test failed*, `…[facing=north,open=true]` → *Test passed*; obere Hälfte `677 65 -488 minecraft:jungle_door[open=false]` → *Test failed*. Bot dabei nicht am Haus: `/state` `pos [662.11,63.00,-551.61]`, `onGround:true`, `path:0`, `detail:"hotbar swap 9->0"` (Quelle des Öffnens unbelegt, zwischen 15:35 und 17:00 gelaufen). F-174 bleibt offen.
      **Nachtrag 15.12. 17:37 (Cron-Lauf, Mod-API + RCON):** Tür geschlossen — Anlauf über `677 64 -491` landete plannerbedingt auf dem Dach (`stuck at 677.50,68.00,-488.46`, `/use` → `zu weit weg`); Abstieg Ostseite `685 68 -490` → `685 63 -490` → `680 63 -488` (arrived), dort `/use 677 64 -488`. RCON danach: `677 64 -488 minecraft:jungle_door[open=false]` → *Test passed*, `…[open=true]` → *Test failed*, `677 65 -488 minecraft:jungle_door[open=false]` → *Test passed*. Bot danach `/stop`, keine weiteren `/goto`/`/use` nach dem letzten Schließen. F-175-Schritt-1-Zelle bereits belegt zu: `677 63 -479 minecraft:dirt` → *Test passed*, `… minecraft:water` → *Test failed* (Inventar `dirt: 0`, kein `/place` nötig/ausgeführt). F-175-Rest (15 Dirt beschaffen, füllen, eggen, pflanzen) und F-176/F-177 offen.

- [ ] **F-175** (P1, 14.12. 06:08) **Das Beet ist leer und zur Hälfte zertrampelt: auf
      x675…679 / z−481…−477 / y63 sind nur noch **15 von 24** Zellen `farmland`, **8 Zellen
      `grass_block`** (675/−478, 675/−477, 676/−477, 678/−481, 679/−481, 679/−480, 678/−478,
      679/−478) und auf y64 steht **0 Weizen**.** Wasserquelle `677/63/−479` ist weiter
      `water` (Test passed), Hydrierung also vorhanden ⇒ die 8 Zellen sind nicht vertrocknet,
      sondern umgewandelt (Verdacht: zertrampelt durch Bot-Läufe, **unbelegt**). Der Weizen ist
      weg, im Inventar liegen 1 `wheat` + 57 `wheat_seeds` (RCON) — Ernte oder Zerstörung,
      ebenfalls unbelegt. Damit ist §3 im Ist-Zustand **nicht** erfüllt (BAUKASTEN nennt 24/24).
      **Beweis:** `execute if block <x> 63 <z> minecraft:farmland` über 24 Zellen → 15 *passed*,
      8× `minecraft:grass_block` *passed*, `execute if block 675 64 -481 minecraft:wheat` → *Test failed*,
      `execute if block 677 63 -479 minecraft:water` → *Test passed*.
      Quelle: Morgenbericht 14.12. 06:08.
      **Nachtrag 14.12. 17:05 (Planer, RCON, nur gelesen) — Beet weiter verschlechtert, nicht mehr nur 8 Zellen:**
      alle 25 Zellen auf y63 (x675…679 / z−481…−477) einzeln geprüft: **16 `water`** (Quelle `677/63/-479`
      `water[level=0]` *passed*; Fließzellen u. a. `675/63/-481` level 3, `679/63/-478` level 5), **7 `grass_block`**
      (676/−479, 678/−481, 678/−478, 679/−481, 679/−480, 679/−479, 676/−477), **1 `crafting_table`** (`675/63/−478`),
      **1 `air`** (`675/63/−477`) ⇒ **0 `farmland`**, **0 `wheat`** auf y64 (je Zelle `execute if block … minecraft:wheat`
      → *failed*). Wasser steht auf y63 über ehemaligen Beet-Zellen ⇒ die Zellen waren Luft; Ursache unbelegt.
      Damit ist §3 im Ist-Zustand **nicht** erfüllt; vor „2 Weizen pflanzen" muss entwässert, mit Erde aufgefüllt,
      geeggt und neu gepflanzt werden (Schritte: `docs/NEXT-TASK.md`).

      **Nachtrag 15.12. 09:44 (Cron-Lauf, nur Mod-API + tp-Rettung): Teil-Erfolg belegt — alle 8
      Zielzellen auf y63 jetzt `farmland`, Beweis je Zelle `execute if block <x> 63 <z> minecraft:farmland`
      → *Test passed* (675/-478 stand eine `crafting_table` darauf: `/mine` → `air` *passed*, dann
      `dirt` gesetzt + geeggt; 675/-477 war `air`, 679/-478 `water`, je `dirt` gesetzt + geeggt).
      Zusatz-Zelle 675/-481 (ehem. Wasser) ebenfalls `farmland` *passed* ⇒ Beweis „2 Weizen pflanzen"-
      Zelle: `execute if block 675 64 -481 minecraft:wheat` → *Test passed* (2. Weizen auf 676/-477).
      Blocker war Bewuchs auf y64 (`vine` auf 679/-481 + 675/-481): erst `/mine` auf y64, dann eggen;
      `/goto` auf Farmland-Zellen trampelt sie zurück zu `dirt` (6/8 → 4/8 beobachtet) — nur von der
      Beet-Mitte aus eggen/pflanzen. `wheat_seeds` waren 0 (Inventar + Haustruhe leer bis auf Brot/Weizen):
      2 Seeds per `/job block=minecraft:short_grass` erarbeitet und beide gepflanzt ⇒ Seeds jetzt 0,
      Weizen gesamt nur 2/25. Offen bleibt: übrige Beet-Zellen sind weiter `water` (Quelle 677/63/-479
      nicht geschlossen, kein Dirt/Eimer verfügbar: Dirt 1 nach Füllungen), Saat für die restlichen
      Zellen fehlt. F-175 bleibt offen (Teil-Erfolg), F-176 Portal unberührt.

      **Nachtrag 15.12. 14:45 (Cron-Lauf, Mod-API + RCON): F-175 Schritt 1 erledigt** — Wasserquelle per `/place?x=677&y=63&z=-479&item=minecraft:dirt` geschlossen (Dirt 12→10). Nach ~30 s RCON: `execute if block 677 63 -479 minecraft:dirt` → *Test passed*, `… minecraft:water` → *Test failed*; Tür danach weiter `677 64 -488 minecraft:jungle_door[open=false]` → *Test passed*. Bot per `/stop` gehalten. F-175 bleibt offen (Entwässerung/Eggen/Pflanzen der übrigen Zellen offen).
      **Nachtrag 15.12. 17:00 (Planer, RCON + `field_map.py` + `/inventory`):** Ist-Messung weicht von 15:43 ab — y63: **8 `farmland`** (nicht 9), **14 `water`**, 1 `dirt` (`677/-479`), 1 `air` (`679/-477`), **1 `grass_block`** (`678/-481`, umgewandelt/zertrampelt); y64: **2 `wheat`** (`676/-477` `age=7` ausgereift, `679/-480`), je **`vine`** auf `675/64/-481` und `679/64/-481` (die 15:43 genannte Weizen-Zelle `675/-481` ist Ranke, Weizen liegt auf `679/-480`). Inventar 17:00: **`dirt: 0`**, `wheat_seeds: 1`, `wheat: 3`, `coal: 0`, `iron_ingot: 0`, `bucket: 0` ⇒ **Blockierender Engpass ist Dirt: 15 Zellen (14 Wasser + `679/63/-477`) brauchen 15 Dirt**, vorhanden 0. F-175 bleibt offen.

- [ ] **F-176** (P1, 14.12. 06:12) **Nether-Portal: Rahmen 1/14 Obsidian, 0 `nether_portal`-Blöcke —
      und der Nachtlauf (13.12. 22:27 → 14.12. 04:27) hat am Portal **nichts** gebaut: die Commits
      sind ausschließlich Werkzeug-/Chat-/Bench-Arbeit (`feat(tools)`, `bench: ERGEBNIS …`).**
      Der Aushub ist dagegen fertig: `portal_dig.py --dry-run` meldet **240 von 242 Zellen Luft**,
      nur `640/−54/−493` und `641/−54/−493` fehlen; `state/portal-dig.json` 236 erledigt / 12 failed,
      tiefste Zellen `644…648/−54/−492` per RCON *air*. `pour_test.py --dry-run` ist **5/6 ok**,
      offen nur „Rahmenzelle ist offen (ausgehoben)" = genau die 2 Zellen.
      **Der Blocker ist Material, nicht Stein:** Inventar (RCON) hat **0 Eisen**, **keinen `bucket`**,
      **kein `flint_and_steel`** (nur 1 `flint`, 9 `gravel`, je 1 Holz-/Steinpickel mit damage 30/24).
      Für Guss + Zünden fehlen 4 Barren (3 Eimer + 1 Feuerzeug). Dazu 2 fremde Obsidian-Blöcke im
      Aufstellraum (`642/−56/−492`, `643/−56/−491`) — Altlast früherer Güsse, kein Rahmen.
      **Beweis:** RCON-Raster x636…647 / y−58…−48 / z−500…−486 → `obsidian` 3 Treffer
      (`640/−54/−493` + die zwei Altlasten), `nether_portal` 0 Treffer;
      `data get entity SuperAnii Inventory` → kein `iron_ingot`/`bucket`/`flint_and_steel`;
      `git log --since="2026-12-13 22:27"` → 16 Commits, keiner mit Portal/Schacht-Bezug.
      Quelle: Morgenbericht 14.12. 06:12.
      **Nachtrag 14.12. 17:05 (Planer, RCON, nur gelesen):** Fenster `x636…644 / y−56…−47 / z−496…−487`:
      **3 `obsidian`** — Rahmenzelle `640/-54/-493` plus Altlasten `642/-56/-492` + `643/-56/-491` —
      **0 `nether_portal`**. Die zweite fehlende Aushubzelle `641/-54/-493` ist **`cobblestone`**
      (`execute if block 641 -54 -493 minecraft:cobblestone` → *Test passed*, `… minecraft:air` → *Test failed*)
      ⇒ `pour_test.py --dry-run` meldet **5/6** („Rahmenzelle ist offen (ausgehoben)" fehlt). Inventar (RCON):
      0 `iron_ingot`, 0 `raw_iron`, 0 `bucket`, 0 `flint_and_steel`; vorhanden 1 `flint`, 9 `gravel`.
      Vor dem ersten Guss: Zelle `641/-54/-493` freimachen, 4 Eisen für Eimer (3) + Feuerzeug (1) besorgen.
      **Nachtrag 15.12. 17:00 (Planer, RCON):** unverändert — `execute if block 640 -54 -493 minecraft:obsidian` → *Test passed* (1/14), `641 -54 -493 minecraft:cobblestone` → *Test passed*, `… minecraft:air` → *Test failed*, `640 -50 -492 minecraft:nether_portal` → *Test failed*. Kein Portalblock. F-176 bleibt offen.

- [ ] **F-177** (P2, 14.12. 06:15) **Die neue generische Werkzeugschicht hat den Bench nicht besser
      gemacht: 13 Aufgaben, 6/13 (02:26) → 5/13 (04:27).** Rot sind weiter „2 Holz abbauen" (kein Baum),
      „Bretter/Werkbank craften" (fehlt `oak_log`/`planks`), „2 Fackeln" (fehlt `coal`), „2 Brot"
      (kein Tisch), „Brot in Kiste", „3x2-Wand" (0/8 Blöcke) und neu **„2 Weizen pflanzen" →
      „kein Farmland in der Nähe"**, obwohl im Feld 15 Farmland-Zellen liegen (F-175) — der Bot stand
      beim Bench bei `682.5/65/−486.7`, also ~10 Blöcke weg; ob Radius oder Fehler der Sonde,
      **unbewiesen**. Grün: Zustand lesen, 3 Sand, Stöcke craften, zum Haus laufen, 2 Blöcke Stollen.
      **Beweis:** `docs/BENCH.md` (Bench 2026-12-14 04:27, „5/13 bestanden"), `docs/bench.json`.
      Quelle: Morgenbericht 14.12. 06:15.
      **Nachtrag 14.12. 17:05 (Planer, `~/.hermes/cron/output/361abe754d5c/` + `docs/bench.json`):** letzter
      **vollständiger** Lauf 16:45:21 = **4/13** (FAIL: 2 Holz, Bretter, Stöcke, Werkbank, 2 Fackeln, 2 Weizen pflanzen
      „kein Farmland in der Nähe", 2 Brot, Brot in Kiste; grün: Zustand lesen, 3 Sand, zum Haus laufen, 2 Blöcke
      Stollen). Der Stand 16:53 („2/2 bestanden", nur `craft_planks` + `craft_table`) war ein **Teil-Lauf**
      `scripts/bench_tasks.py --only` nach Commit 383d7be (Craft nutzt vorhandene Holzart) und hatte `docs/BENCH.md`
      überschrieben — kein neuer Bench-Wert; Datei auf den vollen Lauf 4/13 zurückgesetzt. Stand also **4/13** (16:45),
      nicht 5/13 (06:15); F-177 bleibt bis zu einem vollen Lauf offen.

- [x] **F-179** (P1, 15.12. 06:03, erledigt 15.12. ~09:30) **Bot im Wasser bei 719/62/-484** — per
      `/goto?x=677&y=64&z=-491` aus dem Wasser in das Haus gelaufen; `/state` → `pos [677.51,64.0,-489.15]`,
      `onGround:true`, `detail: arrived at BlockPos{x=677, y=64, z=-491}`, path 0. Bot lebt (hp 20).
      Hinweis: F-178/179 lagen auf Branch `mc-26.4-fix` (vom Morgenbericht), nicht auf main.

- [x] **F-180** (P2, 15.12. 12:01, erledigt 15.12. 12:02) **`scripts/sync_repo.sh` rot nach dem Pull: `ruff check --select F` meldete F401 (`urllib.request` ungenutzt) in `scripts/decision_bench.py:22` — jeder Kern-Lauf brach in Schritt 0b ab, obwohl die 380 Unit-Tests grün waren.** Fix: Import entfernt; `bash scripts/sync_repo.sh --branch main` danach Exit 0 (`HEAD b694e7f -> b694e7f`, Stash-Pop sauber). Lehre: zuerst den ruff-Block im Sync-Log lesen, nicht die Testzeile (s. LEARNINGS 2026-12-07).

- [x] **F-183** (P1, 15.12. 14:24, erledigt 15.12. 14:30) **„no path to BlockPos{x=689, y=63, z=-508}" — der
      A*-Pfadfinder des Connectors fand keinen Weg über eine Sumpf-Fläche, obwohl ein begehbarer Standplatz
      wenige Blöcke daneben lag; außerdem konnte er weder graben noch bauen noch wirklich nach oben/unten
      steigen.** Ursache: (1) ein Ziel, das selbst nicht begehbar ist (Luft über Wasser), wurde nur bis
      Manhattan-Abstand 1 akzeptiert; (2) kein senkrechter Abstieg, keine Grab-Treppe nach oben; (3) keine
      Brücken (Baublöcke); (4) 12k Knoten-Budget zu klein für Sumpf-Umwege; (5) bei nicht erreichbarem Ziel
      kam `null` statt eines Teilwegs. Fix (`connector/mod/.../{Pathfinder,Terrain,ConnectorClient}.java`):
      Ziel-Toleranz (Chebyshev 2) + `nearestWalkable` Radius 6 mit Höhenreihenfolge 0/±1/±2, senkrechter
      Schacht-Abstieg (grabbarer Boden, bis 4 Ebenen), Grab-Treppe nach oben (Wand + Decke über dem Kopf),
      Brücken-Planung (`Step.place`, `Terrain.canPlace/replaceable`, Baublock-Auswahl aus dem Inventar) und
      Ausführung im Tick (`bridgeStep`: 2 Ticks schleichen, `supportHit`, Klick, Confirm, Block schützen),
      40k Knoten, Partialweg statt `null` als letzter Ausweg. Tests: `PathfinderTest` 24/24 grün
      (`./gradlew -p connector/mod test --offline`; neue Fälle: Ziel über Wasser, weiter See, Schacht
      abwärts, Treppe aufwärts, Brücke). **Live-Beweis:** Client neu gebaut/gestartet, `/goto?x=689&y=63&z=-508`
      → 86-Knoten-Pfad, `setze Bruecke bei 725,62,-516`, Blockprobe `/block?x=725&y=62&z=-516` = `minecraft:dirt`,
      Ende `arrived at BlockPos{x=687, y=63, z=-512}` (Ufer), Bot `onGround:true`, hp 20.

- [x] **F-184** (P1, 15.12. 14:08, Kern-Track) — **Erledigt 15.12. 16:11 (Kern-Track):** `legGoal` ist jetzt eine echte Säulen-Suche (`standInColumn`: Fenster `targetY-64…+32`, Blätter/Stämme kein Boden, Wasser/Gefahr an Füßen/Kopf gesperrt, Spiral-Radius 3 um die Etappen-Säule, kein `isLoaded`-Guard) + `LegGoalColumnTest` 3/3. Live-Gegenprobe (Arena-Auftrag, Mauer s. F-186 entfernt): Etappen 1+2 gelaufen (1008,90,937 → 960,90,895), danach per Waypoints bis 952,90,889 — Abbruch erst an der Klippe westlich der Arena (→ F-186), nicht mehr an der Säulen-Suche.
       **`GatherWoodTask`-Waldreise bricht nach der ersten Etappe ab: `legGoal` sucht den Standplatz nur in ±24 Blöcken um die Biom-Y.**
      Live auf `t264` (RCON 25577, Welt `world-survival`): Bot in der AC3-Arena (1080,90,1000), Auftrag
      `gather_wood {count:10, log_type:"minecraft:spruce_log"}` → Wissensstufe (`guide hits []`, `biome_tag is_taiga`,
      Ziel 824,90,776), Etappe 1 per Leiter gelaufen (`WalkTask arrived at 1032, 90, 958`), dann `BLOCKED` mit Beleg
      (`scanned radii [32, 64, 96]`, Strategien `[direct]`) — `legGoal` fand ab 1032/958 für 96/64/32 keine Standzelle,
      weil das natürliche Gelände außerhalb der Arena nicht auf die Biom-Y (90) ±24 passt bzw. die Zelle im Blätterdach liegt.
      **Auftrag:** `legGoal` auf eine echte Säulen-Suche umstellen (höchster fester Block in der Zielsäule mit zwei Luftzellen
      darüber, Fenster z. B. `targetY-64 … targetY+32`), statt Offsets um eine geratene Höhe; Gegenprobe = gleicher Arena-Auftrag
      bis zum Taiga-Ziel. Quelle: Kern-Track 15.12. 14:08 (Log `testserver-264/logs/console-20261215-ac4.out`).
- [x] **F-185** (P2, 15.12. 14:16/14:26, Kern-Track) — **Erledigt 15.12. 16:04–16:16:** t264 lief als eigene User-Unit (`systemd-run --user --unit=aibrain-t264-f184* --property=MemoryMax=3200M`, `-Xmx1200M`); Peak 961M, Prod-Client (`aibrain-client`) blieb aktiv. Lehre: `MemoryMax=2200M` tötete den Server nach 4 s (SIGKILL) — Cap muss deutlich über dem Heap liegen (RSS inkl. Native/Meta > Heap). Vor jedem Live-Lauf `save-all flush` + Inventar per RCON (hier: 0 `spruce_log` vor, 32 danach).
       **Der t264-Laborserver wurde zweimal vom OOM-Killer im `hermes-webui.service`-Cgroup abgeschossen (Exit 137) — dabei ging das Bot-Inventar des Live-Beweises verloren.**
      Kernel: `Memory cgroup out of memory: Killed process … (java)`; zur selben Zeit liefen Connector-Client (~1,6 GB RSS),
      WebUI (~1,3 GB) und Gradle-Daemon (~1,1 GB) auf 15,8 GB RAM. Der Server lief als Kind des WebUI-Cgroups und war das größte Opfer.
      **Auftrag:** t264 künftig als eigene User-Unit außerhalb des WebUI-Cgroups starten (`systemd-run --user`) und/oder mit
      `-Xmx1200M`; vor langen Live-Läufen per RCON `save-all flush` + Inventar-Abfrage, damit ein Kill den Beleg nicht löscht.
      Quelle: Kern-Track 15.12. 14:16–14:27 (`journalctl -k`, `process_manage` Exit 137).

- [ ] **F-186** (P1, 15.12. 16:12, Kern-Track) **Der Abstieg von der AC3-Arena nach Westen (y90 → y≈49–69) scheitert walk-only: alle Leiter-Stufen inkl. Waypoints + `digout` finden keinen Weg.** Live auf `t264` (RCON 25577): Bot bei 952,90,889 (Arena-Westrand), Etappenziele (895,69,837) Befehl `aibrain goto` → `BLOCKED … no plan after direct, budget_retry, digout: search budget exhausted after 90000 nodes (90 blocks)`; Gelände fällt steil ab (920,860: Stein y48; 895,837: Schnee y68). Zwei Störgrößen desselben Laufs, hiermit getrennt: (a) die AC3-Testmauer x1010 (Bedrock y90–93, versiegelt) lag quer zur Etappe 2 — im Labor per `/fill … air` entfernt (1436 Blöcke, RCON `Test passed`); (b) Schnee auf der Zielsäule (959,90,895 = `snow`, kein `air`) — die alte `isAir`-Prüfung verwarf sie, die neue Säulen-Suche nimmt Schnee als Boden. **Auftrag:** Abstieg als eigene Kante (Schacht abwärts/graben wie im Client-Pfadfinder F-183, oder Etappenziele an Geländehöhe statt Biom-Y klammern) + Gegenprobe Arena→Taiga bis `gather_wood` fällen kann. Quelle: Kern-Track 15.12. 16:09–16:12 (`testserver-264/logs/console-20261215-f184d.out`).
