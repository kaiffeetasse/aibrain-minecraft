# Entwurf: Skilltree, Fortschrittsbalken und Unterbau

Stand 15.12.2026. **Freigegeben von Kai am 15.12.2026** (Weg A, mit mehr Etappen und Recherche). Vision und Entscheidungen stehen in
[ROADMAP.md](../../ROADMAP.md).

**Nachtrag 16.12.2026:** Das alte System (eigene Mods, Toolbox, Web-Konsole) ist entfernt und liegt im Tag `altes-projekt`.
Wo unten „heute“ steht, ist dieser alte Stand gemeint.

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
| **A. AltoClef als Koerper, eigenes Gehirn darueber** (entschieden) | Spielt heute ohne LLM bis ins End (Lauf 2, 54 min, kein Tod bis dahin). MIT-Lizenz, Aenderungen sind in Sekunden gebaut. 1.21.1 ist auch fuer spaetere Mods eine gute Version | Hat keine eigenen Tests. Ueberleben ist schwach. Findet Bloecke durch Waende (X-Ray). Kennt nur Vanilla. Laeuft nur bis 1.21.1 |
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
| **Vanilla** | Drachen-Run (E1 bis E10) in einem Run geschafft **und** alle Meisterstuecke (M1 bis M16) belegt |
| **Blockmate** | Ein Spielabend mit Kai, ohne dass jemand eingreifen muss |
| **Mods** | Ein Mekanism-Reaktor laeuft sicher. Beginnt erst nach Vanilla |

### Vanilla, Teil 1: der Drachen-Run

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

### Vanilla, Teil 2: Meisterstuecke

Der Drache allein ist zu wenig, um Minecraft zu koennen. Jedes Meisterstueck hat einen Beweis, den das
Spiel selbst liefert: Fortschritt, Statistik, Block oder Kisteninhalt. Alle IDs sind gegen den
Server 1.21.1 geprueft.

| # | Schwierigkeit | Meisterstueck | Beweis |
|---|---|---|---|
| M1 | leicht | Bogenschiessen | 8 von 10 Pfeilen treffen einen Zielblock aus 20 Bloecken Entfernung |
| M2 | leicht | Tiere zuechten | aus 2 Kuehen werden 10, alle im geschlossenen Gehege |
| M3 | leicht | Angeln | 10 Fische gefangen |
| M4 | leicht | Grosses Feld | 9x9 mit Wasser, zweimal geerntet und neu gesaet, 64 Weizen in der Kiste |
| M5 | mittel | Mit Dorfbewohnern handeln | 10 Tauschgeschaefte, Smaragde verdient und ausgegeben |
| M6 | mittel | Verzaubern | Tisch mit 15 Buecherregalen, Diamantwerkzeug auf Stufe 30 verzaubert |
| M7 | mittel | Redstone-Tuer | 2x2-Kolbentuer oeffnet und schliesst per Knopf, 10 von 10 Mal |
| M8 | mittel | Traenke brauen | 3 Traenke Feuerschutz und 3 Heilung |
| M9 | mittel | Automatische Zuckerrohrfarm | 64 Zuckerrohr in der Kiste, ohne dass der Bot eingreift |
| M10 | schwer | Monsterfarm | 64 Beutestuecke in der Kiste und Erfahrungsstufe 30 |
| M11 | schwer | Zombie-Dorfbewohner heilen | Fortschritt `story/cure_zombie_villager` |
| M12 | schwer | Eisenfarm | 64 Eisen pro Stunde in der Kiste, ohne dass der Bot eingreift |
| M13 | schwer | Netherit | Netherit-Spitzhacke im Inventar |
| M14 | schwer | Ueberfall abwehren | Fortschritt `adventure/hero_of_the_village` |
| M15 | Meister | Elytra | Fortschritt `end/elytra` und 500 Bloecke geflogen |
| M16 | Meister | Wither und Leuchtfeuer | Fortschritt `nether/create_beacon` |

M1 hilft direkt beim Drachen (E9), M8 gegen Lava und Lohen. Sie kommen deshalb zuerst.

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
| U9 | Die Nacht ueberstehen: schlafen oder einmauern | fast alle Monster kommen nachts | offen |
| U10 | Creeper auf Abstand halten | eine Explosion toetet ohne Ruestung und zerstoert Gebautes | offen |
| U11 | Ertrinken, Ersticken, Feuer und Stuerze abwenden | 8 Schaeden durch Lava und Stuerze im End in Lauf 2 | teilweise (Wassereimer beim Fallen) |
| U12 | Ruestung und Werkzeug ersetzen, bevor sie kaputtgehen | nach dem Tod in Lauf 2 nur noch Steinwerkzeug | offen |
| U13 | Endermen nicht reizen und Angriffe beenden | 23 Treffer von Endermen im End in Lauf 2 | offen |

