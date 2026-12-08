# QA-1 · QA-Konzepte aus `minecraft-bot-qa` übernehmen (nicht den Bot-Kit)

| Feld | Wert |
|---|---|
| **Epic** | QA – Prüfverfahren (neu) |
| **Priorität** | P2 |
| **Horizont** | H2 |
| **Aufwand** | M (1–2 Tage für Judge + Guard + Self-Test) |
| **Abhängig von** | OPS-1 (reproduzierbare Läufe), TOK-1 (Usage-Daten) |
| **Quelle** | Projektinhaber 2026-12-08 (skills.sh-Bundle `aikusan/minecraft-agent-skills-bundle`, Skill `minecraft-bot-qa`) |
| **Status** | offen |

## Bewertung des Bundles (2026-12-08, geprüft)

- **Scope des Skills:** QA-Playthroughs mit Bots über den echten Netzwerkpfad, Java über **Mineflayer**,
  Bedrock über `bedrock-protocol` + Geyser/Floodgate, deterministische **Judges**, optional **Laya**
  als Zweitmeinung, ein **Mock-Bedrock-Server** für einen Offline-Selbsttest, ein Beispiel von einem
  Quest-Server. Node ≥ 20 (Bedrock ≥ 24).
- **Für uns nicht direkt nutzbar:** Der Java-Kit spricht **1.21.x**. Unser Server ist **26.3**
  (Protokoll 777); `minecraft-protocol`/Mineflayer unterstützen das nicht (bereits geprüft,
  siehe `docs/RESEARCH.md`). Bedrock/Crossplay ist für uns irrelevant, solange wir Java-only sind.
- **Direkt wertvoll sind die Ideen:**
  1. **Judge-Schicht:** deterministische Assertions über aufgezeichnete Läufe, optional ein
     ML-Zweitmodell — wir prüfen heute nur mit RCON/NBT, ohne einheitliches Urteil.
  2. **Destructive-Action-Guard:** Menüs/Buttons werden nur geklickt, wenn sie nicht auf einer
     Sperrliste stehen (TNT, Lava, „Löschen"). Übertragbar auf Container-/GUI-Interaktion.
  3. **Offline-Selbsttest:** Das Werkzeug beweist sich an einem Mock, bevor es einen echten Server
     anfasst — bei uns: Fixture-Welt + aufgezeichnete RCON-Antworten.
  4. **Strukturiertes QA-Log** mit festem Schema und getrenntem `QA_OUT_DIR` (keine Tokens im Repo).

## Ziel

Unsere Prüfungen bekommen eine **Urteilsschicht** und **Selbsttests**, ohne den unpassenden Bot-Kit:

- `scripts/judge.py`: liest `state/runs.jsonl` + Weltproben, wendet benannte Regeln an
  (`alive`, `min_items`, `no_floating_logs`, `arrived`, `cost_below`), schreibt
  `state/judgments.jsonl` mit `run_id`, `rule`, `ok`, `detail`.
- `scripts/qa_guard.py`: Sperrliste für destruktive Blöcke/Buttons; wird von jedem GUI-/Container-Test
  genutzt und schlägt laut fehl, wenn ein gesperrtes Ziel angeklickt werden soll.
- `scripts/qa_selftest.py`: startet eine Fixture (flache Testwelt + Mock-RCON-Antworten) und beweist,
  dass Judge und Guard ohne echten Server korrekt PASS/FAIL liefern.
- `docs/QA.md`: Schema, Regeln, wie man eine neue Regel schreibt, Grenzen.

## Umsetzung

1. **Judge-Schema** festlegen (`aibrain.judgment/1`): `{run_id, rule, ok, detail, evidence}`.
2. Regeln als kleine Python-Funktionen mit Registry (`@rule("no_floating_logs")`); drei Regeln aus
   bestehenden Checks ableiten (`alive`, `min_items`, `arrived`).
3. `judge.py --run <id>` und `--last N`; Exit 1, wenn eine Regel FAIL ist (CI-tauglich).
4. **Guard:** `is_destructive(block_id, button_label)` mit Liste (TNT, Lava, Feuer, „delete",
   „reset"); Integration in `BuildBoxTask`/Container-Tests nur als Vorschlag, kein Umbau.
5. **Self-Test:** Fixture-Ordner `tests/fixtures/qa/` mit zwei Runs (ein PASS, ein FAIL) und
   erwartetem Urteil; `qa_selftest.py` prüft beides.
6. **Doku:** `docs/QA.md` + Verweis in HANDOVER §7; im Lab-Cron als Schritt „Urteil erzeugen".

## Akzeptanzkriterien

- [ ] AC1 `python3 scripts/judge.py --last 3` erzeugt für drei echte Läufe Urteile, die mit den
  RCON-/NBT-Proben übereinstimmen (Stichprobe von Hand geprüft).
- [ ] AC2 Eine absichtlich falsche Regel (Fixture) führt zu Exit 1 und einer klaren Meldung.
- [ ] AC3 `qa_selftest.py` läuft **ohne** Minecraft-Server durch (Exit 0) und beweist PASS **und** FAIL.
- [ ] AC4 Der Guard verweigert einen als destruktiv markierten Button (Fixture) und protokolliert das.
- [ ] AC5 `docs/QA.md` erklärt Schema, Regeln und Grenzen; `docs/RESEARCH.md` hält fest, dass der
  Mineflayer-Kit für 26.3 unbrauchbar ist (mit Beleg).

## Testplan

1. Fixture-Selbsttest (offline) → PASS/FAIL wie erwartet.
2. Drei echte Läufe aus `state/runs.jsonl` bewerten; je ein Urteil gegen `data get entity` prüfen.
3. Guard-Negativtest mit einem synthetischen Menü.

## Alternativen

- **Mineflayer-Kit trotzdem installieren** und gegen einen 1.21.x-Testserver fahren: bringt Erkenntnisse
  für fremde Server, aber nicht für unser 26.3-Ziel. Nur als Forschungszweig, nicht als QA-Standard.
- **Nur RCON-Prüfungen lassen:** billiger, aber ohne einheitliches Urteil und ohne Offline-Beweis.

## Offene Fragen

1. Laya als Zweitmeinung? Empfehlung: nein, solange deterministische Regeln reichen; kostet Latenz
   und ein weiteres Modell.
2. Soll der Judge im Cron **blockieren** (Exit 1 bricht Lauf ab) oder nur berichten? Empfehlung:
   berichten, solange die Regeln jung sind; ab drei grünen Wochen blockieren.
