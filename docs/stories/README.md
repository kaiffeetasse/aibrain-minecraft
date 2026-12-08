# Stories – umsetzbare Aufgaben

> Stand 2026-12-07. Jede offene Aufgabe aus `docs/TODO.md`, `docs/BACKLOG.md`,
> `docs/KNOWN_ISSUES.md`, `docs/VISION.md` und `docs/CURRICULUM.md` ist hier als Story
> beschrieben. Ein anderer Entwickler soll sie ohne Rückfragen umsetzen können.
> Jede Story folgt [`_TEMPLATE.md`](_TEMPLATE.md) und enthält:
> - Ausgangslage im Code
> - Schritte mit Dateien und Signaturen
> - prüfbare Akzeptanzkriterien (RCON, NBT oder HTTP, nie die Agentenantwort)
> - Testplan
> - Alternativen
> - „Was wäre, wenn …"
> - offene Fragen
>
> **Status:** Die Stories sind geschrieben. Die Umsetzung hat am 2026-12-07 begonnen; welche
> Story fertig ist, steht im Feld **Status** der jeweiligen Story-Datei (und wird dort beim
> Abschluss aktualisiert). Ein `(?)` markiert eine Annahme, die vor der Umsetzung zu prüfen ist.
> Fertig ist eine Story erst nach der Definition of Done in `docs/TODO.md`.

## Leitlinie: Token-Diät (seit 2026-12-07)

Einfache Dinge laufen **deterministisch ohne LLM**. Dazu gehören Holz fällen, Erz abbauen,
Craften und Zurückschlagen bei einem Angriff. Das LLM übersetzt nur den Wunsch des Nutzers in
Aktionen und prüft am Ende das Ergebnis (TOK-4). Die Intelligenz bleibt in der Reflexschicht
(TOK-3): Greift beim Holzfällen ein Zombie an, tötet der Bot ihn zuerst und arbeitet dann
weiter. Neue Fähigkeiten aus BOT, CMP und CON werden deshalb als Makro-Skills nach TOK-2
gebaut, nicht als neue LLM-Tools. Gemessen wird mit TOK-1, verglichen wird in TOK-8 bzw.
`docs/EXPERIMENTS.md`.

## Empfohlene Reihenfolge

1. **Fundament:** OPS-6 (Labor auf `main` stabil), BOT-1, TOK-1 (Messung), OPS-1
   (reproduzierbare Läufe), OPS-2 (CI).
2. **Token-Diät:** TOK-2 → TOK-3 → TOK-4 → TOK-5 → TOK-7, danach das Experiment TOK-6.
   Die Auswertung TOK-8 läuft ab TOK-1 schrittweise mit.
3. **Zwei Körper gleichwertig:** CON-2 → CON-3 → CON-4, dazu CON-5 und CON-8 → CON-6.
4. **Companion:** CMP-2 → CMP-1 → CMP-4 → CMP-3, dann CMP-13 (Lotse, Coach-Modus) und die
   Fähigkeiten CMP-5 … CMP-12.
