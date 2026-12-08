# BIZ-2 · Spezialisten-Agenten (Berufe) als Produkt

| Feld | Wert |
|---|---|
| **Epic** | BIZ – Produkt und Erlöse |
| **Priorität** | P1 (Kern der Preisdifferenzierung) |
| **Horizont** | H2 |
| **Aufwand** | M (2–4 Tage für 3 Rollen) |
| **Abhängig von** | TOK-2 (Makro-Skills), BIZ-1 (Entitlements) |
| **Quelle** | Projektinhaber 2026-12-08; `docs/MONETIZATION.md` §3 |
| **Status** | offen — entschieden 2026-12-08: erster Spezialist ist der Holzfäller (gather_wood); Start nach TOK-2 AC8. |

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

- [ ] AC1 `agent.role=lumberjack` registriert nur die erlaubten Tools; ein `place_block`-Versuch
  endet mit „tool not available for role" (kein stiller Fallback).
- [ ] AC2 Holzfäller erledigt „20 Holz" mit **0 LLM-Calls** nach dem ersten Erfolg (Skill-Routine).
- [ ] AC3 Drei Rollen laufen live, jede mit eigenem Prompt und eigener Capability-Maske im Web.
- [ ] AC4 Kosten pro Aufgabe je Rolle sind gemessen und in `EXPERIMENTS.md` dokumentiert.
- [ ] AC5 Eine Rolle lässt sich ohne Codeänderung über JSON anpassen (Test: Tool hinzufügen).

## Testplan

1. Rolle starten, verbotenes Tool aufrufen → klare Ablehnung.
2. Je Rolle eine typische Aufgabe live, Ergebnis per RCON/NBT.
3. Kostenvergleich Allrounder vs. Spezialist bei gleicher Aufgabe.

## Offene Fragen

1. Dürfen Rollen kombinierbar sein („Holzfäller + Farmer" als Bundle)? Empfehlung: ja, als Bundle-Preis.
2. Ein Bot pro Rolle oder Rollenwechsel zur Laufzeit? Empfehlung: fest pro Instanz (klarer Preis).
