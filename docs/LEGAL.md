# LEGAL · Prüfpaket für den Anwaltstermin (BIZ-5)

Stand 2026-12-09. Ziel: der Anwalt braucht **ein** Dokument und ein bis zwei Stunden, nicht eine
Projektführung. Danach wandern die Antworten in `web/src/lib/legal.ts` (eine Quelle für Seiten,
Footer und Tests).

## 1. Faktenblatt

| Frage | Antwort (Stand 2026-12-09) |
|---|---|
| Was verkaufen wir? | **Bot-Dienstleistung**: ein KI-gesteuerter Spieler führt auf dem Server des Kunden Aufgaben aus und zeigt den Verlauf in einer Web-Konsole (`https://aibrain.kai.gg`). Kein Verkauf von Serverzugängen, keine Spielinhalte, keine Accounts. |
| Produkte | **50 Aufgaben für 4,99 €** (einmalig) und Spezialist **„Holzfäller" 3,99 €/Monat**. Free-Tarif: 20 Aufgaben/Monat für alle. |
| Rechtsform | «Einzelunternehmen, Kleinunternehmer § 19 UStG? — offen» |
| Wo läuft es? | Web-Konsole: Hetzner-VPS in Deutschland (`152.53.237.118`, Container `aibrain-web`). Bot-Server: eigener Testserver; Kunden-Server werden nur über RCON angesprochen. |
| Welche Daten? | Zugangscode (nur als HMAC im Cookie), Zielserver-Adresse + Port, RCON-Passwort (nur RAM, 2 h), Bot-/Spielername, Aufgabentext, Bot-Zustand (Position, Inventar, Ereignisse), gekürzte IP im Sicherheitsprotokoll, Quotenzähler. |
| An wen gehen Daten? | Sprachmodell-Anbieter (derzeit DeepSeek) für Aufgabentext + Bot-Zustand; Hoster Hetzner (EU) für den Betrieb. **Kein** Tracking, keine Werbe-Cookies. |
| Zielgruppe | Spieler 16+ mit eigenem Minecraft-Konto und eigener Welt oder Erlaubnis des Serverbetreibers. |
| Kennzeichnung | „Kein offizielles Minecraft-Produkt" im Footer jeder Seite und auf der Startseite; „Minecraft" nie als Produktname (Produkt heißt Blockmate). |
| Was der Bot **nicht** darf | Serverzugang an Nicht-Käufer, kompetitive Vorteile, Umgehen von Anti-Cheat, Handeln ohne Erlaubnis des Serverbetreibers. |

## 2. Fragenkatalog (an den Anwalt)

1. **Minecraft Usage Guidelines**: Ist der Verkauf eines Bot-Dienstes (Aufgaben-Pakete) zulässig, solange
   kein Serverzugang und kein kompetitiver Vorteil verkauft wird? Reicht unser Footer-Hinweis?
2. **Fernabsatz/Widerruf**: Genügt die Checkbox-Lösung „ausdrückliche Zustimmung + Kenntnisnahme des
   Erlöschens" (§ 356 Abs. 5 BGB) vor dem ersten Task? Muss der Widerruf auch nach teilweiser Nutzung
   anteilig erstattet werden?
3. **Kleinunternehmerregelung**: § 19 UStG korrekt angenommen? Wie sind Rechnungen und die
   Preisangabenverordnung („inkl. MwSt." vs. „keine USt. ausgewiesen") zu formulieren?
4. **DSGVO**: Reicht ein AVV mit Hetzner? Wie ist die Übermittlung an einen KI-Anbieter außerhalb der EU
   zu dokumentieren (SCC, Transfer Impact Assessment)? Welche Löschfrist ist für das Sicherheitsprotokoll
   angemessen (geplant: 90 Tage)?
5. **Minderjährige**: Ab welchem Alter brauchen wir die Zustimmung der Erziehungsberechtigten, und wie
   prüfen wir das ohne Ausweiskopie?
6. **Haftung**: Wie weit können wir die Haftung für Schäden in der Spielwelt (abgebaute Blöcke,
   verlorene Items) begrenzen, ohne gegen § 309 BGB zu verstoßen?
7. **Impressum**: Reicht Name + Anschrift + E-Mail (§ 5 DDG), wenn wir nur online verkaufen? Muss die
   Anschrift eine ladungsfähige sein, wenn die Wohnung gleichzeitig Betriebsstätte ist?
8. **Stream/Öffentlichkeit** (später, BIZ-4): Greift die Rundfunk-/Medienstaatsvertrags-Logik bei
   interaktiver Stream-Steuerung?

## 3. Was im Code schon umgesetzt ist

| Punkt | Ort | Status |
|---|---|---|
| Vier Rechtstexte als Entwurf (Impressum, Datenschutz, AGB, Widerruf) | `web/src/lib/legal.ts`, `/recht/<slug>` | **fertig (Entwurf)**, Banner „rechtlich zu prüfen" auf jeder Seite |
| Minecraft-Hinweis im Footer jeder Seite und auf der Startseite | `web/src/components/legal-footer.tsx` | **fertig**, Screenshots `docs/web/biz5-legal-*` |
| Datenschutz nennt Spielername, IP, Inventar, Löschfristen | `legal.ts` → Datenschutz §2/§5 | **fertig**, Test `web/src/lib/__tests__/legal.test.ts` |
| Kein Serverzugang an Zahlung gekoppelt | `web/src/lib/quota.ts`, `tiers.ts` (Whitelist unabhängig vom Tier) | **fertig** (BIZ-1): Whitelist ist eine Serverliste, kein Kauf-Gate |
| Zustimmungs-Checkbox vor dem ersten Task | noch nicht gebaut — kommt mit BIZ-3 (Kauf/Vertragsschluss) | offen |
| Impressum mit echten Angaben | `legal.ts` § «…» | **offen**, braucht Name/Anschrift/E-Mail vom Inhaber |

## 4. Checkliste vor dem ersten Verkauf

- [x] Faktenblatt und Fragenkatalog (dieses Dokument)
- [x] Rechtstexte als Entwurf im Web, Disclaimer im Footer (AC2)
- [x] Datenschutz mit Datenkategorien und Löschfristen (AC4)
- [x] Code-Prüfung: Free-Tarif und Käufe gewähren keinen Serverzugang (AC3, BIZ-1)
- [ ] Anwaltstermin buchen und Ergebnis hier eintragen (AC5)
- [ ] Impressum-Angaben einsetzen, Entwurfs-Banner entfernen
- [ ] Widerrufs-Checkbox im Bestellvorgang (zusammen mit BIZ-3)
- [ ] Automatische Löschung des Sicherheitsprotokolls nach 90 Tagen

**CEO-Notiz (offen, AC5):** Der Anwaltstermin ist bewusst hinter BIZ-3 gelegt — erst wenn Zahlung
und Checkout stehen, sind die Fragen 1–3 beantwortbar. Bis dahin bleibt der Verkauf aus und die
Texte tragen sichtbar „Entwurf".
