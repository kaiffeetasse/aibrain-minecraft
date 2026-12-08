# CMP-13 · „Lotse" — Coach-, Guide- und Lehr-Modus

| Feld | Wert |
|---|---|
| **Epic** | CMP – Companion und Spielkönnen |
| **Priorität** | P1 (Differenzierung; nutzt vorhandenes Wissen, wenig neue Technik) |
| **Horizont** | H2 |
| **Aufwand** | L (3–5 Tage für 3 Modi + 5 Lektionen) |
| **Abhängig von** | CMP-2 (Gedächtnis), TOK-2 (Skills zum Vorzeigen), WEB-7 (UI), QA-2 (Guard) |
| **Quelle** | Projektinhaber 2026-12-08 („Guide/Helper/Coach-Modus, guter Name, Konzept") |
| **Status** | offen |

## Name

**Lotse** (der Lotse bringt ein Schiff sicher durch schwierige Gewässer — er fährt nicht selbst,
er zeigt den Weg). Alternativen, verworfen: *Mentor* (zu generisch), *Cicerone* (schwer
auszusprechen), *Sherpa* (ethnische Bezeichnung, heikel), *Kompass* (zu passiv).
Modi heißen: **Lotse: Coach**, **Lotse: Guide**, **Lotse: Lehrling**, **Lotse: Prüfung**.

## Ziel

Ein Agent, der **Anfängern und Fortgeschrittenen hilft, Dinge selbst zu tun** — nicht nur
Aufgaben abnimmt. Er erklärt, zeigt, prüft und passt sich dem Könnenstand an: von der ersten
Nacht über Farmen und Redstone bis Nether und Enderdrache.

### Vier Modi (ein Rollen-Preset, vier Verhaltensweisen)

| Modus | Was er tut | Was er nicht tut |
|---|---|---|
| **Coach** | Gibt Tipps im Chat, beantwortet Fragen, verweist auf Guides | Nichts bauen/abbauen |
| **Guide** | Geht voraus, zeigt die Stelle, markiert Blöcke, erklärt jeden Schritt | Nichts dauerhaft bauen |
| **Lehrling** | Macht eine Aufgabe vor („so setzt man eine Truhe"), erklärt dabei, räumt die Demo wieder ab | Nichts ohne Zustimmung ändern |
| **Prüfung** | Stellt Aufgaben, prüft das Ergebnis per Weltzustand, gibt Feedback | Nichts verraten (Anti-Spoiler) |

### Könnenstufen (aus `docs/CURRICULUM.md` S1–S9)

| Stufe | Themen | Beispiel-Lektion |
|---|---|---|
| S1–S3 Anfänger | Erste Nacht, Werkzeuge, Essen, Lager | „Überlebe die erste Nacht" |
| S4–S6 Fortgeschritten | Farmen, Tiere, Redstone-Grundlagen, Verzaubern | „Baue eine selbstlaufende Weizenfarm" |
| S7–S9 Experte | Nether, Festung, Enderdrache, Farmen im großen Stil | „Bereite den Dragon-Fight vor" |

## Wie er den Stand erkennt

- **Spielerprofil** (read-only): Inventar, Rüstung, Erfahrung, Fortschritte (Advancements),
  Statistik (Tode, abgebaute Blöcke), Position, Dimension, zuletzt gesehen.
- **Fortschrittsgraph:** welche Lektionen sind erledigt, welche Voraussetzung fehlt.
- **Fragen im Chat** (`/lotse was jetzt?`, `!lotse redstone tür`) → Empfehlung + Quelle.
- **Anti-Spoiler-Schalter** (`lotse.spoilers = off`): keine Inhalte jenseits der aktuellen Stufe.

## Lektionen (erste fünf, jede mit prüfbarem Schritt)

1. **Erste Nacht** — Bett, Licht, Tür; Prüfung: Spieler schläft, kein Mob im Umkreis 8.
2. **Weizenfarm** — Feld, Wasser, Samen, Ernte; Prüfung: > 20 Weizen im Inventar, Feld bewässert.
3. **Redstone-Tür** — Druckplatte, Verkabelung, Kolben/Tür; Prüfung: Tür öffnet bei Betreten
   (Blockzustand `open=true`).
4. **Nether-Vorbereitung** — Obsidian, Feuerzeug, Goldrüstung, Essen; Prüfung: Inventar-Check
   + Warnung bei fehlender Ausrüstung.
5. **Enderdrache** — Augen, Stronghold, Kristalle, Ausrüstung; Prüfung: Checkliste komplett,
   Tipps zum Kampf, keine Aktion im End ohne Zustimmung.

Jede Lektion ist ein **Playbook** (JSON): Schritte, Erklärtexte, Prüfregeln, Demo-Aktionen,
Quellen. Deterministisch ausführbar; das LLM formuliert nur die Sprache.

## Technik

- **Rolle** `lotse` (BIZ-2-Preset): Tools `player_profile`, `lesson_plan`, `explain`, `show_block`,
  `guide_to`, `check_step`, `guide_search`; **keine** Abbaue/Place-Tools außer `show_block`
  (setzt Markierungsblöcke, Guard-geschützt, räumt nach 10 s ab).
- **Wissen:** 51 Wiki-Guides + `CURRICULUM.md` + Mod-Doku; jede Antwort mit Quelle
  (`guide_search`-Treffer), keine erfundenen Mechaniken.
- **Sprache:** Deutsch, kurze Sätze, ein Schritt pro Nachricht, Nachfragen erlaubt.
- **Sicherheit:** Guard blockt Lava/TNT; im Nether/End nur warnen, nie allein vorgehen.
- **Kosten:** Coach-Antworten ohne Tool-Calls (Guide-Treffer), Guide/Lehrling mit 1–3 Calls;
  Ziel: < 0,002 $ pro Lektion.

## Akzeptanzkriterien

- [ ] AC1 `/lotse start` fragt Stufe und Ziel ab und legt ein Profil an (persistiert).
- [ ] AC2 Fünf Lektionen laufen als Playbook; jede Prüfung ist per Weltzustand belegt.
- [ ] AC3 Coach-Modus baut/zerstört nichts (Welt-Hash vor/nach identisch).
- [ ] AC4 Anti-Spoiler: Bei `spoilers=off` keine Tipps jenseits der Stufe (Testfrage End).
- [ ] AC5 Jede Erklärung nennt eine Quelle aus `guide_search` (oder „keine Quelle gefunden").
- [ ] AC6 Guide markiert die Stelle sichtbar und räumt die Markierung wieder ab.
- [ ] AC7 Kosten pro Lektion < 0,002 $ im Median (aus `runs.jsonl`).

## Testplan

1. Frischer Spieler (Testwelt): Lektion 1 im Coach-Modus, Prüfung per NBT.
2. Redstone-Tür: Spieler baut, Lotse prüft `open=true` nach Betreten.
3. Anti-Spoiler-Test: Frage nach Enderdrache auf Stufe S1 → verweigert Details.
4. Welt-Hash vor/nach Coach-Session identisch.

## Monetarisierung

- **Free:** Coach-Tipps, 3 Lektionen.
- **Task-Paket/Allrounder:** alle Lektionen, Guide-/Lehrling-Modus.
- **Aufpreis „Guided Project":** z. B. „Enderdrache in 5 Sessions" (10–15 €), menschlich begleitet.

## Offene Fragen

1. Sprache nur Deutsch oder DE/EN? Empfehlung: DE zuerst, EN über i18n.
2. Darf der Lotse im Lehrling-Modus in der Basis des Spielers bauen? Empfehlung: nur mit
   ausdrücklicher Bestätigung und immer mit Rückbau.
3. Fortschritt pro Spieler oder pro Welt? Empfehlung: pro Spieler+Welt.
