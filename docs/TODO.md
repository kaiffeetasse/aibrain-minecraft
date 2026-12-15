# TODO und Ideen

> **Aktuelle, priorisierte Aufgabenliste: [ROADMAP.md](ROADMAP.md)** (Stand 15.12.).
> Dieses Dokument ist Historie (PO-Plan 08.12.).

> **Aktueller PO-Plan (vom CEO genehmigt am 2026-12-08, 15:57).** Reihenfolge nach
> Wirkung, nicht nach Liste:
> 0. **BOT-12 (P0, CEO 2026-12-08)** — Beharrlichkeit: „no path“ ist kein Ergebnis. Budget-Retry,
>    Etappen, Umweg, Wiki-/Scan-Suche; Auftrag endet nur mit Erfolg oder belegtem `BLOCKED`.
>    Abnahme: „fäll 10 Fichten“ ab Spawn auf `mc.kai.gg` ohne Teleport.
> 1. **TOK-2 AC8** — 20-Block-Stamm vollständig fällen, 0 schwebende Logs; Cancel/Status
>    ehrlich (Known Issues #26/#27). Abnahme: Lab-Szenario `tall-tree`, 3 Läufe, Weltprobe 0.
> 2. **TOK-3 Reflexschicht** — angegriffen → kämpfen → weiterarbeiten, ohne LLM.
> 3. **IDX-1 Itemdex** — Ledger + `/aibrain itemdex status`, Abdeckung als Messlatte.
> 4. **OPS-6-Rest** — nur macOS-Nachweis AC4b (braucht den Mac).
>
> **Geparkt bis zum Ende (PO 11.12.): Politur.** Flüssige Bewegung statt abruptem
> Versetzen, Blickführung, gesendete Abbau-/Platzier-Animationen, sichtbarer
> Werkzeugwechsel. Eigene Liste mit Abnahmekriterien und Reihenfolge:
> **[POLISH-BACKLOG.md](POLISH-BACKLOG.md)** (Roadmap-Stufe C5). Wird **nicht** vom
> Nachtbau angefasst — erst Bauen, Farmen, Portal.
> 4c. **OPS-8 (CEO 2026-12-08):** 26.4-Port — Command-API migrieren, Server starten, Lab 11/11,
>    dann mc.kai.gg umstellen (Rollback-Jar bereit). Bis dahin bleibt 26.4 extern blockiert.
> 4b. **OPS-7 (CEO 2026-12-08):** Multi-Version-Server — ViaVersion + ViaBackwards installieren,
>    Testmatrix 1.21.x/26.2/26.3/26.4; Update-Runbook für Versionssprünge.
> 4d. **WEB-8 (P0, CEO 2026-12-08):** Ein-Feld-Einstieg — nur Server-IP + Chat-Aufgabe, danach Chat-Konsole.
> 5. **Produkt (CEO 2026-12-08):** Task-Paket + Holzfäller — BIZ-1 (Quoten) → BIZ-2 (Rolle) →
>    BIZ-3 (Stripe) → BIZ-5 (Recht) vor dem ersten Verkauf; BIZ-4 Stream bleibt P2.
>    **BIZ-3-Kern fertig 2026-12-09** (Webhook, Idempotenz, Kündigungsfrist, `/preise`);
>    es fehlen Stripe-Keys + Steuer-Entscheidung (AC4) — `docs/BILLING.md`.
> P2 bleibt P2: TOK-6/E-001 (Decision Models) erst nach TOK-3/TOK-5/TOK-8.
> Jeder Lauf endet grün, committet, gepusht und dokumentiert (HANDOVER §7.1).

> Stand 2026-12-06. Priorisiert nach Nutzen für das Projektziel: „Ein Agent, der
> alles kann, was ein Spieler kann — auf eigenen und fremden Servern, schnell und
> nachweisbar."
> Jede Aufgabe nennt ein **Abnahmekriterium (AC)**, das unabhängig prüfbar ist.
>
> **Ausführliche, umsetzbare Stories** zu allen offenen Punkten liegen in
> [`docs/stories/`](stories/README.md). Jede Story nennt Schritte, Akzeptanzkriterien, Testplan,
> Alternativen und offene Fragen. Seit 2026-12-07 gilt die Leitlinie **Token-Diät**: Einfache
> Dinge laufen deterministisch ohne LLM (Epic TOK).

## Definition of Done (Projektregel)

Eine Aufgabe ist fertig, wenn

1. der Code gebaut ist (`./gradlew build` bzw. `connector/mod`-Build),
2. ein **Live-Test** das Verhalten belegt (RCON/NBT/Weltzustand, nicht die Agenten-Antwort),
3. `docs/PROGRESS.md` oder `state/runs.jsonl` den Lauf enthält,
4. neue Erkenntnisse in `docs/LEARNINGS.md` stehen und
5. `docs/CAPABILITIES.md` / `KNOWN_ISSUES.md` aktualisiert sind.

---

## P0 — als Nächstes (nächste 1–2 Sitzungen)

### P0-0 · Cron zieht vorher immer den neuesten Stand — **erledigt 2026-12-06**
`scripts/sync_repo.sh` (stash → `git pull --rebase --autostash` → stash pop) ist
Schritt 0 im Cronjob `cbe2160c3223`. Beleg: Skript lief mit `HEAD 33e0b9a -> 33e0b9a`,
Exit 0; Job-Prompt enthält den Schritt.

### P0-1 · Survival-Komplettlauf verifizieren — **erledigt 2026-12-07** (Lauf 9, 7/7, `state/runs.jsonl` `survival-full`)
**Warum:** Letzter großer Lauf ist gescheitert; der Fix ist gebaut, aber ungeprüft.
**Wie:** `python3 scripts/lab.py --next` bzw. `python3 scripts/survival_test.py`; Log und
`state/runs.jsonl` auswerten; bei Fehlschlag Ursache isolieren (nicht mehrere Fixes
gleichzeitig).
**AC:** Ein Lauf ohne `/give`, `/summon`, `/fill` endet mit `PASS`; Inventar per
`data get entity` belegt; `docs/PROGRESS.md` aktualisiert.

### P0-2 · Graben im Connector-Pathfinder
**Warum:** Ohne Graben ist der Client in Wald/Hügel nutzlos (Known Issue #1).
**Wie:** `Pathfinder` um Kanten erweitern, deren Block `getDestroyProgress > 0` hat
(Kosten 5); beim Erreichen `continueDestroyBlock`; Pfad nach 1–2 Blöcken neu planen.
**AC:** Bot läuft 20 Blöcke durch ein bewaldetes Gebiet, ohne manuell gegraben zu haben;
`/state` endet mit `arrived`, ein RCON-Blockcheck belegt den Durchbruch.

### P0-3 · Connector als Körper für den AIBrain-Agenten
**Warum:** Zwei Gehirne (Java-Agent und Python-Agent) sind Duplikation. Ziel: derselbe
Agent, zwei Körper.
**Wie:** Im Server-Mod ein `BodyBackend`-Interface: `LocalBody` (ServerPlayer) und
`RemoteBody` (HTTP an `127.0.0.1:18799`). Tools `move_to`, `mine_block`, `place_block`,
`get_state` wählen das Backend per Config (`body: local|remote`).
**AC:** `/aibrain task "…"` mit `body: remote` löst Aktionen im headless Client aus,
verifiziert per Connector-API **und** RCON.

### P0-4 · `shelter-night` grün bekommen — **erledigt 2026-12-07** (drei Läufe PASS, Details in KNOWN_ISSUES #20)
**Warum:** Einziges Szenario, das schon bestand und jetzt reproduzierbar offen war
(23 Läufe, letzter 20:17: `walls closed 2/4`, Bot stand außerhalb; Known Issue #20).
**Wie (umgesetzt):** `WalkTask` präzise Zielzelle (`FINAL_ARRIVE` 0,25 + `inGoalCell`),
`BuildBoxTask` läuft auf die Innenzelle (`minY+1`) und deren Mitte, Dach von außen nach innen
mit einem Nachversuch, `shelter-night` mit `start_inventory` 64 Erde.
**AC:** Drei Läufe PASS mit Bot-Innenposition — belegt 23:42:23 / 23:42:47 / 23:43:22,
`floor(pos) == floor(start)`, Distanz zur Zellmitte 0,000.

### P1-1 · Microsoft-Login für Online-Mode-Server
Device-Code-Flow, Token-Cache, `--accessToken`/`--uuid`/`--userType msa`.
**AC:** Join auf einem `online-mode=true`-Server; `/list` zeigt den Namen; Rejoin ohne
neuen Login.

### P1-2 · Connector: Kampf und Inventar
`/attack` (nächste Entity, Cooldown), `/use` (Entity/Block), `/inventory`, `/equip`,
`/drop`.
**AC:** Zombie im Client getötet (Entity-Query leer), Inventar-API zeigt die Drops.

### P1-3 · Multi-Client-Verwaltung
Ein kleiner Manager (Python) startet/stoppt Clients, vergibt Ports, prüft `/state`,
schreibt Logs; Grundlage für „Server-IP im Web eingeben".
**AC:** Zwei Clients parallel auf zwei Servern, beide steuerbar, sauber beendbar.

### P1-4 · Web: Session-Formular
Eingabe von Server-IP/Port/Name → Manager startet Client → Statusanzeige (online, Pos.,
Health) → Task-Eingabe.
**AC:** Über die Web-Konsole gestarteter Client joint und führt einen Task aus;
Status aktuallisiert sich ohne Reload.

### P1-5 · Reproduzierbare Labor-Läufe
Frische Welt pro Lauf (Template kopieren oder `/fill`-Reset), Seed fixieren.
**AC:** Drei Läufe desselben Szenarios liefern dasselbe Ergebnis.

### P1-6 · Guides für Drittmods
`list_mods` → pro Mod eine Quelle (Modrinth-Beschreibung, GitHub-README/-Wiki) laden,
kategorisieren, cachen; `guide_search` durchsucht auch Mod-Guides.
**AC:** Frage zu einem Block aus einer installierten Testmod wird aus deren Doku
beantwortet, Quelle im Ergebnis.

---

## P2 — Ideen und größere Vorhaben

### Selbstverbesserung / Lernen
- **Skill-Statistik:** Erfolgsquote je Skill (Anwendungen/Erfolge) speichern und im
  Prompt nur Skills mit guter Quote priorisieren.
- **Reflexion:** Nach jedem Fehlschlag automatisch eine kurze Lehre in `LEARNINGS.md`
  und als Skill-Kandidat speichern (bisher manuell).
- **Curriculum:** Das Stundenlabor wählt das nächste Szenario nach größtem
  Fähigkeitsloch (Abdeckung der Capability-Matrix), nicht nach Liste.
- **Trace→Skill:** Erfolgreiche Tool-Sequenzen automatisch zu einem benannten Skill
  zusammenfassen (Voyager-Prinzip), inkl. Vorbedingungen.
- **Retrieval:** Skills nach Task-Ähnlichkeit (Embedding oder Stichwort-Overlap)
  auswählen statt alle in den Prompt zu hängen.

### Fähigkeiten
- **Handel/Dörfer:** Villager-Interaktion, Handelsfenster.
- **Redstone:** Schaltungen setzen und testen (Hebel, Druckplatte, Tür, Kolben).
- **Landwirtschaft:** Felder anlegen, ernten, nachpflanzen, Tiere züchten.
- **Angeln:** Rute, Wurf, rechtzeitiges Einholen.
- **Nether/End:** Portale sicher bauen, Ressourcen sammeln, Rückweg.
- **Schlafen:** Bett bauen/benutzen, Nacht überspringen.
- **Karten/Koordinaten:** Wege merken, Basislager wiederfinden.
- **Mod-Interop:** Energie/Maschinen (z. B. Create, Mekanism) über Block-Entities
  erkennen, `use_block` mit Slots; Rezepte aus Mod-JSON lesen.

### Connector
- **Performance:** kleine Auflösung, VSync aus, Renderdistanz minimal; VirGL/GPU.
- **Mehrere Bots:** gemeinsamer Asset-Ordner, ein Prozess pro Bot, Port-Pool.
- **Reconnect-Härte:** Kick/Disconnect-Gründe auswerten, Backoff, Whitelist-Hinweis.
- **Screenshot-Endpoint** (nur zur Diagnose, nicht als Steuerung) — bewusst kein
  Vision-Loop.

### Betrieb und Qualität
- **CI:** GitHub Actions für `./gradlew build test` und Lint der Python-Skripte.
- **Release:** versionierte Jars, Installationsanleitung, Modrinth/CurseForge-Upload.
- **Persistenz:** Inventar und Position über Neustarts (Known Issue #4).
- **Sicherheit:** Token-Pflicht für alle Web-Endpunkte, Rate-Limits, Audit-Log, Cookie-Login,
  `viewer`-Rolle und CSRF-Origin — 2026-12-09 **fertig** (WEB-5 AC3/AC4/AC6/AC9 live geprüft);
  offen nur WEB-1 (ein Konto bindet die Sitzung).
- **Recht:** Prüfpaket + Entwurfsseiten (`docs/LEGAL.md`, `/recht/*`) — 2026-12-09 fertig; offen:
  Anwaltstermin und echte Impressum-Angaben (BIZ-5 AC5).
- **Kosten:** Token-Verbrauch pro Aufgabe messen und im Dashboard anzeigen.
- ~~**Serverregeln erkennen**~~ — verworfen 2026-12-07 (private Server, keine
  Kennzeichnung; siehe `docs/stories/README.md`).

---

## Offene Entscheidungen

1. **Login-Strategie:** eigener Microsoft-Account pro Bot oder ein Account mit
   mehreren Sessions? (Technisch: je Client ein Token.)
2. **Hosting:** Connector-Clients lokal beim Nutzer oder zentral auf einem Server mit
   GPU? (Kosten vs. Latenz.)
3. ~~**Rechtliches/Kennzeichnung**~~ — entschieden 2026-12-07: Companion für private
   Server, keine Kennzeichnung (VISION). Fremde Server nur auf Wunsch des Besitzers.
4. ~~**Ein Gehirn oder zwei?**~~ — entschieden mit P0-3: ein Java-Agent, zwei Körper
   (`BodyBackend`). Rest in CON-2…CON-4.
5. Weitere offene Entscheidungen aus den Stories: siehe
   [`docs/stories/README.md`](stories/README.md#offene-entscheidungen-für-den-projektinhaber).

---

## Wie man eine Aufgabe übernimmt

1. Issue/Backlog-Eintrag wählen (`docs/BACKLOG.md` oder oben).
2. `docs/HANDOVER.md` §4 lesen und die Umgebung starten.
3. Kleinsten Test schreiben, der das gewünschte Verhalten prüft (live, per RCON).
4. Fix implementieren, Test grün, Dokumentation aktualisieren.
5. Commit mit `kaiffeetasse <qyp@web.de>`; keine Secrets, keine Weltdaten committen.
