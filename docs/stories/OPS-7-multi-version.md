# OPS-7 · Ein Server, viele Client-Versionen (26.3, 26.4, ältere)

| Feld | Wert |
|---|---|
| **Epic** | OPS – Betrieb und Deployment |
| **Priorität** | P1 |
| **Horizont** | H1 (26.4-Unterstützung, sobald ViaVersion sie anbietet) |
| **Aufwand** | M (1–2 Tage Via-Stack + Testmatrix), Runbook D (fortlaufend) |
| **Abhängig von** | – (Mod bleibt server-seitig; keine Client-Installation nötig) |
| **Quelle** | Projektinhaber 2026-12-08: „mach den Server kompatibel für viele Versionen (z. B. auch 26.4)" |
| **Status** | in Arbeit — **Via-Stack läuft (2026-12-08)**: ViaFabric 0.4.22 + ViaVersion/ViaBackwards 5.12.4, Protokoll-Proben für 1.21.4 (769) und 1.21.9 (774) akzeptiert; echte Client-Joins + 26.4 offen |

## Ziel

Spieler sollen mit **ihrer** Client-Version joinen können, ohne dass jeder den Mod installiert:
`mc.kai.gg` bleibt auf einer Serverversion (heute 26.3), **ViaVersion + ViaBackwards** übersetzen
zwischen Client und Server. Der Agent läuft unverändert server-seitig weiter.

## Umsetzung 2026-12-08 (erster Schritt live)

- Installiert in `aibrain-mc/data/mods/`: **ViaFabric 0.4.22+197-26.x**, **ViaVersion 5.12.4**,
  **ViaBackwards 5.12.4**. ViaVersion meldet: `detected server version: 26.3 (777)`.
- Stolperstein (dokumentiert): ViaVersion/ViaBackwards allein starten auf Fabric **nicht** —
  sie verlangen `viafabric >= 0.4.14`. Der Server blieb beim ersten Versuch im Crash-Loop, bis
  ViaFabric nachgezogen war.
- Protokoll-Proben gegen `mc.kai.gg:25565` (Login Start + UUID): **26.3 (777), 1.21.4 (769),
  1.21.9 (774)** erhalten alle eine Encryption Request → Via übersetzt.
- **26.4 (778) geht noch nicht:** am Release-Tag (2026-12-08) hat Via keine 26.4-Builds
  (Modrinth 0, CI vom 05./07.12.), der Client bekommt „Incompatible client". Lösung: auf
  ViaBackwards warten **oder** nativ portieren → **OPS-8** (Branch `mc-26.4`, Compile grün,
  Runtime-Blocker in der Command-API).
- Bot `AIBrain` nach dem Neustart neu gespawnt (`list` zeigt ihn), Mod unverändert.

## Ist-Zustand vor der Umsetzung (belegt 2026-12-08)

- Server: Fabric 0.20.1, MC **26.3** (Protokoll 777), Mod `aibrain.jar` + `fabric-api.jar`.
- Kein Via-Stack installiert → **jeder** Client muss exakt 26.3 sein, sonst
  `Incompatible client! Please use 26.3`.
- Modrinth-Stand (geprüft 2026-12-08): ViaVersion und ViaBackwards unterstützen bis **26.3**;
  26.4 ist noch nicht veröffentlicht — Via-Support dafür erscheint üblicherweise Tage nach dem
  MC-Release. Die Story ist deshalb zweistufig: Stack jetzt, 26.4 sobald verfügbar.

## Lösung

### A. Via-Stack (sofort)

| Mod | Zweck | Version |
|---|---|---|
| **ViaVersion** | ältere Clients → neuerer Server (z. B. 1.21.x auf 26.3) | aktuellste für 26.3 |
| **ViaBackwards** | neuere Clients → älterer Server (z. B. 26.4-Client auf 26.3) | aktuellste |
| ViaRewind (optional) | 1.8–1.12-Clients | nur wenn gewünscht |

Installation in `aibrain-mc` (pils): Jars nach `data/mods/`, Neustart, `ViaVersion`-Log prüfen
(`ViaVersion started`), dann Testmatrix. Konfiguration: `config/viaversion/config.yml`
(`checkforupdates: true`, `proxy-protocol: false`).

