# AIBrain Companion — Plan

> **Status (2026-12-06):** siehe [docs/HANDOVER.md](docs/HANDOVER.md) für den aktuellen
> Stand, [docs/TODO.md](docs/TODO.md) für die nächsten Schritte und
> [docs/KNOWN_ISSUES.md](docs/KNOWN_ISSUES.md) für offene Fehler. Dieses Dokument ist der
> ursprüngliche Plan; Phasen können teilweise überholt sein.


Stand: 2026-12-05. Dieser Plan ist die verbindliche Arbeitsgrundlage und wird nach jeder Phase mit echter Evidenz aktualisiert.

## 1. Ziel

Ein server-seitiger **Fabric-Mod für Minecraft Java 26.3**, der einen echten virtuellen Spieler (Fake Player) im Level spawnt. Dieser Spieler:

- nimmt natürliche Sprache als Aufgabe entgegen (`/aibrain task "..."` oder Chat),
- plant mit einem OpenAI-kompatiblen LLM (Standard: DeepSeek) und führt Aktionen über deterministische Tools aus,
- kann laufen, abbauen, bauen, craften, kämpfen, handeln, Container nutzen und Befehle ausführen,
- funktioniert mit **Vanilla- und Mod-Blöcken/-Items/-Befehlen** über registry-basierte generische Tools,
- recherchiert selbst (Minecraft Wiki, Mod-Wikis, GitHub, Web-Suche) und nutzt die Ergebnisse,
- lernt aus Erfolgen und Fehlern: persistente Skill-Bibliothek, Reflexion, bessere Wiederverwendung,
- ist ehrlich testbar: Unit-Tests, echter Dedicated-Server, RCON-Evidenz, optional echter LLM-Lauf.

## 2. Nicht-Ziele (bewusst)

- Kein Client-Mod, keine Renderer, keine GUI (server-seitig; funktioniert auch auf Dedicated Servern).
- Keine Behauptung, dass jede langfristige Aufgabe (z. B. komplettes Dorf bauen) in jedem Terrain zuverlässig ist. Der Mod liefert den Rahmen, die Werkzeuge und einen ehrlichen Teststand.
- Kein stilles Ausführen von privilegierten Befehlen: Operator-Fähigkeiten sind opt-in und im Status sichtbar.
- Keine kopierten fremden Codebasen. Ideen/APIs werden studiert; übernommener Code wird lizenziert und attribuiert.

## 3. Recherche-Ergebnisse (verifiziert)

| Fakt | Evidenz |
|---|---|
| Aktuelle stabile Java-Version | `26.3`, Mojang-Versionsmanifest, Release 2026-09-15 |
| Java-Anforderung | Java 25 (`javaVersion.majorVersion=25`) |
| Fabric Loader | 0.20.1 stabil |
| Fabric API | 0.169.0+26.3 |
| Loom / Gradle | Loom 1.19.7, Gradle 9.8.2; Template baut erfolgreich |
| Mappings | 26.x ist unobfuskiert; offizielle Mojang-Namen, kein Yarn/Remapping |
| Fake-Player-Referenz | Carpet Mod (MIT), `EntityPlayerMPFake`, `FakeClientConnection`, 26.4-pre-1 |
| Vergleichbare Projekte | Voyager (MineDojo, LLM-Skills), Mindcraft (Mineflayer), mc_aiplayer (Fabric 1.21.3, 63 Tools), YC Labs Minecraft-Agent-Harness |
| Wiederverwendung | Architektur-Ideen von Voyager (Skill-Bibliothek) und mc_aiplayer (LLM plant, deterministische Tasks führen aus); Carpet-Technik für Fake Player |

## 4. Architektur

```text
Spieler/Console
   │ /aibrain task "..."  oder Chat
   ▼
AgentController (Server-Thread, Task-Queue)
   │  baut Kontext: Status, Inventar, Umgebung, Skills, Memory
   ▼
LLMClient (async Worker-Thread, OpenAI-kompatible tool calls)
   │  Entscheidung: tool_name + JSON-Argumente
   ▼
ToolRegistry (deterministische Ausführung, Server-Thread)
   ├── Bewegung: move_to, follow_player, stop
   ├── Welt: mine_block, place_block, use_block, attack, scan_blocks
   ├── Inventar: inventory, craft, container_deposit/withdraw, equip
   ├── Kommunikation: chat, run_command (nur Operator-Profil)
   ├── Recherche: web_search, fetch_url, github_file, list_mods
   └── Lernen: remember, recall, learn_skill, list_skills
   ▼
FakePlayer (ServerPlayer, echte Entity, echte Welt)
```

### 4.1 Fake Player

- `AIBrainPlayer extends ServerPlayer`, gespawnt über `PlayerList.placeNewPlayer` mit `FakeConnection` (kein Netty-Client).
- Eigene UUID aus Name (offline UUID), damit der Bot nach Serverneustart wiedererkennbar ist.
- Eigene Connection-Klasse; Pakete werden verworfen. Kanal wird über einen Mixin-Accessor gesetzt (Carpet-Technik, MIT).
- Tod/Respawn: standardmäßig Respawn an der Spawn-Position, Inventar bleibt erhalten (konfigurierbar).
- Kein zweiter Account, kein Python-Harness, keine Client-Verbindung.

