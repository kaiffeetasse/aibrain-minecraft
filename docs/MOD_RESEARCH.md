# Mod-Recherche

Frage: Helfen bestehende Automatisierungs-Mods dem AIBrain-Projekt — als Code, als Konzept oder als
Vergleich für unser Verhalten? Stand 2026-12-06.

## Geprüft

### HeroBot (Fabric, server-seitig)

- **Was es ist:** Framework für serverseitige Fake-Spieler. Spawn per `/playerspawn`, Steuerung per
  `/player` (Bewegung, Kampf, Item-Nutzung). Laut Modrinth ein Fabric-Server-Mod, das Fake-Spieler
  „nah am Vanilla-Client" verhält. Aktuelle Version 1.21.11.
- **Relevanz:** Architektonisch am nächsten an unserem Ansatz (`ServerPlayer` ohne Client). Es löst
  dieselben Grundprobleme: Verbindung vortäuschen, Spieler in die PlayerList eintragen, Aktionen
  serverseitig auslösen.
- **Was wir übernehmen können:**
  - Kommando-Oberfläche als Vorbild: ein Befehl pro Aktion statt eines großen Agenten-Tools.
  - Der Hinweis „fall damage server side, ohne zu faken" deutet auf saubere Vanilla-Physik statt
    Teleport-Tricks — deckt sich mit unserer Anforderung „keine Tricks".
- **Was es nicht löst:** kein LLM, keine Zielplanung, keine Item-/Rezept-Logik, kein 26.3-Build.
  Für uns also Referenz, kein Ersatz.

## Nur benannt, nicht unabhängig verifiziert

Diese Mods wurden vom Nutzer genannt; die Projektseiten sind JS-gerendert und lieferten beim Abruf
keinen verwertbaren Text. Aussagen darunter sind entsprechend als unbestätigt markiert.

| Mod | Behauptete Rolle | Möglicher Nutzen für uns | Status |
|---|---|---|---|
| MinaBot (Fabric) | Client-Automation mit Bot-Controller und `ScriptParser` für eigene Abläufe | Konzept eines Skript-Interpreters für wiederkehrende Abläufe — unsere Skills sind bereits so etwas, nur JSON statt Skriptsprache | unbestätigt |
| Bapel AutoBot (Fabric) | Client-Automation für repetitive Welt-Interaktionen, Multi-Client | Multi-Client-Orchestrierung ist für uns irrelevant (ein Server-Bot, kein Client) | unbestätigt |
| Pathmind (Fabric) | Node-Editor (Alt-Taste), if/else und Schleifen für visuelle Automatisierung | Idee: Ablaufgraphen sichtbar machen. Unser Stundenlabor hat bereits Szenarien + Prüfungen; ein Graph wäre nur eine andere Darstellung | unbestätigt |
| SoulFire | Fabric-Framework mit Pathfinding, Blockabbau/-platzierung, visuellen Skripten, SDK/API | Wenn es serverseitig läuft, wäre es der interessanteste Kandidat für Pathfinding-Vergleich; unklar, ob Client oder Server | unbestätigt |
| AutoBot (CurseForge) | Sammelseite, laut Suchtreffer Hinweise auf MinaBot-Installation | keine eigenständige Erkenntnis | unbestätigt |

## Konsequenzen für AIBrain

1. **Kein Fork.** Alle genannten Projekte sind entweder client-seitig (MinaBot, Bapel, Pathmind) oder
   nicht auf 26.3 verfügbar (HeroBot: 1.21.11). Ein Fork würde mehr Arbeit kosten als der eigene,
   bereits laufende Server-Ansatz.
2. **Konzepte übernehmen, gezielt:**
   - Kommando-pro-Aktion (HeroBot) → unsere `/aibrain`-Befehle (`spawn`, `task`, `stop`, `guide`).
   - Skript-Interpretation (MinaBot) → unsere persistierten Skills (`config/aibrain/skills`), die der
     Agent vor ähnlichen Aufgaben abruft.
   - Ablaufgraph (Pathmind) → `docs/PROGRESS.md` als lesbare Zustandsmaschine der Szenarien.
3. **Nächster sinnvoller Vergleich:** Wenn SoulFire tatsächlich serverseitig pathfinding bietet, lohnt
   ein Blick auf dessen Step-Up-/Fall-Logik gegen unseren `Navigator`.

## Quellen

- https://modrinth.com/mod/herobot (abgerufen 2026-12-06, Suchergebnis-Snippet)
- https://www.curseforge.com/minecraft/mc-mods/herobot
- https://www.curseforge.com/minecraft/mc-mods/autobot
- Nutzerangaben zu MinaBot, Bapel AutoBot, Pathmind, SoulFire (unbestätigt)
