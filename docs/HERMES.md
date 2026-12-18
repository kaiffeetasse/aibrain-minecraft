# Hermes

Hermes ist der Agent auf dem Linux-Rechner. Dort laufen der Nachtlauf um 01:30 (ohne LLM) und einmal am Tag der
Auftrag unten. Für ihn gelten dieselben [Arbeitsregeln](../AGENTS.md) wie für alle.

| Vorher | Nachher |
|---|---|
| 7 Zeitpläne, zwei davon stündlich mit LLM | 2 Zeitpläne, einer davon ohne LLM |
| Bot spielt auf dem echten Server | Bot spielt in eigenen Testwelten auf dem Linux-Rechner |
| eigener Mod für 26.x | AltoClef für 1.21.1 |

`mc.kai.gg` läuft seit dem 16.12.2026 auf 1.21.1 mit neuer Welt. **Der alte Client (26.x) kommt dort nicht mehr
hinein.** Wer den Bot dort mitspielen lassen will, nimmt [`scripts/mitspielen.py`](../README.md#mitspielen).

Die alte Konsole (`aibrain-web`) ist seit dem 16.12.2026 aus. Dafür läuft der Dienst `blockmate` aus
`~/workspace/blockmate-dienst` ([Dauerbetrieb](BETRIEB.md)). Spielt der Bot um 01:30, fällt der Nachtlauf aus.

## Täglicher Auftrag

Prompt des Hermes-Zeitplans `blockmate-bauen` (täglich 09:00). Die Regeln stehen im Repo, der Prompt verweist nur
darauf. Ändern sich die Regeln, bleibt der Zeitplan, wie er ist.

```text
Arbeite in /home/kai/workspace/blockmate, mit JAVA_HOME=$HOME/.local/jdk-21. In docs/IN_ARBEIT.md heißt du "Hermes".
Schick mir zuerst ~/.cache/blockmate/nachtlauf.txt als Nachricht, höchstens 12 Zeilen.
Dann git pull --rebase und mach, was in CONTRIBUTING.md steht. Höchstens 60 Werkzeugaufrufe.
```

## Umstellung (einmalig, 16.12.2026)

Der Text im Kasten hat die alten Zeitpläne abgeschaltet, den neuen Stand nach `main` übernommen und die zwei neuen
gestartet.

````text
Stell das Minecraft-Projekt auf die neue Version um. Repo: github.com/kaiffeetasse/aibrain-minecraft, Branch "neuanfang".

REGELN
- Arbeite die Schritte der Reihe nach ab. Weicht etwas ab, halte an und frag mich.
- Gib nie Tokens, Passwoerter oder Inhalte von .env-Dateien aus.
- Nichts loeschen: alte Zeitplaene pausieren, Dienste stoppen, der alte Ordner bleibt liegen.
- Fass den Minecraft-Server und dessen Welt nicht an. Brauchst du sudo, nenn mir den Befehl und warte.

1. ANSEHEN
   Alter Ordner: /home/kai/workspace/minecraft-aibrain
   Zeig mir kurz: `hermes cron list`, `systemctl list-units --all 'aibrain*' 'mclogin*'` (auch mit --user),
   `git status -sb` im alten Ordner, `free -g`, `df -h /home`.

2. ALTES ANHALTEN, in dieser Reihenfolge
   a) Zeitplan 985e71246af6 (aibrain-client-waechter) pausieren. Er beendet fremde Minecraft-Prozesse
      und wuerde die neuen Tests abschiessen.
   b) 361abe754d5c, 1ae55c6da1d5, c7e74029ef87, 39ce7d747605, 67cde043508a, 79a75ab2e1e1 pausieren,
      dazu jeden weiteren, der mit dem alten Ordner arbeitet.
   c) Warten, bis kein alter Lauf mehr aktiv ist. Dann aibrain-client und aibrain-chat stoppen und deaktivieren.
      aibrain-web darf aus dem alten Ordner weiterlaufen.
   d) Liegt im alten Ordner etwas Ungepushtes: auf einen neuen Branch "alt-rest" committen (Dateien einzeln
      nennen, keine Geheimnisse) und pushen, nicht auf main.
   e) Damit von dort nichts mehr auf main landet:
      git -C /home/kai/workspace/minecraft-aibrain remote set-url --push origin gesperrt

3. NEUER ORDNER
   cd /home/kai/workspace
   git clone "$(git -C minecraft-aibrain remote get-url origin)" blockmate && cd blockmate
   git config user.name kaiffeetasse && git config user.email qyp@web.de
   Lies AGENTS.md und docs/ERKENNTNISSE.md. Ab jetzt gelten diese Regeln.

