# BIZ-2 · Spezialisten-Agenten (Berufe) als Produkt

| Feld | Wert |
|---|---|
| **Epic** | BIZ – Produkt und Erlöse |
| **Priorität** | P1 (Kern der Preisdifferenzierung) |
| **Horizont** | H2 |
| **Aufwand** | M (2–4 Tage für 3 Rollen) |
| **Abhängig von** | TOK-2 (Makro-Skills), BIZ-1 (Entitlements) |
| **Quelle** | Projektinhaber 2026-12-08; `docs/MONETIZATION.md` §3 |
| **Status** | in Arbeit — **2026-12-09 01:50: alle acht Berufe als Preset**. `config/aibrain/roles/{lumberjack,miner,prospector,builder,alchemist,farmer,guard,angler}.json` sind die einzige Quelle (Gradle packt sie als `/roles/*.json`, das Web liest dieselben Dateien). Belege: `./gradlew build` + **194 Tests** (6 RolePreset-Tests: alle acht lesbar, eindeutige Namen, jeder Tool-Name existiert im Build, jede Rolle hat ihr Signatur-Tool und nicht das des Nachbarn); live auf `127.0.0.1:25576`: `aibrain role list` nennt alle acht, `aibrain role <id>` schaltet (16/17/19/14/14 von 40 Tools), je zwei verbotene Tools pro neuer Rolle werden **mit Namen** abgelehnt (`tool not available for role 'farmer': attack`); erster echter LLM-Lauf unter `farmer` („pflanze 2 Fichten-Setzlinge“) nach **18 s** mit `place_block`+`scan_blocks`-Verifikation, 6 LLM-Aufrufe, 0,0026 $; im Web liefert `GET /api/roles` acht Presets + Alleskönner, die Rollenkarte rendert alle neun Chips (1440/390 ohne Overflow, `scrollWidth == innerWidth`, `getComputedStyle` geprüft, Screenshots `/tmp/biz2-roles-{1440,390}.png`), die Maske der Rolle „Angler“ zeigt Kann/Kann-nicht und „14 Tools registriert“. **Nachtrag 2026-12-09 02:45**: Telemetrie trägt jetzt `role` (Default `allrounder`), sodass Läufe ohne Handbuch-Zuordnung zählbar sind; `gather_wood` unter `lumberjack` lief mit **0 LLM-Calls**, aber `gained 35` statt 20 und `floating_logs_left 79` (Altlasten der nicht zurückgesetzten Welt) → AC2 bleibt offen. AC4: ein sauberer `farmer`-Lauf (4 Calls, 0,000817 $), vier weitere Versuche scheiterten an DeepSeek-Timeouts (0 Calls, 150 s) — Matrix n ≥ 5 wartet auf stabiles API-Fenster + Welt-Reset (OPS-1). Rollenwechsel während einer Aufgabe bewusst gesperrt. |

## Ziel

Rollen-Presets, die **weniger können und deshalb billiger sind**:

`lumberjack`, `prospector`, `miner`, `builder`, `alchemist`, `farmer`, `guard`, `angler`.

Jedes Preset definiert: erlaubte Tools, Makro-Skills, System-Prompt, Preisstufe, Icon, Anzeigename
(„Holzfäller", „Erzsucher", „Minenarbeiter", „Bauarbeiter", „Alchemist", „Farmer", „Wächter", „Angler").

## Umsetzung

1. `config/aibrain/roles/<role>.json`: `tools[]`, `skills[]`, `prompt`, `limits`, `price_tier`.
2. `AgentController` lädt die Rolle beim Start; Tools außerhalb der Liste sind **nicht registriert**
   (nicht nur verboten) → kürzerer Prompt, weniger Fehlgriffe.
3. Jede Rolle hat eine **Capability-Maske** für die Web-Konsole (was kann sie, was nicht).
4. Drei Rollen zuerst: `lumberjack` (nutzt TOK-2 `gather_wood`), `miner` (`mine_resource`),
   `builder` (`build_box`); Rest als Konfiguration nachziehen.
5. Messung: Erfolgsquote und Kosten pro Rolle in `docs/EXPERIMENTS.md` (E-002 Rollenvergleich; erster Stand
   2026-12-09: farmer vs. allrounder bei gleicher Aufgabe).

