# BIZ-2 · Spezialisten-Agenten (Berufe) als Produkt

| Feld | Wert |
|---|---|
| **Epic** | BIZ – Produkt und Erlöse |
| **Priorität** | P1 (Kern der Preisdifferenzierung) |
| **Horizont** | H2 |
| **Aufwand** | M (2–4 Tage für 3 Rollen) |
| **Abhängig von** | TOK-2 (Makro-Skills), BIZ-1 (Entitlements) |
| **Quelle** | Projektinhaber 2026-12-08; `docs/MONETIZATION.md` §3 |
| **Status** | in Arbeit — **2026-12-08 Rollen-Presets live**: `config/aibrain/roles/{lumberjack,miner,builder}.json` sind die einzige Quelle (Gradle packt sie als `/roles/*.json` ins Jar, das Web liest dieselben Dateien), `RolePreset` + `ToolRegistry.filtered` registrieren je Rolle nur die Allowlist, `/aibrain role [list\|reload\|<name>]` schaltet zur Laufzeit, Rolle überschreibt den System-Prompt und darf `maxSteps` nur senken; Web: `/api/roles` + Rollenkarte auf `/connect` mit Capability-Maske, Session-Route setzt `aibrain role <id>` vor jedem Start und weist Skills außerhalb der Rolle mit 400 `skill_not_in_role` ab (ohne Quota-Verbrauch). Offen: AC4 (Kosten je Rolle), AC2 nur als Skill-Lauf mit `llm_calls:0` belegt (kein sauberer 20-Holz-Lauf), Rollenwechsel während einer Aufgabe bewusst gesperrt. |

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
5. Messung: Erfolgsquote und Kosten pro Rolle in `docs/EXPERIMENTS.md` (E-002 Rollenvergleich).

## Akzeptanzkriterien

- [x] AC1 `agent.role=lumberjack` registriert nur die erlaubten Tools; ein `place_block`-Versuch
  endet mit „tool not available for role" (kein stiller Fallback). Beleg 2026-12-08 19:49: `aibrain role
  lumberjack` → `tools 15/40`, `aibrain tool place_block {…}` → `tool not available for role 'lumberjack':
  place_block (allowed: …)`, ebenso `build_box`; `scripts/roles_check.py` prüft beides reproduzierbar.
- [ ] AC2 Holzfäller erledigt „20 Holz" mit **0 LLM-Calls** nach dem ersten Erfolg (Skill-Routine).
  Teilbeleg: `aibrain tool gather_wood {"count":2}` unter der Rolle endet mit `"llm_calls":0` (19:49),
  aber nur 8/10 Stämmen und einer am Boden hängenden Baumspitze (`floating_logs_left:1`) — der saubere
  20-Holz-Lauf unter der Rolle fehlt noch.
- [x] AC3 Drei Rollen laufen live, jede mit eigenem Prompt und eigener Capability-Maske im Web. Beleg:
  `lumberjack 15/40`, `miner 15/40`, `builder 17/40` per RCON; `GET /api/roles` liefert alle vier Presets
  mit `capabilities.can/cannot`, die Karte „Rolle" auf `/connect` rendert sie (DOM-Text geprüft).
- [ ] AC4 Kosten pro Aufgabe je Rolle sind gemessen und in `EXPERIMENTS.md` dokumentiert.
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
