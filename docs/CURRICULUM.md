# Lehrplan: Spielt wie ein guter Spieler

> Stand 2026-12-06. Detailteil zu [VISION.md §2](VISION.md). Hier steht, **was** der
> Companion in jeder Stufe wissen und können soll, mit konkreten Zahlen, Regeln und
> Prüfungen. Das Dokument dient später auch als Wissensbasis für den Bot (Playbooks).
>
> **Gültigkeit:** Minecraft Java Edition 26.3. Die Inhalte sind aus den Guides in
> `guides/`, aus minecraft.wiki und aus Community-Guides destilliert (Quellen am Ende).
> Mit **(?)** markierte Werte sind unsicher oder versionsabhängig. Jede Regel muss vor
> der Umsetzung im Labor gegengeprüft werden; erst dann gilt sie als belegt.

## Überblick

| Stufe | Thema | Kernfrage | Horizont |
|---|---|---|---|
| **S1** | Gute Gewohnheiten | Was tut ein guter Spieler immer nebenbei? | H2 |
| **S2** | Effiziente Techniken | Wie kommt man schnell an Ressourcen? | H2 |
| **S5** | Navigation & Erkundung | Wie findet man Orte und den Rückweg? | H2 |
| **S8** | Kampf, Nether & Bosse | Wie überlebt und gewinnt man Kämpfe? | Grundlagen H2, Bosse H3 |
| **S3** | Guter Baustil | Wann sieht ein Gebäude gut aus? | H3 |
| **S6** | Ausrüstung, Verzaubern, Brauen | Wie wird man stark? | H3 |
| **S7** | Dorfbewohner & Handel | Wie nutzt man Dörfer? | H3 |
| **S4** | Redstone (R1–R8) | Wie baut man Schaltungen bis beliebig komplex? | R1–R5 H3, R6–R8 H4 |
| **S9** | Technische Farmen | Wie automatisiert man Ressourcen? | H4 |

Die Nummern bleiben stabil, die Tabelle ist nach Horizont sortiert.

Jede Stufe folgt demselben Aufbau: **Wissen** (Fakten), **Verhalten** (was der Bot
tut), **Prüfung** (wie wir es unabhängig per RCON belegen).

---

## S1 — Gute Gewohnheiten

### Wissen
- **Monster-Spawns (Overworld):** nur bei **Blocklicht 0** (seit 1.18), zusätzlich
  Himmelslicht ≤ 7. Ausnahmen: Spawner (Java: Blocklicht ≤ 11 (?)), Trial-Spawner,
  Slimes in Slime-Chunks, Wächter, Phantome, Patrouillen.
- **Nether:** Licht schützt dort kaum. Zombifizierte Piglins, Piglins und Lohen spawnen
  bis Licht ≤ 11, Skelette und Wither-Skelette bis ≤ 7, Ghasts und Magmawürfel bei
  jedem Licht.
- **Lichtquellen:** Fackel 14, Laterne/Kürbislaterne/Glowstone/Seelaterne 15,
  Seelenfackel 10. Licht nimmt pro Block Manhattan-Abstand um 1 ab.
- **Spawn-Proofing:** Auf Halbstufen (unten) und Glas spawnen keine Monster.

### Verhalten
| Bereich | Regel |
|---|---|
| **Licht im Gang** | In 1 Block breiten Gängen **alle 10–12 Blöcke** eine Fackel. Rechnerisch reichen 25–27 Blöcke, die Reserve deckt Abzweige und Sicht ab |
| **Rückweg** | Beim Hineingehen Fackeln immer **links** setzen, auf dem Rückweg sind sie rechts. An Abzweigen Schild oder Markierblock |
| **Nie senkrecht graben** | Stattdessen Treppe. In einem Test mit 100 Versuchen endete senkrechtes Graben in 8 % in Lava und in 27 % in einer Höhle |
| **Kies/Sand** | Den untersten Block abbauen. Fällt Material nach, ist darunter ein Hohlraum. Nicht im Fallbereich stehen |
| **Lava** | Vor dem Weitergraben mit Blöcken abdichten. Nie über Lava bauen ohne Geländer |
| **Notfall-Kit** | Wassereimer, Pflasterstein zum Zustopfen, Essen, Schild |
| **Expedition** | Werkzeug mit genug Haltbarkeit, mindestens 64 Fackeln, Bett (nicht im Nether/End benutzen: es explodiert) |
| **Lager** | Truhen nach Kategorie (Erze, Holz, Stein, Essen, Mob-Drops) beschriften. Eine Eingangskiste „Unsortiert" |
| **Inventar** | Bruchstein und Erde nicht horten, wenn Platz knapp wird |
| **Aufräumen** | Keine schwebenden Baumkronen, Bäume nachpflanzen, Creeper-Krater füllen, Felder nachsäen |
| **Rücksicht** | Fremde Truhen und Bauten nicht anfassen, Abstand zu fremden Basen, Absichten im Chat ankündigen, Schäden reparieren |

