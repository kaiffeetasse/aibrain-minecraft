# Arbeitsregeln für Agenten

Gilt für alle, die hier mitarbeiten: Hermes, Claude Code, Menschen. Ziel: **Blockmate**, ein Minecraft-Mitspieler.
Was als Nächstes dran ist, steht in der [README](README.md#fortschritt) und in der [ROADMAP](docs/ROADMAP.md).

## Prüfen

```bash
scripts/check.sh
```

| Befehl | Was | Dauer |
|---|---|---|
| `scripts/check.sh` | Ruff, Python-Tests, Skilltree aktuell | Sekunden |
| `scripts/check.sh --java` | dazu Mod bauen und Logik-Tests (T1) | 1 Minute, beim ersten Mal 10 |
| `scripts/check.sh --labor U1.2` | dazu ein Test im echten Spiel (T2) | 5 Minuten |
| `python3 body/lab/lauf.py --minutes 5` | kurzer Probelauf in frischer Welt, zählt nicht | 8 Minuten |
| `python3 body/lab/lauf.py --write` | ganzer Lauf (T3), wird eingetragen | bis 3 Stunden |

Nichts davon braucht ein LLM. Nötig sind Python 3.10 oder neuer, `ruff`, Java 21 und etwa 6 GB freier
Arbeitsspeicher. Auf Linux ohne Bildschirm zusätzlich `xvfb`, das Labor benutzt es von selbst.

## So entsteht eine Fähigkeit

1. Eine offene Fähigkeit nehmen, die unter „Als Nächstes“ vorne steht. **Nur eine.**
2. Den Test zuerst schreiben. Er muss **rot** sein, und zwar aus dem richtigen Grund.
   - T1: Entscheidung als reine Funktion in `body/src/main/java/gg/kai/body/decide/`, Vorbild `Shield.java`
   - T2: Lage im Labor, Vorbild [body/lab/eat.py](body/lab/eat.py), eintragen in `CHECKS` in [body/lab/lab.py](body/lab/lab.py)
3. So wenig ändern wie möglich, bis er grün ist. T2 heißt 8 von 8.
4. Ergebnis eintragen: T2 mit `python3 body/lab/lab.py <Nummer> --write`, T1 von Hand in `docs/skilltree/tests.json`.
5. `scripts/check.sh --java`, dann committen und pushen.

Nach drei erfolglosen Versuchen aufhören, unter „Offen“ in der ROADMAP notieren, was beobachtet wurde, und fertig.

## Feste Regeln

- **Balken und Haken setzt nur `scripts/skilltree.py`** aus Messergebnissen. Nie einen Test abschwächen, damit er grün wird.
- **Befehle wie `/give` nur im Labor.** In echten Läufen und auf echten Servern nie.
- **Beweis ist der Zustand auf dem Server**, nicht die Meldung des Bots oder eines Agenten.
- **Erst Code, dann Modell.** Welches Modell wofür: [MODELLE.md](docs/MODELLE.md). Gefahr entscheidet immer der Körper.
- **Nicht bauen, während ein Lauf läuft:** `python3 scripts/nachtlauf.py --frei` muss mit 0 enden.
- **Nur selbst gestartete Programme beenden.** Labor und Lauf räumen von allein auf.
- **Geheimnisse nie ausgeben oder committen.** Das Repo ist öffentlich. Keine Adressen, Tokens, Zugangsdaten.
- Bekannte Fallen vorher lesen: [ERKENNTNISSE.md](docs/ERKENNTNISSE.md).

## Git

- Autor ist `kaiffeetasse <qyp@web.de>`, im Klon gesetzt.
- Vorher `git pull --rebase`, danach `scripts/check.sh`. Auch ein Merge ohne Konflikt kann Code zerstören.
- Nur genannte Dateien stagen, **nie `git add -A`**. Kein Force-Push auf `main`.
- Nach dem Push das CI-Ergebnis ansehen. Rot auf `main` geht vor allem anderen.
