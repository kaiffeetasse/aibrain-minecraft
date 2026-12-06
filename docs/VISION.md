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

---

## 2. Steuerung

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

## 3. Hosting / Server-Vermietung (ab H3)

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
  Pflicht (siehe §4 und TODO P2 „Kosten").

---

## 4. Technik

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

## 5. Öffentliche Bestenliste

Die Laborläufe (`state/runs.jsonl`, `docs/PROGRESS.md`) werden als öffentliche
Bestenliste veröffentlicht:
- Sie zeigt, welches LLM welche Aufgabe schafft, wie schnell und zu welchen Kosten.
- Jeder Eintrag ist unabhängig geprüft (RCON/NBT), wie bisher im Labor.
- Die Seite dient auch dem Marketing und läuft auf der Website/Web-Konsole.

Fertig ist sie, wenn eine öffentliche Seite mindestens drei Modelle auf denselben
Szenarien vergleicht und täglich aktualisiert wird.

---

## 6. Horizonte

| Horizont | Ziel | Messbar, wenn … |
|---|---|---|
| **H1 — Fundament** (jetzt) | Ein Bot, eigene Server, Aufgaben per Befehl, ehrlich verifiziert | P0/P1 aus TODO.md erledigt, Survival-Lauf PASS |
| **H2 — Companion** | Stufen C1–C2, Chat-Steuerung, Web live, Modell-Routing, Bestenliste | Ein Mensch spielt 1 h mit dem Bot ohne Konsole |
| **H3 — Plattform** | Stufen C3–C4, Server mieten, Companion per Klick, Abo | Erster zahlender Server mit aktivem Companion |
| **H4 — Ökosystem** | Mobile, Mod-Kompatibilität breit, Skill-Austausch | Mehrere Bots pro Server, Mods werden ohne Handarbeit verstanden |

---

## 7. Produktname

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

## 8. Ideen-Parkplatz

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

## 9. Offene Fragen

1. **Produktname** (§7): Blockmate auf Domain und Marke prüfen.
2. **Hosting-Technik** (§3): eigene VPS mit Docker, fertiges Panel oder Partner.
3. **Abo-Kalkulation:** Wie viele Token kostet eine Spielstunde mit dem Companion?
   Das wird erst nach Modell-Routing und Kostenmessung belastbar.
4. **Rechtliches:** Minecraft-EULA und Mojangs Regeln zur Monetarisierung von Servern
   und Bezahlfunktionen. Vor H3 rechtlich prüfen lassen.
