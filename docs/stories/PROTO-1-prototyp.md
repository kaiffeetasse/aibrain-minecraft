# PROTO-1 — Prototyp: Aufgaben laufen über den echten Client

Stand 2026-12-10. Ein Agent, der ohne Server-Mod als normaler Spieler joint
und einfache Aufgaben wirklich ausführt.

## Was jetzt funktioniert (live bewiesen)

1. Login mit importiertem Launcher-Token (SuperAnii), Join auf `mc.kai.gg`.
2. Web-Konsole → „Aufgabe starten" → `POST /api/agent/start`.
3. Client läuft als eigener Dienst `aibrain-client.service` (überlebt
   Web-Deploys, wird vom Wachhund neu gestartet).
4. Aufgabe „hole 3 sand" wird deterministisch ausgeführt:
   `inventory` → `scan` → `goto` → `mine` → `inventory`, bis die Zahl steht.
5. Beweis: Inventar `minecraft:sand: 3`, Serverchat
   `<SuperAnii> Fertig: 3/3 minecraft:sand gesammelt`.

## Job-Engine im Client (2026-12-10)

Der erste Prototyp fragte für jeden Block per HTTP nach (scan → goto → mine →
2,5 s schlafen). Messung: 4 Sand = 6 Minuten, obwohl Abbauen selbst 1,3 s dauert.
Deshalb entscheidet jetzt der Client im Tick, wie ein Spieler:

- ein Job sammelt alle Ziele im Radius (nur Blöcke mit Luft darüber, nicht unter
  den Füßen → kein Versanden),
- nimmt bevorzugt Blöcke, die schon in Reichweite sind (kein Weg pro Block),
- wählt automatisch das schnellste Werkzeug aus der Hotbar,
- läuft nur, wenn das Ziel weiter weg ist, und steigt nach dem Abbau in die
  Grube (Drops werden dabei eingesammelt),
- bricht ab, wenn Leben < 6 (kein Weiterbuddeln im Nahkampf).

Gemessen (Server friedlich): 24 Sand 30 s, 64 Sand 90 s → ~1,3 s/Block,
konstant, ohne Todesfälle. Vorher: ~90 s/Block.

Grenzen: Für Stein/Sandstein fehlt noch Werkzeugbeschaffung (Holz → Planks →
Sticks → Pickaxe); ohne Pickaxe dauert Stein ~7,5 s pro Block.

## Architektur (bewusst klein)

- `connector/mod` — Client-Mod mit HTTP-API: `/state /connection /chat /move
  /goto /stop /mine /place /block /inventory /scan`
- `scripts/connector_agent.py` — führt einfache Aufgaben deterministisch aus
  (sammeln via `/job`, laufen, sagen); alles andere geht an das LLM mit denselben Tools.
- `web/src/lib/agent-run.ts` + `/api/agent/{start,status,task,stop,login,import}`
- `scripts/watch_client.py` — Wachhund, Cron `aibrain-client-waechter` (10 min)

## Betrieb

- Client: `sudo systemctl {status,restart} aibrain-client.service`
- Aufgaben-Log: `web/data/agent-task.log`, Run-Zustand: `web/data/client-run.json`
- Cronjobs: `aibrain-client-waechter` (still, 10 min),
  `aibrain-selbsttest` (täglich 08:00, sammelt 1 Sand und meldet es)

## Bekannte Grenzen

- Nur ein Account gleichzeitig (ein Client = ein Login). Zweite Instanz würde
  vom Server gekickt; der Start beendet alte Clients deshalb vorher.
- Sammeln funktioniert für Blöcke in Reichweite des Scans (Radius 24). Weite
  Wege (Biom-Suche) sind noch nicht Teil des Prototyps.
- Frei formulierte Aufgaben hängen am LLM (DeepSeek) und sind langsamer als
  die deterministischen Kurzbefehle.