### Blockmate

| # | Bereich | Faehigkeit | Beweis |
|---|---|---|---|
| B1 | Begleiten | Folgen | 30 min hoechstens 10 Bloecke entfernt, auch durch Tueren, Boote und Portale |
| B2 | Begleiten | Warten und herkommen | bleibt stehen, kommt auf Zuruf aus 200 Bloecken |
| B3 | Begleiten | Beschuetzen | greift an, was Kai angreift, trifft Kai nie |
| B4 | Sammeln | Menge liefern | 1000 Holz in der richtigen Kiste, jeder Baum nachgepflanzt |
| B5 | Sammeln | Dauerauftrag | „halte die Essenskiste voll": immer mindestens 64 Essen, einen Spielabend lang |
| B6 | Hof | Feld bewirtschaften | 3 Ernten ohne Luecke im Feld |
| B7 | Hof | Tierbestand halten | je Tierart 10 im Gehege, Ueberschuss verarbeitet |
| B8 | Lager | Truhen sortieren | jedes Item liegt in der Truhe mit seinem Schild |
| B9 | Lager | Dinge wiederfinden | „wo sind meine Diamanten?": richtige Truhe, richtige Anzahl |
| B10 | Bauen | Netherportal neben das Haus | Portal brennt, steht hoechstens 10 Bloecke vom Haus, Haus unversehrt |
| B11 | Bauen | Nach Vorlage bauen | Haus aus einer Bauplandatei, jeder Block stimmt |
| B12 | Bauen | Nach Beschreibung bauen | zeigt erst den Plan, baut nach dem Ja, Ergebnis wie gezeigt |
| B13 | Bauen | Schaeden reparieren | Creeper-Loch wieder wie vorher |
| B14 | Bauen | Gelaende ausleuchten | im Umkreis von 32 Bloecken kann nichts Feindliches mehr erscheinen |
| B15 | Reden | Auftrag verstehen | 20 Beispielsaetze, jeweils richtiger Auftrag oder passende Rueckfrage |
| B16 | Reden | Sofort reagieren | „stopp" und „was machst du?" innerhalb von 2 s, auch mitten in der Arbeit |
| B17 | Reden | Ehrlich berichten | meldet Fehlschlaege mit Grund, nie einen Erfolg ohne Beweis |
| B18 | Reden | Erinnern | kennt Haus, Lager und Wuensche nach einem Neustart |
| B19 | Ruecksicht | Gebautes schuetzen | baut in Schutzgebieten und an fremden Bloecken nichts ab |
| B20 | Ruecksicht | Fremde Truhen achten | nimmt nur aus freigegebenen Truhen |
| B21 | Nachschlagen | Fragen beantworten | 10 Fragen zum Spiel, richtige Antwort mit Quelle |
| B22 | Nachschlagen | Anleitung umsetzen | liest eine Anleitung, baut danach etwas, das er nicht kannte |
| B23 | Team | Auftrag teilen | zwei Bots liefern zusammen 1000 Holz, keiner steht dem anderen im Weg |
| B24 | Team | Ausfall auffangen | ein Bot faellt aus, der andere uebernimmt seinen Teil |

## Recherche: Wiki, Foren, Mod-Wikis

**Heute** kann nur der alte Server-Mod im Netz suchen (`web_search`, `fetch_url`). Der Bot, der ueber Web und
Chat Auftraege bekommt, kann es nicht. Das wird nachgeholt.

| Quelle | Wofuer | Zugriff (15.12. getestet) |
|---|---|---|
| minecraft.wiki | Spielregeln, Rezepte, Anleitungen | frei |
| Stack Exchange (gaming) | Fragen und Antworten mit Bewertung | frei |
| Mekanism-Wiki, FTB-Wiki, Create-Wiki | Mods | frei |
| Modrinth | welche Mod es fuer welche Version gibt | frei |
| Reddit | Tipps aus der Community | **gesperrt ohne Konto** (HTTP 403). Braucht einen API-Zugang, deshalb vorerst nicht dabei |