### Prüfung
- **Licht:** In allen vom Bot gegrabenen Gangzellen per Predicate `location_check` mit
  `light` prüfen, dass kein Block Licht 0 hat.
- **Löcher:** Krater- und Testlöcher in seinem Arbeitsbereich per Blockcheck.
- **Bäume:** Schwebende Blätter ohne Stamm im Umkreis gefällter Bäume.
- **Lager:** Truhen-Inhalt per `data get block … Items` gegen die Kategorie.

---

## S2 — Effiziente Techniken

### Beste Höhen für Erze
| Erz | Optimale Höhe |
|---|---|
| Kohle | Y 95 und Y 136 |
| Kupfer | Y 48 (große Klumpen in Tropfsteinhöhlen) |
| Eisen | Y 16, in Bergen Y 232 |
| Gold | Y −16; in Badlands mehr, auch an der Oberfläche |
| Lapis | Y 0 |
| Redstone | Y −58/−59 |
| **Diamant** | am häufigsten Y −58/−59, **zum Graben Y −54**: Zwischen Y −63 und −55 wird Höhlenluft zu Lava |
| Smaragd | etwa Y 232–236, nur in Bergen |
| Antiker Schutt (Nether) | Y 15–16 (Bereich 8–119), liegt nie offen an Luft, braucht Diamantspitzhacke |

Viele Erze werden neben Luft verworfen (50–100 %). In Höhlen sieht man deshalb weniger
Erz, als die Verteilung erwarten lässt.

### Stripmining / Branch-Mining
- Hauptgang 2 Blöcke hoch, Seitengänge rechtwinklig davon.
- **Wandstärke zwischen Seitengängen**, je nach Ziel:
  - **gründlich:** 2–3 Blöcke Wand. Fast jeder Block wird freigelegt, aber man gräbt viel.
  - **effizient (Standard):** etwa 5–6 Blöcke Wand. Das ergibt den besten Ertrag pro
    gegrabenem Block; kleine Diamant- oder Lapis-Klumpen werden dabei teils übersehen.
  - Ungerade Abstände bevorzugen.
- Gefundene Adern immer ganz abbauen. Angeschnittene Höhlen ausleuchten.
- **Höhlen erkunden** statt graben, wenn große Höhlen in der Nähe sind. Das ist schneller,
  aber gefährlicher.

### Werkzeug-Wahl
- **Glück (Fortune) III:** im Schnitt 2,2 Diamanten statt 1. Lohnt bei Diamant,
  Smaragd, Lapis, Redstone, Kohle, Quarz, Rohmetall, Glowstone, Melone.
- **Behutsamkeit (Silk Touch):** nötig für Endertruhe, Glas, Gras/Myzel, Eis aller
  Art, Bienennest mit Bienen, Sculk, Schildkröteneier.
- Beide schließen sich aus, darum braucht man zwei Spitzhacken. Taktik: Erzblöcke mit
  Behutsamkeit sammeln und später mit Glück abbauen.

### Fortschrittsroute
Holz → Stein → Eisen (Eimer, Schild, Rüstung) → Bett und Basis → Nahrungsfarm →
Diamanten → Zaubertisch → Nether (Festung: Lohenruten, Netherwarzen; Bastion:
Netherit-Vorlage) → Braustand → Netherit → Enderaugen → Festung → Enderdrache →
Elytra und Shulker → Wither.

