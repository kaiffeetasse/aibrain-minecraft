# Monetarisierung und Produktleiter

> Stand 2026-12-08. Zweck: **Vorschlag** des PO an den CEO. Jede Zahl ist entweder aus unseren
> Messungen (`state/runs.jsonl`, E-000) oder aus einer Quelle unten abgeleitet und als Annahme
> markiert. Nichts davon ist rechtlich geprüft — Punkt 9 ist Pflicht vor dem ersten Verkauf.

## 1. Prinzipien

1. **Kosten sind heute fast null, der Wert ist Zeit.** E-000: 90 % Erfolg, **0,033 USD pro
   erfolgreicher Aufgabe** mit LLM. Mit Makro-Skills (TOK-2/3) sinken die Grenzkosten auf ~0.
   Der Preis darf sich also am **Nutzen** orientieren, nicht an Token.
2. **Free Tier ist Marketing, nicht Wohltat.** Es muss billig, begrenzt und messbar sein
   (Aufgaben/Monat, ein Bot, niedrige Queue-Priorität).
3. **Spezialisten sind billiger, weil sie weniger können.** Kleinerer Tool-Satz, kleinere Prompts,
   deterministische Skills → weniger Fehler, weniger Support, niedrigerer Preis.
4. **Kein Wettbewerbsvorteil verkaufen.** Die Minecraft-Usage-Guidelines verbieten serverseitige
   Vorteile durch Out-of-Game-Käufe (siehe §9). Preise also an **Komfort/Umfang** hängen, nicht an
   Spielstärke.

## 2. Produktleiter (Vorschlag)

| Stufe | Was | Preis (Vorschlag) | Kosten (unser) | Marge |
|---|---|---|---|---|
| **Free** | 1 Bot, 20 Aufgaben/Monat, nur eigene Welt/Testserver, Queue niedrig, Wasserzeichen im Web | 0 € | ~0,10–0,30 € LLM + Hosting-Anteil | Funnel |
| **Task-Paket** | 50 Aufgaben als Guthaben, 12 Monate gültig, alle Fähigkeiten | **4,99 €** | ~0,50 € | ~90 % |
| **Spezialist** | Ein Agent mit festem Rollenbild (Holzfäller, Erzsucher, Minenarbeiter, Bauarbeiter, Alchemist, Farmer, Wächter), unbegrenzte Aufgaben der Rolle, 1 Server | **3,99 €/Monat** | ~0,30–0,80 € | ~80–90 % |
| **Allrounder** | Alle Fähigkeiten, 3 Bots, Priorität, Gedächtnis, Web-Dashboard | **9,99 €/Monat** | ~1–2 € | ~80 % |
| **Server-Betreiber** | Bis 10 Bots auf einem Server, Rollen frei kombinierbar, Admin-Log, SLA | **24,99 €/Monat** | ~4–6 € (JVM/RAM) | ~75 % |
| **Server-Hosting** | Gemieteter MC-Server inkl. Companion (später, VISION §4) | **7,99–19,99 €/Monat** | 2–6 € Hosting | 30–60 % |

**Warum diese Preise:** Vergleichsanker sind KI-Agent-Abos (Manus ab 20 $, Genspark 24,99 $,
Free-Tiers 100–300 Credits/Tag) und Minecraft-Hosting (1,70–15 €/Monat je nach RAM).
Wir liegen bewusst **darunter**, weil der Wert pro Aufgabe klein ist und der Markt preissensibel.

## 3. Spezialisten-Agenten („Berufe")

Jeder Beruf ist ein **Preset**: Name, Icon, erlaubte Tools, eigene Makro-Skills, eigener Prompt,
eigene Preisstufe. Technisch: `agent.role = lumberjack|prospector|miner|builder|alchemist|farmer|guard|angler`.