### B. Versions-Update-Runbook (26.3 → 26.4)

1. **Erkennen:** täglicher Cron prüft Mojangs Versionsmanifest (`version_manifest_v2.json`) und die
   Modrinth-Endpunkte von ViaVersion/Fabric API; Änderung → Meldung, **kein** Auto-Update.
2. **Vorbereiten:** Branch `mc-26.4`, `gradle.properties` (Minecraft-/Loader-/API-Version), Loom-Update,
   Mappings prüfen; `./gradlew build` + Selbsttest-Szenarien (`scripts/lab.py`).
3. **Beweisen:** kompletter Lab-Lauf (11 Szenarien) + ein Live-Lauf auf einer Kopie des Servers;
   Mod-Jar mit neuer Version bauen, **altes Jar behalten**.
4. **Rollen:** Container stoppen, Welt-Backup, Jar tauschen, starten, Smoke (`mc.kai.gg`-Handshake),
   Rollback = altes Jar zurück (Ziel: < 5 Minuten).
5. **Dokumentieren:** `docs/HANDOVER.md` (Versionstabelle), `CHANGELOG`.

### C. Anzeige in der Konsole

`/api/version` (öffentlich, ohne Secrets) liefert Serverversion und unterstützten Clientbereich;
die Konsole zeigt z. B. „26.3 · Clients 1.21.4 – 26.4 (Via)". Grundlage: Ping-Antwort
(`version.name`, `protocol`) plus Via-Konfiguration.

## Akzeptanzkriterien

- [ ] AC1 **Baseline:** 26.3-Client joint (Handshake-Probe + echter Client), `list` zeigt ihn.
- [ ] AC2 **Älterer Client:** 1.21.4-Client joint über ViaVersion; Bewegen, Abbauen, Setzen,
      Inventar (Kiste) funktionieren; Beleg über Connector-Log/RCON-Inventar.
- [ ] AC3 **Neuerer Client:** sobald 26.4 veröffentlicht ist und ViaBackwards es unterstützt, joint
      ein 26.4-Client ohne Änderung am Server; sonst dokumentierter Blocker mit Datum und Via-Version.
- [ ] AC4 **Agent unverändert:** `gather_wood`/`mine_resource` laufen weiter, während ein fremder
      Client verbunden ist; Beleg: `state/runs.jsonl` + Inventar-Delta.
- [ ] AC5 **Update-Runbook:** auf einer Kopie durchgespielt — 26.4-Build (oder simuliert mit 26.3-Dummy)
      → Tests grün → Rollback auf altes Jar in < 5 min, mit Zeitstempeln belegt.
- [ ] AC6 **Monitoring:** Cron meldet neue MC-/Via-Versionen, ohne automatisches Update (Meldung enthält
      Version, Quelle, empfohlene Aktion).

## Testmatrix

| Client | Erwartung | Werkzeug |
|---|---|---|
| 26.3 | baseline, ohne Via | Handshake + echter Client |
| 26.2 / 26.1 | joinbar über ViaVersion | Handshake (Protokollnummer) + Connector |
| 1.21.4–1.21.9 | joinbar über ViaVersion/ViaBackwards | Connector-Client dieser Version |
| 26.4 | joinbar, sobald ViaBackwards unterstützt | Connector 26.4 + echter Client |
| 1.8.9 | nur mit ViaRewind (optional, P2) | – |

## Risiken

- ViaVersion kostet ~1–3 ms pro Paket und kann bei vielen Spielern CPU ziehen → Messung im Lauf.
- Der Mod nutzt ausschließlich Vanilla-Pakete (keine Custom-Payloads) → gute Via-Kompatibilität;
  bei neuen Blöcken (26.4) muss der Mod neu gebaut werden, damit er sie kennt.
- 26.4 kann Mapping-Änderungen bringen → Runbook statt Ad-hoc-Fix.

## Nicht Teil dieser Story

- Client-seitige Mods/Connector-Versionen (CON-*): dort bleibt jede Client-Version an ihre MC-Version
  gebunden.
- Netzwerk-Proxy (Velocity + mehrere Backends): erst wenn mehrere Serverversionen parallel laufen sollen.
