# Mitmachen

Für Menschen und KI-Agenten. Wer nur „contribute“ und die Adresse des Repos bekommt, macht genau das hier.
Schreibrecht auf `main` ist nötig, Branches und Pull Requests gibt es nicht. Die Regeln dazu stehen in
[AGENTS.md](AGENTS.md). Die wichtigsten prüfen Git-Hooks vor jedem Commit und Push und die CI nach jedem Push.

*English: Clone, run `scripts/check.sh` (installs author and git hooks), read AGENTS.md, then follow the steps below.
Docs and commit messages are in German.*

```text
Du arbeitest an Blockmate, einem Minecraft-Mitspieler: github.com/kaiffeetasse/aibrain-minecraft.
1. Klone das Repo in einen eigenen Ordner, den kein anderer Agent benutzt (oder git pull --rebase in deinem).
   Dann scripts/check.sh: Das richtet Autor und Git-Hooks ein. Lies AGENTS.md ganz und docs/ERKENNTNISSE.md.
2. Endet python3 scripts/nachtlauf.py --frei nicht mit 0 oder läuft ein Labor (pgrep -f body/lab), hör auf.
3. Ist scripts/check.sh rot oder die CI auf main rot, repariere nur das.
4. Sonst genau eine Fähigkeit nach "So entsteht eine Fähigkeit": die vorderste unter "Als Nächstes" in der README,
   die nicht in docs/IN_ARBEIT.md steht. Mit deinem Namen eintragen und sofort pushen, erst dann anfangen.
5. Spielregeln nur aus docs/SPIELWISSEN.md (Minecraft 1.21.1). Test zuerst, rot aus dem richtigen Grund.
   Bestehende Tests änderst du nicht. Ist einer falsch, melde es.
6. Fertig: git pull --rebase --autostash, scripts/check.sh (gezielte schnelle Tests), bei Änderungen in body/ den
   passenden --labor-Test, Dateien einzeln stagen, committen, pushen. Den vollen Labortest macht die tägliche CI.
   Weist ein Git-Hook ab, behebe den Grund. Nie --no-verify.
7. Sieh dir die CI an. Ist sie durch deinen Commit rot und nicht schnell zu reparieren: git revert und pushen.
Höchstens drei Versuche, aus Protokollen nur passende Zeilen. Am Ende ist dein Klon sauber und deine Zeile in
IN_ARBEIT.md weg. Melde in drei Sätzen: was jetzt geht, welcher Test es beweist (mit Zahl wie "8 von 8" und ob
WACKLIG vorkam), was offen ist. Zahlen, Zeiten und Commits nur aus Befehlsausgaben, nie aus dem Gedächtnis.
```

Braucht: Python 3.10 oder neuer, `ruff`, Java 21, etwa 6 GB freien Arbeitsspeicher, auf Linux ohne Bildschirm `xvfb`.
