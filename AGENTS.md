# Arbeitsregeln für Agenten

Gilt für alle, die hier mitarbeiten: Hermes, Claude Code, Menschen. Ziel: **Blockmate**, ein Minecraft-Mitspieler.
Was als Nächstes dran ist, steht in der [README](README.md#fortschritt) und in der [ROADMAP](docs/ROADMAP.md).
Der Ablauf in sieben Schritten steht in [CONTRIBUTING.md](CONTRIBUTING.md), hier stehen die Regeln dazu.

## Prüfen

Jeder Agent arbeitet in seinem eigenen Klon. Nach dem Klonen einmal:

```bash
scripts/check.sh
```

Das richtet auch den Autor und die Git-Hooks ein (`.githooks`, [scripts/wache.py](scripts/wache.py)).

| Befehl | Was | Dauer |
|---|---|---|
| `scripts/check.sh` | Ruff, Skilltree aktuell und nur die Unit-Tests zu geänderten Dateien | Sekunden |
| `scripts/check.sh --alles` | alle schnellen Python- und Java-Unit-Tests | 1 Minute |
| `scripts/check.sh --java` | dazu Mod bauen und Logik-Tests (T1) | 1 Minute, beim ersten Mal 10 |
| `scripts/check.sh --labor U1.2` | dazu ein Test im echten Spiel (T2) | 5 Minuten |
| `scripts/check.sh --labor gruen` | ausdrücklich alle Labortests, die schon grün waren (nicht bei jedem Push) | 1 Stunde |
| `python3 body/lab/lauf.py --minutes 5` | kurzer Probelauf in frischer Welt, zählt nicht | 8 Minuten |
| `python3 scripts/nachtlauf.py` | ganzer Lauf (T3), wird eingetragen und gepusht, Bericht in `docs/laeufe/` | bis 3 Stunden |

Der volle Labortest läuft **nicht** mehr bei jedem Push. Die CI baut bei Änderungen an `body/` nur Mod und
Logik-Tests (T1); der große Labortest (`gruen`) läuft täglich um 02:15 UTC oder von Hand per `workflow_dispatch`
(auch für einen einzelnen Test wie `U1.2`). Lokal reichen nach kleinen Änderungen die gezielten schnellen Tests.

Nichts davon braucht ein LLM. Nötig sind Python 3.10 oder neuer, `ruff`, Java 21 und etwa 6 GB freier
Arbeitsspeicher. Auf Linux ohne Bildschirm zusätzlich `xvfb`, das Labor benutzt es von selbst.

Was ohne Nachfragen geprüft wird:

| Wann | Was |
|---|---|
| Commit | Autor `kaiffeetasse`, keine Tokens, Schlüssel, `.env`, IP- oder Mailadressen, kein Firmenname |
| Push | nur `main`, `scripts/check.sh` grün (gezielte schnelle Tests) |
| CI | schnelle Tests, T1 bei `body/`, der große Labortest täglich oder von Hand, Commit-Regeln für jeden gepushten Commit (auch ohne Hooks), und jeder Eintrag in `tests.json` nennt einen Test, den es gibt |

Weist ein Hook ab, den Grund beheben. `--no-verify` nur, wenn ein Mensch es ausdrücklich erlaubt.

## So entsteht eine Fähigkeit

1. Eine offene Fähigkeit nehmen, die unter „Als Nächstes“ vorne steht und nicht in
   [IN_ARBEIT.md](docs/IN_ARBEIT.md) vergeben ist. **Nur eine.** Dort eintragen und sofort pushen, erst dann anfangen.
   Wird dieser Push abgelehnt, war jemand schneller: `git reset --keep HEAD~1`, `git pull --rebase`, neu nachsehen.
2. Den Test zuerst schreiben. Er muss **rot** sein, und zwar aus dem richtigen Grund.
   - T1: Entscheidung als reine Funktion in `body/src/main/java/gg/kai/body/decide/`, Vorbild `Shield.java`
   - T2: Lage im Labor, Vorbild [body/lab/eat.py](body/lab/eat.py), eintragen in `CHECKS` in [body/lab/lab.py](body/lab/lab.py)
   - Spielregeln aus [SPIELWISSEN.md](docs/SPIELWISSEN.md) nehmen (Minecraft 1.21.1), nie aus dem Gedächtnis. Fehlt
     eine, erst nachlesen und dort eintragen. B14.1 rechnete mit einer Regel von vor 1.18 und war trotzdem grün.
   Bestehende Tests und Lagen bleiben, wie sie sind. Ist einer falsch, nicht ändern, sondern melden.
3. So wenig ändern wie möglich, bis er grün ist. T2 heißt 8 von 8.
4. Ergebnis eintragen: T2 mit `python3 body/lab/lab.py <Nummer> --write`, T1 von Hand in `docs/skilltree/tests.json`.
5. Zeile in `IN_ARBEIT.md` löschen, `git pull --rebase --autostash`, `scripts/check.sh` (bei geändertem `body/`
   zusätzlich der passende `--labor`-Test), dann committen und pushen. Den vollen Labortest übernimmt die tägliche CI.

Nach drei erfolglosen Versuchen aufhören: Code zurücknehmen, Zeile in `IN_ARBEIT.md` löschen, unter „Offen“ in der
ROADMAP notieren, was beobachtet wurde, und fertig.

## Feste Regeln

- **Balken und Haken setzt nur `scripts/skilltree.py`** aus Messergebnissen. Nie einen Test abschwächen, damit er grün wird.
- **Befehle wie `/give` nur im Labor.** In echten Läufen und auf echten Servern nie.
- **Beweis ist der Zustand auf dem Server**, nicht die Meldung des Bots oder eines Agenten.
- **Erst Code, dann Modell.** Welches Modell wofür: [MODELLE.md](docs/MODELLE.md). Gefahr entscheidet immer der Körper.
- **Nicht bauen, während ein Lauf läuft:** `python3 scripts/nachtlauf.py --frei` muss mit 0 enden.
- **Nur selbst gestartete Programme beenden.** Labor und Lauf räumen von allein auf.
- **Das Gehirn hakt nur ab, was gemessen ist** (`brain/arbeiter.py`), und kostet ohne Modell 0 Tokens. Verstehen erst
  mit Regeln (`brain/verstehen.py`), jeder neue Satz bekommt dort einen Test.
- **Geheimnisse nie ausgeben oder committen.** Das Repo ist öffentlich. Keine Adressen, Tokens, Zugangsdaten.
- Bekannte Fallen vorher lesen: [ERKENNTNISSE.md](docs/ERKENNTNISSE.md).

## Git

- Autor ist `kaiffeetasse <qyp@web.de>`, `scripts/check.sh` setzt ihn im Klon.
- Alle arbeiten direkt auf `main`, ohne Branches und Pull Requests.
- **Vor jedem Push läuft `scripts/check.sh` mit den gezielten Tests zu den geänderten Dateien.** Den vollen
  Labortest spielt die CI täglich (und auf Wunsch per `workflow_dispatch`), nicht jeder Push.
  Steht `WACKLIG` in der Ausgabe, gehört das in den Bericht, auch wenn am Ende alles grün ist.
- Vorher `git pull --rebase`, danach `scripts/check.sh`. Auch ein Merge ohne Konflikt kann Code zerstören.
- Nur genannte Dateien stagen, **nie `git add -A`**. Kein Force-Push auf `main`.
- Nach dem Push das CI-Ergebnis ansehen. Rot auf `main` geht vor allem anderen. Lag es am eigenen
  Commit und ist er nicht schnell zu reparieren: `git revert` und pushen.
