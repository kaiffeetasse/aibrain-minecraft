# OPS-3 · Release: versionierte Jars, Changelog, Installationsanleitung, optional Modrinth

| Feld | Wert |
|---|---|
| **Epic** | OPS – Labor, Tests und Betrieb |
| **Priorität** | P2 |
| **Horizont** | H2 (erste öffentliche Version für Freundesgruppen, VISION §Zielgruppe) |
| **Aufwand** | M (1–2 Tage), Modrinth-Teil zusätzlich S |
| **Abhängig von** | OPS-2 (CI baut beide Jars); OPS-4 (`doctor` gehört in die Installationsanleitung); für den Connector-Teil CON-Epic (Microsoft-Login, KNOWN_ISSUES #3) (?) |
| **Quelle** | TODO P2 „Betrieb und Qualität → Release"; VISION §8 Produktname (Blockmate vs. AIBrain) |
| **Status** | offen |

## User Story
Als Serverbetreiber einer Freundesgruppe möchte ich eine fertige, versionierte Jar mit Changelog und Installationsanleitung herunterladen, damit ich den Companion ohne Gradle-Build auf meinem Fabric-26.3-Server installieren und gezielt aktualisieren kann.

## Ausgangslage (Ist-Zustand)
- **Version fest auf 0.1.0, zweimal gepflegt:** `gradle.properties` (`version=0.1.0`, `archives_base_name=aibrain`) und `connector/mod/gradle.properties` (`version=0.1.0`, Jar-Name `aibrain-connector` aus `connector/mod/build.gradle`). Kein Mechanismus hält beide gleich.
- **Artefakte:** `build/libs/aibrain-0.1.0.jar`, `build/libs/aibrain-0.1.0-sources.jar` (`java { withSourcesJar() }`), `connector/mod/build/libs/aibrain-connector-0.1.0.jar`. CI lädt nur `build/libs/` als Artefakt „Artifacts" hoch, ohne Version, nur 90 Tage.
- **Keine Tags, keine Releases** (`git tag` leer, `gh release list` leer), kein `CHANGELOG.md`.
- **Hart verdrahtete Jar-Namen** in `docker-compose.yml`: `./build/libs/aibrain-0.1.0.jar:/mods/aibrain.jar:ro` und `./connector/mod/build/libs/aibrain-connector-0.1.0.jar:/opt/aibrain-connector-0.1.0.jar:ro`. Ein Versionssprung bricht `docker compose up` (Docker legt bei fehlender Quelle ein leeres Verzeichnis an).
- **Metadaten fehlerhaft:** `src/main/resources/fabric.mod.json` verweist auf `https://github.com/kaiffeetasse/minecraft-aibrain`, das Repo heißt `kaiffeetasse/aibrain-minecraft`. `minecraft: "~26.3"` (Server-Mod) vs. `"26.3"` (Connector).
- **Lizenzen:** Code MIT (`LICENSE`, `NOTICE`), die Guide-Bibliothek `guides/` ist aus minecraft.wiki (CC BY-NC-SA, HANDOVER §2) und liegt **nicht** in der Jar; `GuideStore` liest sie aus `config/aibrain/guides`.
- **Installation** ist nur in HANDOVER §4 als Entwickleranleitung beschrieben (Build aus Quellcode, `~/.hermes/.env`).

## Ziel (Soll-Zustand)
- Ein Git-Tag `vX.Y.Z` erzeugt automatisch ein GitHub-Release mit `aibrain-X.Y.Z.jar`, `aibrain-connector-X.Y.Z.jar`, `aibrain-guides-X.Y.Z.zip`, `SHA256SUMS` und dem passenden Abschnitt aus `CHANGELOG.md`.
- Die Version steht an **einer** Stelle; der Build bricht ab, wenn Tag und Version nicht passen.
- `docs/INSTALL.md` erklärt die Installation für Serverbetreiber (ohne Gradle).
- `docker-compose.yml` hängt von keiner Versionsnummer ab.
- Optional: Upload des Server-Mods auf Modrinth nach manueller Freigabe.

## Umsetzung
1. **Eine Versionsquelle:** `connector/mod/build.gradle` liest die Version aus dem Root:
   ```groovy
   def rootProps = new Properties()
   file('../../gradle.properties').withInputStream { rootProps.load(it) }
   version = rootProps.getProperty('version')
   ```
   `version=` aus `connector/mod/gradle.properties` entfernen. Für Vorab-Builds hängt CI `-SNAPSHOT+<sha>` an: `./gradlew build -Pversion_suffix=+$(git rev-parse --short HEAD)`; in beiden `build.gradle`: `version = project.version + (project.findProperty('version_suffix') ?: '')`.
2. **Stabiler Jar-Pfad für Compose:** in `build.gradle`
   ```groovy
   tasks.register('stableJar', Copy) {
       from(tasks.named('remapJar'))   // Loom-Ausgabe (?) Taskname bei Loom 1.19 prüfen
       into(layout.buildDirectory.dir('dist'))
       rename { 'aibrain.jar' }
   }
   tasks.named('build') { finalizedBy('stableJar') }
   ```
   analog in `connector/mod/build.gradle` → `connector/mod/build/dist/aibrain-connector.jar`. `docker-compose.yml` auf `./build/dist/aibrain.jar` und `./connector/mod/build/dist/aibrain-connector.jar` umstellen; `connector/docker/entrypoint.sh` auf den neuen Pfad `/opt/aibrain-connector.jar` prüfen und anpassen; HANDOVER §4 B2 aktualisieren.
3. **Metadaten:** `fabric.mod.json` → `homepage`/`sources`/`issues` auf `https://github.com/kaiffeetasse/aibrain-minecraft`; `icon` ergänzen (optional, `assets/aibrain/icon.png`); `minecraft`-Abhängigkeit in beiden Mods einheitlich `"~26.3"`.
4. **`CHANGELOG.md`** (Format „Keep a Changelog", deutsch): Abschnitte `## [Unreleased]`, `## [0.2.0] – JJJJ-MM-TT` mit `### Neu`, `### Behoben`, `### Geändert`, `### Bekannte Grenzen` (Verweis auf `docs/KNOWN_ISSUES.md`). Hilfsskript `scripts/changelog_draft.py --since v0.1.0`: gruppiert `git log --format='%h %s'` nach Präfix (`feat` → Neu, `fix` → Behoben, `lab:`/`test`/`docs` → ausgelassen) und gibt Markdown auf stdout aus; der Mensch kuratiert.
5. **`docs/INSTALL.md`** mit Abschnitten:
   - Voraussetzungen: Minecraft-Server 26.3, Fabric Loader ≥ 0.20.1, Fabric API `0.169.0+26.3`, Java 25.
   - Server-Mod: Jar nach `mods/`, Guides-Zip nach `config/aibrain/guides/` entpacken, API-Key als Umgebungsvariable (`AIBRAIN_API_KEY` oder `DEEPSEEK_API_KEY`) **vor** dem Serverstart, `config/aibrain.json` (`llm.baseUrl`, `llm.model`, `agent.maxSteps`) erklären, Prüfung mit `aibrain doctor` (OPS-4) und `/aibrain spawn`, `/aibrain selftest`.
   - Docker (itzg): Beispiel mit `MODS: https://github.com/kaiffeetasse/aibrain-minecraft/releases/download/vX.Y.Z/aibrain-X.Y.Z.jar`.
   - Connector: als „experimentell" markiert, Verweis auf HANDOVER §4 B/B2; keine Online-Mode-Server (KNOWN_ISSUES #3).
   - Update/Deinstallation, Hinweis „nie bauen/ersetzen, während der Server die Jar liest" (HANDOVER B2).
6. **Release-Workflow `.github/workflows/release.yml`:**
   ```yaml
   on:
     push:
       tags: ['v*.*.*']
   permissions: {contents: write}
   jobs:
     release:
       runs-on: ubuntu-24.04
       steps:
         - uses: actions/checkout@v6
         - uses: actions/setup-java@v5
           with: {java-version: '25', distribution: 'microsoft'}
         - uses: gradle/actions/setup-gradle@v6
         - name: Version passt zum Tag
           run: test "v$(grep '^version=' gradle.properties | cut -d= -f2)" = "${GITHUB_REF_NAME}"
         - run: ./gradlew build test && ./gradlew -p connector/mod build test
         - run: |
             mkdir dist
             cp build/libs/aibrain-${GITHUB_REF_NAME#v}.jar dist/
             cp connector/mod/build/libs/aibrain-connector-${GITHUB_REF_NAME#v}.jar dist/
             (cd guides && zip -r ../dist/aibrain-guides-${GITHUB_REF_NAME#v}.zip . -x '*.pyc')
             (cd dist && sha256sum * > SHA256SUMS)
         - name: Changelog-Abschnitt
           run: python3 scripts/changelog_section.py "${GITHUB_REF_NAME#v}" > notes.md
         - run: gh release create "$GITHUB_REF_NAME" dist/* --title "$GITHUB_REF_NAME" --notes-file notes.md
           env: {GH_TOKEN: '${{ github.token }}'}
   ```
   `scripts/changelog_section.py <version>` schneidet den Abschnitt `## [<version>]` aus `CHANGELOG.md`; fehlt er → Exit 1 (Release bricht ab). In die Guides-Zip eine `LICENSE-GUIDES.txt` mit CC-BY-NC-SA-Hinweis und Quellenangabe minecraft.wiki legen.
7. **Release-Ablauf (dokumentiert in `docs/INSTALL.md` → „Für Maintainer"):** `version` in `gradle.properties` erhöhen, `CHANGELOG.md` `[Unreleased]` → `[X.Y.Z]`, Commit, `git tag vX.Y.Z`, `git push origin vX.Y.Z`. Nur mit Zustimmung des Projektinhabers.
8. **Optional Modrinth** (eigener Job `modrinth` in `release.yml`, `needs: release`, `environment: modrinth` mit Pflicht-Freigabe durch den Inhaber): Action `Kir-Antipov/mc-publish@v3.3` (?) mit `modrinth-id`, `modrinth-token: ${{ secrets.MODRINTH_TOKEN }}`, `loaders: fabric`, `game-versions: 26.3`, `dependencies: fabric-api(required)`, Datei nur `aibrain-X.Y.Z.jar`. Der Connector wird **nicht** auf Modrinth veröffentlicht (Client-Automatisierung, Plattformregeln ungeklärt (?)).

## Akzeptanzkriterien
- [ ] AC1 `git tag v0.2.0 && git push origin v0.2.0` erzeugt ein Release mit genau 5 Dateien: `aibrain-0.2.0.jar`, `aibrain-connector-0.2.0.jar`, `aibrain-guides-0.2.0.zip`, `SHA256SUMS`, Notes = Abschnitt `[0.2.0]` (`gh release view v0.2.0 --json assets,body`).
- [ ] AC2 Ein Tag `v0.2.1`, während `gradle.properties` `0.2.0` enthält, lässt den Workflow im Schritt „Version passt zum Tag" scheitern; kein Release entsteht.
- [ ] AC3 `sha256sum -c SHA256SUMS` nach Download ist grün.
- [ ] AC4 `unzip -p aibrain-0.2.0.jar fabric.mod.json` zeigt `"version": "0.2.0"` und `sources` = `https://github.com/kaiffeetasse/aibrain-minecraft`; dasselbe für den Connector mit `0.2.0`.
- [ ] AC5 Frischer itzg-Server mit `MODS=<Release-URL der Jar>,<Fabric-API-URL>` und gesetztem `AIBRAIN_API_KEY`: `rcon.py "aibrain spawn"` → `list` zeigt `AIBrain`; `aibrain selftest` → 7/7 (wie HANDOVER §3).
- [ ] AC6 Nach `version=0.2.0` lokal: `./gradlew build && docker compose up -d mc` startet ohne Pfadfehler; `docker exec aibrain-mc ls -l /mods/aibrain.jar` zeigt eine Datei > 0 Byte.
- [ ] AC7 `docs/INSTALL.md` existiert; ein zweiter Mensch (oder frische VM) installiert nach Anleitung ohne Rückfrage – Ergebnis wie AC5.

## Testplan
- **Unit:** `scripts/test_changelog.py` – `changelog_section.py` findet den richtigen Abschnitt, scheitert bei fehlendem; `changelog_draft.py` gruppiert Beispiel-Commits korrekt.
- **Live:** Probe-Release auf einem Fork oder mit Tag `v0.2.0-rc1` (Workflow-Filter `v*.*.*` greift auch dafür; Release als `--prerelease` markieren, wenn der Tag `-rc` enthält). Danach AC5 auf einem frischen Docker-Server; Release `v0.2.0-rc1` wieder löschen (nur mit Zustimmung).

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A Tag-getriebenes GitHub-Release per Actions, Modrinth optional mit Freigabe (empfohlen) | Reproduzierbar, Jars aus CI statt vom Laptop, Prüfsummen | Kuratierter Changelog bleibt Handarbeit | Standard |
| B Manuelles `gh release create` vom Entwickler-Mac | Kein Workflow nötig | Jar hängt von lokaler Umgebung ab (TLS-Proxy-Truststore, Rosetta); nicht nachvollziehbar | Nur einmalig für 0.1.0 |
| C Release-Automat (release-please/semantic-release) aus Conventional Commits | Changelog und Version automatisch | Cron-Commits (`lab: …`, `docs(progress)`) verwässern Notes; zusätzliches Tooling | Wenn Commit-Konvention strikt eingehalten wird |
| D Zusätzlich CurseForge | Größere Reichweite | Zweites Konto, zweiter Token, andere Regeln | Nach Modrinth-Erfahrung |

**Was wäre, wenn …**
- … der Produktname von „AIBrain" auf „Blockmate" wechselt (VISION §8) → Mod-ID `aibrain` bleibt (Konfigpfade `config/aibrain*`, Befehl `/aibrain`); nur `name` in `fabric.mod.json` und Modrinth-Titel ändern; eine ID-Änderung wäre ein Breaking Change mit Migrationshinweis im Changelog.
- … Fabric API oder Minecraft ein Update bekommt (26.3.1) → neue Patch-Version, `game-versions` erweitern, `depends` prüfen; im Changelog unter „Geändert".
- … ein Release-Asset fehlerhaft ist (Crash beim Start) → Release nicht löschen, sondern als „pre-release" markieren und `vX.Y.Z+1` nachschieben; Modrinth-Version auf „unlisted".
- … Modrinth den Upload ablehnt (z. B. wegen Bot-/Automationsregeln oder NC-Lizenz der Guides) → Guides nie auf Modrinth hochladen; Server-Mod mit klarer Beschreibung („Server-seitiger KI-Mitspieler, Betreiber installiert ihn bewusst"); bei Ablehnung nur GitHub-Releases.
- … der API-Key versehentlich in die Release-Zip gerät → Zip enthält nur `guides/`; Workflow prüft mit `unzip -l … | grep -E '\.env|aibrain\.json'` und bricht ab.

## Risiken und offene Fragen
- Release erst nach H1? Survival-Lauf besteht (Lauf 9), Labor 6/9 – reicht das für eine öffentliche 0.2.0 (?)
- Modrinth-Konto, Projekt-ID und Token muss der Inhaber anlegen; Veröffentlichen ist eine öffentliche Aktion und braucht seine Freigabe.
- Rechtlich: Mojang-Markenregeln (kein „Minecraft" im Namen, VISION §8) und EULA zur Monetarisierung (VISION §10.4) – für einen kostenlosen Mod unkritisch, für Hosting später prüfen.
- `remapJar` als Taskname bei Loom 1.19.7 (?) – beim Umsetzen mit `./gradlew tasks` verifizieren.

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
