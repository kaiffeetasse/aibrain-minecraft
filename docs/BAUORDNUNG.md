# BAUORDNUNG — was ein Gebäude erfüllen muss, bevor es „fertig" heißt

Ein Haus ist nicht fertig, wenn die Wände stehen. Es ist fertig, wenn es bewohnbar
aussieht: Boden, Fenster, sauberer Innenraum, Dach. Jede Regel hier hat einen Test in
`scripts/bauabnahme.py` — „sieht gut aus" ist keine Prüfung, die ein Agent leisten kann.

```bash
python3 scripts/bauabnahme.py --box <x1> <y1> <z1> <x2> <y2> <z2>   # Exit 0 = bestanden
```

Der Aufruf liest den 3D-Ausschnitt über den Mod-Endpunkt `/box` (ein Request, keine
RCON-Prosa). Ein Haus von 7×5×7 = 245 Zellen ist in Millisekunden da.

## Regeln

1. **Boden vollständig.** Jede innere Zelle auf Bodenhöhe ist ein fester Block. Gras
   oder Erde als Boden zählt nicht: ein Haus hat einen *gebauten* Boden (Planks, Stein,
   Ziegel). Wer den Boden weglässt, hat eine Mauer um eine Wiese gebaut.
2. **Wände dicht.** Keine Lücke zwischen Boden und Decke, außer Fenstern und Tür.
3. **Fenster auf jeder Seite.** Mindestens eine Glasscheibe (`glass_pane`) je Himmels-
   richtung, auf Augenhöhe (Boden + 2). Ein fensterloses Haus ist eine Kiste.
4. **Innenraum frei.** Zwischen Boden und Decke steht nichts außer Möbeln: Bett, Truhe,
   Ofen, Werkbank, Fackel, Leiter, Pflanze. Lose Bauplanken in der Luft sind ein Fehler,
   kein Detail — sie entstehen, wenn ein Lauf eine Wand zu weit zieht und nicht aufräumt.
5. **Decke geschlossen.** Jede Zelle der obersten Ebene ist ein Block.
6. **Licht.** Eine Lichtquelle je 16 Bodenfelder, innen. Ohne Licht spawnen Mobs.
7. **Tür.** Zwei Blöcke hoch, begehbar, eine Türspalte. Keine Schwelle, die man
   hochspringen muss.
8. **Einrichtung vorhanden.** Ein Haus ohne Inventar ist eine Hülle: **Truhe,
   Werkbank, Ofen und Bett** gehören hinein. Ein Ofen im Boden ist kein Ofen — er ist
   ein Loch mit Ofenoptik. Möbel stehen **auf** dem Boden, haben Luft darüber und
   mindestens einen freien Nachbarn, sonst kommt niemand heran.
9. **Keine schwebenden Baublöcke.** Planks, Stein, Glas, Türen und Fackeln, die in der
   Luft hängen (kein Block darunter, kein Nachbar), werden abgebaut und eingesammelt.

## QOL-Regeln (was ein guter Spieler von selbst aufräumt)

Diese Dinge fragt niemand an, sie gehören zum Aufräumen am Ende einer Aufgabe — und das
Review prüft sie:

- **Möbel stehen drinnen.** Eine Werkbank, Truhe oder ein Ofen, der draußen im Gras steht,
  ist ein Fehler, nicht Dekoration. Alte Werkbänke vom Start werden abgebaut und
  eingesammelt (oder in die Truhe gelegt).
- **Nichts liegt herum.** Abgebaute Blöcke werden aufgesammelt; eine Item-Entität am alten
  Platz ist ein offener Punkt.
- **Vorräte in die Truhe**, nicht ins Inventar stopfen, wenn das Inventar voll wird.
- **Wege frei:** keine Blöcke im Türdurchgang, keine Fackel im Weg.
- **Kein Werkzeug draußen liegen lassen**, kein halb abgebauter Block.

## Review am Ende jeder Aufgabe

`scripts/bauabnahme.py` prüft das Gebäude, `scripts/task_review.py` prüft zusätzlich die
Umgebung (schwebende Baublöcke, offene Punkte aus `docs/OFFEN.md` im Umkreis):

```bash
python3 scripts/task_review.py --box <x1> <y1> <z1> <x2> <y2> <z2> --radius 10
```

Exit 1 = Mängelliste mit Koordinaten. Der Lauf behebt sie **noch im selben Lauf** und
prüft erneut (max. drei Runden). Erst dann darf ein Punkt als fertig gelten. Was nicht
in der Zeit passt, wird mit Koordinaten in `docs/OFFEN.md` eingetragen — nicht
stillschweigend als erledigt verbucht.

## Reihenfolge beim Bauen (damit die Abnahme nicht dreimal fehlschlägt)

1. Grundriss abstecken (Umriss auf Bodenhöhe).
2. **Boden legen**, bevor die Wände hochgehen — sonst steht man später im Loch.
3. Wände Lage für Lage, Fensteröffnungen aussparen.
4. Fenster einsetzen (Glas: Sand schmelzen, Scheiben craften).
5. Tür einsetzen, Durchgang zwei hoch prüfen.
6. Aufräumen: alles, was nicht hingehört, abbauen (Inventar mitnehmen).
7. Dach, dann Licht.
8. `bauabnahme.py` laufen lassen. Rot = nicht fertig, egal wie gut es aussieht.

## Material

Ein Haus ist aus **einem** Holzsortiment (Planks + Tür + Stufe). Kein Mischmasch aus
Dschungel und Mangrove: `craft` prüft die Ziel-ID nicht (Known Issue), deshalb nach dem
Craften das Inventar gegen die gewünschte Sorte prüfen.

## Warum das notiert ist

Das erste Haus (11.12.) hatte 23 fehlende Bodenfelder, null Fenster und zwei lose
Planken an der Decke — von außen ein Haus, innen eine Baustelle. Die Abnahme findet
genau diese drei Fehler mit Koordinaten:

```
FEHL Boden vollständig: 23 Löcher im Boden → 675/63/-493 …
FEHL Fenster auf jeder Seite: north 0, south 0, west 0, east 0
FEHL Innenraum ohne lose Blöcke: 2 → 675/66/-491 jungle_planks, 677/66/-490 jungle_planks
```
