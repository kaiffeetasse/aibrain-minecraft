# CON-7 · Ressourcen: < 1 GB RSS, weniger Rendering, geteilte Assets

| Feld | Wert |
|---|---|
| **Epic** | Connector (CON) |
| **Priorität** | P2 |
| **Horizont** | H2 (mehrere Companions pro Rechner; Voraussetzung für Kosten im Hosting H3) |
| **Aufwand** | L (3–5 Tage, davon 1 Tag Messen) |
| **Abhängig von** | – (profitiert von CON-8: geteilte Installation, Port-/Namensprüfung je Bot) |
| **Quelle** | KNOWN_ISSUES #6, KNOWN_ISSUES #14, TODO P2 „Connector: Performance" und „Mehrere Bots", HANDOVER §5 (`KnotClient` ~1,8 GB RSS) |
| **Status** | offen |

## User Story
Als Betreiber möchte ich mehrere Connector-Bots auf einem normalen Rechner bzw. kleinen Server laufen lassen,
damit ein Companion pro Spieler bezahlbar ist und die Bewegung trotzdem stabil bleibt.

## Ausgangslage (Ist-Zustand)
- HANDOVER §5: Connector-Prozess `KnotClient` ≈ **1,8 GB RSS**, CPU-Last durch Mesa llvmpipe (Software-OpenGL).
- `scripts/launch_fabric.py`: `-Xmx{args.memory}` (Default `2G`), sonst keine JVM-Optionen; kein `--width/--height`.
  `docker-compose.yml`: `CONNECTOR_MEMORY: 2G`. `connector/docker/entrypoint.sh` startet `Xvfb :99 -screen 0 1280x720x24`
  und schreibt nur `pauseOnLostFocus:false onboardAccessibility:false narrator:0 renderDistance:6 maxFps:30` in `options.txt`
  (nur wenn der Schlüssel fehlt).
- Aktuelle `connector/client/options.txt` (lokal gelesen): `renderDistance:6`, `simulationDistance:12`, `maxFps:30`, `enableVsync:true`,
  `mipmapLevels:4`, `entityShadows:true`, `renderClouds:"true"`, `ao:true`, `biomeBlendRadius:2`, `particles:0` (= alle),
  `graphicsPreset:"custom"`, `preferredGraphicsBackend:"opengl"`, `soundCategory_master:1.0`.
- 26.3-Client kennt die Startargumente `--width`, `--height` (Strings in `net.minecraft.client.main.Main`), `GraphicsPreset` = `FAST|FANCY|FABULOUS|CUSTOM`,
  Optionen `renderDistance`, `framerateLimit`, `enableVsync`, `mipmapLevels`, `textureFiltering`, `cutoutLeaves`, `improvedTransparency`, `chunkSectionFadeInTime`.
  Rendering läuft über `GameRenderer.render()`/`renderLevel()` und `LevelRenderer.render(...)` (Renderpearl-API, geprüft mit `javap`).
