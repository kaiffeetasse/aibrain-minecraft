# BIZ-4 · Stream-Modus: Chat steuert den Bot

| Feld | Wert |
|---|---|
| **Epic** | BIZ – Produkt und Erlöse |
| **Priorität** | P2 (Marketing-Standbein, nach BIZ-1/QA-2) |
| **Horizont** | H2 |
| **Aufwand** | L (3–5 Tage) |
| **Abhängig von** | QA-2 (Guard/Panic), WEB-3 (Live-Status), BIZ-1 (Konten) |
| **Quelle** | Projektinhaber 2026-12-08; `docs/MONETIZATION.md` §5 |
| **Status** | offen |

## Ziel

Ein Live-Stream, in dem **Zuschauer den Bot steuern** — sicher, moderiert, mit klaren Regeln:

- **Modus 1 (frei):** `!task holz 20`, `!vote 1`, `!status`.
- **Modus 2 (Abstimmung):** Zwei Optionen, Mehrheit gewinnt, Bot führt aus.
- **Modus 3 (Supporter):** Super Chat/Bits/Abo dürfen priorisieren (Reihenfolge, nicht Spielstärke).

## Umsetzung

1. **Chat-Adapter** mit gemeinsamer Schnittstelle: `TwitchChat` (IRC, kostenlos; Senden 20/30 s)
   und `YouTubeChat` (`liveChatMessages.streamList`, 5 Quota-Units, ~2.000 Abrufe/Tag).
   Quelle: `docs/MONETIZATION.md` §5.
2. **Command-Parser**: `!task <rolle> <aufgabe>`, `!vote <n>`, `!status`, `!help`; Rate-Limit
   pro User (1/2 min), globale Kostenbremse (max. X Aufgaben/Stunde, Budget in €).
3. **Queue mit Moderation:** Aufgaben landen „pending", ein Moderator (oder Auto-Filter) gibt frei;
   verbotene Wörter/Themen (Guard-Liste) werden verworfen.
4. **Overlay** (OBS-Browser-Source): aktuelle Aufgabe, Queue, letzte 5 Chat-Befehle, Kosten, Uhr.
5. **Rechte:** Nur der Kanalinhaber kann Modi umschalten; `!panic` für Mods.
6. **Datenschutz:** Chat-Namen pseudonym, Löschfrist 30 Tage, keine Profilbildung.

## Akzeptanzkriterien

- [ ] AC1 Twitch-Chat `!task lumberjack 10` startet eine Aufgabe, wenn frei; sonst Warteschlange mit Position.
- [ ] AC2 Rate-Limit: zweiter Befehl desselben Users binnen 2 min wird ignoriert + Hinweis.
- [ ] AC3 Kostenbremse stoppt weitere Aufgaben bei erreichtem Stundenbudget (Log + Chat-Hinweis).
- [ ] AC4 `!vote` mit zwei Optionen: Mehrheit wird ausgeführt, Ergebnis im Overlay.
- [ ] AC5 `!panic` (Mod) bricht den laufenden Task in < 2 s ab, Welt unverändert.
- [ ] AC6 Overlay zeigt Queue und Kosten korrekt (Abgleich mit `state/runs.jsonl`).
- [ ] AC7 YouTube-Adapter funktioniert mit einem Test-Livestream innerhalb der Quota.

## Testplan

1. Lokaler Twitch-Testkanal, 10 Befehle, Rate-Limit und Queue prüfen.
2. Abstimmung mit 3 Usern (Mehrheit).
3. Panic während `build_box`.
4. YouTube-Teststream 10 Minuten, Quota-Verbrauch messen.

## Offene Fragen

1. Twitch zuerst, YouTube später? Empfehlung: ja (IRC kostenlos, YouTube-Quota knapp).
2. Dürfen Zuschauer auf **fremden** Servern steuern? Empfehlung: nein, nur auf unserem Stream-Server.
3. Monetarisierung: Super-Chat-Priorität oder nur Abos? CEO-Entscheidung.
