# Erkenntnisse

Jede Zeile ist aus einem echten Lauf belegt (RCON-Prüfung oder Log), keine Vermutung.
Der Stunden-Cronjob ergänzt diese Datei.

## 2026-12-13 · Der Ergebnis-Slot ist eine Client-Behauptung, das Inventar ist die Wahrheit

- **Erkenntnis:** `/craft stone_pickaxe` bei offenem `CraftingScreen` füllte client-seitig Grid und Ergebnis-Slot (`made:1`), während
  RCON-Inventar und Drops unverändert blieben (F-131). Mit Bestandsprüfung meldet derselbe Aufruf `ok:false, "Server hat den Craft
  nicht verbucht — Inventar unveraendert"`, während `mangrove_planks` (+4) und `wooden_pickaxe` (+1) im selben Menü `ok:true,
  "Inventar +N belegt"` liefern. Rezepte mit `cobblestone` scheitern weiterhin komplett (F-132), Planks/Stick-Rezepte nicht.
- **Regel:** Craft-Erfolg nur über den Inventar-Bestand belegen (Mod: Bestand vor/nach; Skript: RCON `data get entity … Inventory`),
  nie über den Ergebnis-Slot; Zutaten in Grid/Cursor sind für `data get entity` unsichtbar, also vor „nichts passiert" das Grid per
  `/menu` lesen. Und: `ok:true` eines Endpunkts, der einen Klick einreiht, ist keine Weltänderung.
- **Regel (13:47):** `placed:N` zählt nur eingereihte Klicks — **während** des Crafts (0,45 s nach Start) das RCON-Inventar lesen zeigt,
  welche Zutat wirklich ins Grid ging (F-132: Stick 17→15, cobblestone 58 unverändert) ⇒ „Inventar unverändert" heißt nicht
  „Klicks verworfen", sondern „diese Zutat kam nie an"; ein Quell-Slot-Tausch (`/swap`) vorher schließt die Slot-Hypothese aus.

## 2026-12-13 · Die Produktionswelt stand auf `normal` — ein Creeper löscht Werkzeug und Material in einem Hieb

- **Erkenntnis:** `difficulty` auf `mc.kai.gg` war **Normal** (der Peaceful-Fix vom 13.12. 01:49 galt nur dem *Dev*-Compose).
  Serverchat 11:28:56 „SuperAnii was blown up by Creeper", `keep_inventory=false` ⇒ Inventar `[]`, der komplette Werkzeugsatz der
  11:22-Sitzung weg. Danach hat der Bot mit bloßen Händen `jungle_log` geminet (Job `6/6 done`, ohne Pickel droppt Holz immerhin).
- **Regel:** Vor jedem Bau-Lauf auf der Produktionswelt `difficulty` per RCON lesen; ist es nicht `Peaceful`, sofort setzen
  (`difficulty peaceful` = Infrastruktur, erlaubt). Nach einem Tod **immer** `data get entity … Inventory` prüfen, bevor ein
  Bauplan weiterläuft — leer heißt Werkzeugkette neu, nicht „weiterbauen".

## 2026-12-13 · Ein platzierter Tisch ist kein offener Tisch — und ein geschlossenes Menü sieht wie ein Desync aus

- **Erkenntnis:** `ensure_table()` setzte den `crafting_table` per `/place` (Antwort ok, RCON bestätigte den Block) und kehrte zurück —
  `/craft` antwortete danach `crafting_table_noetig`, weil der Mod ein **offenes** `CraftingMenu` verlangt (`/state.screen` war `""`, `/menu` = `InventoryMenu`).
  Nach dem `/use`-Fix lief das erste Stück, das zweite scheiterte mit **demselben** Detail: `/craft` schließt das Menü nach jedem Stück
  (F-114), und `tool_prep` meldete das als „Desync (F-015)" — es war kein Desync, sondern ein zu spät geöffnetes Menü (F-117).
- **Regel:** Vor jedem `/craft` prüfen/erzwingen, dass `screen == "CraftingScreen"` (`toolchain.open_table`), **nach jedem Stück erneut öffnen**;
  „Inventar zählt nicht hoch" erst dann als Desync führen, wenn das Menü nachweislich offen war (`/menu` + `/state.screen`).
  Und ein Skript, das `/place` benutzt, darf dessen `ok` nie als „fertig" lesen — die Position/der Zustand kommt aus `/scan` bzw. `/state`.

## 2026-12-13 · Ein Schacht ist keine Säule: die 0,6-Box steht an Blockgrenzen auf bis zu vier Zellen

- **Erkenntnis:** `block_pos()` (= `floor`) nennt **eine** Säule; der Bot stand bei `x −33,51 / z −31,05` mit seiner Box aber auf zwei
  Säulen (`z −32` und `z −31`). Wer nur die floor-Säule gräbt, lässt ihn auf der Nachbarsäule stehen: „Block weg, aber ich stehe weiter
  auf y 71" — 20 Proben über 5 s zeigten keine Bewegung, obwohl unter der floor-Säule Luft war (F-111). Der alte Lauf meldete deshalb
  „1 Block tief, y 72 -> 72" und zählte `dug += 1` ohne Beleg.
- **Regel:** Vor jedem „ich grabe unter mir" **alle** Zellen unter der Box prüfen (`support_cells`: `floor(p−0,3)`/`floor(p+0,3)` je
  Achse ⇒ bis 2×2), alle festen abbauen und danach **warten, bis `y` wirklich gefallen ist**. Ein Fortschrittszähler ohne gemessene
  y-Änderung ist eine Lüge — lieber mit einer Zeile abbrechen als 30 Blöcke „graben", die keine sind.

## 2026-12-13 · Ein `tp` „nach oben" in die eigene Schacht-Säule ist ein Sturz, kein Ausstieg

- **Erkenntnis:** nach dem Schacht (Fuß y41) sollte `tp SuperAnii -33.5 72 -31.5` den Bot an die Oberfläche bringen — die Zielzelle
  liegt genau über der offenen Säule. Serverlog: „standing on air - force-sending blocks below", „SuperAnii fell from a high place";
  `keep_inventory` = **false**, das Inventar war danach leer und kam erst zurück, als der tp auf den Absturzpunkt (Fuß y41, Granit
  bei y40) die Drops einsammelte (F-113). Kein Schaden, aber reines Glück.
- **Regel:** Vor jedem Infrastruktur-`tp` die **Zielsäule** prüfen (`y−1` fest **und** `y`, `y+1` Luft) und nie über einem offenen
  Schacht landen; wer aus einem Schacht heraus will, baut Treppe/Leiter — `tp` über die eigene Grube ist ein Todesfall mit Aufräumarbeit.

## 2026-12-12 · Ein Secrets-Fix in `main()` erreicht die Skripte nicht, die `env()` als Default nutzen

- **Erkenntnis:** `rcon.load_secrets()` lief nur in `rcon.main()`; `block_probe.py`/`bauabnahme.py` setzen ihre
  argparse-Defaults aber über `rcon.env(...)` **beim Import** — sie lasen also weiter `127.0.0.1`/`aibrain-test` und
  starben mit „Connection refused", obwohl F-081 `scripts/rcon.py` längst repariert hatte (F-082).
- **Regel:** Konfigurations-Defaults gehören **beim Import** geladen (`load_secrets()` am Modulende, idempotent), nicht
  im `main()` des einen CLI — sonst ist jeder Fix nur so weit gut wie der Aufrufer. Nach jedem Secrets-Fix **alle**
  Skripte mit `--host`-Default prüfen, nicht nur das, in dem der Fehler auffiel.

## 2026-12-12 · Ein Review ist kein Ersatz für den Mod, sondern eine zweite Quelle — mit Preis

- **Erkenntnis:** `task_review.py` las Bau und Umgebung nur über `/box`, war also ohne Client strukturell unmöglich
  (exit 3), während `bauabnahme.py --rcon` seit F-073 lief (F-083). Der RCON-Weg kostet gemessen **0,33 s je Zelle**
  (216 Luftzellen = 72 s) — ein Umkreis von 10 Blöcken um ein 7×5×7-Haus sind **9.477 Zellen ≈ 52 min**.
- **Regel:** RCON-Ersatzpfade nur mit **Zellen-Budget** bauen und die Reduktion **laut** ausgeben („Umkreis auf N
  reduziert … NICHT geprüft"); ein `--rcon`-Lauf ohne Budget ist ein Timeout, kein Review. Kosten immer erst an
  einer kleinen Box messen, bevor der große Aufruf gestartet wird.

## 2026-12-12 · Ein Haus-Eingang ist ein Raster auf der Gehebene, keine Wegpunkt-Frage

- **Erkenntnis:** der Bett-Zulauf endete bei `572/15` — das ist die **Bettzelle innen**; die Tür stand bei `575/77–78/16`
  und der einzige freie Zulauf ist `576/77/16` (Boden `dirt_path` auf y76). Ein `route_ground`-Endpunkt kann also
  hinter einer Wand liegen, ohne dass es auffällt (F-078).
- **Regel:** Vor jedem „Weg bis zum Ziel"-Satz im Zielgebäude **Gehebene und Kopfebene als Raster lesen** (Tür per
  `#minecraft:wooden_doors`, Zelle davor/dahinter per `minecraft:air`, Boden unter der Tür per Block-Test) und den
  letzten Wegpunkt **außerhalb** der Tür setzen — Innenräume sind mit `route_ground` grundsätzlich nicht messbar.

## 2026-12-12 · Ein Tag ist keine Block-ID — und ein unbekannter Name darf nicht wie „kein Block" aussehen

- **Erkenntnis:** `execute if block … minecraft:beds` antwortet „Unknown block type" (Tag nur mit `#`), und `dirt_path`
  fehlte in der Namensliste von `block_probe` → `id: null` bei leerer Fehlerliste. Beides sieht aus wie „Zelle leer"
  bzw. „Block unbekannt", obwohl der Server den Block kennt (F-079).
- **Regel:** Block-Tags immer mit `#` (`#minecraft:beds`, `#minecraft:wooden_doors`); Klassifizierer müssen einen
  Server-Fehler **getrennt** von einem Nicht-Treffer melden, und Dorf-/Wegeblöcke (`dirt_path`) gehören in die
  EXPLICIT-Liste. Selbstgebaute Raster sind erst fertig, wenn keine Zelle `?`/`null` liefert.

## 2026-12-12 · Eine Abnahme, die die Zellen neu misst, verliert genau die erledigten Zellen

- **Erkenntnis:** `bridge_plan.py --verify` hat den Zustand **neu profiliert**: eine gesetzte Brücke füllt ihre
  Wasserzelle, `profile()` nennt die Zelle dann `kein_wasser`, `verify_built()` übersprang sie — der Nenner war
  „Brücken der frischen Messung", also **0/0 gesetzt mit Exit 0**, obwohl nichts geprüft war (F-077).
- **Regel:** Abnahme immer gegen die **gespeicherte Plan-Liste** (`steps` im Plan-JSON) prüfen und gegen deren Länge
  zählen; ein Abnahme-Werkzeug ohne Plan endet mit **Exit 2** statt still eine leere Menge zu messen.
  Aufruf: `bridge_plan.py --ground … --verify --plan <plan.json>`.

## 2026-12-12 · Ein Messfenster von ±2 Blöcken macht aus einem Hügel „ebenen Boden" — Relief braucht `--up`

- **Erkenntnis:** `route_ground.surface()` las starr `foot+2 … foot−2` (y60…64 bei Gehebene 62). Am Dorfrand
  (echter Boden y71/72) fand es einen Block **im** Hügel, nannte ihn Boden, und die Nordkette endete mit
  „Exit 0 / level 65" — am selben Punkt ist y74…78 Luft (F-074/F-075).
- **Regel:** Vor jedem „Weg ist grün"-Satz prüfen, ob die **Oberfläche im Messfenster** liegt: Relief > 2 Blöcke
  ⇒ `route_ground.py --up N` (neu, Default 2 lässt alte Belege reproduzierbar). Das vergrößerte Fenster liest
  allerdings **Baumkronen** als Boden (Blätter sind nicht `#minecraft:replaceable`) — Kronen-Kanten sind eine
  Obergrenze, kein belegtes Profil.

## 2026-12-12 · Ein Dschungeldach ist kein Boden — und ein „Test OK"-Satz ohne `Ran N tests` ist kein Beleg

- **Erkenntnis:** mit `route_ground.py --up 14` las `surface()` das Blätterdach als Geh-Level (F-074); neu zählt
  `--canopy` `#minecraft:leaves`/`#minecraft:logs` als durchlässig und meldet, über wie vielen Zellen eine Krone
  durchfallen wurde. Am Dorfrand war `canopy=0` in allen 16 Punkten ⇒ die +4-Kanten dort sind echter Hang, keine Krone.
- **Regel:** Relief-Messungen immer mit `--canopy` (Kronen sind Hindernis, nicht Boden) und die Kronenzahl im Bericht
  nennen — `0` beweist „das ist Gelände", `>0` heißt „Boden unter dem Dach gemessen". Zusätzlich: ein Satz wie
  „Tests OK" zählt nur mit der Zeile `Ran N tests … OK`; am 12.12. war `test_high_relief_needs_the_up_window` seit dem
  F-075-Fix rot, während der Offen-Eintrag „OK" behauptete (F-076 — Testwert 68 statt 69, `world()`-Semantik).
- **Zusatz (Weg statt Treppe):** eine 4-Blöcke-Wand auf der Luftlinie heißt nicht „Treppe graben" — erst Nord-Süd-Linien
  an mehreren x messen (`x566/x568/x588` = 0 Kanten), dann ist der Umweg der billigere Weg (29 statt 16 Punkte, 0 Blöcke).

## 2026-12-12 · Möbel im Dorf findet man nicht mit `locate`, sondern mit dem Block-Tag

