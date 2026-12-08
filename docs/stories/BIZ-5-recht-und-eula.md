# BIZ-5 · Rechtlicher Rahmen: EULA, Kennzeichnung, DSGVO

| Feld | Wert |
|---|---|
| **Epic** | BIZ – Produkt und Erlöse |
| **Priorität** | P0 vor dem ersten Verkauf |
| **Horizont** | H1 |
| **Aufwand** | S (1 Tag Vorbereitung + Anwaltstermin) |
| **Abhängig von** | – |
| **Quelle** | `docs/MONETIZATION.md` §9; Minecraft Usage Guidelines (2026-12-08) |
| **Status** | offen |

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

- [ ] AC1 `docs/LEGAL.md` existiert mit Faktenblatt, Fragenkatalog und Checkliste.
- [ ] AC2 Disclaimer ist im Web-Footer und im Stream-Overlay sichtbar (Screenshot).
- [ ] AC3 Free-Tier und Käufe gewähren **keinen** Serverzugang, der an Zahlung gebunden ist
  (Code-Prüfung: Server-Whitelist unabhängig vom Tier).
- [ ] AC4 Datenschutzerklärung nennt Chat-Namen, IPs, Inventardaten und Löschfristen.
- [ ] AC5 Anwaltstermin dokumentiert (Datum, Ergebnis, offene Punkte) — oder bewusst verschoben
  mit CEO-Notiz.

## Testplan

Kein Code-Test; Prüfung durch Durchsicht der Checkliste und einen Klick durch Checkout/Stream.

## Offene Fragen

1. Zielgruppe 16+ oder 18+? (Jugendschutz/DSGVO).
2. Verkauf an Firmen (Serverbetreiber) mit Reverse Charge? CEO/Steuerberater.
