# Roadmap

Stand 16.12.2026. Einzige Aufgabenliste. Was der Bot kann und was nicht, steht im [Skilltree](skilltree/vanilla.md).

## Ziel

**Blockmate: ein Mitspieler, den man auf seinen Server einlädt.** Er übernimmt, worauf man keine Lust hat.
Allein durchspielen zu können ist eine Fähigkeit, nicht der Zweck.

| Thema | Entschieden |
|---|---|
| Spielweise | wie ein echter Spieler, keine Cheats. Wikis und Anleitungen lesen ist erlaubt |
| Reihenfolge | erst Vanilla, dann Mods (etwa „baue einen Atomreaktor“ mit Recherche im Mod-Wiki) |
| Körper | AltoClef-Fork in [`body/`](../body/README.md), Minecraft 1.21.1 |
| Planung | Das LLM plant je Etappe neu. Innerhalb einer Etappe läuft alles ohne LLM |
| Fortschritt | Eine Fähigkeit zählt über Test **und** echten Lauf in frischer Welt |
| 100 % Vanilla | Drachen-Run in einem Durchgang ohne X-Ray, dazu 16 Meisterstücke |
| Welt | `mc.kai.gg` läuft auf 1.21.1, Welt vom 16.12.2026. Die alte ist gelöscht, ein Backup der neuen gibt es noch nicht |

Begründungen im [Entwurf](superpowers/specs/2026-12-15-skilltree-design.md).

## Schritte

- [x] **1. Skilltree und Recherche** ([Plan](superpowers/plans/2026-12-15-skilltree-und-recherche.md))
- [x] **2. Körper und Testlabor** ([Plan](superpowers/plans/2026-12-16-koerper-und-labor.md)). Essen unter Beschuss:
  16 von 16, ohne den Fix 0 von 6
- [x] **Aufräumen.** Altes System entfernt, [Erkenntnisse](ERKENNTNISSE.md) übernommen, echter Lauf mit einem Befehl
- [ ] **Hermes umstellen** mit dem [Auftrag](HERMES.md)
- [x] **4. Gehirn:** HTTP-Schnittstelle zum Körper, ein Auftragsbuch für Web und Chat, neue schlanke Web-Oberfläche
  ([Plan](superpowers/plans/2026-12-16-gehirn-und-mitspielen.md)). Einladen: [README](../README.md#mitspielen)
- [x] **5. `mc.kai.gg` auf 1.21.1**, neue Welt. Der Bot war am 16.12. drauf und hat Holz geholt
- [x] **Dauerbetrieb:** Oberfläche mit Anmeldung, „Beitreten“ und „Verlassen“ ([Anleitung](BETRIEB.md)). Läuft seit dem 16.12. auf dem
  Linux-Rechner, die alte Konsole ist abgeschaltet
- [ ] **3. Drachenkampf und Überleben:** M1 Bogen, E9 Kristalle, U8 Essen, dann U2 bis U13. Läuft nach und nach nebenher
- [ ] **6. Läufe bis zum Drachen**, daneben erste Blockmate-Aufgaben
- [ ] **7. Zweiter Bot**

## Offen

- **Gebautes ist nicht geschützt** (B19, B20): Der Bot gräbt sich durch fremde Wände und nimmt Stämme aus Häusern.
  Vor dem ersten Einsatz auf einem bewohnten Server nötig.
- **Nicht neu geplant:** Scheitert eine Etappe, wird der Auftrag mit Grund beendet. Das Modell bekommt keine zweite
  Chance mit dem neuen Stand.
- **„bringen“ ist nur halb bewiesen:** Das Gehirn sieht, dass die Sachen weg sind, nicht dass sie ankamen. Im Labor
  zählt der Server nach (B15.3, 8 von 8).
- **Suche ohne Ende:** In einer Wüste lief der Bot über 8 Minuten herum und fand nur 3 Stämme. Nach 15 Minuten ohne
  Zuwachs gibt er auf. Er könnte vorher Bescheid sagen.
- **Stillstand nach Tod im End** (Lauf 2 und 6): Mit 10 Leben oder weniger wich der Bot dauernd Pfeilen aus oder floh,
  auch wenn nichts da war. Behoben (U2.3). Für Lauf 2 ist das die wahrscheinliche Ursache, belegt ist sie für Lauf 6.
- **Drachenkampf** (Lauf 6): Der Bot wartet auf einem selbst gebauten Turm bis Höhe 105 auf den Drachen und stürzt ab,
  einmal tödlich. Keins der 10 Betten benutzt. Gehört zu E10 und U11.3. Die Kristalle zerstört er jetzt vorher (E9),
  Probe mit `python3 body/lab/ende.py`.
- **Bogen besorgen** (E9.1): Mit Bogen fielen im End alle 10 Kristalle in 2 bis 3 Minuten, ohne Bogen dauert es gut
  9 Minuten. Der Bot behält Bogen und Pfeile jetzt, besorgt sich aber noch keine.
- **Weg auf die Insel:** In einer von 13 Proben fiel der Bot beim Weg von der Startplattform zur Insel ins Leere.
- **Schläge durch Wände:** Beim Klettern trifft der Bot Kristalle durch Obsidian und Gitter. Ein Mensch kann das nicht.
- **Essen unter Beschuss, seltener Tod** (U1.2, „2 Schützen“): am 16.12. einmal gestorben, danach 30 von 30, mit dem
  Stand davor ebenfalls 30 von 30. Ursache unbekannt.
- **X-Ray:** Der Bot findet Erze durch Wände. Läufe sind markiert, abgeschaltet wird es nach dem ersten Drachen.
- **Wenig Daten:** Der Balken beruht auf einer Handvoll Läufen. Jeder Nachtlauf macht ihn verlässlicher.
