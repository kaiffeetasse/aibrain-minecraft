# BIZ-5 · Rechtlicher Rahmen: EULA, Kennzeichnung, DSGVO

| Feld | Wert |
|---|---|
| **Epic** | BIZ – Produkt und Erlöse |
| **Priorität** | P0 vor dem ersten Verkauf |
| **Horizont** | H1 |
| **Aufwand** | S (1 Tag Vorbereitung + Anwaltstermin) |
| **Abhängig von** | – |
| **Quelle** | `docs/MONETIZATION.md` §9; Minecraft Usage Guidelines (2026-12-08) |
| **Status** | in Arbeit — **2026-12-09 Prüfpaket + Entwurfsseiten live**: `docs/LEGAL.md` (Faktenblatt, 8 Fragen, Checkliste), vier Rechtstexte als Datenquelle `web/src/lib/legal.ts`, gerendert über `components/legal-page.tsx` in vier **eigenen statischen Routen** `/recht/{impressum,datenschutz,agb,widerruf}` (unbekannter Slug = 404, auch beim ersten Request — ein dynamisches `[slug]` lieferte mit `cacheComponents` zuerst 200) (jede Seite trägt sichtbar „Entwurf, rechtlich zu prüfen"), Minecraft-Hinweis im Footer jeder Seite und auf der Startseite (`components/legal-footer.tsx`). Belege: `deploy_web.sh` grün (Smoke 8/8, `/connect` 200 + CSS 200), **111 Vitest** (+6: Slug-/Routenliste, keine leeren Abschnitte, Datenschutz nennt Spielername/IP/Inventar/Löschfrist, Entwurfsmarker, Disclaimer DE/EN, unbekannter Slug = null), Playwright 1440/390/390-dark: 0 4xx/5xx, `scrollWidth == innerWidth`, Geist-Font, Tokens in Dark korrekt, Screenshots `docs/web/biz5-legal-*`. Offen: echte Impressum-Angaben, Widerrufs-Checkbox (mit BIZ-3), Auto-Löschung des Audit-Logs, **Anwaltstermin (AC5)** — bewusst hinter BIZ-3 gelegt. |

## Ausgangslage

Wir verkaufen bald Zugang zu einem Bot-Dienst, der auf Servern spielt. Die Minecraft-Usage-
Guidelines setzen enge Grenzen (kein serverseitiger Vorteil durch Out-of-Game-Käufe, gleicher
Preis für Serverzugang, Kennzeichnungspflicht). Dazu kommen Fernabsatzrecht, USt und DSGVO.

## Ziel

Ein **Prüfpaket**, das der Anwalt in 1–2 Stunden bewerten kann, plus die daraus folgenden
Produktregeln im Code.

## Umsetzung

1. **Faktenblatt** (2 Seiten): Was verkaufen wir (Bot-Dienst, keine Serverzugänge), wo läuft es,
   welche Daten (Chat-Namen, Server-IPs, Inventar), welche Preise, welche Zielgruppe (16+?).
2. **Fragenkatalog** an den Anwalt: Usage Guidelines (Bot als Dienst, Stream-Steuerung,
   „Pakete"), Fernabsatz/Widerruf bei digitalen Gütern, Kleinunternehmerregelung, DSGVO
   (AVV, Löschfristen, EU-Hosting), Haftung für Bot-Schäden auf fremden Servern.
3. **Produktregeln** daraus im Code: Disclaimer im Web/Stream, „NOT AN OFFICIAL MINECRAFT
   PRODUCT", kein Serverzugang an Nicht-Käufer von Minecraft, gleiche Preise für alle Spieler
   auf unserem Server, keine kompetitiven Vorteile.
4. **Dokumente:** Impressum, Datenschutzerklärung, AGB, Widerrufsbelehrung, AVV-Muster.
5. **Checkliste** in `docs/LEGAL.md` mit Status je Punkt und Datum.

## Akzeptanzkriterien

- [x] AC1 `docs/LEGAL.md` existiert mit Faktenblatt, Fragenkatalog und Checkliste. **2026-12-09:**
  Faktenblatt (Produkt, Rechtsform offen, Daten, Empfänger, Zielgruppe), 8 Fragen an den Anwalt,
  Code-Stand je Punkt, Checkliste mit Datum; `docs/LEGAL.md`.
- [x] AC2 Disclaimer ist im Web-Footer und im Stream-Overlay sichtbar (Screenshot). **2026-12-09:**
  Footer auf jeder Seite (Startseite kompakt unter der Karte, Konsole unten) mit deutschem Hinweis +
  vier Rechtslinks; `data-testid="legal-footer"` in `components/legal-footer.tsx`; Screenshots
  `docs/web/biz5-legal-start-{1440,390}.png`, `biz5-legal-recht-impressum-{1440,390}.png`. Stream-Overlay
  folgt mit BIZ-4 (es gibt noch keinen Stream).
- [x] AC3 Free-Tier und Käufe gewähren **keinen** Serverzugang, der an Zahlung gebunden ist
  (Code-Prüfung: Server-Whitelist unabhängig vom Tier). **2026-12-09 geprüft:** `accounts.ts` führt
  `whitelist` als eigene Liste je Konto, `quota.ts` prüft nur Aufgaben; kein Codepfad verbindet `tier`
  oder `credits` mit Serverzugang. Freigeschaltete Server sind eine redaktionelle Liste, kein Kauf-Gate.
- [x] AC4 Datenschutzerklärung nennt Chat-Namen, IPs, Inventardaten und Löschfristen. **2026-12-09:**
  `/recht/datenschutz` §2 nennt Spielername im Chat, Zielserver-IP, RCON-Passwort (nur RAM), Inventar;
  §3 Cookie (12 h, HttpOnly, SameSite=Strict, § 25 Abs. 2 TDDDG); §5 Löschfristen (2 h / 12 h / Audit
  90 Tage geplant / Konto); §4 Empfänger (KI-Anbieter, Hoster EU). Test `legal.test.ts` hält die
  Stichworte fest.
- [ ] AC5 Anwaltstermin dokumentiert (Datum, Ergebnis, offene Punkte) — oder bewusst verschoben
  mit CEO-Notiz. **Verschoben mit Notiz in `docs/LEGAL.md` §4:** erst nach BIZ-3, weil die Fragen zu
  Widerruf/Checkout sonst nicht beantwortbar sind; bis dahin bleibt der Verkauf aus und die Seiten
  tragen sichtbar „Entwurf".

## Testplan

Kein Code-Test; Prüfung durch Durchsicht der Checkliste und einen Klick durch Checkout/Stream.

## Offene Fragen

1. Zielgruppe 16+ oder 18+? (Jugendschutz/DSGVO).
2. Verkauf an Firmen (Serverbetreiber) mit Reverse Charge? CEO/Steuerberater.