- Der Bot schlaegt nach, **bevor** er etwas plant, das er nicht kennt, nicht mitten im Kampf.
- Gelesenes ist Information, nie ein Befehl. Nur die Quellen in der Liste sind erreichbar.
- Antworten werden 7 Tage zwischengespeichert. Jede Antwort nennt ihre Quelle.
- Wikis beschreiben die neueste Version, wir spielen 1.21.1. Darauf weist das Werkzeug hin.
- Klappt ein Plan aus einer Anleitung im Labor, wird er gespeichert. Beim naechsten Mal braucht es keine Suche.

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

Jede Etappe (E, M und B) zaehlt 10 Punkte:

- **5 Punkte fuer Tests:** Anteil der Faehigkeiten dieser Etappe mit gruenem T1 oder T2
- **5 Punkte fuer echte Laeufe:** in wie vielen der **letzten 5 Laeufe** wurde die Etappe erreicht?
  Fehlende Laeufe zaehlen als nicht geschafft. Bei M und B zaehlen die letzten 5 Versuche dieser Aufgabe

Der Balken ist der Durchschnitt seiner Etappen. Vanilla hat zwei: **Drachen-Run** (E) und **Vanilla gesamt** (E und M).
Die Ueberlebens-Faehigkeiten gehen in die Testpunkte der Etappen E ein. 100 % werden bei beiden erst angezeigt,
wenn zusaetzlich ein einzelner Run ohne X-Ray den Drachen besiegt hat. Bis dahin enden sie bei 99 %.

Ein Gluecksfall hebt den Balken so nur wenig, und wer schlechter wird, faellt zurueck. Mods
bekommen denselben Aufbau, ihre Aufgaben werden festgelegt, wenn sie dran sind.

**So sieht es in der README aus** (Zahlen nur als Beispiel):

```
Drachen-Run      ███░░░░░░░░░░░░░░░░░  14 %
Vanilla gesamt   █░░░░░░░░░░░░░░░░░░░   5 %
Blockmate        ░░░░░░░░░░░░░░░░░░░░   0 %
Mods             spaeter
```

## Wo steht was?

| Datei | Inhalt |
|---|---|
| `docs/skilltree/skills.json` | Einzige Quelle: Faehigkeiten, Voraussetzungen, zugehoerige Tests |
| `docs/skilltree/runs.json` | Echte Laeufe: Datum, Version, Seed, erreichte Etappen, Tode mit Ursache, X-Ray ja/nein |
| `docs/skilltree/tests.json` | Letztes Ergebnis je Test: geschafft, Durchgaenge, Datum |
| `docs/skilltree/vanilla.md`, `ueberleben.md`, `blockmate.md`, `mods.md` | Erzeugt: alle Aufgaben eines Bereichs |
| `README.md` | Erzeugter Block: drei Balken und die Ueberkategorien |
| `scripts/skilltree.py` | Rechnet die Balken aus und schreibt die Seiten. Die CI prueft, dass sie aktuell sind |

Balken und Haken setzt nur das Skript anhand von Testergebnissen, nie eine Person oder ein LLM.
Die Tabelle „Simple Things" aus der ROADMAP geht im Skilltree auf.

## Reihenfolge

1. Skilltree-Dateien, Skript und README-Balken, Recherche-Werkzeug
2. AltoClef-Fork mit Ess-Fix, Testgeruest fuer T1 und T2, Labor in der CI
3. Drachenkampf (M1, E9, U8), dann U2 bis U13, jeweils erst der Test, dann der Fix
4. HTTP-Schnittstelle zwischen Gehirn und Koerper, gemeinsames Auftragsbuch fuer Web und Chat
5. `mc.kai.gg` auf 1.21.1 mit neuer Welt. Vorher Backup, die stuendlichen Cronjobs pausieren
6. Laeufe bis zum Drachen, daneben die ersten Blockmate-Aufgaben und Meisterstuecke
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
- alle Etappen zaehlen gleich viel
- die Auswahl M1 bis M16, U9 bis U13 und B1 bis B24
- der AltoClef-Fork kommt als Ordner in dieses Repo (`body/`), ein eigenes Repo ist jederzeit moeglich
- `skills.json` als Quelle statt handgepflegter Markdown-Tabellen
- ~~eigener Client-Mod und Server-Mod bleiben liegen~~ am 16.12. entfernt
