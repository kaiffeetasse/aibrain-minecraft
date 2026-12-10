# Known Issues

> Stand 2026-12-06 (abends, Branch `mac-docker-setup`). Sortiert nach Schwere. Jeder Eintrag nennt Symptom, Ursache,
> Workaround und den nächsten sinnvollen Schritt. Dateien sind relativ zum Repo-Root.

## Übersicht

| # | Problem | Bereich | Schwere |
|---|---|---|---|
| 1 | ~~Connector findet keinen Weg durch Wald/Hügel~~ — behoben (Graben, P0-2) | Connector | erledigt |
| 2 | Survival-Komplettlauf noch nicht 6/6 (Lauf 5: 4/6, Agent bricht bei Bot-Tod ab) | Server-Mod | hoch |
| 3 | Kein Microsoft-Login → keine Online-Mode-Server | Connector | hoch |
| 4 | ~~Inventar überlebt Serverneustart nicht~~ **behoben** | Server-Mod | – |
| 5 | Kein Kampf/Inventar/Crafting im Connector | Connector | mittel |
| 6 | Ein Client = ein JVM, ~1,8 GB RSS, Software-Rendering | Connector | mittel |
| 7 | Step-Budget (Default 60) zu klein für Survival-Aufgaben | Server-Mod | mittel |
| 8 | Pathfinding: Portale, Lava, 1-Block-Lücken | Server-Mod | mittel |
| 9 | Guides decken keine Drittmods ab | Beide | mittel |
| 10 | Labor-Läufe nicht reproduzierbar (Weltzustand) | Tests | mittel |
| 11 | Whitelist ist namenssensitiv (Groß-/Kleinschreibung) | Connector | niedrig |
| 12 | Port 8799 ist auf dieser Maschine belegt | Connector | niedrig |
| 13 | `quickPlayMultiplayer` wird ignoriert | Connector | niedrig |
| 14 | Client-Assets ~670 MB pro Installation | Connector | niedrig |
| 15 | Alte Welten laden gespeicherte Monster nicht | Server-Mod | niedrig |
| 16 | `place_block` hämmert ohne Stützfläche | Server-Mod | niedrig |
| 17 | `inventory`-Tool zeigt nach `drop` veraltete Zahlen | Server-Mod | niedrig |
| 18 | Serverstart ohne `.env` → Agent hat keinen Key | Betrieb | niedrig |
| 19 | ViaVersion-Brücke für Protokoll-Bots funktioniert nicht | Forschung | niedrig |
| 20 | ~~`shelter-night`: Bot steht nach dem Bau außerhalb der Hütte~~ — behoben 2026-12-07 (BOT-1) | Server-Mod | erledigt |
| 21 | Connector landet nach Reconnect am Weltspawn | Connector | niedrig |
| 22 | Remote-Körper: Inventar, Crafting, Kampf und Zustand bleiben lokal | Beide | mittel |
| 23 | Graben ignoriert Spielerbauten und Block-Entities | Beide | mittel |
| 24 | Schleife ohne Fortschritt verbrennt LLM-Budget (B2-Ausreißer: 200 Calls / 3,9 Mio Tokens / 0,69 USD ohne Erfolg) | Server-Mod | mittel |
| 25 | `gather_wood` lässt Stämme über Reichweite stehen (Dschungel-Megabäume, 2×2 bis y+20): keine Säule aus Füllmaterial | Server-Mod | mittel |
| 29 | Reflex-FIGHT endet mit `no path`, wenn Rückstoß den Mob über eine Kante schiebt; der Mob überlebt mit 1,5 HP und wird erst im nächsten Scan erneut angegriffen | Server-Mod | niedrig |
| 31 | ~~Ein Web-Start für einen anderen Server startet einen zweiten Client auf Port 18799~~ — behoben 2026-12-10 (Spawns nehmen den ersten freien Port ab 18799+1, Dienst bleibt unangetastet) | Web/Connector | erledigt |

---

## 1. Connector: kein Weg durch Wald oder Hügel — behoben (2026-12-06)

**Fix:**
- `Pathfinder` plant Grab-Kanten (Kosten 5 je Block) über das `Terrain`-Interface.
- Er gräbt Kopfraum für Stufen hoch und plant Drops nur noch, wenn der Körper sie wirklich ausführen kann.
- Der Client baut vor dem Schritt ab und plant danach neu.
- `DigGuard` beendet das Graben eines vom Server abgelehnten Blocks nach 3 Versuchen mit `dig timeout`.
- Ein Fortschritts-Timeout pro Knoten beendet Hüpfschleifen mit `stuck at …`.
- Commits fb87739, 194445f, 1e04ec9, d3a43d3, b258693.

**Beleg (RCON):**
- Tunnel durch einen Hügel: 17/17 Zellen sind Luft.
- Durchbruch im Forest-Biom: Ein geschlossener Ring aus Stamm, Blättern und Erde ohne Weg außen herum. `/goto` gräbt `-11,72,37` (oak_log) und meldet `arrived`. Der Block ist Luft, der Stamm liegt im Inventar.
- 20 Blöcke Waldlauf ohne Hindernis: `arrived`.

**Rest:** Es gibt keine Grab-Kante nach unten und keine Treppe aus einer Grube; der Connector gräbt nur auf gleicher Höhe und für Kopfraum.

