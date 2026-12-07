# OPS-1 · Reproduzierbare Labor-Läufe (frische Welt, fester Seed, Template-Reset)

| Feld | Wert |
|---|---|
| **Epic** | OPS – Labor, Tests und Betrieb |
| **Priorität** | P1 |
| **Horizont** | H1 |
| **Aufwand** | L (3–5 Tage) |
| **Abhängig von** | OPS-6 (Lab-Lock auch für `survival_test.py`, sonst setzt ein Reset die Welt unter einem laufenden Test zurück); hilfreich: BOT-Story zu Backlog #14 (`aibrain remove` lässt die Entity in der Welt) (?) |
| **Quelle** | TODO P1-5, KNOWN_ISSUES #10, BACKLOG #7 (auch #13, #15, LEARNINGS 2026-12-07 „Spawn fiel in einen alten Schacht") |
| **Status** | offen |

## User Story
Als Entwickler des Labors möchte ich, dass jeder Labor-Lauf auf einer definierten, frischen Welt mit festem Seed, fester Spawn-Position und definiertem Inventar startet, damit ein PASS oder FAIL etwas über den Agenten aussagt und nicht über die Spuren früherer Läufe.

## Ausgangslage (Ist-Zustand)
- **Welt wird nie zurückgesetzt.** `scripts/lab.py::run_scenario()` spielt alle Szenarien auf derselben Welt: `mcenv.server_dir()` → `testserver-survival/world` (Linux-Cron) bzw. `docker/mc-data/world` (Mac, 28 MB). Gebäude, Löcher, Fackeln und abgeworfene Items bleiben liegen.
- **Kein fester Seed.** `docker/mc-data/server.properties` enthält `level-seed=` (leer → zufällig); `docker-compose.yml` setzt kein `SEED`. Linux- und Mac-Labor spielen deshalb auf verschiedenen Welten, ihre Ergebnisse in `state/runs.jsonl` sind nicht vergleichbar.
- **Belege für Weltzustand als Fehlerquelle:**
  - KNOWN_ISSUES #10: „Dasselbe Szenario besteht mal und mal nicht", Ursache Weltzustand.
  - BACKLOG #7: ein Lauf startete mit `Restored 8 inventory stacks`, ein anderer leer.
  - LEARNINGS 2026-12-07 „Spawn fiel in einen alten Schacht; der 1-Block-Aufstieg war unbaubar": ein Schacht aus einem früheren Lauf bestimmte den nächsten.
  - LEARNINGS 2026-12-06 „Ein Erdloch erfüllte die Unterschlupf-Prüfung (PASS 07:41)".
  - KNOWN_ISSUES #15: gespeicherte Monster alter Welten laden nicht („Skipping Entity with id …").
