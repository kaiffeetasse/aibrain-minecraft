# QA-Verfahren: Destructive-Action-Guard (QA-2)

Der Guard sitzt im **gemeinsamen Aktionspfad** des Server-Mods: jede Werkzeugausführung des
Agenten (`AgentController`), jeder deterministische Skill (`SkillRunner`) und `/aibrain tool`
gehen durch `Guard.check(...)`. Er ist Konfiguration, kein Sonderfall im Tool: derselbe Code
schützt Lava, TNT, fremde Truhen und geschützte Regionen.

## Modi

| Modus | Wirkung | Audit |
|---|---|---|
| `off` | nichts wird geprüft | nein |
| `warn` | Aktion läuft, Treffer werden protokolliert | ja (`verdict: "warn"`) |
| `block` (Default) | Treffer werden verweigert, der Agent bekommt eine Klartext-Meldung | ja (`verdict: "deny"`) |
| `dry-run` | wie `block` (Plan zeigen, nichts tun; Reserviert für Aufgaben-Pläne) | ja |

Modus wechseln ohne Neustart: `/aibrain guard mode <mode>`, `/aibrain guard on|off`, oder der
Web-Button auf `/connect`. `reload` liest `guard.json` neu von der Platte.

## Datei `guard.json`

Pfad: `<AIBRAIN_DATA_DIR>/guard.json` (Testserver: `testserver-survival/config/aibrain/guard.json`).
Fehlt sie, schreibt der Mod beim ersten Start die Defaults. Beispiel:

```json
{
  "mode": "block",
  "blacklist": ["minecraft:lava", "minecraft:tnt", "minecraft:fire"],
  "whitelist": [],
  "protected_blocks": ["minecraft:chest", "minecraft:furnace"],
  "regions": [
    {"name": "spawn-base", "world": "minecraft:overworld",
     "from": [590, 90, 590], "to": [650, 130, 650]}
  ],
  "per_world": {"minecraft:nether": {"mode": "warn"}},
  "per_bot": {"TestBot": {"whitelist": ["minecraft:tnt"]}},
  "panic": false
}
```

Regeln der Auswertung (`GuardRules.evaluate`):

1. `panic` schlägt alles: jede Aktion wird verweigert.
2. `off` → erlaubt (kein Audit).
3. Ein Ziel auf der **Whitelist** wird durchgelassen — nur dieses Ziel, nicht die ganze Liste
   (AC3: TNT bleibt für alle tabu, für einen Testbot per `per_bot` erlaubt).
4. **Blacklist** verweigert (bzw. protokolliert in `warn`).
5. **protected_blocks** schützt Abbauen/Benutzen fremder Bauten (Truhen, Öfen, Betten …).
6. **Regionen** schützen alles in einem Quader, unabhängig vom Blocktyp.
7. `per_world` / `per_bot` überschreiben Modus und Listen; nicht gesetzte Felder erben.

IDs akzeptieren `minecraft:*_bed`-Wildcards; Namen ohne Namespace werden zu `minecraft:` ergänzt.

## Not-Aus

- `/aibrain guard panic` setzt `panic=true`, `clear` hebt ihn auf.
- Der Server-Tick prüft jede Tick: läuft ein Agent-Task oder ein Skill, wird er abgebrochen und
  `FAIL guard: panic — task stopped` gesetzt. Ein Tick ist die Obergrenze, also < 2 s garantiert.
- Web: Karte „Guard" auf `/connect` mit Modus-Buttons, Panic-Schalter und den letzten drei
  Verweigerungen.

## Audit `telemetry/guard.jsonl`

Eine JSON-Zeile pro Treffer (auch im `warn`-Modus):

```json
{"ts":"2026-12-09T00:55:51","bot":"GuardTest","world":"minecraft:overworld",
 "tool":"mine_block","target":"minecraft:chest","rule":"protected:minecraft:chest",
 "mode":"block","verdict":"deny"}
```

`rule` nennt die auslösende Liste (`blacklist:…`, `protected:…`, `region:…`, `panic`).
`/aibrain guard log` und die Web-Karte lesen die letzten Zeilen.

## Tests

- Unit: `src/test/java/gg/kai/aibrain/guard/GuardTest.java` — Matrix Modus × Liste, Whitelist-
  Ausnahme, Region, per-Bot, Panic; kein Server nötig, `GuardRules` ist rein.
- Live (2026-12-09, `testserver-survival`, RCON 25576):
  - `aibrain guard` → `GUARD mode=block panic=false blacklist=18 whitelist=0 protected=14 regions=0 denials=7`
  - Abbauen einer fremden Truhe → `deny protected:minecraft:chest` im Audit;
  - Stein im Spawn-Quader → `deny region:spawn-base`;
  - Lava → `deny blacklist:minecraft:lava`;
  - `warn` führte aus und protokollierte; `panic` stoppte einen laufenden Task mit
    `FAIL guard: panic — task stopped` in unter einer Sekunde.
- Web: `/connect`-Karte zeigt Modus und die letzten Verweigerungen; Smoke + Screenshots 1440/390
  (`scrollWidth == innerWidth`).

## Grenzen

- **Keine Besitzer-Heuristik pro Block.** „Fremde Bauten" werden über die geschützte Blockliste
  und explizite Regionen abgedeckt, nicht über „wer hat den Block gesetzt". Ein Spielerblock aus
  Stein außerhalb einer Region ist für den Guard ein normaler Stein (AC5 erfüllt über Truhe +
  Region, nicht über eine Heuristik).
- `dry-run` verhält sich heute wie `block`; die Plan-Vorschau ist noch nicht gebaut.
- Der Guard schützt den Mod-Pfad; der Connector (Körper B, fremder Server) hat noch keinen Guard.