---

## 2. Survival-Komplettlauf blockiert

**Stand 2026-12-06 (Docker, DeepSeek):** noch nicht bestanden. `scripts/survival_test.py` prüft
per RCON/NBT, nicht über die Agentenantwort.

| Lauf | Jar | Ergebnis | Woran es scheiterte |
|---|---|---|---|
| 2 | vor Task 5 | 5/6 | Schwert fehlt |
| 3 | 2c1fda6 | 3/6 | Bot fiel in eine Grube und kam nicht heraus |
| 4 | 92c76cc | 5/6 | Schwert fehlt; Schacht bis y47 gegraben, kein Aufstieg (vor `digUp`) |
| 5 | ad80dd6 | 4/6 | Zombie tötete den Bot beim Holzhacken; Agent brach 1 s vor dem Auto-Respawn ab (`virtual player disappeared`), danach starb der untätige Bot 8-mal am Spawn |
| 6 | 0a4ebcd | 4/6 | Tag, kein Tod. Schwert gecraftet, danach beim Graben (34 Blöcke) mit dem Schwert in der Hand zerbrochen; tagsüber keine Mobs gefunden |
| 7 | 35cdb2f | 5/6 | Schwert überlebt, Skelett und Spinne getötet, Pfeil eingesammelt. Das Skelett ließ 0 Knochen fallen (Vanilla 0–2); die Prüfung kannte nur Knochen/Fleisch. Seither zählt ein Server-Kill-Zähler (Scoreboard), Pfeile zählen als Drop. Ende durch das 900-s-Limit, Agent noch aktiv |
| 8 | 36d0faf | 6/7 (Parser) | Kill-Zähler: 1 Zombie, 1 Skelett; Fleisch eingesammelt. Das Schwert lag mit `damage: 12` in Slot 0 (12 Schläge, 0 kaputt laut Spielerstatistik), aber der flache Regex im Testskript übersah Items mit Komponenten. Mit korrigiertem Parser per RCON nachgeprüft: alle 7 Prüfungen erfüllt. Der Lauf selbst endete mit exit 1, und der Agent brach mit DeepSeek HTTP 402 (Guthaben leer) ab. Kein sauberer PASS |
| 9 | 89d4947 | **7/7 PASS** | Ohne Cheats. NBT: 4 Holzschwerter, 116 Stöcke, 88 Fichtenbretter, 4 Fleisch, 4 Knochen, 2 Pfeile. Server-Kill-Zähler: 2 Zombies. Bot starb 2-mal an Spinnen, der Agent machte nach dem Auto-Respawn weiter (Task 8). Die Agentenantwort nannte auch ein getötetes Skelett; der Zähler zeigt 0, die Knochen stammen von einem Skelett, das nicht durch den Bot starb |