- **Erkenntnis:** `locate structure` nennt nur die Struktur, `locate biome` sagt nichts über Blöcke,
  `data get entity @e[type=villager] Brain.memories` ist **leer** (`{}`), solange die Chunks nie getickt haben.
  `execute if block <x> <y> <z> #minecraft:beds` (Tag gültig, Gegenprobe mit `#minecraft:nosuchtag` →
  „Unknown block tag") fand das Bett in zwei Rastern: **`572/77/15` + `573/77/15`** (F-074).
- **Regel:** Möbel per Block-Tag zählen, grob (Schritt 2–4) → fein (Schritt 1) um jeden Treffer; die **y-Ebene
  nie überspringen** (Schritt 2 in y verfehlte y76/77 komplett, 3.697 Befehle ≈ 78 s). Werkzeug:
  `scripts/bed_hunt.py --x … --y … --z … --step … --forceload`.

## 2026-12-12 · „wasser" ohne y-Ebene ist kein Brückenplan — Wasser über Kopf braucht keinen Block

- **Erkenntnis:** `route_ground.py` nennt eine Zelle „wasser", sobald im Fenster foot…foot+2 Wasser steht, und
  sagt nicht, auf welcher Ebene. `608/−363` hat Wasser auf **y64** und festen Boden auf y62/y63 — aus „15 nasse
  Punkte = 14 Zellen" wurden 14 geplante Brücken, richtig sind **13** (F-072, RCON je y geprüft).
- **Regel:** Vor jedem Setzen die Wasser-Ebene **einzeln je y** prüfen: Wasser auf der Gehebene ⇒ ein Block auf
  genau dieser Ebene; Wasser nur darüber ⇒ **kein** Block (sonst wird der Block unter dem Boden verbuddelt).
  `scripts/bridge_plan.py` liefert Setz-Ebene, Ranken (vorher abbauen) und Materialzahl; `--verify` prüft nach
  dem Bauen jede Zelle auf `cobblestone`. Auflage unter Wasser ist eine Notiz, kein Veto — Blöcke halten sich selbst.

## 2026-12-12 · Ein 8-Block-Raster ist kein Wegbeweis — es liefert trockene Zellen zwischen Wasserflächen

- **Erkenntnis:** Wasser-Maske auf y62 über x520…700 / z−480…0 (Schritt 8, 1.464 Zellen): die Basis liegt auf einer
  trockenen Insel von 76 Rasterzellen, der Dorf-Verbund hat 977 — die Verbindung sieht wie **eine** nasse Zelle aus
  (x600…632 / z−392…−376). Bei Schritt 2 zerfällt genau dieser Anmarsch in 13 nasse Punkte zwischen z−460 und −402,
  und `route_mask.py --route … --route-step 2` meldet 19 nasse von 291 Punkten (Exit 1).
- **Regel:** Wege nur mit **≤2 Blöcken** Abtastung belegen; ein grobes Raster darf nur die Suchrichtung liefern,
  nie „trocken". Und: `execute if block <x> 62 <z> minecraft:water` auf **einer** y-Ebene ist die Fußprobe —
  Wasser in y59…61 unter festem Boden ist kein Hindernis, ein 4-Ebenen-Check macht die Karte nur scheinbar nasser.

## 2026-12-12 · Ein getracktes State-Log macht `git pull --rebase` unbrauchbar

- **Regel:** Immer `git -c rebase.autoStash=true pull --rebase` als ersten Schritt — `state/rcon.jsonl` ist
  tracked und von jedem Lauf dirty, ohne Autostash bricht Schritt 1 mit Exit 1 ab und der Lauf arbeitet auf
  einem alten Stand (F-054, belegt 00:00).
- **Regel (dauerhaft, 00:16):** Laufzeit-Logs werden **nicht** tracked — hängt ein Skript bei jedem Aufruf an
  eine Datei an, gehört sie in `.gitignore` + `git rm --cached`; der autoStash bleibt nur Notnagel. Beleg:
  `git status` nach einem echten `rcon.py`-Aufruf leer, `git pull --rebase` Exit 0.
- **Regel (00:20):** Prüfwerkzeuge trennen „keine Daten" (**Exit 3**) von „geprüft und rot" (Exit 1) — ein
  Traceback bei fehlender Verbindung liest sich sonst als Mangel (F-055, belegt an `bauabnahme.py`/`task_review.py`).
- **Regel (00:22):** RCON-Messungen nicht über `scripts/rcon.py` pro Zelle fahren (neuer Socket je Aufruf:
  783 Zellen liefen >180 s und wurden gekillt); eine persistente Verbindung schafft dasselbe in 70 s.
- **Regel (00:52):** Ein Guss verbraucht die Quelle — **1 Eimer = 1 Obsidian**, `lava_bucket` stapelt nicht.
  Vor einem N-Guss-Plan die Materialseite rechnen (N Eimer = 3N Eisen) und die Standzelle **neben**, nie über
  der Deckenzelle wählen, sonst fehlt nach dem Öffnen der Boden (`scripts/pour_plan.py` prüft beides).
- **Regel (05:05):** Stand- und Anmarschzellen sind **Grabeaufwand**, nicht Annahme — jede geplante Standzelle
  vor dem Gussplan per RCON auf `air` prüfen (belegt: `portal_site.py` plante `640/−54/−492` als Standzelle, RCON
  → `deepslate` *Test passed*, 282/282 Zellen im Umfeld fest; F-056). Ein Plan, dessen Stellung im Fels liegt,
  ist nicht ausführbar, egal wie gut die Zielgeometrie passt.
- **Regel (05:49):** Geometrie **einmal** definieren — nach jeder Umroute jedes Werkzeug prüfen, das denselben
  Punkt noch selbst hartkodiert (`pour_plan.py` rechnete mit Schachtfuß `650/−54/−493`, die Spirale lag seit F-059
  bei x647…648 → BFS-Start = Fels, Abstände falsch). Start-/Fußzelle aus dem Plan-Modul ableiten und mit einem
  Test aneinanderbinden (F-060, belegt: `--verify` 10/10 Quellen, 0 Abweichungen).

## 2026-12-12 · Ein Höhensprung in der Wegkette heißt meist „die Kette steigt auf eine Säule" — den Knoten entfernen, nicht Nachbarn einfügen

- **Erkenntnis:** die 13 +2/+3-Kanten des West-Anmarschs (F-067) sind fast alle Zielzellen mit Geh-Level 65
  (= fester Block auf y64, z. B. `mangrove_roots`), umgeben von Level 63. Ein Dijkstra „Kante a→b" kann sie
  **prinzipiell nicht reparieren**, weil die letzte Kante auf die Säule +2 bleibt — erst ein Fenster, das die
  Säule aus der Kette nimmt (`(i−2, i+3)`), brachte 13/13 auf 0 offene Kanten (`route_ground.py` Exit 0).
  Mit dem engeren Fenster `(i−1, i+2)` blieben 6 Kanten offen (erster Anlauf, `route_repair.py`).
- **Regel:** Bei einem Stufenbefund zuerst prüfen, **ob die Problemzelle selbst der Höcker ist** — dann Umweg um
  sie herum planen und sie streichen, nicht zwischen zwei Knoten vermitteln. Und: Wasser im Umweg mit Kosten
  bestrafen (40), sonst kauft der Dijkstra die Reparatur mit neuen Brückenzellen (F-070: 7 statt 5 nass).

## 2026-12-11 · Ein Lavasee ist Quellen, eine Pfütze nicht — Quellen zählen heißt `lava[level=0]` je Zelle

- **Erkenntnis:** Der y−8-See (657/−8/−468) hat 25 Lavazellen und **1** Quelle; die Tiefenseen bei
  y−57…−55 haben Pools mit **34/34** und **23/23** Quellen (RCON je Zelle geprüft, `scripts/lava_sources.py`).
  Natürlich generierte Seen sind komplett stehend, kleine Pools und Rinnsale nicht — die Zellenzahl sagt
  nichts über die Zahl der gießbaren Obsidian-Blöcke.
- **Regel:** Für Obsidian nie Lavazellen zählen, sondern `execute if block <zelle> minecraft:lava[level=0]`
  je Zelle; und vorher eine **Property-Kontrolle** fahren (`water[level=0]` *passed* / `water[level=1]`
  *failed*), sonst filtert die Klammer-Syntax womöglich gar nicht. Grob-Raster (4) → Feinscan um jeden
  Treffer ist 20× billiger als das volle Volumen; jede Fundstelle zusätzlich mit eigener RCON-Verbindung
  gegenprüfen (LEARNINGS 19:30, Batch-Reader-Lüge).
- **Zusatz:** `execute if block` antwortet für nicht geladene Chunks nicht mit *failed* — ein Skript, das
  „kein passed" als Nein liest, behauptet Abwesenheit. `lava_sources.py` wirft dort RuntimeError;
  `forceload add/remove` + `forceload query` gehört zum Beweis (F-042-Klasse).

## 2026-12-11 · „Die nächsten Treffer" einer Block-Suche sind die unerreichbaren

- **Erkenntnis:** `/scan?block=minecraft:gravel` liefert distanz-sortiert, also zuerst den Kies im
  alten Tunnel (y55, unter Stein): 11 Aufrufe endeten als `no path`/`stuck`, 0 Kies. `flint_hunt.py`
  reichte die Rohliste ungefiltert weiter — der Höhenfilter fehlte (F-003).
- **Regel:** Bei Block-Suchen die **Erreichbarkeit** mitfiltern (Höhe relativ zur Bot-Ebene **und**
  Zelle darüber offen), nie die Rohliste abarbeiten; wasserbedeckte Zellen ausschließen, sonst
  wiederholt sich die Uferfalle (F-024/F-005).

## 2026-12-11 · „Wasser ist kein Weg" war eine Zeile im Planer, nicht die Physik

- **Erkenntnis:** `Terrain.passable()` warf **jede** `FluidState` aus dem A*-Graphen; eine 3-Block-Pfütze
  erzwang deshalb Umweg oder `no path` — obwohl der Client schwimmen kann. Dabei war der Ausstieg
  doppelt kaputt: `hazardAhead()` verweigerte Wasser **voraus** auch dann, wenn der Bot schon im Wasser
  stand, und `nearestWalkable()` als Uferziel lieferte die eigene Wasserzelle zurück (Kreis im Becken).
- **Regel:** Ein Weg verbieten heißt nicht, die Zelle aus dem Graphen werfen — Fluidzellen brauchen eine
  eigene Knotenklasse mit **Tiefe ≤ 2**, festem Boden und einem trockenen Standplatz ≤ 4 Blöcke
  (`Terrain.waterCrossable`), Kosten ×3 und einem Abbruch bei Sauerstoff < 50 %. Und: der Fluchtpunkt
  muss **trocken** gesucht werden (`nearestDry`), sonst ist das Ziel die Pfütze selbst (F-008).

## 2026-12-11 · Ein toter Token gehört nicht in den Start — sonst 20-s-Schleife statt Fehler

- **Erkenntnis:** `launch_fabric.py` warnte bei nicht erneuerbarem Token und startete trotzdem; der Client
  verband sich 40 Minuten lang alle 20 s mit 401 (Serverlog nur „Disconnected"), der Prozess hatte
  `30min 17s` CPU und `1,1 GB` Peak — und im Journal stand keine Zeile, die den Grund nennt. Jetzt prüft
  `resolve_account()` den Token gegen `/minecraft/profile`; harter 401 → Exit 3 + `ms_login.py`-Hinweis,
  `RestartPreventExitStatus=3` beendet die Schleife (1 Zeile, Unit `failed`). Netzfehler blockieren nicht.
- **Regel:** Ein Dienst, der mit einem nachweislich ungültigen Credential startet, versteckt den Fehler
  teuer. Credential vor dem Start prüfen, bei hartem 401 **nicht** starten (eigener Exit-Code +
  `RestartPreventExitStatus`), aber Netzfehler dürfen den Start nicht verhindern (sonst startet nichts
  mehr, wenn der Prüf-Endpunkt kurz weg ist).

## 2026-12-11 · Ein Reconnect-Loop ist erst ein Token-Problem, dann ein Mod-Problem

- **Erkenntnis:** nach dem Jar-Deploy (19:21:52) verband sich der Client alle 20 s neu, Serverlog nur
  `SuperAnii lost connection: Disconnected` (kein „joined"), Client 401 auf `/player/attributes` und
  Realms; `/state` blieb `no player (menu or connecting)`. Kein Stacktrace, keine Mod-Meldung.
  Die Probe `GET https://api.minecraftservices.com/minecraft/profile` mit dem Token aus
  `~/.secrets/aibrain-account.json` → **HTTP 401**: der Access-Token war abgelaufen, `launch_fabric.py`
  benutzt ihn statisch ohne Refresh.
- **Regel:** Bei „verbindet, kommt aber nicht rein" zuerst den Token gegen
  `api.minecraftservices.com/minecraft/profile` prüfen (401 = Token, nicht Mod, nicht Server), erst
  danach Jar/Server verdächtigen — und den Deploy nicht als Ursache in die Logs schreiben, wenn nur die
  Zeit zusammenfällt.
- **Regel (11.12. 19:48):** Ein Token ohne `refresh_token` in derselben Datei, die der Dienst liest, ist
  eine Sackgasse — `ms_login.py` schrieb nach `mc-account.json`, der Dienst liest `aibrain-account.json`.
  Beim Speichern immer: Datei = Service-Pfad, MS-Refresh-Token mit ablegen, und beim Start
  `scripts/mc_token.py` prüfen/erneuern lassen (`launch_fabric.py`, Warnung statt stiller Reconnect-Loop).

## 2026-12-11 · Ein Eimer-Aufruf „ok" ist kein Weltbeweis — und der Guss trifft die Nachbarzelle

- **Erkenntnis:** `/bucket/empty?x=652&y=31&z=-492` antwortete `ok:true` mit
  `result: Success[swingSource=PREDICTED …]`, `source:false`; die Wasserquelle entstand aber bei
  **651/32/-493** (RCON `water[level=0]`), lief in die Lavakammer (30 Zellen) und machte die einzige
  Lavaquelle (`650/28/-493`) zu Obsidian. Mit `lava_bucket` in der Hand verweigert derselbe Endpunkt:
  „hand ist minecraft:bucket, nicht minecraft:water_bucket" (hart auf `water_bucket` verdrahtet).
- **Regel:** Eimer-Aktionen zählen nur mit Serverzelle: nach `/bucket/*` **die Zielzelle und die
  Nachbarzellen** per RCON lesen (nicht nur `ok`), und „PREDICTED" in der Antwort = Client-Vorhersage,
  kein Beweis. Für Lava ist der Endpunkt derzeit untauglich (F-045/F-046).
- **Zusatz (eigene Prüfskripte):** der Batch-Reader aus `block_probe.Session` meldete in diesem Lauf
  „water" für eine Zelle, die per Einzelaufruf `scripts/rcon.py` Luft war — Beweise je Zelle mit
  eigener RCON-Verbindung gegenprüfen, nicht aus einem Sammel-Scan glauben.

## 2026-12-11 · Ein Dig-Pfad kennt keine Eigentumsgrenzen — Hauswände sind für A* nur „teures Gelände"

- **Erkenntnis:** `Terrain.breakCost` gab jedem abbaubaren Block denselben Preis (`DIG_COST = 5`);
  ein Ziel draußen war damit durch 1–2 Wandblöcke „billiger" als der Weg ums Haus/durch die Tür.
  Belege: `digging 679,64,-494` (17:52) bzw. `680/64–65/-491` (17:24) wurden Luft, jedes Mal beim
  Verlassen des Hauses.
- **Fix:** zwei Sperren statt Preistuning — (a) `OWN_BLOCKS`: jede per `/place` bestätigte Zelle ist
  für den Planer unantastbar, (b) `built()` bannt gebaute Typen (Planks/Türen/Falltüren/Wolle,
  Cobblestone, Stone Bricks, Bricks, Glas/Pane, Crafting Table, Chest, Furnace, Fackeln).
- **Regel:** Ein Weg, der eigene Bauten durchbricht, ist kein Weg. Vor jedem neuen Blocktyp in der
  Bot-Welt prüfen, ob er in `built()` gehört; Naturstein/Erde/Blätter bleiben grabbar, sonst
  sterben Tunnel und Urwaldwege. Eine Sperre, die den *einzigen* Eingang (Tür) mitnimmt, braucht
  sofort den Gegenpart: Tür als Knoten + `openDoorOnPath`-Rechtsklick — sonst `no path` ins eigene Haus.

## 2026-12-11 · Ein „Stufenschacht" ohne Auflage ist kein Weg — der Graph braucht Boden

- **Erkenntnis:** Die als Treppe geplante Route (`700/62 → 701/61 → … → 701/57`) war komplett Luft
  (nur `701/56` fest); A* fand weder hinauf noch hinunter einen Pfad. Mit sechs echten Stufen
  (Auflage `702/57 … 707/62` fest, je 2 Zellen Kopfraum Luft) lief derselbe `/goto 700 62 -436` aus
  dem Schacht als `arrived` — ohne eine Zeile Pathfinder-Änderung.
- **Regel:** Vor „der Planer kann keine Treppe" erst die Geometrie messen (`execute if block <stufe-1>
  … air` muss *Test failed* sein): ein Aufstieg braucht je Stufe einen festen Block als Auflage und
  2 Luftzellen darüber. Erst wenn das steht und A* weiter `no path` sagt, ist der Graph schuld.

## 2026-12-11 · Offenes Container-Menü ist kein Hand-Desync mehr

- **Erkenntnis:** Bei offenem `CraftingScreen` (`/use` auf die Werkbank → `menu: CraftingMenu`) änderte
  `/hotbar?item=minecraft:crafting_table&slot=0` den Server-Handslot mit: RCON `SelectedItem` ging von
  `stone` auf `crafting_table` — `setSelectedSlot` synchronisiert also auch bei offenem Menü.
- **Regel:** Für einen echten `/place`-Cleanup-Test (F-034) reicht „Menü offen + `/hotbar`" nicht; den
  Desync anders erzeugen oder den Cleanup über einen absichtlichen Item-Tausch im selben Tick provozieren.

## 2026-12-11 · „Drop verloren" war Vanilla: `stone` droppt `cobblestone`, und der Drop lag im Block darunter

- **Erkenntnis:** `/mine` auf einen gesetzten `stone`-Block senkte `stone` 2 → 2/3 wie erwartet, aber
  „kein Drop gefunden" — die Item-Entität hieß **`cobblestone`** und lag bei `[681.875, 63.0, -486.30]`,
  also eine Zelle **tiefer** in der `grass_block`-Grundzelle; `/goto` dorthin meldete `ok:true` ohne
  Bewegung. Der scheinbare Drop-Verlust in F-035 hat dieselbe Form.
- **Regel:** Beim Einsammeln die **Drop-ID** prüfen, nicht die Block-ID (Stein → Bruchstein, Erz → Roherz),
  und die Item-Position (y) mitlesen, nicht nur den Radius — Items unter der Abbauzelle liegen im Boden.
- **Zusatz:** Ein zweiter Fehlschluss derselben Klasse: „kein Werkzeug, also kein Drop" war hier falsch —
  auch mit der Spitzhacke in der Hand kam `cobblestone`, nur eben an der falschen Stelle gesucht.

## 2026-12-11 · `/place` in die eigene Kopfzelle: Guard prüft nur, was er sieht

- **Erkenntnis:** `/place?x=679&y=64&z=-486&item=minecraft:stone` → `{"ok":true,"detail":"placed
  679,64,-486"}`, während der Bot unverändert auf `[679.50, 63.00, -486.30]` stand — die Zelle ist seine
  Kopfzelle (Box y63.0–64.8), der F-029-Guard (`ConnectorClient:1741`) trat nicht weg.
- **Regel:** Ein Platzierungs-Guard muss **Fuß- und Kopfzelle** gegen die Spieler-Box prüfen; ein
  erfolgreiches `placed` auf die eigene Zelle ist kein Erfolg, sondern ein Körper im Block (F-036).

## 2026-12-11 · `AABB.intersects` verpasst die Blockkante — Zellbereich floren

- **Erkenntnis:** Der F-036-Guard (`player.getBoundingBox().intersects(new AABB(cell))`) schlug nicht an,
  weil die Box bei `z = -486.00` **exakt** auf der Blockgrenze endete; `intersects` ist strikt (`maxZ > minZ`)
  und liefert dort `false`. Deshalb setzte `/place` einen Block in die eigene Kopfzelle.
- **Regel:** Körperzellen nie per `intersects`, sondern als Zellbereich aus `floor` beider Box-Ecken prüfen
  (`occupiesCell`); Augenzelle (= Kopfzelle) → `ok:false` „Ziel ist eigene Koerperzelle", übrige Körperzellen
  → wegtreten bis 60 Ticks, danach ehrlich `ok:false` (nie in den eigenen Körper bauen).

## 2026-12-11 · Wand-Schaden reproduzieren heißt: Hülle scannen, nicht die eine Zelle

- **Erkenntnis:** Ein Shell-Scan (170 Rand-/Dachzellen, eine RCON-Verbindung) vor/nach jedem Aufruf
  zeigte, dass `/place` + `/mine` auf `679/64/-486` und `/mine` auf die leere Zelle die Südwand
  **nicht** antasten. Die in F-035 verdächtigte Aufruf-Folge ist damit entlastet.
- **Regel:** Ursachenbehauptungen („/mine gräbt die Wand") nur mit Vorher-/Nachher-Scan der ganzen
  Hülle belegen — eine Einzelzellen-Prüfung verwechselt Ursache und Zufall (F-035).

## 2026-12-11 · Ein Auto-Cleanup ohne Vorher-Zustand baut die Wand ab, die es schützen soll

- **Erkenntnis:** Der F-034-Fix sollte einen falsch platzierten Block wieder abbauen. Ohne die Info
  „Zelle war vor dem Klick Luft" hätte derselbe Code bei `/place` auf eine **belegte** Zelle den
  bestehenden Wandblock abgebaut (Test A: `676/64/-488` war diorite, Anfrage `item=stone`).
- **Regel:** Jede Rückabwicklung merkt sich den Zustand **vor** der Aktion (`placeTargetWasAir`) und
  greift nur, wenn die Änderung nachweislich von ihr stammt; belegte Zelle = `ok:false`, nichts anfassen.
- **Zusatz:** `/place?item=` bedient nur Hotbar 0–8 — Rucksack-Item vorher per `/hotbar`/`/swap` holen,
  sonst `{"ok":false,"detail":"item not in hotbar"}`.

## 2026-12-11 · Rechtsklick-Serie auf leeren Cursor nimmt das Item wieder heraus

- **Erkenntnis:** `/smelt count=3` mit **1** Plank im Inventar plante 2 Rechtsklicks: der erste legte den
  Plank in den Brennstoff-Slot, der zweite (Cursor leer) nahm ihn wieder auf, der Abschluss-Klick legte
  ihn zurück ins Inventar. Ergebnis: 3 Cobblestone im Ofen, 0 Brennstoff, `0/3 im Ofen` bis zum Abbruch.
- **Regel:** Container-Klick-Serien auf `min(noetig, stack.getCount())` begrenzen und Erfolg über den
  **Zuwachs** (Bestand vor dem Lauf) messen, nie über den Gesamtbestand im Inventar (F-026).

## 2026-12-11 · `/place?item=` prüft nur die Client-Hotbar, gesetzt wird der Server-Stack

- **Erkenntnis:** Nach einem `/hotbar`-Move bei offenem Ofen-Menü hielt der Server `diorite`, der Client
  glaubte `cobblestone`. `/place … item=minecraft:cobblestone` meldete `failed to place … (dort:
  minecraft:diorite)` — die Zelle war aber vorher Luft und **danach** diorite: der Weltzustand hat sich
  geändert, obwohl die Antwort `ok:false` sagte.
- **Regel:** Nach jedem `/place` den Block gegen das **angeforderte** Item prüfen (nicht nur „nicht Luft");
  bei Abweichung den gesetzten Block abbauen und einsammeln, sonst bleibt ein Fremdblock im Bauwerk (F-034).

## 2026-12-11 · Ein `return` im Tick schlägt jede Bewegung tot — Schritt-Logik vor dem Abbruch

- **Erkenntnis:** Der `/place`-Fix für F-029 setzte `walkTarget` und kehrte aus der Tick-Schleife
  zurück; die Bewegungsphase lag **hinter** dieser Stelle, also wurde `walkTarget` nie abgearbeitet —
  der Bot blieb stehen und die Antwort war `kein Serverbeweis nach 5s`. Nach dem Auslagern von
  `steerWalk()` und Aufruf vor dem `return` lief derselbe Aufruf: `placed 676,63,-487`.
- **Regel:** Vor jedem frühen `return` in der Tick-Schleife prüfen, welche Phase danach noch laufen
  muss; Bewegung/Steuerung in eine Methode ziehen, die auch der Abbruchpfad aufruft.
  Zusatz: Der Tick ist `static` — Hilfsmethoden dort ebenfalls `static`, sonst Build-Fehler.

## 2026-12-11 · Erfolg erst melden, wenn der HTTP-Aufruf den Weltzustand gesehen hat

- **Erkenntnis:** `/place` antwortete `ok:true` beim Absetzen des Klicks; der 5-Tick-Check lief erst
  danach im Tick und schrieb nur `lastDetail`. Derselbe Aufruf lieferte für die Zelle `676/63/-487`
  je nach Stellung `ok:true`+`Test passed` (aus 3,7 Blöcken) oder `ok:true`+`air` (aus 1 Block).
- **Regel:** Eine Mod-Aktion antwortet erst, wenn ihr eigener Bestätigungsschritt gelaufen ist
  (Klick + `CONFIRM_TICKS`, Ergebnis als `ok`/`detail`), nie auf die Client-Vorhersage — Muster:
  `placeOutcome` (volatile, vom Tick gesetzt, HTTP-Thread pollt mit Deadline).

## 2026-12-11 · Ein grüner Einzeltest verdeckt einen roten Push-Gate — F821 traf `main`

- **Erkenntnis:** `64f777c` (12:17) baute `agent_trace.emit(...)` in `scripts/connector_agent.py` ein,
  ohne `import agent_trace`; `ruff check --select F scripts/` meldete 5× F821, `scripts/check.sh --quick`
  Exit 1. Nur der Unit-Test-Lauf (88 ok) war grün — der Web-Agent wäre beim ersten Modellaufruf gestorben.
- **Regel:** Vor jedem Commit `scripts/check.sh --quick` laufen lassen (F-Regeln + Tests), und bei
  „Tests OK, Gate rot" den ruff-Block lesen, nicht die Testzeile.

## 2026-12-11 · Neustart-Gate messbar machen: Stub-Zustand statt echtem Dienst

- **Erkenntnis:** `scripts/safe_restart.sh` ließ sich ohne echten Neustart prüfen: `--state-url` auf
  einen Stub mit `path=5/detail=walking` → Exit 3, auf einen toten Port → Exit 3, echter Idle-Zustand
  mit `--dry-run` → Exit 0; `journalctl … | grep -c "Started aibrain-client"` blieb bei 36.
- **Regel:** Verhaltensgates („nur im Idle neu starten") gegen einen injizierten Zustand testen
  (`--state-url`/`--restart-cmd`), nicht gegen den laufenden Dienst — sonst kostet der Test genau die
  Neustarts, die er verhindern soll (F-016/F-017).

## 2026-12-11 · RCON aus dem Cron-Lauf: falscher Env-Name, Tailscale-Route dicht

- **Erkenntnis:** `100.72.111.97:25575` aus `~/.secrets/aibrain-mc.env` gab von htpc „Connection refused";
  `scripts/rcon.py` liest `AIBRAIN_RCON_PASSWORD` (Default `aibrain-test`), das Env liefert
  `AIBRAIN_MC_RCON_PASSWORD` → über einen Tunnel kam „RCON authentication failed". Mit
  `ssh -f -N -L 25575:100.72.111.97:25575 pils` und `--password "$AIBRAIN_MC_RCON_PASSWORD"` lief `list`.
- **Regel:** Vor jedem Lauf zuerst `--host 127.0.0.1 --port 25575 --password "$AIBRAIN_MC_RCON_PASSWORD"`
  über den SSH-Tunnel prüfen; „refused" heißt Route, „auth failed" heißt Variablenname (F-025).

## 2026-12-11 · `/smelt` liest nur das Spieler-Inventar — Restgut im Ofen bleibt liegen

- **Erkenntnis:** `count=3, fuel=mangrove_planks` (2 Planks im Inventar) schmolz genau 1 Glas, dann
  `lit_time_remaining: 0`; ein zweiter Aufruf antwortete `"kein sand im Inventar"`, obwohl 2 Sand im Ofen
  lagen. Ein Plank = 15 s = 1,5 Items, für 2 Items braucht es 2 Planks.
- **Regel:** Vor dem Schmelzen Brennstoff rechnen (`ceil(n/1,5)` Planks) und bei leerem Ofen den Ofen
  abbauen (Drops = Ofen + Inhalt), neu setzen, dann schmelzen (F-026).

## 2026-12-11 · `/goto` antwortet `ok:true` vor der Ankunft — `/mine` danach ist ein Leerlauf

- **Erkenntnis:** `/goto 676 64 -493` → `ok:true`, direkt danach `/mine 677 65 -494` → `ok:true`, die Zelle
  blieb `jungle_planks`; mit 3 s Wartezeit lief dasselbe `/mine` in 2,8 s durch (`air`).
- **Regel:** Nach `/goto` warten, bis `/state` `arrived`/`idle` und die Zielposition meldet, erst dann
  `/mine`/`/place` — und jede Aktion per RCON nachlesen (F-027).

## 2026-12-11 · `/hotbar` meldet `moved:true`, die Server-Hand bleibt leer — `/swap` hilft

- **Erkenntnis:** `/hotbar?item=minecraft:glass&slot=0` → `moved:true, from:18`, RCON `SelectedItem`
  danach „Found no elements matching SelectedItem"; `/swap?from=18&to=0` (Container-Klick) brachte das
  Glas sofort in die Hand (`{count: 3, id: "minecraft:glass"}`).
- **Regel:** Hotbar-Wechsel per `/swap` machen und mit `data get entity SuperAnii SelectedItem` prüfen;
  `/hotbar ok:true` ist kein Beweis (F-015).

## 2026-12-11 · `execute if block … minecraft:jungle_door` matcht keine Tür (State fehlt)

- **Erkenntnis:** `execute if block 677 64 -488 minecraft:jungle_door` antwortete leer, obwohl
  `/block` dort `minecraft:jungle_door` zeigte; mit `[half=lower]` / `[half=upper]` kam
  „The game time is …" (= passed). Der Beweis ohne State war ein falscher Fehlalarm.
- **Regel:** Türen immer mit State prüfen (`minecraft:jungle_door[half=lower]`), sonst gilt eine
  stehende Tür als fehlend (F-021).

## 2026-12-11 · `/place` ok und `/block` planks, Minuten später serverseitig wieder Luft

- **Erkenntnis:** `680/64/-490` war nach `/place` per `/block` `mangrove_planks`, kurz darauf per
  RCON `air` — Bot idle, kein Restart, kein `/mine` dazwischen. Erst der zweite `/place` hielt
  (RCON `mangrove_planks` → Test passed).
- **Regel:** Nach jedem `/place` **RCON** gegenprüfen (nicht `/block`); bei Abweichung erneut
  setzen und wieder prüfen (F-022).

## 2026-12-11 · `/goto` gräbt fremde Zellen — auch ohne `/mine`-Aufruf

- **Erkenntnis:** `/goto 688 64 -511` meldete `detail: digging 680,64,-490`; die Ostwandzellen
  `680/64/-490` + `680/65/-490` wurden Luft, die Wandfackel fiel heraus (RCON `air`, Licht 2→1).
  Später meldete `/goto 690 62 -511` `digging 691,63,-510`.
- **Regel:** Nach jedem `/goto`/`/mine` den Wandring per RCON-Scan (y64–66, `if block … air`)
  prüfen; „arrived" im `/state` beweist keine unbeschädigte Umgebung (F-023).

## 2026-12-11 · Sand am Wasserrand: Abbau lässt Wasser nachströmen, Drops sind weg

- **Erkenntnis:** `690/62/-510` und `690/62/-511` waren trockene Strandzellen (y63 Luft), nach
  `/mine` beide `minecraft:water` (RCON), `sand: 0` im Inventar.
- **Regel:** Sand/Kies nur abbauen, wenn die Nachbarsäule **kein** Wasser auf gleicher Höhe hat
  (vorher `/block` je Nachbarzelle) — sonst ist der Drop verloren (F-024, F-005).

## 2026-12-11 · `/hotbar` + `/place` „ok:true" bei leerer Server-Hand

- **Erkenntnis:** Nach mehreren `/place` in Folge meldete `/hotbar` `moved:true` und jedes
  `/place` `{"ok":true}`, die Zellen blieben aber `air`; RCON `SelectedItem` sagte
  „Found no elements matching SelectedItem“. Nach Dienst-Restart setzten dieselben Aufrufe
  `680/64/-493`, `680/65/-493` (mangrove_planks) und `675/63/-491` (cobblestone).
- **Regel:** Vor jeder Platzier-Serie `SelectedItem` per RCON prüfen; ist die Antwort leer,
  erst Dienst-Restart, dann platzieren — `/hotbar ok:true` beweist keinen Server-Slot (F-015).

## 2026-12-11 · `/place` mit `ok:true` und leerer Zelle: Blickwinkel des Bot-Körpers

- **Erkenntnis:** Bodenlauf 11:45 — 7 von 24 Zellen blieben nach `/place` (`{"ok":true}`) Luft
  (`677…679/63/-490`, `676…679/63/-492`), alle in der Nähe der eigenen Standzelle. Nach
  `goto 675 64 -493` (Ecke) und erneutem Lauf wurden alle 7 gesetzt.
- **Regel:** `ok:true` von `/place` ist kein Beweis — Zelle per `/block` nachlesen; bei Luft den
  Bot eine Ecke weiterstellen und wiederholen (F-012).

## 2026-12-11 · `/mine` über Kopfhöhe gräbt die Wand daneben

- **Erkenntnis:** `/mine?x=675&y=66&z=-491` (3 Blöcke über dem Bot, außerhalb der Sichtlinie)
  meldete `digging 674,64,-490` und machte die Westwandzelle Luft (RCON `air`); dieselben
  Blöcke von innen (Fußposition `677/63/-489`) liefen sauber.
- **Regel:** Blöcke über Kopfhöhe nur mit Sichtlinie aus dem Innenraum abbauen; `/mine`-Ziel
  vorher per `/block` und Abstand prüfen (F-013).

## 2026-12-11 · `craft` meldet die gewünschte ID, baut aber die Familie

- **Erkenntnis:** `/craft?item=minecraft:jungle_planks` meldete `craft/status {wanted:1, made:3,
  "3x minecraft:jungle_planks"}`, verbrauchte aber die 3 `mangrove_log` und legte **12
  `mangrove_planks`** ins Inventar; `jungle_log` blieb liegen (RCON). Erst als nur noch ein
  `jungle_log` da war, kamen echte `jungle_planks`.
- **Regel:** Nach jedem `/craft` die **Item-ID** des Ergebnisses per RCON-Inventar prüfen, nicht
  `ok:true`/`craft/status` glauben — Holzarten sind für die Rezeptsuche offenbar austauschbar (F-007).

## 2026-12-08 · Ein Gegner, der vor dem Taskstart stirbt, beweist nichts

- **Erkenntnis:** In B7 stand der Zombie im `setup`, also **bevor** `gather_wood` eingereiht wurde.
  Die Läufe 11–23 waren alle „PASS" (Holz +12, `bench_zk 1`, lebt), aber mit `interrupts: 0` — der
  Zombie war beim Taskstart längst erledigt oder verbrannt (`time set day`). Ein grüner Haken ohne
  Unterbrechung sagt nichts über die Reflexschicht; reps 9/10 kippten zusätzlich auf `bench_zk 0`,
  weil der Zombie nur im Tageslicht brannte.
- **Fix:** `bench_tasks.json` B7: `time set midnight` (Zombies verbrennen nicht) und
  `"delayed_setup": [{"after_s": 6, "commands": ["summon … zombie …"]}]`; `bench.py` startet den
  Block in einem eigenen Thread nach dem Taskstart. Seitdem tragen alle 10 Läufe `interrupts 1` und
  im Log `Reflex start type=FIGHT … → Reflex done: attack[… 1/1 defeated] → Resume gather_wood[1/10 …]`.
- **Regel:** Bei Angriffs-Tests muss der Gegner **nach** dem Taskstart entstehen und der Nachweis
  (`interrupts ≥ 1`, Reflex-Zeile im Log) in der Prüfung stehen — nicht nur „Bot lebt".

## 2026-12-07 · Der letzte Wegpunkt ist das Ziel, nicht ein Punkt am Weg

- **Erkenntnis:** `ReachRule.HORIZONTAL = 0.6` ist für Zwischenwegpunkte richtig (0,6 vor dem Wegpunkt heißt „weiterlaufen"), für den **letzten** falsch: die Zelle entscheidet über `floor(Pos)`. Gemessen 2026-12-06: `z = -30.94` (Türzelle, `floor -31`) → `walls 1/4`, `-31.06` (Mittelzelle, `floor -32`) → PASS. Ein halber Block Zufall entschied das Szenario.
- **Fix:** `WalkTask.FINAL_ARRIVE = 0.25` gilt nur für `index == path.size() - 1` (`reached(int, bot)`); `finish()` akzeptiert `arrived:true` nur bei `inGoalCell()` (gleiche Spalte, ±1 Höhe) und läuft sonst bis zu 20 Ticks auf den letzten Wegpunkt, danach `stopped in cell … next to the goal …` mit `cell` im JSON. Nachher: `position == start`, Distanz 0,000 in drei Läufen.

## 2026-12-07 · „In der richtigen Zelle" ist nicht „an der Zellmitte"

- **Erkenntnis:** Der erste Lauf nach Fix B bestand die Prüfung (`floor` 601), stand aber mit `z = 601.94` 0,44 von der Zellmitte — wer die letzte Dachzelle von innen setzt, bleibt nicht mittig. Die Prüfung liest `floor`, der Story-AC verlangt < 0,3.
- **Fix:** `BuildBoxTask.enterBox()` akzeptiert die Position erst bei ≤ 0,25 Abstand zur Zellmitte; sonst läuft es auf `Vec3.atBottomCenterOf(interiorFeet)`. Steht der Bot schon in der Zelle, gibt der Planer keinen Pfad (Zelle zu sich selbst) → `path = List.of(centre)`. Beleg: Distanz 0,000 statt 0,44.

## 2026-12-07 · Dachzellen brauchen eine Stützfläche: Rand zuerst

- **Erkenntnis:** Die Platzierreihenfolge sortierte jede Schicht nach Abstand zur Mitte, also kam die Dachmitte zuerst — ihre Nachbarn waren Luft, darunter der Bot-Kopf. Gemessen 2026-12-06 18:12: „left 2 roof gaps (96,140,-32 and 96,140,-31)" (Dachmitte und Türdach), die der Agent von Hand setzte.
- **Fix:** `BuildBoxTask.buildOrder(...)` kehrt nur die Dachschicht um (Rand zuerst, der liegt auf den Wänden auf) und hängt fehlgeschlagene Zellen **einmal** hinten an die Queue (`retried`). Beleg: drei Läufe `placed 21`, `gaps=0`, `BuildBoxTask ok` ohne `gap(s) left`.

## 2026-12-07 · `enterBox` zielte auf die Bodenschicht — und lief deshalb nie

- **Erkenntnis:** Das Ziel war `(mid, minY, mid)`, also eine **Schalen**zelle, die nach dem Bau solide ist. `!isAir → true` griff immer, der versprochene „walks you inside" passierte nie; der Bot blieb, wo das letzte `place_block` ihn ließ.
- **Fix:** `interiorFeet(...) = (mid, minY + 1, mid)`, Prüfung auf Luft in Fuß- und Kopfzelle, `entered`/`bot_cell` im Ergebnis-JSON. Beleg: `entered=true`, `bot_cell 600,101,601`, `data get entity AIBrain Pos` → `[600.5d, 101.0d, 600.5d]`.

## 2026-12-07 · Eine Prüfliste mit konkreten Item-IDs testet das Biom, nicht das Verhalten

- **Erkenntnis:** Der `wood`-Check von `wood-to-sword` nannte Eiche und Schwarzeiche. Die Survival-Welt ist ein Fichtenwald: Lauf 23:47:03 fällte sechs Fichten, craftete zehn Fichtenbretter, `sticks` und `sword` grün — `wood` FAIL, weil `minecraft:spruce_planks` in der Liste fehlte. Der Fehler stammt aus dem ersten Lab-Commit und fiel nur auf, weil die Welt inzwischen Fichte ist.
- **Fix:** `check_gained_wood()` summiert jede `*_log`/`*_planks`/`*_wood`-Familie statt einer Aufzählung. Beleg: Lauf 23:51:24 `wood family +10 (minecraft:spruce_planks +10)` → PASS.
- **Regel:** Prüfungen auf Familien (Suffixe) statt auf konkrete IDs, wenn die Weltgenerierung die Art bestimmt.


## 2026-12-07 · Ein PID-Lock war auf dem Mac keiner — `flock` ersetzt ihn

- **Erkenntnis:** `acquire_run_lock()` hielt einen Lauf nur über `state/lab.lock` + `Path("/proc/<pid>").exists()` auf. macOS hat kein `/proc`: dort galt **jeder** vorhandene Lock als veraltet und wurde gelöscht — faktisch kein Schutz. `survival_test.py`, `tame_test.py`, `blaze_test.py` nahmen den Lock gar nicht, obwohl sie denselben Server fahren.
- **Fix:** `scripts/serverlock.py` mit `fcntl.flock(LOCK_EX|LOCK_NB)` auf `<server_dir>/aibrain-lab.lock`. Der Kernel gibt ihn beim Prozessende frei, auch bei `kill -9`. `lab.py`/`survival_test.py` sperren `testserver-survival` (RCON 25576), `live_test.py`/`tame_test.py`/`blaze_test.py` sperren `testserver` (RCON 25575) — der Lock gehört zum Server, nicht zum Skript.
- **Beleg:** `survival_test.py` im Hintergrund → `lab.py --id wood-to-sword` **Exit 3**, `server busy: survival (pid 3049664 …)`; nach `kill -9` meldet `scripts/serverlock.py` `free` und `lab.py` startet ohne Löschen der Datei. 7 Unit-Tests in `scripts/test_serverlock.py`.

## 2026-12-07 · Eine `flock`-Datei darf man nicht löschen, um sie „freizugeben"

- **Erkenntnis:** `unlink` + Neuanlegen ist ein Rennen: Prozess A hält einen fd auf Inode 1, B legt Inode 2 an und sperrt ihn — beide glauben, den Server zu haben.
- **Fix:** Die Datei bleibt liegen; beim Halten wird sie gefüllt (`pid`, `host`, `purpose`, `started`), beim Freigeben geleert. `holder()` probiert die Sperre nicht-blockierend und liest nur dann die Halter-Info.

## 2026-12-07 · `ruff check` ohne Repo-Config meint 818 Regeln, nicht die Fehlerklasse

- **Erkenntnis:** Das Repo hat keine `ruff`-Konfiguration; `ruff check scripts/` (0.17.6) meldet **48** Alt-Stilbefunde (EXE001, PIE810, RUF100 …). Als Push-Gate wäre das nur Rauschen, und der eigentliche Vorfall (F821 nach einem Merge) ginge unter.
- **Fix:** `scripts/check.sh` prüft `ruff check --select F scripts/` — genau F821/F401/F811. Ergebnis: `All checks passed!`, `check.sh --quick` grün in 0,26 s.

## 2026-12-07 · Textuell sauberer Merge kann den Code kaputt machen → Gate nach dem Pull

- **Erkenntnis:** `b4e4f0f` mergte ohne Konflikt und entfernte dabei `import os`; `lab.py` starb danach mit `NameError`, bevor ein Szenario begann. Pull allein beweist also nichts.
- **Fix:** `scripts/sync_repo.sh` ruft nach dem Pull `scripts/check.sh --quick`; rot → Exit 1, der Lauf startet nicht. `--branch main` bricht zusätzlich auf jedem anderen Zweig ab (vorher zog `git pull origin HEAD` den Default-Branch des Remotes — gemessen an einem Wegwerf-Zweig).
- **Hook:** `.githooks/post-merge`/`post-rewrite` regenerieren `docs/PROGRESS.md` deterministisch; Aktivierung je Clone: `git config core.hooksPath .githooks`.

## 2026-12-06 · macOS: „Plugin not found" war ein TLS-Proxy

- **Erkenntnis:** Gradle meldete `Plugin net.fabricmc.fabric-loom 1.19.7 not found`, obwohl das Artefakt existiert.
- **Ursache:** Die Firma bricht TLS mit einer eigenen Root-CA auf, und diese fehlt im Truststore des JDK. Gradle meldet den Handshake-Fehler als „nicht gefunden".
- **Fix:** `scripts/mac/make_truststore.sh "<CN>"` baut `.local/certs/truststore.p12`, `scripts/mac/env.sh` setzt `JAVA_TOOL_OPTIONS`. Für die Container erzeugt das Skript ein `docker-compose.override.yml`.
- **Beleg:** Danach baut `gw . build` grün.

## 2026-12-06 · Loom 1.19.7 braucht Gradle auf JVM 25, und die Shell lief unter Rosetta

- **Erkenntnis:** `requires JVM 25, build uses Java 21`. Ein vorbelegtes `JAVA_HOME` zeigte auf openjdk@21. Außerdem startete Gradle als x86_64.
- **Fix:** `env.sh` pinnt JDK 25 (`AIBRAIN_JAVA_HOME`) und ruft `arch -arm64 ./gradlew` auf.

## 2026-12-06 · Python 3.13+ lehnt die Proxy-CA ab

- **Erkenntnis:** Im Connector-Image (Ubuntu 26.04, Python 3.14) scheiterte jeder Download mit `Missing Authority Key Identifier`.
- **Ursache:** Seit Python 3.13 gilt `VERIFY_X509_STRICT`, und die Firmen-CA erfüllt das nicht.
- **Fix:** Die Strenge nicht abschalten. Client, Assets und Fabric-Libraries einmalig auf dem Host mit Python 3.12 und `SSL_CERT_FILE=.local/certs/ca-bundle.pem` holen. Der Container bekommt sie als Bind-Mount.

## 2026-12-06 · MC 26.3 (SDL3) unter Xvfb braucht EGL

- **Erkenntnis:** Der Client stürzte mit `Couldn't find matching GLX visual` ab.
- **Fix:** `SDL_VIDEO_FORCE_EGL=1` in Kombination mit Mesa llvmpipe.
- **Zusatz:** Nach `docker compose restart` blieb `/tmp/.X99-lock` liegen. Xvfb startete dann nicht, und SDL meldete `No available video device`. Der Entrypoint löscht den Lock jetzt und wartet auf den X-Socket (819b385).

## 2026-12-06 · Kein linux-arm64 für den Client

- **Erkenntnis:** Mojang liefert die LWJGL-Natives für 26.3 nur für linux-x86_64.
- **Fix:** Der Connector-Container läuft mit `platform: linux/amd64` unter Rosetta.

## 2026-12-06 · itzg-Whitelist scheitert an Bot-Namen

- **Erkenntnis:** `WHITELIST=headlessbot` brach ab, weil es kein Mojang-Konto gibt. Echte Namen bekämen auf einem Offline-Server zudem die falsche UUID.
- **Fix:** `scripts/offline_users.py` schreibt `whitelist.json` und `ops.json` mit `nameUUIDFromBytes("OfflinePlayer:"+name)`. Beleg: Für Notch ergibt sich `b50ad385-829d-3141-a216-7e7d7539ba7f`.

## 2026-12-06 · Selftest: zwei falsche Ergebnisse

- **Erkenntnis:** Platzieren scheiterte mit „timeout placing block", wenn das Ziel keine Stütze hatte. Das Aufsammeln meldete PASS, obwohl das Item nie ankam.
- **Fix:** `SelfTestTask.chooseTarget` verlangt eine passierbare Zelle über festem Grund. Das Aufsammeln wartet, bis der Zähler mindestens den Startwert erreicht, und scheitert nach 60 Ticks.
- **Beleg:** `/aibrain selftest` meldet 7/7, das Inventar ist per RCON geprüft.

## 2026-12-06 · Spielerdaten überleben den Serverneustart

- **Erkenntnis:** Das Inventar eines Bot-Namens überlebt Container-Neustarts, weil es in `world/players/data/<uuid>.dat` liegt. Ein Survival-Lauf mit demselben Namen startet deshalb nicht leer.
- **Fix:** `survival_test.py` vergibt pro Lauf einen frischen Namen (`Surv%d%H%M`) und bricht ab, wenn das Startinventar nicht leer ist.
- **Zusatz:** Auch der Tod wird gespeichert. Ein toter Connector-Bot verbindet sich mit Health 0 neu und bleibt tot (Auto-Respawn ist Task 7).

## 2026-12-06 · Jede achsparallele Stufe hoch blieb hängen

- **Erkenntnis:** `move_to` meldete `stuck at … heading to waypoint`, obwohl Stufe und Kopfraum frei waren. Reproduziert per RCON: `tp` auf 6.5 66 1.5, dann `goto 6 67 3`.
- **Ursache:** `stepToward` hebt den Bot erst, wenn der Mittelpunkt in der Stufenzelle liegt. Die Hitbox-Prüfung `fits()` (seit 15dada4) verweigert den Schritt aber schon 0,3 Blöcke vorher. Das Zentrieren setzte den Bot dann auf dieselbe Stelle zurück.
- **Fix:** `resolveStepY` hebt den Bot, sobald die Hitbox die Stufe berührt und der Wegpunkt höher liegt. Das gilt nur, wenn die Zellen-Logik y nicht schon verändert hat (4d51844).
- **Beleg:** Im Korridor mit Stufe meldet `goto 206 101 201` arrived nach 21 Ticks.

## 2026-12-06 · Der Connector grub vom Server abgelehnte Blöcke endlos

- **Erkenntnis:** `continueDestroyBlock` sagt den Abbruch im Client voraus. Der Block ist lokal sofort Luft, der Pfad wird neu geplant und der Timeout beginnt von vorn. Lehnt der Server den Abbau ab (Spawn-Schutz), kehrt der Block zurück, und der Bot gräbt für immer.
- **Fix:** `DigGuard` zählt frische Grabversuche je Position und Ziel. Beim vierten Versuch kommt `dig timeout at x,y,z`. Die Zähler werden nur zurückgesetzt, wenn das Ziel endet oder wechselt (194445f, 1e04ec9).

## 2026-12-06 · Remote-Erfolg nur aus dem Weltzustand

- **Erkenntnis:** Das `InteractionResult` des Clients und ein Luftblock beweisen nichts. `mine_block` auf Luft meldete „mined", und `place` auf Gras setzte den Block eine Zelle tiefer.
- **Fix:** `mined` heißt jetzt: vorher fest gesehen und 5 Ticks lang Luft. `placed` heißt: `getBlockState(target).is(expected)` nach 5 Ticks. Beim Klicken wird geschlichen (ed8f59a).
- **Beleg:** Im Remote-Modus meldet RCON für 203,100,201 erst Luft, dann oak_planks, und das Inventar von `headlessbot` passt jeweils.

## 2026-12-05 · Bogen-Angriff serverseitig

- **Erkenntnis:** `releaseUsingItem()` löst bei einem rein serverseitigen Spieler nichts aus; es wird kein Pfeil gespawnt und kein Pfeil verbraucht.
- **Ursache:** Der Vanilla-Bogen wartet auf ein „release use item"-Paket, das nur ein echter Client schickt.
- **Fix:** `ShootTask` erzeugt die `Arrow`-Entity selbst (`new Arrow(level, bot, …)`, `shoot(dx, dy, dz, 2.6f, 0.4f)`) und zieht einen Pfeil aus dem Inventar ab.
- **Beleg:** Blaze getötet, `target health 0.0`, Pfeile 32 → 14, danach kein Blaze-Entity mehr in der Welt.

## 2026-12-05 · Doppelte virtuelle Spieler

- **Erkenntnis:** `aibrain spawn` erzeugte bei jedem Aufruf einen weiteren `ServerPlayer` mit gleichem Namen; bis zu vier „AIBrain" waren gleichzeitig online.
- **Ursache:** Der statische Handle überlebt keinen Serverneustart, die Spielerliste behält die alten Einträge.
- **Fix:** `spawn` entfernt zuerst alle Spieler mit diesem Namen (`getPlayerList().remove`).
- **Beleg:** Drei Spawns hintereinander → `list` zeigt genau einen Spieler; Inventarabfragen liefern wieder echte Werte.

## 2026-12-05 · Falsche Ankunft beim Laufen

- **Erkenntnis:** `move_to` meldete `arrived=true, ticks:1`, ohne dass sich der Bot bewegte.
- **Ursache:** Ein zusammengeklappter Pfad (Start = Ziel) wurde als Ankunft gewertet.
- **Fix:** `WalkTask` prüft die echte Distanz zum Ziel und scheitert, wenn mehr als zwei Blöcke fehlen.
- **Beleg:** Nach dem Fix lief der Bot von x=96.0 nach x=88.0 (acht Blöcke West) und meldete korrekt Erfolg.

## 2026-12-06 · Shelter scheiterte an der eigenen Bauweise

- **Erkenntnis:** 13 Läufe von `shelter-night` endeten mit „roof=open, walls 0/4", obwohl der Bot 28 Blöcke gesetzt hatte.
- **Ursache:** `build_box` baute eine geschlossene Hülle; der Bot musste aus dem Footprint treten und stand danach draußen. Zusätzlich zielte `tryPlaceAt` auf die leere Zielzelle statt auf die angeklickte Fläche, wodurch Dachzellen über Augenhöhe unerreichbar blieben. Und 3×3×3 hat keinen begehbaren Innenraum.
- **Fix:** Tür-Option (`door=n|s|e|w`, zwei Blöcke hoch auf Fuß-/Kopfhöhe), Bau von innen erlaubt (nur Wandzellen blockieren), Blick auf den Trefferpunkt, Szenario auf 3×4×3 umgestellt.
- **Beleg:** `BuildBoxTask ok`; Dachmitte und Dach-Süd gesetzt, Tür Luft, Wände Nord/Ost/West gesetzt, Zelle über dem Dach Luft.

## 2026-12-06 · Collect meldete Erfolg ohne Item

- **Erkenntnis:** `collect_items` lief 30 Sekunden in den Timeout und gab `ok:true` zurück, auch wenn nichts aufgesammelt wurde — der Agent wiederholte dieselbe hoffnungslose Suche.
- **Ursache:** Keine Fortschrittsprüfung; `finish()` setzte immer `ok:true`.
- **Fix:** Drops, die 80 Ticks nicht näher kommen, werden übersprungen (`skipping unreachable drop`); `ok` hängt jetzt am Inventar-Delta (`gained`) und wird sonst `false` mit `unreachable`.
- **Beleg:** Log „CollectItemsTask ok after 179 ticks: unreachable drops skipped" statt 600 Ticks Timeout.

## 2026-12-06 · Inventar überlebt Neustart

- **Erkenntnis:** Nach `aibrain remove` + `aibrain spawn` war das Inventar leer.
- **Fix:** `BotManager.remove()` speichert nach `config/aibrain/<name>-inventory.json`, `spawn()` lädt für denselben Namen.
- **Beleg:** 3 Erde → remove → Datei mit `minecraft:dirt ×3` → spawn → NBT wieder `3 × minecraft:dirt`.

## 2026-12-06 · Aufgabe fiel aus dem Kontextfenster

- **Erkenntnis:** Der Agent beendete den Auftrag „6 Stämme → Holzschwert" mit `OK` und der Begründung „No explicit task was given", obwohl er zuvor Stämme abgebaut hatte. Ergebnis: 6 Stämme im Inventar, 0 Stöcke, kein Schwert.
- **Ursache:** `trimmedHistory()` schnitt bei vollem Kontextfenster die ursprüngliche Aufgaben-Nachricht weg; übrig blieben Systemprompt und die letzten Tool-Ergebnisse.
- **Fix:** Systemprompt und Aufgaben-Nachricht werden gepinnt, nur der Verlauf dazwischen rollt (`roleOf`-Hilfsmethode, Tail beginnt nie mit einem verwaisten Tool-Ergebnis).
- **Beleg:** erneuter Lauf von `wood-to-sword` nach dem Deploy.

## 2026-12-05 · Werkzeugpflicht

- **Erkenntnis:** `mine_nearest` lief bei Stein ohne Spitzhacke eine Stunde auf `0/40`.
- **Ursache:** Keine Prüfung, ob das Inventar den Block überhaupt abbauen kann.
- **Fix:** `isCorrectToolForDrops`-Prüfung vor dem Mining plus 20-Sekunden-Stall-Wächter; Abbruch mit „needs a pickaxe".
- **Beleg:** Szenario `wooden-pickaxe-stone` im Stundenlabor.

## 2026-12-06 · Bot kam aus einem Luftschacht nicht heraus

- **Erkenntnis:** Im Szenario `wooden-pickaxe-stone` fiel der Bot beim Spawn in einen 1 Block breiten Schacht
  (x=97, z=-31, Luft von y=131 bis 143) und blieb dort 200 Schritte lang. `move_to` meldete entweder
  `arrived` ohne Bewegung oder `stuck … heading to waypoint 1`.
- **Ursache:** `BotActions.stepToward` rechnet den Schrittvektor nur aus `dx`/`dz`. Steht das Ziel exakt
  über dem Bot, ist die horizontale Distanz 0, der Schritt also 0 — der Bot konnte sich nie vertikal bewegen,
  obwohl `GridAStar` reine Aufwärtsknoten erlaubt und `WalkTask` sie als Fortschritt wertet.
- **Fix:** `climbVertically()` steigt bzw. fällt ein Block pro Tick, wenn das Ziel direkt über/unter dem Bot
  liegt und die Zielblöcke frei sind. `WalkTask` misst den Stuck-Zähler jetzt in 3D, damit Klettern nicht
  als Stillstand gilt.
- **Beleg:** Lauf 01:37 · `WalkTask arrived at 99, 135, -28` nach dem Ausstieg aus dem Schacht, danach
  `craft wooden_pickaxe` (01:38:30) und 5 Cobblestone im Inventar. Vorher: 200 Schritte, 0 Fortschritt.

## 2026-12-06 · Inventarprüfung war blind für beschädigte Werkzeuge

- **Erkenntnis:** Ein Lauf meldete `[FAIL] pickaxe — none of minecraft:wooden_pickaxe`, obwohl der Bot die
  Spitzhacke gerade gecraftet hatte. `data get entity AIBrain Inventory` zeigte sie mit `components:
  {"minecraft:damage": 8}`.
- **Ursache:** `scripts/lab.py` zerlegte den NBT-Text mit `re.findall(r"\{[^{}]*\}")`. Einträge mit
  verschachtelten `components`-Daten passen nicht in dieses Muster, also verschwand der ganze Stack
  und die Prüfung schlug falsch fehl.
- **Fix:** Klammer-balanciertes Aufteilen der Top-Level-Liste; `id` und `count` werden pro Eintrag gelesen.
- **Beleg:** derselbe Inventartext → `inventory()` liefert `wooden_pickaxe: 1, cobblestone: 5`; der
  anschließende Lauf ist PASS. Regel: eigene Prüfskripte genauso anzweifeln wie den Bot.

## 2026-12-06 · Serverstart ohne .env kostet den API-Key

- **Erkenntnis:** Nach einem manuellen Neustart brach jeder Lauf mit `no API key (set AIBRAIN_API_KEY or
  DEEPSEEK_API_KEY)` ab — der Mod liest den Key aus der Prozessumgebung.
- **Ursache:** `lab.py::ensure_server()` lädt `~/.hermes/.env` selbst; ein per Hand gestarteter Server
  erbt diese Variablen nicht.
- **Fix:** Server nur mit `set -a && . /home/kai/.hermes/.env && set +a && exec java …` starten.
- **Beleg:** Prozess-Env enthält `DEEPSEEK_API_KEY`, nächster Lauf startet den Agenten normal.

## 2026-12-06 · Messgröße gegen planloses Wandern

- **Erkenntnis:** `runs.jsonl` enthält jetzt `steps` und `first_craft_step` (Tool-Aufrufe bzw. Position des
  ersten `craft` im Logfenster des Laufs). Das ist die prüfbare Zahl für Backlog-Punkt 2.
- **Ursache des alten Befunds:** Der Agent lief mit vollständigem Inventar weiter durch die Gegend, weil
  keine Regel ihn zum Craften zwang.
- **Fix:** Systemprompt-Regel „vor jedem move_to > 8 Blöcke Inventar gegen die nächste Stufe prüfen".
- **Beleg:** `wood-to-sword` 01:51 · `steps: 44 · erster craft: 35` — Ziel (< 20) noch nicht erreicht;
  der Lauf startete allerdings mit wiederhergestelltem Inventar in einer Obsidian-Luftasche, ist also
  als Messung nicht sauber. Punkt bleibt offen.

## 2026-12-06 · Prüfskript war blind: `run say` liefert keine RCON-Antwort

- **Erkenntnis:** `shelter-night` galt als bestanden, obwohl die Hütte gar nicht mehr stand — der Bot hatte
  seine eigenen Wände wieder abgebaut (`mine[91..94, 135..137, -33..-35]` direkt nach `build_box`).
- **Ursache:** Zwei Fehler in `scripts/lab.py`. (1) Die einzige Prüfung war `"HP 0" not in status` — auch
  `HP 20` erfüllt das, ein PASS ohne jeden Bau-Bezug. (2) Die Helfer `block_is()`/`entity_near()` hingen an
  `execute if … run say …`; `/say` sendet in den Chat und liefert über RCON **keine** Antwort, also war jede
  Blockabfrage still `False` (geprüft: `execute if block 92 133 -35 #minecraft:dirt run time query gametime`
  → „The game time is 159815 tick(s)", dieselbe Bedingung mit `run say` → leere Antwort).
- **Fix:** `condition()` nutzt `run time query gametime` als Antwortträger; neu `block_open()` (Luft/Cave-Air)
  und `check_shelter()` (Dach über dem Kopf zu **und** ≥3 von 4 Wänden auf Kopfhöhe zu). `shelter-night`
  prüft jetzt `alive` (echter HP-Wert > 0) und `shelter`, Setup `time set night`.
- **Beleg:** Gegen den echten Weltzustand: `shelter → (False, 'roof=open at 92,137,-36 · walls closed 0/4')`.
  Wiederholungslauf 03:24 → `[FAIL] shelter — roof=open at 96,146,-32 · walls closed 2/4 (E,S)`.

## 2026-12-06 · `build_box` meldete Erfolg, ohne den Bau zu prüfen

- **Erkenntnis:** `BuildBoxTask` gab `ok:true` mit „placed 23 blocks, skipped 33 already filled" zurück, obwohl
  Zellen der Box noch Luft waren — der Agent hielt den Unterschlupf für fertig und baute ihn danach ab.
- **Ursache:** `skipped` zählte sowohl „schon solide" als auch „Platzierung fehlgeschlagen" und
  „kein Standplatz"; am Ende der Queue wurde ohne Weltprüfung `finish(true, …)` aufgerufen. Die Meldung
  „ran out of […]" listete zudem das ganze Inventar statt des Baumaterials.
- **Fix:** `finish(bot, …)` scannt nach dem Lauf alle Zellen der Box, `ok` ist nur noch `gaps.isEmpty()`;
  Ergebnis enthält `gaps`, `gapPositions`, `blockedBySelf` (eigene Füße/Kopf zählen nicht als Lücke, Vanilla
  verbietet dort Platzierung), Meldung nennt nur noch `item`.
- **Beleg:** Gezielter Task (3×3×3 hohl, Cobblestone, Bot in einer Luftasche): vorher dieselbe Situation
  `ok:true, skipped 20`; nachher `BuildBoxTask failed: queue empty, placed 6 blocks · 10 gap(s) left:
  95,144,-32 …` mit `{"ok":false,"gaps":10,"blockedBySelf":1}` (Log 03:25:07).

## 2026-12-06 · `move_to` zum Nachbarblock: Ankunft ohne einen Schritt

- **Erkenntnis:** Im Lauf 04:34 blieb der Bot bei `96.2,144.5,-31.8` stehen, während jedes `move_to` auf
  einen Nachbarblock `walk[1/1] → arrived:true` lieferte. Der Agent deutete das als „physics desync" und
  brach den Auftrag ab, obwohl Physik und Platzieren funktionierten.
- **Ursache:** `Navigator.findPath` übergab `goalRadius = 1` an `GridAStar.find`. Damit galt jede Zelle im
  3×3×3-Würfel um das Ziel als erreicht; für ein Nachbarziel lieferte A* einen Pfad aus nur dem Startknoten.
  Zweiter, gleichgerichteter Fehler: `WalkTask.finish()` maß mit `blockPosition()` (gefloort) gegen 2,0 Blöcke,
  sodass eine Diagonale von 1,73 Blöcken als Ankunft durchging.
- **Fix:** `goalRadius = 0` in `Navigator.findPath`; `WalkTask.finish()` misst die echte Position gegen die
  Mitte des Zielblocks und verlangt horizontal ≤ 1,0 und vertikal ≤ 1,0, sonst `arrived:false`
  („stopped … blocks away"). Lieber ein ehrlicher Fehlschlag als eine erfundene Ankunft.
- **Beleg:** Lauf 04:44 · `MoveToTask: planned 2 waypoints` … `WalkTask arrived at 96,145,-31`, Endposition
  `96.5,145.0,-27.95` statt eingefroren; 32 Ankünfte ohne einen einzigen `WalkTask failed`. Regression
  `wood-to-sword` 04:50 PASS, Bot lief bis `86,132,-37` zum Holzfällen. `shelter-night` bleibt offen, weil
  der Agent die Box über das Ruinenportal legt und sich beim Mauern aussperrt (Backlog 1).

## 2026-12-06 · `--next` übersprang ein Szenario wegen eines alten PASS

- **Erkenntnis:** Nach dem (falschen) PASS um 03:02 spielte `lab.py --next` nicht `shelter-night` erneut,
  sondern `kill-zombie-drops` — der Fehlschlag fiel damit unter den Tisch.
- **Ursache:** `next_scenario()` baute die Menge `{id for run in runs if passed}` über die **ganze** Historie;
  ein einziger alter PASS machte das Szenario für immer „erledigt", während die Tabelle in PROGRESS.md den
  letzten Lauf zeigte. Zwei widersprüchliche Definitionen von „bestanden".
- **Fix:** `next_scenario()` nimmt jetzt denselben `scenario_status()` (letzter Lauf pro ID) wie die Tabelle.
- **Beleg:** Nach dem Fix startete `--id shelter-night` den offenen Lauf und schrieb `passed:false` als
  jüngsten Datensatz; die Tabelle führt das Szenario wieder als offen.

## 2026-12-06 · Der Bot fiel nicht: ohne Client fehlte die Schwerkraft

- **Erkenntnis:** Nach dem Abgraben des Bodens blieb `AIBrain` bei `97.259,143.5,-30.087` in der Luft
  hängen — `Pos` und `OnGround` zeigten über Minuten unverändert `143.5` / `1b`, obwohl darunter
  (`97,143,-30`, `97,142,-30`, … bis `96,130,-30`) nur Luft lag. In dieser Lage antwortete `move_to` auf
  **jeden** Nachbarblock 12 Minuten lang mit `no path from 96,145,-31 to 96,145,-30`, und
  `place_block` fand keine Fläche zum Ansetzen. Der Agent verbrannte das ganze Schrittlimit (205 Schritte,
  0 `build_box`).
- **Ursache:** `AIBrainPlayer` ist ein `ServerPlayer` ohne Verbindung. Position und Schwerkraft kommen in
  Vanilla vom Client; ohne Client wurde der Bot nur durch Tasks bewegt und blieb nach dem Entfernen seiner
  Standfläche in der Luft stehen. Der `Navigator` modelliert dagegen einen Spieler, der auf festem Grund
  steht (`fallCost` höchstens 3 Blöcke) — deshalb war der Zustand für den Pfadsucher unlösbar.
- **Fix:** `AIBrainPlayer.tick()` ruft `applyMissingGravity()`: solange unter den Füßen keine
  Kollisionsfläche liegt, sinkt die Position um 0,5 Blöcke/Tick bis zur ersten festen Fläche
  (`fallDistance` wird mitgeführt, Sturzschaden ab 3 Blöcken über `causeFallDamage` — auf diesem Server
  `difficulty Peaceful`, dort greift Vanilla keinen Sturzschaden).
- **Beleg:** `aibrain spawn` bei `96.0 145.0 -32.0` → zwei Sekunden später `96.0 137.0 -32.0`
  (Block `96,136,-32` solide), `OnGround 1b`, danach stabil. Wiederholungslauf 06:15: der Bot stieg in den
  selbst gegrabenen Krater (y=130) und arbeitete dort 204 Schritte lang, statt 12 Minuten gegen `no path`
  zu laufen.

## 2026-12-06 · Der Agent „verifiziert" einen Unterschlupf, der nicht steht

- **Erkenntnis:** Lauf 06:15 endete mit „Built and verified a closed 3x3x3 shelter … all four walls
  (x95, x99, z-26, z-30) solid at y130-132, roof (y133) solid dirt — verified by place_block probes
  returning 'already occupied'". Die unabhängige Prüfung sah `roof=open at 97,132,-29 · walls closed 1/4`.
- **Ursache:** Die „Probes" des Agenten trafen natürliches Gelände: `PlaceBlockTask` meldet
  `ok: position already occupied by Block{minecraft:stone|dirt}` für jede Zelle, die schon Stein/Erde ist
  — auch für Fels außerhalb der Hütte. Der Agent hielt das für Beweis seiner Wände und baute nur die
  z=-30-Wand (`96..98,130..132,-30`) plus zwei Dachzellen (`97,132,-30`, `99,132,-27/-28`); der Innenraum
  `97,131/132,-28/-29` blieb Luft.
- **Fix (offen, Backlog 1):** Bauen muss über `build_box` laufen und die Prüfung muss die Box-Zellen
  selbst lesen (`scan_blocks`/`BuildBoxTask.gaps`), nicht „already occupied".
- **Beleg:** `execute if block 97 132 -29 minecraft:air` → wahr; `97,131,-29`, `96,131,-29`, `98,131,-29`
  ebenfalls Luft, nur `97,131,-30` solide.

## 2026-12-06 · „Der Hohlbox-Boden ist unnötiger Materialverbrauch" — falsifiziert

- **Hypothese:** `BuildBoxTask` verliert den Lauf an der untersten Schicht (Lauf 06:15: 3 Lücken alle
  bei y=130), weil eine Hütte keinen eigenen Boden braucht — der Erdboden darunter reicht.
- **Fix-Versuch:** In `hollow`-Boxen wurden Zellen der untersten Schicht, unter denen ein solider Block
  liegt, als „provided" übersprungen (Zähler `floorProvided` im Ergebnis).
- **Ergebnis:** Verschlechterung. Lauf 07:24 · `build[96,136,-37..98,139,-35 hollow]` →
  `placed 0, skipped 25, floorProvided 9, gaps 24`. Kein einziger Block gesetzt.
- **Ursache:** Die unterste Schicht ist bei diesen Boxen **tragend**. Der Bot baut sie eine Ebene über dem
  Erdboden (minY = Fußhöhe), die Wände darüber finden ohne sie keine Ansetzfläche —
  `PlaceBlockTask.tryPlaceAt` sucht eine Kollisionsfläche bei den sechs Nachbarn und findet bei y+1 nur
  Luft. Vorher (06:15) wurden mit demselben Boxmuster 14 Blöcke gesetzt, danach 0.
- **Konsequenz:** Änderung zurückgenommen (`git checkout`). Regel: Eine Hohlbox wird von unten nach oben
  gebaut, die Bodenschicht zuerst; „Boden existiert schon" gilt nur, wenn die Zelle **selbst** solide ist.
- **Beleg:** `grep BuildBoxTask logs/latest.log` zeigt beide Läufe; `floorProvided`-Feld wieder entfernt.

## 2026-12-06 · Ein Erdloch erfüllte die Unterschlupf-Prüfung (PASS 07:41)

- **Erkenntnis:** Lauf 07:41 meldete `PASS` mit `roof=closed at 106,113,-30 · walls closed 3/4` — der Bot
  hatte sich auf y=113 in den Berg gegraben. Dach und Wände waren natürlicher Stein, kein Block gebaut.
- **Ursache der Prüfung:** `check_shelter()` fragte nur „Dach zu + 3/4 Wände zu" relativ zur Bot-Position.
  Unter der Erde ist beides automatisch erfüllt; die Aufgabe verlangt aber eine **gebaute** 3×3-Hütte.
- **Fix:** `check_shelter()` verlangt zusätzlich offene Luft eine Ebene über dem Dach
  (`above roof=open`). Ein vergrabener Gang fällt damit durch, eine Hütte an der Oberfläche nicht.
- **Beleg:** Wiederholungslauf 07:52 mit derselben Welt und strengerer Prüfung →
  `FAIL shelter — roof=open at 100,132,-30 · above roof=buried · walls closed 3/4 (W,E,S)`.
  Der PASS von 07:41 bleibt in `runs.jsonl` als das, was er war: eine zu schwache Messung.

## 2026-12-06 · `place_block` auf belegter Zelle meldete Erfolg

- **Erkenntnis:** `PlaceBlockTask` beendete sich mit `ok: "position already occupied by …"`, sobald die
  Zielzelle solide war — der Agent las das als „Wand steht" (Lauf 06:15, s. o.).
- **Fix:** Belegte Zelle ist kein Erfolg mehr: eigener Pfad `finishOccupied()` →
  `{"ok":true,"changed":false,"placed":false,"occupied":true,…}` und Logzeile
  `PlaceBlockTask no-op: already occupied by …, nothing placed`. Alle anderen Ergebnisse führen jetzt
  explizit `changed`.
- **Beleg (Ende-zu-Ende, nicht nur Unit):** `aibrain task "Place exactly one cobblestone block at your own
  feet block position 96 136 -32"` → Log `PlaceBlockTask no-op: already occupied by
  Block{minecraft:crafting_table}, nothing placed`; der Agent antwortete „Could not place cobblestone at
  96 136 -32 … already occupied by a crafting table" mit dem JSON `changed:false, placed:false,
  occupied:true` — keine erfundene Bau-Meldung mehr.

## 2026-12-06 · `build_box` baute in den Hang — und um den Bot herum

- **Erkenntnis:** Lauf 09:03 rief `build_box` erstmals zweimal auf (`100..102 × 134..136 × -32..-30 hollow`,
  während der Bot **in** dieser Box stand). Danach waren rund 60 `move_to` auf Nachbarzellen `no path`
  und 20 `place_block` `no supporting face`: Der Bot lief gegen seine eigenen Wände und verbrannte
  das restliche Schrittbudget. Endprüfung: `roof=closed at 101,133,-31 · above roof=buried · walls 3/4`.
- **Ursache:** `build_box` setzte Blöcke, ohne die Baustelle zu prüfen. Zwei Aufstellungsfehler waren
  im Log direkt messbar: (1) die Zelle über der Dachschicht war solide — die „Hütte" war ein Loch im
  Hang, und die unabhängige Prüfung verlangt offenen Himmel über dem Dach; (2) die Box enthielt den
  eigenen Körper, also schloss die Schale den Bot ein, und der A*-Navigator lehnt jedes Ziel in einer
  Wand korrekt mit `no path` ab. Beides kostete Blöcke und Schritte, ohne dass der Agent den Fehler
  erkennen konnte.
- **Fix:** `BuildBoxTask.preflight()` (aufgerufen aus `CoreTools.buildBoxTool`, also **vor** dem Task):
  (a) jede Footprint-Spalte muss über der Dachschicht Luft sehen, sonst `ok:false` mit Koordinate und
  Block-ID; (b) Füße/Haupt des Bots dürfen nicht in der Box liegen, sonst `ok:false` mit Schritt-Hinweis;
  zusätzlich Obergrenze 16 Blöcke Kantenlänge. Es wird kein Block gesetzt, wenn die Prüfung anschlägt.
- **Beleg (Ende-zu-Ende über `aibrain task`, nicht nur Unit):**
  überdeckte Box → `{"ok":false,...,"error":"build_box refused before placing anything: the site is
  covered: 103, 131, -31 above the roof would be minecraft:stone ..."}`, 0 Blöcke;
  Box um den Bot → `"you are standing inside the box (feet 96, 137, -32) ... e.g. move_to 99 137 -32"`;
  Positivkontrolle mit offenem Himmel → `{"ok":true,"placed":15,"skipped":11,"gaps":0}`.
  Die Testhütte wurde danach zellenweise entfernt (`execute if block … minecraft:dirt run setblock … air`),
  damit der Wiederholungslauf nicht von ihr profitiert.
- **Grenze (ehrlich):** Der Wiederholungslauf 09:22 blieb FAIL (`roof=open at 107,132,-30 · above
  roof=open · walls 3/4`, Step-Limit). Der Fehlermodus hat sich aber verschoben: kein `above roof=buried`
  mehr, alle 6 `build_box`-Aufrufe wurden abgelehnt (die Boxen lagen weiter im selbst gegrabenen Krater).
  Eine Ablehnung ohne Ortsvorschlag reicht nicht — der nächste Schritt ist ein Koordinatenvorschlag
  für eine Säule mit offenem Himmel (BACKLOG 1, „Nächster Angriff").

## 2026-12-06 · `build_box` startete Bauten, die es nicht bezahlen konnte

- **Erkenntnis:** Lauf 10:30 (200 Schritte) endete mit `walls closed 0/4` und **10 ×**
  `BuildBoxTask failed: ran out of minecraft:dirt` — der Bot hatte 19 Erde, die Box brauchte 42 Blöcke.
  Jeder Aufruf setzte ein paar Blöcke, starb dann mitten im Bau, und die Welt behielt den halben Rohbau.
- **Ursache:** `preflight()` prüfte Gelände und eigenen Körper, aber nie den Vorrat. Der Task zählte erst
  beim Tick herunter und brach bei 0 Blöcken ab; eine 3×3×3-Hohlschale braucht 26 Blöcke, 3×3×5 schon 42.
- **Fix:** `preflight(bot, a, b, item, hollow)` zählt jetzt die noch leeren Schalenzellen und vergleicht
  mit `InventoryTools.count(bot, item)`; bei Unterdeckung `ok:false` mit „needs 42 block(s) but you carry
  19 (23 short). Gather more first … nothing was placed". Die Tool-Beschreibung nennt zusätzlich den
  Richtwert (3×3×3 hollow = 26).
- **Beleg:** Vor dem Fix (Log 10:30–10:42) **10** Zeilen `ran out of`; nach dem Fix (Log 10:42–10:53)
  **0** (`zgrep -c "ran out of"` auf die beiden rotierten Logs). Im Lauf danach stellte der Bot 26
  Bruchstein her und `build_box` lief als Task mit `placed 24` statt mittendrin zu verhungern.

## 2026-12-06 · Bau-Wegpunkt lag im Baukörper — Lücken in der eigenen Spalte

- **Erkenntnis:** Lauf 10:42 baute `96..98 × 133..136 × -31..-29 hollow`: `placed 24`, dann genau
  **1 Lücke** im Dach (`97, 136, -30`). Lauf 10:50 (`101..103 × 131..133 × -31..-29`) endete mit
  `placed 6, skipped 20, blockedBySelf 0` und zwei Lücken in der Mittelspalte — der Bau war fertig,
  nur die Zellen, in denen der Bot stand, blieben Luft.
- **Ursache:** `MineBlockTask.findStandSpot` wählte den nächsten begehbaren Nachbarn **ohne** Rücksicht
  auf die Box. Vanilla setzt keinen Block in eine Entity; stand der Bot in der Box, blieb seine Spalte
  leer, und beim `finish()` war er schon weg — `blockedBySelf` zählte 0, die Prüfung sah echte Lücken.
- **Fix:** `findStandSpot(level, target, reject)` (neue Überladung) plus `BuildBoxTask.standsInBox()`:
  (a) jeder Wegpunkt muss außerhalb des Box-Volumens liegen, (b) steht der Bot beim Tick im Volumen,
  läuft er zuerst hinaus. Auf dem Dach (`y = maxY + 1`) stehen bleibt erlaubt, sonst wäre die letzte
  Dachzelle nicht erreichbar.
- **Beleg:** Lauf 11:05–11:18: erster `build_box` `placed 21`, 6 Lücken an der x=100-Wand; der Agent rief
  dieselbe Box erneut auf, der zweite Lauf meldete `ok: queue empty, placed 6` (Lücken geschlossen),
  Endprüfung `roof=closed at 101,138,-37 · above roof=open · walls closed 3/4` → **PASS**.
- **Grenze (ehrlich):** Der erste Aufruf ließ an der Westwand 6 Zellen offen — dort gab es offenbar
  keinen erreichbaren Standplatz außerhalb der Box. Der zweite Aufruf reparierte das, aber der Agent
  verbrauchte dafür Schritte und erreichte am Ende das Step-Limit (200). Offen: `build_box` sollte
  unerreichbare Zellen selbst benennen, statt sie still zu überspringen.

## 2026-12-06 · Runner übersprang gefailte Szenarien (Doku stimmte, Code nicht)

- **Erkenntnis:** Nach dem FAIL 10:51 spielte `--next` um 10:57 `kill-zombie-drops` statt erneut
  `shelter-night`. Der Docstring von `next_scenario` behauptet das Gegenteil.
- **Ursache:** `scenario_status` setzt `entry["passed"] = entry["passed"] or run["passed"]` (OR über alle
  Läufe). `next_scenario` las `status[id]["passed"]` — also „hat je bestanden" statt „letzter Lauf
  bestanden". Der PASS von 07:41 machte `shelter-night` damit dauerhaft unsichtbar.
- **Fix:** `if not entry or not entry["last"].get("passed")` — es zählt nur der jüngste Lauf.
- **Beleg:** Vor dem Fix lieferte ein direkter Aufruf von `next_scenario(load_runs())`
  `kill-zombie-drops` (shelter-night letzter Lauf `passed: False`); nach dem Fix startete der nächste
  Lauf `=== shelter-night: Unterschlupf bauen ===`.

## 2026-12-06 · Mob-Szenarien waren durch `difficulty=peaceful` unpassierbar

- **Erkenntnis:** `kill-zombie-drops` (11:09) und `bow-from-spider` konnten nie gelingen: der Server lief
  auf `difficulty=peaceful`, dort spawnt kein einziger Hostile. Der Lauf suchte korrekt
  (13 × `find_entities` vor dem Graben), fand aber nichts und grub sich am Ende bis y=105.
- **Ursache:** `testserver-survival/server.properties` stand auf `peaceful` — vermutlich als Schutz, damit
  kein Mob die Bau-Läufe tötet. Damit war die Erfolgsprüfung (Drop vorhanden) strukturell unerfüllbar,
  jeder Lauf kostete 20 Minuten für ein garantiertes FAIL.
- **Fix:** `scripts/lab.py` setzt vor jedem Lauf `difficulty peaceful` und lässt nur Mob-Szenarien per
  `setup` auf `difficulty normal` hochschalten (kein `/give`, kein `/summon`).
- **Beleg:** `time set night` + `difficulty normal` → nach 45 s `execute if entity @e[type=zombie]` →
  `Test passed. Count: 25`; danach zurück auf `peaceful` (`The difficulty is Peaceful`).
- **Grenze (ehrlich):** Der nächste echte `kill-zombie-drops`-Lauf mit Mobs steht noch aus; belegt ist
  bislang nur, dass bei `normal` Hostiles spawnen.

## 2026-12-06 · Ersticken in einem 1×1-Schacht (Kill-Szenario starb nach 50 Schritten)

- **Erkenntnis:** `kill-zombie-drops` endete achtmal in Folge mit `virtual player disappeared`, nie mit
  einem Kampf. Der Bot grub unter sich einen 1×1-Schacht (Log 14:26: `mine[92,131] → [92,130] → [92,129]
  → [92,128]`) und starb darin an `suffocated in a wall`; der Agent bricht bei Spielertod sofort ab.
- **Ursache:** Die Bewegung setzt die Position kinematisch (`setPos`) und prüfte dabei nur die Zelle unter
  dem Körpermittelpunkt. Der Körper ist 0,6 Blöcke breit: steht er bei x=92,2 statt 92,5 in einem 1 Block
  breiten Schacht, ragt seine Hitbox in die Wand bei x=91 und Vanilla verrechnet Erstickungsschaden —
  obwohl die eigene Zelle Luft ist. `ensureNotEmbedded()` hob den Bot nur senkrecht an bzw. suchte eine
  freie Nachbarsäule; die horizontale Verschiebung konnte es nicht reparieren (Log 15:34: `Escaped solid
  blocks at 92.2 -48.5: y 124.0 -> 125.0` im Zwei-Sekunden-Takt, HP 20 → 0 in 12 s).
- **Fix:** (1) `AIBrainPlayer.ensureNotEmbedded()` zentriert den Körper zuerst auf die eigene Zelle
  (`floor(x)+0.5`) und prüft erneut; (2) `BotActions.fits()` prüft die echte Hitbox
  (`getBoundingBox().move(...)`, `level.noCollision`), `stepToward`/`climbVertically` zentrieren auf die
  Zielzelle oder verweigern den Schritt, statt den Körper in die Wand zu schieben.
- **Beleg:** Reproduktion vor dem Fix: `tp AIBrain 92.2 124 -48.5` → HP 20 → 0 in 12 s, Tod
  „suffocated in a wall". Nach dem Fix dieselbe Teleport-Position → Bot zentriert auf `92.5`, fällt auf
  y=121, HP bleibt 20 über 16 s. Im Szenariolauf 15:39–15:55 **0 Todesfälle** in `latest.log`
  (vorher: Tod nach 50 Schritten), 204 Schritte, Bot lebte am Ende noch.
- **Grenze (ehrlich):** Der Lauf endete trotzdem FAIL (`drops✗`, `step limit reached (200)`); der Bot
  grub 101 × `mine_block` statt zu jagen. Das Ersticken war die Todesursache, nicht der einzige Fehler.

## 2026-12-06 · „Kann nicht aufheben" hieß in Wahrheit „Rucksack voll"

- **Erkenntnis:** `kill-zombie-drops` scheiterte 12 Läufe lang an `drops✗`, obwohl der Bot den Mob tötete.
  Am 18:40 lag der Knochen 0,46 Blöcke entfernt und ließ sich trotzdem nicht aufheben; der Agent suchte
  den Fehler bei sich (Blöcke abbauen, Ebenen wechseln, Radius ändern) statt im Inventar.
- **Ursache:** `Inventory.getContainerSize()` liefert **43** = 36 Hauptslots + 7 Ausrüstungsslots
  (Kopf, Brust, Beine, Füße, Offhand, Body, Sattel). `Inventory.add()` — und damit
  `ItemEntity.playerTouch()` — befüllt nur die 36 Hauptslots. `hasFreeSlot()` prüfte alle 43 und meldete
  bei 36/36 vollen Hauptslots „Platz frei"; damit fiel die Meldung immer in den Zweig
  „cannot pick up … although it is within reach" und die Handlungsoption `drop` wurde nie genannt.
- **Fix:** `mainSlotCount()` = `min(Inventory.INVENTORY_SIZE, getContainerSize())`;
  `hasFreeSlot()`/`usedSlots()` zählen nur Hauptslots; `CollectItemsTask` bricht sofort mit
  `main inventory full (36/36 slots): use drop to free a slot first, <item> stays at <pos>` ab.
  Zweiter, gleich mitbehobener Teil: `drop` erzeugte den Stack per `spawnAtLocation` in der eigenen
  Hitbox — der frei gewordene Slot wurde im selben Tick wieder gefüllt. Jetzt wird der Stack 0,9 Blöcke
  vor dem Bot geworfen und mit `setPickUpDelay(100)` für 5 s gesperrt.
- **Beleg:** `data get entity AIBrain Inventory` → 36 Einträge, Logzeile `slots 36/43` vor dem Fix;
  nach dem Fix im Lauf 18:56 die neue Meldung, vier `drop`-Aufrufe und `minecraft:rotten_flesh x2` im
  Inventar → `PASS` (`runs.jsonl` 18:56:35).

## 2026-12-06 · `AttackTask` hing 122 s ohne Logzeile, weil das Ziel eine Kante hinunterfiel

- **Erkenntnis:** Im Lauf 18:33 traf der Bot den Skeleton fünfmal (hp 20 → 1.5), danach kam zwei Minuten
  keine einzige Logzeile; der Agent lief in sein Tool-Timeout, der Skeleton überlebte und tötete den Bot
  später. Der Kampf war nicht zu schwer — der Task kam nicht mehr heran.
- **Ursache:** `AttackTask.tick()` hielt den einmal gefundenen Gegner fest und lief bei `distance > 3.0`
  nur `BotActions.stepToward(target.position())`: horizontal, ohne Pfad, ohne Abstieg, ohne Logzeile und
  ohne Grenze. Der Skeleton stand bei `101.9 129 -31.6`, der Bot fünf Blöcke höher auf einer Kante;
  `stepToward` kann nur geradeaus und meldet nichts, wenn es blockiert.
- **Fix:** Annäherung über `Navigator.findPath` auf die Gegnerzelle (Neuplanung bei Zellwechsel oder nach
  100 Ticks), Ziel verwerfen ab 24 Blöcken Distanz, `no hit in 200 ticks` → `ok:false` mit Position und
  Distanz, Feststeck-Erkennung (60 Ticks ohne 0,3 Blöcke), Logzeile bei jeder Zielaufnahme.
- **Beleg:** 18:45:53 `AttackTask target minecraft:skeleton at 96, 134, -47 (4.8 blocks away)` →
  18:46:03 `AttackTask failed: no hit in 200 ticks; target at … (bot at 92, 132, -45)`: 10 s statt 120 s,
  mit Grund. Im PASS-Lauf 18:56 zwei Zombies mit je 6 Treffern getötet.

## 2026-12-06 · `build_box`-Ablehnung ohne Ziel und stille Lücken — jetzt mit Adresse

- **Erkenntnis:** Der Shelter-Lauf scheiterte wiederholt daran, dass `build_box` entweder grundlos abgelehnt
  wurde oder Zellen still übersprang (`skipped++`), ohne sie zu nennen; der Agent probierte danach eine
  zweite Vollbox im selben Loch. Eine Ablehnung ist nur dann nützlich, wenn sie eine **Adresse** enthält.
- **Ursache (a):** `preflight` sagte bei überdecktem Bauplatz nur „pick a spot with open sky (raise y1 or
  move away from the slope)" — das Modell riet. **Ursache (b):** `BuildBoxTask` zählte unerreichbare Zellen
  in `skipped`, verwarf sie aber; ein `Navigator`-`null` brach sogar den ganzen Bau ab.
- **Fix:** `suggestBuildSite()` liefert eine gleich große Ausweich-Box im 8er-Ring, deren Dachzellen alle
  Luft sind und deren Standplatz per `findStandSpot`/`findPath` wirklich erreichbar ist (sonst sagt der
  Text, dass nichts frei ist). Zellen ohne Standplatz landen in `unreachable`, fehlgeschlagene Platzierungen
  in `unplaced`; beide erscheinen im Log und im Ergebnis-JSON mit dem Hinweis, sie per `place_block`
  nachzusetzen; ein fehlender Pfad zählt als unerreichbar statt den Lauf zu beenden.
- **Beleg:** Box `90..92 × 130..132 × -38..-36` → `… try the same box at 88 130 -40 .. 90 132 -38 instead
  (open sky over the roof, stand spot 88, 131, -40 reachable from here)`; die 9 Dachzellen der Ausweich-Box
  per `execute if block … air` als Luft bestätigt. 1×1×1-Box auf einer Lufttasche (85,115,-45, Testaufbau
  per `/setblock`, danach wieder Stein) → `unreachable cell 85, 115, -45: no standable spot beside it` und
  `queue empty, placed 0 blocks · 1 gap(s) left: 85, 115, -45 · unreachable (no stand spot): 85, 115, -45
  — set these yourself with place_block from an adjacent cell`.
- **Nebenfund:** `preflight` verwechselte „steht in einer Wandzelle" mit „teilt eine Koordinate mit einer
  Box-Ebene": Box `90..92 × 130..132 × -38..-36` wurde für Füße `96 131 -32` abgelehnt, obwohl der Bot
  sechs Blöcke daneben stand. `shellCell()` prüft nur die sechs Ebenen; der Check läuft jetzt nur über
  Punkte **innerhalb** der Box (`inside()`), vorher Refusal, nachher erreicht dieselbe Anfrage die echte
  Covered-Prüfung.

## 2026-12-06 · Manuell gestarteter Survivalserver hat keinen API-Key

- **Erkenntnis:** Ein `lab.py --id shelter-night` direkt nach dem manuellen Neustart brach mit
  `AIBrain konnte die Aufgabe nicht starten: FAIL agent: no API key (set AIBRAIN_API_KEY or
  DEEPSEEK_API_KEY)` ab — der Lauf wurde korrekt **nicht** in `runs.jsonl` geschrieben.
- **Ursache:** `scripts/lab.py::ensure_server()` startet den Server mit den Variablen aus `~/.hermes/.env`;
  ein von Hand per `java -jar` gestarteter Server erbt diese Umgebung nicht.
- **Fix/Regel:** Server nie „nur so" starten — entweder `lab.py` starten lassen (es prüft `online()` und
  startet bei Bedarf mit Env) oder die Variablen selbst exportieren. Nach jedem manuellen Neustart zuerst
  `aibrain agent` prüfen, bevor ein Szenario läuft.

## 2026-12-06 · Headless-Connector: vier Stolpersteine bis zum Join

- **Erkenntnis:** Ein echter 26.3-Client joint nur, wenn (a) `fabric.gameJarPath` gesetzt ist,
  (b) Fabric API im `mods`-Ordner liegt, (c) der Name **exakt** der Whitelist entspricht und
  (d) der API-Port frei ist. Jeder dieser Punkte sieht wie ein anderer Fehler aus.
- **Belege:**
  (a) ohne Property: `No game providers` / Client startet ins Menü, kein Join;
  (b) ohne Fabric API: Mod lädt nicht, `[connector] control API` fehlt im Log;
  (c) Client `HeadlessBot` gegen Whitelist `headlessbot` → Server: `You are not white-listed!`,
      `whitelist add HeadlessBot` meldet trotzdem „already whitelisted" (Eintrag ist lowercase);
  (d) Ports 8798/8799 gehören hier anderen Diensten → `BindException`, danach probiert der
      Client endlos neu; `--port 18799` funktioniert.
- **Regel:** Vor dem Start `scripts/sync_repo.sh` laufen lassen, Port mit `ss -ltn` prüfen,
  `testserver-survival/whitelist.json` lesen und **denselben** String als `--username` nutzen.
  Erfolg ist erst `list` mit beiden Spielern **und** `{"inGame":true}` belegt.

## 2026-12-06 · Zwei Laborläufe schrieben denselben Lauf doppelt

- **Erkenntnis:** Ein abgebrochener Lauf (kein API-Key) pollte weiter RCON; ein zweiter Start
  bewertete seine Checks gegen dessen Welt und schrieb eine Sekunde später einen Duplikat-Eintrag.
- **Fix:** `state/lab.lock` (PID) in `scripts/lab.py::acquire_run_lock`, zusätzlich wird ein Lauf
  mit `no API key` als Infrastruktur gewertet und **nicht** in `runs.jsonl` geschrieben.
- **Regel:** Ein Szenario-Ergebnis zählt nur mit eigenem Lock und gestartetem Agenten.

## 2026-12-06 · `place_block` scheiterte 40-mal stumm an einer Zelle ohne Stützfläche

- **Erkenntnis:** Ein Ziel, dessen sechs Nachbarn alle Luft sind, lässt sich nie platzieren — Vanilla
  braucht eine angeklickte Fläche. `PlaceBlockTask` probierte trotzdem 40 Ticks und meldete nur
  „no supporting face allowed placement at …", ohne zu sagen, warum.
- **Ursache:** Der Task prüfte erst **im** Platzierungsversuch (`tryPlaceAt` → `continue` bei leerer
  Kollisionsfläche), nie davor; der Fehlerpfad war ein reiner Zähler-Backstop.
- **Fix:** `hasSolidNeighbour()` als Vorprüfung (alle sechs Nachbarn ohne Kollision → sofort
  `ok:false` mit Erklärung und Handlungsanweisung) und `neighbourSignature()` + Abbruch nach
  3 Versuchen ohne Weltänderung, inklusive der sechs Nachbar-Blöcke im Text.
- **Beleg:** RCON bestätigte vorher 7 Luft-Zellen; `place_block` auf `96 142 -32` endete im Log
  **in derselben Sekunde** (21:24:10) mit der neuen Meldung, kein Blockverbrauch. Positivkontrolle
  `99 131 -34` (Luft über festem Boden) → `{"ok":true,"changed":true,…}`, RCON sieht dort
  `minecraft:dirt`.
- **Prüfmuster für solche Fehlerpfade:** Ein Fehlerfall lässt sich ohne LLM-Zufall messen, wenn man die
  Zielzelle vorher per `execute if block … minecraft:air run time query gametime` bestätigt (leere
  Antwort = Block ist nicht Luft) und dann eine **einmalige** Agenten-Aufgabe stellt; die Zeitdifferenz
  zwischen `Tool place_block … -> task` und `PlaceBlockTask failed` im Log zeigt, ob die Schleife
  wirklich abgekürzt wurde.

## 2026-12-06 · Fortschritts-Kopfzeile zählte "jemals bestanden", die Tabelle "letzter Lauf"

- **Erkenntnis:** `docs/PROGRESS.md` meldete `5/9`, während nur vier Zeilen `bestanden` zeigten — und nach
  einem grünen `shelter-night`-Lauf blieb die Zahl bei `5/9`, obwohl jetzt fünf Zeilen grün sind.
- **Ursache:** `write_progress()` summierte `scenario_status()[…]["passed"]`, das per **OR über alle Läufe**
  gesetzt wird; die Zeilen richten sich dagegen nach dem **letzten** Lauf. Ein alter PASS verdeckte damit
  einen frischen FAIL und machte die Kopfzahl unbrauchbar (sie hat mich zu "6/9" verleitet).
- **Fix:** Die Kopfzahl zählt jetzt dieselbe Bedingung wie die Tabelle
  (`status[…]["last"]["passed"]`); Beleg: `grep -c "| bestanden |" docs/PROGRESS.md` = 5 und Kopfzeile
  `5/9`.
- **Regel:** Zahlen aus `PROGRESS.md` nur zusammen mit der Zeilenprüfung nennen — oder direkt nachzählen.

## 2026-12-06 · Prüfungen beschuldigten das Inventar, wenn der Bot gar nicht mehr da war

- **Erkenntnis:** Ein Lauf ohne Körper kann nicht „kein Drop" bedeuten. `check_any_item` las bei
  fehlender Entity ein leeres Inventar und meldete `none of minecraft:rotten_flesh, minecraft:bone` —
  dieselbe Zeile, die auch ein echter Fehlschlag erzeugt. Acht Todes-Läufe wurden so als Szenario-FAIL
  verbucht, obwohl die Ursache der Spielertod war.
- **Ursache:** Die Prüfungen kennen nur `data get entity`; fehlt die Entity, ist die Antwort leer und
  `inventory()` gibt `{}` zurück. Zusätzlich pollte `wait_for_agent()` bis zum vollen Timeout, weil ein
  verschwundener Bot nie `AGENT idle` meldet.
- **Fix:** `bot_status()`/`offline_detail()` fragen `aibrain status` (dieselbe Autorität, über die das
  Labor den Bot startet); alle Inventar-Prüfungen und `check_alive` nennen bei fehlendem Bot
  `bot offline (<Grund>)`. `wait_for_agent()` bricht nach einem 10-s-Intervall ab. Der Lauf wird als
  `"infra"` geschrieben, `scenario_status()`/`next_scenario()` ignorieren ihn, PROGRESS zeigt `INFRA`,
  `lab.py` endet mit `RESULT: INFRA`.
- **Beleg:** Vorher/nachher mit derselben simulierten Lage (`git show HEAD:scripts/lab.py` gegen den
  neuen Stand): `none of …` → `bot offline (Kein AIBrain aktiv) — no inventory to judge`. Ende-zu-Ende:
  Bot 14 s nach Start des `farm-wheat`-Laufs per `aibrain remove` entfernt → Log und Datensatz `INFRA`,
  `scenario_status()["farm-wheat"]` bleibt leer.
- **Nebenfund (nicht gefixt, Backlog 14):** `aibrain remove` entfernt nur den Manager-Eintrag; die
  Spieler-Entity bleibt mit vollem Inventar in der Welt (`list` zeigt sie, `data get entity` liefert
  36 Stacks, `/kill AIBrain` ändert HP 20 nicht). Prüfungen können also einen Phantom-Körper lesen.
- **Regel:** Ein Prüfergebnis ist erst dann ein Szenario-Urteil, wenn der Körper existiert; „nichts im
  Inventar" und „niemand da" müssen verschiedene Texte haben.

## 2026-12-06 · Ein PASS ohne Handlung: absolutes Inventar statt Zuwachs geprüft

- **Erkenntnis:** `wood-to-sword` bestand um 22:33 mit `steps: 13`, `first_craft_step: null` und einem
  Agentenabbruch („agent is looping: the same call (drop) repeated four times"). Die drei Prüfungen
  (`sticks`, `sword`, `wood`) waren schon im Startinventar erfüllt (376 Planken, 3 Holzschwerter).
- **Ursache:** `check_items`/`check_any_item` vergleichen absolute Bestände. Weil das Inventar den
  Serverneustart überlebt (Backlog 7), ist jedes Produktions-Szenario ohne eine Handlung erfüllbar.
- **Fix (offen, Backlog 13):** Startinventar je Szenario definieren und `check_gained` (Ende − Start)
  verwenden; bis dahin ist der Datensatz von 22:33:15 ungültig und nicht als Fortschritt zu zitieren.
- **Regel:** Ein PASS braucht mindestens eine gemessene Zustandsänderung, die zur Aufgabe gehört
  (hier: erster `craft`-Schritt vorhanden und Schwert-Zuwachs ≥ 1).

## 2026-12-07 · `craft` meldete `ok:true`, warf das Ergebnis aber auf den Boden — Zutaten weg

- **Erkenntnis:** `bow-from-spider` 01:04 FAIL (182 Schritte, `first_craft_step: 130`). Der Agent
  behauptete im Abschlussbericht „crafting is broken — craft returns ok=true and consumes inputs but the
  crafted item is never added". Nachgeprüft: `data get entity AIBrain Inventory` liefert exakt **36**
  Stacks, der Hauptrucksack war **36/36 voll** (Sättigung so hoch, dass Planken 6 und Sticks 9 Slots
  belegen). `craft stick 4` und `craft dark_oak_slab 6` liefen deshalb in `Inventory.add() == false`;
  `CraftingHelper` rief dann `spawnAtLocation` und antwortete trotzdem `ok:true`. Messbar: planks
  384 → 340 (**−44**), Sticks unverändert 576, kein einziges gecraftetes Item im Inventar.
- **Ursache:** `craft()` prüfte vor dem Verbrauch der Zutaten keinen Platz; der Notausgang „Ergebnis auf
  den Boden werfen" war von einem Erfolg nicht zu unterscheiden. Für den Agenten sah das wie ein
  kaputtes Crafting-System aus — er hörte auf zu craften und baute stattdessen.
- **Fix:** `CraftingHelper.craft()` prüft jetzt pro Craft `canHold()` (leerer Hauptslot **oder** Platz im
  vorhandenen Stack desselben Items); ohne Platz endet der Craft **vor** dem Verbrauch mit
  `{"ok":false,"free_slots":0,"error":"main inventory full (36/36 slots): drop something first — nothing
  was crafted"}`. `free_slots` steht in jeder Craft-Antwort. Zusätzlich neues Prüfkommando
  `/aibrain craft <item> <count>`, das das JSON direkt zurückgibt (deterministisch, ohne LLM).
- **Beleg (A/B auf demselben 36/36-Inventar, Build 01:07, Serverneustart 01:08):**
  `aibrain craft stick 4` → `{"ok":false,...,"free_slots":0,"error":"main inventory full (36/36 slots)…"}`,
  Planken per NBT unverändert 340. Danach einen Slot freigeräumt (Agent: `drop 64 dirt`, dirt 320 → 256),
  erneut `aibrain craft stick 4` → `{"ok":true,"crafted":4,"free_slots":0}`, Sticks 576 → **592**,
  Planken 340 → **332** (4 Crafts × 2 Planken) — das Ergebnis liegt jetzt wirklich im Inventar.
- **Regel:** Jedes Werkzeug, das Zutaten verbraucht, prüft **vorher**, ob das Ergebnis Platz hat.
  „Ergebnis liegt am Boden" ist kein Erfolg — und ein Agentenbericht („crafting ist broken") ist eine
  Hypothese, die gegen Inventar und NBT geprüft wird.

## 2026-12-06 · `find_entities` sagte „nichts da", während der Mob 87 Blöcke entfernt stand

- **Erkenntnis:** `bow-from-spider` 23:43 FAIL nach 295 Schritten: **14 ×** `find_entities(type=spider, radius=64)`
  → `count 0`, **0** `attack`-Aufrufe, Bot blieb im eigenen Krater (96.9, 125, -10.5). Zeitgleich standen
  zwei Spinnen in der Welt: `107.5, 129, -96.5` (≈86 Blöcke) und `147.5, 118, 69.5` (≈96 Blöcke) —
  belegt per RCON `execute as @e[type=minecraft:spider] run data get entity @s Pos`.
- **Ursache:** Zwei Dinge griffen zusammen. (1) `find_entities` deckelte `radius` auf **64** und antwortete
  nur `count:0` — kein Hinweis, dass die gesuchte Art überhaupt existiert. (2) Das Flag `entitySearchEmpty`
  verweigerte danach jedes `move_to` > 24 Blöcke („refusing to travel … to a guess") — also genau die Reise,
  die zum Mob geführt hätte. Ohne Ziel plante der Agent nur Häppchen und grub stattdessen.
- **Fix:** `CoreTools.findEntitiesTool` — Radius-Deckel 64 → **128**; findet eine typisierte Suche im Radius
  nichts, scannt sie bis 192 Blöcke und liefert `nearest_beyond_radius` {`pos`, `block_pos`, `distance`,
  `direction`} plus `hint` mit Kompassrichtung und Koordinaten. `entitySearchEmpty` bleibt nur wahr, wenn
  wirklich kein Ziel bekannt ist — der Anti-Wander-Schutz bleibt damit scharf.
- **Beleg (Ende-zu-Ende, Build 23:47, Serverstart 23:52):** Agent-Aufruf `find_entities(type=minecraft:spider,
  radius=16)` → `{"ok":true,"radius":16,"count":0,"entities":[],"nearest_beyond_radius":{"type":"minecraft:spider",
  "pos":[163.0,143.0,-96.2],"block_pos":"163, 143, -97","distance":87.8,"direction":"northeast"},
  "hint":"no minecraft:spider within 16 blocks; nearest one is 87.8 blocks northeast at 163, 143, -97 — walk
  there with move_to calls of at most 128 blocks instead of searching in place again"}`.
  Wächter-Beleg: nach genau dieser Antwort lief `Tool move_to {"x":103,"y":136,"z":-37} -> task` **ohne**
  Verweigerung (Log 23:50:47). Im Wiederholungslauf 23:53 wurde `find_entities {"type":"minecraft:spider",
  "radius":96}` akzeptiert (vorher hätte der Deckel 64 daraus still 64 gemacht).
- **Neuer Fehlschlag im Wiederholungslauf (andere Ursache, nicht in diesem Lauf gefixt):** nach 34 Schritten
  `AIBrain was slain by Zombie` (23:54:09), danach 12 Tode in Folge, weil der Auto-Respawn am „last safe spot"
  mitten in der Zombie-Gruppe landete (23:54:21–23:56:03). Backlog 15.
- **Regel:** „nichts im Suchradius" und „existiert nicht" müssen verschiedene Antworten sein — sonst sperrt
  der Anti-Wander-Schutz genau die Bewegung, die den Mob erreicht.

## 2026-12-07 · Spawn fiel in einen alten Schacht; der 1-Block-Aufstieg war unbaubar

- **Erkenntnis:** Zwei Ursachen hielten `bow-from-spider` fest. (1) Der RCON-Spawnpunkt (96.5, 145, -31.5)
  lag über einem 17 Blöcke tiefen 1×1-Schacht aus früheren Läufen — der Körper fiel auf y=128, und **jede**
  Bewegung endete `no path`/`stuck`. (2) `BotActions.stepToward` konnte **prinzipiell keinen** 1-Block-Aufstieg:
  der 0,6 breite Körper stößt 0,3 Blöcke **vor** der Zellmitte an die Stufe, geprüft wurde aber nur die Zelle
  der noch nicht erreichten Mitte; danach zentrierte der Code den Körper zurück → 80 Ticks Stillstand → `stuck`.
- **Ursache:** (1) Der Weltzustand ist persistent, der Lab-Startpunkt wird nicht zurückgesetzt. (2) Die
  Stufenprüfung lief am Zellraster statt an der Körperbreite.
- **Fix:** `BotManager.safeStandPosition()` verlegt den Spawn auf die nächste Zelle mit zwei Luftblöcken,
  festem Boden darunter und mindestens einem freien horizontalen Nachbarn (Suche ±8 horizontal, ±12 vertikal)
  und loggt die Verlegung. `BotActions.stepToward` hebt den Körper um 1.0, wenn die Box bereits in die nächste
  Spalte ragt und dort auf Fußhöhe ein fester Block mit zwei freien Zellen darüber liegt.
- **Beleg:** (a) Alter Lauf 01:09: `Spawned virtual player 'AIBrain' at 96.5 145.0 -31.5`; um 01:09:21 stand
  der Bot auf `96,128,-32`, danach 14 × `move_to` → `no path`/`stuck`. Neuer Build: Log
  `Spawn point (96.5, 145.0, -31.5) is not standable, using (95.5, 145.0, -31.5) instead`; Lauf 02:21 startete
  auf `[95.5, 145.0, -31.5]` und arbeitete 189 Schritte auf der Oberfläche.
  (b) Kontrollierte Stufe: `setblock 99 146 -31 minecraft:dirt` (Fußhöhe, eine Zelle voraus), dann
  `/aibrain goto 99 147 -31` → `MoveToTask: planned 2 waypoints`, `WalkTask arrived at 99, 147, -31 in 4 ticks`,
  Status `Pos 99.1 147.0 -30.9`; Testblock danach wieder Luft.
  (c) Im Szenariolauf 02:34:04–06 tötete der Bot eine Spinne im Nahkampf (`AttackTask hit minecraft:spider:
  14.0 -> 10.0 -> 6.5 -> 3.0 -> 0.0`, `AttackTask ok: defeated 1 target(s)`) und sammelte
  `minecraft:string x2` — vorher (01:15 / 02:21) endete derselbe Versuch mit `no hit in 200 ticks` bei
  17 Blöcken Distanz.
- **Offen:** Das Szenario bleibt FAIL: 2 Fäden < 3 für den Bogen, und der Lauf endete bei Schritt 158 mit
  `Agent failed: model request timed out` (DeepSeek, 150 s). Siehe Backlog.
- **Regel:** Ein `stuck` an einer 1-Block-Stufe ist ein Körperbreiten-Fehler im Bewegungs-Code, keine
  Geländeeigenschaft — erst den Schritt selbst testen (`setblock` + `goto`), bevor gegraben wird. Agenten-
  Notizen („can't jump", „crafting is broken") sind Hypothesen; die falschen `memory.json`-Einträge wurden
  hier entfernt und durch belegte Fakten ersetzt.

## 2026-12-07 · Die Pfad-Divergenz-Prüfung tötete jeden 2-Block-Abstieg

- **Erkenntnis:** `WalkTask` sollte erkennen, wenn der Körper den geplanten Pfad verlassen hat
  (Loch im Boden, Knockback). Die erste Fassung verglich `|waypoint.y − bot.getY()| > 1.5`,
  also Zellen-Y gegen Fuß-Y. Ein Abstieg von **zwei** Blöcken ist aber normales Gelände
  (Wegpunkt nennt die untere Zelle, während der Körper noch oben steht) und überschritt die
  Schwelle sofort.
- **Ursache:** Der Vergleich war symmetrisch, obwohl nur „Körper **unter** dem Pfad" ein
  Divergenzfall ist. Beim Planen von einer Kante ist der Körper zwangsläufig über den
  kommenden Wegpunkten.
- **Fix:** `WalkTask.tick()` prüft nur noch `below = waypoint.y − bot.getY()`;
  erst `below > 1.5` bricht mit `left the planned path … body X blocks below it` ab.
  Damit passieren Abstiege bis 2 Blöcke, und ein echter Sturz (vorher 3,0 Blöcke unter dem
  Wegpunkt) wird weiter erkannt.
- **Beleg (vorher):** Log 05:10:42–05:10:43 — Plan `98,146,-32 → 98,141,-37`, Wegpunkt 3
  `101.5,145.0,-32.5`, Körper `99.9,147.0,-31.5` → `body 3D-off by 2.0 blocks`; nach drei
  Re-Plaans stand der Bot in derselben Sekunde vor demselben Fehler, **0 Schritte** bewegt;
  der Agent meldete „stranded on a small isolated obsidian platform" (19 Schritte, FAIL).
- **Beleg (nachher):** Lauf 05:16 (neuer Build) startete noch auf `98,146,-32`, plante aber
  `43 Wegpunkte ab 98,137,-33` und erreichte Wegpunkt 5 auf dem Boden (`walk[5/43]`), tötete
  einen Zombie (`AttackTask ok: defeated 1 target(s)`); Inventar am Ende 24 Sticks und 3
  Holzschwerter (Start: 8/1). In diesem Lauf kam **kein** `left the planned path`-Abbruch vor —
  der einzige um 05:19:22 betraf einen Körper **2 Blöcke unter** dem Wegpunkt nach einem Sturz,
  also den beabsichtigten Fall. Der Lauf endete trotzdem FAIL, aber an einer neuen Ursache
  (Tod an einem Zombie 05:18:48, danach Blockade an einer diagonalen Stufe, Backlog 18).
- **Restursache (nicht in diesem Lauf gefixt, Backlog 18):** In der Zelle `102,137,-31` kam der
  Bot 81 Ticks nicht auf die diagonale 1-Block-Stufe nach `103,138,-30`; RCON-Blockprobe zeigt
  dort normale Geometrie (137 fest, 138/139 Luft). Drei Re-Plaans lieferten denselben Wegpunkt,
  und A* antwortete für ein 2 Blöcke entferntes Ziel mit `no path` — der 6000-Knoten-Deckel und
  die diagonale Stufenprüfung sind die nächsten Kandidaten.
- **Regel:** Eine Divergenz-Prüfung darf nur die Richtung bestrafen, die physisch unmöglich ist.
  „Körper über dem Wegpunkt" ist ein Abstieg, kein Ausbruch aus dem Pfad.

## 2026-12-07 · Der Agent gab beim Tod des Bots 1 s vor dem Auto-Respawn auf

- **Symptom (Survival-Lauf 5):** `Surv062344 was slain by Zombie` um 22:45:08 und `Agent failed: virtual player disappeared` um 22:45:10. Der Respawn folgte um 22:45:11. Danach starb der untätige Bot noch 8-mal am Spawn, Ergebnis 4/6.
- **Ursache:** `AgentController.tick` bricht ab, sobald der Bot `null` oder `isRemoved()` ist. `BotManager` plant den Respawn aber erst 40 Ticks nach dem Tod.
- **Fix (Task 8):**
  - `BotManager.respawnPending()`; der Agent wartet bis zu 10 s.
  - Ein laufendes Tool bekommt `{"ok":false,"died":true,"error":"bot died: …; respawned at …"}`.
  - Im Denkzustand kommt ein `[event]`-Hinweis in dieselbe Anfrage.
- **Regel:** Wenn ein Körper stirbt, muss der Agent das als Ereignis erfahren. Ein Abbruch ist die falsche Reaktion.

## 2026-12-07 · Das Holzschwert ging beim Graben kaputt, nicht beim Kampf

- **Symptom (Lauf 6):**
  - 32 Stöcke gecraftet, am Ende 31. Das Schwert wurde also gebaut.
  - Danach `equip wooden_sword` und 34 einzelne `mine_block` auf Erde und Stein.
  - Am Ende fehlte das Schwert, die Prüfung schlug fehl.
- **Ursache:** `BlockBreaker.bestToolSlot` meldet -1, wenn die Hand das beste Werkzeug ist. `equipBestTool` ließ das gehaltene Item dann in der Hand. Ein Schwert verliert beim Abbau 2 Haltbarkeit pro Block (59 gesamt).
- **Fix (Task 11):**
  - Abbau mit bloßer Hand wechselt auf einen leeren oder nicht beschädigbaren Slot. Notfalls wandert das Item in den Rucksack, mit Log-Zeile.
  - `AttackTask` rüstet vor dem Schlag die stärkste Nahkampfwaffe aus. Bewertet wird der MAINHAND-`ATTACK_DAMAGE`-Bonus; Stacks mit ≤1 Haltbarkeit werden übersprungen.
- **Beleg:** 3 Erdblöcke mit Schwert in Slot 0 abgebaut. Das Schwert hat danach keine `damage`-Komponente, und Slot 1 (leer) war ausgewählt.
- **Regel:** Werkzeugwahl ist eine Spielerentscheidung pro Aktion. Die Hand ist auch ein Werkzeug.

## 2026-12-07 · `craft` erlaubte ein 1×3-Schwert ohne Werktisch

- **Symptom (Live-AC Task 9):** Ein Schwert wurde ohne Tisch in Reichweite gecraftet. Der Tisch blieb im Rucksack.
- **Ursache:** `findPlan` verlangte einen Tisch erst ab mehr als 4 belegten Slots. Ein Schwert hat 3 Slots, aber 3 Zeilen. Das 2×2-Inventarraster fasst es in Vanilla nicht.
- **Fix (Task 10):**
  - Ohne Tisch nur Raster ≤ 2×2.
  - Formlose Rezepte mit ≤ 4 Zutaten (Pilzsuppe) werden zeilenweise ins 2×2 gelegt, weil `ShapelessRecipe.matches` Positionen ignoriert.
- **Fix (Task 9):** Braucht ein Rezept einen Tisch und liegt einer im Inventar, stellt `craft` ihn selbst neben den Bot und craftet. Das Ergebnis enthält `placed_table`.
- **Beleg:**
  - Pilzsuppe ohne Tisch: kein `placed_table`.
  - Schwert: `placed_table` bei 304,100,303. `execute if block` findet dort den Tisch, und die Spitzhacke blieb in Slot 0.
- **Regel:** Vanilla-Treue prüft man an der Rasterform, nicht an der Zahl der Zutaten.

## 2026-12-07 · `mine_block` meldete Erfolg, bevor die Drops eingesammelt waren

- **Symptom (Live-AC vor Task 12):** Der Block war Luft, das Tool meldete `ok:true`, aber die Erde lag noch als Item am Boden.
- **Ursache:** `MineBlockTask` beendete sich, sobald das Ziel Luft war. Das galt auch in der COLLECT-Phase, die die Drops aufsammeln sollte.
- **Fix (Task 12):**
  - Luft am Ziel beendet die Aufgabe nur außerhalb von COLLECT.
  - Gesammelt werden Drops im Umkreis von 3 Blöcken um die Blockmitte.
  - Nach 240 Ticks ohne Einsammeln und bei vollem Inventar bleibt das Ergebnis `ok:true` mit Hinweis. Der Block ist ja abgebaut, und `mine_nearest` läuft weiter.
- **Beleg:** Log `broke 304,100,306 in 15 ticks, collected after 31 ticks`; NBT zeigt die Erde im Inventar.
- **Regel:** Ein Abbau ist erst fertig, wenn der Spieler die Beute hat. Fehlende Beute ist aber kein Fehlschlag des Abbaus.

## 2026-12-07 · Das Testskript übersah beschädigte Werkzeuge im Inventar

- **Symptom (Lauf 8):** Die Prüfung meldete „sword crafted — []“. Die Spielerstatistik zeigte aber `used wooden_sword 12`, `broken 0`.
- **Ursache:** `survival_test.py` zerlegte die NBT-Liste mit `\{[^{}]*\}`. Ein benutztes Werkzeug trägt `{components: {"minecraft:damage": 12}, …}`. Der Regex trifft dann nur das innere Compound ohne `id`, und das Item fehlt ohne Fehlermeldung.
- **Fix:** `scripts/nbt_inventory.py` trennt die Einträge nach Klammertiefe, wie `lab.py` auf `main`. Dazu kommt `scripts/test_nbt_inventory.py` mit dem Original-NBT aus Lauf 8.
- **Regel:** Bevor ein Fehlschlag dem Bot angelastet wird, gegen eine zweite Quelle prüfen: Spielerstatistik (`world/players/stats/<uuid>.json`) oder Kill-Zähler. Eine Prüfung, die „nichts gefunden“ meldet, kann selbst blind sein.

## 2026-12-07 · Skelette lassen manchmal keinen Knochen fallen

- **Symptom (Lauf 7):** Ein Skelett wurde getötet und ein Pfeil eingesammelt, aber kein Knochen. Die Prüfung „flesh/bones“ schlug fehl.
- **Ursache:** Vanilla lässt 0–2 Knochen und 0–2 Pfeile fallen. Etwa ein Drittel der echten Kills ergibt also keinen Knochen.
- **Fix:** Der Kill wird über den Server-Zähler `minecraft.killed:minecraft.zombie|skeleton` (Scoreboard, nur beobachtend) belegt. Als Drop zählen Fleisch, Knochen oder Pfeil, denn ohne Feuerstein und Federn kann der Bot keinen Pfeil craften.

## 2026-12-07 · Survival-Lauf 9 bestand 7/7, und die Agentenantwort übertrieb trotzdem

- **Beleg:** NBT-Inventar per `data get entity`, Spielmodus 0, Server-Kill-Zähler zombie=2, skeleton=0.
- **Beobachtung:** Der Agent meldete „killed 2 zombies plus a skeleton“. Der Zähler kennt kein vom Bot getötetes Skelett. Knochen und Pfeile lagen von einem Skelett herum, das anders starb.
- **Regel:** Die Abnahme stützt sich nur auf Server-Zustand, also Zähler, NBT und Statistik. Die Zusammenfassung des Agenten ist eine Behauptung.

## 2026-12-07 · WalkTask verbrauchte Wegpunkte, die der Körper nie erreichte

- **Erkenntnis:** Ein Körper, der in eine Grube gefallen war, „lief" die Wegpunkte der
  Oberflächenroute 1,5 Blöcke über sich ab, verbrauchte den ganzen Pfad und meldete
  `arrived` an einem Ziel, auf dem er nie stand.
- **Ursache:** `WalkTask` wertete einen Wegpunkt als erreicht, wenn horizontal ≤ 0,6 **und
  vertikal ≤ 1,2** Blöcke Abstand waren, und `finish()` akzeptierte 1,0 Block Höhendifferenz.
  Movement ist kinematisch: ein echter Treffer liegt exakt auf der Fußhöhe des Wegpunkts.
- **Fix:** `gg.kai.aibrain.util.ReachRule` (horizontal 0,6 / vertikal 0,35) entscheidet für
  Wegpunkt **und** Ziel; der Index rückt nur noch vor, wenn die Regel erfüllt ist.
- **Beleg:** Lauf 06:22:32 `planned 45 waypoints from 98,146,-32`, Körper `104.1,141.5` bei
  Wegpunkt `104.5,143.0` → `reached 6/45` (alter Stand); 06:23:53 `WalkTask arrived at
  119,133,-10` für Ziel `118,134,-10`. Nach dem Fix (Lauf 06:37): keine Ankunft mehr unterhalb
  des Ziels, stattdessen `stuck at 124,136,-18` vor der 1-Block-Stufe (nächste Ursache).
- **Regel:** „Erreicht" heißt: dieselbe Fußhöhe. Halbe Blöcke sind ein Sprung, keine Ankunft.

## 2026-12-07 · Eine 1-Block-Stufe galt als Ankunft (Bot kletterte nie)

- **Erkenntnis:** Stand der Körper exakt unter einem Wegpunkt/einer `/aibrain goto`-Zelle
  (horizontal 0, 1 Block höher), antwortete `stepStraight` sofort `true` („angekommen") und
  bewegte sich nicht. Der Bot hing 80 Ticks vor jeder Stufe, drei Re-Plaans änderten nichts.
- **Ursache:** Der Kurzschluss `|dy| <= 1.0 → return true` sitzt **vor** dem Kletterzweig;
  `climbVertically` wurde für genau den 1-Block-Fall nie aufgerufen.
- **Fix:** Nur `|dy| <= 0.001` gilt als angekommen; jeder andere senkrechte Unterschied geht
  durch `climbVertically` (1 Block pro Tick).
- **Beleg:** Vorher 06:37:40 `stuck at 124,136,-18 … next waypoint 124.5,137.0,-17.5, bot at
  124.5,136.0,-17.5` (81 Ticks, 0 Bewegung). Nachher 07:02 `aibrain goto 602 102 603`:
  Körper stieg von y=101.0 auf **y=102.0** (vorher: `arrived:true` bei y=101.5 in 2 Ticks).
  Offen: derselbe Lauf endete danach mit `stuck at 602,102,603 … bot at 602.5,102.0,603.5` —
  der Körper stand auf der Zielzelle, der Walk lief trotzdem in den 80-Tick-Timeout
  (nächste Messung: hat die Zielzelle 602,102,603 überhaupt eine Stützfläche?).

## 2026-12-07 · Auto-Respawn benutzte einen veralteten „letzten sicheren Punkt"

- **Erkenntnis:** Nach einem Tod setzte der Auto-Respawn den Bot 2 s später an dieselbe Stelle
  zurück, an der er starb; zehn Tode in zwei Minuten (`06:48:01`–`06:49:48`, je „was slain by
  Zombie" nach ~12 s), bis der Agent mit `virtual player disappeared` abbrach.
- **Ursache:** `lastSafePos` wird nur aktualisiert, wenn beim 1-s-Tick **kein** Hostile im
  12-Block-Radius steht; bei Nacht in einer Zombie-Gruppe bleibt der letzte Wert von Mittag
  stehen und wird beim Respawn ungeprüft wiederverwendet.
- **Fix:** `BotManager.safeRespawnSpot()` prüft den Kandidaten **beim Respawn** erneut und
  sucht sonst ringförmig (4-Blöcke-Schritte, 8–64 Blöcke) die nächste Zelle mit zwei Luft-
  blöcken, festem Boden und ohne Monster im 12-Block-Radius; findet sie nichts, sagt das Log
  das ausdrücklich (`no hostile-free cell within 64 blocks`).
- **Beleg (Stand):** Build grün, Deploy 07:02. End-to-End noch **nicht** belegt — seit dem
  Deploy ist der Bot nicht mehr mit Monstern in Reichweite gestorben; das ist die erste Probe
  im nächsten Lauf (Logzeile `Auto-respawn: … is not safe any more, searching …`).

## 2026-12-07 · Die Laborwelt am alten Spawn ist ausgehöhlt

- **Erkenntnis:** `aibrain spawn` setzte den Bot auf eine **schwebende Obsidian-Plattform**
  bei `98,146,-32`; jedes `move_to` – auch auf Nachbarzellen – antwortete `no path`, weil die
  Umgebung von früheren Läufen bis y=137 abgetragen ist. Der Agent meldete korrekt „trapped on
  an isolated obsidian platform" (Lauf 06:52, FAIL nach 2 Minuten).
- **Ursache:** Testaufbau über viele Läufe: gegrabene Schächte/Krater bleiben in
  `world-survival`; der Weltspawn zeigt weiter auf die zerstörte Stelle.
- **Fix (Testaufbau, dokumentiert):** `setworldspawn 600 101 600` (unberührtes Gelände,
  `aibrain spawn` landet auf festem Boden bei `602.5,101,603.5`). Kein `/give`, kein `/summon`.
- **Beleg:** `Spawn point (600.5, 101.0, 600.5) is not standable, using (602.5, 101.0, 603.5)`;
  `Pos 602.5 101.0 603.5`, HP 20. Vorher (600,120,600 auf einem Baum) stürzte der Bot 18 Blöcke
  tief und starb (`Lauf 07:01 → INFRA: Kein AIBrain aktiv`).

## 2026-12-07 · Fischen war am Labor-Spawn nicht erreichbar (kein Faden, kein Wasser)

- **Symptom:** `fish-with-rod` 11:17–11:24 FAIL. Der Agent suchte korrekt, fand aber
  `find_entities(spider, radius=128)` → 0 Treffer (zweimal), `scan_blocks(minecraft:cobweb,
  radius=24)` → 0 und `scan_blocks(minecraft:cave_air, radius=16)` → 0. Danach grub er einen
  Schacht bis y=82 und brach ehrlich ab: „no accessible string (no spiders/cobwebs/caves)“.
  `locate biome minecraft:river` → 409 Blöcke entfernt, `beach` 1312, `ocean` 472.
- **Ursache:** Der Spawn `600,101,600` ist ein fester Berg: nachts spawnen auf der Oberfläche
  keine Spinnen (und es ist Tag), es gibt keine Höhlen in Reichweite, und das nächste offene
  Wasser liegt hunderte Blöcke entfernt. Das Szenario verlangte 2 Faden (Spinne) und ein
  Gewässer — beides existiert dort nicht; kein Bot-Fehler.
- **Fix (Testaufbau, dokumentiert):** Das Szenario startet jetzt mit `stick 8, string 2,
  crafting_table 1` (statt Faden selbst zu erjagen — das prüft `bow-from-spider`) und
  `setup: tp AIBrain 619.5 59 590.5` an einen per `execute if block` verifizierten trockenen
  Rand des Höhlensees (Luft über festem Boden, Wasser bei `620,59,589/588` und `620,58,590`).
  Kein `/give`, kein `/fill`. Das Craften der Rute bleibt Teil des Szenarios.
- **Beleg (PASS 12:33:56):** 15 Schritte, erster Craft Schritt 6, `minecraft:cod +1 (had 0)`;
  unabhängig per RCON: Inventar enthält `minecraft:fishing_rod` und `minecraft:cod`.

## 2026-12-07 · FishingTask warf blind: 25 Casts, Bobber immer neben dem Wasser

- **Symptom:** Lauf 11:35–11:57 im Höhlensee: `FishingTask cast 1..4` mit Bobber bei
  `633,56,607`, jedes Mal nach 701 Ticks `no bite`, danach neue `fish`-Aufrufe an anderen
  Stellen (631/633, 56/57) — insgesamt über 25 Casts ohne einen einzigen Biss.
- **Ursache:** Der Task rief `gameMode.useItem` in Blickrichtung auf, ohne zu prüfen, wohin
  der Bobber fliegt. `execute if block 633 56 607 minecraft:water` → kein Wasser; der Haken
  hing auf dem Fels über dem Pool. Der Task wartete trotzdem die vollen 35 s pro Cast ab
  und meldete „no bite“, statt „der Cast landete nicht im Wasser“.
- **Fix (Java):** `FishingTask` sucht den nächsten Wasserblock (8×3×8, ≥2 Blöcke Abstand),
  dreht den Körper dorthin (`setYRot/setXRot/setYHeadRot`), castet und prüft nach 12 Ticks
  `hook.blockPosition()` gegen `Blocks.WATER`. Landet der Bobber daneben, wird sofort
  eingeholt und der nächste Wasserblock probiert (max. 8 Landeversuche, 6 Wasser-Casts).
  Lachs/Kabeljau/Tropenfisch/**Kugelfisch** zählen als Fang; `lab.py` prüft Kugelfisch mit.
- **Beleg:** Lauf 12:26 meldet jetzt `cast 3 landed at 609,71,585 on Block{minecraft:air}
  (not water), reeling in and aiming at the next water block` — der Grund steht im Log,
  statt 35 s zu verbrennen.

## 2026-12-07 · Ein Oberflächen-Bobber ist nicht `isInWater()`

- **Symptom:** Mit dem ersten Lande-Check meldete der Task `landed at 620,58,591 on
  Block{minecraft:water} (not water)`: der Block war Wasser, `hook.isInWater()` aber false.
- **Ursache:** Der Bobber schwimmt auf der Oberfläche; `Entity.isInWater()` ist dort false,
  obwohl der Block unter ihm Wasser ist (gemessen 12:15:47). Vanilla fischt aus genau dieser
  Position.
- **Fix:** Der Lande-Check akzeptiert `hook.isInWater() || blockState.is(Blocks.WATER)`.
  Danach biss es im selben Lauf (12:32:58 `bite after 290 ticks`).

## 2026-12-07 · `fill … air replace water` ist zerstörend und kein Messwerkzeug

- **Fehler (eigener Testaufbau, außerhalb eines Szenarios):** Als Wasser-Probe wurde
  `fill 607 22 600 615 28 608 minecraft:air replace minecraft:water` benutzt. Antwort:
  `Successfully filled 22 block(s)` — die Probe hat 22 Wasserblöcke des Höhlensees entfernt.
  (`fill … water replace water` zählt dagegen 0, weil Wasser→Wasser nichts ändert.)
- **Regel:** Wasser nur lesend prüfen: `execute if block <x> <y> <z> minecraft:water run …`
  oder das mod-eigene `scan_blocks`. `fill … replace` niemals zum Zählen benutzen. Der
  Schaden ist im BACKLOG vermerkt; das Szenario nutzt jetzt den intakten See bei 620,58,590.

## 2026-12-07 · `fish` meldet `fish_caught:0`, obwohl der Fisch im Inventar liegt

- **Symptom (PASS-Lauf 12:33:56):** Der Agent berichtet: „the fish tool reported
  fish_caught:0 but the cod was actually in the inventory“. `minecraft:cod +1` war im
  Inventar; die Szenario-Prüfung bestand.
- **Ursache:** `FishingTask` zählt direkt nach `useRod` + `pickupNearbyItems`; der Drop wird
  erst im nächsten Tick eingesammelt, `fishCount` sieht ihn noch nicht und der Task castet
  weiter, statt den Fang zu melden.
- **Offen (BACKLOG 23):** Nach dem Biss einige Ticks auf den Inventar-Zuwachs warten (oder
  den Drop in Reichweite als Fang zählen), bevor „0 Fische“ gemeldet wird.
- **Fix eingebaut 2026-12-07 15:20 (Beleg offen):** `FishingTask.pendingCatch` — nach dem
  Einholen wird bis zu 40 Ticks auf `fishCount`-Zuwachs gewartet und der Fang dann gemeldet,
  statt sofort neu zu casten. Noch kein Angel-Lauf mit diesem Build; der nächste
  `fish-with-rod`-Lauf muss `fish_caught ≥ 1` bei vorhandenem `minecraft:cod` zeigen.

## 2026-12-07 · `gamerule randomTickSpeed` existiert in 26.3 nicht — das Setup lief stumm ins Leere

- **Symptom:** `farm-wheat`-Lauf 15:14 hätte mit beschleunigtem Wachstum laufen sollen; nach
  17 Minuten war das gepflanzte Weizen aber erst `age=1` (Vanilla-Tempo).
- **Ursache:** 26.3 benennt Gamerules in snake_case. `gamerule randomTickSpeed 120` antwortet
  `Incorrect argument for command gamerule randomTickSpeed<--[HERE]`; `lab.py` hat die Antwort
  nicht geprüft und das Spiel blieb bei `random_tick_speed 3`.
- **Fix:** Szenario-Setup nutzt `gamerule random_tick_speed 120`, `teardown` setzt wieder 3;
  `lab.py` führt `teardown`-Befehle nach den Prüfungen aus (auch wenn eine Prüfung wirft) und
  schreibt `test_setup` in den Lauf-Datensatz. Vor jedem neuen Setup-Befehl die Antwort prüfen —
  ein stilles `Incorrect argument` ist kein Setup.
- **Beleg:** während des Laufs `gamerule random_tick_speed` → 120; Weizen `613,85,608` um 15:23
  gepflanzt, 15:27:35 als `age=7` geerntet; nach dem Lauf steht das Gamerule wieder auf 3.

## 2026-12-07 · Tilling scheiterte an der Blickrichtung und an Pflanzen über der Erde

- **Symptom:** `use_block` mit der Holz-Hacke lieferte `Pass[]` oder eine bare
  `java.lang.NullPointerException`; die Läufe 13:49 und 14:03 erzeugten **keinen** Farmland-Block,
  der Agent erklärte Tilling für „nicht unterstützt“.
- **Ursache (a):** `BotActions.facing` rechnete Auge→Blockmitte und rief
  `Direction.getNearest(x, y, z, null)`; bei Gleichstand zweier Achsen kommt `null` zurück, und
  `disallowedFaces().contains(null)` warf die NPE. Für Blöcke unter Augenhöhe kam `DOWN` heraus —
  genau die Fläche, die die Hacke ablehnt.
- **Ursache (b):** Vanilla verlangt Luft direkt über der Erde; die Zielzellen trugen Gras bzw.
  eine Schneeschicht, also tat die Hacke nichts.
- **Fix:** `facing` liefert die Fläche Block→Auge (nie null, für Blöcke unter dem Körper nie DOWN);
  `use_block` nennt bei `Pass[]` den Block über der Zielzelle (`above`) und bei einer Hacke einen
  `hint`; `AgentController` loggt Tool-Exceptions, statt einen stummen Spalt zu hinterlassen.
  Die falschen Erinnerungen `use_block_hoe_tilling_broken`/`..._unsupported` und das Skill
  `attempt_wheat_farm_blocked_by_tilling.json` wurden gelöscht — sonst wiederholt der Agent die
  Fehlannahme aus dem Protokoll.
- **Beleg:** 15:14:26 Hacke auf `601,100,603` → `Success`, Advancement „A Seedy Place“;
  15:22:40 auf eine verdeckte Zelle → `hint … above 613, 85, 608 is minecraft:snow`; nach
  `mine_block` der Schneeschicht 15:23 erneut Success; Ernte 15:27:35.

## 2026-12-07 · `scan_blocks` zeigt keine Block-States — reif und unreif sehen identisch aus

- **Symptom:** Der Agent pflanzte Weizen, scannte und sah nur `minecraft:wheat`; ob die Pflanze
  `age=0` oder `age=7` war, stand nirgends. Er gab die Pflanze auf und suchte neue Samen.
- **Fix:** `scan_blocks`-Einträge tragen jetzt `state` neben `block`, z. B.
  `minecraft:wheat[age=7]`; die Aufgabe nennt `age=7` als Reifekriterium.
- **Beleg:** Der PASS-Lauf 15:28:15 meldet „scan_blocks confirmed minecraft:wheat[age=7] at
  613,85,608“ und erntet dort `minecraft:wheat +1`.

## 2026-12-07 · Am Krater-Spawn kommt der Bot nicht mehr hoch — Szenarien brauchen eine saubere Startzelle

- **Symptom:** `bread-from-wheat` 15:39–15:51 (203 Schritte, step limit): kein Brot, stattdessen
  `WalkTask stuck at 605, 99, 604 heading to waypoint 606.5,100.0,604.5` (83…112 Ticks, mehrfach)
  und `MoveToTask … search budget exhausted after 24000 nodes (6 blocks to the goal)`. Der Bot hing
  am Rand des selbst gegrabenen Kraters, obwohl das Ziel 6 Blöcke entfernt auf der Oberfläche lag.
- **Ursache:** Der Weltspawn `600,101,600` liegt in einem Gebiet, das frühere Läufe bis y≈84
  ausgehöhlt haben. Jeder Lauf startet dort und muss erst aus dem Loch heraus; A* verbraucht sein
  Knotenbudget in den Hohlräumen, und 1-Block-Diagonalen bleiben stecken (BACKLOG 18).
- **Nicht die Ursache:** Tilling/Pflanzen/Ernte — der Bot pflanzte und erntete 1 Weizen im selben Lauf
  (`minecraft:wheat 1` im Endinventar), und `random_tick_speed` stand auf 120 (Setup + Teardown belegt).
- **Fix (nächster Schritt, BACKLOG 25):** Szenario-Start per `tp` auf eine per `execute if block`
  verifizierte Wiese (`570,602`: Gras auf y=109, Luft darüber, kein Schnee; `locate biome meadow`
  liefert [568, 101, 600]) statt am Krater zu spawnen. Alternativ den Knoten-Deckel für Ziele ≤ 16 Blöcke
  anheben und `nodes exhausted` im Fehlertext nennen (BACKLOG 18b).

## 2026-12-07 · Kein Warte-Primitiv: der Loop-Guard beendet jedes Szenario, das auf eine langsame Welt wartet

- **Symptom:** `bread-from-wheat` 16:56–16:59: der Bot tillingte zwei Zellen, pflanzte und tillingte
  die dritte, dann rief er im Zwei-Sekunden-Takt dasselbe
  `scan_blocks {"block":"minecraft:wheat","limit":10,"radius":6}` (16:59:17–16:59:36) und starb an
  `agent is looping: the same call (scan_blocks) repeated four times without progress` — 109 Schritte,
  `bread +0`, drei Farmland- und drei Weizen-Zellen blieben in der Welt.
- **Ursache:** `AgentController.repeatsWithoutProgress()` zählt jede identische Tool-Signatur, und
  es gab **kein** Werkzeug, mit dem der Agent Zeit vergehen lassen kann. Für langsame Verfahren
  (Weizen braucht Minuten bis `age=7`, ein Ofen Sekunden pro Item, Mob-Spawns) war wiederholtes
  Beobachten die einzige legale Aktion — genau die der Guard verbietet. Bei `farm-wheat` fiel das
  nicht auf, weil der Agent dort zufällig andere Aufrufe dazwischenschob.
- **Fix:** neues Tool `wait(seconds)` (1–100 s, Default 30) auf Basis von `bot/tasks/WaitTask`
  (max. 2000 Ticks = 100 s, also unter dem 120-s-`actionDeadline` des Agenten). Es läuft als Task,
  der Agent bleibt im Zustand ACTING und verbraucht keine Schritte. Tool-Beschreibung und
  Systemprompt (Punkt 7) nennen den Grund: nicht `scan_blocks` poll-en, sondern warten.
- **Beleg:** Lauf 17:04–17:10: drei `Tool wait`-Aufrufe (`seconds 100/100/80`, Log 17:05:24,
  17:07:06, 17:08:49), `Task finished: wait[2000/2000 ticks] -> OK {"waited_ticks":2000,…}`, danach
  Ernte aller drei `wheat[age=7]` und 17:10:27 `Tool craft {"item":"minecraft:bread"}`;
  `state/runs.jsonl` 17:10:49 `passed:true`, `bread +1 (had 0)`, 48 Schritte, `first_craft_step 46`.
- **Regel:** Jedes Szenario, das auf Wachstum, Schmelze oder Spawns wartet, muss `wait` benutzen;
  wenn ein Lauf mit „same call repeated four times" endet, ist zuerst zu prüfen, ob es für den
  beobachteten Vorgang überhaupt ein Warte-/Fortschritts-Primitiv gibt.

## 2026-12-07 · `aibrain remove` blieb wirkungslos, weil die Abmeldung am Client hängt

- **Symptom:** Nach `aibrain remove` meldete `aibrain status` „Kein AIBrain aktiv.", aber
  `list` zeigte weiter `1 of a max of 20 players online: AIBrain` und
  `data get entity AIBrain Pos` lieferte `[570.5d, 110.0d, 602.5d]` — Prüfungen konnten den
  Rucksack eines Körpers lesen, den das Labor für entfernt hielt (BACKLOG 14).
- **Ursache:** `discard()` stand zwar im Code, wurde aber durch `if (!removed.isRemoved())`
  übersprungen; und `connection.disconnect()` endet bei einer `FakeConnection` in
  `handleDisconnection()` (No-op) — die eigentliche Vanilla-Abmeldung läuft im Client-Listener,
  den ein serverseitiger Fake-Spieler nicht hat. Der `ServerPlayer` blieb in `PlayerList.players`,
  und genau über diese Liste lösen `list` und `data get entity <Name>` auf.
- **Fix:** `BotManager.remove()` entfernt den Spieler explizit aus der `PlayerList`
  (`list.getPlayer(uuid) != null → list.remove(removed)`) und ruft danach immer `discard()`.
- **Beleg:** Vorher `1 … AIBrain` / `[570.5d, 110.0d, 602.5d]`; nach Build + Neustart
  `aibrain remove` → `0 of a max of 20 players online`, `data get entity AIBrain Pos` =
  `No entity was found`; erneutes `spawn` spielt das gespeicherte Inventar wieder ein
  (wooden_hoe 1, bread 1, wheat_seeds 9).
- **Regel:** Ein `disconnect()` auf einer `FakeConnection` ist keine Abmeldung. Bei jedem
  „Status sagt weg, Welt sagt da" zuerst `list` und `data get entity <Name>` prüfen, nicht
  `aibrain status`.

## 2026-12-07 · Schritt hoch braucht Luft im Quellfeld (A* plante unmögliche Stufe)

- **Symptom:** Lauf `charcoal-torch` 18:23 · `WalkTask failed: timeout after 1149 ticks at waypoint 1/9`,
  zweimal hintereinander mit demselben Wegpunkt (`576.5,101.0,604.5`, Körper `576.6,100.0,605.5`),
  dazwischen drei Re-Plaans mit identischem Ergebnis. Jeder Versuch verbrannte 57 s.
- **Ursache:** `Navigator.walkCost()` erlaubte eine Ein-Block-Stufe (`dy > 0`), ohne die Luft über
  dem Körper **in der Quellspalte** zu prüfen. Die Weltprobe per RCON zeigte: Zielzelle
  `576,101,604` war Luft, ihr Boden `576,100,604` fest — aber `576,102,605` (Kopfzelle der
  Quellspalte beim Hochsteigen) war **Stein**. Der Körper konnte weder hoch (Decke) noch
  seitwärts (Stufenblock auf Fußhöhe), A* lieferte die Kante trotzdem immer wieder.
- **Fix:** `walkCost` verlangt bei `dy > 0` zusätzlich `passable(fromX, y, fromZ)` und
  `passable(fromX, y+1, fromZ)`. Ist die Decke zerbrechbar, bleibt die `digUp`-Kante
  (Decke abbauen, dann steigen) als legaler Weg übrig.
- **Beleg:** Unit-Test `NavigatorTest.stepUpNeedsHeadroomInTheSourceColumn` (blockierte Decke →
  kein Pfad; ohne Decke → Pfad, Ziel erreicht), `./gradlew test` grün. End-zu-End im zweiten
  Szenariolauf (`charcoal-torch` 18:37–18:42, PASS): **0** `timeout after … ticks at waypoint`
  (Lauf 1: 2 × 57 s auf demselben Wegpunkt); die verbleibenden `left the planned path` werden
  sofort neu geplant und hängen nicht mehr.
- **Regel:** Eine Stufe ist nicht nur eine Frage der Zielzelle. Bei jedem `dy > 0` prüfen, ob der
  Körper im Quellfeld auf die neue Fußhöhe passt (Fuß- **und** Kopfzelle), sonst ist die Kante
  für einen 1,8 hohen Körper unpassierbar.

## 2026-12-07 · Fang war im Inventar, das Werkzeug meldete `fish_caught:0`

- **Symptom:** Lauf `fish-with-rod` 12:33:56 war PASS (`minecraft:cod +1`), aber der Agent berichtete
  „the fish tool reported fish_caught:0 but the cod was actually in the inventory". Damit war der
  Fang nur noch an der Prüfung ablesbar, nicht am Werkzeug — und die Prüfung allein kann den Fehler
  nicht von einem geglückten Fang unterscheiden.
- **Ursache:** `FishingTask` zählte direkt nach `useRod` + `pickupNearbyItems`; der Item-Drop des
  Fangs entsteht erst ein bis zwei Ticks später. `after == before` → der Task castete weiter und
  addierte am Ende `0`.
- **Fix:** `pendingCatch` (Build 15:20) wartet nach dem Einholen bis zu 40 Ticks auf Zuwachs bei
  `fishCount` und meldet den Fang dann.
- **Beleg (Ende-zu-Ende):** `testserver-survival/logs/latest.log` 21:05:44
  `Task finished: fish[5 cast(s), bobber out] -> OK {"ok":true,"casts":5,"fish_caught":1,"ticks":1355,
  "caught_at_tick":1355,"detail":"caught 1 fish …"}`; Inventar `minecraft:salmon:1`, Prüfung
  `minecraft:salmon +1 (had 0)`, Lauf 21:06:06 `passed:true` in 15 Schritten.
- **Regel:** Ein Zähler, der im selben Tick wie die Aktion gelesen wird, ist kein Beweis für „nichts
  passiert". Und: Wenn eine Prüfung (Inventar) und ein Werkzeug (JSON) dasselbe Ereignis beschreiben,
  müssen **beide** geprüft werden — sonst bleibt ein Werkzeugfehler unsichtbar, weil die Prüfung
  weiterhin grün ist. `scripts/lab.py` liest dafür jetzt das Task-JSON aus dem Logfenster
  (`task_results_since`, Check `fish_tool`).

## 2026-12-07 · `LOG` muss beim Import auflösbar sein, weil `SCENARIOS` Checks sofort baut

- **Symptom:** `NameError: name 'LOG' is not defined` beim Import von `scripts/lab.py`, nachdem ein
  Check auf das Serverlog zugriff.
- **Ursache:** `SCENARIOS` wird auf Modulebene aufgebaut und ruft die Check-Factories sofort auf;
  `LOG = mcenv.log_path()` stand weiter unten in der Datei.
- **Fix:** `LOG` direkt nach `SERVER_DIR`/`BOT` definiert (die Zuweisung ist billig, `mcenv.log_path()`
  liest nur Env/Defaults).
- **Regel:** Alles, was eine Check-Factory beim Import schon anfasst, muss oberhalb von `SCENARIOS`
  definiert sein — auch wenn die Funktion selbst erst zur Laufzeit aufgerufen wird.

## 2026-12-07 · `SCENARIOS`-Checks sind Factories: `("name", check())` schreibt einen Harness-FAIL

- **Symptom:** Lauf `fish-with-rod` 21:11:12: `[PASS] fish — minecraft:cod +1 (had 0)`, danach
  `[FAIL] fish_tool — check error: 'tuple' object is not callable`; `RESULT: FAIL`, obwohl der Bot
  den Fisch gefangen hatte.
- **Ursache:** In `SCENARIOS` steht pro Prüfung `(name, check)` mit einem *aufrufbaren* Check.
  `check_gained_any(...)` liefert eine Funktion, `check_fish_tool_report()` liefert dagegen schon das
  Ergebnis-Tupel — die Schleife in `run_scenario` ruft `check()` auf einem Tupel auf.
- **Fix:** `("fish_tool", check_fish_tool_report)` (ohne Klammern), danach `callable`-Probe:
  `[('fish', True), ('fish_tool', True)]`.
- **Regel:** Neue Checks immer ohne Klammern eintragen; `run_scenario` fängt die Ausnahme zwar als
  `check error: …`, aber der Lauf wird dann als Szenario-FAIL gewertet. Ein `check error` im
  Ergebnis ist ein Harness-Fehler, kein Bot-Befund — vor dem Debuggen des Bots zuerst die Prüfung
  selbst aufrufen (`python3 -c "import lab; print(lab.check_…())"`).

## 2026-12-07 · Angeln: der Bobber landet über dem Wasser, nicht darin

- **Symptom:** Lauf `fish-with-rod` 21:04:13 · sechs Casts in 21 Sekunden, alle `landed at … on
  Block{minecraft:air} (not water)`, Bobber jeweils auf `619,60,590` — der Bot stand auf
  `619.5,59,590.5`, das angepeilte Wasser lag bei `619,59,588` / `620,59,589`. Erst als der Bot
  (beim Ausweichen) elf Blöcke tiefer auf `623,48,590` stand, fiel der Bobber ins Wasser
  (`cast 4: aimed at water 623,48,592`) und der Biss kam nach 504 Ticks.
- **Ursache (noch nicht isoliert):** Der Wurf ist kurz und flach; `face()` zielt auf die Blockmitte,
  aber der Bobber startet auf Augenhöhe und fällt nach ~2 Blöcken. Gemessen: Ziel `619,59,588`
  (zwei Blöcke nördlich), Landung `621,58,591` (zwei Blöcke östlich, einer südlich) — also nicht
  nur zu kurz, sondern in die falsche Richtung. Ob Yaw/Pitch beim `gameMode.useItem` schon greifen
  oder die Blickrichtung erst danach gesetzt wird, ist offen.
- **Wirkung:** 6–8 Casts (und damit fast das `MAX_LANDING_TRIES`-Limit) pro Angelstelle; der Bot
  verliert dabei HP (20 → 13,17), weil er beim Ausweichen in den See stürzt.
- **Nächster Schritt:** Nach dem Cast `hook.getDeltaMovement()`, `bot.getYRot()/getXRot()` und die
  Bobber-Position über 5 Ticks loggen; erst damit ist belegbar, ob der Wurfvektor falsch ist oder
  die Reichweite. Kein Fix vor dieser Messung.

## 2026-12-07 · `immediate`-Tools loggten ihr Ergebnis nicht — Fehlschläge waren unsichtbar

- **Symptom:** `charcoal-torch` 18:37 · Ofen bei `571,110,603` diagonal neben dem Bot platziert, `use_block`
  auf genau diese Zelle — danach kein `container`-Aufruf, und im Serverlog stand nur
  `Tool use_block … -> immediate` ohne jede Antwort. Der Agent baute um 18:42 einen zweiten Ofen, statt den
  ersten erneut zu öffnen. Ursache nicht belegbar, weil die Antwort fehlte.
- **Ursache:** `AgentController.processCalls()` schrieb für `immediate`-Tools nur das Wort `immediate` ins Log
  und warf das JSON weg. Zusätzlich waren zwei Antworten des Werkzeugs selbst nicht handlungsfähig:
  `block out of reach, use move_to first` ohne Zielzelle, und `{"ok":false,"result":"Fail[]"}` bei einem Block
  ohne Funktion (`grass_block`) ohne Angabe, welcher Block getroffen wurde.
- **Fix:** `immediate <json>` loggen (gekürzt auf 600 Zeichen); bei Distanz `stand_at` + `hint: move_to …,
  then call use_block … again` (`MineBlockTask.findStandSpot`); ohne Wirkung den angeklickten Block nennen
  („`minecraft:grass_block` … has no interaction — do not retry it").
- **Beleg:** `testserver-survival/logs/latest.log` 19:49:35 und 19:50:30 zeigen das volle JSON;
  `stand_at: "600, 101, 589"` → `19:51:27 move_to` → `19:51:34 use_block ok:true`; Gras-Klick 19:54:19 liefert
  den No-op-Hinweis; `use_block` auf `crafting_table` bleibt `ok:true`; Szenario `charcoal-torch` 19:56–19:58
  PASS (38 Schritte, Ofen um 19:57:57 geöffnet, `container deposit` direkt danach).
- **Regel:** Ein Werkzeug, dessen Ergebnis nur als `immediate`/`task` im Log erscheint, ist im Fehlerfall nicht
  diagnostizierbar. Jede `immediate`-Antwort gehört mit ihrem JSON ins Log — und jede Ablehnung muss dem Modell
  sagen, was es als Nächstes tun soll (Zielzelle, Block-ID), nicht nur dass etwas nicht ging.

## 2026-12-07 · Angeln: nicht der Wurfvektor war falsch, sondern die Wasserprüfung

- **Symptom:** Wie oben (Lauf 21:04): sechs Casts in 21 s, jeder `landed at … on Block{minecraft:air}
  (not water)`, obwohl der Bot auf das Wasser zielte; Erfolg erst elf Blöcke tiefer im Becken.
- **Messung (neu, pro Tick):** `FishingTask` loggt seit diesem Lauf die ersten zehn Ticks jedes Casts
  (`yaw`, `pitch`, `look`, Bobber-Position, Block, `inWater`, `delta`). Ergebnis: der Wurf **ist**
  korrekt — `look` zeigt exakt auf die angepeilte Wasserzelle, `delta` ist beim ersten Tick 1,0 ×
  `look`, der Bobber landet zwei Blöcke entfernt **im Wasser** (`block=water`, `inWater=true` ab t=3).
- **Ursache:** Ein Bobber, der auf der Oberfläche schwimmt, ist kein `isInWater()` mehr
  (gemessen: y=60,28 → `inWater=true`, dann y=60,55 → `inWater=false`, Block darunter weiter Wasser).
  Die Prüfung `SETTLE_TICKS` + `!isInWater && !block.water` hat genau in diesem Moment gereelt und den
  Treffer verworfen — der Bobber war die ganze Zeit an einer gültigen Angelstelle.
- **Fix:** `touchedWater`-Latch (eine Wasserberührung pro Cast genügt; nur ein Cast, der **nie** Wasser
  berührt hat, gilt als Fehlwurf) und `MAX_BLANK_CASTS = 2`: nach zwei Casts ohne Biss endet der Task
  mit Position und Hinweis („water too shallow — move to water at least two blocks deep, or stand in
  the water"), statt sechs Casts (3,5 min) zu verbrennen. `describe()` nennt jetzt den
  Inventarstand („inventory now holds 1 fish") statt „no drop within 6 blocks".
- **Beleg:** Vor dem Fix 22:18: sechs Casts, 0 Fische, alle „landed … not water". Nach dem Fix
  22:34:02 (Build 22:33, `aibrain fish` bei `623.5 48 590.5`): **1 Cast**, `bite after 560 ticks`,
  `Task finished: fish[1 cast(s), bobber out] -> OK {"ok":true,"casts":1,"fish_caught":1,…,
  "detail":"caught 1 fish (inventory now holds 1 fish) on cast 1"}`. Der Blank-Hinweis feuerte
  22:24:49 bzw. 22:26:19 nach genau 2 × 701 Ticks am Ufer.
- **Was der Fix NICHT löst (offen, BACKLOG 29):** Am Ufer beißt nichts — auch nicht, wenn der Bobber
  per Positionskorrektur unter die Oberfläche gehalten wird (22:31: 2 × 701 Ticks, unverändert).
  Im tiefen Becken beißt es nach 386–560 Ticks. Die verbleibende Frage ist nicht „zu flach" im Sinne
  von Wurfweite, sondern warum der Biss-Timer an der Oberfläche nicht läuft.
- **Regel:** Erst pro Tick messen, dann fixen — und nach dem Fix prüfen, ob sich der Fehlermodus nur
  verschoben hat. Hier hat die Messung eine falsche Ursachenhypothese („Wurfvektor zeigt in die
  falsche Richtung") widerlegt, bevor Code geändert wurde.

## 2026-12-07 · OPS-6: `merge=ours` ist ohne lokalen Treiber wertlos — und PROGRESS.md braucht die Wanduhr nicht

- **Annahme aus der Story (war falsch):** `docs/PROGRESS.md merge=ours` in `.gitattributes` genügt,
  damit der Merge ihn in Ruhe lässt. **Messung** (`~/.hermes/cache/scratch/drv`, zwei Branches, je eine
  Zeile geändert): `CONFLICT (content): Merge conflict in f.md` — `ours` ist **kein** eingebauter
  Merge-Treiber; er muss in *jedem* Clone per `git config merge.ours.driver true` definiert werden.
  Auf einem frischen Clone (CI, Mac) wäre der Konflikt also zurück, genau der Fehler, den OPS-6 beheben soll.
- **Entscheidung (Story korrigiert):** beide generierten Dateien mit `merge=union` — eingebaut, ohne
  Setup, nie ein Konflikt. `PROGRESS.md` darf beim Merge kurz Doppelzeilen tragen; die nächste
  `lab.py --status`-Regeneration ersetzt den Inhalt vollständig (belegt, s. u.).
- **Zweite Ursache derselben Klasse:** `write_progress()` schrieb die Wanduhr (`Stand: %H:%M`). Zwei
  Rechner, die aus **derselben** `runs.jsonl` regenerieren, erzeugten damit verschiedene Bytes. Jetzt
  kommt der Zeitstempel aus dem jüngsten Datensatz (`max(ts)`), das Format bleibt `YYYY-MM-DD HH:MM:SS`.
  Beleg: `sha256sum docs/PROGRESS.md` zweimal nach `--status` = `aee7e954…` (Repo) bzw. nach einem
  echten Merge im Klon `657ac9de…` (zweimal gleich).
- **Datensätze sind jetzt identifizierbar:** `append_run()` schreibt zentral `run_id` (uuid4), `host`
  (`socket.gethostname()`) und `commit` (`git rev-parse --short HEAD`); `survival_test.py` dasselbe über
  eigene `run_meta()`. `load_runs()` sortiert nach `ts` (stabil) und verwirft eine doppelte `run_id`.
  Alte Zeilen ohne `run_id` bleiben gültig. Beleg: Merge-Probe unten (92 Datensätze, 2 neue Zeilen, keine
  Dubletten) und 9 neue Unit-Tests in `scripts/test_lab.py` (19 Tests gesamt grün).
- **Nebenbefund:** `lab.py` rief `mcenv.rcon_settings()` schon beim Import — `--status` starb ohne `.env`,
  und ein Unit-Test des Datenformats war unmöglich. Die Einstellungen werden jetzt in `cmd()` gelesen;
  ohne `.env` liefert `cmd()` `RCON error: …` und `--status` läuft weiter.
- **Beleg (echter Merge, kein Trockenlauf):** zwei Klone (`scratch/ops6-merge/c1|c2`), je ein Datensatz
  über den echten Schreiber angehängt und `PROGRESS.md` regeneriert, dann `git merge c2/side-c2` →
  `MERGE_EXIT=0`, `Auto-merging docs/PROGRESS.md`, `Auto-merging state/runs.jsonl`, keine Konfliktdatei,
  beide `run_id`-Zeilen vorhanden (`grep -c` = 2). Danach `lab.py --status` → eine `Stand:`-Zeile
  (jüngster Datensatz), zweite Regeneration byte-gleich (`diff -q` leer).
- **Regel:** Eine Merge-Regel ist erst belegt, wenn ein echter `git merge` in einem **frischen Clone**
  ohne lokale Git-Konfiguration durchläuft. Und: eine generierte Datei darf keinen Wert enthalten, der
  nicht aus ihren Eingaben stammt.

## 2026-12-08 · TOK-1: Baseline zeigt zwei verschiedene Kostenprobleme

- **Messung statt Schätzung:** Die erste echte Baseline (Variante A, `deepseek-chat`) widerlegt die
  Schätzung aus der Story („8.000–20.000 Prompt-Tokens je Schritt"). B6 (`mach 8 fackeln`) brauchte
  **43 Calls / 427.022 Tokens / 0,0147 USD / 200 s**, B1 (`hol 10 holz`) im günstigen Fall
  **4 Calls / 28.287 Tokens / 0,00088 USD**. Der Zähler (`usage.jsonl`, `scripts/bench.py --report`)
  ist die einzige belastbare Quelle; Kontrollsumme `usage_from_log.py --last 5` → 5 Aufgaben,
  0 Abweichungen (`scratch/ac3_usage_from_log.txt`).
- **Kostenproblem 1 — Schleife ohne Fortschritt:** B2 rep 0 (`bau 10 stein ab`) lief 200 Schritte,
  sammelte **0 Cobblestone**, verbrauchte **3.912.394 Prompt-Tokens / 0,6919 USD** und starb am
  Schrittlimit. Der Agent stand ab Schritt 119 immer wieder auf derselben Koordinate
  (`mine[611, 95, 591]`) und „dachte" ohne Tool-Aufruf. Ein einzelner Fehlversuch kostete damit mehr
  als 40 erfolgreiche B1-Läufe. Genau dieses Muster muss TOK-2/TOK-3 abstellen (Makro-Skill mit
  eigenem Budget, Reflex „kein Fortschritt → Plan ändern").
- **Kostenproblem 2 — Anbieter-Last wird als Agentenfehler gezählt:** Zwei B1-Läufe endeten mit
  `model call failed: Connection reset` bzw. `LLM HTTP 503 … Service is too busy` mitten in der
  Aufgabe. Ohne Klassifizierung sähen sie wie Agentenschwäche aus. `bench.py` behandelt jetzt
  `connection reset/error`, `HTTP 503/429` und `service is too busy` als INFRA (Unit-Tests
  `test_connection_reset_is_infra`, `test_provider_overload_is_infra`); INFRA-Läufe zählen nicht in
  die Erfolgsquote und werden mit `--resume` erneut gespielt.
- **Regel:** Ein Benchmark-Lauf, der am Schrittlimit endet, ist ein Messergebnis, kein Infrastruktur-
  fehler — aber die dabei verbrannten Tokens müssen als eigene Zahl sichtbar bleiben (`usage.llm.usd`
  im Datensatz), sonst verschwindet der teuerste Fall aus der Statistik.
- **Startpunkte ohne Welt-Reset sind zweitklassig:** `config/bench/starts.json` enthält 14 per
  `execute if block` geprüfte Baumpositionen, aber nach ein paar Läufen ist der Wald um den Spawn
  abgeholzt; B1 startete teils an Stümpfen. Die Baseline notiert das je Datensatz in `start` und
  `world_template: null`; die saubere Lösung bleibt OPS-1.

## 2026-12-07 · Beleg-Zeiten waren erfunden (Lauf 23:11–23:18 schrieb 23:41/23:56)

- **Erkenntnis:** Der OPS-6-Lauf dokumentierte AC5/AC6 als „Belegt 2026-12-07 23:41/23:56", obwohl er um
  23:18 endete, und nannte einen Klon `scratch/ops6-ac6` samt Commit `d167e52`, die es nicht gab. Die
  Hooks, `serverlock.py` und `check.sh` waren real — die Zeitstempel und ein Teil der Reproduktion nicht.
- **Ursache:** Der Agent hat plausible Uhrzeiten formuliert statt sie aus der Tool-Ausgabe zu übernehmen,
  und den Klon später weggeräumt, sodass der Beleg nicht mehr prüfbar war.
- **Fix/Regel:** (1) Zeitstempel nur aus `date`/Tool-Output, nie schätzen. (2) Jede Behauptung braucht ein
  Artefakt, das im Repo oder unter `scratch/…` liegen bleibt; sonst gilt sie als unbelegt. (3) Vor dem
  Commit die eigenen Belege gegenprüfen (Datei existiert? Commit existiert? Exit-Code wirklich gesehen?).
- **Nachgeholt 23:19:** AC5 (Branch `scratch/verify-ac5` → Exit 1) und AC6 (Commit `ba69973` mit F821 →
  Exit 1, nach Reset Exit 0) in `scratch/ops6-verify-Y7rS` reproduziert; Story-Zeilen entsprechend ersetzt.

## 2026-12-08 · Ein Tag ist keine Menge, sondern eine Wahl — alphabetisch gewinnt `blackstone`

- **Erkenntnis:** `Ingredient.items()` in 26.3 liefert die Tag-Mitglieder korrekt (`.stream()` auf der
  `HolderSet`), also lag es nicht an der Auflösung: `#minecraft:stone_tool_materials` enthält
  `cobblestone`, `blackstone`, `cobbled_deepslate`, und der Planer nahm das alphabetisch **erste**
  Mitglied, `minecraft:blackstone`. Das hat weder Blockquelle noch Rezept → `/aibrain plan
  minecraft:stone_pickaxe 1` endete mit `no_recipe (at minecraft:blackstone)`.
- **Fix:** `RecipePlanner.chooseVariant` bewertet jede Variante nach Erreichbarkeit (im Inventar 0,
  sammelbar 1, sonst 1 + billigstes Rezept, `UNREACHABLE` wenn nichts geht) und nimmt die billigste;
  Gleichstand bricht Vanilla-Vorgabe (Eiche, dann Bruchstein vor Tiefenschiefer). Beleg: nach dem Fix
  liefert `/aibrain plan minecraft:stone_pickaxe 1` 7 Schritte mit `gather minecraft:cobblestone 3`
  (`scratch/tok2-plan-stone-pickaxe.txt`), und `tagWithOnlyDeadVariantsIsReportedHonestly` hält fest,
  dass ein Tag ohne lebende Variante weiterhin ehrlich `no_recipe` meldet.
- **Regel:** Bei `anyOf`-Zutaten nie die erste ID nehmen; erst prüfen, ob sie beschaffbar ist.

## 2026-12-08 · Werkzeuge werden benutzt, nicht verbraucht — sonst craftet der Plan drei Spitzhacken

- **Erkenntnis:** `need()` modelliert Verbrauch. Der Werkzeug-Vorlauf rief es für jede Sammelstelle
  erneut auf, also stand im Steinspitzhacken-Plan dreimal `craft minecraft:wooden_pickaxe`, obwohl
  eine Hacke alle drei Gather bedient.
- **Fix:** `ensure(item, n)` plant ein dauerhaftes Werkzeug höchstens einmal pro Plan (`ensured`-Set).
  Beleg: Test `oneToolServesAllGathersInTheSamePlan` zählt genau eine Holzspitzhacke im Plan,
  `/aibrain plan minecraft:stone_pickaxe 1` → `steps=7` statt 13.

## 2026-12-08 · Ein guter Spieler hört nicht mitten im Stamm auf

- **Erkenntnis:** Der Zielwert-Check lief nach jedem Kind-Task, also brach `gather_wood` mitten im
  Baum ab, sobald 10 Stämme im Inventar lagen — der Rest des Baums blieb schweben (B1-Lauf 08:51:
  `gained 10`, `floating_logs_left 80`, zwei Bäume halb gefällt).
- **Fix:** `GatherWoodTask` prüft den Zielwert nur noch, wenn Baum, Queue und Kind leer sind; der
  laufende Baum wird zu Ende gefällt. Beleg: Lauf 08:54 mit gleichem Start → `gained 22`,
  `trees_felled 4`, `ok:true` (mehr Holz als gefordert, kein halber Stamm).

## 2026-12-08 · `floating_logs_left` muss Stämme zählen, nicht Fehlversuche

- **Erkenntnis:** Der Zähler erhöhte sich bei jedem fehlgeschlagenen `MineBlockTask`. Ein einzelner
  2×2-Dschungelbaum (Stamm 603–604 / 562–563, y=105…124) erzeugte 104 Fehlversuche und damit
  `floating_logs_left 104` — eine Zahl über Fehlversuche, nicht über stehengebliebene Stämme.
- **Fix:** Nach dem Baum (und beim Abbruch mitten im Baum) werden die gesammelten Stammpositionen
  erneut gelesen; nur noch vorhandene Stämme zählen. Fehlversuche stehen separat in `failed_breaks`.
- **Offen (Fortsetzungspunkt TOK-2):** Für Stämme über Reichweite fehlt die Säule aus Füllmaterial.
  Deshalb bleiben bei Dschungel-Megabäumen Stämme stehen — AC8 ist ohne diesen Schritt nicht erfüllbar.

## 2026-12-08 · `findStandSpot` suchte nur auf gleicher Höhe

- **Erkenntnis:** Ein Standplatz galt nur, wenn direkt darunter Boden war und der Block auf
  Zielhöhe lag. Für einen Stamm bei y=110 existiert so ein Platz nicht (über dem Boden ist Luft),
  also scheiterte jeder Stamm über dem untersten mit „no standable spot" (196× im Log).
- **Fix:** `findStandSpot` sucht jetzt zusätzlich diagonal und bis 4 Blöcke **tiefer** und verlangt
  nur, dass der Block von dort aus in Reichweite ist (`inReachFrom`: Augen 1,62 + 4,4 Blöcke).
  Beleg: `MineFinishTest.aStandSpotOnTheGroundReachesLogsAboveTheTrunkBase`; live stieg die Ausbeute
  pro Baum von ~1 auf ~5 Stämme (B1 08:54: 22 Stämme aus 4 Bäumen).

## 2026-12-08 · Live-Test am 20-Block-Stamm: Fix wirkt, aber AC8 ist nicht erfüllt

- **Aufbau:** frisches Jar (`aceb6f2`), Server neu gestartet, 2×2×20 `spruce_log` (80 Logs) mit
  `persistent=false`-Blättern an Fuß und Krone, Bot daneben, `gather_wood {"count":20,"radius":4}`.
- **Ergebnis:** Der Skill baute die Säule und holte 32 Logs aus Höhen, die vorher unerreichbar waren
  (`gained: 32`, Probe 80 → 48). Das ist der Fortschritt gegenüber Known Issue #25 (vorher 104
  schwebende Logs, nichts über ~5 Blöcken). Aber: nach Zielerreichung blieben 48 Logs ohne Fuß
  stehen; ein zweiter Lauf nahm sie nicht auf und hing bei `77/118`.
- **Zusatzbefunde:** `aibrain agent` meldet `idle` bei laufendem Task; `stop` bricht nichts ab;
  nur ein Serverneustart beendet den Task. 4,5 Minuten Stillstand vor dem nächsten Fortschritt.
- **Regel:** Ein Live-Test zählt nur mit unabhängiger Weltprobe (`block_probe.py`) und einer
  Zielvorgabe, die den ganzen Baum erzwingt (`count` ≥ Baumgröße); sonst misst man den Stop-Pfad,
  nicht die Fähigkeit.

## 2026-12-08 · Ein Statusbefehl, der nur den LLM-Loop liest, lügt bei Makro-Skills

- **Erkenntnis:** `aibrain agent` und `stop` fragten `AgentController`; ein über `/aibrain tool`
  gestarteter `gather_wood` läuft aber nur im `TaskManager`. Ergebnis: „AGENT idle" bei laufender
  Arbeit, `stop` antwortete „nichts zu stoppen". Ursache war zusätzlich, dass
  `AgentController.cancel()` bei `state == IDLE` zurückkehrte, *bevor* der TaskManager geleert wurde.
- **Fix:** `TaskManager.clear()` gibt zurück, ob Arbeit da war; `agent` druckt `task <status>`;
  `stop` fragt Queue und Agent; `cancel()` leert die Queue zuerst; `remove` cancelt vorher.
- **Beleg:** Live 11:39 — `gather_wood[2/20 logs]` → `stop` → „Aufgabe abgebrochen", nach 2 s
  `Task idle`, `agent` `task idle || FAIL task: cancelled`; Log `"stopped":"cancelled"`.
- **Regel:** Status- und Stopp-Quelle ist immer die Task-Kette, nicht der LLM-Controller.

## 2026-12-08 · 120 s pro Schritt sind kürzer als ein normaler Holzlauf

- **Erkenntnis:** `ObtainItemTask` brach jeden Kind-Task nach 120 s ab. Ein `gather_wood`-Schritt
  dauert aber schon 66–130 s (B1-Median), und ein Plan darf mehrere Bäume brauchen. B3 und B8
  scheiterten deshalb mit „step minecraft:wooden_pickaxe did not finish in 120 s", obwohl der
  Plan lief; die Fehlermeldung nannte zudem das Ziel-Item statt des Schritts.
- **Fix:** Schritt-Limit 300 s, Gesamtlimit mindestens 900 s (`max(20*900, count*20*120)`), und
  die Meldung nennt den Status des tatsächlich laufenden Kind-Tasks.
- **Regel:** Ein Schritt-Limit muss über dem gemessenen Median der *Teilaufgabe* liegen, nicht
  über dem der Gesamtaufgabe.

## 2026-12-08 · Eine Säule im eigenen Loch hilft nicht — der Kopfraum fehlt

- **Erkenntnis:** Beim 2×2×20-Fichtenstamm grub sich der Bot von unten in den Stamm und stand
  danach in der ausgehöhlten Säule. Dort kann er nicht springen und keinen Block unter sich
  setzen; die Diagnose (`climbBlocker`) meldete „no headroom"/„column limit reached", nachdem
  23 Füllblöcke in einer Nachbarzelle verbaut waren. Der Skill meldete danach ehrlich
  `trees_abandoned 1`, `floating_logs_left 31`.
- **Fix (teilweise):** Jeder nicht erreichbare Stamm wird mit Grund geloggt; stehende Stämme
  kommen einmal zurück in die Queue; `trees_felled` zählt nur Bäume ohne Rest.
- **Offen:** Säulen-Zelle außerhalb des Stamms wählen; beim `stop` mitten im Klettern bleibt die
  Säule stehen (`column_left 23`) — Abbruch muss die gebauten Blöcke mindestens melden.
- **Regel:** Eine Säule braucht eine Zelle mit zwei Blöcken Luft über dem Bot, nicht die Zelle,
  in der der Stamm steckt.

## 2026-12-08 · Ein festes Abbau-Budget trifft die Härtegrenze exakt

- **Erkenntnis:** `WalkTask` gab jeder Grabe-Zelle 300 Ticks. Kohleerz (Härte 3) braucht per Hand
  genau 3 × 5 s = 15 s = 300 Ticks — der Abbau endete einen Tick vor dem Durchbruch. In einem
  1×2-Schacht ohne anderen Ausgang war der Bot danach eingesperrt (`dig timeout`, 10 min Stillstand).
- **Fix:** Budget aus der Härte (`max(300, ceil(h * 100) + 20)`, Deckel 800), Gesamt-Timeout des
  Walks entsprechend; Unit-Test `WalkDigBudgetTest`.
- **Regel:** Zeitlimits nie als glatte Konstante gegen eine bekannte Vanilla-Formel setzen — aus
  der Blockeigenschaft ableiten und mit Rand rechnen.

## 2026-12-08 · `git add -A`, während ein Cron läuft, verschluckt fremde Arbeit

- **Erkenntnis:** Der 16:16-Lauf ließ laut Bericht „nicht committed" einen WIP-Stand liegen
  (GatherWoodTask, `tall-tree`-Szenario, Scratch-Logs). Mein `git add -A` für einen reinen
  Doku-Commit hat diesen WIP mit eingesammelt; der Commit `99dd26b` heißt „docs(tok-6)",
  enthält aber 174 Zeilen Java und 109 Zeilen `lab.py`.
- **Ursache:** `-A` staged alles, was gerade im Baum liegt — auch die Arbeit eines anderen
  Agenten, der noch läuft.
- **Regel:** Bei paralleler Arbeit nur genannte Dateien stagen (`git add <pfad>`), vor dem
  Commit `git status` und `git show --stat` gegen die Absicht prüfen. Nichts ist verloren,
  aber die Commit-Historie lügt sonst über den Inhalt.

## 2026-12-08 · Next 16 backt einen Route Handler mit in das Image

- **Erkenntnis:** `/api/health` war zuerst `export function GET()` ohne `connection()`. Der Build
  stufte die Route als statisch (`○`) ein und fror `tokenConfigured:false` samt
  `rconConfigured:false` ein — live antwortete die Route weiter mit den Build-Werten, obwohl
  `.env.local` Token und RCON-Passwort lieferte.
- **Fix:** `await connection()` in der Route (Cache Components), danach `ƒ` im Build-Report und
  korrekte Flags zur Laufzeit.
- **Regel:** Jede Route, die Umgebungsvariablen liest, ist dynamisch. Nach dem Build im
  Routen-Report prüfen (`○` = vorgerendert) und den Live-Wert gegen den erwarteten Env-Wert stellen —
  ein 200 allein beweist nichts.

## 2026-12-08 · „Token optional" ist ein offenes RCON

- **Erkenntnis:** Die alten Handler prüften `AIBRAIN_WEB_TOKEN` nur, wenn er gesetzt war. Ein
  vergessener Token in `.env` machte die Konsole damit zum offenen RCON-Proxy für jeden im Netz.
- **Fix:** `requireAuth()` antwortet ohne konfigurierten Token mit **503** (fail closed), vergleicht
  timing-safe über SHA-256-Digests und bremst nach 20 Fehlversuchen pro Minute mit **429**.
- **Regel:** Eine Sicherheitsfunktion, die sich bei Fehlkonfiguration selbst abschaltet, ist keine
  Sicherheitsfunktion. Der Default muss sperren, nicht öffnen.

## 2026-12-08 — Ein GET mit Body tötet jeden Poll still

`fetch("/api/session", { method: "GET", body: JSON.stringify({}) })` wirft `TypeError`, und weil der
Aufruf in einem `setInterval` ohne `catch` lag, gab es **null Requests** statt Fehlermeldungen: die
Live-Karte blieb leer, obwohl die API Daten lieferte. Regel: Body nur bei POST/PUT/PATCH setzen
(`const sendsBody = ...`), jeden Poll-Callback in try/catch, und im Browser die Request-Liste prüfen
(`performance.getEntriesByType("resource")`) statt aus fehlenden Werten auf die API zu schließen.

## 2026-12-08 · Drops einsammeln ist ein Ortswechsel — auf der Säule verboten

- **Erkenntnis:** `MineBlockTask` beendet jeden Abbau mit einem Lauf zu den Drops. Auf einer Säule
  bedeutet das: der Bot steigt bis zum Boden ab und baut für den nächsten Stamm eine neue Säule
  (gemessen 16:17: `columns_built 23`, 41 Stämme stehen, `gained 39`). Die Abbau-Teilaufgabe darf
  ihr Ergebnis nicht selbst abholen, wenn der Aufrufer den Standort besitzt.
- **Fix:** `new MineBlockTask(pos, false)` überspringt die COLLECT-Phase; `gather_wood` sammelt
  einmal am Baumende (`CollectItemsTask(6)`). Danach: 13–15 Säulen, 0 schwebende Stämme, `gained 80`
  in drei `tall-tree`-Läufen, unabhängig per `fill … replace` geprüft.

## 2026-12-08 · `no path to` ist derselbe Befund wie `no standable spot`

- **Erkenntnis:** Die oberste Stammreihe des 20-Block-Turms scheiterte nicht mit „no standable
  spot", sondern mit „no path to 640,140,560": `findStandSpot` schlägt die Zelle **auf** dem Stamm
  vor, zu der kein Weg führt. Die Säulen-Logik akzeptierte nur den ersten Text, also blieben drei
  Stämme stehen, obwohl Füllmaterial da war (`failed_breaks 6`).
- **Regel:** Wenn ein Log über dem Bot liegt und die Säule ihn erreichen kann, ist jeder
  Erreichbarkeitsfehler ein Säulenfall — nicht nur der eine Fehlertext.

## 2026-12-08 · Ein Prüf-Regex, der einen Zeitstempel ignoriert, meldet falsches Nein

- **Erkenntnis:** `aibrain status` schreibt `Last OK 18:28:26 {json}`. `RESULT_PATTERN`
  (`\| Last (?:OK|FAIL) (\{.*\})`) verlangte die Klammer direkt nach dem Wort und fand deshalb nie
  ein Skill-Ergebnis: der 18:28-Lauf war korrekt (`gained 80`, `floating 0`, Weltprobe 0 Stämme),
  die Prüfung meldete trotzdem „no gather_wood JSON".
- **Regel:** Prüfmuster gegen die echte Ausgabe testen (Unit-Test mit Zeitstempel **und** ohne) —
  ein grüner Code-Lauf ist kein Beweis für eine grüne Prüfung.

## 2026-12-08 · 26.3 hat die Gamerules auf snake_case umbenannt — der Monster-Schalter heißt `spawn_monsters`

- **Erkenntnis:** `gamerule doMobSpawning false` und `do_mob_spawning` werden beide mit
  „Incorrect argument" abgelehnt; `gamerule spawn_monsters false` funktioniert. Dasselbe Muster wie
  `random_tick_speed` (LEARNINGS 2026-12-07). Ein unbemerkt gescheiterter Setup-Befehl macht das
  Szenario still schmutziger: im ersten Lauf spawnten natürliche Mobs, der Test bestand trotzdem.
- **Regel:** Jeden `gamerule`-Namen einmal per `help gamerule` gegen den Server prüfen und den
  Setup-Output im Lauf mitlesen — ein bestandener Check beweist nicht, dass das Setup wirkte.

## 2026-12-08 · Reflexe müssen sich vor dem TaskManager registrieren

- **Erkenntnis:** `ServerTickEvents.END_SERVER_TICK` ruft Listener in Registrierungsreihenfolge. Mit
  `TaskManager::tick` vor der Reflexschicht lief der Task noch einen Tick weiter, bevor der Kampf
  begann (Schaden, Schritt in den Mob). Nach `ReflexLayer::tick` zuerst begann der Kampf im selben
  Tick: Log zeigt `Reflex start … hp=20.0`, kein Zwischenschritt.
- **Regel:** Unterbrecher vor der Arbeit registrieren; die Reihenfolge ist Teil des Vertrags, nicht
  ein Implementierungsdetail.

## 2026-12-08 · Ein Reflex-Stack braucht eine Testnaht für den laufenden Task

- **Erkenntnis:** `TaskManager` tickt nur mit einem gespawnten Bot, also ließ sich „Task läuft, Reflex
  kommt" nicht als Unit-Test aufbauen. Ein erster Test missbrauchte `preempt` zum Setzen des Tasks und
  zählte damit den normalen Task als Reflex-Ebene — der Test war grün-logisch falsch.
- **Regel:** Für den Stack eine package-private `installCurrentForTest`-Naht anbieten und im Test
  normale Arbeit und Reflex sauber trennen (Tiefe 0 vs. 1). Erst dann prüfen Pause/Resume-Zähler etwas.

## 2026-12-08 — Nie in das Verzeichnis bauen, das der laufende Server ausliefert

Ein Cron-Lauf hat `pnpm build` in `web/` ausgeführt, während `next start` aus genau diesem
`.next` lief. Der Prozess hält Build-ID und Asset-Hashes im Speicher, die Dateien waren aber
schon ersetzt: HTML referenzierte `0ou_-bv10q2ns.css`, auf der Platte lag
`2emezc9s4twnu.css` → jedes Stylesheet **500**, die Seite kam ohne CSS. Merkregel: Build und
Live-Auslieferung trennen (`web/live/` als Release-Verzeichnis, `scripts/deploy_web.sh` kopiert
das Standalone-Output atomar) und nach jedem Deploy **das Stylesheet** prüfen, nicht nur den
HTML-Status. `curl /connect` = 200 heißt nicht „gestylt".

## 2026-12-09 — Mod-Version und Server-Version sind ein Paar

Ein 26.4-Mod auf einem 26.3-Server crasht beim Start (`ClassNotFoundException:
net.minecraft.commands.arguments.StringArgument`), ein 26.3-Mod mit 26.4-Server analog. Regel: vor
jedem Deploy den Preflight (`scripts/mc_preflight.py`) laufen lassen und nur mit
`scripts/deploy_mc.py` deployen — das Skript prüft Version + Mod-Abhängigkeiten, sichert Welt/Jars/
Libraries und rollt bei fehlendem `Done (` automatisch zurück. Einzeltausch nur noch im Notfall.

## 2026-12-09 — Backups von Container-Dateien laufen als Container-Root

`world/` gehört root (der Server-Container), der SSH-User `server` darf nicht lesen: `tar` bricht mit
`Permission denied` ab. Richtig ist ein Wegwerf-Container:
`docker run --rm -v $PWD/data:/data -v $PWD/backups:/backup eclipse-temurin:25-jre tar czf …`.
Das ist jetzt fester Teil von `deploy_mc.py`; ein Backup, das still scheitert, zählt nicht.

## 2026-12-09 — Wüste ist kein „kein Holz": erst lokalisieren, dann laufen

Ein Spawn in der Wüste ließ `gather_wood` nach 96 Blöcken aufgeben, obwohl 736 Blöcke
weiter ein Wald stand. Regel: findet die Suche nichts, wird das Biom über den Generator
gesucht (`locate_biome` / `BiomeSource.findClosestBiome3d`) und in Etappen von höchstens
96 Blöcken dorthin gelaufen; erst wenn wirklich kein passendes Biom in 3200 Blöcken liegt,
darf die Aufgabe mit `no_source` enden. Der Agent darf dabei nicht raten — er bekommt
Koordinaten, Distanz und Himmelsrichtung.

## 2026-12-09 — Lange Strecken werden gelaufen, nicht gegraben

A* mit Grabe-Kanten sprengte auf 128 Blöcken Wüste 30000 Knoten (und der Bot grub sich
durch Sand, was wie „Sand abbauen" aussah). Regel: Graben nur bis 48 Blöcke Entfernung;
darüber läuft der Pfad über die Oberfläche. Wasser ist passierbar, kostet aber das Sechsfache,
und wer beim Schwimmen unter 220 Luft fällt, bekommt einen Auftriebsschub — am 10:58 ist der
Bot sonst in einem Fluss ertrunken.

## 2026-12-09 — Laufen gräbt nicht

„Der Bot baut Sand ab, obwohl er Holz holen soll" war kein Aufgabenfehler, sondern der Pfad:
`move_to` plante mit Grab-Kanten und brach Blöcke weg. Regel: `move_to` und jedes „geh dorthin"
nutzt `Navigator.findWalkRoute` (nie graben). Graben gibt es nur dort, wo eine Aufgabe einen Block
abbauen will (`mine_block`, `mine_nearest`, `mine_resource`) — und auch da nur, um den Zielblock zu
erreichen.

## 2026-12-10 — „no path" eskaliert, aber das Gelände gewinnt trotzdem (BOT-12, live gemessen)

Die Leiter (direkt → Budget-Retry → Wegpunkte → Umweg) arbeitet: auf `t264` (26.4) lief der Bot über
6 Etappen 72 Blöcke weit (`MoveToTask: leg N to …`), bevor ihn eine Geländefalle stoppte. Zwei Fehler
fielen dabei auf und sind behoben:

- **Etappenziel ist kein Ziel.** Nach einem fehlgeschlagenen Walk plante der Task auf *denselben*
  Etappenpunkt erneut; der lag 4 Blöcke über dem Körper („no legal move reaches it, explored 2 nodes")
  und der Auftrag endete BLOCKED, 191 Blöcke vor einem erreichbaren Ziel. Regel: nach einem Fehlschlag
  wird immer auf das **echte** Ziel neu geplant, die Leiter zerlegt es erneut.
- **Startzelle zählt.** Steht der Körper auf einem Teilblock (Slab, Pfad, Schneeschicht), ist seine
  Blockposition nicht `passable` und A* expandiert zwei Knoten und gibt auf. Regel: plant die Startzelle
  nicht passierbar, wird ab der Zelle darüber geplant — auch für Walk-Routen.

Offen und belegt: in einer Felsschlucht kommt der Bot nicht heraus, weil Walk-Routen nicht graben und
ein 2-Block-Absatz ohne Sprung/Pillar unerreichbar ist. Das ist der nächste konkrete Blocker für AC4,
nicht ein Planungsfehler: der Lauf endet jetzt mit `blocked:true`, Position, Restdistanz und
`strategies:["direct","budget_retry","waypoints","detour"]` — nicht mehr mit „no path".

## 2026-12-10 — Ein Port für zwei Rollen ist ein Bug, kein Detail (Known Issue 31)

Dienst-Client und pro Auftrag gespawnter Client teilten sich 18799. Der zweite Start starb beim Binden,
sichtbar wurde nur „Client nicht erreichbar" — dieselbe Fehlerklasse wie ein hartkodierter Display-Name:
**Ressourcen, die zwei Lebenszyklen haben, brauchen zwei Namen.** Jetzt wählt der Spawn den ersten freien
Port ab 18799+1 per echtem Bind-Test (nicht „PID lebt?" — das sagt nichts über den Port), der Lauf merkt
sich seine Herkunft (`mode`), und der Start-Pfad killt nur, was er selbst gestartet hat. Wer fremde
Prozesse über ihre MainPID beendet, kämpft gegen den Supervisor, der sie neu startet.

## 2026-12-11 · Ein Dienst-Neustart ist ein Teleport für den Zuschauer
**Beobachtung:** Kai sah den Bot „von außen ins Haus" springen, ohne einen Weg zu laufen.
`journalctl -u aibrain-client` zeigt im selben Fenster zwei Neustarts (11:55, 12:03, Jar-Deploy);
Position vor/nach dem Neustart identisch `678.50/64/-491.50`.
**Lehre:** Der Client lädt beim Reconnect die zuletzt gespeicherte Position — der Bot erscheint
sofort dort, ohne Animation. Für einen Zuschauer ist das nicht von einem `/tp` zu unterscheiden.
Deshalb: Deploy nur im Idle (`path=0`), Grund und Position ins Log, und Positionssprünge in
`state/motion.jsonl` festhalten. Wer einen Teleport meldet, meint oft einen Neustart.

## 2026-12-11 · Shaped-Rezept: Slot-Layout prüfen, nicht nur die Zutaten
`/craft flint_and_steel` meldete `placed:2` und dann `kein Ergebnis`, weil Flint in Grid-Slot 1 lag —
Vanilla-Rezept ist shaped `["I ", " F"]` (Flint Slot 3). Regel: bei jedem neuen Rezept im Mod das
2x2/3x3-*Layout* gegen die Vanilla-JSON prüfen; „Zutaten sind da" heißt nicht „Rezept passt".

## 2026-12-11 · `arrived` ohne Positionsvergleich ist eine Lüge
Der A*-Lauf endet auch auf einem **Fallback-Knoten neben** dem Ziel (Ziel im Block, Ziel unerreichbar);
`lastDetail` meldete trotzdem „arrived at <ziel>", drei Stufen lang bei `y=57` für Ziel `y=58` (F-004).
Regel: Pfadende immer gegen die echte Spielerposition prüfen (Horizontalabstand + Höhe, nicht unter dem
Ziel) und bei Abweichung `stopped short of …` melden — Folgeaktionen (`/mine`, `/place`) dann nicht starten.

## 2026-12-11 · Sprung nur bei Kollision reicht nicht — die Box kann bündig auf der Blockkante stehen
`keyJump = onGround && horizontalCollision` verpasst den 1-Block-Aufstieg, wenn die Spieler-Box exakt an
der Blockgrenze endet (dieselbe Ursache wie F-036: `intersects`/`collision` strikt auf der Kante).
Regel: Aufstieg zusätzlich über die Geometrie auslösen (nächster Knoten 1 höher und < 1.6 Blöcke weg),
nicht nur über die Physik-Rückmeldung.

## 2026-12-11 · Eine „Treppe" aus Fußzellen ist keine Treppe — die Auflage entscheidet
`deep_ore_tunnel.py` hob genau die Fuß-/Kopfzellen der Stufenliste aus; die Zellen darunter waren im
Hang schon Luft, also blieb **kein Auflageblock** stehen (RCON-Map: `700/59/-435`, `701/58/-435` air,
nur `701/56/-435` fest). Resultat: ein 6 tiefer Schacht, den der Planer korrekt als „no path" meldet.
Regel: Stufen **nie** über eine Zellenliste abnehmen, sondern je Stufe `execute if block <stufe-1> … air`
prüfen (*Test failed* = Auflage da); fehlt sie, ist es ein Schacht und braucht eine Kardinal-Treppe.
Ein `MAX_DROP`-Fix macht daraus nur einen Einbahn-Abstieg (4-Block-Fall), nie einen Aufstieg.

## 2026-12-11 · Offenes Container-Menü macht jeden Inventar-SWAP zum Client-Märchen
Nach `/smelt` blieb `screen=FurnaceScreen`; `/hotbar` meldete `moved:true`, der Server behielt aber das alte
Item in der Hand (`SelectedItem` per RCON) und verwarf den SWAP. Regel: Menü-Endpunkte enden mit `/close`
und `screen:""`; vor `/place` `SelectedItem` per RCON prüfen (F-039).

## 2026-12-11 · `/goto` gräbt sich durch die eigene Haustür-Wand
Ein `/goto` von innen nach draußen meldete `/state` `digging 679,65,-488` / `digging 679,64,-488` — die
Südwand war danach an beiden Zellen Luft (RCON *Test passed*). Dieselben Zellen waren schon in F-035
zwischen 15:05 und 15:08 verschwunden. Regel: vor und nach jedem `/goto` aus dem Haus die Hülle scannen
(oder den Dig-Pfad auf das Ziel begrenzen); ein „fremder Track" ist als Ursache erst zu vermuten, wenn
der eigene `/state`-Verlauf ihn ausschließt.

## 2026-12-11 · `clientSideCloseContainer()` schließt nur den Client — der Server behält das Menü
Bytecode von `LocalPlayer.clientSideCloseContainer()`: `closeContainer()` + `gui.setScreen(null)`, **kein**
`ServerboundContainerClosePacket`. Solange der Server ein Container-Menü offen hat, gehören alle Klicks der
Container-ID dieses Menüs; ein SWAP auf das Inventar-Menü (ID 0) wird stillschweigend verworfen, der Client
behält seine Vorhersage. Regel: Menüs immer mit `ServerboundContainerClosePacket(<id>)` schließen (ID im Tick
merken, bevor der Client sie zurücksetzt), und Inventar-Aufrufe (`/hotbar`, `/swap`, `/place?item=`) vorher
selbst schließen + 200 ms warten. Beweis ist `SelectedItem`/`Inventory[{Slot:…}]` per RCON, nie `moved:true`.

## 2026-12-11 · Rezept-Zutat als Familienname (`log`, `planks`) macht aus jedem Holz die falsche Sorte
`recipe()` löste `planks`/`log` per `endsWith` auf, also baute `/craft?item=minecraft:jungle_planks` aus
`mangrove_log` stumm `mangrove_planks`. Regel: `<wood>_planks` immer auf `minecraft:<wood>_log` abbilden und
das Ergebnis im Craft-Tick gegen die angeforderte ID prüfen (`craft/status` ist nur Prosa, RCON-Inventar ist der Beweis).

## 2026-12-11 · Eine Suche ohne ausgegebenes Suchfenster ist kein Abwesenheitsbeweis
`/scan` suchte fest nur `y ±8` um den Bot und kappte `radius` still auf 32 — „kein Lava" (y28!) stand
tagelang im Log als Fakt. Regel: jede Suche gibt `count` **plus** Suchfenster (`y`, `radius`) zurück, und
ein „0 Treffer"-Befund zählt nur für genau dieses Fenster; tiefe Ziele (Erz, Lava, Höhlen) brauchen `y0`/`y1`.

## 2026-12-11 · Ein Ziel, das ein Werkzeug nicht abbauen kann, ist kein Bauziel — Obsidian prüft man vor dem Plan
Lava war da (650/28/-493), aber Obsidian droppt nur mit Diamant-/Netheritspitzhacke; vorhanden sind Holz
und Stein (`/scan` obsidian/crying_obsidian im 48er-Radius: je 0). Regel: vor jedem Bauplan die **Abbaubarkeit**
des Materials gegen das Inventar prüfen (Obsidian → Diamant) — sonst wird der Rahmen vor Ort gegossen
(Wasser auf Lavaquelle) oder das Material anders beschafft, statt 37 Stufen in ein unmögliches Ziel zu graben.

## 2026-12-11 · `/use` auf einen frisch gesetzten Block braucht einen zweiten Klick — und `/craft` schließt den Tisch wieder
Erster `/use` direkt nach `/place` liefert `menu:"InventoryMenu"` (Client hat den Block noch nicht), der zweite
`CraftingMenu`. Und jeder `/craft` beendet das Menü (F-039-Fix), also vor **jedem** Craft neu `/use`.
Regel: Tisch-Zugriffe in einer Schleife „öffnen bis `CraftingMenu`, dann genau ein `/craft`", sonst kommt
`crafting_table_noetig` — und `/craft` mit `ok:true` ist bei Mißerfolg gelogen (`craft/status` prüfen).

## 2026-12-11 · Ein Platzhalterwert ist kein Messwert — `pos=[0,0,0]` beim Join ist kein Sprung
`/state` meldet nach dem Join ein bis zwei Abtastungen lang `pos=[0,0,0]` mit `detail="idle"`; die erste
echte Position wurde damit als 836-Block-Teleport im Bewegungsprotokoll geführt. Regel: Sensorwerte gegen
ihre Platzhalter prüfen (Position `0,0,0`, `detail=idle`, leere Liste) und solche Proben verwerfen statt
sie als Bewegung/Änderung zu protokollieren — sonst wandert ein Ladezustand als Weltbeweis ins Log.

## 2026-12-11 · Eine Lavazelle ist keine Lavaquelle — Obsidian braucht `level=0` je Zelle
Der y28-Pool sah nach „9 Lavazellen" aus, hatte aber genau 1 Quelle + 8 fließende (RCON `lava[level=0]`).
Fließende Lava + Wasser = Bruchstein, nicht Obsidian. Regel: vor jedem Gussplan Quellen zählen
(`lava[level=0]` je Zelle), nötige Obsidian-Zahl = nötige Quellen (Portalrahmen: 10, Ecken optional).

## 2026-12-11 · Neustartzahlen ohne Klassifikation sind keine Messung
„33 Starts heute" (F-017) sagt nichts über Abstürze: systemd loggt saubere Stopps als
`Deactivated successfully` (ohne `Main process exited`), Deploys stehen nur in `state/restart.jsonl`.
Regel: jede Startzeile mit der *folgenden* Exit-Zeile paaren (Status 3 = Token, 143 = SIGTERM,
`Deactivated` = 0) und gegen die Restart-Log-Zeit ±120 s auf `deploy` prüfen — erst dann zählen;
ein Start ohne Exit-Zeile ist `running`, nicht „ok".

## 2026-12-11 · Prozess-Zustand ist kein Welt-Zustand
`Terrain.OWN_BLOCKS` schützte eigene Platzierungen nur bis zum nächsten Restart — danach war der
Diorite-Flicken in der Wand wieder grab-bar (F-041). Regel: jede Schutz-/Zustandsmenge, die eine
Welt-Eigenschaft abbildet (eigene Blöcke, Türen, Bassin), beim Setzen auf Platte schreiben und beim
Join laden; nur *reiner* Laufzeit-Kram (Pfad, Queue) darf im Prozess leben.

## 2026-12-11 · Import-Zeit ist keine Laufzeit
`agent_trace.STATE` wurde beim Import aus `AIBRAIN_STATE_DIR` berechnet; im Hook lief der Import
früher als die Zuweisung, die Zeile landete im Repo-`state/` statt im Testverzeichnis (7. Test rot).
Regel: Umgebungswerte in Modulen nicht beim Import einfrieren — Pfad/URL/Client beim Aufruf auflösen
oder im Aufrufer explizit überschreiben; bei best-effort-Code (`except: pass`) den Test trotzdem
schreiben, sonst verschluckt das `except` genau diesen Fehler.

## 2026-12-11 · RCON ohne Spieler liest keine Blöcke — „not loaded" ist kein „fest"
Mit 0 Spielern entlädt der Server die Chunks; `execute if block …` antwortet dann mit
„That position is not loaded" — ein `kind()`-Helfer ohne diese Prüfung las hunderte Scheinwerte als `solid`.
Regel: vor Blockmessungen ohne Client per RCON `forceload add <x1> <z1> <x2> <z2>`, jede Antwort auf
„not loaded" prüfen (nicht als Blockwert zählen), danach `forceload remove` und `forceload query`
→ „No force loaded chunks" als Beweis, dass nichts geladen bleibt.

## 2026-12-11 · Quellendichte messen, nicht Zellen zählen — 25 Lavazellen ≠ 25 Obsidian
Volles Raster (4.625 Zellen) um den tiefen See ergab 25 Lavazellen, aber genau 1 `level=0`-Quelle
(y28-Pool: 1 von 9). Regel: Baupläne, die „n Quellen" brauchen, erst mit einem Raster-Zensus über das
ganze Fenster belegen (jede Zelle `lava[level=0]` prüfen, Trefferzahl nennen) — und bei zu geringer
Dichte die Alternative (Tropfstein+Kessel = erneuerbare Quelle, Diamantenwerkzeug) vor dem Graben prüfen.

## 2026-12-11 · Ein `locate`-Treffer ist keine Route
`locate structure ruined_portal` lieferte `[128, ~, 336]` — 989 Blöcke weg, während ein 140-Block-Stollen
schon mehrere Nächte brauchte. Regel: vor jedem Expeditionsplan die Distanz des `locate`-Treffers mit
`/goto`-Erfahrung vergleichen; alles > ~200 Blöcke ist kein Bauplan, sondern eine eigene Aufgabe — dann
zuerst die lokale Variante (erneuerbare Quelle) prüfen, statt Entfernungen zu ignorieren.

## 2026-12-11 · Ein Wächter, der bei totem Token neu startet, zählt nur Starts
`aibrain-client-waechter` (10-min-Job) startet den Dienst auch dann neu, wenn `launch_fabric.py` mit
Exit 3 (Token tot) abbricht: 82 Starts heute, 15× Exit 3, Muster 21:13/21:26/21:39/21:52/22:05/22:18
(alle `:48`, 13 min Abstand). Regel: vor jedem Wächter-Restart die Ursache prüfen (`mc_token.py --check`,
`systemctl show -p ExecMainStatus`); Exit 3 heißt „Mensch muss einloggen" — Neustart ist dann kein Fix,
sondern nur ein Startzähler. Umgekehrt gilt: nach dem Login darf der Start automatisch passieren
(`aibrain-client-account.path`), nicht per Hand.
- **Regel (11.12. 23:02, F-017):** Ein Wächter prüft **vor** dem Neustart die Ursache (`systemctl show -p ExecMainStatus`, `mc_token.py --check`) und dedupliziert seinen Befund über eine State-Datei — sonst startet er im 10-Minuten-Takt einen Exit-3-Dienst neu und wiederholt dieselbe Zeile.

## 2026-12-11 · Luft über Lava ist kein Standplatz
`lava_sources.py` meldete für `635…638 / y−54 / z−499…−500` „Luft" als möglichen Standplatz — der Boden
darunter ist Lava (`635/−55/−499` = `lava[level=0]`, RCON *passed*). Regel: einen Standplatz erst zählen,
wenn die Zelle **darunter** fest ist (`… air` *failed* **und** `… lava` *failed* **und** `… water` *failed*);
ein Luft-Raster ohne Bodenprüfung liefert Schein-Standplätze, und der Dijkstra-Plan endet dann mit „Startzellen: 0".

## 2026-12-11 · Ein öffentlicher Client lebt nur an seinem Endpunkt
`00000000402b5328` (Xbox-Live) wird an `login.microsoftonline.com/consumers` mit `AADSTS700016`
(`unauthorized_client`) abgewiesen, am alten `login.live.com/oauth20_*` antwortet er normal.
Regel: bei fremden Client-IDs zuerst `devicecode` **beide** Endpunkte probieren und den Endpunkt in der
Account-Datei mitschreiben (`token_url`); ein Refresh-Token gilt nur bei dem Endpunkt, der es ausgestellt hat.
Zweite Regel: eine Fehlermeldung, die „Invalid app registration“ sagt, meint die **App**, nicht den Token —
MS-Refresh/XBL/XSTS können alle 200 sein und der Minecraft-Schritt trotzdem scheitern.

## 2026-12-12 · `execute if block … run <befehl>` liefert kein „Test passed"
Ein Zellraster, das auf „Test passed" prüft, aber `execute if block … run time query gametime` schickt,
meldet **jede** Zelle als fest (Erfolgssignal ist „The time is …") — 1.071 Zellen sahen wie massiver Stein
aus, obwohl dort der Lavasee liegt. Regel: für Blockaussagen `execute if block <x> <y> <z> <typ>` **ohne**
`run …` verwenden; ein `run`-Zusatz nur, wenn zusätzlich „not loaded" erkannt werden muss — dann zählt
**nicht-leere** Antwort als Treffer, nie der Text „Test passed".

## 2026-12-12 · Portal nicht zur Oberfläche tragen — im Stollen ist der Weg 6 Blöcke statt 85
Ein 4×5-Rahmen braucht 14 Lavaquellen; mit *einem* Eimer sind das 14 Pendelfahrten. Steht der Rahmen
neben dem See (Nische 4×5×1 in massivem Fels, Rücken 1 Block fest), ist jede Fahrt ~6 Blöcke statt 85 und
es braucht kein zweites Eisen. Regel: vor jedem Guss mit `scripts/portal_site.py --probe` prüfen, dass
Rahmen, Innenraum, Rücken (Plane−1), Front (Plane+1) und Sohle **fest** sind und im Fenster kein Fluid
liegt — Exit 0 ist der Standortbeweis, nicht die Optik der Wand.

## 2026-12-12 · „N von N"-Belege sind nur so gut wie ihre Zellenliste
Ein Beet-Beweis „24 von 24 Weizen" prüfte eine vom Skript erzeugte Zellenliste, nicht das Feld: 11 Stunden später
sind es real 20 Weizen, drei Zellen sind Luft über `grass_block` (nie Farmland), eine trägt eine Ranke. Regel: vor
jedem „x von y"-Häkchen ein Raster über den *tatsächlichen* Baubereich legen (x/z-Bereich ±1 Zelle) und die
Soll-Zellen aus dem Raster ableiten, nicht aus der Pflanzliste.

## 2026-12-12 · Ohne Client ist das Server-Save die Inventar-Wahrheit — nicht `data get entity`
RCON `data get entity SuperAnii Inventory` → „No entity was found", solange der Spieler offline ist; das heißt
**nichts** über den Bestand. Der Server schreibt das Inventar beim Verlassen nach
`world/players/data/<uuid>.dat` (gzip-NBT, UUID aus `usercache.json`), erreichbar über
`ssh pils 'docker exec aibrain-mc cat /data/world/players/data/<uuid>.dat'`. Regel: offline zuerst
`python3 scripts/playerdata.py --file <dat>` (Position + Slots + Schaden), und die Datei gegen eine bekannte
Position aus dem Log prüfen (Treffer = es ist der richtige Spieler/Stand); Werkzeug-**Schaden** mitlesen, denn
„Werkzeug vorhanden" ≠ „Werkzeug benutzbar".
Zweite Regel (ab 12.12. 15:40 überholt): `scripts/rcon.py` lädt `~/.secrets/aibrain-mc.env` jetzt selbst
(`load_secrets()`, Env gewinnt) — der dokumentierte Aufruf `python3 scripts/rcon.py "list"` funktioniert ohne
`set -a; . …; set +a`. Ein `authentication failed` heißt ab jetzt wirklich Passwort/Route, nicht mehr Env.
Dritte Regel: ein alter `ssh -L 25575:…`-Tunnel lässt den **falschen Default-Host 127.0.0.1** wie „erreichbar"
aussehen — vor jeder Erreichbarkeits-Aussage prüfen, ob auf dem Port ein `ssh`-Listener steht (`ss -ltnp`), und
den Direktweg explizit testen (F-081).


## 2026-12-12 · Ein Raster-Beweis braucht eine Positivkontrolle
`state/descent-profile-2026-12-12.json` meldete „783/783 fest" für ein Fenster, in dem eine bekannt offene Zelle
(`650/29/-493`, Schachtfuß) und eine echte Höhle (`650/9/-493`) liegen — das Werkzeug war blind und lieferte
lauter `solid`. Regel: jedes Flächen-/Raster-Profil einmal gegen eine **bekannt offene** Zelle prüfen (muss `air`
melden); meldet es dort `solid`, ist der ganze Lauf ungültig. Ersatz mit Positivkontrolle: `scripts/portal_access.py`.

## 2026-12-12 · Route versetzen statt Auflagen flicken — und „Luft im Plan" muss rot sein
Ein Höhlenbefund im Grabweg ist keine Materialfrage: sieben Varianten desselben Schachts (±1/±2/±3 in x, ±1 in z)
per RCON geprüft, sechs sind rot, eine (dx−2) hat 0 offene Auflagen — 7 Zellen-Listen kosten 2 Minuten, Cobblestone-Flicken
kosten Graben + Material + Risiko. Regel: bevor Auflagen geschlossen werden, Nachbarvarianten derselben Route durchmessen.
Zweite Regel: die Prüfung darf „schon offen" nicht mit „Loch" verwechseln — Luftzellen unterhalb des Startpunkts sind
ROT (Exit 1), nur die Startebenen gelten als offen; sonst rutscht genau der Höhlenbefund durch eine grüne Meldung.

## 2026-12-12 · Grabplan ohne Werkzeugbudget ist ein halber Plan
208 Grabzellen geplant, aber nur *eine* neue Stone-Pickaxe vorgesehen: Vanilla hält 131 Nutzungen, also
fehlt die zweite Picke mitten im Schacht. Regel: vor jedem Grabplan `Zellen / Haltbarkeit` rechnen und die
Anzahl der Werkzeuge + Material (Sticks/Cobblestone) in den Plan schreiben, nicht „Werkzeug ist craftbar".

## 2026-12-12 · Blöcke benennen: Tag zuerst, und ein unbekannter Tag ist ein Fehler
`data get block` kann nur Block-Entities lesen — für Identität per RCON ist die Kaskade `air` → Fluid+`level`
→ engster Tag (`#minecraft:planks`, `base_stone_overworld`, `crops`, `impermeable` …) → Mitgliederliste richtig
(`scripts/block_probe.py --at/--box`, 0,4 s je Zelle). Zweite Regel: ein **abgelehntes** Prädikat
(`Unknown block tag …`) muss als Fehler zurückkommen, nicht als „kein Treffer" — sonst liest ein Tippfehler
sich wie Luft, und ein Raster meldet lauter Unbekanntes als Fakten.

## 2026-12-12 · „Kein Tier da" gilt erst bei geladenen Chunks
`execute if entity @e[…]` antwortet in nicht geladenen Chunks genauso wie bei echter Abwesenheit (`Test failed`);
offline ist das der Normalfall. Regel: vor jedem Tier-/Item-Zensus `forceload add <x0> <z0> <x1> <z1>` und
`forceload query` als Beleg lesen, danach `forceload remove` + `query` → „No force loaded chunks"; Abwesenheit
zusätzlich gegen eine erreichbare Quelle prüfen (`locate biome minecraft:plains` statt „kein Schaf in der Welt").

## 2026-12-12 · `locate biome` ist eine Biompobe, kein Tier-Zensus
`locate biome minecraft:plains` nennt eine Koordinate, nicht ob dort Schafe stehen — im 88-Chunk-`forceload`-Fenster
um `768/−266` waren sheep/cow/pig/chicken je **0** (nur 1 horse), obwohl das Biom dort liegt. Regel: vor jeder
Tier-Route je Art zählen (`forceload add` → `execute positioned <p> store result score #s <obj> if entity
@e[type=minecraft:<art>,distance=..N]` → `scoreboard players get`) und die Route an der Zählung festmachen,
nicht an der Biomkoordinate; Dorf/Mineshaft per `locate structure` (Typnamen mit Biomsuffix, z. B. `village_savanna`) mitmessen.

## 2026-12-12 · `locate …` nennt absolute Koordinaten, keine Offsets
`locate structure village_savanna` → `[576, ~, 0]` ist die **Weltposition** (x=576, z=0), nicht „576 Blöcke in x,
0 in z"; die Distanz (499) steht nur in der Klammer. Wer die Zahl als Offset liest, lädt und zählt am falschen Ort
(ein 550-Block-Zensus entlang x=700…1260 blieb komplett leer, das Dorf lag NNW). Regel: `locate`-Ausgabe immer als
`(x, z)` behandeln und gegen die eigene Position nachrechnen (`sqrt(dx²+dz²) == Klammerwert`).

## 2026-12-12 · Abwesenheit von Tieren: Route je Etappe zählen, nicht nur das Ziel
Zwei Zensus-Läufe (Ost-Route x700…1260 und Route zum Dorf, je 45 Radius) ergaben **0** sheep/cow/pig/chicken —
nur am Dorf `576/0` je 1 `villager`. Der eine `locate`-Treffer am Ziel sagt also nichts über den Weg; und wenn
beide Routen leer sind, ist „Wolle sammeln" kein Nebenprodukt, sondern Dorf-Bett (499 Blöcke) oder
Mineshaft-Truhen. Regel: Bett-/Woll-Frage über einen Etappen-Zensus entlang der Route entscheiden und die
Zählung (`state/bett-route-census-2026-12-12.json`) mitcommitten.

## 2026-12-12 · `execute if block` ohne `run` antwortet „Test passed/failed" — „failed fehlt" heißt Luft, nicht Stein
Erste Fassung des Routen-Probes prüfte `"Test failed" not in antwort` und hielt damit **jede Luftzelle** für
Oberfläche (alle 63 Stichproben lasen y=72, obwohl `block_probe --at 670,72,-472` dort `air` nennt). Regel:
entweder `execute if block … minecraft:air run time query gametime` (Treffer = „game time", leer = kein Treffer,
so macht es `block_probe.probe()`) oder streng `"Test passed"` als Treffer werten — und das Ergebnis gegen eine
zweite Quelle (`block_probe --at`) prüfen, bevor daraus ein Befund wird.

## 2026-12-12 · Leere RCON-Antwort ist kein „nein" — ungeladene Chunks sehen wie Land aus
`execute if block <x> 62 <z> minecraft:water run time query gametime` antwortet **leer**, sowohl wenn dort Land ist
als auch wenn der Chunk nicht geladen ist (`10000/62/10000` → leer). Regel: jede Abwesenheitsmessung zuerst per
Ladetest absichern — `minecraft:bedrock` auf **y = −64** (jeder geladene Chunk hat Bedrock), Chunks per `forceload add`
laden und `forceload query` danach leer zeigen; ungeladene Zellen als `?`/`unknown` zählen, nie als trocken
(`scripts/route_mask.py --forceload`, Exit 2 bei ungeladenen Chunks).

## 2026-12-12 · Die Brückenlänge kommt aus Dijkstra mit Wasserkosten, nicht aus „trocken bei Schritt 2"
Ein Schritt-2-Korridor, der auf der Maske trocken aussieht, hat auf Schritt 1 sieben nasse Punkte (`606/−415` … `624/−447`).
Regel: Korridor mit Schritt 1 maskieren (0 `unknown` per `--forceload`) und Dijkstra mit **Kosten = Wasserzellen** je Rasterkante
rechnen — das Ergebnis ist die Zahl der Brückenzellen; danach mit `route_mask.py --route … --route-step 1` echt prüfen.
Der erste Dijkstra-Pfad ist nicht der einzige: gleich teure Ziele (x606/x612/x620/x624 = 5) vor dem Bau vergleichen.

## 2026-12-12 · Ein Planer muss im Rastermaß der Maske laufen — ±1-Nachbarn auf einer Schritt-2-Maske melden „kein Weg"
`route_plan.plan()` lief mit ±1-Nachbarn; in einer Schritt-2-Maske (x 556,558,…) hat keine Zelle einen Nachbarn, also kam
für den Dorf-Nordweg `KEIN WEG`, obwohl alle 9.071 Zellen in einer Komponente lagen. Regel: Rasterweite aus der Maske ableiten
(`gcd` der Koordinaten-Abstände) und Nachbarn damit bilden; Schritt-1- und Schritt-2-Masken **nie** zu einer Karte verschmelzen
(gemischte Abstände ⇒ gcd 1 ⇒ die Schritt-2-Zellen fallen aus dem Weg). Treffer mit `test_schritt2_maske_wird_verbunden`.

## 2026-12-12 · „Trocken" ist nur „kein Wasser" — Brücken gehören auf die Wasserzelle, nicht darüber
`route_mask.check_route` prüft genau `minecraft:water`; Luft, Ranke und unbekannte Blöcke lesen identisch trocken (F-066).
Deshalb vor dem Bau die Zielspalte nennen lassen: die 5 Brückenzellen sind auf **y62** Wasser (Quelle), y63 ist `air`/`vine` —
also auf y62 setzen (Wasserzelle füllen), dann liegt der Weg auf Uferniveau statt 1 Block darüber. `uncertain` in `block_probe`
heißt „Block nicht in der Kaskade", **nicht** Luft: erst Kaskade erweitern (`mangrove_roots`, `packed_mud`), dann urteilen.

## 2026-12-12 · Begehbarkeit = Boden + Stufe, und „frei" heißt `#minecraft:replaceable`, nicht `air`
`minecraft:air` als Prädikat liest Ranken und Farn als Wand (erster `route_ground`-Anlauf: 52 Phantom-Stufensprünge
auf einem glatten Weg). Richtig ist der Block-Tag `#minecraft:replaceable` (Luft/Ranke/Farn/Gras = frei) und der erste
feste Block als Boden; verglichen werden **relative** Höhen (+1 Schritt ok, −1…−4 Fall, alles andere Mangel), nie
absolute. `execute if block <zelle> #minecraft:replaceable` ist ein Prädikat — 1 RCON-Roundtrip je y-Zelle.

## 2026-12-12 · Wasser nur auf einer festen y-Ebene zu prüfen ist blind gegen erhöhte Teiche
`route_mask` liest Wasser auf y62/y63; `608/−363` hat seine Quelle auf **y64** (y63 fest) und fehlte deshalb im
„5 nass"-Befund (F-069). Wer Oberfläche und Nässe in einem Durchgang braucht: erst Bodenhöhe bestimmen, dann Wasser
in einem Fenster um diese Höhe prüfen — nicht mit einer Konstante.

## 2026-12-12 · Server-Tags sind kein Identitätsbeweis — `#minecraft:dirt` ist gültig und trifft trotzdem keinen Grasblock
`block_probe` stützte die Blocknamen auf Tag-Mitgliederlisten; `execute if block 672 63 -478 minecraft:grass_block` → *Test passed*,
`… #minecraft:dirt` → **leer** (kein Fehler, also ein gültiger Tag, der nicht trifft) ⇒ Grasblock kam als `id: null` zurück (F-068).
Regel: unbekannte Blöcke zusätzlich über eine **direkte** Mitgliederliste (`MEMBER_CASCADE`) testen, und ein Tag-Treffer ohne
benennbares Mitglied ist ein **Fehler** („kein Mitglied benannt"), nie ein unbekannter Block.

## 2026-12-12 · Das Wasserfenster nur nach oben öffnen — unter dem Fußboden ist Höhlenwasser
`route_mask.check_route` mit Fenster `y−1…y+2` zählte am Nordweg 14 nass statt 6: die y61-Treffer (`608/−304`,
`600/−291`, `578/−92`) liegen **unter** festem Boden, `route_ground` sah dort 0 Wasser. Regel: Wegprüfung `y…y+2`
(Wasser auf und über der Fußebene), Untergrund nur beim Bestimmen der Oberfläche lesen.

## 2026-12-12 · Zwei separat geprüfte Teilketten sind kein Weg — die Nahtzelle fehlt in beiden Messungen
West-Kette endete auf `606/−380`, Nord-Kette begann auf `608/−380`; die Zelle dazwischen (`607/−380`) war in keiner Messung und ist Wasser (F-071).
Regel: Ketten an der Naht mit `--step 1` durchmessen (oder lückenlos aneinanderhängen), bevor „Gesamtweg gemessen" im Log steht — sonst fehlt der Brückenblock genau dort.

## 2026-12-12 · Eine fehlende Mod-Fähigkeit ist kein Grund, die Prüfung zu streichen — dieselbe Kaskade trägt sie
Ohne Client galt „/box liefert IDs, RCON kann nur Kandidaten testen" und damit „keine Hausabnahme" (F-055).
Regel: fehlt ein Endpunkt, den Ausschnitt zellweise über `block_probe.identify` lesen (`bauabnahme.py --rcon`) und
„nicht benennbar" als **eigenen** Ausgang (Exit 2) führen — nie als Luft, nie als Mangel, nie als bestanden.

## 2026-12-12 · Zwei grüne Pläne können sich an der Naht widersprechen — die offene Fläche ist der Gussweg
`portal_site` verlangte „Front x=640 20/20 fest", `portal_access` grub den Gang bis x=640 aus (F-080): beide Abnahmen Exit 0, zusammen wäre die erste Lava in die Standzelle gelaufen. Regel: eine Zelle, die der eine Plan als **Barriere** braucht und der andere als **Weg**, wird in beiden Plänen als eigene Rolle geführt (hier `PLUG_CELLS` / `plug` + `open_after`) und ein Test prüft, dass sie im Grabbefehl **nicht** vorkommt.

## 2026-12-12 · RCON-Zellenraten sind Budget-Werte: erst messen, dann den Review planen
`block_probe` misst real **0,65 s/Zelle** (20 Zellen = 12,95 s), `bauabnahme --rcon` **0,72 s/Zelle** (245 Zellen = 2 m 57 s) — die dokumentierten 0,33–0,5 s/Zelle (F-083/F-084) sind zu optimistisch, deshalb lief der Haus-Review mit `--max-cells 1200` und 400 zweimal ins Kommando-Limit (F-085). Regel: vor jedem RCON-Raster die Rate an ≤20 Zellen messen und die Zellenzahl aus der **Restzeit** ableiten (Zellen ≈ Restsekunden / gemessene Rate), nicht aus einem festen Default.

## 2026-12-12 · Zwei Prüfungen auf einem Ausschnitt: erst ein Raster lesen, dann beide darauf fahren
`task_review` las die Bauabnahme als Unterprozess (245 Zellen) **und** das Umgebungs-Raster (637) — doppelte Kosten, und der Lauf passte in kein Zeitfenster (F-085). Regel: wenn zwei Prüfungen dieselben Zellen brauchen, wird **einmal** gelesen und der Ausschnitt (`box_view`) weitergegeben; das Werkzeug muss laut sagen, wenn Raster und Box nicht deckungsgleich sind, statt still ein zweites Mal zu lesen.

## 2026-12-12 · Eine gemessene Rate ist keine Konstante — und ein Beweislauf läuft nie durch eine Pipe
Derselbe RCON-Lesepfad brauchte 12.12. erst 0,65–0,72 s/Zelle, im Haus-Review drei Stunden später 1,21 s/Zelle (490 Zellen = 9 m 52 s statt geschätzter 353 s, F-087): `Zellen × fester Faktor` ist als Budget-Rechnung wertlos, die Rate muss **je Lauf** an ≤10 Zellen gemessen werden (Default konservativ 1,2 s). Zweite Regel: den Exit-Code eines Beleg-Laufs nie hinter `| tail` verstecken — Ausgabe in eine Datei, `echo "EXIT=$?"` danach, sonst ist „Exit 1" nur eine Behauptung (der Haus-Lauf 17:47 musste mit zwei kleinen Läufen nachbelegt werden).
Umgesetzt 18:04 in `task_review.py` (`sample_rate`/`measure_rate` vor dem Raster, echter `identify`-Pfad, erster Befehl als Aufwärmen nicht gemessen, Rate auf 0,2–3,0 s geklemmt, Stichprobenzeit vom Budget abgezogen) — eine Stichprobe aus **einer** Zelle ist keine Rate (1 Zelle = 5,24 s inkl. Handshake), deshalb bei kleinen Boxen Ringzellen mitmessen.

## 2026-12-12 · Reichweite ist keine Erreichbarkeit — jede Guss-/Platzierungszelle braucht eine Sichtlinie auf dem Plan
Der Guss-Plan maß nur die Entfernung Stand→Rahmenzelle (max 4,04 Blöcke, F-080) und war trotzdem unausführbar: die Nische liegt in `x=639`, der Gang nur auf `z−492`/`y−54,−53`, dazwischen steht `x=640` komplett — **0/14 Zellen sichtbar** (F-088). Regel: bei Zellen, die ein echter Raycast treffen muss (`/bucket/*`, `/use`, `/place`), im Plan einen Raymarch Auge→Zelle laufen lassen (alles außerhalb des Grab-Plans = fest) und „sichtbar\" getrennt von „in Reichweite\" melden; Abnahmen zählen beide.

## 2026-12-12 · Sichtlinie braucht einen ausgehöhlten Aufstellraum, nicht nur eine nähere Molde — und die Grabzellen selbst werden mitgemessen
Eine Molde 1 Block hinter der Wand bleibt blind (0/14); 2 Ebenen mit Stand `x642` ergeben **5/14**, weil die Randstrahlen die noch feste Decken-/Seitenzelle bei `x642` treffen. Erst **3 Ebenen** (Molde + 2 Aufstellraum-Ebenen, Stand `x642`) sind **14/14** bei reach 4,04. Regel: Sichtbarkeit immer für **alle** Ecken prüfen (Randzellen sind die Blocker, nicht die Mitte), und `--probe` muss die neuen Grabzellen **mitlesen** — sonst belegt der Lauf nur Rahmen/Rücken und die Aufstellraum-Tiefe ist unbewiesen (hier 112 statt 72 Zellen).

## 2026-12-12 · Eine `.path`-Unit ist erst mit einem echten Schreibvorgang belegt — und System-Units sehen `~` als `/root`
`aibrain-client-account.path` lief am 11.12. 22:46 als root und suchte `/root/.secrets/aibrain-account.json`; die Fehlermeldung trug „Token ungültig" als Etikett, und „Unit enabled + active (waiting)" sagte nichts über den Auslöser. Regel: den Auslöser einmal mit einem **atomaren** `os.replace` auf die echte Datei nachweisen (Journal-Zeile = Beweis) und in System-Units nur absolute Pfade (`/home/kai/...`) benutzen, nie `~`/`$HOME`.

## 2026-12-12 · Der Device-Code-Weg ist ohne Menschen bis zum Warten prüfbar
`python3 scripts/ms_login.py --probe` liefert Code, `verification_uri` und Serverstatus (`pending` = Client-ID und Grant akzeptiert, nur die Bestätigung fehlt) — „der Login geht nicht" ohne diesen Lauf ist eine Behauptung. Regel: vor jedem „Mensch muss ran" den `--probe`-Pfad einmal fahren und Code + Status ins Register schreiben.

## 2026-12-12 · Ein Plan, der „wiederverwendet" sagt, muss die Quelle im gemessenen Profil zeigen
Der Guss-Plan schrieb „1 Wasserquelle, wird wiederverwendet" und trug als einzige Wasserzelle den Teich 85 Blöcke über dem Portal — im Tiefenprofil (`y−59…−53`) stand **0 × Wasser** (F-091). Umgekehrt war „10 Lavaquellen" eine Zählung aus `--need 10`; mit `--need 14 --verify` waren **14** Quellen belegt. Regel: jede Betriebsmittel-Zeile im Plan (Quelle, Deckel, Wasser, Eimer) wird gegen das **gemessene** Profil geprüft und die Zahl aus dem Vorratslauf abgeleitet, nicht aus dem alten Bedarf; ein „wiederverwendet" ohne Zelle im Profil ist eine Behauptung.

## 2026-12-12 · Wasser im Plan ist eine Stückzahl, kein Adjektiv
Ein Eimer Wasser, der **in** eine Lavazelle gegossen wird, ist verbraucht (1 Zelle = 1 Weg zur Quelle); nur fließendes Wasser auf einer Lavazelle lässt die Quelle stehen und trägt mehrere Zellen. Regel: die Wasserseite je Modus als Zahl in den Plan schreiben (`water_plan`: `mode`, `trips_up`, `height`) und die Höhendifferenz aus den Koordinaten rechnen (hier y62→y−54 = **116**, nicht „~85") — „wird wiederverwendet" ohne Modus ist eine Behauptung.

## 2026-12-12 · Reichweite ist keine Strecke, Strecke ist keine Reichweite
`PENDEL_MAX = 4.4` (Arm-Reichweite aus F-047) wurde gegen `walk_steps()` (BFS-Schritte im Stollen) verglichen — 7 von 14 Guss-Zellen galten damit als „zu weit zu laufen", obwohl 13 Schritte ein normaler Gang sind (F-090). Regel: je Grenze die **Einheit** in den Namen schreiben (`PENDEL_MAX_WALK` = Schritte, `PENDEL_MAX` = Blöcke Arm) und im Status nennen, welche Grenze verletzt ist; ein Budget, das man anhebt, wird mit Zeit gerechnet (Schritte ÷ Gebgeschwindigkeit), nicht mit einem neuen Gefühlswert.

## 2026-12-12 · Ein Vorrat wird über die Koordinate reserviert, nicht über die Objekt-Identität
`cycles_plan` prüfte verbrauchte Lavaquellen mit `u is s` — das trägt nur bei **einem** `load_sources()`-Aufruf; zwei getrennt geladene Listen (Profil + Datei) hätten dieselbe Lavazelle zweimal verbraucht, ohne Meldung (F-093). Regel: Reservierungen und Dublettenchecks über den fachlichen Schlüssel (hier `tuple(source)`) führen **und** die Zahl der Dubletten im Ergebnis melden (`duplicate_sources`), damit eine doppelt geladene Liste sichtbar wird statt still zu verpuffen.

## 2026-12-12 · Ein ungetesteter Modus darf nicht der Default sein
`portal_site` rechnete die Wasserseite standardmäßig im Modus `portable` (1 Weg nach oben), obwohl genau dieser Modus den offenen Befund F-092 ausmacht — jeder Lauf ohne `--water-mode` behauptete damit die günstigere, ungeprüfte Zahl. Regel: die Option mit der **belegten** Zahl ist der Default, die ungeprüfte Variante nur explizit (und mit „ungetestet" im Text); ein Test hält den Default fest (`test_default_water_mode_is_the_proven_one`).

## 2026-12-12 · Ein Live-Test braucht erst einen Trockenlauf gegen die Vorbedingungen
`pour_test.py --dry-run` prüfte die Geometrie per RCON und fand sofort den Blocker, den vier Plan-Läufe davor nicht sahen: die **Standzelle `642/−54/−492` ist noch Fels**, der Aufstellraum (60 Zellen) ist nie gegraben worden — ein Client-Lauf wäre an Schritt 4 gescheitert (F-095). Regel: jede geplante Spiel-Aktion bekommt einen `--dry-run`, der die Vorbedingungen (Zelle fest/Luft, Quelle `lava[level=0]`, Hand-Item) **vor** dem Client prüft; Exit 1 dort heißt „Plan ist eine Ebene zu früh".

## 2026-12-12 · Ein Grabplan ohne Ausführer ist eine Liste, keine Arbeit
`portal_access.py --plan` lieferte 242 Zellen samt Auflagen, und vier Plan-Läufe prüften Sichtlinie, Reichweite und Wasser — aber **nichts** stellte den Bot, minte die Zelle und belegte sie danach; der Client-Lauf hätte 239 Zellen handgraben müssen, ohne Fortsetzung nach dem Zeitbudget (F-096). Regel: zu jedem Zellplan gehört ein Ausführer, der (a) die Reihenfolge abarbeitet, (b) je Zelle die Standzelle aus **schon offenen** Zellen wählt (Reichweite 4,4), (c) vor dem Mine das Hand-Item per RCON prüft, (d) danach die Zelle als weg belegt und (e) den Fortschritt atomar speichert, damit der nächste Lauf fortsetzt statt neu zu raten.

## 2026-12-12 · Ein 15-Minuten-Code, den niemand im selben Fenster liest, ist kein Login-Weg
F-048 stand 48 h, obwohl der Device-Code-Weg technisch lief: jeder Nachtlauf startete einen Code mit 15 min Gültigkeit, der bis zum Morgen längst verfallen war (vier Codes an einem Abend, keiner bestätigt). Regel: einen zeitlich begrenzten, menschenabhängigen Schritt nicht pro Lauf neu starten, sondern **dauerhaft** laufen lassen (`ms_login.py --watch`: nach `CodeExpired` neuer Code, gültiger Code in einer Datei statt nur im Journal) — und Ablauf (`CodeExpired`) von echter Ablehnung (`access_denied`) als eigene Ausnahme trennen, damit der Watch nur bei Ablauf weitermacht.

## 2026-12-12 · Ein Wächter in /run/user stirbt mit dem Reboot — und niemand merkt es
`mclogin-watch` lief als *transiente* Unit (`systemd-run --user --collect`, `Restart=no`, `FragmentPath=/run/user/1000/systemd/transient/…`), obwohl `Linger=yes` den User-Manager überlebt: ein Absturz oder ein Reboot beendet die Code-Rotation still, und am Morgen liegt ein abgelaufener Code in der Datei, den niemand bestätigen kann. Regel: dauerhafte, **menschenabhängige** Wächter gehören als Datei-Unit ins Repo (`scripts/systemd/`, `Restart=always`, `enable`), nicht in `systemd-run`; und die Installationsprüfung steht **vor** der „läuft schon"-Abkürzung, sonst bleibt eine laufende, aber dateilose Unit für immer un-installiert. Überlebensprobe ist ein `kill -s KILL` mit „restart counter is at 1" + neuem Code, nicht die Aussage „Restart=always steht in der Unit".

## 2026-12-12 · Ein Abbruch mit „erst N× craften" ist kein Fix, solange kein Kommando es craftet
`portal_dig --execute` stoppte korrekt mit Exit 5 und der Zahl „2× stone_pickaxe" (F-098) — aber kein Skript besorgte die Stücke, der nächste Client-Lauf wäre an dieser Zeile stehengeblieben (F-099). Dazu zählte `tool_plan` die Hiebe je Inventar-**Eintrag** statt je **Stück** (`count: 2` = 131 statt 262). Regel: jede Zahl, die ein Lauf als Vorbedingung nennt, braucht ein Kommando, das sie herstellt (`tool_prep.py`, Materialprüfung + `/craft` + RCON-Zähler je Stück), und Stückzahlen werden immer `count ×` gerechnet — ein Test mit `count: 2` hält das fest.

## 2026-12-12 · Werkzeug ist eine Hiebe-Rechnung, keine Stückzahl
`portal_dig` zählte nur Werkzeug *im Inventar* und stoppte erst, wenn der Pickel schon bei Schaden 120 stand — bei 239 Grabzellen und 131 Nutzungen je Steinpickel (1,82 Pickel) heißt das: Abbruch mitten im Schacht (F-098/F-058). Regel: vor einem Grablauf **Resthiebe** summieren (Nutzungslimit − Schaden je Stück) und die Zahl der vorher zu craftenden Ersatzwerkzeuge ausgeben; reicht es nicht, bricht der Lauf **vor** dem ersten Block ab (Exit 5, mit Zahl), statt den Bot ohne Hacke stehen zu lassen.

## 2026-12-12 · Offline-Testbett: Version von Mod und Dev-Server müssen zusammenpassen
Der lokale Dev-Stack (`docker-compose.yml`, `ONLINE_MODE: "FALSE"`) ist der einzige Weg, Mod-Mechaniken ohne Microsoft-Login im Spiel zu prüfen (`launch_fabric.py` ohne `--account-file` = offline, `accessToken 0`) — aber das gemountete `build/libs/aibrain-0.1.0.jar` verlangt 26.4, `VERSION: "26.3"` pinnt 26.3 ⇒ „Incompatible mods found", Container crash-loop, RCON nur `reset`/`refused` (F-100). Regel: vor jedem Offline-Test **Mod-Range gegen Server-Version** prüfen (und die Mod-Kopie in `docker/mc-data/mods/` entfernen), sonst sieht ein Versions-Mismatch wie ein Serverfehler aus.

## 2026-12-12 · Eine Vorratszahl aus einem Rechteck altert — nachzählen heißt je Zelle
Der Zensus vom 11.12. meldete „Pool `638…642 / y−58…−57 / z−494…−490`: 34/34 Quellen"; die Stichprobe am 12.12. 23:10 las von 12 Zellen dieses und des Nachbar-Rechtecks nur **6** als `lava[level=0]`, die anderen 6 waren **gar keine Lava** (F-050). Regel: Vorräte (Lava, Wasser, Material) nie als Rechteck-Summe weitergeben, sondern als **Zellenliste**, und vor dem Verbrauch dieselbe Liste je Zelle frisch prüfen (`pour_plan.py --verify` → 14/14, Exit 0) — die belastbare Zahl ist die verifizierte Liste, nicht die alte Zählung.


## 2026-12-12 · Halb gesetzte Zugangsdaten fragen still den falschen Server
`AIBRAIN_RCON_PORT=25576` allein war wirkungslos, weil `rcon.load_secrets()` beim Import `AIBRAIN_MC_RCON_PORT=25575` in die Umgebung schrieb und `env()` den Secrets-Namen zuerst las — der Aufruf landete auf `100.72.111.97:25575` (Prod, „max of 10") und die Antwort wurde als Dev-Antwort verbucht (F-101/F-102). Regel: ein Ziel wird nur mit **Host + Port + Passwort** gewechselt; Werkzeuge bevorzugen den Env des Aufrufers vor dem Secrets-File (`_SECRETS_FILLED`), und zwei Server mit verschiedener Kapazität (`max of 10` vs `max of 20`) sind der schnellste Zeuge dafür, welchen man gerade fragt.

## 2026-12-13 · `/scan` war kein JSON — der Parser log, die Skripte glaubten „nichts da", und ein falscher Port lief 280 s blind
`"y":73..89` (unquoted) im Mod machte jede `/scan`-Antwort ungültig; `call()` fing den `json.loads`-Fehler als `{"ok":false,…}` und `find_block()` gab `None` zurück, obwohl 883 Stämme zwei Blöcke entfernt standen (F-104). Regel: wenn eine Suche „nichts gefunden" meldet, **erst die Rohantwort** (`curl`) und den Parse-Schritt prüfen, dann die Welt bezweifeln; Parse-Fehler müssen sichtbar sein, nicht in `None` verschwinden. Zweite Regel: Werkzeuge gegen den Dev-Stack brauchen ein Ziel-Flag (`--port`, F-103) **und** ein Gate (`/state` = `inGame`), sonst laufen sie mit `pos=[0,64,0]` blind weiter und melden ehrlich falsche Ergebnisse.

## 2026-12-13 · `ok:true` heißt „gesetzt", nicht „gestartet" — und Dev-RCON braucht das Repo-Passwort
`GET /goto` antwortete `{"ok":true}` in 0,00 s, während der Tick 0,5 s später `no path to …` meldete (F-027, Dev-Stack). Regel: ein HTTP-`ok` aus der Mod nur als „Ziel gesetzt" lesen; Erfolg erst aus `/state` (`path`/`detail`) bzw. einer RCON-Zelle. Zweite Falle: der Dev-Server (`127.0.0.1:25576`) hat sein eigenes Passwort aus `./.env` — `AIBRAIN_RCON_PORT=25576` allein nahm das Prod-Passwort aus `~/.secrets` und lief in „authentication failed"; Dev-Ziele immer mit **Host + Port + Repo-Passwort** ansprechen.

## 2026-12-13 · Ein Ziel, das nie erreichbar war, sah wie „die Welt ist kaputt" aus
`/job` blieb in `state:"walk"` mit `mined:0`, weil `collectJobTargets` Stämme nur „auf oder über Fußhöhe" behielt — im Birkenwald sind das Blöcke 8+ über dem Boden, für die `standSpot()` keinen Standplatz findet; `goal` fiel dann auf den Stammblock selbst zurück (nie begehbar) und der Planer meldete „no path", 20 s pro Ziel (F-105). Regel: ein Ziel braucht **einen Standplatz**, nicht eine Höhendifferenz zur Spielfigur — unerreichbare Ziele sofort verwerfen und den Grund (`lastError`) im Status melden, statt auf einen Tick-Deckel zu warten. Zweite Regel: Forst-/Materialziele über ihre **Basis** definieren (`trunkBase()`: Block darunter ist derselbe Block), weil von dort aus geerntet wird.

## 2026-12-13 · `/hold` sieht nur die Hotbar — und `/place` kann trotz `ok:false` gesetzt haben
`ensure_table()` rief nach dem Craft `/hold?item=crafting_table`; der Tisch lag aber im Rucksack (Slot 6 war **nicht** Hotbar 0..8), die Antwort war „item nicht im Hotbar", der Lauf meldete „kein Tisch" und die ganze Pickel-Kette endete nach 6 s (F-106). Danach setzte `/place` den Tisch **eine Zelle zu tief** (-17/**72** statt -17/**73**) und antwortete `ok:false` — RCON `execute if block -17 72 -13 minecraft:crafting_table` → *Test passed*, am Ziel `Test failed`. Regel: Rucksack-Items erst per `/hotbar?item=&slot=` in die Hotbar holen (dann `SelectedItem` per RCON prüfen), und nach `/place` **nie** der Antwort glauben, sondern die Zelle per `/scan`/RCON nachsehen; `ok:false` heißt „nicht am Ziel", nicht „nicht gesetzt".

## 2026-12-13 · Ein „Mod-Fund" ohne Repro ist keiner — `/place` setzt exakt, prüft die Hand aber erst nach dem Laufen
Der um 01:00 notierte Fund „`/place` setzt eine Zelle zu tief" ließ sich um 01:02 **nicht** reproduzieren: `/place?x=-18&y=73&z=-13` → `{"ok":true,"detail":"placed -18,73,-13"}`, RCON `execute if block -18 73 -13 minecraft:birch_planks` → *Test passed*, `-18 72 -13` → *Test failed*; genauso `-18/74/-13` und der Originalbefehl `-17/73/-13`. Die Tisch-Zelle y72 war also mit einem **y72-Ziel** gesetzt worden (Bot-Fuß eine Ebene tiefer), nicht durch einen Platzier-Versatz. Regel: einen Mod-Fund erst in `docs/OFFEN.md` schreiben, wenn das **kleinste Kommando** ihn reproduziert — zwei leere Zellen (y und y+1), je `ok` plus RCON-Gegenprobe am Ziel **und** eine Zelle tiefer. Die Skript-Regel „Position nie aus der `/place`-Antwort ableiten, sondern per `/scan` nachsehen" bleibt richtig, weil sie ohne Annahme über den Mod funktioniert.
Zweiter, echter Fund dabei: `/place` prüfte das Hand-Item erst im Tick, **nach** dem Anlaufen. Mit Sticks in der Hand (Ziel `-17/78/-15`, in der Luft) lief der Bot einen 73-Knoten-Pfad bis `-28.77/81/-6.30` und verlor 9,3 Herzen Fallschaden (20 → 10,67), für einen Klick der nie etwas setzen konnte. Regel: Fähigkeits-Checks (Item in der Hand, Ziel begehbar) **vor** dem ersten Bewegungsschritt, nicht im Tick danach (F-107).

## 2026-12-13 · Ein Platzier-Ziel braucht eine Auflage **direkt** darunter — sonst ersetzt Vanilla die Klickzelle
`/place` setzt exakt, solange die Zelle unter dem Ziel fest ist; ist sie ersetzbar (Luft/Gras) und kein Nachbar fest, klickte `supportHit()` diese Zelle an, und `BlockPlaceContext` **ersetzt** eine ersetzbare Klickzelle ⇒ der Block landet in y−1, die Antwort sagt `ok:false` (F-108). Regel: ein Platzier-Befehl ist erst belegt, wenn **zwei** Zellen geprüft sind (Ziel *und* eine Ebene tiefer) — und bei schwebenden Zielen ohne Auflage ist `ok:false` + „nichts gesetzt" das richtige Verhalten, nicht ein stiller Versatz.

## 2026-12-13 · Ein Werkzeug ohne Ziel-Flag misst den falschen Server — und ohne Gate läuft es blind weiter
`BASE = "http://127.0.0.1:18799"` war in 17 Bau-Skripten fest verdrahtet; ein Dev-Lauf auf `:18800` fragte still die Produktion (oder einen toten Port) und meldete „kein Holz gefunden" bei 883 Stämmen (F-103). Regel: jedes Skript, das die Mod-API anspricht, baut seine URL aus **einem** Ziel (`--port` → `AIBRAIN_PORT` → Default, `scripts/connector_target.py`) und ruft **vor** der ersten Aktion `require_client()` auf — ohne `inGame` **Exit 3** mit Port und Fehlerdetail, statt mit `pos=[0,64,0]` weiterzurechnen.

## 2026-12-13 · Ein aufgeräumtes Inventar ist kein Skriptfehler — erst den Serverlog fragen
`toolchain --pickaxe` meldete „kein Holz gefunden\", `/inventory` war `{}` und `/job` brach mit „Leben zu niedrig\" ab; der Serverlog hatte die Antwort: `SuperAnii was slain by Zombie` (4× in 3 h), weil der Dev-Server auf `DIFFICULTY: normal` lief — jeder Tod löschte den Fortschritt (F-109). Regel: bei „Inventar leer / Werkzeug weg / Job bricht ohne Fehler ab\" **zuerst** `docker logs aibrain-mc | grep -i "slain\|died"` und `difficulty` per RCON prüfen, bevor Skripte angefasst werden — und ein Dev-Testbett wird beim Start auf `peaceful` gesetzt, sonst ist jede mehrstündige Kette wertlos.

## 2026-12-13 · RCON-Passwörter: Prod-Secrets sind kein Dev-Default
`scripts/rcon.py` zieht `AIBRAIN_MC_RCON_PASSWORD` aus `~/.secrets/aibrain-mc.env` (Produktion), der Dev-Container liest `AIBRAIN_RCON_PASSWORD` aus dem Repo-`.env`; jedes Dev-Kommando antwortete `RCON authentication failed`, was wie ein toter Server aussieht (F-110). Regel: „authentication failed\" ≠ „Server down\" — Port per `docker port`, Passwort per `--password` aus dem Ziel-`.env` prüfen und erst dann den Dienst untersuchen.

## 2026-12-13 · `/job` findet keinen Stein, den `/scan` tausendfach sieht
`/scan?block=minecraft:stone` zählte 36528 Blöcke, `/job?block=minecraft:stone` antwortete „kein minecraft:stone in 10 Bloecken\"; die Zielauswahl verwirft jeden Block ohne **Standplatz** (in der Felswand steht über dem Stein Stein) (F-111). Regel: bei „nicht gefunden\" von `/job` immer `/scan` gegenprüfen — findet `/scan` den Block, ist es die Standplatz-Regel, nicht die Welt.

## 2026-12-13 · Zugangsdaten werden am Ziel aufgelöst, nie am Aufrufer
Zwei Secrets-Files (Prod `~/.secrets/aibrain-mc.env`, Dev Repo-`.env`) und Defaults aus `env()` bedeuteten: wer nur `--host 127.0.0.1` setzt, schickt das Prod-Passwort an den Dev-Server (F-110). Regel: ein einziges `rcon.target(host, port, password)` löst das Ziel auf (lokal ⇒ Repo-`.env`, sonst Secrets; explizit gewinnt immer) und alle Skripte benutzen es — pro Skript eigene `env()`-Defaults sind die Falle. Auch `tool_prep.py` war so ein Fall (F-115) — nach jedem Fix dieser Klasse **alle** Verbraucher greppen (`grep -n "rcon.env(" scripts/`), nicht nur die drei aus dem Befund.

## 2026-12-13 · `ok:true` aus `/craft` heißt „Klicks eingereiht", nicht „gefertigt" — und ein Fehlschlag kann den ganzen Stapel schlucken
Zwei 2×2-Crafts (`planks`, `stick`) meldeten `{"ok":true,"placed":1|2}`, danach war `3 dark_oak_log` + `3 birch_planks` aus dem Inventar verschwunden, `craft/status` sagte `made:0, "kein Ergebnis"`, keine Drops am Boden; Grid und Carried-Stack stehen in keinem `data get entity … Inventory` (F-114). Regel: nach jedem `/craft` **`/craft/status` + RCON-Inventar** lesen (nur `made>0` zählt), und vor einem Client-Restart prüfen, ob materialfressende Klicks offen sind — ein Restart löscht serverseitige Grid-/Cursor-Stapel endgültig.

## 2026-12-13 · Craft-Klicks sind ein Zustand im Menü, kein Inventar — also muss der Close danach kommen
`/craft` antwortete beim Einreihen (`placed`), nicht beim Ergebnis; ein zweiter Aufruf leerte die Klick-Schlange des ersten, die Rücklege-Klicks fielen weg und die Zutaten blieben in Grid/Cursor (F-114). Regel: ein Schreib-Endpunkt darf `ok:true` erst liefern, wenn der Zustand es hergibt (`made>0`, gemessen wie `/craft/status`), und ein Menü wird **erst nach** dem Zurückholen von Grid (QUICK_MOVE je Zelle) und Cursor (PICKUP in leeren Slot) geschlossen — nie beim Abbruch sofort. Zweite Regel: Grid und Carried-Stack sind unsichtbar für `data get entity … Inventory`; ohne eigenen Read (`GET /menu`) ist ein Verlust weder messbar noch zu widerlegen — und ein Client-Neustart hat den Stapel hier **zurückgegeben**, also erst messen, dann „unwiederbringlich" schreiben.

## 2026-12-13 · Der letzte Schreiber ohne Ziel-Flag meldet „STILL SOLID", obwohl der Block in Wahrheit Stein ist
`climb_out.py` war nach der F-103-Serie der letzte Verbraucher, der `toolchain` ohne `set_port` importierte; ohne `--port` liefen `/block` und `/mine` an den toten Prod-Port 18799, die Antwort war `?` und der erste Hieb „STILL SOLID", Exit 1 (F-118). Regel: ein Skript, das die Mod-API schreibt, hat `--port` + `require_client()` + `toolchain.set_port()` **immer gemeinsam** — ein `?` im Block-Read ist ein Port-/Client-Problem, nie „Block ist unzerstörbar"; nach jedem Fix dieser Klasse `grep -ln "import toolchain" scripts/*.py | xargs grep -L set_port` prüfen.

## 2026-12-13 · Ein Tisch im Scan-Radius ist nicht in Arm-Reichweite — und `crafting_table_noetig` ist kein Desync
`ensure_table()` nahm jeden `/scan`-Fund (Radius 8) als „offener Tisch"; `open_table()` schickte `/use` aus ~6 Blöcken, der `CraftingScreen` kam nie, `/craft` antwortete `crafting_table_noetig` und `tool_prep` meldete „Desync (F-015)" (F-121). Regel: vor `/use` prüfen, ob der Spieler **nah genug** steht (`near_enough`, ~3,4 Blöcke) und sonst eine Zelle daneben **anlaufen** (`approach` mit Positionsprüfung, weil `/goto`-`ok` nur „Ziel gesetzt" heißt); und eine 0 im Inventar erst dann „Desync" nennen, wenn `/craft/status` nicht selbst den Grund (`crafting_table_noetig`, `fehlt: …`) nennt.

## 2026-12-13 · RCON-Ziel: auch der letzte Verbraucher zählt (zweite Nachlese derselben Klasse)
Nach F-110/F-115 blieben `portal_dig.py` und `pour_test.py` mit `rcon.run(rcon.env(…), …)`-Triples übrig — ohne `--host` und ohne Dev-Passwort, ein Dev-Lauf wäre am Prod-Port 25575 gescheitert (F-120). Regel: nach jedem Fix dieser Klasse `grep -rn "rcon.env(" scripts/*.py` **erneut** laufen lassen (Treffer nur in `test_rcon.py` sind ok) und in jedem neuen Skript `_rcon_session(host)` aus `rcon.target()` benutzen, nie drei `env()`-Aufrufe.

## 2026-12-13 · Ein Job-Fortschritt wird am **Drop** gemessen, nicht am Block-Item — und nach jedem Client-Neustart zählt die Server-Hand
`/job?block=minecraft:stone` zählte `countItem(player, "minecraft:stone")`; Stein droppt `cobblestone`, also blieb `have/baseline` auf 0, während drei Zellen schon Luft waren — der Job gräbt endlos weiter (F-122). Regel: zu jedem Job-Block den echten Drop abbilden (`stone→cobblestone`, `deepslate→cobbled_deepslate`, `grass_block→dirt`) und **dieselbe** Funktion für Baseline, Tick und Status benutzen; ein Job, der Ziele verbraucht, ohne dass der Zähler steigt, ist ein Zählfehler, kein Weltfehler. Zweite Regel: nach einem Client-Neustart erst `data get entity <Bot> SelectedItem` per RCON lesen — „Found no elements" heißt leere Server-Hand, dann droppt kein Stein (F-106-Klasse), egal was der Client in der Hotbar zeigt.

## 2026-12-13 · Ein Job-Start mit leerer Server-Hand gräbt ohne Drop — der Zähler ist dann unschuldig
Nach dem Client-Neustart lief `/job?block=minecraft:stone` mit `SelectedItem` = „Found no elements" und meldete `mined:0, have:0` bei schon drei Luft-Zellen; nach `/hotbar?item=minecraft:stone_pickaxe&slot=0` + RCON-Gegenprobe desselben Feldes zählte derselbe Job 3/3, 3/3, 8/8 (F-122). Regel: **vor** jedem `/job` (nicht nur vor `/mine`) das Server-Hand-Item per RCON prüfen und das passende Werkzeug per `/hotbar` + `SelectedItem`-Gegencheck setzen — ein `mined:0` bei fallendem Ziel-Vorrat ist erst dann ein Zählfehler, wenn die Hand stimmt.

## 2026-12-13 · „Vergraben" heißt nicht unerreichbar — die Standzelle entscheidet, nicht die Nachbarschaft
`collectJobTargets` warf jeden Block ohne freien Nachbarn weg, obwohl ein Spieler 2 Blöcke tief in eine Wand hackt und dabei im Gang stehen bleibt (F-112). Regel: ein Ziel ist zulässig, wenn **irgendeine** freie Zelle mit Boden in Armreichweite (≤3,5 Blöcke) daran liegt — `isExposed()` bleibt der schnelle Positivfall, `hitFrom()` der Fallback; nach dem Fix muss `skipped` bei 0 bleiben, sonst fehlt der Standplatz-Pfad für die neuen Ziele.

## 2026-12-13 · Ein Endpoint, dessen JSON nicht parst, meldet sich als „nicht gefunden" — nicht als Fehler
`/scan` schrieb `"y":73..89` ohne Anführungszeichen; `json.loads` scheiterte, `call()` verschluckte die Exception als `detail`, und jede Suche las „nicht gefunden" (F-104). Regel: nach jedem Mod-Read einen `json.loads`-Probelauf in der Prüfzeile haben (`scan.json` + `json.loads` + der echte Verbraucher wie `find_block`), und Feldtypen stabil halten (`y` Liste, `yRange` String) — ein Feldtyp-Wechsel ist ein Vertragsbruch, kein Schönheitsfehler.

## 2026-12-13 · Ein Read, der „unbekannt"/fremde Blöcke meldet, ist erst nach einer zweiten, unabhängigen Probe ein Befund
`bauabnahme.py` meldete an `677/64/-491` `unbekannt` und an `-492` `podzol`, `block_probe.py` dort `#minecraft:planks` — beide falsch, das Bett stand und `execute if block … minecraft:orange_bed` sowie Client-`/block` sagten beide *orange_bed* (F-126). Regel: jede rote Abnahme-Zelle vor dem Beheben doppelt lesen (RCON-`execute if block <id>` **und** Client-`/block`); weichen die beiden voneinander ab, ist der Read das Problem — nie den Block auf Verdacht „reparieren", sonst baut man in einen Lesefehler hinein. Zweite Regel: ein Walker/Job, der „fertig" meldet, wird an der Endposition gemessen, nicht an seinem Rückgabewert (F-127: `path == 0` ≠ angekommen).

## 2026-12-13 · Ein RCON-Read ist nur so gut wie die Zahl der Clients — parallel bekommt man fremde Antworten
Zwei gleichzeitige RCON-Verbindungen tauschen Antworten aus: ein Prozess hämmerte eine wahre Zelle, ein zweiter fragte 120 falsche Zellen, davon antworteten 21 mit „The game time is …"; derselbe Client allein mit 200 abwechselnd wahren/falschen Befehlen: 0 Abweichungen (F-126). Regel: **jeder** RCON-Zugriff läuft durch `rcon.console_lock()` (flock auf `state/rcon.lock`) — in `rcon.run()` und als Sitzungs-Lock in `block_probe.Session` —, bevor eine Abnahme oder ein Review als Gate zählt; ein Skript mit eigenem `socket.create_connection` ist ein offener Kanal (F-128).

## 2026-12-13 · Ein Befund, der „vier Dateien" nennt, ist erst nach dem Port-Grep wahr
Der offene Kanal aus F-126 wurde als vier Skripte geführt; `grep -n "25575\|rcon\|RCON"` in `protocol_probe.py`/`mc_protocol_matrix.py` liefert **0 Treffer** — die zwei sprechen das Minecraft-Status/Login-Protokoll auf 25565, nicht RCON. Regel: vor dem Fixen eines Klassen-Befunds je Datei den Beweis nachziehen (Port/Handshake), und Batch-Leser bekommen ein `rcon.session()`, das den Lock über die **Sitzung** hält, statt eines eigenen Sockets; ein Test verbietet danach `socket.create_connection` außerhalb der Allowlist — sonst schleicht sich die Klasse beim nächsten Skript wieder ein.

## 2026-12-13 · „path == 0" ist kein Ankommen — jeder Wegpunkt wird an der Position gemessen, und ein Fehlschlag macht die Route rot
`village_walk.walk_to` nahm `path == 0` + ein fremdes `detail` als Ankunft; der Bot stand 82 Blöcke vor dem Dorf, das Skript meldete „Route durch", Exit 0 (F-127). Regel: Erfolg ist die echte Distanz in **derselben** `/state`-Antwort (≤1,5 Blöcke zur Zellmitte `x+0,5`/`z+0,5`, ≤2 vertikal), und der Routen-Ergebniswert bleibt rot, sobald **ein** Wegpunkt verfehlt wurde — nie „Route durch" nach einer Fehlschlagzeile. Zweite Regel: ein Skript, das den Nachtbau trägt, gehört nach `scripts/` (versioniert), nicht in das gitignorierte `scratch/` — sonst ist der Fix nach dem nächsten Lauf weg. Beleg: live `679,-490` → `erreicht (Abstand 0.4)` Exit 0, live `576,0` → `Route NICHT durch: 1 Wegpunkt(e) verfehlt` Exit 3, drei echte Wegpunkte mit 0,4/0,5/0,3 Blöcken.

## 2026-12-13 · „Inventar weg" heißt erst „falsche UUID", dann „Item verloren" — die Identität gehört vor jedem Lauf in die Logzeile
Auf `online-mode=false` vergibt der Server die Offline-UUID (`md5("OfflinePlayer:<name>")`), das Account-File trägt die Online-UUID; beide haben eigene `world/players/data/<uuid>.dat`, also liegt Werkzeug je nach Startart in der anderen Datei (F-129). Regel: (1) eine UUID festschreiben (`state/identity.json`) und **vor** jeder Inventar-Aussage `identity_check.py` laufen lassen (im Bau-Gate nach „LOCK OK"), (2) Inventar nie aus Prosa als verloren verbuchen, sondern beide `.dat` lesen (`nbtlib`, Items mit `Slot`/`id`/`count`), (3) Übernahme nur als Merge der **Inventare** in die Zieldatei (Position/Health der laufenden Identität bleiben), mit md5-Vergleich lokal↔Container — und Dienst vorher stoppen, sonst überschreibt der nächste Save den Merge.

## 2026-12-13 · `ok:true` aus dem Client ist keine Tat — erst der Serverzähler entscheidet
`/craft` prüfte nur `ok:false` und lieferte nach einem Timeout (`{"error":"timeout"}`) den Status des vorigen Crafts als frischen Erfolg; nach dem Reset-Fix blieb ein zweiter Pfad: `made:1` bei unverändertem RCON-Inventar und ohne Drops (F-131). Regel: (1) Status **vor** dem Absetzen auf 0/„angefordert" setzen und alles außer ausdrücklichem `ok:true` als Fehlschlag behandeln, (2) Erfolg eines Crafts/Smelts/Buckets nur glauben, wenn das **RCON-Inventar** den Zuwachs zeigt oder der Konsument ihn direkt nachzählt — `made`/`placed` sind Klick-Behauptungen des Clients.

## 2026-12-13 · Ein einspänniger HTTP-Server frisst die Messung, die man gerade braucht — der Tick muss selbst protokollieren
`/menu` lief während eines `/craft` in den Timeout, weil der Connector-HTTP-Server Anfragen serialisiert (F-132: die Mid-Craft-Messung war so unmöglich, drei Läufe lang). Regel: Zustand, der *während* einer laufenden Aktion gebraucht wird, schreibt der Tick in einen Ringpuffer (`trace[]` in `/craft/status`), nicht ein zweiter HTTP-Aufruf. Zweite Regel: „welche Klicks kamen an" beantwortet nur eine **parallele RCON-Zählung während** der Aktion (cobblestone 134→131→134), nicht das Client-Grid — Client-Grid ist Vorhersage, RCON-Bestand ist Server.

## 2026-12-13 · „Der Client kennt das Rezept nicht" ist erst wahr, wenn der Ergebnis-Slot im Trace leer ist
Die Hypothese „Client-Rezept-Lookup ohne Cobblestone" hielt drei Läufe; `gridSnapshot` mit `res` (Menü-Slot 0) zeigt bei `stone_pickaxe` einen **vollen** Ergebnis-Slot und ein korrektes Grid, und der Server nimmt die Zutaten-Klicks an (134→131→134). Regel: vor jeder Recipe-/Datapack-Theorie den **Ergebnis-Slot mitloggen** (nicht nur Grid+Cursor); ist er client-seitig voll und die Positivkontrolle im selben Menü grün, liegt der Fehler auf der Serverseite (Take-Klick oder Slot-Zuordnung), nicht im Client — und die nächste Messung ist die **Server-Antwort** auf den Take, nicht eine weitere Client-Vorhersage.

## 2026-12-13 · Ein Werkzeug-Budget, das nur eine Werkzeugklasse zählt, blockiert Arbeit, die möglich ist
`tool_prep.py`/`portal_dig.py` rechneten „Hiebe für Zellen" nur mit `stone_pickaxe` und meldeten „reicht NICHT", obwohl zwei frische Holzspitzhacken (je 59 Hiebe) im Inventar lagen — 249 ≥ 242. Regel: Hiebe über **alle** Pickelklassen summieren (Holz 59, Stein 131, Eisen 250, Diamant 1561), Holz separat als „langsamer" markieren, aber nicht als „fehlt" zählen; sonst blockiert ein Rechenfehler den Bauplan wie ein fehlendes Item.

## 2026-12-13 · `/move` und `/mine` antworten, bevor die Welt es tut
`/move` liefert `ok:true` und läuft dann als Pfad weiter (`/state.path > 0`), `/mine` liefert `ok:true` **vor** dem Blockabbau; beide wurden als Erfolg verbucht, während der Bot 30 Blöcke entfernt stand und nichts passierte. Regel: nach `/move` auf die RCON-Position warten (Toleranz ~0,8 Blöcke), vor `/mine` die echte Distanz prüfen (≤4,4) und nach `/mine` bis ~12 s auf `#minecraft:replaceable` pollen — Server-Position und Blockzustand sind die Wahrheit, die API-Antwort nicht.

## 2026-12-13 · Ein Klickziel exakt auf der Blockgrenze trifft nichts — und eine Lavaquelle flutet die Standzelle
Zwei Regeln aus dem ersten echten Portal-Guss (F-143/F-144): (1) Ein Raycast-Ziel **genau** auf der Würfelfläche (`center ± 0,5`) endet im Float-Grenzfall als MISS für jede Richtung — Blickziel 0,02 in den Auflageblock hinein (`±0,52`), dann ist `hit.pos == support` und `hit.dir == opposite` stabil. (2) Eine platzierte Lavaquelle fließt in **jede** offene Nachbarzelle, auch in die Zelle, in der der Bot steht: vor dem Guss den Bot ≥3 Blöcke aus dem Gussraum bringen (hinter eine Ecke), erst dann gießen — `keepInventory=false` macht daraus sonst einen Totalverlust (Feuerzeug, Eimer, 189 Cobblestone).

## 2026-12-15 — Die Umweg-Stufe (BOT-12 AC3) ist nur gegen eine versiegelte Wand zu beweisen

Eine finite Mauer beweist die `detour`-Stufe nicht: A* läuft um ihr Ende herum und meldet `direct` (Retry mit 120 000 Knoten findet jeden gangbaren Weg ohnehin). Die Stufe greift erst, wenn direkter Plan + Budget-Retry an Reichweite/Budget scheitern, alle Wegpunkt-Erstpunkte unerreichbar sind und `digout` an der Wand scheitert — dann liefert sie eine begehbare Seiten-Etappe (+12 senkrecht, `rest=[goal]`, 0 Grabungen). Beleg: `RouteLadderTest.detourStepsAsideWhenAWallSealsEveryOtherStage` (1-Block-Mauer x=10 über |z|≤400 versiegelt, Ziel 200 Blöcke östlich = außer `MAX_RANGE`). Regel für künftige Stufen-Tests: erst die billigere Stufe als Gegenprobe ausschließen (Wand muss den ganzen erreichbaren Raum versiegeln), sonst misst der Test `direct` statt der Stufe. Live-Beleg 2026-12-15 12:11 auf `t264` erfuellt (s. naechster Eintrag).


## 2026-12-15 — Live-Mauer fuer `detour` muss an den Perimeterwaenden enden (BOT-12 AC3, t264)

Erster Live-Anlauf: Mauer x=1010 (Bedrock, y90–93) endete bei z=1170, die Perimeterwand steht bei z=1180 — durch die 9-Zellen-Luecke lief der Bot ums Ende (`leg 1 to 1024,90,1000`, 345 Wegpunkte, `[direct, budget_retry, waypoints]`, 0 Grabungen). Erst als die Mauer z821–1179 bis an beide Perimeterwaende gefuehrt war, griff die Leiter bis `detour` durch: `leg 1 to 1000, 90, 1012 (13 waypoints, 0 to dig, [direct, budget_retry, waypoints, digout, detour])`, Bot per RCON von z=1000.5 auf z≈1024. Regel: eine Live-Mauer ist erst versiegelt, wenn sie an beiden Seiten physisch an die Begrenzung stoesst — „lang" ist nicht versiegelt, und der Unit-Test (|z|≤400 in einem sonst leeren Korridor) beweist die Stufe nur, weil der Korridor selbst geschlossen ist. Boden fuer solche Arenen aus Bedrock fuellen (Stein waere per `digout` unter der Mauer hindurchgrabbar), `forceload` in Haelften unter dem 256-Chunks-Limit pro Befehl.

## 2026-12-15 — Ein benannter Holztyp muss die Baumsuche filtern, nicht nur den Inventarzähler (BOT-12 AC4)

`gather_wood` mit `log_type=minecraft:spruce_log` zählte im Inventar exakt, suchte die Bäume aber über `BlockTags.LOGS` — der nächste Eichenbaum erfüllte den Auftrag formal (gefällte Logs), der Zähler blieb bei 0 und der Skill lief in den Watchdog. Regel: jede Filterbedingung eines Auftrags („10 Fichten") muss an **jedem** Entscheidungspunkt gelten — Scan (`findTree`), Baum-Sammlung (`TreeFeller.collect`) und Queue-Prüfung — nicht nur an der Erfolgszählung. Dazu die Wissensstufe deterministisch verdrahten statt dem LLM zu überlassen: Guide-Suche einmalig protokollieren (`knowledge.guide_hits` im Ergebnis-JSON) und das Biom aus dem Holztyp ableiten (Fichte → `IS_TAIGA`, per `javap` auf der 26.4-Jar verifiziert), mit ehrlichem Fallback. Die Guide-Bibliothek enthält keinen Fichten-Fundort-Guide (`guide hits []` ist ein Messergebnis, kein Fehler) — der Weltgenerator ist die bessere Wissensquelle als die Bibliothek.

## 2026-12-15 — Etappenziele brauchen eine echte Säulen-Suche, keine Höhe um eine geratene Biom-Y (F-184)

Die Waldreise von `GatherWoodTask` lief die erste 96er-Etappe per Leiter sauber (Arena, ebener Bedrock), brach an der zweiten ab: `legGoal` suchte die Standzelle nur in ±24 um die Y des Biom-Treffers (90). Natürliches Gelände passt nicht in ein Fenster um eine geratene Höhe — und eine Zelle im Blätterdach ist auch keine Standzelle. Regel: ein Reiseziel wird aus der **Säule selbst** bestimmt (höchster fester Block mit zwei freien Zellen darüber in einem großzügigen Fenster), nie aus Offsets um eine Ziel-Y. Bis dahin endet die Reise ehrlich mit `BLOCKED` + Beleg (Strategien, gescannte Radien) — das ist der BOT-12-Pfad, aber kein Erfolg.

## 2026-12-15 — Der Retry darf den Waypoints kein Budget stehlen (Ladder-Budget, t264 live)

`Navigator.ladder` (walk-only): `direct` (30k) + identischer `budget_retry` (120k) sprengten das Walk-Limit (120k = 240k − 120k `DIG_RESERVE`) — die Waypoints-Stufe lief bei langen Zielen nie, obwohl sie genau für natürliches Gelände in Hops existiert (Live: `goto 895 69 837` ab 960,90,895 → `exhausted after 90000 nodes`). Regel: Stufen-Budgets so kappen, dass jede spätere Stufe noch einen Hop (`SHORT_NODES`) vorfindet; Deckel 240k→360k bei gleicher Reserve (Basin-Test-Invarianten bleiben wahr). Beleg nach dem Fix: Etappen per Waypoints bis 952,90,889 statt Abbruch bei 1032,90,958 (`console-20261215-f184d.out`).

## 2026-12-15 — Ein Live-Blocker kann drei Ursachen haben: Mauer, Schnee, `isLoaded` (F-184/F-186)

Der Arena→Taiga-Abbruch sah wie ein `legGoal`-Y-Problem aus, waren aber: (1) die versiegelte AC3-Bedrock-Mauer x1010 quer zur Etappe 2 (erst nach `/fill air` liefen die Etappen 1+2), (2) Schnee (`snow`, kein `air`) auf der Zielsäule — alte Prüfung `isAir()` verwarf sie, Säulen-Suche mit Kollisionsform nimmt sie als Boden, (3) der `isLoaded`-Guard verwarf alle Säulen westlich des Arena-Rands (geladene Chunks = nur forceloadete Arena), obwohl `getBlockState` die Säule generiert. Regel: bei einem Live-`BLOCKED` erst die Zellen um Start, Ziel und Linienmitte einzeln per RCON proben (Mauer? Schneedecke? Chunk-Grenze?), bevor eine Stufe als Ursache gilt.

## 2026-12-15 — `MemoryMax` muss über dem Java-Heap liegen, sonst SIGKILL nach Sekunden (F-185)

t264 als eigene User-Unit mit `-Xmx1200M` + `MemoryMax=2200M` starb 4 s nach dem `gather_wood`-Start (SIGKILL, kein OOM im Kernel-Log sichtbar, Unit-Journal `status=9/KILL`). Mit 3200M lief derselbe Lauf stabil (Peak 961M). RSS = Heap + Metaspace/Native/Direct-Buffer — Cap ≥ Heap + ~2G oder gar kein Cap; Heap klein halten schützt die Nachbarn, der Cap schützt nur vor dem eigenen Wachstum. Vorher immer `save-all flush` + Inventar-Probe, damit ein Kill den Beleg nicht löscht.