## Akzeptanzkriterien

- [x] AC1 `agent.role=lumberjack` registriert nur die erlaubten Tools; ein `place_block`-Versuch
  endet mit „tool not available for role" (kein stiller Fallback). Beleg 2026-12-08 19:49: `aibrain role
  lumberjack` → `tools 15/40`, `aibrain tool place_block {…}` → `tool not available for role 'lumberjack':
  place_block (allowed: …)`, ebenso `build_box`; `scripts/roles_check.py` prüft beides reproduzierbar.
- [ ] AC2 Holzfäller erledigt „20 Holz“ mit **0 LLM-Calls** nach dem ersten Erfolg (Skill-Routine).
  Teilbeleg: `aibrain tool gather_wood {"count":2}` unter der Rolle endet mit `"llm_calls":0` (19:49),
  aber nur 8/10 Stämmen und einer am Boden hängenden Baumspitze (`floating_logs_left:1`) — der saubere
  20-Holz-Lauf unter der Rolle fehlt noch.
- [x] AC3 Drei Rollen laufen live, jede mit eigenem Prompt und eigener Capability-Maske im Web. Beleg:
  `lumberjack 15/40`, `miner 15/40`, `builder 17/40` per RCON; `GET /api/roles` liefert alle vier Presets
  mit `capabilities.can/cannot`, die Karte „Rolle" auf `/connect` rendert sie (DOM-Text geprüft).
- [ ] AC4 Kosten pro Aufgabe je Rolle sind gemessen und in `EXPERIMENTS.md` dokumentiert.
  Stand 2026-12-09: **zwei** Läufe derselben Aufgabe („Geh 3 Blöcke nach vorne“) unter `farmer` und `allrounder`
  (6 vs. 8 LLM-Aufrufe, 0,00262 vs. 0,00198 $, 11,6 vs. 19,4 s, E-002); die Matrix über alle acht Berufe fehlt.
- [x] AC5 Eine Rolle lässt sich ohne Codeänderung über JSON anpassen (Test: Tool hinzufügen). Beleg:
  `testserver-survival/config/aibrain/roles/lumberjack.json` mit `place_block` in `tools` →
  `aibrain role reload` meldet `tools 16/40`, derselbe `place_block`-Aufruf läuft jetzt (scheitert nur an
  `no minecraft:dirt in inventory`); Datei entfernt + reload → wieder `15/40` und Rollenfehler.

## Umsetzungsnotizen (2026-12-08)

- Laden: `<server>/config/aibrain/roles/<id>.json` überschreibt das Jar-Preset; fehlt die Datei, gilt
  `/roles/<id>.json` aus dem Jar. Das Repo-Verzeichnis `config/aibrain/roles/` ist die Quelle, aus der
  `processResources` die Jar-Kopien erzeugt — keine zweite Textfassung.
- Ein Preset ohne `tools[]` wird abgelehnt (`tools[] is empty`), damit ein Tippfehler nicht versehentlich
  alle Tools freischaltet.
- Unbekannte Tool-Namen in einem Preset werden beim Setzen geloggt (`not in this build`), aber nicht
  als Fehler behandelt: ein Preset darf ein Tool nennen, das ein älterer Build nicht hat.
- `maxSteps` der Rolle wirkt als Obergrenze (`min(global, role)`), das globale Budget bleibt die Decke.
- Rollenwechsel während einer laufenden Aufgabe wird verweigert (`FAIL role: agent busy …`), weil das
  Modell die alte Schema-Liste schon im Kontext hat.

## Testplan

1. Rolle starten, verbotenes Tool aufrufen → klare Ablehnung.
2. Je Rolle eine typische Aufgabe live, Ergebnis per RCON/NBT.
3. Kostenvergleich Allrounder vs. Spezialist bei gleicher Aufgabe.

## Offene Fragen

1. Dürfen Rollen kombinierbar sein („Holzfäller + Farmer" als Bundle)? Empfehlung: ja, als Bundle-Preis.
2. Ein Bot pro Rolle oder Rollenwechsel zur Laufzeit? Empfehlung: fest pro Instanz (klarer Preis).