### Basis-Farmen
- Baumfarm: Setzlinge brauchen Licht ≥ 9 und Platz nach oben. Knochenmehl beschleunigt.
- Reihenfolge: Weizen/Karotten/Kartoffeln → Zuckerrohr → Kühe/Schafe (immer ein Paar
  übrig lassen) → später technische Farmen (S9).

### Prüfung
- Erz pro Minute und Erz pro gegrabenem Block: Stripmining gegen freies Graben auf
  gleicher Höhe vergleichen (Inventar per NBT, Blockzählung).
- Baumfarm wächst nach: Setzlinge nach dem Fällen per Blockcheck.

---

## S3 — Guter Baustil

### Grundregeln
| Regel | Konkret |
|---|---|
| **Tiefe** | Mindestens 3 Ebenen pro Wand: Pfeiler 1 Block vor, Füllfläche 1 zurück, Fenster noch tiefer. Keine ebene Fläche breiter als 5 Blöcke |
| **Palette** | 3–5 Hauptmaterialien, grob 60 % Wand, 30 % Rahmen/Dach, 10 % Akzent. Verläufe aus 3–4 Tönen. Alterung mit rissigen/bemoosten Varianten |
| **Dach** | Mindestens 1 Block Überstand, sichtbar gestützt. Neigung 45° (Treppen), 22,5° (Stufen) oder 63° (doppelte Blöcke). Dachhöhe 1–2 Stockwerke. Ab ca. 15×15 Grundfläche mehrere Dachabschnitte |
| **Proportionen** | Ungerade Breiten (5, 7, 9, 11), damit Tür und First mittig sitzen. Ein Stockwerk 4–5 Blöcke. Nebenbaukörper ⅓–½ des Hauptkörpers |
| **Fenster** | Zurückgesetzt, gerahmt, mit Fensterbank und Läden. Nicht an Ecken |
| **Fundament** | Unten dunkler und schwerer (Stein). Keine Erde, kein Gras, kein Sand in Wand oder Boden |
| **Symmetrie** | Klassisch und japanisch symmetrisch; Mittelalter und Cottage bewusst asymmetrisch gewachsen |
| **Umgebung** | Passend zum Biom, Gelände anpassen statt planieren, Wege, Hecken, Bäume, ein Blickfang (Brunnen, Teich) |
| **Innenraum** | Decke 3–4 hoch, Flure 2–3 breit. Erst Möbel planen, dann Wände. Möbel aus Treppen, Stufen, Falltüren |
| **Licht** | Keine Fackeln an der Fassade. Laternen, Leuchtstein unter Teppich oder Stufen, Redstone-Lampen |
| **Detail** | Treppen, Stufen, Falltüren, Knöpfe gezielt. Zäune und Mauern sparsam (verbinden sich, wirken unruhig) |

### Stilrichtungen
| Stil | Palette | Formen |
|---|---|---|
| Mittelalterlich | Steinziegel, Bruchstein, Fichte/Schwarzeiche, Eichenstamm, helle Füllung | Steiles Spitzdach mit großem Überstand, Fachwerk, Steinsockel, Türme |
| Modern | Weißer/grauer Beton, Quarz, glatter Stein, Glas, schwarze Akzente | Flachdach, Kuben, große Glasflächen |
| Japanisch | Schwarzeiche/Fichte, entrindete Stämme, Bambus, Kirsche | Geschwungene Dächer (?), Steinlaternen, Garten mit Wasser |
| Fantasy | Helles Holz, Laub, Ranken, Amethyst bzw. Schwarzstein, Tiefenschiefer | Organisch geschwungen oder übersteigerte Türme |
| Rustikal/Cottage (?) | Eiche/Fichte, bemooster Bruchstein, Blumen | Niedrig, asymmetrisch, Schornstein, Garten |
| Steampunk | Kupfer in Oxidationsstufen, Eisen, Ketten, Ziegel | Sichtbare Mechanik, Rohre |