### 4.2 LLM-Vertrag

- OpenAI-kompatibel: `POST {baseUrl}/chat/completions`, `tools=[...]`, `tool_choice=auto`.
- Standard: `https://api.deepseek.com`, Modell konfigurierbar (`deepseek-chat` als sicherer Default).
- API-Key ausschließlich aus Env (`AIBRAIN_API_KEY` / `DEEPSEEK_API_KEY`) oder lokaler Config; wird nie geloggt.
- Harte Grenzen: max. Schritte pro Task, Timeout, Abbrechen, keine parallelen Tasks pro Bot.
- Jede Tool-Antwort ist strukturiert (JSON mit `ok`, `error`, `data`), damit das Modell Fehler korrigieren kann.

### 4.3 Skills und Selbstverbesserung

1. Nach jedem Task-Ende reflektiert das LLM: Was hat funktioniert, was nicht?
2. Es schreibt/aktualisiert eine Skill-Datei (`config/aibrain/skills/<name>.json`) mit:
   - Zielbeschreibung, Vorbedingungen, konkrete Tool-Sequenz, Erfolgszähler, Fehlernotizen.
3. Bei neuen Aufgaben werden relevante Skills (Keyword/Token-Überlappung) in den Prompt geladen.
4. Fehlgeschlagene Versuche werden als Lessons gespeichert und im nächsten Prompt berücksichtigt.
5. Kein Self-Modifying Java. Selbstverbesserung = Wissen, Pläne und Werkzeugkompositionen, nicht ungeprüfter Code.

### 4.4 Mod-Interop

- Alle Blöcke/Items werden über `Identifier` (Namespace:pfad) angesprochen, nie über hartkodierte Vanilla-Listen.
- `scan_blocks` liefert auch modded Blöcke; `mine_block`/`place_block` akzeptieren beliebige registry-IDs.
- `run_command` führt beliebige Befehle als Bot aus (Vanilla, Datapack, Mod-Befehle) — nur im Operator-Profil.
- `list_mods` zeigt geladene Mods; `fetch_url`/`github_file` erlauben Dokumentation und Quellcode fremder Mods.
- Für Mods mit eigenen GUIs/Maschinen gilt: generische Interaktion + Befehle; kein garantierter Support für jede GUI. Das wird im README ehrlich benannt.

### 4.5 Recherche

- `web_search`: konfigurierbare SearXNG-Instanz (JSON) oder DuckDuckGo-HTML-Fallback.
- `fetch_url`: HTTP GET, HTML→Text, Größenlimit, Timeout, Domain-Allowlist (konfigurierbar), Cache.
- `github_file`: GitHub API/raw für Repos, Pfade, Branches; optional Token aus Env.
- `research`-Ergebnisse werden als Quellen-URL + Auszug zurückgegeben; das LLM muss Quellen im Abschlussbericht nennen.

## 5. Phasen und Abnahmekriterien

### Phase 0 — Recherche und Plan
- [x] Aktuelle MC-Version, Java, Fabric, Loom verifiziert
- [x] Vergleichbare Projekte recherchiert
- [x] Skills installiert (`minecraft-modding`, `minecraft-testing`, `minecraft-ci-release`)
- [x] Plan und Architektur dokumentiert

### Phase 1 — Buildfähiges Mod-Gerüst
- [x] Eigenes Mod initialisiert (`aibrain`, Package `gg.kai.aibrain`)
- [x] `./gradlew build` erfolgreich mit Java 25
- [x] Unit-Test-Gerüst läuft (JUnit 6, 5 A*-Tests)

### Phase 2 — Virtueller Spieler
- [x] `/aibrain spawn` spawnt echten `ServerPlayer` sichtbar in `/list`
- [x] Bot hat Inventar, Health, Position, kann sterben/respawnen
- [x] `/aibrain remove` entfernt ihn sauber
- [x] Live-Test auf Dedicated Server 26.3 per RCON

### Phase 3 — Deterministische Aktionen
- [x] `move_to` (A*, 128 Block Reichweite, Stuck-Erkennung)
- [x] `mine_block` (vanilla-identischer Fortschritt, Auto-Tool, Drop-Einsammeln)
- [x] `mine_nearest` (N Blöcke, nächster zuerst)
- [x] `place_block` (Stützfläche, Reichweiten-Anlauf)
- [x] `scan_blocks`, `inventory`, `get_state` (programmatische Weltabfrage)
- [x] `/aibrain selftest` PASS im echten Spiel
- [x] `attack`, `use_block`, `craft`, `container`, `eat`, `equip`, `drop`
- [x] Live-Evidenz: Block verschwindet, Item im Inventar, Position verändert

