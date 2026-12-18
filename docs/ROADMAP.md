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
- [x] **Oberfläche, Schritt 1:** wie ein Chat, links die Agenten, je einer auf einem Server. Aufträge als Liste,
  die er abhakt, dazu Übersicht mit Karte und Inventar, Gedächtnis und Einstellungen. Es spielt immer nur einer
- [ ] **Oberfläche, Schritt 2:** mehrere Agenten gleichzeitig. Je Agent ein eigenes Minecraft mit eigenem Port, so
  viele, wie der Speicher hergibt (etwa 3 GB je Agent). Die Liste und `leitung.py` sind schon dafür gebaut
- [ ] **Reif für einen bewohnten Server:** erst [Gebautes schützen](#b19-gebautes-schützen), dann
  [Erinnern](#b18-erinnern)
- [ ] **3. Drachenkampf und Überleben:** M1 Bogen, E9 Kristalle, U8 Essen, dann U2 bis U13. Läuft nach und nach nebenher
- [ ] **6. Läufe bis zum Drachen**, daneben erste Blockmate-Aufgaben
- [ ] **7. Zweiter Bot**

## Als Nächstes zu vergeben

Wer eine davon übernimmt, geht nach [So entsteht eine Fähigkeit](../AGENTS.md#so-entsteht-eine-fähigkeit) vor.

### B19 Gebautes schützen

**Problem:** Der Bot gräbt sich durch fremde Wände und nimmt Stämme aus Häusern. Er spielt aber schon auf `mc.kai.gg`.

**Was es gibt:** AltoClef schont feste Bereiche, `areasToProtect` in `altoclef_settings.json`. Wegsuche und Abbau fragen
beide `Settings.isPositionExplicitlyProtected`. Nur trägt niemand Bereiche ein, und getestet ist es bei uns nicht.

**Vorschlag, in dieser Reihenfolge:**

1. `B19.1` (T1): reine Funktion in `gg/kai/body/decide/`, Vorbild `Trees.java`: Darf dieser Block weg? Nein in einem
   Schutzgebiet. Nein bei Blöcken, die nur Menschen setzen (Bretter, Glas, Türen, Betten, Truhen), und in deren Nähe.
   Ja bei dem, was der Bot selbst gesetzt hat.
2. `B19.2` (T2): Lage im Labor mit einem Haus zwischen Bot und Ziel. Vorher und nachher zählt der Server die Blöcke.
3. Danach ein Satz im Chat: „hier nichts abbauen“ legt ein Schutzgebiet um den Spieler an.

**Vorsicht:** Dörfer und Minen bestehen aus denselben Blöcken. Im Drachen-Run muss der Bot dort weiter an Holz und
Betten kommen.

### B18 Erinnern

**Problem:** Aufträge überstehen einen Neustart, sonst merkt er sich nichts. „geh nach Hause“ versteht er nicht.

**Vorschlag, in dieser Reihenfolge:**

1. `B18.1` (T1): neue Datei `brain/gedaechtnis.py`, gespeichert wie `auftragsbuch.py`. Je Server ein eigenes Gedächtnis
   mit Name, Ort, Dimension, von wem und wann. Derselbe Name ersetzt den alten Eintrag.
2. Sätze in `brain/verstehen.py`, ohne Modell: „merk dir das hier als Zuhause“, „geh nach Hause“, „was weißt du?“,
   „vergiss Zuhause“. Jeder Satz bekommt einen Test.
3. `B18.2` (T2): im Labor merken, Gehirn neu starten, „geh nach Hause“, der Server misst den Ort.
4. ~~In der Oberfläche anzeigen und löschen~~: steht im Reiter Gedächtnis. Offen sind Kisten und Wünsche.

**Vorsicht:** Orte und Spielernamen gehen nicht an ein Modell.

## Offen

- **Warten und herkommen** (B2) geht: „warte hier“ hält die Stelle auf 2 Blöcke genau, „komm her“ aus der
  Ferne fragt nach Koordinaten. Offen: Er sieht Spieler nur bis etwa 100 Blöcke weit. Weiter weg findet er niemanden,
  der keine Koordinaten sagt.
- **Fremde Truhen** (B20) gehen: Eine Truhe öffnet er nur, wenn er sie selbst gesetzt hat oder ein Chef „ja“ gesagt
  hat. Offen: Freigaben gelten je Ort, nicht je Server. Freigeben und zurücknehmen geht im Reiter Gedächtnis, zurücknehmen noch nicht im Chat.
- **Kein Backup der neuen Welt** auf `mc.kai.gg`. Bis B19 fertig ist, lässt sich ein Schaden dort nicht zurücknehmen.
- **Karte von oben:** Die Oberfläche zeigt die Spur, Spieler und gemerkte Orte als Wegpunkte (anklicken, hingehen, auf der Karte anlegen). Für Gelände bräuchte der Körper
  eine neue Abfrage, etwa `GET /karte` mit dem obersten Block je Feld, also eine Änderung in `body/` mit Labortest.
- **Spezialisierung ist nur ein Etikett.** Was ein Agent kann, hängt noch nicht davon ab.
- **Befehlspalette** (⌘K: Agent wechseln, stoppen) wie in der alten Oberfläche, wäre angenehm, ist nicht nötig.
- **Die Oberfläche zeigt nur ihren eigenen Bot.** Läuft er über `scripts/mitspielen.py` auf einem anderen Rechner,
  meldet der Dienst „Auf keinem Server“.
- **Minecraft-Konto des Bots abgelaufen:** Server mit Anmeldung gehen erst wieder nach `python3 scripts/ms_login.py`.
  Das kann nur ein Mensch.
- **Nachtlauf fällt aus, wenn der Bot um 01:30 spielt.** Er könnte dafür von allein kurz Pause machen.
- **Haus aus dem Chat** (B12) geht: „bau ein Haus für 2 Personen“ zeigt erst den Plan, gebaut wird nach „ja“. Es fehlen
  noch **Betten**: Der Körper setzt sie nicht, dafür bräuchte er sie wie Türen von Hand. Ohne Personenzahl fragt er
  nach, „bau mir ein Haus“ allein bleibt unklar.
- **Nicht neu geplant:** Scheitert eine Etappe, wird der Auftrag mit Grund beendet. Das Modell bekommt keine zweite
  Chance mit dem neuen Stand.
- **Wilde Aufträge, die noch am Körper scheitern:** Tiere zähmen (B7), ein bestimmtes Tier auf Zuruf angreifen. Dazu
  Rüstung anziehen und schlafen: AltoClef kann beides, die Schnittstelle lässt es noch nicht durch und meldet nicht,
  was er trägt.
- **Vom Ende zurück in die Oberwelt** geht nicht, der Körper hat dafür keinen Weg. Er meldet es nach 9 Minuten.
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
