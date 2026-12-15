# Entwurf: Skilltree, Fortschrittsbalken und Unterbau

Stand 15.12.2026. **Entwurf, noch nicht freigegeben.** Vision und Entscheidungen stehen in
[ROADMAP.md](../../ROADMAP.md).

## Worum es geht

Blockmate ist ein Mitspieler, den man auf seinen Server einlaedt. Er uebernimmt laestige Aufgaben
und kann Minecraft auch allein durchspielen. Dafuer braucht er viele kleine Faehigkeiten, die
einzeln zuverlaessig funktionieren. Das LLM setzt sie zu grossen Aufgaben zusammen.

Dieser Entwurf legt fest:

1. welche Faehigkeiten es gibt und wie sie geordnet sind (Skilltree)
2. wann eine Faehigkeit als geschafft gilt (Tests und echter Lauf)
3. wie der Fortschrittsbalken berechnet wird
4. worauf das Ganze aufbaut (Unterbau)

**Nicht Teil davon:** Mods (spaeter), Optik der Bewegungen, Vermarktung.
**Gescheitert waere es,** wenn der Balken steigt, ohne dass der Bot in einer frischen Welt weiter kommt.

## Unterbau: drei Wege

| Weg | Dafuer | Dagegen |
|---|---|---|
| **A. AltoClef als Koerper, eigenes Gehirn darueber** (Empfehlung) | Spielt heute ohne LLM bis ins End (Lauf 2, 54 min, kein Tod bis dahin). MIT-Lizenz, Aenderungen sind in Sekunden gebaut. 1.21.1 ist auch fuer spaetere Mods eine gute Version | Hat keine eigenen Tests. Ueberleben ist schwach. Findet Bloecke durch Waende (X-Ray). Kennt nur Vanilla. Laeuft nur bis 1.21.1 |
| B. Eigenen Client-Mod ausbauen | Gehoert uns, aktuelle Version (26.4), laeuft schon auf `mc.kai.gg` | Steht bei 10 von 13 einfachen Aufgaben. Alles ab Eisen muessten wir selbst bauen |
| C. Mineflayer | Braucht keinen echten Client, gut automatisch testbar | Vorhanden sind nur Bausteine, der Spielablauf fehlt. Fuer Mods ungeeignet |

A spart den groessten Teil der Arbeit. Was fehlt, sind vor allem einzelne Faehigkeiten zum
Ueberleben, und genau die lassen sich klein schneiden und testen.

**Aufteilung bei A**

```
Gehirn (Python, versionsunabhaengig)        Chat, Gedaechtnis, Etappenplanung, Recherche
        |  HTTP: auftrag, status, stopp, zustand, ereignisse
Koerper (AltoClef-Fork, Fabric 1.21.1)      "hole 3 Eisen", "geh zu x/y/z", "folge Kai", Ueberleben
```

- Das Gehirn kennt keine AltoClef-Interna. So laesst sich der Koerper fuer Mods spaeter tauschen.
- Plan v2 und `mcdo.py` bleiben. Ihre Schritte werden groeber: ein Auftrag statt zwanzig Einzelgriffe.
- Gefahr erkennen und reagieren passiert immer im Koerper. Das LLM ist dafuer zu langsam.

## Skilltree

Drei Aeste, jeder mit eigenem Balken.

| Ast | 100 % heisst |
|---|---|
| **Vanilla** | Frische Welt, Auftrag „besiege den Enderdrachen", in einem Run geschafft |
| **Blockmate** | Ein Spielabend mit Kai, ohne dass jemand eingreifen muss |
| **Mods** | Ein Mekanism-Reaktor laeuft sicher. Beginnt erst nach Vanilla |

### Vanilla: zehn Etappen

