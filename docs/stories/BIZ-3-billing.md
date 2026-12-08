# BIZ-3 · Bezahlung, Lizenzen und Rechnungen

| Feld | Wert |
|---|---|
| **Epic** | BIZ – Produkt und Erlöse |
| **Priorität** | P1 (vor dem ersten zahlenden Kunden) |
| **Horizont** | H2 |
| **Aufwand** | M (2–3 Tage) |
| **Abhängig von** | BIZ-1 |
| **Quelle** | `docs/MONETIZATION.md` §7/§9 |
| **Status** | offen |

## Ziel

Ein zahlender Kunde kann in **unter 2 Minuten** kaufen und sofort spielen — mit korrekter
Rechnung, USt und ohne manuelle Arbeit.

## Umsetzung

1. **Anbieter:** Stripe Checkout (Hosted) für Karten/PayPal; keine Kartendaten bei uns.
2. **Produkte:** `pack50` (einmalig), `specialist` (Abo), `allrounder` (Abo), `operator` (Abo).
3. **Entitlement-Sync:** Webhook `checkout.session.completed` / `customer.subscription.*` →
   Account-Tier setzen; idempotent über Event-ID.
4. **Rechnungen:** Stripe Tax (USt-ID, Reverse Charge) oder Kleinunternehmerregelung §19 UStG,
   solange Umsatz < 25.000 €/Jahr — Entscheidung des CEOs.
5. **Kulanz/Rückerstattung:** Admin-Button, Audit-Log; 14-Tage-Widerruf bei digitalen Produkten
   im Checkout ausdrücklich bestätigen lassen.
6. **Sicherheit:** Webhook-Signatur prüfen, keine Preise im Client, Rate-Limits.

## Akzeptanzkriterien

- [ ] AC1 Testkauf (Stripe Testmode) setzt Tier und Guthaben innerhalb von 10 s.
- [ ] AC2 Doppelter Webhook erzeugt kein doppeltes Guthaben (Event-ID-Idempotenz).
- [ ] AC3 Abo-Kündigung entzieht das Tier zum Periodenende, nicht sofort.
- [ ] AC4 Rechnung enthält alle Pflichtangaben (Name, Adresse, USt-IdNr. falls vorhanden).
- [ ] AC5 Kein Preis/Produkt im Client manipulierbar; Server prüft gegen Stripe-Objekte.
- [ ] AC6 `docs/BILLING.md` beschreibt Produkte, Steuern, Storno und Support-Fälle.

## Testplan

1. Stripe-Testkarten: Erfolg, 3-D Secure, Fehlschlag, Refund.
2. Webhook-Replay (doppelt) → idempotent.
3. Abo beenden → Tier bis Periodenende.

## Offene Fragen

1. Kleinunternehmer oder Regelbesteuerung? CEO/Steuerberater.
2. PayPal direkt oder über Stripe? Empfehlung: Stripe (ein Anbieter, weniger Aufwand).
