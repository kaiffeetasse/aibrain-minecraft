# Bezahlung und Tarife (BIZ-3)

> Stand 2026-12-09. Der Code ist fertig und lokal belegt; **echte Zahlungen sind noch nicht
> scharf**, weil kein Stripe-Konto/Key im Repo liegt. Was fehlt, steht unten unter „Offen".

## Produkte (einzige Preisquelle: `web/src/lib/tiers.ts` + `web/src/lib/billing.ts`)

| Produkt | Preis | Abrechnung | Wirkung |
|---|---|---|---|
| Task-Paket 50 (`pack50`) | 4,99 € | einmalig | 50 Aufgaben als Guthaben, 12 Monate gültig |
| Spezialist (`specialist`) | 3,99 €/Monat | Abo | eine Rolle (Holzfäller, Farmer, …), unbegrenzte Aufgaben der Rolle |
| Allrounder (`allrounder`) | 9,99 €/Monat | Abo | alle Fähigkeiten, 300 Aufgaben/Monat, 3 Bots |
| Server-Betreiber (`operator`) | 24,99 €/Monat | Abo | bis 10 Bots, 1000 Aufgaben/Monat |

Der Client schickt **nur eine Produkt-ID**; Betrag und Modus kommen aus der Server-Tabelle
(`checkoutParams()`), damit ein manipulierter Browser nicht für 1 Cent kaufen kann (AC5).

## Ablauf

1. `POST /api/billing/checkout {product}` (Token/Cookie wie jede Konsolen-API) → Stripe-Checkout-URL.
   Ohne `STRIPE_SECRET_KEY` antwortet die Route `503 billing_unconfigured`, und `/preise` zeigt
   „noch nicht eingerichtet" statt eines toten Buttons.
2. Stripe schickt `checkout.session.completed` an `POST /api/billing/webhook`. Die Route prüft die
   HMAC-Signatur (`t=…,v1=…` über `"<t>.<body>"`, Toleranz 300 s) und wendet das Ereignis über
   `handleEvent()` an. Kein Konsolen-Token: die Signatur ist die Authentifizierung.
3. `handleEvent()` ist **idempotent über die Event-ID** (`data/billing.json` → `seen`). Ein Replay
   ändert nichts (AC2). Der Tier/das Guthaben liegt im Account-Store (`data/accounts.json`), die
   Buchung landet zusätzlich in `data/billing.json` (`purchases`) und `data/audit.jsonl`.
4. `customer.subscription.updated` mit `cancel_at_period_end` setzt `cancelAt`; der Tarif bleibt bis
   dahin. `reconcile()` senkt auf `free`, sobald der Zeitpunkt erreicht ist — aufgerufen beim
   Task-Start (`startTask`) und bei jeder Status-Abfrage, also nie „unbemerkt weiter gratis" (AC3).
   `customer.subscription.deleted` senkt sofort.

## Testmodus (ohne Geld, ohne Stripe-Konto)

```
AIBRAIN_BILLING_MODE=test
```

- `/preise` zeigt ein gelbes Band „Testmodus: Käufe sind kostenlos".
- Der Kaufknopf führt zu `/api/billing/test-purchase`, das **denselben** Webhook-Pfad benutzt:
  es baut das Stripe-Ereignis, signiert es mit dem Webhook-Secret, prüft die Signatur und ruft
  `handleEvent()`. Damit sind Signatur, Idempotenz und Entitlement im Test wirklich durchlaufen.
- Außerhalb von `test` antwortet die Route `404`. **Nie in Produktion setzen.**

## Konfiguration

| Variable | Zweck |
|---|---|
| `AIBRAIN_BILLING_MODE` | `test` = lokale Testkäufe; sonst entscheidet `STRIPE_SECRET_KEY` |
| `STRIPE_SECRET_KEY` | Stripe-API-Key (`sk_live_…` / `sk_test_…`); ohne ihn ist Bezahlung aus |
| `STRIPE_WEBHOOK_SECRET` | `whsec_…` aus dem Stripe-Dashboard; im Testmodus Default `whsec_test_local` |
| `AIBRAIN_PUBLIC_URL` | Basis für `success_url`/`cancel_url`, wenn der Proxy-Host abweicht |

## Steuern, Rechnungen, Widerruf

- **Offene Entscheidung des CEO/Steuerberaters:** Kleinunternehmerregelung §19 UStG oder
  Regelbesteuerung + Stripe Tax. Der Code rechnet keine Steuer; Preise sind als Brutto gedacht.
- Rechnungen erzeugt Stripe (Hosted Checkout + Customer Portal). Pflichtangaben (AC4) sind damit
  erst mit echtem Stripe-Konto prüfbar.
- Digitale Leistung: `/preise` lässt den sofortigen Beginn und das Erlöschen des Widerrufsrechts
  bestätigen (§ 356 Abs. 5 BGB). Der genaue Wortlaut gehört in BIZ-5 (Recht).
- Kulanz/Rückerstattung: heute nur über das Stripe-Dashboard; ein Admin-Button mit Audit-Log ist
  noch nicht gebaut.

## Support-Fälle

| Fall | Verhalten |
|---|---|
| Doppelklick auf „Kaufen" | zwei Checkout-Sessions, aber zwei verschiedene Event-IDs → zwei Käufe. Stripe-Checkout ist idempotent pro Session; UI deaktiviert den Knopf während des Klicks. |
| Webhook kommt doppelt | zweite Antwort `duplicate`, kein zweites Guthaben. |
| Webhook ohne gültige Signatur | `400 signature_bad_signature` / `signature_stale`, nichts wird gebucht. |
| Abo gekündigt | Tarif läuft bis `cancelAt`, dann `free`; `/preise` zeigt das Datum. |
| Zahlung fehlgeschlagen | `invoice.payment_failed` setzt `status: past_due`, Tarif bleibt (Stripe-Wiederholung). |
| Konto unbekannt | Ereignis wird `ignored`, aber mit Event-ID vermerkt; keine Endlos-Retries. |

## Offen (ehrlich)

1. **Stripe-Konto + Keys** (Test und Live) — ohne sie bleibt `mode: off`.
2. **Steuer-Entscheidung** (Kleinunternehmer vs. Regelbesteuerung) und Stripe-Tax-Setup.
3. **Rollenpreise:** §3 der MONETIZATION nennt je Beruf 2,99–4,99 €, der Tarif ist heute pauschal
   3,99 €. Eine Preisstaffel pro Rolle wäre eine Produktentscheidung.
4. **Kundenportal / Rechnungslink / Refund-Button** im Web (heute nur Stripe-Dashboard).
5. **Abo-Wechsel** (Upgrade mitten im Monat, Prüfung des Restguthabens) ist nicht modelliert.