| # | Etappe | Faehigkeiten (Auswahl) | Beweis im echten Lauf |
|---|---|---|---|
| E1 | Holz | Baum faellen, Bretter, Werkbank, Holzspitzhacke | Holzspitzhacke im Inventar |
| E2 | Stein | Stein abbauen, Steinwerkzeug, Ofen | Steinspitzhacke |
| E3 | Eisen | Eisen finden, schmelzen, Eimer, Schild | Eisenspitzhacke |
| E4 | Diamant | Tief graben, Lava umgehen, Diamantwerkzeug | Diamantspitzhacke |
| E5 | Nether | Lava holen, Portal bauen, anzuenden | Dimension `the_nether` |
| E6 | Lohenruten | Netherfestung finden, Lohen bekaempfen | 6 Lohenruten gesammelt (reichen fuer 12 Augen) |
| E7 | Enderaugen | Perlen sammeln, Augen craften | 12 Enderaugen im Inventar |
| E8 | Endportal | Festung anpeilen, hingraben, Portal fuellen | Dimension `the_end` |
| E9 | Kristalle | Bogen und Pfeile mitnehmen, Kristalle abschiessen, Tuerme, Absturz vermeiden. Lauf 2: 8 Kristalle standen nach 53 min noch | kein `end_crystal` mehr |
| E10 | Drache | erst nach E9, weil Kristalle ihn heilen; Betten oder Schwert, Drachenatem meiden. Lauf 2: Drache am Ende bei 200 von 200 Leben | Fortschritt „Free the End" |

### Ueberleben: gilt in jeder Etappe

| ID | Faehigkeit | Warum | Stand |
|---|---|---|---|
| U1 | Unter Beschuss fertig essen | Tod 1 in Lauf 1 | Fix gebaut, 16 Laborlaeufe und Lauf 2 (32 Bissen) ohne Abbruch durch den Schild |
| U2 | Bei wenig Leben in Sicherheit gehen | Tod 3: 90 s mit 8,5 Leben herumgestanden | offen |
| U3 | Sich wehren oder fliehen, auch wenn er essen will | Verteidigung ist dann heute aus | offen |
| U4 | Lava meiden, auch im Kampf | Tod 2, alle Enderaugen verloren | offen |
| U5 | Nach dem Tod die Sachen holen | keine Routine vorhanden, 5 Minuten Zeit | offen |
| U6 | Wertvolles vor riskanten Wegen in einer Truhe sichern | Enderaugen lagen in der Lava | offen |
| U7 | Feststecken erkennen und etwas anderes versuchen | 4 Minuten Kaninchensuche in Lauf 1, 10 Minuten Stillstand bei 5 Leben in Lauf 2 | offen |
| U8 | Genug Essen mitnehmen und rechtzeitig auffuellen | Lauf 2: im End nach 40 min leer, keine Heilung mehr, 13 min spaeter tot | offen |

### Blockmate

| Bereich | Beispiele |
|---|---|
| Begleiten | folgen, warten, herkommen, beim Kampf helfen |
| Sammeln | „farm mir 1000 Holz", Setzlinge nachpflanzen, in die richtige Truhe legen |
| Hof | Feld bestellen, ernten, nachsaeen, Tiere versorgen |
| Bauen | Netherportal neben das Haus, Wand, einfaches Haus |
| Ruecksicht | nichts abbauen, was Kai gebaut hat; nichts aus fremden Truhen nehmen |
| Reden | Auftraege im Chat verstehen, nachfragen, sagen wenn etwas nicht klappt |
| Teamarbeit | zwei Bots teilen sich einen Auftrag, ohne sich in die Quere zu kommen |

## Auftraege: Web, Chat und mehrere Bots

**Heute** gibt es zwei getrennte Wege, die nichts voneinander wissen:

| Weg | Zerlegt von | Aufgabenliste in der UI |
|---|---|---|
| Web (`connector_agent.py`, 24 Schritte) | LLM, 2 bis 6 Punkte | ja, aber das LLM hakt selbst ab. Bis zu 5 Auftraege warten |
| Minecraft-Chat (`chat_agent.py`, 16 Schritte) | LLM, Schritt fuer Schritt | nein |

