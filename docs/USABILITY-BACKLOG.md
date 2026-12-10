# Usability-Backlog (Tester-Lauf 2026-12-10)

Auftrag des PO: ein Tester ohne Technikwissen (15-jähriger Serverbesitzer) soll den Agenten auf
seinen Server holen und ihm eine Aufgabe geben. Er hat 11 Minuten mit Browser, Netzwerk-Mitschnitt
und DOM-Messung gearbeitet. Bericht ist unten vollständig abgelegt; hier der Stand der Behebung.

Legende: ✅ behoben · 🟡 abgeschwächt · ⬜ offen

## Blocker

| # | Befund | Status | Was geändert wurde |
|---|---|---|---|
| B1 | „Agent starten" tut nichts: kein Netzwerkaufruf, keine Meldung | ✅ | `connect()` ohne Passwort kehrte stumm zurück. Jetzt: Meldung „Fast fertig: … Server-Passwort (RCON) … Das Feld ist jetzt unten eingeblendet" + Fokus aufs Feld. Live getestet. |
| B2 | RCON wird erzwungen, nirgends erklärt | 🟡 | Meldung erklärt jetzt in Alltagssprache, wo das Passwort steht (server.properties bzw. RCON-Panel beim Hoster). Feld heißt „Server-Passwort (RCON)". Ausführliche Anleitung fehlt noch → UX-3. |
| B3 | Widerspruch: mal „Mod nötig", mal „ohne Mod" | ✅ | Fußzeile sagt jetzt klar: nichts auf dem eigenen PC installieren; auf **deinem** Server einmalig einrichten; fremde Server über den Client-Agenten. |
| B4 | `/sessions`, `/runs`, `/dashboard` 307 ohne Hinweis, `/konsole` 404 | 🟡 | `/konsole` → 307 auf `/connect`; die drei Alt-Seiten leiten weiterhin auf `/` (Inhalt steckt jetzt in der Startseite). Ein „umgezogen"-Hinweis fehlt. |
| B5 | Leere Felder auf `/connect` verbinden still mit **unserem** Server | ✅ | Preset-Zugang nur noch nach Klick auf „Demo-Server verbinden"; normales Verbinden verlangt ein Passwort. Der Demo-Button sagt, dass es nicht der eigene Server ist. |

## Verwirrend

| # | Befund | Status | Maßnahme |
|---|---|---|---|
| C1 | Fremder Server (Kumpel) nicht auffindbar; „nicht freigeschaltet" erscheint erst nach dem Klick | ✅ | `/api/defaults` liefert `freeHosts`; die Startseite warnt schon beim Tippen: „Dieser Server gehört nicht zu den freigeschalteten …" (live geprüft mit play.hypixel.net). |
| C2 | Zweite Aufgabe: nur „Der Agent ist belegt …" | ✅ | **UX-4 (2026-12-10):** eine zweite Aufgabe wird mit **202** angenommen (Warteschlange am Lauf, max. 5, FIFO) und startet von selbst, auch bei geschlossenem Tab; „Stopp" leert sie. Live belegt (zwei Aufgaben, `[queue] startet` in derselben Sekunde; Playwright 1440/390). |
| C3 | Stoppen und Ergebnis nicht unterscheidbar | ✅ | **UX-4, 2026-12-10:** der Abschluss ist deutsch und ohne Rohdaten — `PASS: 2/2 minecraft:sand gesammelt` → „Geschafft · 2 von 2 Sand gesammelt.", `FAIL` → „Nicht geschafft · 1 von 3 Sand gesammelt." (`plainResult`/`plainItems` in `web/src/lib/entry.ts`, Item-IDs → Deutsch, JSON → Feldtext); `[agent] final:` + `PASS:` erscheinen als **eine** Blase, „Angehalten." bleibt eigenständig. Beleg: 204 Vitest (5 neu), Playwright isoliert 1440/390: genau eine Abschlusszeile, 0 4xx, 0 Console-Fehler. |
| C4 | „Guard"/„Panic" unerklärt, Panic stoppt nicht | 🟡 | Panic heißt jetzt „ALLES ANGEHALTEN" mit klarer Rückfrage. Der Server bricht die Aufgabe per Guard-Tick ab; im Test des Testers wirkte es nicht sofort → UX-5 prüft das mit Zeitmessung. |
| C5 | Rohes JSON/Englisch im UI | ✅ | **UX-4, 2026-12-10:** auch die letzten Rohstellen sind weg — `timeout mining` und Server-Ablehnungen werden zu Klartext (`plainDisconnect`), `/api/roles` und `/api/insights` nennen **keinen Dateipfad** mehr (Pfad nur im Server-Log, Antwort `roles_unavailable` mit deutschem `detail`). Beleg: `curl /api/roles` live ohne Pfad, Vitest pinnt „kein Raw-JSON im Chattext". |
| C6 | Interne Adressen (192.168…, RCON 127.0.0.1) in der Seitenleiste | ✅ | Block entfernt; nur noch „Quellcode" und Version. |