### Könnensstufen
- **Anfänger:** Kasten aus einem Material, flache Wände, kein oder flaches Dach, Fackeln außen.
- **Fortgeschritten:** 3–5 Materialien, Rahmen und Pfeiler, 2–3 Tiefenebenen,
  Treppendach mit Überstand, eingerückte Fenster, verstecktes Licht.
- **Profi:** Mehrere Baukörper und Dachabschnitte, Farbverläufe und Alterung, bewusste
  Asymmetrie, ins Gelände eingebettet, erzählerische Details.

### Prüfung: Stil-Metriken aus Blockdaten
Entscheidung: **zuerst nur diese Metriken**, Bildbewertung durch ein Vision-Modell
höchstens später als Ergänzung. B = gut belegt, A = eigene Ableitung.

| # | Metrik | Ziel | |
|---|---|---|---|
| 1 | Zahl der Außenmaterialien | 3–6 (1 schlecht, > 8 Rauschen) | B |
| 2 | Materialverteilung | dominant 50–70 %, Akzent ≤ 10 % | A |
| 3 | Längster ebener Wandabschnitt | ≤ 5 Blöcke | B |
| 4 | Tiefenebenen pro Wand | ≥ 3 | B |
| 5 | Anteil Detailblöcke an der Hülle | 15–35 % (> 50 % überladen) | A |
| 6 | Dachüberstand | ≥ 1 Block an allen Traufseiten | B |
| 7 | Dachhöhe zu Wandhöhe | 0,5–1,5 | B/A |
| 8 | Dachabschnitte bei Grundfläche > 15×15 | ≥ 2 | B |
| 9 | Ungerade Fassadenbreite, Tür/First mittig | ja | B |
| 10 | Sichtbare Fackeln außen / Innenzellen mit Licht 0 | 0 / 0 | B/A |
| 11 | Erde, Gras, Sand in Wand und Boden | 0 | B |
| 12 | Fensteranteil der Fassade, Eckfenster | 10–30 %, keine | A/B |
| 13 | Unterste Wandreihe dunkler als die Wand | ja | A |

Typische Anfängerfehler, die der Bot vermeiden soll: flache Einmaterial-Kästen, Dach
ohne Überstand oder ein einziges Satteldach auf großem Bau, Fackeln an der Fassade,
Material geht mitten im Bau aus, Prunkblöcke als Hauptmaterial, zu viele Zäune,
gerade Breiten, Überhänge ohne Stütze, kopflastiger Aufbau.

---

## S4 — Redstone (R1–R8)

### Grundfakten (Java)
- 1 Game-Tick (gt) = 0,05 s. „Redstone-Tick" = 2 gt (Community-Begriff).
- **Signal** 0–15, Staub verliert 1 pro Block (Reichweite 15), keine Verzögerung.
  Ein Verstärker hebt wieder auf 15.
- **Verzögerungen:** Verstärker 2/4/6/8 gt, Komparator 2, Fackel 2, Beobachter 2
  (gibt 2-gt-Impuls), Spender/Werfer/Crafter 4, Kolben 0–1 gt Start + 2 gt Bewegung,
  Trichter 1 Item je 8 gt (?), Kupferbirne ohne Verzögerung.
- **Stark vs. schwach geladen:** Ein stark geladener Block versorgt auch Staub daneben,
  ein schwach geladener (nur von Staub) nur Mechanismen, Verstärker, Komparatoren.
- **Fackel-Burnout:** mehr als 8 Ausschaltungen in 60 gt → brennt aus.
- **Quasi-Konnektivität (nur Java):** Kolben, Spender, Werfer reagieren auf Ladung am
  Block über sich, schalten aber erst bei einem Block-Update (Grundlage des BUD).
  Crafter haben das nicht.
- **Kolben:** schiebt bis 12 Blöcke. Unbeweglich u. a. Obsidian, Grundgestein,
  Endertruhe, Zaubertisch, Spawner, ausgefahrene Kolben, Crafter; in Java auch die
  meisten Blöcke mit Block-Entity wie Truhe, Ofen, Trichter (?). Schleim und Honig
  ziehen Nachbarn mit, kleben aber nicht aneinander.
- **Update-Reihenfolge:** Dieselbe Schaltung kann sich gedreht anders verhalten.
  Deshalb in allen 4 Richtungen testen.
