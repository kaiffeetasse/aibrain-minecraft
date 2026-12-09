# Ohne Server-Neustart patchen

## Was ohne Neustart geht (bewiesen 2026-12-09)

`/aibrain reload` (RCON: `aibrain reload`) lädt neu:

- `config/aibrain/prompt.md` — kompletter System-Prompt. Fehlt die Datei, gilt der eingebaute Text.
  Damit lassen sich Verhalten, Regeln und Formulierungen ändern, ohne zu bauen oder neu zu starten.
- Rollen-Presets (`config/aibrain/roles/*.json`)
- Guides (`config/aibrain/guides/*`)
- Guard-Regeln (Blacklist/Whitelist/Regionen)

Beleg: Container-Startzeit vor und nach dem Reload identisch (`docker inspect --format .State.StartedAt`),
Antwort `RELOAD prompt: prompt.md geladen (52 Zeichen) || ROLE … || guides neu geladen || GUARD …`.

## Was einen Neustart braucht

Java-Bytecode lässt sich in einer laufenden JVM nicht austauschen. Änderungen an
`src/main/java/**` brauchen einen Serverstart. Deshalb:

- **Live-Deploy** nur über `python3 scripts/deploy_mc.py --jar build/libs/aibrain-0.1.0.jar --version 26.4`
  (Preflight, Backup, Rollback). Das Skript verweigert ein Jar, das älter als die Quellen ist.
- **Java-Iteration** auf dem Dev-Server: `bash scripts/dev_server.sh start|stop|logs` (lokaler Testserver,
  Port 25578). Live bleibt währenddessen online.

## Fremdserver ohne unseren Mod

Der Connector (`scripts/launch_fabric.py`, `connector/`) startet einen echten Client und spielt
auf Servern ohne Mod und ohne RCON. Voraussetzung ist ein echter Microsoft-Minecraft-Account
(online-mode). Der Login ist der offene Punkt (CON-1); ohne Token gehen nur Offline-Server.
