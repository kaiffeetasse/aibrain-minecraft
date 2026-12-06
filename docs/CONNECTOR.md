# Connector: ein echter Minecraft-Client ohne Server-Zugriff

Ziel: Der Agent soll auf **jedem** Server spielen können — auch dort, wo wir nichts
installieren dürfen. Ein Server-Mod scheidet da aus, ein Protokoll-Bot versteht die
aktuelle Version nicht. Der Weg, der funktioniert, ist ein **echter 26.3-Client,
headless in Xvfb**, der über ein eigenes Client-Mod eine lokale HTTP-API bekommt.

## Bewertete Wege (alle real getestet)

| # | Ansatz | 26.3-Server | Server-Zugriff nötig | Ergebnis |
|---|--------|-------------|----------------------|----------|
| 1 | Fabric-Server-Mod (`src/main/java`) | ja | **ja** | läuft, aber nur auf eigenen Servern (Selftest 7/7, Kampf, Crafting, Portale, Taming) |
| 2 | **Headless-Client + Connector-Mod** | **ja** | **nein** | **verifiziert lauffähig**: Join, A*-Laufen, Abbauen, LLM-Steuerung |
| 3 | Mineflayer / minecraft-protocol | nein | nein | `minecraft-data` kennt 26.3 (Protokoll 777), die Lib nicht — „specify the correct version" |
| 4 | MCProtocolLib | nein | nein | letzte Release 1.21.x, kein 26.3 |
| 5 | ViaVersion + ViaBackwards als Brücke für #3 | teilweise | ja | ViaVersion 5.12.4 lädt auf Fabric-26.3, ein 1.21.6-Bot wird trotzdem abgelehnt |

Wichtig: **Vanilla-Server sind nicht abwärtskompatibel.** Sie lehnen fremde
Protokolle ab; Kompatibilität entsteht nur durch ViaVersion/ViaBackwards auf dem
Server — und selbst damit kam der 1.21.6-Bot nicht durch.

## Architektur (Prototyp 2)

```
LLM (DeepSeek) ──tools──▶ connector_agent.py ──HTTP──▶ Fabric-Client 26.3 ──▶ Zielserver
                                                        A* · Abbauen · Setzen      (unverändert)
```

* `connector/mod/` — Fabric-Client-Mod `aibrain-connector`
  * Auto-Connect + Reconnect (`-Dconnector.server=host:port`)
  * API: `/state`, `/block`, `/debug`, `/goto`, `/move`, `/mine`, `/place`, `/chat`, `/stop`
  * `Pathfinder`: A* über die Chunk-Daten des Clients (Step-Up, Drop bis 3 Blöcke,
    Stuck-Guard nach 3 s ohne Fortschritt)
* `scripts/launch_fabric.py` — baut den Classpath aus Fabric-/Vanilla-JSON, startet
  `KnotClient` unter `DISPLAY=:99`
* `scripts/connector_agent.py` — LLM-Tool-Loop mit harter Endprüfung
  (`--verify air:x,y,z | solid:… | near:x,z`)

## Verifizierte Beweise (live, 2026-12-06)

Alles unabhängig geprüft (Server-Log, RCON, API), nicht aus der Bot-Antwort übernommen:

| Aktion | Beleg |
|--------|-------|
| Join | Serverliste: `There are 2 of a max of 20 players online: AIBrain, headlessbot` |
| Status | `{"inGame":true,"name":"headlessbot","pos":[205.5,101.0,205.5],"health":20.0,…}` |
| A*-Lauf | 14 Blöcke diagonal in ~4 s: `path 20` → `arrived at 215,101,215` |
| Abbau | Stein `216,100,215` → `minecraft:air`; RCON-Gegenprobe `fill … glass replace air` = `Successfully filled 1 block(s)` |
| LLM nah | „Stein bei 213 100 215 abbauen" → `goto` + `mine` → `PASS` |
| LLM fern | „Stein bei 202 100 202 finden und abbauen" → `arrived at 203,101,202`, dann `mine` → `PASS` |
| Chat | Serverlog: `<headlessbot> …` |

## Starten

```bash
# 1. Xvfb (einmalig)
Xvfb :99 -screen 0 1280x720x24 &

# 2. Client headless joinen lassen
python3 scripts/launch_fabric.py --server <host>:<port> --port 18799 --username headlessbot

# 3. Status
curl -s http://127.0.0.1:18799/state

# 4. LLM-Agent eine Aufgabe geben
python3 scripts/connector_agent.py \
  --task "Break the stone block at 202 100 202" --verify "air:202,100,202"
```

Voraussetzungen: JDK 25 (`~/.local/jdk-25`), `Xvfb`, einmalig
`python3 scripts/connector_spike.py` (Client, Libraries, Assets — ca. 700 MB) und der
Fabric-Client unter `connector/client` (Loader 0.20.1, Fabric API 0.169.0+26.3,
Mod-Jar in `mods/`).

## API

| Endpoint | Wirkung |
|----------|---------|
| `GET /state` | Position, Health, Hunger, Dimension, Pfadlänge, aktuelle Aktion |
| `GET /block?x=&y=&z=` | Block-ID, passierbar, begehbar |
| `GET /debug?x=&y=&z=` | Begehbarkeit + nächster begehbarer Block |
| `GET /goto?x=&y=&z=` | A*-Pfad berechnen und ablaufen (Step-Up/Drop) |
| `GET /move?x=&y=&z=` | geradeaus laufen, springen bei Hindernis |
| `GET /mine?x=&y=&z=` | ggf. in Reichweite laufen, dann abbauen |
| `GET /place?x=&y=&z=` | Rechtsklick auf den Block darunter (ggf. vorher hinlaufen) |
| `GET /chat?text=…` | Chat oder Befehl (`/…`) senden |
| `GET /stop` | alles abbrechen, Tasten loslassen |

## Grenzen (ehrlich)

- **Ein Client = ein JVM** (~1,5–2 GB RAM, Software-Rendering kostet CPU). Viele Bots
  brauchen viele Prozesse; mit GPU/VirGL wird es deutlich billiger.
- **Pathfinder plant nicht durch feste Blöcke**: Wälder oder Hügel können `no path`
  liefern. Nächster Schritt: Grab-Bewegungen mit Kosten für abbrechbare Blöcke.
- **Online-Mode-Server** brauchen einen echten Microsoft-Login pro Client; ohne Token
  joint nur `online-mode=false`. Der Device-Code-Link kann per Telegram kommen.
- **Whitelist-Falle:** Offline-UUIDs hängen am exakten Namen. `HeadlessBot` und
  `headlessbot` sind zwei verschiedene Spieler — Client-Name muss exakt passen.
- **Kein Kampf/Sneak/Sprint-Timing** im Connector (bewusst noch nicht gebaut).
- **Hausregeln:** Viele Server verbieten Bots. Das ist eine Regelfrage, keine
  technische — der Connector umgeht bewusst keine Anti-Cheat-Prüfungen.
