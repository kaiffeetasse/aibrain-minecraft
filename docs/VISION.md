# Vision und Langfristziele

> Stand 2026-12-06, Entscheidungen mit dem Projektinhaber abgestimmt. Dieses Dokument
> beschreibt, **wohin** das Projekt will (Horizont 1–3 Jahre). Was **als Nächstes**
> konkret ansteht, steht in [TODO.md](TODO.md); der technische Stand in
> [HANDOVER.md](HANDOVER.md).

## Leitbild

**Ein KI-Minecraft-Companion für private Server, mit dem man zusammen spielt.**
Du gibst ihm Aufgaben wie einem Mitspieler („hol mir 64 Eisen", „bau die Farm neben dem
Haus fertig", „pass auf mich auf, ich geh in die Höhle"). Er erledigt sie nachweisbar
und meldet sich zurück. Gesteuert wird er im Spiel-Chat oder über das Webinterface.

Der Companion ist ein **ganz normaler Mitspieler**. Er hat einen normalen
Minecraft-Namen, keine Bot-Kennzeichnung und verhält sich wie ein Spieler.

Später bieten wir zusätzlich **Minecraft-Server zum Mieten** an, auf denen der
Companion mit einem Klick bereitsteht.

## Getroffene Entscheidungen

| Thema | Entscheidung |
|---|---|
| Zielgruppe zuerst | **Solo-Spieler und Freundesgruppen** auf privaten Servern |
| Steuerung | Spiel-Chat, danach **Webinterface live** (Status, Queue, Verlauf, Karte) |
| Architektur | **Ein Gehirn (Java-Agent im Server-Mod), zwei Körper:** lokaler `ServerPlayer` und Connector-Client (TODO P0-3) |
| Kennzeichnung | **Keine.** Normaler Spielername, normales Spielverhalten |
| Hosting | **Später** (ab Horizont H3). Erst Companion fertig machen |
| KI-Kosten | **Abo inklusive** (Pauschale mit Fair-Use-Grenze) |
| Companion-Roadmap | Modi + Gedächtnis → Persönlichkeit → Bauen nach Vorlage → Bot-Teams |
| Spielverständnis | Spielt wie ein guter Spieler: 9 Stufen S1–S9 von Gewohnheiten über Baustil bis Redstone und technische Farmen (§2, Details in [CURRICULUM.md](CURRICULUM.md)) |
| Stil-Bewertung | Erst 13 Metriken aus Blockdaten; Vision-Modell als Kritiker frühestens später, nie zur Steuerung |
| Extras | **Öffentliche Bestenliste** aus den Laborläufen |
| Technik | **Modell-Routing**; **Mod-Kompatibilität adaptiv** (live recherchieren, Mod-Code lesen) |
| Produktname | **Blockmate** (Arbeitstitel, Domain/Marke noch prüfen) |

---

## 1. Companion

### Kernfähigkeiten (Ziel: „kann alles, was ein Spieler kann")
- Überleben, Sammeln, Craften, Bauen, Kämpfen, Farmen, Handeln, Nether/End.
- **Langläufer-Aufgaben:** „Bau eine Eisenfarm" zerlegt er selbst in Teilziele, mit
  Zwischenstand und Wiederaufnahme nach Neustart.
- **Spielt wie ein Mensch:** natürliche Bewegungen, Pausen, Chat im lockeren Ton.
  Keine Teleports und keine Cheats im normalen Spiel.

### Roadmap in Stufen (alle kommen, in dieser Reihenfolge)