4. NEUEN STAND NACH MAIN UEBERNEHMEN
   Erst pruefen, ob seit dem Tag jemand am neuen Teil gearbeitet hat. Diese Ausgabe muss leer sein, sonst frag mich:
   git diff --stat altes-projekt origin/main -- body docs/skilltree docs/superpowers scripts/recherche.py scripts/skilltree.py
   Dann:
   git tag -a altes-projekt-ende -m "main direkt vor dem Neuanfang" origin/main
   git switch neuanfang
   git merge -s ours origin/main -m "merge: Neuanfang ersetzt den alten Stand"
   git switch main && git merge --ff-only neuanfang
   git push origin main altes-projekt-ende
   "-s ours" ist Absicht: Der Inhalt von neuanfang gilt, die alte Historie bleibt erhalten. Kein Force-Push.

5. RECHNER VORBEREITEN
   - Java 21 nach ~/.local/jdk-21 (Temurin oder Microsoft, offizielle Quelle, Pruefsumme vergleichen).
     Das vorhandene Java 25 bleibt. Vor jedem Befehl: export JAVA_HOME=$HOME/.local/jdk-21
   - Vorhanden sein muessen: python3 ab 3.10, ruff, xvfb-run, Mesa (libgl1-mesa-dri, libglx-mesa0).

6. PRUEFEN
   scripts/check.sh --labor U1.2
   Erwartet: "U1.2: 16 von 16" und am Ende "ALLES GRUEN". Beim ersten Mal dauert das Herunterladen einige Minuten.
   python3 body/lab/lauf.py --minutes 5
   Erwartet: Exit 0 und mindestens "Erreicht: E1".
   python3 scripts/modelle.py probe
   Kostet unter 0,001 USD. Zeig mir die Tabelle. Liegt das kostenlose Modell bei mindestens 2 von 3 falsch, nimm es in
   MODELS (scripts/modelle.py) heraus und halte das Ergebnis in docs/MODELLE.md fest.

7. ZWEI NEUE ZEITPLAENE
   a) Nachtlauf, 01:30, ohne LLM, dauert bis zu 3 Stunden, deshalb als Dienst und nicht als Hermes-Zeitplan:
      mkdir -p ~/.config/systemd/user && cp deploy/blockmate-nachtlauf.* ~/.config/systemd/user/
      systemctl --user daemon-reload && systemctl --user enable --now blockmate-nachtlauf.timer
      Damit er ohne Anmeldung laeuft, muss "loginctl show-user $USER -p Linger" yes sein.
   b) Hermes-Zeitplan "blockmate-bauen", taeglich 09:00, mit dem Modell, das fuer Code am besten ist, und einem
      guenstigeren als Ersatz. Prompt (seit 18.12. gilt der kurze unter "Taeglicher Auftrag" oben):

      "Arbeite in /home/kai/workspace/blockmate, mit JAVA_HOME=$HOME/.local/jdk-21. Lies AGENTS.md.
      Schick mir zuerst ~/.cache/blockmate/nachtlauf.txt als Nachricht, hoechstens 12 Zeilen.
      Endet `python3 scripts/nachtlauf.py --frei` nicht mit 0, hoer hier auf.
      Arbeite direkt auf main, ohne Branches. git pull --rebase, dann scripts/check.sh.
      Ist etwas rot oder die CI auf main rot, repariere nur das.
      Sonst nimm genau eine offene Faehigkeit, die vorderste unter 'Als Naechstes' in der README, die nicht in
      docs/IN_ARBEIT.md vergeben ist. Trag sie dort mit 'Hermes' und Datum ein und push das sofort. Geh dann nach
      'So entsteht eine Faehigkeit' in AGENTS.md vor. Test zuerst, er muss rot sein. Bestehende Tests aenderst du nie.
      Vor dem Push lasse scripts/check.sh laufen; Code in body/ zusaetzlich mit dem passenden scripts/check.sh --labor TEST.
      Der volle Labortest laeuft taeglich in der CI. Sieh dir danach die CI
      an. Ist sie durch deinen Commit rot und nicht schnell zu reparieren: git revert und pushen.
      Hoechstens drei Versuche und 60 Werkzeugaufrufe. Lies nie ganze Protokolle, nur passende Zeilen.
      Am Ende ist das Verzeichnis sauber: gepusht oder zurueckgenommen, sonst faellt der Nachtlauf aus.
      Deine Zeile in docs/IN_ARBEIT.md ist dann wieder weg.
      Melde in drei Saetzen: was jetzt geht, womit es bewiesen ist, was offen ist."

   Mehr Zeitplaene nicht. Was sich ohne Modell pruefen laesst, prueft die CI.

8. STARTEN
   systemctl --user start --no-block blockmate-nachtlauf.service
   Nach 10 Minuten nachsehen, ob body/run/lauf/timeline.jsonl waechst.

9. MELDEN, hoechstens 10 Zeilen
   Was ist pausiert, was laeuft neu, Ergebnis von Schritt 6, wann kommt der erste Bericht, was brauchst du von mir.

ZURUECK
Neue Zeitplaene anhalten, die alten fortsetzen, aibrain-client und aibrain-chat wieder aktivieren, im alten Ordner
"git remote set-url --delete --push origin gesperrt". Der alte Stand ist der Tag altes-projekt-ende.
````
