# body: der Körper von Blockmate

Fabric-Mod für Minecraft 1.21.1 (Client). Er läuft, gräbt, baut, kämpft und isst selbständig.
Was zu tun ist, entscheidet das Gehirn ([`brain/`](../brain/README.md)), über eine Schnittstelle in `gg.kai.body.api`.

**Herkunft:** [MiranCZ/altoclef](https://github.com/MiranCZ/altoclef), Commit
`1f8e038befeaed44b8a053402c69127866c46a4e` (MIT, siehe [LICENSE](LICENSE)). Der erste Commit in diesem Ordner
enthält den unveränderten Quellcode, alles danach ist von uns:

```bash
git log --oneline -- body
```

## Bauen

Braucht Java 21.

```bash
cd body && ./gradlew build
```

Das Jar liegt danach in `body/build/libs/`. Es enthält [Baritone](https://github.com/cabaletta/baritone) (LGPL-3.0).

## Testen

| Stufe | Was | Befehl |
|---|---|---|
| T1 | Entscheidungen als reine Funktionen (`gg.kai.body.decide`), ohne Minecraft | `./gradlew test` |
| T2 | echtes Spiel in einer flachen Testwelt, jede Lage 8-mal | `python3 lab/lab.py U1.2` |
| T3 | echter Lauf in frischer Welt, Auftrag „spiel durch“, keine Befehle | `python3 lab/lauf.py` |

Vor T2 und T3 einmal, und nach jeder Änderung am Mod:

```bash
./gradlew labCommands
```

Das Labor startet Server und Client selbst, stellt die Lage her, bewertet jeden Durchgang und beendet beide wieder.
Es öffnet ein Minecraft-Fenster, auf Linux ohne Bildschirm ein unsichtbares. Grün ist nur 8 von 8 in jeder Lage. `--write` trägt das Ergebnis in den
[Skilltree](../docs/skilltree/ueberleben.md) ein. Protokolle: `run/client/lab.log` und `run/server/lab.log`.

In der CI läuft beides bei jeder Änderung an `body/`.

**Neuer Test:** Eine Lage ist eine Funktion `(lab) -> dict` mit `ok`, Vorbild ist [lab/eat.py](lab/eat.py). In
[lab/lab.py](lab/lab.py) unter `CHECKS` mit der Nummer aus dem Skilltree eintragen. Serverbefehle wie `/give`
sind nur hier erlaubt, nie in einem echten Lauf.
