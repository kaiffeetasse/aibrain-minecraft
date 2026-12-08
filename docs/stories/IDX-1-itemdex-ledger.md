# IDX-1 · Itemdex: Ledger, Fortschritt und Dashboard für „1 von jedem Item"

| Feld | Wert |
|---|---|
| **Epic** | IDX – Itemdex (Nordstern, siehe `docs/VISION.md` §11) |
| **Priorität** | P1 (Messlatte; liefert den Rahmen für alle Fähigkeits-Stories) |
| **Horizont** | H2 (Stufe 1: 100 Vanilla-Items) |
| **Aufwand** | M (2–3 Tage für Ledger + Command + Dashboard-Grundlage) |
| **Abhängig von** | TOK-1 (Usage/Kosten pro Lauf), OPS-1 (reproduzierbare Läufe) |
| **Quelle** | VISION §11, Projektinhaber 2026-12-08 |
| **Status** | offen |

## User Story

Als Projektinhaber möchte ich sehen, **von wie vielen Items der Companion schon eines
besitzt** — mit Beweis, Kosten und Fehlergrund pro Item —, damit Fortschritt messbar wird
und der Agent aus jedem fehlenden Item eine konkrete nächste Aufgabe ableitet.

## Ausgangslage (Ist-Zustand)

- Das Labor prüft neun Szenarien (Holz, Stein, Fackeln, Bogen, …), aber nicht systematisch
  die Item-Vielfalt. Ein Item, das nie in einem Szenario vorkommt, fällt nicht auf.
- `state/runs.jsonl` enthält Läufe und (`usage`) Kosten, aber keinen Item-Bestand.
- `aibrain inventory` zeigt das Inventar des Bots, nicht den je erreichten Besitz.
- Es gibt keine Liste „welche Items sind überhaupt erhältlich" — Vanilla-Items sind über
  `BuiltInRegistries.ITEM` zählbar, Mod-Items erscheinen dort ebenfalls.

## Ziel (Soll-Zustand)

1. **Ledger** `state/itemdex.jsonl` mit einem Datensatz pro Item (Format in VISION §11).
2. **Erfassung:** Nach jedem Lauf (oder per Befehl) wird der Inventarstand des Bots mit dem
   Ledger abgeglichen; neue Items werden mit Lauf-ID und NBT-Beleg als `obtained` geführt.
3. **Befehl** `/aibrain itemdex [status|next|export]`:
   - `status`: Abdeckung in Prozent, Anzahl offen / erhalten / nicht erhältlich.
   - `next`: die nächsten drei offenen Items mit Begründung (billigste Kette zuerst).
   - `export`: schreibt `state/itemdex.json` für das Dashboard.
4. **Nicht erhältliche Items** werden mit Beleg gepflegt (creative-only, Debug-Stab,
   Befehlsblock, Spawn-Ei-Ausnahmen), damit die Quote nicht durch Unmögliches verzerrt wird.
5. **Dashboard** (Web-Konsole): Abdeckung, Median-Kosten pro Item, Top-Fehlergründe.

## Umsetzung

1. **Registry-Inventar** (`Itemdex.java`, neu): `BuiltInRegistries.ITEM` iterieren, je Item
   `Identifier` + Anzeigename; Filter für nicht erhältliche Items als Konstante mit
   Kommentar je Ausnahme.
2. **Ledger schreiben** (`Itemdex.record(ServerPlayer, String runId)`): Inventar-Slots +
   Container? (Stufe 1: nur Inventar), `nbt` = Hash über `ItemStack.save(...)`,
   `attempts`/`cost_usd` aus `UsageMeter` des Laufs.
3. **Abgleich** in `TaskManager` nach `isDone()` und beim Server-Stopp; idempotent
   (gleiche `run_id` erzeugt keinen zweiten Eintrag).
4. **Command** in `AIBrainCommand` unter `aibrain itemdex` mit den drei Unterbefehlen.
5. **Dashboard** (`web/src/app/dashboard`): Karte „Itemdex" mit Zahl, Balken und Top-5-
   Fehlergründen; Daten aus `state/itemdex.json` über die bestehende API.
6. **Tests:** Unit-Test für Abgleich/Idempotenz; Live-Test: Bot erhält 3 bekannte Items
   (Holz, Stein, Fackel) → Ledger hat 3 `obtained`-Einträge mit unterschiedlichen `run_id`s.

## Akzeptanzkriterien

- [ ] AC1 `state/itemdex.jsonl` existiert nach einem Lauf und enthält für jedes im Inventar
  befindliche Item genau einen `obtained`-Eintrag mit `run_id` und `nbt`.
- [ ] AC2 Derselbe Lauf zweimal verarbeitet erzeugt **keine** Duplikate (Idempotenz).
- [ ] AC3 `/aibrain itemdex status` nennt Abdeckung in Prozent und die drei Kategorien;
  die Zahl stimmt mit einem unabhängigen Zähler über `data get entity` überein.
- [ ] AC4 `/aibrain itemdex next` nennt drei offene Items und je eine Quelle (Rezept, Drop,
  Handel, Mob) aus Guide/Registry.
- [ ] AC5 Ein Item aus einer installierten Drittmod erscheint im Ledger, ohne dass Code
  dafür geändert wurde.
- [ ] AC6 Dashboard zeigt dieselbe Abdeckung wie der Befehl (kein Zweitbestand).

## Testplan

1. **Unit:** Ledger-Abgleich mit synthetischem Inventar (3 Items, 1 Duplikat) → 3 Zeilen.
2. **Live:** Server starten, Bot spawnt, 3 Items per legitimem Skill erhalten
   (`gather_wood`, `mine_resource stone`, `craft torch`) → `data get entity AIBrain Inventory`
   gegen `itemdex.jsonl` prüfen.
3. **Negativ:** Item ins Inventar legen und wieder entfernen → Ledger bleibt `obtained`
   (Besitz ist historisch, nicht tagesaktuell).
4. **Mod-Item:** Testmod mit einem einfachen Block/Item installieren, dessen Item über
   `/give` **nur im Testaufbau** geben, Ledger-Eintrag prüfen, Testaufbau dokumentieren.

## Alternativen

- **Advancement-basiert:** Vanilla-Advancements als Fortschritt nutzen. Nachteil: deckt nur
  eine Teilmenge ab und ist nicht mod-unabhängig.
- **Rezeptgraph-zuerst:** nur craftbare Items zählen. Nachteil: Drops, Handel und Angeln
  fallen heraus, gerade die interessanten Fälle.
- **Externe Datenbank** (Item-Liste aus Wiki). Nachteil: driftet gegen die installierte
  Version/Mods; Registry ist die Wahrheit.

## Offene Fragen

1. Zählt „einmal besessen" oder „aktuell im Inventar"? Empfehlung: historisch (einmal
   besessen), mit `last_seen`-Feld.
2. Sollen Container (Truhen) mitzählen? Empfehlung Stufe 2, nicht in IDX-1.
3. Wie werden Items mit NBT-Varianten behandelt (z. B. gefärbte Betten)? Empfehlung:
   Basis-Item zählt, Varianten als Notiz.
4. Deckel für Kosten pro Item, ab dem ein Item als „blockiert" gilt? Empfehlung: 5× Median,
   dann Fehlerklasse statt weiterer Versuche.
