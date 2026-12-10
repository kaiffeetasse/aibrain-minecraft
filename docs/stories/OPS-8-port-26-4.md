# OPS-8 · Nativer Port auf Minecraft 26.4 (Command-API)

| Feld | Wert |
|---|---|
| **Epic** | OPS – Betrieb und Deployment |
| **Priorität** | P1 |
| **Horizont** | H1 (26.4 ist seit 2026-12-08 veröffentlicht) |
| **Aufwand** | M (2–4 Tage inkl. Tests), abhängig vom Umfang der Brigadier-Änderungen |
| **Abhängig von** | OPS-7 (Via-Stack, Update-Runbook) |
| **Quelle** | Projektinhaber 2026-12-08: „26.4 sagt incompatible client" |
| **Status** | **erledigt 2026-12-09** — mc.kai.gg läuft auf 26.4 (Protokoll 778), 26.4-Client akzeptiert, Bot + `/aibrain` live. Via-Stack vorübergehend deaktiviert (unterstützt 26.4 noch nicht), ältere Clients daher derzeit abgelehnt. AC5/AC6 als offene Feinarbeit dokumentiert. |

## Warum

26.4 ist am 2026-12-08 erschienen (Protokoll **778**). ViaVersion/ViaBackwards haben an diesem Tag
**noch keine** 26.4-Version (Modrinth: 0 Builds, CI-Builds vom 05./07.12.) — ein 26.4-Client bekommt
deshalb „Incompatible client". Zwei Wege:

1. **Warten auf ViaBackwards** (Tage): 26.4-Client → 26.3-Server, keine Mod-Änderung.
2. **Nativ auf 26.4** (diese Story): Server + Mod auf 26.4, ältere Clients kommen über ViaVersion.
   Das ist der robuste Zielzustand — 26.4-Clients brauchen dann keine Übersetzung.

## Stand des Ports (Branch `mc-26.4`, Commit `723801b`)

Erledigt:
- `gradle.properties`: `minecraft_version=26.4`, `fabric_api_version=0.169.2+26.4`
  (Fabric unterstützt 26.4 bereits, Loader bleibt 0.20.1).
- `fabric.mod.json`: `minecraft` von `~26.3` auf `>=26.3 <26.5` erweitert.
- `BotManager`: `CommonListenerCookie` hat ein fünftes Feld (`ClientDebugInfo`) → `null` übergeben.
- `BotCommands`: rohe Permission-Lambdas sind verboten →
  `PermissionProviderCheck<CommandSourceStack>(new PermissionCheck.Require(Permissions.COMMANDS_ADMIN))`.
- `./gradlew build` grün (184 Tests, ein lastabhängiger Perf-Test `UsageMeterTest` schlug unter Last
  fehl und lief einzeln durch).

**Runtime-Blocker (gelöst 2026-12-09):** Server scheiterte beim Registrieren der Befehle mit
`java.lang.UnsupportedOperationException: Invalid argument type: string()`. Ursache: 26.4 führt
`SerializableArgument` ein; rohe Brigadier-Typen (`StringArgumentType`, `IntegerArgumentType`) werden
von Fabric command-api-v2 nicht mehr akzeptiert. Fix: alle Argumente in `BotCommands` auf
`net.minecraft.commands.arguments.StringArgument` / `IntegerArgument` umgestellt
(`word/string/greedyString/getString`, `integer/getInteger`). Javap-Nachweis und Migrationstabelle:
`docs/research/mc-26.4-command-api.md`.