5. **Steuerung:** WEB-5 → WEB-1 → WEB-2 → WEB-3/WEB-4/WEB-6.
6. **Lernen:** AI-3 → AI-4/AI-5/AI-7, dazu AI-1 (Routing) und AI-6 (Curriculum).
7. **Messlatte:** IDX-1 (Itemdex) parallel ab TOK-1; liefert die Zahl, an der sich alle
   anderen Stories messen lassen („1 von jedem Item").
8. **Oberfläche/QA:** WEB-7 (Design-System) nach WEB-5, QA-1 (Judge/Guard) parallel zu TOK-3.
9. **Produkt:** BIZ-5 (Recht) vor jedem Verkauf, dann BIZ-1 → BIZ-2 → BIZ-3; BIZ-4 (Stream)
   erst mit QA-2 und WEB-3.

```mermaid
graph LR
  TOK1[TOK-1 Messung] --> TOK2[TOK-2 Makro-Skills] --> TOK3[TOK-3 Reflexe] --> TOK4[TOK-4 Übersetzer/Prüfer] --> TOK5[TOK-5 Intent-Parser]
  TOK2 --> CMP5[CMP-5…12 Fähigkeiten]
  TOK3 --> CMP1[CMP-1 Modi]
  CMP2[CMP-2 Gedächtnis] --> CMP1 --> CMP3[CMP-3 Persönlichkeit]
  CON2[CON-2 Kampf-API] --> CON3[CON-3 Inventar-API] --> CON4[CON-4 RemoteBody-Parität]
  CON8[CON-8 Start/Join] --> CON6[CON-6 Reconnect]
  CON1[CON-1 MS-Login] --> WEB2[WEB-2 Session-Formular]
  CON4 --> WEB2
  WEB5[WEB-5 Sicherheit] --> WEB2
  TOK1 --> WEB6[WEB-6 Kosten] 
  TOK1 --> AI1[AI-1 Routing]
  AI3[AI-3 Skill-Statistik] --> AI4[AI-4 Reflexion]
  TOK2 --> AI5[AI-5 Trace→Skill]
  OPS2[OPS-2 CI] --> OPS3[OPS-3 Release]
  OPS6[OPS-6 Cron-Parallelbetrieb] --> OPS7[OPS-7 Historie]
```

## Übersicht

### TOK – Token-Diät und Experimente

| ID | Titel | Prio | Horizont | Aufwand |
|---|---|---|---|---|
| [TOK-1](TOK-1-token-messung-benchmark.md) | Token- und Erfolgsmessung mit Benchmark-Set — **fertig 2026-12-08** (40 gültige Läufe, 36/40 = 90 %) | P0 | H1/H2 | M |
| [TOK-2](TOK-2-makro-skills.md) | Deterministische Makro-Skills `gather_wood`, `mine_resource`, `obtain_item` — **in Arbeit 2026-12-08** (live grün: B1 3/3+2/2, B2 2/2, `tall-tree` 3/3 mit 0 schwebenden Stämmen, 0 LLM-Calls; offen: dichte Laubdächer ohne Füllmaterial, 10er-Läufe) | P0 | H2 | L |
| [TOK-3](TOK-3-reflexschicht.md) | Reflex- und Unterbrechungsschicht: kämpfen, fliehen, essen, weitermachen — **in Arbeit 2026-12-08** (AC1–AC5 belegt: B7 `wood-under-attack` 10/10 PASS mit `interrupts 1`/`llm_calls 0`, `trees_felled 3 ≤ B1-Median 2+1`; `flee-low-hp` 10/10, `eat-while-working` 10/10; offen: AC6 Fehlalarme, AC7 Agent-Loop, ESCAPE_HAZARD live) | P0 | H2 | L |
| [TOK-4](TOK-4-llm-uebersetzer-pruefer.md) | LLM als Übersetzer und Prüfer: ein Call → Aktionsplan | P1 | H2 | L |
| [TOK-5](TOK-5-intent-parser.md) | Regelbasierter Intent-Parser (de/en) mit LLM-Fallback | P1 | H2 | M |
| [TOK-6](TOK-6-decision-models.md) | Experiment: Decision Models als „System 1" | P2 | H2 | L |
| [TOK-7](TOK-7-kontext-diaet.md) | Prompt- und Kontext-Diät, Cache-Treffer | P1 | H2 | M–L |
| [TOK-8](TOK-8-experimentrahmen.md) | Experimentrahmen A–E, `docs/EXPERIMENTS.md` | P1 | H2 | M |

Belegter Stand der Decision Models (TOK-6, Recherche 2026-12-07):
- **Strands Decider:** läuft lokal, Code unter Apache-2.0.
- **Liquid d1-3B:** offene Gewichte, kommerzielle Nutzung unklar (?).
- **Microsoft-Decision-1:** über OpenRouter, rund 0,042 $ pro 1 Mio. Input-Tokens.
- **pplx-decider:** 27B, nur mit Freigabe (gated).

Die übrigen Modelle sind nur durch Blogs belegt.

### BOT – Robustheit des Server-Bots

| ID | Titel | Prio | Horizont | Aufwand |
|---|---|---|---|---|
| [BOT-1](BOT-1-shelter-night-gruen.md) | `shelter-night` reproduzierbar grün — **fertig 2026-12-07** (3× PASS, Zielzelle exakt, `gaps=0`) | P0 | H1 | M |
| [BOT-2](BOT-2-bauen-mit-material.md) | Bauen über `build_box`, sobald Material da ist | P1 | H1 | M |
| [BOT-3](BOT-3-wandern-vor-crafting.md) | Kein planloses Wandern, wenn das Ziel craftbar ist | P1 | H1 | M |
| [BOT-4](BOT-4-selbstverteidigung.md) | Selbstverteidigung, Deckung, sicherer Respawn | P1 | H1 | L |
| [BOT-5](BOT-5-weite-ziele-und-stufen.md) | Weite Ziele in Etappen, diagonale Stufen | P1 | H1 | M |
| [BOT-6](BOT-6-pfad-gefahren.md) | Pathfinding-Gefahren: Lava, Portale, Lücken | P2 | H1 | L |
| [BOT-7](BOT-7-step-budget-teilziele.md) | Step-Budget messen und an Teilziele koppeln | P1 | H1 | L |
| [BOT-8](BOT-8-inventory-nach-drop.md) | `inventory` = `get_state` nach `drop` | P2 | H1 | S |
| [BOT-9](BOT-9-remove-entfernt-entity.md) | `aibrain remove` entfernt den Spieler wirklich | P1 | H1 | S |
| [BOT-10](BOT-10-bow-llm-timeout.md) | `bow-from-spider`: Timeout einordnen, weitersuchen | P2 | H1 | M |
| [BOT-11](BOT-11-monster-peaceful.md) | Monster gehen nicht durch „Skipping Entity" verloren | P2 | H1 | S |
| [BOT-12](BOT-12-beharrlichkeit.md) | Beharrlichkeit: Auftrag erfüllen statt „no path" (Budget-Retry, Etappen, Umweg, Wiki-Suche) | **P0** | H1 | M |

### CON – Connector (zweiter Körper)

| ID | Titel | Prio | Horizont | Aufwand |
|---|---|---|---|---|
| [CON-1](CON-1-microsoft-login.md) | Microsoft-Login für Online-Mode-Server | P1 | H1 | L |
| [CON-2](CON-2-connector-kampf-api.md) | Connector-API: Kampf | P1 | H1 | L |
| [CON-3](CON-3-connector-inventar-crafting-api.md) | Connector-API: Inventar, Ausrüsten, Crafting | P1 | H1 | L |
| [CON-4](CON-4-remotebody-paritaet.md) | RemoteBody-Parität | P1 | H1 | L |
| [CON-5](CON-5-graben-schuetzt-bauten.md) | Graben schützt Spielerbauten | P1 | H1 | M |
| [CON-6](CON-6-reconnect-haerte.md) | Reconnect-Härte | P2 | H2 | M |
| [CON-7](CON-7-ressourcen-unter-1gb.md) | Ressourcen < 1 GB RSS | P2 | H2 | L |
| [CON-8](CON-8-start-join-haertung.md) | Start/Join-Härtung | P2 | H1 | M |

### CMP – Companion und Spielkönnen

| ID | Titel | Prio | Horizont | Aufwand |
|---|---|---|---|---|
| [CMP-1](CMP-1-modi.md) | Modi: Folgen, Beschützen, Arbeiten, Basis hüten | P1 | H2 | L |
| [CMP-2](CMP-2-gedaechtnis.md) | Gedächtnis: Spieler, Basis, Truhen, Wegpunkte | P1 | H2 | L |
| [CMP-3](CMP-3-persoenlichkeit.md) | Persönlichkeit: Name, Skin, Tonfall | P2 | H2 | L |
| [CMP-4](CMP-4-gute-gewohnheiten.md) | Gute Gewohnheiten (S1) als Habits ohne LLM | P1 | H2 | XL (4.1–4.3) |
| [CMP-5](CMP-5-stripmining-baumfarm.md) | Stripmining und Baumfarm | P1 | H2 | L |
| [CMP-6](CMP-6-schlafen.md) | Schlafen und Spawnpunkt | P1 | H2 | M |
| [CMP-7](CMP-7-landwirtschaft.md) | Landwirtschaft und Tierzucht | P2 | H2 | L |
| [CMP-8](CMP-8-angeln.md) | Angeln (liefert `use_item`) | P2 | H2 | M |
| [CMP-9](CMP-9-dorfbewohner-handel.md) | Dorfbewohner und Handel | P2 | H3 | L |
| [CMP-10](CMP-10-redstone-r1-testharness.md) | Redstone R1 und Schaltungs-Testharness | P2 | H3 | L |
| [CMP-11](CMP-11-navigation.md) | Navigation, Wegpunkte, Nether 1:8 | P1/P2 | H2 | L |
| [CMP-12](CMP-12-nether-end-sicher.md) | Nether und End sicher | P2 | H2 | L |
| [CMP-13](CMP-13-lotse-coach.md) | Lotse: Coach-/Guide-/Lehr-/Pruefungsmodus (Farmen, Redstone, Nether, Enderdrache) | P1 | H2 | L |

### WEB – Steuerung

| ID | Titel | Prio | Horizont | Aufwand |
|---|---|---|---|---|
| [WEB-1](WEB-1-client-manager.md) | Client-Manager für mehrere Connector-Clients | P1 | H1 | L |
| [WEB-2](WEB-2-session-formular.md) | Session-Formular „Server-IP → Bot joint → Aufgabe" | P1 | H1 | L |
| [WEB-3](WEB-3-web-live.md) | Web live: Status, Queue, Verlauf, Karte | P1 | H2 | XL (3a–3c) |
| [WEB-4](WEB-4-chat-steuerung.md) | Chat-Steuerung im Spiel | P1 | H2 | L |
| [WEB-5](WEB-5-web-sicherheit.md) | Web-Sicherheit: Token, Rate-Limits, Audit | P1 | H1 | M |
| [WEB-6](WEB-6-kosten-pro-aufgabe.md) | Kosten pro Aufgabe im Dashboard | P2 | H2 | M |
| [WEB-7](WEB-7-artex-design-system.md) | Design-System + Shell nach ARTEX-Vorbild (radix, cva, geist, recharts, cmdk, biome) | P1 | H2 | L |
| [WEB-8](WEB-8-einfacher-einstieg.md) | Ein-Feld-Einstieg: Server-IP + Chat-Aufgabe, Chat wird die Konsole (P0) | **P0** | H1 | M |

### AI – Modelle und Lernen

| ID | Titel | Prio | Horizont | Aufwand |
|---|---|---|---|---|
| [AI-1](AI-1-modell-routing.md) | Modell-Routing klein/groß | P1 | H2 | L |
| [AI-2](AI-2-adaptive-mod-kompatibilitaet.md) | Adaptive Mod-Kompatibilität | P1 | H2 | L |
| [AI-3](AI-3-skill-statistik-retrieval.md) | Skill-Statistik und Retrieval | P1 | H2 | M |
| [AI-4](AI-4-reflexion-nach-fehlschlag.md) | Reflexion nach Fehlschlag | P2 | H2 | M |
| [AI-5](AI-5-trace-zu-skill.md) | Trace → Skill (Voyager-Prinzip) | P2 | H2 | L |
| [AI-6](AI-6-curriculum-capability-matrix.md) | Curriculum nach Fähigkeitsloch | P2 | H2 | M |
| [AI-7](AI-7-playbooks-aus-curriculum.md) | Playbooks aus `CURRICULUM.md` | P2 | H2 | M |

### OPS – Labor, CI, Betrieb

| ID | Titel | Prio | Horizont | Aufwand |
|---|---|---|---|---|
| [OPS-1](OPS-1-reproduzierbare-labor-laeufe.md) | Reproduzierbare Labor-Läufe | P1 | H1 | L |
| [OPS-2](OPS-2-ci-github-actions.md) | CI mit GitHub Actions | P1 | H1 | M |
| [OPS-3](OPS-3-release-versionierte-jars.md) | Release, versionierte Jars | P2 | H2 | M |
| [OPS-4](OPS-4-konfig-validierung-doctor.md) | Konfig-Validierung und `doctor` | P1 | H1 | M |
| [OPS-5](OPS-5-oeffentliche-bestenliste.md) | Öffentliche Bestenliste je LLM | P2 | H2 | XL |
| [OPS-6](OPS-6-parallelbetrieb-cron-und-entwicklung.md) | Labor-Cron und Entwicklung ohne Konflikte — **Schritte 1–4 fertig/entschieden 2026-12-07** (Union-Merge, `run_id`/`host`/`commit`, deterministisches `PROGRESS.md`, `serverlock.py`/`flock`, `sync_repo.sh --branch main` + `check.sh --quick`, Git-Hooks, direkter Push statt PR); offen: nur macOS-Nachweis AC4b | P0 | H1 | M |
| [OPS-7](OPS-7-multi-version.md) | Ein Server, viele Client-Versionen (ViaVersion/ViaBackwards; 26.4 + ältere Clients) + Update-Runbook | P1 | H1 | M |
| [OPS-8](OPS-8-port-26-4.md) | Nativer Port auf Minecraft 26.4 (Command-API-Migration); Branch `mc-26.4` | P1 | H1 | M |
| [OPS-7](OPS-7-repo-historie-verkleinern.md) | Repo-Historie verkleinern (optional) | P2 | H2 | S |

### QA – Prüfverfahren

| ID | Titel | Prio | Horizont | Aufwand |
|---|---|---|---|---|
| [QA-1](QA-1-bot-qa-konzepte.md) | Judge-Schicht, Destructive-Guard und Offline-Selbsttest (Konzepte aus `minecraft-bot-qa`) | P2 | H2 | M |
| [QA-2](QA-2-guard-konfigurierbar.md) | Destructive-Guard schaltbar/konfigurierbar (Modi, Black-/Whitelist, Panic, Audit) | P2 | H2 | S |

Der Mineflayer-Bot-Kit des Bundles ist 1.21.x und für 26.3 unbrauchbar; übernommen werden die
Ideen, nicht der Code.

### BIZ – Produkt und Erlöse

| ID | Titel | Prio | Horizont | Aufwand |
|---|---|---|---|---|
| [BIZ-1](BIZ-1-free-tier-entitlements.md) | Free Tier, Entitlements und harte Quoten | P1 | H2 | M |
| [BIZ-2](BIZ-2-spezialisten-rollen.md) | Spezialisten-Agenten (Holzfäller, Erzsucher, Miner, Bauarbeiter, Alchemist, Farmer, Wächter) | P1 | H2 | M |
| [BIZ-3](BIZ-3-billing.md) | Bezahlung, Lizenzen, Rechnungen (Stripe, USt, Idempotenz) | P1 | H2 | M |
| [BIZ-4](BIZ-4-stream-modus.md) | Stream-Modus: Chat/Abstimmung/Supporter steuern den Bot | P2 | H2 | L |
| [BIZ-5](BIZ-5-recht-und-eula.md) | Recht: EULA/Usage Guidelines, Kennzeichnung, DSGVO | P0 vor Verkauf | H1 | S |

Grundlage und Preise: **[docs/MONETIZATION.md](../MONETIZATION.md)** (Produktleiter, Unit Economics,
Stream, Rechtsrahmen). Der Free-Tier ist Funnel, nicht Wohltat; Spezialisten sind billiger, weil sie
weniger Tools und deterministische Skills haben.

### IDX – Itemdex (Nordstern, `docs/VISION.md` §11)

| ID | Titel | Prio | Horizont | Aufwand |
|---|---|---|---|---|
| [IDX-1](IDX-1-itemdex-ledger.md) | Ledger, `/aibrain itemdex`, Dashboard: „1 von jedem Item" | P1 | H2 | M |

Der Itemdex ist die Messlatte über allen Epics: Abdeckung in Prozent, Kosten pro Item,
Fehlerklassen. Er ersetzt kein Epic, sondern macht Fortschritt vergleichbar.

## Verworfen oder angepasst

- **Serverregeln erkennen und Bot kennzeichnen** (TODO P2, „Offene Entscheidungen" 3): Am
  2026-12-07 entschieden, dass Blockmate ein Companion für **private** Server ist und
  **nicht** gekennzeichnet wird (VISION, Entscheidungstabelle). Es gibt dafür keine Story.
  Fremde Server betritt der Bot nur auf ausdrücklichen Wunsch seines Besitzers (WEB-2).
- **„Ein Gehirn oder zwei?"** (TODO, Offene Entscheidung 4): Entschieden ist P0-3, also ein
  Java-Agent mit zwei Körpern über `BodyBackend`. Was noch fehlt, regeln CON-2 bis CON-4.

## Offene Entscheidungen für den Projektinhaber

Gesammelt aus den Stories. Die Story nennt jeweils eine Empfehlung.

| Thema | Frage | Story |
|---|---|---|
| Login | Eigene Azure-App mit Mojang-Freigabe oder vorerst MinecraftAuth? Ein gekauftes Konto pro Bot? | CON-1 |
| Reconnect | Auf fremden Servern standardmäßig zurück zur letzten Position laufen? | CON-6 |
| Schutz | Reicht eine heuristische Schutzliste für Spielerbauten als erster Schutz? | CON-5 |
| Gehirn | Gehirn für Fremdserver: Brain-Host oder eigener Dienst? Wo laufen Clients in Produktion? | WEB-1/2 |
| Rechte | Darf `friend` den Modus `guard` setzen? Gast-Rechte im Chat? | CMP-1, WEB-4 |
| Persona | Standard-Persona und Sprache, Skin-Quelle (MineSkin oder eigener Account) | CMP-3 |
| Habits | Gewohnheiten standardmäßig an? | CMP-4 |
| Gedächtnis | Pro Bot oder geteilt? | CMP-2 |
| Spielregeln | Erzsuche durch Wände (X-Ray) erlauben? Bot aus der Schlafquote nehmen? Inventar nach Tod im Nether wiederherstellen? Fremde Arbeitsblöcke abbauen? Tiere nur auf Befehl töten? | CMP-5/6/9/12 |
| Nether | Ohne Goldrüstung oder Feuerzeug nur warnen oder verweigern? | CMP-12 |
| Modelle | Neue DeepSeek-Modellnamen (`deepseek-chat` abgelöst?), `thinking` aus? | AI-1 |
| Lernen | Lehren in generierte `docs/LESSONS.md` oder direkt in LEARNINGS? Agent-Skills nur als Kandidaten? | AI-4, AI-5 |
| Labor | Step-Budget ≥ 250 oder `max_steps` je Szenario? Easy + `doMobSpawning false` statt peaceful? Timeout als INFRA? `temperature` 0 für Messläufe? | BOT-7, BOT-10, BOT-11, OPS-1 |
| Kosten | Token-Budget pro Tag? Echte Preise in `llm.price`? Kosten öffentlich in der Bestenliste? Welche drei Modelle zahlt wer? | TOK-1, WEB-6, OPS-5 |
| Produkt | **Entschieden 2026-12-08: erstes Produkt = Task-Paket (50 Aufgaben, 4,99 €) + Spezialist „Holzfäller" (3,99 €/Monat).** Reihenfolge BIZ-1 → BIZ-2 → BIZ-3 → BIZ-5; Stream (BIZ-4) bleibt P2. | BIZ-1…5 |
| Repo | **Entschieden 2026-12-07: kein Branch-Schutz, kein PR-Zwang** — Cron und Entwickler pushen direkt auf `main`, aber nur nach `fetch` + `merge` + `check.sh --quick`. Offen: Historie umschreiben (Force-Push, OPS-7)? Mod auf Modrinth (OPS-3)? | OPS-6, OPS-7, OPS-3 |

## Fehlende Stories (noch zu schreiben)

- AI: eigenständiges Gehirn als Dienst für Fremdserver (siehe WEB-1/2).
- CON: Chat-Eingang im Connector (für WEB-4 auf Fremdservern).
- OPS: zweiter Testserver mit Online-Mode (für CON-1).

## Sicherheitsbefund (2026-12-07)

In der öffentlichen Historie liegen alte `server.properties` mit einem RCON-Passwort
(Testserver aus der Zeit vor Docker). Es weicht vom heutigen Passwort in `.env` ab. Wer die alten
Testserver noch betreibt, ändert es dort (OPS-7, Teil 0).
