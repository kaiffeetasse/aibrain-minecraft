# BIZ-1 · Free Tier, Entitlements und harte Quoten

| Feld | Wert |
|---|---|
| **Epic** | BIZ – Produkt und Erlöse |
| **Priorität** | P1 (Voraussetzung für jede Zahlung) |
| **Horizont** | H2 |
| **Aufwand** | M (2–3 Tage) |
| **Abhängig von** | WEB-5 (Auth/Token), BIZ-3 (Billing) |
| **Quelle** | Projektinhaber 2026-12-08; `docs/MONETIZATION.md` §2/§4 |
| **Status** | **fertig 2026-12-09** (alle ACs belegt; Bot-Anzahl folgt mit WEB-1, Kauf/Webhook mit BIZ-3) — **M1 2026-12-08 19:22**: Quoten-Engine live. `web/src/lib/tiers.ts` (Tarif-Tabelle), `accounts.ts` (JSON-Store unter `AIBRAIN_DATA_DIR`, atomarer Lock + Temp-Rename, Monatsreset/13-Monats-Verfall), `quota.ts` (Prüfung+Dekrement **vor** RCON, Free-Laufzeitdeckel per Stop-Timer), `/api/quota`, `/api/admin/account` (Audit in `data/audit.jsonl`), Verbrauch in `state/usage.jsonl` (start/finish je Aufgabe), Badge+Wasserzeichen auf `/connect`. 25 Vitest (8 neue Quota-Fälle) + Live-E2E: 20×200, 21.→429, zwei parallele Starts bei 1 Rest → genau ein 200, Fremdhost →403, Task-Laufzeit 6 s mit 1,5-s-Testdeckel → `aibrain stop` nach 1 s. Offen: WEB-1 (Bot-Anzahl), BIZ-3 (Kauf/Webhook, Guthaben aufladen), AC3-Monatswechsel live (nur mit injizierter Uhr belegt). **2026-12-09 05:00 Rollen-Besitz geschlossen (BIZ-1 × BIZ-2)**: `roleGate()` in `web/src/lib/quota.ts` bindet den Spezialist-Tarif an **genau eine** Rolle — eine fremde Rolle wird vor RCON mit `role_not_entitled` (403) abgelehnt, verbraucht nichts und wechselt den Bot nicht; freie/pack50/allrounder/operator-Tarife dürfen jedes Preset starten (Monatszähler bleibt die Grenze). `startTask` nimmt die Rolle an, `consumeTask` bucht die **ausgeführte** Rolle (vorher `account.role` = null bei freien Tarifen). Connect, Rollenwechsel und Task-Start prüfen dasselbe Gate. Belege: 78 Vitest (2 neue), live `specialist`/`lumberjack` → Connect mit `guard` 403 mit Klartext („Der Spezialist-Tarif enthält nur „Holzfäller“ …“), Server blieb `ROLE lumberjack || tools 15/40`, echter Task `20261209-045629-685f` („Moved 2 blocks … arrived=true“), Ledger `role: lumberjack`, `used` 13→14; Drawer im Spezialist-Tarif: Select „Holzfäller“, Hinweis, andere Optionen `disabled` (1440/390, `scrollWidth == innerWidth`); zurück auf `free` → Wechsel auf Wächter und zurück live; Deploy Smoke 8/8. **2026-12-09 AC5 geschlossen**: die Finish-Zeile trägt jetzt die `task_id` des Mods, echte Laufzeit und LLM-Kosten; vorher buchte der Web-Pfad 74 ms und „ok“ direkt nach dem Dispatch. `scripts/usage_reconcile.py` verbindet beide Dateien exakt (live: 13 Starts = 13 Finishes, 2 mit `task_id`, 11 Alt-Zeilen als `legacy`, 12 LLM-Aufrufe, 0,0037 $; 6 Unit-Tests). |

## Ziel

Ein Nutzer kann den Dienst **kostenlos ausprobieren** und stößt an **harte, im Code erzwungene**
Grenzen — nicht an UI-Hinweise:

| Tier | Bots | Aufgaben/Monat | Max. Laufzeit | Server | Extras |
|---|---|---|---|---|---|
| free | 1 | 20 | 5 min | nur eigene/whitelisted | kein Gedächtnis, Wasserzeichen |
| pack50 | 1 | 50 Guthaben (12 Mon.) | 60 min | eigene | alle Fähigkeiten |
| specialist | 1 | unbegrenzt (Rolle) | 60 min | 1 | Rollen-Preset |
| allrounder | 3 | 300 | 120 min | 2 | Gedächtnis, Priorität |
| operator | 10 | 1000 | 120 min | 1 Server | Admin-Log, SLA |