- Platten-Verbrauch: `connector/assets` 476 MB, `connector/libraries` 81 MB, Client-Jar 41 MB (lokal gemessen mit `du`). Pro Installation
  wird alles kopiert (KNOWN_ISSUES #14). `launch_fabric.py` nutzt `--gameDir <root>/client` und `--assetsDir <root>/assets` – ein zweiter Bot
  auf derselben Installation teilt sich heute auch `gameDir` (Optionen, Logs, Configs), deshalb geht Parallelbetrieb nicht.
- Der Pathfinder sieht nur geladene Chunks: Die Render-Distanz des Clients begrenzt, wie weit `/goto` planen kann (`Pathfinder.find(..., 256)`).

## Ziel (Soll-Zustand)
- Ein Connector-Bot läuft dauerhaft mit **< 1 GB RSS** (p95 über 10 min) und erfüllt dabei die Bewegungsprobe (3 × `/goto` über 20 Blöcke mit `arrived`).
- CPU pro Bot im Leerlauf ≤ 50 % eines Kerns (Ziel; gemessen und dokumentiert, keine harte AC).
- Mehrere Bots teilen `assets/`, `libraries/`, `versions/` (nur lesend); jeder Bot hat eigenes `gameDir`.
- Messung ist ein wiederholbares Skript, Ergebnisse stehen in `state/runs.jsonl`.

## Umsetzung
1. **Messen zuerst** – `scripts/connector_mem.py` (neu):
   ```
   python3 scripts/connector_mem.py --api http://127.0.0.1:18799 --pid <pid>|--container aibrain-connector \
       --minutes 10 --goto "x1,y,z1;x2,y,z2" --label baseline
   ```
   - RSS alle 5 s: `/proc/<pid>/status` (`VmRSS`) bzw. `docker exec aibrain-connector cat /proc/<javapid>/status`; macOS-Host: `ps -o rss= -p`.
   - CPU: Differenz von `utime+stime` aus `/proc/<pid>/stat`.
   - Bewegungsprobe: abwechselnd `/goto` zu den beiden Punkten, Erfolg = `detail` beginnt mit `arrived` binnen 60 s.
   - Ausgabe: CSV nach `state/mem/<label>-<zeit>.csv` (gitignored) und eine Zeile `connector-mem` in `state/runs.jsonl`:
     `{"scenario":"connector-mem","label":"…","rss_p50_mb":…,"rss_p95_mb":…,"rss_max_mb":…,"cpu_avg_pct":…,"goto_ok":"3/3","options":{…},"jvm":"…"}`.
   - Mit `-XX:NativeMemoryTracking=summary` einmalig `jcmd <pid> VM.native_memory summary` sichern: zeigt Heap vs. Metaspace vs. Code vs. „Other" (native: LWJGL/Mesa).
2. **Stellschrauben einzeln messen** (je ein Lauf, Reihenfolge nach erwartetem Effekt; nur übernehmen, was messbar hilft):
   | # | Maßnahme | Ort |
   |---|---|---|
   | a | `-Xmx768m -Xms256m`, `-XX:+UseSerialGC`, `-XX:ReservedCodeCacheSize=96m`, `-XX:MaxMetaspaceSize=256m`, `-Xss512k` | `launch_fabric.py` neues Argument `--jvm-profile lean` |
   | b | `MALLOC_ARENA_MAX=2` (glibc-Arenen) | Env in `launch_fabric.py` / `entrypoint.sh` |
   | c | Fenster `--width 320 --height 240`, Xvfb `-screen 0 320x240x24` | `launch_fabric.py` (`--width/--height`), `entrypoint.sh` |
   | d | Optionen: `graphicsPreset:"fast"`, `maxFps:5`, `enableVsync:false`, `mipmapLevels:0`, `renderClouds:"false"`, `entityShadows:false`, `ao:false`, `biomeBlendRadius:0`, `particles:2`, `chunkSectionFadeInTime:0`, `soundCategory_master:0.0`, `lang:en_us` | neue Funktion `apply_headless_options(path, profile)` in `launch_fabric.py`, überschreibt (nicht nur ergänzt) die Schlüssel; `entrypoint.sh` ruft sie statt der `grep`-Schleife |
   | e | `renderDistance` 4 statt 6 (siehe Was-wäre-wenn: Planungsreichweite) | wie d |
   | f | `LIBGL_ALWAYS_SOFTWARE=1` bleibt; zusätzlich `LP_NUM_THREADS=1` (llvmpipe-Threads) | `connector/docker/Dockerfile` ENV |
   | g | Welt-Rendering abschalten: Mixin `@Inject(method = "renderLevel", at = @At("HEAD"), cancellable = true)` auf `GameRenderer`, aktiv nur mit `-Dconnector.noRender=true` (?, Nebenwirkungen auf Chunk-Kompilierung und Sichtbarkeitslisten prüfen; die Chunk-**Daten** für den Pathfinder kommen aus dem Netzwerk, nicht aus dem Renderer) | `connector/mod/src/main/java/gg/kai/connector/mixin/NoRenderMixin.java` (neu) |
   Jede Zeile = ein Lauf mit `--label a`, `--label a+b`, … Die Tabelle mit Messwerten kommt in `docs/CONNECTOR.md` („Ressourcen").
3. **Standardprofil festlegen:** Die Kombination, die < 1 GB mit 3/3 `goto` erreicht, wird Default von `launch_fabric.py --profile lean`
   (und in `docker-compose.yml`: `CONNECTOR_MEMORY: 768m`, `CONNECTOR_PROFILE: lean`). `--profile full` behält das heutige Verhalten für Diagnose.
4. **Geteilte Installation** (KNOWN_ISSUES #14):
   - Layout: `connector/` (gemeinsam, read-only: `assets/`, `libraries/`, `versions/`, `natives/`, `client/libraries`, `client/versions`)
     und je Bot `connector/bots/<name>/` mit `options.txt`, `config/`, `logs/`, `mods/` (Symlinks auf `connector/client/mods/*.jar`).
   - `launch_fabric.py`: neues Argument `--game-dir` (Default wie heute `<root>/client`); `scripts/connector_setup.py --bot <name>` legt das Bot-Verzeichnis an.
   - Docker: zweiter Dienst `connector2` mit `./connector:/connector:ro`-Teilmounts und eigenem Volume für `/connector/bots/<name>` (Beispiel in `docker-compose.yml` auskommentiert).
5. **Doku:** KNOWN_ISSUES #6 und #14 mit Messwerten aktualisieren; HANDOVER §5 RSS-Wert ersetzen.

## Akzeptanzkriterien
- [ ] AC1 `scripts/connector_mem.py --label baseline` und `--label lean` laufen je 10 min durch; beide Zeilen stehen in `state/runs.jsonl`.
- [ ] AC2 Profil `lean`: `rss_p95_mb < 1000` **und** `goto_ok == "3/3"` (Ziele 20 Blöcke auseinander, Prüfung über `/state` und RCON `data get entity <bot> Pos` am Ende ≤ 2 Blöcke vom Ziel).
- [ ] AC3 Zwei Bots aus **einer** Installation (`--game-dir connector/bots/botA` und `…/botB`, Ports 18799/18800) gleichzeitig: RCON `list` zeigt beide; beide bestehen die Bewegungsprobe; `connector/assets` existiert genau einmal (`du -sh` einmal ~476 MB).
- [ ] AC4 Kampf-/Abbau-Regression: Steinabbau aus HANDOVER (`/mine` → RCON `fill … glass replace air` = „Successfully filled 1 block(s)") gelingt im Profil `lean`.
- [ ] AC5 `docs/CONNECTOR.md` enthält die Messtabelle aller Stellschrauben (a–g) mit RSS p95, CPU und `goto_ok`.

## Testplan
- **Unit:** `scripts/test_launch_fabric.py` (neu, unittest): `apply_headless_options` überschreibt vorhandene Schlüssel und ergänzt fehlende, lässt fremde Zeilen unverändert; `--profile lean` erzeugt die erwarteten JVM-Argumente; `--game-dir` landet in `--gameDir`.
  `scripts/test_connector_mem.py` (neu): p50/p95-Berechnung, Parsen von `/proc/<pid>/status`.
- **Live:** Docker-Stack (amd64 unter Rosetta auf dem Mac – Messwerte dort sind **nicht** repräsentativ (?), deshalb zusätzlich auf dem Linux-Rechner aus HANDOVER §5 messen):
  1. `baseline` (heutige Optionen), 2. jede Stellschraube einzeln kumulativ, 3. `lean` final, 4. AC3 mit zwei Bots.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| **A (empfohlen):** Messen + Optionen + JVM-Profil + optionales No-Render-Mixin, geteilte Installation | Kleine, einzeln belegbare Schritte; kein fremder Code | Ziel < 1 GB evtl. erst mit Schritt g erreichbar | Standard |
| B: HeadlessMC `--headless` (LWJGL gepatcht, rendert nichts) | Kein Rendering, kein Xvfb | 26.3 nutzt SDL3/Renderpearl statt des bekannten GLFW-Pfads – Unterstützung unbelegt (?); eigener Launcher statt `launch_fabric.py` | Wenn A > 1 GB bleibt und HMC 26.3 nachweislich kann |
| C: GPU/VirGL auf Servern mit Grafikkarte | CPU sinkt stark | RAM kaum; Hosting-Kosten; Mac/Docker nicht | Hosting H3 |
| D: Protokoll-Bot statt echtem Client | Sehr wenig RAM | Für 26.3 nicht verfügbar (KNOWN_ISSUES #19, CONNECTOR.md Tabelle Wege 3–5) | Nicht wählen |

**Was wäre, wenn …**
- … `renderDistance` 4 die Planungsreichweite zu stark kürzt (Ziele > ~60 Blöcke liegen in ungeladenen Chunks und lesen sich als Luft) → `/goto` plant in Etappen (wie CON-6 Schritt 6) oder `renderDistance` bleibt 6; die Messung entscheidet, Ergebnis in der Tabelle.
- … `maxFps:5` Steuerung oder Stuck-Erkennung stört (Client-Ticks laufen weiter mit 20/s, aber Eingaben werden pro Frame verarbeitet (?)) → Bewegungsprobe zeigt es (`goto_ok < 3/3`); dann `maxFps:10`.
- … das No-Render-Mixin Abstürze oder leere Chunks verursacht → Schalter bleibt aus (Default), Story gilt mit a–f, wenn < 1 GB erreicht wird; sonst Ziel neu verhandeln.
- … der Heap mit 768 MB bei großen Modpacks oder vielen Entities überläuft (`OutOfMemoryError` im Client-Log) → Profil `lean` nur für Vanilla-Server; `--memory` bleibt überschreibbar; Live-Test einmal in einer Dorf-/Mob-reichen Gegend.
- … Rosetta-Messungen auf dem Mac abweichen → AC gilt auf Linux/amd64 nativ; Mac-Werte nur informativ.

## Risiken und offene Fragen
- (?) Wie viel RSS „Other" (LWJGL/Mesa/Texturatlas) ausmacht – entscheidet, ob JVM-Optionen überhaupt reichen.
- (?) Ob `graphicsPreset:"fast"` im 26.3-`options.txt` so geschrieben wird (Wert-Format live aus einer vom Client gespeicherten Datei übernehmen).
- Geteilte Installation: Fabric schreibt evtl. in `gameDir/.fabric` (Remap-Cache) – pro Bot ok, aber erster Start je Bot dauert länger.

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
Zusätzlich: KNOWN_ISSUES #6 und #14 mit Messwerten geschlossen oder mit neuem Zielwert fortgeschrieben.
