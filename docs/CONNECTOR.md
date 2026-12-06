# Connector: ein echter Minecraft-Client ohne Server-Zugriff

Ziel: Der Agent soll auf **jedem** Server spielen können — auch dort, wo wir nichts
installieren dürfen. Ein Server-Mod scheidet da aus, ein Protokoll-Bot versteht die
aktuelle Version nicht. Der Weg, der funktioniert, ist ein **echter 26.3-Client,
headless in Xvfb**, der über ein eigenes Client-Mod eine lokale HTTP-API bekommt.

## Bewertete Wege

| # | Ansatz | 26.3-Server | Server-Zugriff nötig | Ergebnis |
|---|--------|-------------|----------------------|----------|
| 1 | Fabric-Server-Mod (`src/main/java`) | ja | **ja** | läuft, aber nur auf eigenen Servern |
| 2 | **Headless-Client + Connector-Mod** | **ja** | **nein** | **verifiziert lauffähig** |
| 3 | Mineflayer / minecraft-protocol | nein | nein | `unsupported protocol version` (mcdata kennt 26.3 = Protokoll 777, die Lib nicht) |
| 4 | MCProtocolLib | nein | nein | letzte Release 1.21.x, kein 26.3 |
| 5 | ViaVersion + ViaBackwards als Brücke für #3 | teilweise | ja | getestet: ViaBackwards 5.12.4 auf Fabric-26.3 lädt, ein 1.21.6-Client wird trotzdem mit „Outdated client! Please use 26.3" gekickt |

Wichtig: **Vanilla-Server sind nicht abwärtskompatibel.** Sie lehnen fremde
Protokolle ab; Kompatibilität entsteht nur durch ViaVersion/ViaBackwards auf dem
Server — und selbst damit kam der 1.21.6-Bot nicht durch.

## Verifizierte Beweise (Prototyp 2)

Alles per RCON am Server geprüft, nicht aus der Bot-Antwort übernommen:

| Aktion | Befehl | Beleg |
|--------|--------|-------|
| Join | `connector_up.sh 127.0.0.1:25566 headlessbot` | Serverlog: `headlessbot joined the game`, `list` → 2 Spieler |
| Bewegung | `connector_cli.py move 104 144 -28.5` | `data get entity headlessbot Pos` → `100.5 → 103.39`, API meldet `arrived` |
| Chat | `connector_cli.py chat "Hallo …"` | Serverlog: `<headlessbot> Hallo aus dem headless Client` |
| Abbau | `connector_cli.py mine 104 144 -29` | `setblock` Stein → `execute if block … air` = `Test passed` |

## Starten

```bash
# Server + Name + API-Port
scripts/connector_up.sh <host:port> [username] [api-port]

# steuern
scripts/connector_cli.py state
scripts/connector_cli.py move 100 64 -20
scripts/connector_cli.py mine 100 63 -20
scripts/connector_cli.py chat "hallo"
scripts/connector_cli.py stop
```

Voraussetzungen: JDK 25 (`~/.local/jdk-25`), `Xvfb`, einmalig
`python3 scripts/connector_spike.py` (lädt Client, Libraries, Assets — ca. 700 MB)
und der Fabric-Client unter `connector/client` (Fabric Loader 0.20.1 + Fabric API
0.169.0+26.3 im `mods`-Ordner).

## API

| Endpoint | Wirkung |
|----------|---------|
| `GET /state` | Position, Health, Hunger, Dimension, aktuelle Aktion |
| `GET /chat?text=…` | Chat oder Befehl (`/…`) senden |
| `GET /move?x=&y=&z=` | geradeaus laufen, springen bei Hindernis, Stopp bei 1,2 Blöcken |
| `GET /mine?x=&y=&z=` | Block anschauen und abbauen |
| `GET /place?x=&y=&z=` | Rechtsklick auf den Block darunter |
| `GET /stop` | alle Aktionen abbrechen, Tasten loslassen |

Auto-Connect und Reconnect nach Kick stecken im Mod (`-Dconnector.server`),
damit der Client nach einem Serverneustart von selbst wieder joint.

## Grenzen

- **Ein Client = ein JVM** (~0,7 GB RSS, 2 GB Heap). Viele Bots brauchen viele Prozesse.
- **Software-Rendering** (llvmpipe): reicht für Spiel-Logik, ist kein 240-FPS-Client.
- **Online-Mode-Server** brauchen einen echten Microsoft-Login pro Client; ohne
  Token joint nur `online-mode=false`. Der Device-Code-Link dafür geht per Telegram.
- **Whitelist-Falle:** Offline-UUIDs hängen am exakten Namen. `HeadlessBot` und
  `headlessbot` sind zwei verschiedene Spieler — Client-Name muss exakt passen.
- **Hausregeln:** Viele Server verbieten Bots. Das ist eine Regelfrage, keine
  technische — der Connector umgeht bewusst keine Anti-Cheat-Prüfungen.
- Bewegung ist bewusst simpel (hinlaufen + springen). Für Gelände mit Umwegen
  fehlt noch ein Pfadfinder im Client-Mod.