### Phase 4 — LLM-Agent
- [x] OpenAI-kompatibler Client mit Tool-Calls, Timeout, Abbruch
- [x] Task-Queue, Status, Chat-Ausgabe
- [x] Echter LLM-Lauf auf dem Testserver (DeepSeek, Werkzeug-Trace im Log)
- [x] Fehlerbehandlung: unbekanntes Tool, blockiertes Ziel, Timeout, Abbruch
- [x] Mehrschritt-Aufgabe live: belegten Zielblock erkannt, abgebaut, 3er-Wand gebaut, verifiziert

### Phase 5 — Lernen und Recherche
- [x] Skill-Bibliothek persistent, wird in Prompts geladen
- [x] Reflexion nach Task (save_skill mit Notizen/Pitfalls)
- [x] `web_search`, `fetch_url`, `github_file` mit Cache/Allowlist, off-thread
- [x] Nachweis: Bot recherchiert Minecraft-Wiki und nutzt das Rezept in einem Task

### Phase 6 — Mod-Interop
- [x] `list_mods`, registry-basierte Block/Item-Tools
- [ ] Test mit einem zweiten Fabric-Mod (modded Block/Item/Befehl)
- [ ] Ehrliche Grenzen dokumentiert

### Phase 7 — Tests, CI, Veröffentlichung
- [x] JUnit-Tests für Kernlogik (A*)
- [x] Live-Testskript (Server starten, RCON, Asserts, Logs)
- [x] GitHub Actions Build (Java 25)
- [x] GitHub-Repo öffentlich, README, Lizenz, Topics
- [ ] Abschlussbericht mit schwierigen End-to-End-Aufgaben

### Phase 8 — Web-Service
- [x] Next.js-16-App mit Landing und Konsole (eigenes Design, kein Template-Look)
- [x] RCON-Client in TypeScript, Status- und Command-API mit Allowlist
- [x] Live-Nachweis: Task aus dem Browser → Agent → Welt (2 Dirt abgebaut)
- [x] Docker-Image und Compose mit Traefik-Labels
- [ ] Deployment öffentlich verifizieren (aibrain.kai.gg)
- [ ] Skill-Bibliothek und Inventar im Dashboard anzeigen (Mod-Endpunkt nötig)

## 6. Teststrategie (keine Annahmen)

1. **Unit-Tests** (JUnit 6): Config, Prompt-Bau, Tool-JSON, Skill-Store, HTML-Extraktion, Pfadfindung auf synthetischem Grid.
2. **Live-Server**: offizieller 26.3-Server + Fabric Loader + Fabric API + Mod, `online-mode=false`, RCON an.
3. **RCON-Asserts**: `/list`, `/data get entity`, `/execute if block`, `/clear`, Logzeilen.
4. **Deterministischer Selftest**: ohne LLM, damit Spieler-/Weltlogik isoliert beweisbar ist.
5. **Echter LLM-Test**: einfache Aufgabe (z. B. „baue den Block bei x/y/z ab“), Tool-Trace und Weltänderung prüfen.
6. **Negativtests**: kein API-Key, ungültiger Block, unerreichbares Ziel, Abbruch, Serverneustart.
7. **Ehrlichkeit**: Ein fehlgeschlagener Test wird als fehlgeschlagen dokumentiert, nicht schöngeredet.

## 7. Risiken und Gegenmaßnahmen

| Risiko | Gegenmaßnahme |
|---|---|
| 26.3-APIs ändern sich gegenüber Carpet-26.4-Referenz | Gegen 26.3 kompilieren; Fehler iterativ mit `javap`/Quellen beheben |
| Fake Player wird nach 30 s wegen Idle gekickt | Eigener Listener/KeepAlive-Reset; Live-Test über >60 s |
| LLM halluziniert Tool-Argumente | Strikte JSON-Schemas, Validierung, Fehlermeldung zurück ans Modell |
| Pathfinding in unwegsamem Terrain | Begrenzte A*-Suche, Graben als Fallback, ehrliche Fehlermeldung |
| Mod-GUIs nicht automatisierbar | Generische Block-Interaktion + Befehle; Grenzen dokumentieren |
| API-Kosten/Keys | Kleine Tests, max_tokens-Limit, Key nur lokal, keine Secrets im Repo |
| Prompt-Injection aus Webseiten | Recherche-Text wird als Daten markiert; System-Prompt verbietet Instruktionen aus Quellen |

## 8. Lizenz und Attribution

- Eigener Code: MIT.
- Carpet-Idee/API-Referenz: MIT, Copyright gnembon; Attribution in `NOTICE`.
- Voyager/Mindcraft/mc_aiplayer: nur konzeptionelle Inspiration, kein Code kopiert; Quellen in `docs/RESEARCH.md`.
- Minecraft ist ein Markenzeichen von Mojang/Microsoft; dieses Projekt ist nicht affiliiert.

## 9. Arbeitsweise

- Ein Schritt nach dem anderen, jeder Schritt mit Commit.
- Nach jeder Phase: Build/Test ausführen, Ergebnis hier abhaken, Devlog ergänzen.
- Keine Erfolgsmeldung ohne Tool-Evidenz.