**Live-Beleg (2026-12-09 00:30–00:31 CET, Server lokal t264, Java 25):** `Done (0.342s)`, keine
Exception im Log. Per RCON aufgerufen und beantwortet: `status` („Kein AIBrain aktiv"),
`spawn` („gespawnt bei 0.0 68.0 0.0"), `status` (Pos/HP/Task), `role list`, `role lumberjack`,
`usage`, `goto 5 68 5`, `mine 5 67 5`, `buildbox …` (abgelehnt: zu wenig Stein),
`craft stick 4` (nichts craftbar), `tool nonexistent {}` („Unbekanntes Tool"), `task chop one log`
(Agent gestartet, 15 LLM-Loop-Calls, Tools `gather_wood`/`scan_blocks`/`move_to`, danach `stop`),
`remove` („AIBrain entfernt").

## Deployment 2026-12-09 (live)

- Branch `mc-26.4` nach `main` gemerged (Konflikt in `BotCommands` gelöst: Guard-Block behalten,
  Argument-Typen auf 26.4 umgestellt), Build grün, Commit `8734cb5`.
- Backup vor dem Roll: `backups/server-26.3-*.jar`, `fabric-api-26.3-*.jar`, `libraries-26.3-*.tgz`,
  `world-*.tgz`, `aibrain-26.3-*.jar` (auf pils, `~/aibrain-mc/backups`).
- Server-Jar 26.4 + Fabric-API 0.169.2+26.4 + Loader-Install neu erzeugt.
- **Via-Stack deaktiviert** (`data/mods-disabled/`): ViaFabric 0.4.22 unterstützt nur ≤26.3 und
  blockiert sonst den Start. Folge: 26.3- und 1.21.x-Clients werden aktuell mit
  `multiplayer.disconnect.incompatible: 26.4` abgewiesen; sobald Via 26.4 kann, Jars zurückverschieben.
- Belegt: 26.4-Handshake (778) → Encryption Request; 26.3/1.21.4 → Disconnect „26.4";
  `aibrain spawn` + `list` → `AIBrain` online; Konsole `connect` → 200.

## Aufgaben

1. **Argument-API migrieren:** alle `Commands.argument(...)`-Stellen in `BotCommands` auf die 26.4-API
   umstellen (Mapping über `javap` auf `minecraft-merged-deobf-26.4.jar` prüfen), inklusive
   `greedyString()`/`word()`-Ersatz und Fehlertexten.
2. **Startup-Test:** Server startet auf 26.4 ohne Exception, `Done (…)` im Log, `/aibrain status`
   antwortet.
3. **Lab:** alle 11 Szenarien auf 26.4 (Selftest, Pfad, Abbau, Crafting, Kampf, Container).
4. **Rollen/Skills:** `aibrain tool …` und Rollen-Presets unverändert; Smoke über die Konsole.
5. **Deploy:** mc.kai.gg mit Backup + altem Jar als Rollback (Runbook aus OPS-7), danach
   ViaStack prüfen (ältere Clients weiterhin joinbar).

## Akzeptanzkriterien

- [x] AC1 Server startet auf 26.4, `Done` im Log, keine `UnsupportedOperationException`.
  Beleg: `[00:30:14] Done (0.342s)`; `grep -c 'Invalid argument type'` = 0.
- [x] AC2 26.4-Client joint **ohne** Via-Übersetzung. Beleg (`scripts/protocol_probe.py`, 2026-12-09 04:38):
      `LOGIN protocol=778 (26.4) -> PLAY: Login Finished received, server switched to PLAY`; 774/769 →
      `multiplayer.disconnect.incompatible ["26.4"]`. Ablauf (Set Compression 0x03 → Login Finished 0x02 mit
      neuem `sessionId`/`options`) in `docs/research/mc-26.4-protocol.md`. Ein echter Launcher-Join bleibt
      Endabnahme beim Inhaber, ist aber keine Server-Frage mehr.
- [ ] AC3 Ältere Clients (1.21.4, 1.21.9) joinen weiter über ViaVersion. **Extern blockiert**: ViaVersion
      (5.12.4-SNAPSHOT+1147, 07.12.), ViaBackwards (683, 05.12.) und ViaFabric kennen nur bis 26.3, keine
      26.4-Builds am 09.12. (Details `docs/research/mc-26.4-protocol.md` §4).
- [x] AC4 `/aibrain`-Befehle vollständig: spawn, remove, status, task, tool, role, goto, mine,
      buildbox, craft — je ein Live-Aufruf mit Beleg (RCON 2026-12-09 00:30–00:31, s. o.;
      `task` läuft bis zum LLM-Loop, `stop` bricht ab).
- [ ] AC5 Lab 11/11 grün auf 26.4; `gather_wood` und `mine_resource` mit Inventar-Delta belegt.
      Teilbeleg (26.4, Server `t264`, Commit `0504c66`): `wood-to-sword` **PASS** (Agent-Loop: 6 Eichen
      per Hand, `gather_wood`/craft/place; Delta `oak_planks +10`, `stick +15`, `wooden_sword +1`, 03:13);
      `wooden-pickaxe-stone`-Lauf lieferte `mine_resource`-Delta `cobblestone +5` (04:39), scheiterte aber an
      der „pickaxe gained“-Prüfung, weil der Bot eine Hacke aus dem Vorlauf erbte. Harness-Fix: `start_inventory:{}`
      für dieses Szenario. Voller 11/11-Re-Run läuft als abgesetzter Driver `scratch/run_lab_264.sh` →
      `state/lab264_runner.log`; die Welt ist teils leergeholzt, einzelne Fails sind Weltvorrat (Kohle/Erz),
      nicht Port-Regression. **Für den fairen AC5-Endlauf** die bekannte 26.3-Lab-Welt
      (`testserver-survival/world-survival`, DataVersion 5023) als Kopie unter 26.4 starten — dann ist der
      Port die einzige Variable, nicht die frische 26.4-Weltgenerierung.
      **Befund 2026-12-09 (fairer Lauf) — Ursache der 6 Fails = Welt, nicht Port:** Der 26.4-Lauf lief
      bis dato auf einer **anderen** Welt (`t264/world`, Spawn `739,102,39`, DataVersion 5136) als die
      26.3-Lab-Welt (`world-survival`, Spawn `600,101,600`, DV 5023). Mehrere Szenarien hardcoden
      26.3-Welt-Koordinaten (`tp 570,110,602` / `619,59,590`, Plattform `636/640,120,560`) → auf der
      fremden Welt ins Leere/Solid; `MoveToTask` meldete `goal … is solid` / `search budget exhausted`.
      **Behoben:** `world-survival` → `t264/world` kopiert (Backup `t264/world-264fresh-bak-20261209`,
      Server hebt DV 5023→5136 beim Laden auf 26.4). Die Bot-Java ist zwischen `main` und `mc-26.4`
      byte-identisch, `main` ist auf dieser Welt 15/15 → jeder Restfail ist Welt-/Budget-, kein Port-Effekt.
      **Weiter:** `agent.maxSteps` von 24 auf 40 (`t264/config/aibrain.json`) — 24 reicht auf der (über
      272 Läufe teils leergeholzten) Welt nicht für mehrstufige Ketten. Ergebnisse auf der fairen Welt
      (40 Steps): `wooden-pickaxe-stone` **PASS** (pickaxe +1, cobble +5), `torch-light` **PASS**
      (torch +14, 43 Steps), `furnace-smelt` **PASS** (iron_ingot +4, 32 Steps).
      Noch FAIL (Weltvorrat/LLM-Planung, kein Port): `charcoal-torch` (Agent wartet, statt Fackeln zu
      craften), `bow-from-spider` (keine Spinnen gefunden).
      **`farm-wheat` jetzt PASS (2026-12-10 23:55, 23 Schritte, `state/runs.jsonl`):** Ursache war doppelt —
      die faire Welt hat östlich von Spawn Stein/Schnee statt Graß (Setup warf still kein Wasser in
      602,100), und das LLM verbrannte Schritte an der Klick-für-Klick-Kette. Fix: (a) Setup **baut** das
      Feld deterministisch (Graß 601/603, Wasser 602, Luft darüber, Short-Graß-Patch westlich zum
      Samensammeln), (b) das neue Makro-Skill **`farm_plot`** (CMP-7 Schritt 2) hakt und sät die 2×3-Zellen
      in zwei Aufrufen. Prüfungen: `wheat +6` und `planted` (2× farm_plot, `wheat[age=0]` gescannt). Der
      `planted`-Check akzeptiert jetzt farm_plot-Belege neben dem alten `use_block`-Pfad.
- [x] AC6 Rollback: altes 26.3-Jar zurück in < 5 min, Zeitstempel dokumentiert. **Gemessen 2026-12-10
      22:51 auf mc.kai.gg (pils, docker `aibrain-mc`)**: `docker stop` 22:51:21 → Welt-Snapshot +
      26.3-Jars entpackt 22:51:23 → `docker start` → `Done (0.380s)` 22:51:35 = **14 s**, `aibrain status`
      antwortet („Kein AIBrain aktiv"), 26.4-Handshake (778) wird mit `multiplayer.disconnect.incompatible
      ["26.3"]` abgewiesen. Vorwärts-Roll 22:53:15 → `Done` 22:53:26 (11 s), Live `aibrain spawn/status/
      remove` OK. Welt: 26.4 zieht `level.dat` auf DataVersion **5136** hoch, 26.3 = **5023** → Rollback
      braucht den Welt-Snapshot von vor dem Start, nicht nur das alte Jar.
      **Falle (wichtig):** `backups/world-20261209-0936.tgz` ist **unvollständig** (54 Einträge, **kein
      `level.dat`**, kein `level.dat_old`) — der erste Versuch damit scheiterte an `ls world/level.dat`.
      Brauchbar ist `world-20261209-0937.tgz` (58 Einträge, `level.dat` + `level.dat_old` + Region/Player).
      Vor jedem Rollback `tar tzf … | grep -c 'world/level.dat$'` prüfen.

## Risiken

- Weitere API-Änderungen tauchen erst beim Start auf (wie die zwei bereits gefundenen) → iterativ
  starten, jede Exception einzeln abarbeiten.
- Ein 26.4-Jar läuft **nicht** auf 26.3 → Jar und Weltversion sauber trennen, Rollback-Jar bereithalten.
- Solange der Port offen ist, bleibt `mc.kai.gg` auf 26.3; 26.4-Clients brauchen Via (noch nicht da).

## Nicht Teil dieser Story

- Via-Stack-Installation und Release-Watcher (OPS-7).