## Kosmetik

| # | Befund | Status |
|---|---|---|
| K1 | Zwei URLs, Titel „Blockmate — Konsole", Untertitel englisch | ✅ play → 308, Titel „Blockmate — dein Minecraft-Agent", Untertitel deutsch |
| K2 | Gemischte Sprache, 404-Seite englisch, Ereignisse `bot_died` | ✅ 404 auf Deutsch, Ereignis-Labels deutsch; Aufgabenvorschläge bleiben gemischt (UX-4) |
| K3 | Falsche Version „26.3" an drei Stellen | ✅ überall 26.4 |
| K4 | `/preise`: Kaufknöpfe trotz „Bezahlung nicht eingerichtet" | ⬜ UX-6 |
| K5 | „Presets nicht ladbar (/api/roles)" mit rohem Pfad | ✅ UX-4, 2026-12-10: Meldung nennt nur noch „Die Rollen-Vorlagen sind gerade nicht ladbar.", der Pfad steht im Log (`docs/stories/UX-4-zweite-aufgabe.md`). |
| K6 | 502 auf `/api/session` unter Last | ⬜ UX-7 |

## Neue Stories (aus diesem Lauf)

- **UX-2** (diese Datei): Erstkontakt-Fixes, siehe Tabelle.
- **UX-3**: Anleitung „Erster Agent in 2 Minuten" mit Screenshots, RCON-Erklärung, Hosting-Panels
  (Aternos, Nitrado, …) und ehrlichem Fremdserver-Abschnitt (Mod vs. Client-Agent).
- **UX-4**: Warteschlange für eine zweite Aufgabe, deutsches Abschluss-Ergebnis, lesbare Fehlertexte
  statt roher Pfadfehler, Rollen-Presets-Fehler ohne API-Pfad.
- **UX-5**: Panic-Zeitmessung (soll < 2 s stoppen) und sichtbare Bestätigung im UI.
- **UX-6**: Preise-Seite ehrlich: kaufen deaktiviert, solange Bezahlung fehlt.
- **UX-7**: 502 unter Last untersuchen (RCON-Socket-Pool, Timeouts).

## Rohbericht des Testers

> Blocker: Hauptknopf tut nichts (keine Netzwerkaufrufe) · RCON erzwungen, aber nirgends erklärt ·
> widersprüchliche Mod-Aussage · drei Alt-Seiten tot, /konsole 404 · leere Felder verbinden auf
> fremden Server. Verwirrend: Fremdserver nicht auffindbar · zweite Aufgabe nur „belegt" ·
> Stoppen/Ergebnis ununterscheidbar · Guard/Panic unerklärt und Panic ohne Wirkung · rohes JSON ·
> interne Adressen öffentlich. Kosmetik: zwei URLs, gemischte Sprache, falsche Version 26.3,
> Preise widersprüchlich, 502 unter Last.
