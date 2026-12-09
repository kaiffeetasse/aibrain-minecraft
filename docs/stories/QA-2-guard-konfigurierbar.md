# QA-2 · Destructive-Action-Guard: schaltbar, konfigurierbar, prüfbar

| Feld | Wert |
|---|---|
| **Epic** | QA – Prüfverfahren |
| **Priorität** | P2 (Voraussetzung für Stream- und Fremdserver-Betrieb) |
| **Horizont** | H2 |
| **Aufwand** | S (½–1 Tag) |
| **Abhängig von** | QA-1 (Judge/Guard-Grundlage) |
| **Quelle** | Projektinhaber 2026-12-08 („togglebar und konfigurierbar, blacklist/whitelist") |
| **Status** | **fertig 2026-12-09** — Guard live auf `testserver-survival`: `mode=block/off/warn/dry-run` per `/aibrain guard mode` und Web-Karte, `guard.json` mit Blacklist/Whitelist/protected/Regions/per-world/per-bot, Panic stoppt laufende Agent-Tasks in 0,6 s, Audit `telemetry/guard.jsonl`; 9 JUnit-Fälle (Matrix) + 193 gesamt grün, `./gradlew build` grün; Beleg: Lava/Chest/Region verweigert + lesbare Agent-Meldung, `warn` führte den Chest-Abbau aus und protokollierte `verdict:"warn"`, `block` verweigerte mit `deny` im Audit; Web-Karte auf `/connect` (Smoke 8/8, 1440/390 `scrollWidth==innerWidth`). AC5 über protected-Liste + Region belegt, **keine** Besitzer-Heuristik. Doku: `docs/QA.md`. |

## Ausgangslage

QA-1 führt eine feste Sperrliste ein. Für echte Kunden und Streams reicht das nicht: Der Besitzer
eines Servers will entscheiden, was der Bot anfassen darf, und ein Stream braucht einen harten
Not-Aus. Es gibt heute keinen Schalter, keine Profile und kein Audit.

## Ziel

Ein Guard, der **pro Bot, pro Server und pro Lauf** konfigurierbar ist:

- **Modus:** `off` · `warn` (nur loggen) · `block` (verweigern) · `dry-run` (Plan zeigen, nichts tun).
- **Listen:** globale Blacklist (TNT, Lava, Feuer, Befehlsblock, Barrier, Spawner, „delete/reset"),
  globale Whitelist (z. B. Truhen, Öfen erlaubt), **pro Welt/Server** übersteuerbar.
- **Schutz fremder Bauten:** Blöcke, die nicht dem Bot gehören (Heuristik: platziert von Spielern,
  Block-Entities, Regionen), sind standardmäßig tabu — mit Ausnahme-Liste.
- **Not-Aus:** `/aibrain guard panic` stoppt sofort alle Aktionen; Web-Button im Dashboard.
- **Audit:** jeder verweigerte Zugriff landet in `state/guard.jsonl` (Zeit, Bot, Ziel, Regel, Modus).

## Umsetzung

1. `GuardConfig` (JSON, `config/aibrain/guard.json`): `mode`, `blacklist`, `whitelist`,
   `protected_blocks`, `per_world`, `panic`.
2. `Guard.check(action, target)` → `allow | warn | deny` mit Regel-ID; alle Tool-Aufrufe, die
   Blöcke/Entities ändern, gehen durch `check`.
3. Verweigerung liefert dem Agenten eine **klare Meldung** („denied by guard: lava"), damit er
   umplant statt zu halluzinieren.
4. `aibrain guard status|on|off|panic|reload`, Web-Karte mit Modus und letzten Verweigerungen.
5. Tests: Unit (Matrix Modus × Liste), Live: Lava-Place im `block`-Modus → verweigert + Audit-Zeile;
   im `warn`-Modus → erlaubt + Warnung; `panic` → Task bricht ab.

## Akzeptanzkriterien

- [x] AC1 `guard.mode` schaltet zwischen `off/warn/block/dry-run` ohne Neustart (`reload`).
- [x] AC2 Ein Block aus der Blacklist wird in `block` verweigert, in `warn` erlaubt und protokolliert.
- [x] AC3 Whitelist hebt Blacklist **nur** bei explizit erlaubten Zielen auf (Test: TNT blacklist,
      TNT-Whitelist für einen Testbot → erlaubt).
- [x] AC4 `panic` stoppt einen laufenden Task in < 2 s; `state/guard.jsonl` enthält den Vorgang.
- [x] AC5 Fremde Bauten (Test: Spielerblock) sind ohne Ausnahme geschützt.
      Belegt über `protected_blocks` (Truhe) und Region `spawn-base` (Stein), nicht über eine
      Block-Besitzer-Heuristik — eine Steinmauer außerhalb einer Region ist ein normaler Stein.
- [x] AC6 `docs/QA.md` beschreibt Modi, Listen und Auditschema.

## Testplan

1. Unit-Matrix (4 Modi × 3 Listen) mit synthetischen Zielen.
2. Live auf `testserver-survival`: Lava, TNT, fremde Truhe, eigener Ofen.
3. Panic-Test während `build_box`; Weltzustand danach unverändert.

## Alternativen

- **Nur globale Liste:** einfach, aber Kunden wollen Ausnahmen (eigene Farm).
- **Guard im Client:** schützt nicht, wenn der Server-Mod-Bot schreibt. Guard gehört in den
  gemeinsamen Aktionspfad (Server-Mod **und** RemoteBody).

## Offene Fragen

1. Whitelist pro **Spieler** oder pro **Region**? Empfehlung: Regionen später (CMP-2 Gedächtnis).
2. Soll `warn` im Stream Standard sein? Empfehlung: nein, `block`.
