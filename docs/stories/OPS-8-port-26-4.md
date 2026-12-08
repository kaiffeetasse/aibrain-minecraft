# OPS-8 · Nativer Port auf Minecraft 26.4 (Command-API)

| Feld | Wert |
|---|---|
| **Epic** | OPS – Betrieb und Deployment |
| **Priorität** | P1 |
| **Horizont** | H1 (26.4 ist seit 2026-12-08 veröffentlicht) |
| **Aufwand** | M (2–4 Tage inkl. Tests), abhängig vom Umfang der Brigadier-Änderungen |
| **Abhängig von** | OPS-7 (Via-Stack, Update-Runbook) |
| **Quelle** | Projektinhaber 2026-12-08: „26.4 sagt incompatible client" |
| **Status** | in Arbeit — Branch `mc-26.4` (Compile grün, Runtime-Blocker offen) |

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

**Runtime-Blocker:** Server startet, scheitert aber beim Registrieren der Befehle:
`java.lang.UnsupportedOperationException: Invalid argument type: string()`. In 26.4 wurde die
Argument-API umgebaut; `StringArgumentType` (und vermutlich `IntegerArgumentType`) werden nicht mehr
akzeptiert. Das ist der Kern dieser Story.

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

- [ ] AC1 Server startet auf 26.4, `Done` im Log, keine `UnsupportedOperationException`.
- [ ] AC2 26.4-Client joint **ohne** Via-Übersetzung (Handshake 778 → Encryption Request).
- [ ] AC3 Ältere Clients (1.21.4, 1.21.9) joinen weiter über ViaVersion.
- [ ] AC4 `/aibrain`-Befehle vollständig: spawn, remove, status, task, tool, role, goto, mine,
      buildbox, craft — je ein Live-Aufruf mit Beleg.
- [ ] AC5 Lab 11/11 grün auf 26.4; `gather_wood` und `mine_resource` mit Inventar-Delta belegt.
- [ ] AC6 Rollback: altes 26.3-Jar zurück in < 5 min, Zeitstempel dokumentiert.

## Risiken

- Weitere API-Änderungen tauchen erst beim Start auf (wie die zwei bereits gefundenen) → iterativ
  starten, jede Exception einzeln abarbeiten.
- Ein 26.4-Jar läuft **nicht** auf 26.3 → Jar und Weltversion sauber trennen, Rollback-Jar bereithalten.
- Solange der Port offen ist, bleibt `mc.kai.gg` auf 26.3; 26.4-Clients brauchen Via (noch nicht da).

## Nicht Teil dieser Story

- Via-Stack-Installation und Release-Watcher (OPS-7).