- **Neuere Bausteine:** Crafter und Kupferbirne (1.21), Regal (1.21.9), Testblöcke und
  `/test` (1.21.5). Die „Redstone Experiments" (feste Staub-Reihenfolge) sind weiter
  experimentell, nicht Vanilla. 26.1–26.3 brachten laut gelesenen Teilen keine
  grundlegende Logikänderung (?).

### Stufen
| Stufe | Inhalt | Beispiele |
|---|---|---|
| **R1 Grundlagen** | Hebel, Knopf, Druckplatte, Staub, Lampe, Fackel als Inverter, Verstärker | Lichtschalter, Tür mit Druckplatte |
| **R2 Mechanik** | Kolben, Klebekolben, Schubgrenze, Quasi-Konnektivität | 2×2-Kolbentür, versteckte Treppe, Aufzug |
| **R3 Impuls & Takt** | Monoflop, Impuls verlängern/verkürzen, Flankendetektor, Takte | Blinklicht, Zeitschaltung |
| **R4 Logik & Speicher** | NOT, OR, AND, XOR, RS-Latch, T-Flipflop, D-Latch | Kombinationsschloss, Umschalt-Taster |
| **R5 Item-Transport** | Trichterketten, Werfer-Aufzug, Sortierer, Auto-Ofen, Crafter, Füllstand | Sortiertes Lager |
| **R6 Farm-Mechanik** | Beobachter an Pflanzen, Wasserströme, Chunk-Laden | Zuckerrohr-, Kürbis-, Kelpfarm (Grundlage für S9) |
| **R7 Rechnen & Anzeigen** | Binärzähler, Addierer, Dekoder, 7-Segment, ROM, Sequenzer | Zähler mit Anzeige |
| **R8 Große Anlagen** | Flugmaschinen, Tunnelbohrer, bündige 3×3-Tür, CPU | Beliebig komplexe Logik |

### So baut der Bot eine Schaltung
1. **Verstehen:** Wunsch → Spezifikation mit Eingängen, Ausgängen und Logik.
2. **Entwerfen:** Aus geprüften Bausteinen zusammensetzen (wie ein Compiler).
3. **Platzieren:** Layout mit Abstand gegen Übersprechen, möglichst in einem Chunk.
4. **Bauen:** Block für Block. Nach jedem Kolben, Beobachter, Verstärker, Trichter die
   Ausrichtung (`facing`) prüfen, sie hängt von der Blickrichtung ab.
5. **Testen:** siehe unten.
6. **Merken:** Bestandene Schaltung wird neuer Baustein in der Bibliothek.

### Bausteinbibliothek (Start-Set)
| Baustein | Ein → Aus | Größe ca. |
|---|---|---|
| Fackel-Inverter (NOT) | A → ¬A | 1×3 |
| OR | A,B → A∨B | 3×2 |
| AND | A,B → A∧B | 3×3×2 |
| XOR | A,B → A⊕B | 3×3 |
| Diode (Verstärker) | A → A, eine Richtung | 1 |
| Verzögerungsleitung | A → A nach n gt | 1×n |
| Vertikale Leitung (Fackel-/Beobachterturm, Staub-Treppe) | rauf/runter | 1×1×n |
| Flankendetektor (Beobachter) | Flanke → 2-gt-Impuls | 1×2 |
| Impulsverlängerer | kurz → lang | 2×4 |
| Impulsverkürzer | lang → kurz | 2×3 |
| Verstärker-Takt | → Takt | 2×4 |
| Komparator-Takt | → Takt | 2×2 |
| Beobachter-Takt | → 2-gt-Takt | 1×2 |
| Trichter-Takt (einstellbar) | an/aus → Takt | 3×3 |
| RS-NOR-Latch | S,R → Q,¬Q | 3×3 |
| T-Flipflop (Kupferbirne + Komparator) | Impuls → Umschalten | 1×3 |
| D-Latch (Verstärker-Sperre) | D,Takt → Q | 2×2 |
| BUD (Kolben, Quasi-Konnektivität) | Update → Impuls | 2×3 |
| Item-Filter | Items → sortiert | 1×4×3 |
| Füllstandsmesser | Inhalt → 0–15 | 1×2 |
| Item-Aufzug (Werferkette) | Item → oben | 1×1×n |
| Kolbentür 2×2 | A → auf/zu | 4×3×3 |
| Binärzähler | Takt → n Bit | n×3 |
| Flugmaschine | Start → fährt | 2×5×2 |

