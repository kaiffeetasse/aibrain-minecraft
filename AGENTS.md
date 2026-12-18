# Arbeitsregeln für Agenten

Gilt für alle, die hier mitarbeiten: Hermes, Claude Code, Menschen. Ziel: **Blockmate**, ein Minecraft-Mitspieler.
Was als Nächstes dran ist, steht in der [README](README.md#fortschritt) und in der [ROADMAP](docs/ROADMAP.md).

## Prüfen

Jeder Agent arbeitet in seinem eigenen Klon. Nach dem Klonen einmal:

```bash
scripts/check.sh
```

Das richtet auch den Autor und die Git-Hooks ein (`.githooks`, [scripts/wache.py](scripts/wache.py)).

| Befehl | Was | Dauer |
|---|---|---|
| `scripts/check.sh` | Ruff, Python-Tests, Skilltree aktuell | Sekunden |
| `scripts/check.sh --java` | dazu Mod bauen und Logik-Tests (T1) | 1 Minute, beim ersten Mal 10 |
| `scripts/check.sh --labor U1.2` | dazu ein Test im echten Spiel (T2) | 5 Minuten |
| `scripts/check.sh --labor gruen` | dazu alle Labortests, die schon grün waren | 1 Stunde |
| `python3 body/lab/lauf.py --minutes 5` | kurzer Probelauf in frischer Welt, zählt nicht | 8 Minuten |
| `python3 scripts/nachtlauf.py` | ganzer Lauf (T3), wird eingetragen und gepusht, Bericht in `docs/laeufe/` | bis 3 Stunden |

Nichts davon braucht ein LLM. Nötig sind Python 3.10 oder neuer, `ruff`, Java 21 und etwa 6 GB freier
Arbeitsspeicher. Auf Linux ohne Bildschirm zusätzlich `xvfb`, das Labor benutzt es von selbst.

Was ohne Nachfragen geprüft wird:

| Wann | Was |
|---|---|
| Commit | Autor `kaiffeetasse`, keine Tokens, Schlüssel, `.env`, IP- oder Mailadressen, kein Firmenname |
| Push | nur `main`, `scripts/check.sh` grün, eigene Änderungen in `body/` nur in dem Stand, der `--labor gruen` bestanden hat |
| CI | alles noch einmal mit allen Labortests, dazu: Jeder Eintrag in `tests.json` nennt einen Test, den es gibt |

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
5. Zeile in `IN_ARBEIT.md` löschen, `git pull --rebase --autostash`, `scripts/check.sh --labor gruen`, dann committen
   und pushen. In dieser Reihenfolge, sonst passt der Stempel des Labors nicht und der Push wird abgewiesen.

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
- **Wer `body/` ändert, pusht nur mit grünem `scripts/check.sh --labor gruen`.** Die CI spielt dieselben Tests noch einmal.
  Steht `WACKLIG` in der Ausgabe, gehört das in den Bericht, auch wenn am Ende alles grün ist.
- Vorher `git pull --rebase`, danach `scripts/check.sh`. Auch ein Merge ohne Konflikt kann Code zerstören.
- Nur genannte Dateien stagen, **nie `git add -A`**. Kein Force-Push auf `main`.
- Nach dem Push das CI-Ergebnis ansehen. Rot auf `main` geht vor allem anderen. Lag es am eigenen
  Commit und ist er nicht schnell zu reparieren: `git revert` und pushen.

## Auftrag für Agenten

Zum Kopieren für jede Coding-KI, die mitarbeiten soll. Sie braucht Schreibrecht auf `main`.

```text
Du arbeitest an Blockmate, einem Minecraft-Mitspieler: github.com/kaiffeetasse/aibrain-minecraft.
1. Arbeite in einem eigenen Klon, den kein anderer Agent benutzt. git pull --rebase, dann scripts/check.sh:
   Das richtet Autor und Git-Hooks ein. Lies AGENTS.md ganz und docs/ERKENNTNISSE.md.
2. Endet python3 scripts/nachtlauf.py --frei nicht mit 0 oder läuft ein Labor (pgrep -f body/lab), hör auf.
3. Ist scripts/check.sh rot oder die CI auf main rot, repariere nur das.
4. Sonst genau eine Fähigkeit nach "So entsteht eine Fähigkeit": die vorderste unter "Als Nächstes" in der README,
   die nicht in docs/IN_ARBEIT.md steht. Mit deinem Namen eintragen und sofort pushen, erst dann anfangen.
5. Spielregeln nur aus docs/SPIELWISSEN.md (Minecraft 1.21.1). Test zuerst, rot aus dem richtigen Grund.
   Bestehende Tests änderst du nicht. Ist einer falsch, melde es.
6. Fertig: git pull --rebase --autostash, bei Änderungen in body/ scripts/check.sh --labor gruen, Dateien einzeln
   stagen, committen, pushen. Weist ein Git-Hook ab, behebe den Grund. Nie --no-verify.
7. Sieh dir die CI an. Ist sie durch deinen Commit rot und nicht schnell zu reparieren: git revert und pushen.
Höchstens drei Versuche, aus Protokollen nur passende Zeilen. Am Ende ist dein Klon sauber und deine Zeile in
IN_ARBEIT.md weg. Melde in drei Sätzen: was jetzt geht, welcher Test es beweist (mit Zahl wie "8 von 8" und ob
WACKLIG vorkam), was offen ist. Zahlen, Zeiten und Commits nur aus Befehlsausgaben, nie aus dem Gedächtnis.
```
