# Spielwissen

Nachschlagewerk für neue Tests und später für das Gehirn. Zusammengetragen im Dezember 2026 aus minecraft.wiki und
Bau-Foren, in eigenen Worten. **Wir spielen 1.21.1**, die Quellen beschreiben oft neuere Versionen.
Was mit (?) markiert ist, erst im Labor prüfen. Mehr findet `python3 scripts/recherche.py suche "…"`.

## Licht und Monster

- In der Oberwelt erscheinen Monster nur bei Blocklicht 0 und wenig Himmelslicht. Spawner und Phantome sind Ausnahmen.
- Im Nether schützt Licht kaum: Piglins und Lohen erscheinen bis Licht 11, Skelette bis 7, Ghasts immer.
- Fackel 14, Laterne und Leuchtstein 15. Licht fällt um 1 je Block. Auf unteren Halbstufen und Glas erscheint nichts.
- Im Gang alle 10 bis 12 Blöcke eine Fackel. Beim Hineingehen immer links setzen, dann führt rechts zurück.

## Graben

| Erz | Beste Höhe |
|---|---|
| Kohle | 95 |
| Kupfer | 48 |
| Eisen | 16, in Bergen 232 |
| Lapis | 0 |
| Gold | -16 |
| Redstone | -58 |
| **Diamant** | -58, sicherer graben auf **-54**: darunter sind Höhlen voll Lava |
| Smaragd | 232, nur in Bergen |
| Antiker Schrott (Nether) | 15 |

- Nie senkrecht nach unten, sondern als Treppe.
- Hauptgang mit Seitengängen. 5 bis 6 Blöcke Wand dazwischen bringen am meisten je gegrabenem Block.
- Sand und Kies rutschen nach. Nicht darunter stehen.
- Notfallpaket: Wassereimer, Bruchstein zum Zustopfen, Essen, Schild.
- Glück III bringt im Schnitt 2,2 Diamanten statt 1. Glück und Behutsamkeit gehen nicht zusammen.

## Weg zum Drachen

Holz, Stein, Eisen (Eimer, Schild, Rüstung), Bett, Essen, Diamant, Nether (Lohenruten, Perlen), Enderaugen,
Festung, Kristalle, Drache.

- 1 Block im Nether sind 8 in der Oberwelt.
- Ein Teil Goldrüstung hält Piglins friedlich.
- Betten explodieren in Nether und End. Das ist Waffe und Gefahr zugleich.
- Im End zuerst die Kristalle, zwei davon stehen in Käfigen.
- Wither: 4 Seelensand und 3 Schädel. Unter halbem Leben prallen Pfeile ab.

## Verzaubern, Brauen, Handel

- 15 Bücherregale mit einem Block Luft zum Tisch ergeben Stufe 30.
- Reparatur gibt es nicht am Zaubertisch, sondern beim Bibliothekar, beim Angeln und in Truhen.
- Am Amboss erst Bücher zusammenlegen, dann aufs Werkzeug: Jede Runde verdoppelt den Aufpreis.
- 1 Lohenstaub reicht für 20 Brauvorgänge. Fast jeder Trank beginnt mit Netherwarze.
- Redstone verlängert, Leuchtstein verstärkt, Schwarzpulver macht einen Wurftrank.
- Einen Arbeitsblock neu setzen würfelt die Angebote neu, solange noch nicht gehandelt wurde.
- Zombie-Dorfbewohner mit Schwäche und goldenem Apfel heilen gibt dauerhaft Rabatt.

## Bauen

Messbar, deshalb später als Test nutzbar:

| Merkmal | Ziel |
|---|---|
| Baustoffe außen | 3 bis 6 |
| Verteilung | etwa 60 % Wand, 30 % Rahmen und Dach, 10 % Akzent |
| Längste glatte Wand | 5 Blöcke |
| Tiefe einer Wand | 3 Ebenen: Pfeiler vor, Fenster zurück |
| Dach | mindestens 1 Block Überstand, 0,5- bis 1,5-mal so hoch wie die Wand |
| Breite | ungerade, damit Tür und First mittig sitzen |
| Fensteranteil | 10 bis 30 %, nicht an Ecken |
| Innen | kein Feld mit Licht 0, Decke 3 bis 4 hoch |
| Verboten in Wand und Boden | Erde, Gras, Sand |

Reihenfolge: Umriss, Boden, Wände mit Aussparungen, Fenster, Tür, aufräumen, Dach, Licht, prüfen.

## Redstone

- 1 Tick sind 0,05 s. Ein Signal reicht 15 Blöcke, ein Verstärker macht es wieder voll.
- Verzögerung in Ticks: Verstärker 2 bis 8, Komparator, Fackel und Beobachter je 2, Spender 4.
- Eine Fackel brennt durch, wenn sie in 60 Ticks mehr als 8-mal schaltet.
- Kolben schieben höchstens 12 Blöcke. Obsidian, Truhen und Öfen bewegen sie nicht.
- Kolben und Spender reagieren auch auf Strom am Block **über** sich, aber erst beim nächsten Blockwechsel daneben.
- Dieselbe Schaltung kann sich gedreht anders verhalten.

**So testet man eine Schaltung im Labor:** Zeit mit `tick freeze` anhalten, Eingänge mit `setblock … redstone_block`
setzen, mit `tick step <n>` weiterschalten, Ausgänge mit `execute if block …[lit=true]` lesen. Alle Kombinationen
durchgehen, dann in allen vier Richtungen wiederholen.

**Reihenfolge zum Lernen:** Schalter und Lampe, Kolbentür, Takt und Impuls, Logik und Speicher, Trichter und
Sortierer, Farmen, Rechnen.

## Farmen

- Acker braucht Wasser höchstens 4 Blöcke entfernt und wird beim Springen zertrampelt.
- Setzlinge brauchen Licht 9 und Platz nach oben.
- Von jeder Tierart immer ein Paar übrig lassen.
- Monster erscheinen 24 bis 128 Blöcke vom Spieler entfernt, höchstens 70 gleichzeitig.
- Ein Trichter bewegt 1 Gegenstand je 8 Ticks (?).