## Umsetzung

1. `Account` + `Entitlement` (Tier, Guthaben, Reset-Datum, Server-Whitelist) in der Web-DB.
2. **Zähler im Ausführungspfad**: jeder Task-Start prüft `quota.can_start(account, role)` und
   dekrementiert atomar; Verbrauch in `state/usage.jsonl` (Account, Task, Laufzeit, Kosten).
3. Free-Tier: Server-Whitelist (nur Hosts, die der Nutzer als Eigentümer bestätigt hat),
   Warteschlange mit niedriger Priorität, Wasserzeichen im Dashboard.
4. Harte Fehlermeldungen mit Upgrade-Hinweis („20/20 Aufgaben verbraucht — Paket kaufen").
5. Admin: Guthaben manuell setzen (Support), Audit-Log.
6. Tests: Quota-Erschöpfung, Doppelklick/Parallel-Start (Race), Reset zum Monatswechsel.

## Akzeptanzkriterien

- [x] AC1 Free-Account kann genau 20 Aufgaben starten; die 21. wird mit klarer Meldung abgelehnt.
  Beleg: Vitest + live `[200×20, 429×1]`, Meldung „20/20 Aufgaben verbraucht — Paket kaufen …“.
- [x] AC2 Zwei parallele Starts bei 1 verbleibender Aufgabe → genau einer läuft (atomar).
  Beleg: zwei gleichzeitige HTTP-POSTs → 200 + 429, `used=20`; Unit-Test zusätzlich.
- [x] AC3 Monatswechsel setzt Free-Kontingent zurück, Pack-Guthaben nicht.
  Beleg: Unit-Test mit injizierter Uhr (Dez 20/20 → Jan 1/20; Pack 5→3 Guthaben bleibt 3).
  Live nicht möglich ohne Monatswartezeit.
- [x] AC4 Free-Account kann keinen fremden Server verbinden (Whitelist greift).
  Beleg: live `192.168.178.107` → 403 `server_not_whitelisted` (Free-Whitelist nur `127.0.0.1`).
- [x] AC5 `state/usage.jsonl` erlaubt Abrechnung je Account (Summe stimmt mit `runs.jsonl`).
  Beleg 2026-12-09: jede `finish`-Zeile trägt `taskId`, `llmUsd`, `llmCalls` und die echte Laufzeit aus
  `telemetry/usage.jsonl` (`aibrain task` gibt die id zurück, der nächste Status-Poll schließt die Zeile ab;
  Session-Ende schließt offene Zeilen als `unknown`). Live: Ledger-Finish `20261209-014001-4dd7` = Telemetrie
  (11 563 ms, 4 Calls, 0,00169 $); `scripts/usage_reconcile.py` meldet 13/13 Zeilen, 0 offen, 2 exakt verbunden,
  11 Alt-Zeilen als `legacy` (vor dem Join-Key), Exit 0. **Nach dem Redeploy 2026-12-09 02:17 erneut live**: Aufgabe „Geh 2 Blöcke nach vorne“ → Finish-Zeile mit `task_id 20261209-021719-0302`, 7 730 ms, 5 Calls, 0,00099 $; Reconcile 14/14, 0 offen, 3 exakt verbunden. `state/runs.jsonl` bleibt QA-Log; `--runs` zeigt die
  Schnittmenge (derzeit 0, weil QA-Läufe keine Konten haben).
- [x] AC6 Admin kann Guthaben setzen; Änderung ist im Audit-Log.
  Beleg: `POST /api/admin/account` → `data/audit.jsonl` mit actor + before/after.

## Testplan

1. Unit: Quota-Logik, Race, Reset.
2. E2E: Free-Account über die Web-Konsole 21 Aufgaben starten.
3. Fremdserver-Verbindung versuchen → verweigert.

## Offene Fragen

1. Zählt eine fehlgeschlagene Aufgabe? Empfehlung: nein, nur gestartete mit Agenten-Lauf.
2. Guthaben-Verfall 12 Monate? Empfehlung: ja (rechtlich als Bonus kennzeichnen).