### Prüfung: automatischer Schaltungstest
1. Testfläche isolieren, `forceload add`, Zeit mit `tick freeze` anhalten und mit
   `tick step <n>` schrittweise vorgehen.
2. **Eingänge:** `setblock x y z redstone_block` (an) bzw. `air` (aus).
   `setblock … strict` setzt ohne Updates, zum Herstellen der Ausgangslage.
3. **Ausgänge** per `execute if block x y z …`, z. B. `redstone_lamp[lit=true]`,
   `piston[extended=true]`, `repeater[powered=true]`, `copper_bulb[lit=true]`,
   `hopper[enabled=false]`. Komparator genau: `data get block x y z OutputSignal`.
   Behälter: `data get block x y z Items` oder `execute if items block …`.
4. Für jede Eingangskombination die Sollwerte vergleichen (Wahrheitstabelle), dann in
   allen 4 Richtungen wiederholen.
5. Regressionstests später mit Testblöcken und `/test`.

**Typische Fehler:** Übersprechen von Staub, zu kurze Impulse (Komparator/Fackel
verpassen 2-gt-Impulse, Klebekolben spuckt aus), Burnout, Beobachter löst durch
Kolben selbst aus, Chunk-Grenzen frieren Teile ein.

---

## S5 — Navigation & Erkundung

| Fähigkeit | Inhalt |
|---|---|
| **Koordinaten & Wegpunkte** | Basis, Portale, Fundorte als Wegpunkte speichern und wiederfinden |
| **Nether-Wege** | 1 Block im Nether = 8 in der Overworld. Portale passend verknüpfen, Nether-Highway bauen |
| **Strukturen finden** | Festung per Enderaugen-Triangulation (Augen zerbrechen in ~20 % der Würfe (?)). Trial Chambers liegen bei ca. Y −40 bis −20. Kartografen-Karten kaufen |
| **Rückweg** | Fackel-Regel aus S1, Markierungen, nie ohne Rückweg tief in Höhlen |

**Prüfung:** Bot findet eine vorgegebene Struktur und kehrt zur Basis zurück
(Position per RCON); Portalverknüpfung stimmt (Ziel-Koordinaten ≈ ÷8).

---

## S6 — Ausrüstung, Verzaubern, Brauen

### Verzaubern
- 15 Bücherregale mit 1 Block Luft zum Tisch → Stufe 30.
- **Reparatur (Mending)** gibt es nicht am Zaubertisch: über einen Bibliothekar
  (Lesepult abbauen und neu setzen würfelt das Angebot neu, solange noch nicht
  gehandelt wurde), Angeln oder Truhen.
- **Kern-Sets:** Spitzhacke Effizienz V, Haltbarkeit III, Reparatur + Glück III oder
  Behutsamkeit. Rüstung Schutz IV, Haltbarkeit III, Reparatur; Stiefel + Federfall IV.
  Schwert Schärfe V, Plünderung III.
- **Amboss:** Jede Kombination verdoppelt die Strafkosten. Erst Bücher kombinieren,
  dann aufs Werkzeug.
- **Netherit:** 4 Schrott + 4 Gold = 1 Barren, also 4 Antike Schutt je Teil. Vorlage
  kopieren mit 7 Diamanten + 1 Netherrack.

### Brauen
- 1 Lohenstaub = 20 Brauvorgänge. Netherwarze → seltsamer Trank (Basis).
- Redstone verlängert, Glowstone verstärkt, fermentiertes Spinnenauge kehrt um,
  Schwarzpulver → Wurftrank, Drachenatem → Verweiltrank.
- Feuerresistenz aus Magmacreme, vor Nether-Lava-Arbeiten.

**Prüfung:** Verzauberungen und Tränke im Inventar per NBT; Amboss-Kosten im Rahmen.