| Stufe | Inhalt | Fertig, wenn … |
|---|---|---|
| **C1 — Modi + Gedächtnis** | Folgen, Beschützen, eigenständig arbeiten, Basis hüten. Er merkt sich Spieler, Basis, Kisteninhalte, Wegpunkte und Absprachen („Diamanten in die linke Truhe") | Ein Mensch spielt 1 h mit ihm, der Bot hält Absprachen über einen Serverneustart hinweg ein |
| **C2 — Persönlichkeit** | Name, Skin und Tonfall wählbar (hilfsbereit, frech, still). Proaktiv, aber nicht nervig: warnt vor dem Creeper, schlägt Aufgaben vor | Drei Persönlichkeiten unterscheiden sich im Chat erkennbar, ohne die Aufgaben zu verschlechtern |
| **C3 — Bauen nach Vorlage** | Schematic/Litematica importieren, Material berechnen, sammeln, bauen. Später Entwürfe aus einer Beschreibung | Eine importierte Vorlage steht blockgenau (per Weltvergleich geprüft) |
| **C4 — Bot-Teams** | Mehrere Companions mit Rollen (Miner, Farmer, Baumeister, Wache), Materialübergabe, gemeinsame Skill-Bibliothek | Zwei Bots erledigen eine geteilte Aufgabe schneller als einer |
| **C5 — Politur (zuletzt)** | Flüssige Bewegung statt Zucken, Blickführung, gesendete Abbau- und Platzier-Animationen, sichtbarer Werkzeugwechsel, ruhiges Warten. Details und Abnahmekriterien: **[POLISH-BACKLOG.md](POLISH-BACKLOG.md)** (POL-1 … POL-8) | Ein Zuschauer-Client sieht einen Spieler, keine Figur, die Blöcke aus der Ferne verschwinden lässt (20-Hz-Messung + Paket-Mitschnitt) |

---

## 2. Spielt wie ein guter Spieler

Ein Bot, der nur Befehle abarbeitet, bleibt ein Werkzeug. Ein **guter Mitspieler**
kennt die Kniffe erfahrener Spieler und wendet sie von selbst an:
- Er gräbt effizient, statt wild Löcher zu buddeln.
- Er baut schön, statt Erdhütten hinzustellen.
- Er stellt Fackeln, schließt Löcher und räumt hinter sich auf, ohne dass man es sagen muss.

Dieser Abschnitt beschreibt, was „Spielverständnis" konkret heißt und in welchen
Stufen der Companion es lernt.

### Drei Arten von Können

| Art | Was es ist | Beispiel | Wie der Bot es bekommt |
|---|---|---|---|
| **Gewohnheiten** | Kleine Dinge, die ein guter Spieler *immer* tut, ohne nachzudenken | Fackel setzen, wenn es dunkel wird; Loch hinter sich schließen | Feste Regeln im Code, die bei jeder Aktion mitlaufen. Sie brauchen kein LLM, sind billig und zuverlässig |
| **Techniken** | Bewährte Vorgehensweisen für typische Aufgaben | Stripmining, Baumfarm, Lagerraum mit Sortierung | Fertige Muster als Werkzeuge (`stripmine(y, länge, abstand)`), die das LLM nur noch parametriert |
| **Urteilsvermögen** | Abwägen und Gestalten | „Sieht das gut aus?", „Lohnt sich hier eine Farm?", Redstone-Schaltung entwerfen | LLM mit Spielerwissen (Playbooks), Regeln zum Prüfen und Rückmeldung aus Tests |

### Roadmap Spielverständnis (Stufen S1–S9)

Die Details mit Zahlen, Regeln, Prüfbefehlen und Quellen stehen im
**[Lehrplan (CURRICULUM.md)](CURRICULUM.md)**. Hier nur die Übersicht, sortiert nach
Horizont:

| Stufe | Was er kann | Beispiele | Fertig, wenn … | Horizont |
|---|---|---|---|---|
| **S1 — Gute Gewohnheiten** | Licht, Sicherheit, Ordnung, Rücksicht | Fackel alle 10–12 Blöcke im Gang, Fackeln links als Rückweg, nie senkrecht graben, Kisten beschriften, Bäume nachpflanzen | Nach 1 h Arbeit: kein Gangblock mit Licht 0, kein offenes Loch, kein schwebender Baumrest (RCON) | H2 |
| **S2 — Effiziente Techniken** | Rohstoffe schnell und gezielt | Diamanten auf Y −54, Branch-Mining mit 5–6 Blöcken Wand, Glück vs. Behutsamkeit, Fortschrittsroute | Messbar mehr Erz pro Minute und pro gegrabenem Block als freies Graben | H2 |
| **S5 — Navigation & Erkundung** | Orte finden, Rückweg kennen | Wegpunkte, Nether-Wege (1:8), Festung per Enderauge, Trial Chambers | Findet eine Struktur und kehrt zur Basis zurück | H2 |
| **S8 — Kampf, Nether & Bosse** | Überleben und gewinnen | Schild, Engstellen, Goldrüstung gegen Piglins, Fernkampf gegen Ghasts; später Enderdrache und Wither | Grundkampf: Ziel tot, Bot lebt. Bosse: in einer Testwelt besiegt | Grundlagen H2, Bosse H3 |
| **S3 — Guter Baustil** | Gebäude, die gut aussehen | 3 Tiefenebenen, Palette aus 3–5 Blöcken, Treppendach mit Überstand, ungerade Breiten, Stilrichtungen | Besteht die 13 Stil-Metriken aus Blockdaten | H3, mit C3 |
| **S6 — Ausrüstung, Verzaubern, Brauen** | Stark werden | Kern-Verzauberungen, Mending über Bibliothekar, Amboss-Reihenfolge, Feuerresistenz vor Lava-Arbeit | Ziel-Ausrüstung und Tränke per NBT belegt | H3 |
| **S7 — Dorfbewohner & Handel** | Dörfer nutzen | Berufe vergeben, Angebote neu würfeln, Zombie-Dorfbewohner heilen, Handelshalle | Gewünschtes Angebot per NBT, Handel im Inventar | H3 |
| **S4 — Redstone R1–R8** | Schaltungen bis beliebig komplex | R1 Lampe/Hebel … R4 Logik & Speicher … R8 Flugmaschinen, CPU | Jede Schaltung besteht den automatischen Wahrheitstabellen-Test in allen 4 Richtungen | R1–R5 H3, R6–R8 H4 |
| **S9 — Technische Farmen** | Ressourcen automatisieren | Pflanzen-Automatik, Eisenfarm, Mob-/XP-Farm | Ertrag pro Stunde ohne Eingriff (NBT vorher/nachher) | H4 |

**Redstone baut er wie Elektronik:** verstehen → aus geprüften Bausteinen entwerfen →
platzieren → bauen → automatisch testen → als neuen Baustein speichern. Komplexität
entsteht durch Zusammensetzen, nicht freihändig.

**Baustil wird gemessen, nicht geraten:** Der Bot prüft seine Bauten mit Metriken aus
Blockdaten (z. B. längste flache Wand ≤ 5 Blöcke, 3–6 Materialien, Dachüberstand ≥ 1).
Ein Vision-Modell als Stil-Kritiker ist erst später eine Option, falls die Metriken
nicht reichen.

---

## 3. Steuerung

| Kanal | Ziel | Status |
|---|---|---|
| **Spiel-Chat** | Natürlich ansprechen, wie einen Mitspieler: „Max, hol Holz". Rückfragen im Chat | als Nächstes |
| **Webinterface live** | Status (Position, Leben, Inventar, aktuelle Aufgabe), Aufgaben-Queue, Verlauf, Karte | als Nächstes (Basis: `web/`) |
| Mobile / PWA + Push | Aufgaben unterwegs, Push bei „fertig" / „brauche Hilfe" | später, baut auf Web auf |
| Discord-Bot | Aufgaben und Tagesbericht aus dem Discord | Parkplatz |
| Sprache | Voice-Chat-Mod oder Discord-Voice | Parkplatz |

Ein **Rechtesystem** legt fest, wer dem Companion was befehlen darf (Owner, Freunde,
alle). Außerdem zerstört er nichts, was einem anderen Spieler gehört.

---

## 4. Hosting / Server-Vermietung (ab H3)

> Produktleiter, Preise und Unit Economics: **[MONETIZATION.md](MONETIZATION.md)** (Stand 2026-12-08,
> Vorschlag des PO; rechtliche Prüfung steht aus).

Bewusst später. Die Ideen werden hier gesammelt, damit sie nicht verloren gehen:

- **One-Click-Server** (Vanilla, Fabric, Modpack) mit vorinstalliertem Companion.
- **Verwaltung im Web:** Start/Stop, Backups/Rollback, Whitelist, Modrinth-Import,
  Konsole, Logs.
- **Technik-Optionen**, Entscheidung offen: VPS + Docker pro Server mit Auto-Sleep
  und Wake-on-join, ein fertiges Panel (Pterodactyl/Pelican) oder ein Reseller/Partner.
- **Bedrock-Spieler** über Geyser.

### Preismodell
- **Abo inklusive KI** mit Fair-Use-Grenze. Server-Preis nach RAM und Slots, der
  Companion ist enthalten.
- Damit das Abo trägt, sind **Modell-Routing** und eine **Kostenmessung pro Aufgabe**
  Pflicht (siehe §5 und TODO P2 „Kosten").

---

## 5. Technik

- **Modell-Routing:** Ein kleines, günstiges Modell übernimmt Routine (laufen, sammeln,
  Chat), ein großes die schwierige Planung und Fehleranalyse. Dazu Kosten pro Aufgabe
  messen und im Dashboard zeigen.
- **Mod-Kompatibilität adaptiv:** Es gibt keine vorgepflegte Liste je Mod. Der Agent
  erkennt installierte Mods (`list_mods`) und lernt sie bei Bedarf:
  - Live-Recherche in Modrinth, CurseForge, Mod-Wikis und GitHub-README.
  - **Mod-Code lesen** (Jar/Quellcode: Registries, Rezepte-JSON, Block-Entities, GUIs).
  - Das Gelernte wird als Skill/Guide mit Quelle gespeichert und wiederverwendet
    (siehe TODO P1-6).
- **Selbstverbesserung:** Curriculum, Trace→Skill und Reflexion (TODO P2).

---

## 6. Öffentliche Bestenliste

Die Laborläufe (`state/runs.jsonl`, `docs/PROGRESS.md`) werden als öffentliche
Bestenliste veröffentlicht:
- Sie zeigt, welches LLM welche Aufgabe schafft, wie schnell und zu welchen Kosten.
- Jeder Eintrag ist unabhängig geprüft (RCON/NBT), wie bisher im Labor.
- Die Seite dient auch dem Marketing und läuft auf der Website/Web-Konsole.

Fertig ist sie, wenn eine öffentliche Seite mindestens drei Modelle auf denselben
Szenarien vergleicht und täglich aktualisiert wird.

---

## 7. Horizonte

| Horizont | Ziel | Messbar, wenn … |
|---|---|---|
| **H1 — Fundament** (jetzt) | Ein Bot, eigene Server, Aufgaben per Befehl, ehrlich verifiziert | P0/P1 aus TODO.md erledigt, Survival-Lauf PASS |
| **H2 — Companion** | Stufen C1–C2 und S1, S2, S5, S8-Grundlagen, Chat-Steuerung, Web live, Modell-Routing, Bestenliste | Ein Mensch spielt 1 h mit dem Bot ohne Konsole |
| **H3 — Plattform** | Stufen C3–C4, S3, S6, S7, S8-Bosse und Redstone R1–R5, Server mieten, Companion per Klick, Abo | Erster zahlender Server mit aktivem Companion |
| **H4 — Ökosystem** | Redstone R6–R8, technische Farmen S9, Mobile, Mod-Kompatibilität breit, Skill-Austausch | Mehrere Bots pro Server, Mods werden ohne Handarbeit verstanden |

---

## 8. Produktname

**Gewählt: Blockmate** (Arbeitstitel). Technisch heißt das Projekt weiter **AIBrain**.
Vor der festen Entscheidung werden Domain und Markenregister geprüft. Die anderen Vorschläge bleiben als Ersatz stehen:

| Name | Idee |
|---|---|
| **Blockmate** | „Block" + „Mate": dein Kumpel aus Blöcken |
| **Sidekick** | der treue Begleiter, kurz und international |
| **Kumpel** | deutsch, warm, unverwechselbar im englischen Markt |
| **Wingman** | hält dir den Rücken frei, passt zum Beschützer-Modus |
| **Crewmate** | betont Teams (C4), klingt nach gemeinsamem Spielen |
| **Hearthbuddy** | „Hearth" = Zuhause/Basis, „Buddy" = Freund |

Wichtig für die Wahl:
- Mojangs Marken-Richtlinien verbieten „Minecraft" und verwechselbare Namen im
  Produktnamen. „Mine…" und „…craft" sollte man deshalb vermeiden.
- Domain und Markenregister müssen vor der Entscheidung geprüft werden.

---

## 9. Ideen-Parkplatz

Diese Ideen sind nicht priorisiert, sie werden aber aufbewahrt:
- **Streaming-Modus:** Twitch/YouTube-Chat stimmt über Aufgaben ab, ein Overlay zeigt
  den Plan des Bots.
- **Tutor/Bildung:** Redstone und Farmen erklären, Workshops, Barrierefreiheit.
- **Admin-Assistent / NPCs:** Spielerfragen beantworten, moderieren, NPCs mit
  Gedächtnis, Event-Spielleiter.
- **Familien-/Kinder-Modus** mit Chatfilter.
- **Lokales LLM** (Ollama o. ä.).
- **Paper/Spigot-Plugin** zusätzlich zum Fabric-Mod.
- **Discord-Bot, Sprachsteuerung.**
- **Zeitraffer/Replay** von Bauprojekten.
- **Skill-Marktplatz** für geteilte Skills und Bauvorlagen.

---

## 10. Offene Fragen

1. **Produktname** (§8): Blockmate auf Domain und Marke prüfen.
2. **Hosting-Technik** (§4): eigene VPS mit Docker, fertiges Panel oder Partner.
3. **Abo-Kalkulation:** Wie viele Token kostet eine Spielstunde mit dem Companion?
   Das wird erst nach Modell-Routing und Kostenmessung belastbar.
4. **Rechtliches:** Minecraft-EULA und Mojangs Regeln zur Monetarisierung von Servern
   und Bezahlfunktionen. Vor H3 rechtlich prüfen lassen.

---

## 11. Zielbild (Nordstern): der Itemdex — von jedem Item eines

**Das letzte Ziel ist nicht „viele Aufgaben", sondern Vollständigkeit:** Der Companion
besitzt irgendwann **ein Exemplar von jedem erhältlichen Item** — legitim erspielt, im
Survival, ohne Cheats. Jedes Item ist ein Testfall. Die Gesamtheit ist ein Lehrplan, den
sich der Agent selbst schreibt.

Warum das das richtige Zielbild ist:
- **Es erzwingt alles.** Werkzeugstufen, Rezeptketten, Schmelzen, Brauen, Handel, Drops,
  Angeln, Landwirtschaft, Nether/End, Redstone-Zutaten, Mod-Items. Wer alle Items hat,
  kann spielen.
- **Es ist objektiv prüfbar.** Inventar und Container per NBT/RCON, nicht die Antwort des
  Agenten. „Erhalten" ohne Weltbeleg zählt nicht.
- **Es skaliert mit Modpacks.** Neue Mod = neue Items = neue Aufgaben, ohne Codeänderung;
  Mod-Items kommen über die Registry, Rezepte aus Mod-JSON, Wissen aus Mod-Wiki/GitHub.
- **Es macht Lernen messbar.** Abdeckung in Prozent, Kosten und Zeit pro Item, Fehlerklassen
  über Zeit — der Agent wird nachweisbar besser statt nur beschäftigt.

### Messung: das Ledger

`state/itemdex.jsonl`, ein Datensatz pro Item:

```json
{"item":"minecraft:blaze_rod","status":"obtained","source":"mob:blaze","evidence_run":"<run_id>",
 "nbt":"<hash>","attempts":4,"cost_usd":0.031,"ticks":1820,"first_seen":"2026-12-08"}
```

- **Abdeckung** = `obtained / obtainable`. Nicht erhältliche Items (creative-only, Debug,
  Befehlsblöcke) werden mit Beleg als `unobtainable` geführt, nicht stillschweigend ignoriert.
- **Dashboard:** Abdeckung, Median-Kosten pro Item, Top-Fehlergründe, längste offene Ketten.
- **Beweisregel:** jeder `obtained`-Eintrag verweist auf einen Lauf und einen NBT-Beleg.

### Die Lernschleife (der eigentliche Kern)

1. Nächstes offenes Item wählen — billigste offene Kette zuerst, dann Fortschrittsgraph.
2. **Wissen fehlt?** `guide_search`, minecraft.wiki, Mod-Doku, GitHub-Quellcode; Ergebnis
   cachen und als Guide ablegen.
3. **Können fehlt?** Makro-Skill bauen oder erweitern. Ein Item = ein Testfall, kein
   Sonderfall im LLM-Prompt.
4. **Fehlschlag klassifizieren:** Werkzeug, Rezeptkette, Pfad, Mob, Dimension, Drop-Chance,
   Mod-API. Eine Ursache pro Fix.
5. **Wiederholen und messen.** Drei Erfolge in Folge → Routine (0 LLM-Calls), ab in die
   Skill-Bibliothek.
6. **Meta-Lernen:** wöchentlich Fehlerklassen clustern; die häufigste Ursache zuerst beheben.

### Stufen

| Stufe | Ziel | Messlatte |
|---|---|---|
| H2 | 100 Vanilla-Items (Werkzeuge, einfache Rezepte, Drops) | Ledger + Dashboard, Median-Kosten/Item |
| H3 | alle Vanilla-Items inkl. Nether/End, Brauen, Handel, Angeln | > 90 % Abdeckung, Routinen ohne LLM |
| H4 | ein definiertes Modpack (z. B. Create/Mekanism) | 80 % der Mod-Items, ohne Codeänderung |
| H5 | beliebiges Modpack | automatische Item-Erkennung, Recherche und Selbstausbau |

### Abnahmekriterien (Auszug)

- **AC1:** 10 Items end-to-end im Ledger, jeder mit NBT-Beleg; Routine-Items mit 0 LLM-Calls.
- **AC2:** 100 Items; Abdeckung und Median-Kosten im Dashboard sichtbar.
- **AC3:** Ein Item aus einer installierten Drittmod wird ohne Codeänderung erhalten
  (Registry-Erkennung + Mod-Doku + Rezept).
- **AC4:** Jeder Fehlschlag erzeugt automatisch eine Fehlerklasse und einen Guide-/Skill-
  Kandidaten; die häufigste Klasse wird zuerst bearbeitet.

### Verhältnis zu den Stories

Der Itemdex ist **kein eigenes Riesenprojekt**, sondern die Messlatte über allen Stories:
TOK-1 liefert die Kostenmessung, TOK-2 die Makro-Skills, CMP-* die Fähigkeiten, AI-* das
Lernen. Die erste konkrete Story ist **IDX-1** (Ledger + `/aibrain itemdex` + Dashboard).