| Rolle | Kann | Kann nicht (bewusst) | Preis |
|---|---|---|---|
| **Holzfäller** | Bäume finden/fällen, aufforsten, Holz lagern | bauen, kämpfen, Erz | 3,99 € |
| **Erzsucher** | Höhlen/Stripmining, Erze erkennen, zurückbringen | bauen, Handel | 4,99 € |
| **Minenarbeiter** | Tunnel, Stein/Bruchstein, Abstützen, Aufräumen | Kämpfen außer Notwehr | 3,99 € |
| **Bauarbeiter** | `build_box`, Vorlagen, Material aus Truhen | Ressourcen suchen | 4,99 € |
| **Alchemist („Pharma")** | Brauen, Zutaten sammeln, Tränke lagern | Kampf, Bau | 4,99 € |
| **Farmer** | Felder, Ernte, Tiere, Lager | Minen, Bau | 3,99 € |
| **Wächter** | Begleiten, verteidigen, Türen, Licht | Ressourcen abbauen | 4,99 € |
| **Angler** | Angeln, Fänge sortieren | alles andere | 2,99 € |
| **Allrounder** | alles | – | 9,99 € |

Der Tarif **besitzt** seine Rolle: Ein Spezialist-Abo läuft nur unter der gebundenen Rolle, jede andere wird im Ausführungspfad abgelehnt (`role_not_entitled`, Allrounder-Tarif für alle Rollen). Kostenlose und Paket-Tarife dürfen Presets testen; ihre Grenze ist der Aufgaben-Zähler.

Vorteil für uns: Ein Spezialist hat ~8 statt ~34 Tools → kürzere Prompts, weniger Fehlgriffe,
bessere Erfolgsquote, billigeres Modell möglich (Routing AI-1). Das ist die **technische**
Begründung für den niedrigeren Preis, nicht nur Marketing.

## 4. Free Tier — Regeln

- 1 Bot, **20 Aufgaben/Monat**, maximal 5 Minuten Laufzeit pro Aufgabe.
- Nur **eigene/private** Server (Whitelist des Besitzers), keine fremden Server.
- Queue-Priorität niedrig; Stoßzeiten können warten.
- Kein Gedächtnis über Sessions, kein Export; Web-Wasserzeichen „Free".
- Harte Grenzen im Code (BIZ-1), nicht nur in der UI.

## 5. Zweites Standbein: Live-Stream

**Idee:** Der Bot spielt live, Zuschauer geben Anweisungen. Drei Modi:

1. **Chat-Modus (frei):** `!task holz 20` landet in einer moderierten Queue; Cooldown pro User
   (z. B. 1 Aufgabe/2 Min), Rollen-Whitelist, profanity/abuse-Filter, harte Kostenbremse
   (max. X Aufgaben/Stunde).
2. **Abstimmungs-Modus:** Zwei Optionen, Chat votet (`!vote 1`), Bot führt die Mehrheit aus.
   Gut für lange Entscheidungen („Höhle oder Dorf?").
3. **Supporter-Modus:** Super Chat / Bits / Abo dürfen priorisieren oder eine Aufgabe einreichen
   („Super Chat = 1 Aufgabe, 5 Min Vorrang"). **Kein Spielvorteil auf fremden Servern**, nur
   Reihenfolge/Umfang.

**Technik & Limits (recherchiert 2026-12-08):**

- **YouTube Data API:** 10.000 Units/Tag; `liveChatMessages.list`/`streamList` kosten **5 Units**
  → ~2.000 Abrufe/Tag. Für Dauerbetrieb knapp; lange Polls (`streamList`) und Batching nutzen.
  Quelle: developers.google.com/youtube/data/determine_quota_cost.
- **Twitch IRC:** kostenlos; Senden **20 Nachrichten/30 s** (Bot), **100/30 s** als Broadcaster/
  Mod; Join-Limit 100 Channels. Für einen eigenen Kanal ideal.
  Quelle: dev.twitch.tv/docs/chat.
- **Overlay:** OBS-Browser-Source auf die Web-Konsole (WEB-3/7), zeigt Queue, aktuellen Task,
  Kosten, letzte Chat-Befehle.
- **Moderation:** Guard (QA-1/QA-2) + Wortfilter + User-Cooldowns + „Strg+Alt+Stop".
- **Recht:** Twitch/YouTube-AGB, Kennzeichnung „Bot", keine Irreführung, Datenschutz für
  Chat-Namen (nur pseudonym speichern, Löschfrist 30 Tage).

**Erlösquellen im Stream:** Abos/Super Chats/Bits (plattformabhängig), Sponsoring von Hosting-
Anbietern, Affiliate-Links, „Community-Ziele" (z. B. 50 Abos → Bot baut Dorfplatz), Merch später.
Wichtig: **Stream ist Marketing + eigenes Produkt**, nicht die Hauptumsatzquelle.

## 6. Weitere Wege (Ideen, nicht beschlossen)

- **Bot-as-a-Service für Serverbesitzer:** 5–10 €/Monat pro Bot, Admin-Dashboard, Logs, Rollen.
- **Skill-Marktplatz:** Community verkauft Makro-Skills/Bauvorlagen, wir nehmen 20–30 %.
- **Auftragsarbeiten:** „Baue mir eine Basis nach Screenshot" als Einmalauftrag (Mensch prüft).
- **API-Zugang:** Entwickler-Tarif mit Rate-Limits und Abrechnung pro Aufgabe.
- **White-Label:** Hosting-Anbieter bieten den Companion unter eigener Marke an.
- **Bildung/Tutorials:** Redstone-/Farm-Kurse mit dem Bot als Assistent (B2B-Schulen).
- **Turniere/Events:** „Bot-Olympiade" mit Sponsoren.

## 7. Unit Economics (Annahmen klar markiert)

Gemessen: **0,033 USD pro erfolgreicher Aufgabe** (E-000, DeepSeek, 90 % Erfolg).
Annahmen: 1 € = 1,08 USD; Aufgaben-Paket 50 Stück = 4,99 €; Auslastung 60 %; Support 5 Min
pro zahlendem Kunden/Monat (10 €/h intern); Zahlungsgebühr 1,5 % + 0,25 €.

| Position | Task-Paket (50) | Spezialist/Monat (100 Aufgaben) | Allrounder (300 Aufgaben) |
|---|---|---|---|
| Erlös | 4,99 € | 3,99 € | 9,99 € |
| LLM (0,033 $/Aufgabe) | 1,53 €* | 3,06 €* | 9,17 €* |
| **Mit Skills (80 % deterministisch)** | **0,31 €** | **0,61 €** | **1,83 €** |
| Zahlungsgebühr | 0,32 € | 0,31 € | 0,40 € |
| Support | 0,42 € | 0,42 € | 0,42 € |
| **Deckungsbeitrag (mit Skills)** | **~3,94 € (79 %)** | **~2,65 € (66 %)** | **~7,34 € (73 %)** |

\* Ohne Skills wäre das Paket bei 50 Aufgaben schon fast unrentabel — **die Token-Diät ist keine
Technik-Kür, sondern die Voraussetzung für dieses Preismodell.** Das ist die wichtigste Zahl in
diesem Dokument.

## 8. Preis-Experimente (später, mit Daten)

1. **A/B Preis:** 4,99 € vs. 6,99 € für das 50er-Paket (Conversion vs. Marge).
2. **Free-Tier-Grenze:** 20 vs. 50 Aufgaben/Monat (Funnel vs. Kosten).
3. **Spezialist-Bundle:** 3 Berufe für 9,99 € (Cross-Selling).
4. **Stream-Gating:** Super-Chat-Priorität ja/nein (Moderationsaufwand vs. Erlös).

## 9. Rechtlicher Rahmen (vor Verkauf prüfen!)

Aus den **Minecraft Usage Guidelines** (minecraft.net/en-us/usage-guidelines, abgerufen 2026-12-08):

- Server-Zugang darf **nur an Besitzer einer bezahlten Minecraft-Version** gehen.
- Zugang **darf nicht durch Out-of-Game-Käufe kontrolliert/limitiert** werden — d. h. **kein
  „nur wer das Paket kauft, darf mitspielen"**. Unser Modell verkauft **Bot-Dienste**, nicht
  Serverzutritt; auf **unserem** Server müssen alle dieselben Rechte haben.
- Verkauf von Gameplay-Entitlements ist erlaubt, **solange kein kompetitiver Vorteil** entsteht
  und andere nicht schlechter gestellt werden.
- **Kennzeichnung:** „NOT AN OFFICIAL MINECRAFT PRODUCT. NOT APPROVED BY OR ASSOCIATED WITH
  MOJANG OR MICROSOFT" prominent; „Minecraft" nie als Hauptname (VISION §8: Blockmate).
- Keine Inhalte für Minderjährige ungeeignete (Glücksspiel, Gewalt, etc.).
- DSGVO: Chat-Namen, Server-IPs, Inventardaten sind personenbezogen; Löschfristen, AVV,
  EU-Hosting. Verantwortlicher klar benennen.
- **Bots auf fremden Servern:** Hausordnung/AGB des Servers beachten; Zustimmung des Betreibers.

**Empfehlung:** Vor dem ersten Euro eine kurze rechtliche Prüfung (1–2 h Anwalt) zu
EULA/Usage Guidelines, Fernabsatz/Widerruf, Kleinunternehmerregelung/USt und DSGVO.

## 10. Offene Entscheidungen (CEO)

**Entschieden am 2026-12-08:** Erstes Produkt ist das **Task-Paket (50 Aufgaben, 4,99 €)** plus der
**Spezialist „Holzfäller" (3,99 €/Monat)**. Begründung: schneller Umsatz ohne Abo-Zwang, der
Holzfäller ist der am besten belegte Skill (TOK-2) und damit das geringste Lieferrisiko.
Reihenfolge: BIZ-1 (Quoten) → BIZ-2 (Holzfäller-Rolle) → BIZ-3 (Stripe) → BIZ-5 (Recht) vor dem
ersten Verkauf; BIZ-4 (Stream) bleibt P2. Offen bleiben die Fragen 2–5.

1. **Erstes Produkt:** Task-Paket (schnell, kein Abo-Zwang) oder Spezialist-Abo (wiederkehrend)?
   Empfehlung: Task-Paket + ein Spezialist (Holzfäller) als Test.
2. **Preisniveau:** 4,99 €/50 Aufgaben oder mutiger 6,99 €?
3. **Stream:** YouTube (Quota) oder Twitch (IRC, einfacher)? Empfehlung: **Twitch zuerst**,
   YouTube als VOD/Clip-Kanal.
4. **Free Tier:** 20 Aufgaben/Monat bestätigen?
5. **Recht:** Anwalt jetzt oder nach dem ersten zahlenden Kunden?

## 11. Quellen

- Minecraft Usage Guidelines: <https://www.minecraft.net/en-us/usage-guidelines> (2026-12-08)
- YouTube Data API Quota: <https://developers.google.com/youtube/data/determine_quota_cost>
- Twitch Chat & Rate Limits: <https://dev.twitch.tv/docs/chat/>
- Hosting-Preise: gravelhost.com, hostmygame.eu, apexminecrafthosting.com (2026-12-08)
- KI-Agent-Preise: subscriptionplaybook.com/pricing/ai, aissist.io (2026-09)
- Eigene Messung: `docs/EXPERIMENTS.md`, E-000 (40 Läufe, 0,0327 USD/Erfolg)