- **Teil-Resets existieren schon:** `shelter-night` hat `setup` mit zwei `/fill`-Befehlen um den Bot; `reset_inventory()` überschreibt `config/aibrain/AIBrain-inventory.json` (Backlog #13); `cmd("difficulty peaceful")` vor jedem Lauf. Das deckt weder Terrain noch Entities, Tageszeit, Wetter oder Spielerdaten (`world/players/data/<uuid>.dat`, LEARNINGS „Spielerdaten überleben den Serverneustart") ab.
- **Prompt-Zustand wandert mit.** `config/aibrain/skills/*.json` und `config/aibrain/memory.json` im Serververzeichnis wachsen über Läufe; `SkillStore.promptBlock(task)` hängt sie an den Systemprompt (`AgentController.submit`). Zwei Läufe mit gleichem Weltstart haben also nicht denselben Prompt.
- **Datensatz sagt nicht, worauf gemessen wurde.** Ein Lab-Record enthält `id, ts, passed, checks, agent, inventory, inventory_start, start_inventory_reset, position, start, steps, first_craft_step`, aber weder Seed, Welt, Commit, Modell noch Skill-Stand.
- **LLM ist nicht deterministisch:** `LlmClient.chat` sendet `temperature` aus `aibrain.json` (Default 0.2).

## Ziel (Soll-Zustand)
- Vor jedem Szenario wird die Welt aus einem **Template** wiederhergestellt (Server stoppen → `world/` ersetzen → Server starten). Das Template entsteht aus einem **festen Seed** und einer Manifest-Datei im Repo, sodass Linux und Mac dieselbe Startwelt erzeugen.
- Startinventar, Spawn-Position, Tageszeit, Wetter, Schwierigkeit und Gamerules sind je Lauf definiert und per RCON nachgeprüft, **bevor** der Task startet.
- Jeder Datensatz in `state/runs.jsonl` nennt `world_template`, `seed`, `world_reset`, `start_probe_ok`, `commit`, `model`, `temperature`, `skills_hash`.
- `--reset none` erhält das alte Verhalten (für schnelle Iteration am Schreibtisch).
- `--repeat N` spielt dasselbe Szenario N-mal hintereinander, jeweils mit Reset.

## Umsetzung
1. **Manifest anlegen:** `config/lab/worlds.json` (versioniert, klein):
   ```json
   {
     "default": "lab-v1",
     "templates": {
       "lab-v1": {
         "seed": "4242",
         "mc_version": "26.3",
         "level_type": "minecraft:normal",
         "spawn": [0, 0, 0],
         "pregen_radius_chunks": 8,
         "gamerules": {"spawnRadius": 0},
         "probes": [
           {"pos": [0, 0, 0], "block": "minecraft:grass_block"}
         ]
       }
     }
   }
   ```
   `spawn` und `probes` werden beim ersten `create` ermittelt und eingetragen (Schritt 2). Seed-Wahl: ein Seed mit Wald, Wasser, Stein an der Oberfläche und flachem Spawn, damit alle 9 Szenarien (`wood-to-sword` … `farm-wheat`) Material in Reichweite haben (?, Kandidat in einem Vorlauf ermitteln).
2. **Neues Skript `scripts/world_template.py`** (argparse, nur Standardbibliothek):
   - `create --name lab-v1 [--seed 4242]`: Server stoppen (`mcenv.stop_server()`), `SERVER_DIR/world` nach `SERVER_DIR/world.bak-<ts>` verschieben, Seed setzen (lokal: `level-seed=` in `server.properties`; Docker: `SEED` aus `.env`, siehe Schritt 5), Server starten, auf `online()` warten, Spawn-Chunks laden (`forceload add` um den Spawn, Radius aus Manifest, danach `forceload remove all`), `setworldspawn` auf den ermittelten Spawn, `save-all flush`, Server stoppen, `SERVER_DIR/world` nach `.local/worlds/<name>/world/` kopieren (`.local/` ist bereits gitignored), dabei `world/players/` **nicht** mitkopieren. Danach Probes ermitteln: 8 Oberflächenblöcke rund um den Spawn per `execute if block` festhalten und ins Manifest schreiben.
   - `restore --name lab-v1`: Server stoppen, `SERVER_DIR/world` löschen, Template kopieren (`shutil.copytree`), `world/players/` leer anlegen, Server starten.
   - `verify --name lab-v1`: per RCON `seed` (Antwort `Seed: [4242]`) und alle Probes prüfen; Exit 0/1.
3. **`scripts/mcenv.py` erweitern:**
   - `stop_server(timeout=90) -> None`: Docker: `docker compose stop -t 60 mc`; lokal: RCON `stop`, dann warten, bis `online()` False ist; Timeout → `RuntimeError`.
   - `world_dir() -> Path`: `server_dir() / "world"` (Name aus `level-name` in `server.properties`, Default `world`).
   - `template_dir(name) -> Path`: `ROOT / ".local" / "worlds" / name`.
4. **`scripts/lab.py` erweitern:**
   - Neue Argumente: `--reset {template,none}` (Default aus `AIBRAIN_LAB_RESET`, sonst `template`), `--template NAME` (Default `worlds.json.default`), `--repeat N` (Default 1).
   - In `run_scenario()` vor `ensure_server()`: bei `reset == "template"` `world_template.restore(name)`; schlägt das fehl → Datensatz mit `"infra": "world reset failed: <Grund>"` schreiben, Lauf abbrechen.
   - Spielerdaten des Bots: nach Restore existiert keine `<uuid>.dat`; `config/aibrain/AIBrain-inventory.json` immer neu schreiben – mit `scenario["start_inventory"]` oder leer (`{"items": []}`). Damit gilt Backlog #13 für **alle** Szenarien.
   - Standard-Setup für jeden Lauf nach dem Spawn: `difficulty peaceful` (bestehend), `time set day`, `weather clear 999999`, `kill @e[type=minecraft:item]`, danach Szenario-`setup`.
   - **Startprobe** vor dem Task: `seed`, Manifest-Probes, `inventory()` == Startinventar, `position()` innerhalb 2 Blöcke um `spawn`. Ergebnis als `start_probe_ok` und `start_probe` (Liste der Abweichungen) in den Datensatz. Bei `start_probe_ok == false` → `"invalid": "start state differs: …"` (zählt nach `scenario_status()` nicht).
   - Datensatz um folgende Felder erweitern:
     ```json
     {"world_template": "lab-v1", "seed": "4242", "world_reset": "template",
      "start_probe_ok": true, "commit": "b4e4f0f", "dirty": false,
      "model": "deepseek-chat", "temperature": 0.2, "skills_hash": "sha256:…"}
     ```
     `commit`/`dirty` aus `git rev-parse --short HEAD` und `git status --porcelain`; `model`/`temperature` aus `SERVER_DIR/config/aibrain.json` (`llm.model`, `llm.temperature`); `skills_hash` = SHA-256 über sortierte Dateinamen + Inhalte von `SERVER_DIR/config/aibrain/skills/*.json` und `memory.json`.
   - `--repeat N`: Schleife um `run_scenario()`, Lock (`acquire_run_lock`) einmal für alle N Läufe; am Ende Zusammenfassung `verdicts: PASS, PASS, FAIL`.
5. **Docker:** in `docker-compose.yml` beim Dienst `mc` `SEED: ${AIBRAIN_SEED:-}` und `LEVEL: world` ergänzen; `.env.example` um `AIBRAIN_SEED=4242`, `AIBRAIN_LAB_RESET=template` erweitern. Hinweis: Das itzg-Image wertet `SEED` nur beim Erzeugen einer neuen Welt aus (?) – deshalb setzt `create` den Seed, `restore` kopiert nur.
6. **Skills im Lab:** Neue Option `--skills {live,repo}`. `live` (Default) lässt den Stand wie er ist und protokolliert nur `skills_hash`. `repo` kopiert vor dem Lauf `config/aibrain/skills/*.json` aus dem Repo nach `SERVER_DIR/config/aibrain/skills/` und leert `memory.json`; damit sind Vergleichsläufe (OPS-5) prompt-gleich.
7. **`.gitignore`:** nichts Neues nötig (`.local/` ist ignoriert); `config/lab/worlds.json` wird versioniert.
8. **Doku:** HANDOVER §4 D um `python3 scripts/world_template.py create --name lab-v1` ergänzen; KNOWN_ISSUES #10 und BACKLOG #7 auf „erledigt" mit Beleg setzen.

## Akzeptanzkriterien
- [ ] AC1 `python3 scripts/world_template.py create --name lab-v1 --seed 4242` endet mit Exit 0; `.local/worlds/lab-v1/world/level.dat` existiert; `world/players/` fehlt im Template; `config/lab/worlds.json` enthält `spawn` und ≥ 8 `probes`.
- [ ] AC2 Nach `restore` liefert `python3 scripts/rcon.py "seed"` `Seed: [4242]`, und `world_template.py verify --name lab-v1` endet mit Exit 0.
- [ ] AC3 Markerprobe: nach Lauf 1 `rcon.py "setblock <probe> minecraft:gold_block"`; nach Restore für Lauf 2 liefert `execute if block <probe> minecraft:gold_block run time query gametime` **keine** „game time"-Antwort.
- [ ] AC4 Jeder neue Datensatz in `state/runs.jsonl` enthält `world_template`, `seed`, `world_reset`, `start_probe_ok`, `commit`, `model`, `temperature`, `skills_hash` (Prüfung: `python3 -c` über die letzte Zeile).
- [ ] AC5 `python3 scripts/lab.py --id wooden-pickaxe-stone --repeat 3` erzeugt drei Datensätze mit `start_probe_ok: true`, identischem `inventory_start` und identischer `start`-Position (±0,5 Block); bei `llm.temperature = 0` sind alle drei Urteile gleich (TODO-P1-5-AC). Weichen die Urteile trotz gleicher Startprobe ab, ist das als Agent-Varianz im Lauf dokumentiert (?).
- [ ] AC6 `--reset none` lässt `world/` unangetastet (mtime von `world/level.dat` unverändert) und schreibt `world_reset: "none"`.
- [ ] AC7 Schlägt der Restore fehl (Test: Template-Verzeichnis umbenennen), entsteht genau ein Datensatz mit `infra: "world reset failed: …"` und `lab.py` endet mit Exit 0, `docs/PROGRESS.md` zeigt ihn als `INFRA`.

## Testplan
- **Unit:** `scripts/test_world_template.py` (unittest, wie `test_mcenv.py`): `restore` auf einem `tempfile`-Serververzeichnis mit Fake-Template (kopiert, `players/` leer, alte Datei weg); Manifest-Parser; `skills_hash` stabil bei gleicher Eingabe, anders bei geänderter Datei. `mcenv.stop_server` mit `mock.patch` auf `subprocess.run`/`online`. Voraussetzung: `lab.py` darf beim Import nicht mehr `rcon_settings()` aufrufen (siehe OPS-2, Schritt „import-sicher").
- **Live:** auf Mac (Docker) und Linux (`testserver-survival`) je einmal: `create` → `verify` → AC3-Markerprobe → `lab.py --id wooden-pickaxe-stone --repeat 3`. Erwartet: drei Datensätze, gleiche Startprobe; Dauer des Restores im Log (Ziel < 120 s inkl. Serverstart).

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A Template-Kopie bei gestopptem Server (empfohlen) | Vollständig frisch: Terrain, Entities, Spielerdaten, Block-Entities; plattformunabhängig (Dateikopie); einfach zu prüfen | Serverneustart je Lauf (~30–90 s, Docker auf Mac unter Rosetta evtl. länger (?)); Connector verliert die Verbindung | Standard für Cron-Läufe (ein Lauf pro Stunde, Neustart fällt nicht ins Gewicht) |
| B `/fill`-/`/clone`-Reset einer Arena ohne Neustart | Sekunden statt Minuten; Server bleibt oben | Nur Blöcke im Bereich; Entities, Items, Spielerdaten, Chunks außerhalb bleiben; `/fill` hat ein Blocklimit pro Befehl (32 768 bzw. Gamerule (?)); Szenarien wandern aus der Arena | Später für schnelle Mikroszenarien (`shelter-night` macht es heute schon so) |
| C Docker-Volume- bzw. Dateisystem-Snapshot (btrfs/ZFS/APFS-Clone, `docker run … tar`) | Sehr schneller Restore großer Welten | Plattformabhängig; `docker/mc-data` ist ein Bind-Mount, kein Named Volume; auf Mac kein btrfs | Wenn die Welt > 1 GB wird |
| D Welt je Lauf löschen und aus Seed neu generieren | Kein Template nötig | Weltgenerierung dauert; Strukturen/Mob-Spawns trotzdem zufällig; Spawnsuche variiert (?) | Nur zur Template-Erzeugung (Schritt 2) |

**Was wäre, wenn …**
- … Minecraft auf 26.4 aktualisiert wird → `mc_version` im Manifest passt nicht zu `gradle.properties minecraft_version` → `restore` bricht mit „template lab-v1 is for 26.3, server runs 26.4 – run create" ab, Datensatz `infra`.
- … der Server nicht innerhalb von 90 s stoppt → Docker: `docker compose kill mc`; lokal: PID aus `ps` beenden. Die Welt wird ohnehin ersetzt, Datenverlust ist egal; Datensatz vermerkt `stop: killed`.
- … ein Mensch gerade zuschaut (eigener Launcher) → 30 s vor dem Stopp `say [lab] Welt-Reset in 30 s`; der Zuschauer wird gekickt. Dokumentieren in HANDOVER.
- … der Connector (Körper B, `body.mode=remote`) läuft → er verliert die Verbindung und landet nach Reconnect am Weltspawn (KNOWN_ISSUES #21) – das ist nach einem Reset sogar gewünscht; `lab.py` wartet zusätzlich auf `curl :18799/state` → `inGame:true`, sonst `infra`.
- … Mob-Szenarien trotzdem schwanken (zufälliger Spawn) → im Datensatz `mob_count_at_start` messen (`execute if entity @e[type=zombie,distance=..48]`); optional Szenario-Schlüssel `"mobs": "fixed"` mit `summon` an festen Koordinaten – das ändert die Bedeutung des Szenarios, deshalb nur nach Entscheidung des Projektinhabers.
- … die Platte voll ist / Kopie scheitert → `restore` hinterlässt `world/` nicht halb: erst nach `world.new/` kopieren, dann atomar umbenennen.

## Risiken und offene Fragen
- Gleiche Startwelt heißt nicht gleiches Urteil: das LLM bleibt nicht deterministisch. Soll der Cron für Messläufe `temperature 0` nutzen (?) – das ändert das Verhalten gegenüber dem Spielbetrieb.
- Sollen gelernte Skills im Cron-Lauf `live` bleiben (Selbstverbesserung) oder `repo` (Vergleichbarkeit)? Vorschlag: Cron `live`, Bestenliste (OPS-5) `repo`.
- Gamerule-Namen haben sich in jüngeren Versionen geändert (?) – vor dem Eintragen in `worlds.json` mit `gamerule` ohne Argument gegen 26.3 prüfen.
- `aibrain remove` lässt laut Backlog #14 eine Phantom-Entity zurück; nach einem Weltreset ist sie weg, aber ohne Reset (`--reset none`) bleibt das Problem.

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