---

## S7 — Dorfbewohner & Handel

- Berufsblöcke vergeben, Angebote über Lesepult/Berufsblock neu würfeln.
- Zombie-Dorfbewohner heilen (Schwäche + goldener Apfel) gibt dauerhaft Rabatt.
- Handelshalle bauen, Dorfbewohner züchten, gute Angebote durch Handel fixieren.
- (?) Mojangs experimentelles „Villager Trade Rebalance" könnte Angebote ändern.

**Prüfung:** Dorfbewohner mit gewünschtem Beruf und Angebot per NBT (`Offers`),
erfolgreicher Handel im Inventar.

---

## S8 — Kampf, Nether & Bosse

| Bereich | Inhalt |
|---|---|
| **Grundkampf** | Schild-Timing, kritische Treffer, Rückzug an Engstellen, Abstand zu Creepern, Endermen nicht ansehen |
| **Nether** | Ein Teil Goldrüstung gegen Piglins, Piglin-Tauschhandel mit Gold, Fernkampf gegen Ghasts und Lohen, Lava-Disziplin, Feuerresistenz |
| **Trial Chambers** | Trial-Spawner, Schlüssel, Belohnungen |
| **Enderdrache** | Erst Endkristalle zerstören (zwei im Eisenkäfig), Bett-Explosionen machen viel Schaden |
| **Wither** | 4 Seelensand + 3 Wither-Skelett-Schädel (Drop ca. 2,5 %, +1 % je Plünderungsstufe (?)). Unterirdisch mit Bann (Smite) V. Unter halber Gesundheit immun gegen Pfeile |

**Prüfung:** Ziel-Entity tot (Entity-Query leer), Bot lebt, Drops im Inventar;
Boss-Kämpfe zuerst in einer Testwelt.

---

## S9 — Technische Farmen

Baut auf Redstone R6 auf.

| Farm | Kern |
|---|---|
| Automatische Pflanzenfarmen | Beobachter + Kolben ernten Zuckerrohr, Bambus, Kürbis, Melone |
| Eisenfarm | Dorfbewohner + Bedrohung → Eisengolems |
| Mob-/XP-Farm | Spawn-Radius 24–128 Blöcke um den Spieler, Monster-Obergrenze 70, Wasserströme sammeln |
| Lohen-XP-Farm | Am Spawner in einer Netherfestung |

**Prüfung:** Ertrag pro Stunde (Truhen-Inhalt vorher/nachher per NBT), Farm läuft ohne
Eingriff weiter.

---

## Quellen

**Lokal:** `guides/building/` (lighting, shelter, block), `guides/mobs/`,
`guides/nether/`, `guides/redstone/`, `guides/progression/enchanting.md`,
`guides/survival/tutorials-beginner-s-guide.md`.

**minecraft.wiki:** Ore, Mob spawning, Light, Diamond Ore, Ancient Debris, Silk Touch,
Zombified Piglin, Tutorials/Mining, Tutorials/Branch mining,
Tutorial:Roof construction guidelines, Tutorial:Adding beauty to constructions,
Tutorial:Color palette, Tutorial:Construction, Mechanics/Redstone, Redstone circuits,
Redstone Torch, Redstone Comparator, Piston, Update order, Redstone Experiments,
Copper Bulb, Crafter, Shelf, Test Block, Commands/tick, Commands/setblock,
Java Edition 26.1/26.2/26.3. Inhalte des Wikis stehen unter CC BY-NC-SA; hier in
eigenen Worten zusammengefasst.

**Community:** planetminecraft.com (Bau-Blogs: Tiefe und Detail, Architektur-Grundlagen),
mc-mod.net (Anfängerfehler), craftdex.net (Architektur), minecraft.how (Baustile),
forum.openredstone.org (Lehrplan Logik bis CPU), craftmc.net (Redstone-Lernpfad),
learn.microsoft.com (Minecraft Education Redstone), switchbladegaming.com,
sportskeeda.com, minecraftbible.com (Etikette, Verzauberungen). Zahlen aus nur einer
Community-Quelle sind als Ableitung (A) bzw. (?) markiert.