**Behoben auf dem Weg:** Stufe hoch trotz Hitbox (Task 5), Graben und Aufstieg aus Gruben
im Server-Navigator (Task 6). Der alte `WalkTask`-Fehlalarm („arrived" bei Aufgabe) ist
nicht mehr aufgetreten.

**Behoben seit Lauf 5:** Agent überlebt den Tod des Bots (Task 8), Werktisch wird bei
3×3-Rezepten selbst platziert (Task 9), 2×2-Raster ohne Tisch wie in Vanilla (Task 10),
Abbau mit bloßer Hand schont Waffen und Angriff rüstet die beste Waffe aus (Task 11).
Drops nach dem Abbau einsammeln (Task 12).

**Offen:** Der untätige Bot wehrt sich nicht und kann am Spawn in eine Todesschleife
geraten, wenn dort nachts ein Zombie steht (`lastSafePos` bleibt am Spawn; auch BACKLOG 15).
Tagsüber findet der Agent keine Feindmobs und gräbt dann einzeln nach unten.

**Stand:** P0-1 erfüllt mit Lauf 9 (2026-12-07 06:42 UTC). Abnahme: 6/6 ohne Cheats, Inventar am
Ende per NBT belegt.

---

## 3. Connector: kein Microsoft-Login

**Symptom:** Auf `online-mode=true`-Servern schlägt der Join fehl (401 /
„Invalid session"). Nur `online-mode=false` funktioniert.

**Ursache:** `scripts/launch_fabric.py` übergibt `--accessToken 0`; der Device-Code-Flow
(Microsoft) ist nicht implementiert.

**Workaround:** Lokale Testserver mit `online-mode=false` betreiben.

**Nächster Schritt:** Microsoft-OAuth-Gerätecode (Azure-App-ID der Öffentlichkeit,
`client_id` z. B. der bekannten Launcher-ID), Token in `connector/client/` cachen,
`--accessToken`/`--uuid`/`--userType msa` an den Client geben. Der Link kann dem Nutzer
per Telegram geschickt werden (Device-Code-Flow). Abnahme: Join auf einem
Online-Mode-Server, `/list` zeigt den Namen.

---

## 4. ~~Inventar überlebt Serverneustart nicht~~ — behoben am 2026-12-06

**Ehemaliges Symptom:** Nach Neustart war der virtuelle Spieler leer.

**Ursache:** Der `ServerPlayer` wurde beim Spawn neu erzeugt, ohne das Inventar zu sichern.

**Fix (im Code, verifiziert):**
`BotManager.remove()` schreibt `config/aibrain/<name>-inventory.json`
(`saveInventoryToDisk`), `BotManager.spawn()` liest sie wieder ein
(`restoreInventoryFromDisk`, aufgerufen in Zeile 118). Belegter Test: 3 Erde ins
Inventar → `aibrain remove` → JSON `{"items":[{"id":"minecraft:dirt","count":3}]}` →
`aibrain spawn` → NBT `[{count: 3, id: "minecraft:dirt"}]`.

**Grenze:** Gesichert wird nur beim expliziten Remove/Spawn, nicht bei einem harten
Serverabsturz (kein Shutdown-Hook). Wer das braucht: `ServerLifecycleEvents.SERVER_STOPPING`.

**Beleg Docker (2026-12-06):** Im Docker-Server bleiben Inventar **und Tod** eines
Spielernamens auch über Container-Neustarts erhalten (`world/players/data/<uuid>.dat`).
`survival_test.py` vergibt deshalb pro Lauf einen frischen Namen und bricht ab, wenn das
Startinventar nicht leer ist. Ein toter Connector-Bot respawnt selbst (`detail:"respawned"`).

---

## 5. Connector: kein Kampf, kein Inventar, kein Crafting

**Symptom:** Nur `/state`, `/block`, `/goto`, `/move`, `/mine`, `/place`, `/chat`, `/stop`.

**Ursache:** Bewusst minimal gehalten (erster lauffähiger Prototyp).

**Nächster Schritt:** `/attack` (nächste Entity, Linksklick mit Cooldown), `/use`
(Rechtsklick auf Entity/Block), `/inventory` (Client-Inventar), `/drop`, `/equip`.
Crafting im Client ist aufwendig (Rezeptbuch-Pakete) — erst nach Kampf/Inventar.

---

## 6. Ein Client = ein JVM, hoher Verbrauch

**Symptom:** ~1,8 GB RSS pro Client, CPU-Last durch llvmpipe; mehrere Bots skalieren
linear.

**Ursache:** Echter Client rendert (Software-OpenGL). Kein Server-Player wie bei Körper A.

**Workaround:** `-Xmx2G` reicht; nicht mehr als 2–3 Clients parallel auf dieser Maschine.

**Nächster Schritt:** Prüfen, ob Rendering reduziert werden kann (kleine Auflösung,
`--width 320 --height 240`, VSync aus), GPU/VirGL auf Servern mit Grafikkarte.
Abnahme: < 1 GB RSS bei stabiler Bewegung.

---

## 7. Step-Budget zu klein

**Symptom:** Agent bricht mitten in mehrstufigen Aufgaben ab.

**Ursache:** `agent.maxSteps` Default 60; Survival braucht ~200.

**Workaround:** In `config/aibrain.json` `"maxSteps": 200` setzen.

**Nächster Schritt:** Aufgabe in Teilziele zerlegen oder Default anheben, sobald
Token-Kosten gemessen sind.

---

## 8. Pathfinding-Grenzen (Server-Mod)

**Symptom:** Bot kommt an Portalen, Lavakanten und 1-Block-Lücken nicht weiter.

**Ursache:** Einfacher A* ohne Gefahrenmodell; Portale sind keine begehbaren Knoten.

**Workaround:** `enter_portal` baut eine Ankunftsplattform und teleportiert; für Lava
manuell umleiten.

**Nächster Schritt:** Gefahrenkosten (Lava, Kaktus, Feuer), Sprung über 1-Block-Lücken,
Portalblöcke als Kanten mit Ziel-Dimension.

---

## 9. Guides nur für Vanilla

**Symptom:** `/aibrain guide <modblock>` findet nichts; der Agent rät bei Drittmods.

**Ursache:** `scripts/fetch_guides.py` lädt nur minecraft.wiki.

**Workaround:** `research`-Tools (`fetch_url`, `github_file`) für Mod-Wikis nutzen.

**Nächster Schritt:** Mod-Erkennung (`list_mods` existiert) → pro Mod eine Quelle
konfigurieren (Modrinth-Beschreibung, GitHub-Wiki/README) und cachen.

---

## 10. Labor-Läufe nicht reproduzierbar

**Symptom:** Dasselbe Szenario besteht mal und mal nicht.

**Ursache:** Die Testwelt verändert sich zwischen Läufen (Gebäude, gegrabene Löcher,
Mobs), kein frischer Seed pro Lauf.

**Workaround:** `lab.py --next` überspringt bestandene Szenarien; bei Bedarf Welt
zurücksetzen.

**Nächster Schritt:** Pro Lauf eine frische Welt aus einem Template kopieren oder
`/fill`-Reset; Seed fixieren. Abnahme: 3 Läufe hintereinander mit gleichem Ergebnis.

**Teil-Fix 2026-12-07 (OPS-6 Schritt 1, betrifft nur die Belege, nicht die Welt):** Jeder Datensatz
trägt `run_id`, `host`, `commit`; `load_runs()` sortiert nach `ts` und entdoppelt; `PROGRESS.md` ist
deterministisch. Damit sind gleiche Läufe auf zwei Rechnern unterscheidbar und mergebar — die Welt selbst
bleibt weiterhin nicht reproduzierbar.

**Teil-Fix 2026-12-07 (OPS-6 Schritt 2, betrifft nur Parallelbetrieb, nicht die Welt):** Der alte
PID-Lock (`state/lab.lock`, `/proc`-Prüfung) ist durch `scripts/serverlock.py` ersetzt — `flock` pro
Serververzeichnis, gilt auf Linux und macOS, wird vom Kernel auch nach `kill -9` freigegeben, und
`survival_test.py`/`live_test.py`/`tame_test.py`/`blaze_test.py` nehmen ihn jetzt ebenfalls. Ein zweiter
Prozess endet mit Exit 3 (`server busy: survival (pid …)`). Die Reproduzierbarkeit der *Welt* bleibt offen.

---

## 11. Whitelist ist namenssensitiv

**Symptom:** `You are not white-listed on this server!` obwohl der Name eingetragen ist.

**Ursache:** Offline-UUIDs hängen am exakten Namen; `HeadlessBot` ≠ `headlessbot`.

**Workaround:** Client mit exakt dem Namen aus `whitelist.json` starten
(`--username headlessbot`).

---

## 12. Port 8799 belegt

**Symptom:** `BindException: Address already in use` im Client-Log, API antwortet nicht.

**Ursache:** Auf dieser Maschine läuft `sqlite_web` auf 8799.

**Workaround:** `--port 18799` (aktueller Standard).

---

## 13. `quickPlayMultiplayer` wird ignoriert

**Symptom:** Client startet, joint aber nicht.

**Ursache:** 26.3 verwirft den Parameter stillschweigend (ebenso `--server`/`--port`).

**Workaround:** Auto-Connect im Mod (`-Dconnector.server=host:port`), implementiert in
`ConnectorClient.maybeAutoConnect()`.

---

## 14. Client-Assets pro Installation

**Symptom:** ~670 MB pro `connector/`-Kopie.

**Ursache:** Assets + Libraries werden pro Spike-Lauf geladen.

**Workaround:** Ein gemeinsames `connector/` für alle Sessions; nur `--port`/`--username`
variieren (geht derzeit nicht parallel, siehe #6).

**Nächster Schritt:** Asset-Ordner teilen (`--assetsDir` auf gemeinsamen Pfad).

---

## 15. Alte Welten laden gespeicherte Monster nicht

**Symptom:** `Skipping Entity with id …` im Log; Mobs fehlen.

**Ursache:** Welt aus einer älteren Version/Mod-Konstellation.

**Workaround:** Neue Welt für Mob-Tests, Entities neu spawnen.

---

## 16. `place_block` ohne Stützfläche

**Symptom:** Tool hämmert ~40 Ticks, ohne dass etwas passiert.

**Ursache:** Kein Nachbarblock als Fläche; Platzierung ist unmöglich.

**Nächster Schritt:** Vorab prüfen, ob ein Nachbar eine Fläche bietet, sonst sofort
`fail` mit klarer Meldung (Backlog #3).

---

## 17. `inventory` nach `drop` veraltet

**Symptom:** Angezeigte Mengen stimmen nach dem Ablegen nicht.

**Ursache:** Client-/Server-Inventar-Sync-Timing.

**Workaround:** Kurz warten oder `get_state` erneut abfragen.

---

## 18. Serverstart ohne `.env`

**Symptom:** `FAIL agent: no API key (set AIBRAIN_API_KEY or DEEPSEEK_API_KEY)`.

**Ursache:** Key kommt nur aus der Umgebung.

**Workaround:** `set -a && . ~/.hermes/.env && set +a` vor dem Start.

---

## 19. ViaVersion-Brücke für Protokoll-Bots

**Symptom:** 1.21.6-Bot wird von einem 26.3-Server mit ViaVersion abgelehnt
(„Outdated client! Please use 26.3").

**Ursache:** Der Status-Ping meldet 26.3; die Client-Lib bricht ab, bevor ViaVersion
übersetzen kann. Zusätzlich World-Lock-Probleme im Testserver.

**Fazit:** Protokoll-Bots sind für 26.3 keine Option (minecraft-data kennt Protokoll 777,
minecraft-protocol nicht). Nicht weiter verfolgen, solange der echte Client funktioniert.

---

## 20. ~~`shelter-night`: Bot steht nach dem Bau außerhalb der Hütte~~ — behoben 2026-12-07 (BOT-1)

**Symptom:** `shelter`-Check FAIL, z. B. `roof=closed at 96,131,-28 · above roof=open ·
walls closed 2/4 (W,E)` — Dach und zwei Wände sind da, aber die Prüfung steht am Rand
oder vor der Tür. Der Agent lief dabei in `step limit reached (200)` (Lauf 20:17).

**Ursache:** Der Check verlangt, dass der Bot **in der Hütte** steht: Dach bei `y+2`
geschlossen, `y+3` offen, mindestens 3 der 4 Nachbarzellen auf Augenhöhe (`y+1`)
geschlossen. `build_box` baut die Hülle um den Bot, aber der Bot tritt danach nicht
zuverlässig durch die Tür auf die Mittelzelle; mit `maxSteps` 200 endet der Lauf vorher.

**Behoben 2026-12-07 (BOT-1).** Vier Ursachen, nicht eine:
1. `WalkTask` verbrauchte den letzten Wegpunkt bei 0,6 Blöcken Abstand — jetzt `FINAL_ARRIVE = 0.25`
   plus `inGoalCell()`-Prüfung; wer nicht in der Zielzelle steht, bekommt `arrived:false` mit `cell`.
2. `BuildBoxTask.enterBox()` zielte auf die **Bodenschicht** (nach dem Bau solide) und lief deshalb nie;
   Ziel ist jetzt die Fußzelle der Innenzelle, und der Bot läuft auf deren Mitte (≤ 0,25).
3. Die Dachschicht wurde von innen nach außen gesetzt (Mitte zuerst, ohne Stützfläche);
   `buildOrder()` setzt den Rand zuerst und wiederholt Fehlversuche einmal.
4. `shelter-night` hatte kein Startinventar — der Lauf startete ohne Erde. Jetzt 64 Erde.

**Beleg:** drei Läufe hintereinander PASS (23:42:23, 23:42:47, 23:43:22) mit
`roof=closed · above roof=open · walls 3/4`, Endposition = Startposition (`distance 0.000`),
`placed 21`, `gaps=0`, `BuildBoxTask ok` ohne `gap(s) left`; RCON-Blockprobe
`execute if block 600 103 600 minecraft:dirt` → „The game time is …".
Das Step-Budget blieb bei 200 — die Läufe brauchten 5–7 Schritte, die alte Forderung
„≥ 250" ist damit gegenstandslos (Entscheidung BOT-7).

---

## 21. Connector landet nach Reconnect am Weltspawn

**Symptom:** Nach einem Reconnect springt `pos` von der zuletzt gelaufenen Position auf
den Weltspawn (gemessen: `[100.77,145.0,-28.5]` → `[203.58,101.0,203.94]`).

**Ursache:** Der Client tritt als neuer Spieler ein; die Position kommt vom Server-Spawn,
nicht aus einem gespeicherten Zustand. Das Mod merkt sich keine Position.

**Workaround:** Nach jedem Reconnect mit `/move` neu positionieren.

**Nächster Schritt:** Optional `lastPos` in `connector/client/config` persistieren und
nach dem Join einmal `/move` dorthin; für fremde Server nur, wenn erlaubt.

---

## 22. Remote-Körper: nur Bewegung, Abbau und Platzieren laufen remote

**Symptom:** Mit `body.mode=remote` wirken `move_to`, `mine_block`, `place_block` und
`get_state` auf den Connector-Spieler. `inventory`, `craft`, `attack` und `scan_blocks`
wirken weiter auf den lokalen Fake-Player. Jedes Aktionsergebnis bekommt außerdem
dessen Position angehängt (`AgentController.withState`). Beleg: Im Remote-Lauf
craftete der Agent Planken aus dem **lokalen** Inventar.

**Workaround:** Den Remote-Modus nur für Bewegung, Abbau und Platzieren nutzen. Für
alles andere den lokalen Körper verwenden.

**Nächster Schritt:** `inventory`, `craft` und `attack` über `BodyBackend` führen,
`withState` an den Körper delegieren. Ohne lokalen Bot darf der AgentController nicht
scheitern.

## 23. Graben ignoriert Spielerbauten und Block-Entities

**Symptom:** Server-Navigator und Connector planen Grab-Kanten durch jeden abbaubaren
Block. Eine Wand aus einem Block durch ein Haus ist billiger als ein Umweg von 10
Blöcken. Truhen (der Inhalt fällt heraus), Betten, Türen und Öfen gehören dazu.

**Workaround:** Auf geteilten Servern den Remote-Modus oder `move_to` nur in freiem
Gelände nutzen.

**Nächster Schritt:** `breakCost = -1` für Block-Entities, Betten und Türen. Optional
eine Schutzliste per Konfiguration.

---

## 24. Schleife ohne Fortschritt verbrennt LLM-Budget

**Symptom:** In der TOK-1-Baseline (E-000) verbrauchte genau ein Lauf (B2-stone-10,
Wiederholung 0) **200 LLM-Calls / 3,9 Mio Prompt-Tokens / 0,6919 USD** und förderte
keinen einzigen Stein. Der Agent wiederholte denselben fehlschlagenden Schritt, bis das
Step-Budget (200) erschöpft war. Der Median derselben Aufgabe liegt bei 17 Calls /
0,0039 USD — der Ausreißer kostet rund das **180-Fache**.

**Ursache:** Das Step-Budget zählt Schritte, nicht Fortschritt. Ein Schritt, der weder
Inventar noch Position noch Zielzustand ändert, wird trotzdem als „ein Schritt"
abgezogen und mit einem vollen LLM-Call bezahlt. Es gibt keine Erkennung für
„mehrere Runden ohne messbaren Fortschritt".

**Workaround:** Für Messläufe `--stop-after`/Step-Budget klein halten und den Bericht
über `ctrl`-Datensätze filtern; `usage.model` in `state/runs.jsonl` zeigt den Verbrauch
je Aufgabe.

**Nächster Schritt:** In TOK-3/TOK-4 einen Fortschrittszähler einführen (Inventar-Delta
+ Positions-Delta + Zielzustand); nach N Runden ohne Delta den Lauf als `no-progress`
abbrechen und die Strategie wechseln, statt weiter Calls zu verbrennen. Regressionsziel:
kein Lauf über dem 5-Fachen des Aufgaben-Medians an Calls.

---

## 25. `gather_wood` lässt hohe Stämme stehen — die Säule fehlt

**Symptom:** Bei einem 2×2-Dschungelbaum (Stamm 603–604 / 562–563, y=105…124, 20 Blöcke hoch)
meldet der Skill nach 22 gewonnenen Stämmen `floating_logs_left 104` und `failed_breaks 104`.
Die Stämme oberhalb von ~5 Blöcken über dem Boden bleiben stehen. B1-Lauf 2026-12-08 08:54
(`state/runs.jsonl`, `variant: skill`).

**Ursache:** `MineBlockTask` sucht einen Standplatz nur im Umfeld des Zielblocks (bis 4 Blöcke
tiefer, in Reichweite ab Augen). Für einen Stamm in 20 Blöcken Höhe gibt es keinen; der Story-
Schritt „Säule aus Füllmaterial" (TOK-2 Schritt 2) ist nicht implementiert. 196×
„no standable spot" im Serverlog.

**Workaround:** In Wäldern mit normalen Bäumen (Eiche, Fichte, Birke) reicht die Reichweite;
`floating_logs_left` im Ergebnis sagt ehrlich, wie viele Stämme stehen blieben.

**Nächster Schritt:** Säule aus `#aibrain:filler` (Erde/Kies/Granit/Bruchstein): springen, Block
unter sich platzieren, bis der Stamm in Reichweite ist, nach dem Fällen die Säule wieder abbauen.
Fortsetzungspunkt in `docs/stories/TOK-2-makro-skills.md` (Schritt 2b).

---

## 26. `aibrain agent` meldet idle, während ein Task läuft — `aibrain stop` bricht nichts ab

**Status: behoben 2026-12-08 (Commit `852e630`).** `agent` zeigt jetzt den `TaskManager`-Status,
`stop` meldet den Queue-Zustand und `AgentController.cancel()` räumt die Task-Kette auch bei
idlem LLM-Loop ab; `aibrain remove` cancelt vorher. Live belegt (2026-12-08 11:39, Server
`testserver-survival`): laufender `gather_wood[2/20 logs]` → `aibrain stop` → „AIBrain: Aufgabe
abgebrochen.", nach 2 s `Task idle`, `agent` → `task idle || FAIL task: cancelled || …`;
Serverlog `Skill gather_wood failed after 25055 ms: … "stopped":"cancelled"`. Neuer Unit-Test
`TaskManagerTest` (3 Fälle).

**Symptom (gemessen 2026-12-08, 10:50–11:11):** `aibrain status` zeigt
`Task gather_wood[6/46 logs, tree 596, 93, 615]`, während `aibrain agent` dreimal `AGENT idle`
ausgibt. `aibrain stop` antwortet `nichts zu stoppen.` Der Task lief danach weiter (über 20 min,
teils ohne Fortschritt) und ließ sich nur durch einen Serverneustart beenden. Ein `aibrain remove`
entfernt zwar die Entity, der Task lief nach dem Respawn weiter.

**Ursache:** `agent` las nur den LLM-Controller; `stop` und `cancel()` prüften den Controller
statt der Task-Kette, und `cancel()` kehrte bei `state == IDLE` zurück, bevor der TaskManager
geleert wurde. `remove` ließ die Task-Kette stehen.

**Behoben durch:** `TaskManager.clear()` gibt zurück, ob es Arbeit gab; `agent` druckt
`task <status>`; `stop` fragt beide Quellen; `cancel()` leert den TaskManager zuerst;
`remove` cancelt die Kette.

---

## 27. `gather_wood` beendet am Ziel und lässt den Rest als schwebende Stämme stehen

**Status 2026-12-08: teilweise behoben.** Der Skill (a) gibt stehende Stämme einmal erneut in
die Queue, damit die Säule sie jetzt erreichen kann, (b) hat einen Fortschritts-Wächter (150 s
ohne Inventar-/Abbau-Fortschritt → Baum schließen, nächster Baum), (c) zählt `trees_felled`
nur noch Bäume ohne stehengebliebene Stämme, `trees_abandoned` steht separat im JSON, und
(d) schreibt für jeden nicht erreichbaren Stamm den Grund ins Serverlog
(`GatherWoodTask no pillar for …: <Grund>`). Gemessen 2026-12-08 11:39 an einem 2×2×20-Fichten-
stamm: Säule gebaut (`columns_built 23`), 34 Stämme gefällt, dann `gave up on 31 logs` und
`trees_abandoned 1` — ehrlich, aber AC8 für Megabäume noch nicht erfüllt (siehe unten).

**Status 2026-12-08 19:00: für hohe Stämme mit Füllmaterial behoben.** Drei `tall-tree`-Läufe
(60 Minuten, 2×2×20-Fichtenstamm auf einer Plattform, 64 Erde im Startinventar) enden mit
`gained 80/10`, `floating_logs_left 0`, `failed_breaks 0`, `columns_built 13–15`,
`column_left 0`; die unabhängige Weltprobe (`fill … replace`, also kein Selbstbericht) findet
0 Stämme im Stammkasten. Zwei Ursachen waren zu beheben: (1) `MineBlockTask` lief nach jedem
gefällten Stamm zu den Drops am Boden und verließ damit die Säule — auf der Säule sammelt er
jetzt nicht mehr (`new MineBlockTask(pos, false)`), die Drops holt ein `CollectItemsTask` am
Baumende (Zwischenstand vorher: 12–13 Säulen, 3 Stämme stehen, `floating 3`); (2) die oberste
Stammreihe scheiterte mit `no path to` statt `no standable spot` und galt damit nicht als
säulenwürdig — beide Texte lösen jetzt die Säule aus.

**Offen (Wald ohne Füllmaterial):** In B1 bleiben kleine Bäume im Laubdach stehen
(2×2-Dschungelstämme: kein standfähiger Nachbar, Log `no pillar …: log is not above the bot
within 3 blocks`, `columns_built 0`). `floating_logs_left` meldet das ehrlich (18:49: 8;
18:46: 321, weil vier Basen denselben 77-Log-Riesen zählen). Nächster Schritt: den Stamm selbst
als Säulen-Standort nutzen (oben aufsetzen) oder Laub über dem Fuß abbauen; im Bench wird
`floating == 0` nur mit Füllmaterial als AC8-Assertion geprüft.

**Symptom (gemessen 2026-12-08):** Ein 2×2×20-Stamm (80 Logs) wurde von unten 8 Ebenen weit
abgebaut (32 Logs, `gained: 32` bei `count: 20`), dann stoppte der Skill korrekt am Ziel. Die
restlichen 48 Logs hatten danach keinen erreichbaren Fuß und wurden von `TreeFeller` nicht mehr
als Baum erkannt (`logs_left_total 48`, `block_probe.py`). Ein zweiter Lauf nahm sie nicht auf,
sondern sprang zwischen echten Bäumen (596→626→620→614→623) und blieb bei `77/118` stehen.

**Ursache:** (a) Ziel ist eine Stop-Bedingung, nicht ein Minimum; (b) Baum-Erkennung braucht
Blätter nahe dem *untersten* Log — nach dem Teilabbau wandert der Fuß nach oben, ohne Blätter;
(c) kein Fortschritts-Wächter: 4,5 Minuten Stillstand bei `6/26`, danach Sprünge.

**Nächster Schritt:** (1) Nach dem Teilabbau den Fuß neu bestimmen (höchstes verbleibendes Log
der Säule) und weiterfellen, bis keine Logs der Säule übrig sind; (2) Fortschritts-Wächter
(kein Log in N Ticks → Baum `gaveUp`, nächster); (3) `floating_logs_left` im Ergebnis als
Pflichtfeld und im Bench als Assertion `== 0`.

---

## 28. `WalkTask` gräbt sich in einen Schacht und kommt nicht mehr heraus (Dig-Timeout)

**Status: behoben 2026-12-08 (Commit folgt).** Der Dig-Budget folgt jetzt der Blockhärte:
`WalkTask.digBudget(hardness)` = `max(300, ceil(hardness * 100) + 20)` Ticks, gedeckelt bei 800
(unzerstörbar: 40). Kohleerz (Härte 3) bekommt 320 statt 300 Ticks, Tiefenschiefererz 470.
Der Gesamt-Timeout eines Walks rechnet mit dem Deckel pro Zelle. Unit-Test
`WalkDigBudgetTest` (4 Fälle, 141 Tests grün).

**Symptom (gemessen 2026-12-08 13:53–14:05, B1 rep 1):** Der Bot stand in einem 1×2-Schacht
auf y=82 (`617,82–83,574`), vor sich Kohleerz auf `617,82/83,573`, links/rechts/unten Stein.
Serverlog: `WalkTask failed: dig timeout at 617,83,573 … MineBlockTask failed: could not reach
block`; der Bot blieb über 10 Minuten auf derselben Position.

**Ursache:** Das feste Budget `DIG_TICKS = 300` entspricht exakt der Hand-Abbauzeit von Kohleerz
(Härte 3 → 3 × 5 s = 15 s = 300 Ticks). Der Abbau endete damit einen Tick vor dem Durchbruch, und
weil das Erz der einzige Ausgang des Schachts war, galt jeder weitere Weg als “dig timeout”.

**Nächster Schritt (offen, eigenes Ticket):** Warum grub der Navigator überhaupt senkrecht in den
Untergrund? Ein guter Spieler legt keinen Schacht ohne Ausgang an; die Pfadwahl sollte Abwärts-
Grabungen ohne seitliche Öffnung meiden.

## 29. Reflex-FIGHT am Plattformrand: Mob hinter der Kante ist nicht erreichbar

**Symptom:** Im ersten `wood-under-attack`-Lauf (19:28, 10×10-Plattform) schlug der Bot den Zombie
dreimal, der Rückstoß schob ihn über die Kante. `AttackTask` brach mit
`no path from 642,120,564 to target at 645,120,566 … no legal move reaches it` ab, der Mob stand
mit 1,5 HP außerhalb; ein zweiter Reflex tötete ihn erst nach dem nächsten Scan.

**Ursache:** Der A*-Navigator plant keine Kante zu einer Zelle ohne Boden (Known Issue #8); der Mob
stand bereits jenseits der Plattformkante. Kein Reflex-Fehler, sondern die Grenze des Wegfinders.

**Workaround:** Größere Arena (14×14) im Szenario; danach 2/2 weitere Läufe ohne `no path`, Mob tot.

**Nächster Schritt:** BOT-4/BOT-6 (Gefahren- und Kantenpfade) oder `AttackTask` bekommt einen
 kurzen Abstieg (max. 3 Blöcke) für Ziele direkt unter der Kante.

## 30. Die Bench-Welt ist um die Startpunkte leer gefällt — Serien messen den Weltzustand

**Symptom:** `bench.py --task B1-wood-10 --reps 20 --variant skill --resume` (2026-12-09 00:00):
rep 10–12 PASS (291/174/233 s, `gained 29/13/13`), rep 13 **FAIL** mit
`stopped:"no_source"`, `error:"no natural tree within 96 blocks of 605, 102, 579"`, `gained 2`.
Vorher an diesem Tag u. a. B7 rep 8 (`trees_abandoned 32`, `floating_logs_left 439`) — dieselbe
Ursache: rund um die Startpunkte steht kein natürlicher Baum mehr.

**Ursache:** `bench.py` läuft ohne `--reset template` (`--reset none` ist Default, OPS-1 fehlt) auf
derselben Survival-Welt; alle B1/B7-Läufe des Tages haben den Wald an den 12 rotierenden
Startpunkten abgeholzt. Die Wiederbewaldung fehlt, also hängt das Ergebnis vom Vortag ab — genau
das, was TOK-1 bei der Baseline (90 %) noch nicht sah.

**Workaround:** Vor Serien die Startpunkte prüfen (`/aibrain tool gather_wood` liefert `no_source`)
oder weiter entfernte Startpunkte nutzen; für Einzelbelege reicht ein frischer Punkt.

**Nächster Schritt:** OPS-1 (Template-Reset je Lauf) umsetzen oder `bench.py --reset` um ein
Nachpflanzen (`/place`-Setzlinge + `bone_meal`, dokumentiert) erweitern. Serien-ACs (TOK-3 AC6,
TOK-2 10er-Läufe) sind ohne reproduzierbare Welt nicht ehrlich messbar.

## 31. Zweiter Server im Web-Einstieg: Port 18799 doppelt belegt — behoben (2026-12-10)

**Behoben 2026-12-10 20:15.** Zwei Änderungen, beide live gefahren:

1. `web/src/lib/client-port.ts` (`portFree`, `pickFreePort`): ein Spawn bekommt den ersten freien
   Port ab `18799+1`, geprüft per echtem Binden auf 127.0.0.1. Der Dienst-Client behält 18799.
2. `/api/agent/start` merkt sich `mode: "service" | "spawn"` im Lauf und beendet den Vorlauf nur
   noch, wenn er selbst gespawnt wurde — vorher killte die Route den systemd-MainPID des Dienstes,
   worauf systemd ihn neu startete, während der neue Client auf denselben Port wollte.
   `scripts/launch_fabric.py` prüft den Port vor dem Java-Start und bricht mit einem lesbaren Satz ab,
   statt tief im Spielstart zu sterben.
3. Regression der Gegenrichtung: `mc.kai.gg` + `SuperAnii` nimmt weiter den Dienst-Zweig
   (`mode: "service"`, Port 18799, `systemctl restart`).

**Live-Beleg (Produktion `:3101`, Dienst lief durchgehend auf 18799):** `POST /api/agent/start`
mit `127.0.0.1:25567` → **200**, `port: 18800`, `mode: spawn`; der gespawnte Client band 18800
(`/state` antwortete), der Dienst blieb auf 18799 mit **unveränderter PID 1262116**. Zweiter Start
mit `127.0.0.1:25568`, während 18800 noch belegt war → **18801**, Client band 18801 (`/state`),
kein Fehler im Spiel-Log. Danach `mc.kai.gg` → `mode: service`, 18799 wieder belegt,
`aibrain-client.service` active. 193 Vitest (5 neu: `portFree`, Vorrang des Dienst-Ports, zwei
Starts hintereinander, kein freier Port), `tsc`/ESLint 0, `deploy_web.sh` grün (Smoke 8/8,
`/connect` 307); Einstieg unverändert zwei Eingaben, 0 4xx, 0 Console-Fehler, 1440 `1440/1440`,
390 `390/390` (`docs/web/issue31-entry-{1440,390}.png`).

**Symptom (im Codepfad gesehen, 2026-12-10, damals nicht live gefahren):** `/api/agent/start` mit einer Adresse
≠ `mc.kai.gg` (oder einem anderen Account als `SuperAnii`) nimmt den Dienst-Zweig nicht, sondern spawnt
`scripts/launch_fabric.py --port 18799`. Der Dienst `aibrain-client.service` hält diesen Port bereits
(Java-Client, `-Dconnector.port=18799`); `launch_fabric.py` prüft die Belegung nicht. Gleichzeitig beendet
die Route den Vorlauf über `previous.pid` — das ist der MainPID von `xvfb-run`, nicht zwingend der
Java-Client; systemd startet den Dienst derweil neu.

**Ursache:** ein einziger Port für „den Dienst-Client" und „einen pro Auftrag gestarteten Client".

**Workaround (entfällt):** war „nur `mc.kai.gg` starten oder den Dienst vorher stoppen“. Nicht mehr nötig.

**Test:** `web/src/lib/__tests__/client-port.test.ts` (belegter Dienst-Port wird übersprungen, zwei
Starts hintereinander bekommen verschiedene Ports) plus der Live-Lauf oben mit zwei Adressen nacheinander.
