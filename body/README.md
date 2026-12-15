# body: der Körper von Blockmate

Fabric-Mod für Minecraft 1.21.1 (Client). Er läuft, gräbt, baut, kämpft und isst selbständig.
Was zu tun ist, entscheidet das Gehirn (Python, `scripts/`).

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
