# BIZ-1 · Free Tier, Entitlements und harte Quoten

| Feld | Wert |
|---|---|
| **Epic** | BIZ – Produkt und Erlöse |
| **Priorität** | P1 (Voraussetzung für jede Zahlung) |
| **Horizont** | H2 |
| **Aufwand** | M (2–3 Tage) |
| **Abhängig von** | WEB-5 (Auth/Token), BIZ-3 (Billing) |
| **Quelle** | Projektinhaber 2026-12-08; `docs/MONETIZATION.md` §2/§4 |
| **Status** | offen — entschieden 2026-12-08: erstes Produkt ist das Task-Paket; Quoten sind die Voraussetzung. |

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

- [ ] AC1 Free-Account kann genau 20 Aufgaben starten; die 21. wird mit klarer Meldung abgelehnt.
- [ ] AC2 Zwei parallele Starts bei 1 verbleibender Aufgabe → genau einer läuft (atomar).
- [ ] AC3 Monatswechsel setzt Free-Kontingent zurück, Pack-Guthaben nicht.
- [ ] AC4 Free-Account kann keinen fremden Server verbinden (Whitelist greift).
- [ ] AC5 `state/usage.jsonl` erlaubt Abrechnung je Account (Summe stimmt mit `runs.jsonl`).
- [ ] AC6 Admin kann Guthaben setzen; Änderung ist im Audit-Log.

## Testplan

1. Unit: Quota-Logik, Race, Reset.
2. E2E: Free-Account über die Web-Konsole 21 Aufgaben starten.
3. Fremdserver-Verbindung versuchen → verweigert.

## Offene Fragen

1. Zählt eine fehlgeschlagene Aufgabe? Empfehlung: nein, nur gestartete mit Agenten-Lauf.
2. Guthaben-Verfall 12 Monate? Empfehlung: ja (rechtlich als Bonus kennzeichnen).