**Kuenftig** gibt es ein gemeinsames **Auftragsbuch** im Gehirn. Web und Chat schreiben beide hinein,
beide sehen denselben Stand.

```
"Bau mir ein Netherportal neben das Haus"      (Web oder Chat)
   LLM teilt in Etappen:   Diamantspitzhacke -> 10 Obsidian -> Feuerzeug -> Portal bauen
   LLM plant die Etappe:   hole 3 Diamanten -> craft diamond_pickaxe
   Koerper fuehrt aus:     sucht, graebt, isst, wehrt sich               (ohne LLM)
   Pruefung:               diamond_pickaxe im Inventar? -> Haken in der UI
```

- Die Liste in der UI zeigt genau diese Etappen und Schritte. Den Haken setzt die Pruefung, nicht das LLM.
- Scheitert eine Etappe, plant das LLM sie neu. Kommt es nicht weiter, fragt der Bot nach.
- Im Chat gelten „stopp", „was machst du?" und neue Auftraege sofort. Auftraege geben nur freigegebene Spieler.

**Mehrere Bots** arbeiten aus demselben Auftragsbuch:

- Das LLM teilt einen Auftrag in Teile, die unabhaengig voneinander gehen. Mengen teilt einfacher Code auf
  (1000 Holz auf 2 Bots: je 500).
- Ein Bot nimmt sich einen Teil, damit ist der fuer andere gesperrt. Meldet er sich nicht mehr, wird der Teil wieder frei.
- Jeder Sammelauftrag bekommt ein eigenes Gebiet, damit nicht zwei am selben Baum stehen.
- Uebergabe laeuft ueber eine gemeinsame Truhe. Wer etwas daraus braucht, reserviert es vorher.
- Die Bots reden nicht per LLM miteinander. Das Auftragsbuch ist die Absprache, das ist billiger und testbar (T1).

Zuerst kommt ein Bot, der zuverlaessig ist, dann zwei. Jeder Bot braucht einen eigenen Client (heute bis 4 GB RAM)
und einen eigenen Spielernamen auf der Whitelist.

## Wann ist eine Faehigkeit geschafft?

| Stufe | Was laeuft | Dauer | Wofuer |
|---|---|---|---|
| **T1 Logik** | Reiner Code mit ausgedachter Mini-Welt, kein Minecraft | Millisekunden | Entscheidungen: essen, blocken, fliehen? Welches Ziel zuerst? |
| **T2 Labor** | Flache Testwelt, Lage per Serverbefehl hergestellt, Client spielt | 5 bis 60 Sekunden | Zusammenspiel mit echter Spielmechanik |
| **T3 echter Lauf** | Frische Welt, keine Befehle, keine Hilfe | bis 3 Stunden | Beweis, dass es im Spiel traegt |

- T1 ist der Normalfall. Dafuer wandern Entscheidungen aus AltoClef in kleine Funktionen ohne
  Minecraft-Abhaengigkeit: Zustand rein, Aktion raus.
- T2 gibt es schon fuer das Essen: 16 Laeufe je Fassung in wenigen Minuten, vorher und nachher verglichen.
- Befehle wie `/give` sind nur in T2 erlaubt, nie in T3.
- Zufall gehoert dazu. Ein T2-Test besteht, wenn **8 von 8** Durchgaengen klappen.
- Jeder Tod in T3 wird zu einem T1- oder T2-Test, bevor jemand etwas repariert.

## Fortschrittsbalken

Jede Vanilla-Etappe zaehlt 10 Punkte:

- **5 Punkte fuer Tests:** Anteil der Faehigkeiten dieser Etappe mit gruenem T1 oder T2
- **5 Punkte fuer echte Laeufe:** in wie vielen der **letzten 5 Laeufe** wurde die Etappe erreicht?
  Fehlende Laeufe zaehlen als nicht geschafft

