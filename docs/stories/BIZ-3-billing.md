# BIZ-3 · Bezahlung, Lizenzen und Rechnungen

| Feld | Wert |
|---|---|
| **Epic** | BIZ – Produkt und Erlöse |
| **Priorität** | P1 (vor dem ersten zahlenden Kunden) |
| **Horizont** | H2 |
| **Aufwand** | M (2–3 Tage) |
| **Abhängig von** | BIZ-1 |
| **Quelle** | `docs/MONETIZATION.md` §7/§9 |
| **Status** | **Kern fertig 2026-12-09, echte Zahlungen noch aus** (kein Stripe-Key im Repo). `web/src/lib/billing.ts` (Produkt-Tabelle = einzige Preisquelle, Stripe-Signaturprüfung `t=/v1=`, idempotenter Event-Store `data/billing.json`, Entitlement über `updateAccount`, `reconcile()` für Kündigung zum Periodenende), Routen `POST /api/billing/checkout`, `POST /api/billing/webhook` (roher Body, HMAC, Replay = `duplicate`), `GET /api/billing/status`, Testkauf-Route nur bei `AIBRAIN_BILLING_MODE=test` (nutzt denselben signierten Webhook-Pfad); Seite `/preise` (4 Karten, Inline-Zugangscode, Testmodus-Banner, `scrollWidth == innerWidth` 1440/390) + Nav-Eintrag. Belege: **132 Vitest** (9 neue: Signatur frisch/veraltet/gefälscht, Replay, unbekanntes Produkt, Kündigung zum Periodenende, Webhook-Route zweimal = 200/duplicate + gefälscht = 400), `tsc`/ESLint 0, `deploy_web.sh` grün (Smoke 8/8, `/connect` 200 + CSS 200), echter Browser-Lauf auf `:3102` mit `AIBRAIN_BILLING_MODE=test`: Testkauf **0,18 s** bis „Aktuell: Task-Paket 50“, Reload persistent, Replay `duplicate` (2 Käufe, 50 Guthaben bleiben), gefälschte/alte Signatur 400, Kündigung zeigt `cancelAt`; Screenshots `docs/web/biz3-preise-*.png`. Offen: Stripe-Konto/Keys, Steuer-Entscheidung (AC4), Rollenpreise, Kundenportal/Refund, Abo-Wechsel — s. `docs/BILLING.md`.  **2026-12-10 17:30 Preise öffentlich**: `/api/billing/status` war Token-pflichtig, wodurch `/preise` einem neuen Besucher **gar keine** Pakete zeigte und dauerhaft „Preise werden geladen…" spann (401 im Console-Log). Jetzt liefert die Route anonym **200** mit `{signedIn:false, billing:{mode, tier:null, products: productCatalog()}}` (`productCatalog()` neu in `lib/billing.ts`); Kauf (`POST /api/billing/checkout`) bleibt Operator-pflichtig. Beleg: Playwright frischer Context, `/preise` anonym 4 Preise (4,99 € · 3,99 · 9,99 · 24,99 €/Monat), 0 4xx, 0 Console-Fehler, 390 `390/390`/1440 `1440/1440`, kein Spinner; angemeldet Badge „Aktuell: Free"; 169 Vitest (1 neu für `productCatalog`); Screenshots `docs/web/web8-preise-anon-{1440,390}.png`, `web8-preise-signedin-1440.png`. |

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

- [x] AC1 Testkauf (Stripe Testmode) setzt Tier und Guthaben innerhalb von 10 s. **Belegt im lokalen `AIBRAIN_BILLING_MODE=test` (derselbe signierte Webhook-Pfad): 0,18 s** — mit echtem Stripe-Testmode steht der Nachweis noch aus.
- [x] AC2 Doppelter Webhook erzeugt kein doppeltes Guthaben (Event-ID-Idempotenz). Einheit + live: zweiter Aufruf `duplicate`, Guthaben bleibt 50.
- [x] AC3 Abo-Kündigung entzieht das Tier zum Periodenende, nicht sofort. `cancelAt` bleibt sichtbar, `reconcile()` senkt erst danach (Unit-Test + Live-Status).
- [ ] AC4 Rechnung enthält alle Pflichtangaben (Name, Adresse, USt-IdNr. falls vorhanden) — **offen**, braucht echtes Stripe-Konto; Steuer-Entscheidung steht aus.
- [x] AC5 Kein Preis/Produkt im Client manipulierbar; der Body trägt nur die Produkt-ID, der Betrag kommt aus `PRODUCTS` (Test `checkoutParams`).
- [x] AC6 `docs/BILLING.md` beschreibt Produkte, Steuern, Storno und Support-Fälle.

## Testplan

1. Stripe-Testkarten: Erfolg, 3-D Secure, Fehlschlag, Refund.
2. Webhook-Replay (doppelt) → idempotent.
3. Abo beenden → Tier bis Periodenende.

## Offene Fragen

1. Kleinunternehmer oder Regelbesteuerung? CEO/Steuerberater.
2. PayPal direkt oder über Stripe? Empfehlung: Stripe (ein Anbieter, weniger Aufwand).