Die Ueberlebens-Faehigkeiten gehen in die Testpunkte jeder Etappe ein. 100 % werden erst angezeigt,
wenn zusaetzlich ein einzelner Run ohne X-Ray den Drachen besiegt hat. Bis dahin endet der Balken bei 99 %.

Ein Gluecksfall hebt den Balken so nur wenig, und wer schlechter wird, faellt zurueck. Blockmate und
Mods bekommen denselben Aufbau, ihre Aufgaben werden festgelegt, wenn sie dran sind.

**So sieht es in der README aus** (Zahlen nur als Beispiel):

```
Vanilla     ███░░░░░░░░░░░░░░░░░  14 %   naechster Schritt: U3 sich wehren
Blockmate   ░░░░░░░░░░░░░░░░░░░░   0 %
Mods        ░░░░░░░░░░░░░░░░░░░░   0 %   spaeter
```

## Wo steht was?

| Datei | Inhalt |
|---|---|
| `docs/skilltree/skills.json` | Einzige Quelle: Faehigkeiten, Voraussetzungen, zugehoerige Tests |
| `docs/skilltree/runs.json` | Echte Laeufe: Datum, Version, Seed, erreichte Etappen, Tode mit Ursache, X-Ray ja/nein |
| `docs/skilltree/vanilla.md`, `ueberleben.md`, `blockmate.md`, `mods.md` | Erzeugt: alle Aufgaben eines Bereichs |
| `README.md` | Erzeugter Block: drei Balken und die Ueberkategorien |
| `scripts/skilltree.py` | Rechnet die Balken aus und schreibt die Seiten. Die CI prueft, dass sie aktuell sind |

Balken und Haken setzt nur das Skript anhand von Testergebnissen, nie eine Person oder ein LLM.
Die Tabelle „Simple Things" aus der ROADMAP geht im Skilltree auf.

## Reihenfolge

1. Skilltree-Dateien, Skript und README-Balken
2. AltoClef-Fork mit Ess-Fix, Testgeruest fuer T1 und T2, Labor in der CI
3. U2 bis U7, jeweils erst der Test, dann der Fix
4. HTTP-Schnittstelle zwischen Gehirn und Koerper, `mcdo.py` darauf umstellen, gemeinsames Auftragsbuch fuer Web und Chat
5. `mc.kai.gg` auf 1.21.1 mit neuer Welt. Vorher Backup, die stuendlichen Cronjobs pausieren
6. Laeufe bis zum Drachen, daneben die ersten Blockmate-Aufgaben
7. Zweiter Bot

Nach jeder Stufe schauen wir auf den Balken und planen neu.

## Risiken

- **T2 in der CI ist unerprobt.** Der Client braucht dort einen virtuellen Bildschirm. Klappt das nicht,
  laeuft T2 nur auf dem Linux-Rechner, der heute schon den Client betreibt.
- **X-Ray.** Auf dem eigenen Server kein Problem, aber kein echtes Spielen. Laeufe werden markiert,
  abgeschaltet wird es nach dem ersten Drachen.
- **Duenne Datenlage.** Das Urteil ueber AltoClef beruht bisher auf zwei Laeufen in zwei Welten.

## Von Claude festgelegt, gern korrigieren

- 8 von 8 als Grenze fuer T2, die letzten 5 Laeufe fuer den Balken
- alle zehn Etappen zaehlen gleich viel
- `skills.json` als Quelle statt handgepflegter Markdown-Tabellen
- eigener Client-Mod und Server-Mod bleiben unveraendert liegen, bis der neue Weg sie ueberholt hat

## Das muss Kai entscheiden

1. Weg A, B oder C?
2. Darf der AltoClef-Fork als oeffentliches Repo unter `kaiffeetasse` liegen? Alternative: als Ordner hier im Repo.
