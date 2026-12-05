# Recherche: bestehende Systeme und was wir wiederverwenden

## Minecraft / Fabric

- Aktuelle stabile Version: **26.3** (Release 2026-09-15), Java **25**, Fabric Loader **0.20.1**, Fabric API **0.169.0+26.3**, Loom **1.19.7**, Gradle **9.8.2**.
- 26.x ist unobfuskiert: offizielle Mojang-Namen, kein Yarn, kein Remapping. Das offizielle `fabric-example-mod`-Template (Branch `26.3`) baut lokal erfolgreich.
- Fabric-26.3-Notizen: https://fabricmc.net/2026/09/15/263.html

## Fake Player

**Carpet Mod** (MIT, gnembon): `EntityPlayerMPFake` zeigt den belastbaren Weg für einen echten serverseitigen Spieler:
- `ServerPlayer`-Subklasse,
- `FakeClientConnection` (Pakete verwerfen, EmbeddedChannel),
- `PlayerList.placeNewPlayer(...)` mit `CommonListenerCookie`,
- Positions-/Respawn-/Fahrzeug-Handling.
Wir übernehmen die Technik, nicht den Code; Attribution in `NOTICE`.

## LLM-Agenten in Minecraft

- **Voyager** (MineDojo): LLM schreibt Skills als Code, Skill-Bibliothek, iterative Selbstverbesserung. Inspiration für persistente Skills und Reflexion.
- **Mindcraft** (Mineflayer/JS): Agent-Loop mit Tool/Command-Ausführung, Chat-Historie. Inspiration für den Tool-Loop.
- **mc_aiplayer** (Fabric 1.21.3, MIT): „LLM chooses intent, deterministic tasks execute“, 63 Tools, Goal-/Task-State-Machines. Inspiration für die Trennung Planung/Ausführung; wegen Versionsabstand keine Codebasis.
- **YC Labs „Agents in Games“** (Okt 2026): 50 GPT-Agenten in einem Minecraft-Server, Mineflayer-Harness, Langzeitgedächtnis und Notizen. Bestätigt: Notizen/Skills und explizite Regeln sind für Langzeitverhalten entscheidend.

## Konsequenzen für AIBrain

1. LLM plant, deterministische Tools führen aus (keine freie Codeausführung).
2. Skills sind persistente, wiederverwendbare Tool-Sequenzen + Lessons, keine selbstmodifizierenden Jars.
3. Generische Registry-IDs + Befehle sind der Schlüssel für Mod-Interop.
4. Recherche-Texte werden als Daten behandelt (Prompt-Injection-Schutz).
5. Jede Fähigkeit braucht einen echten Test auf einem 26.3-Server.

## Zweite Runde: Automatisierungs-Mods im Detail (Dez 2026)

Ziel: von bestehenden Bots lernen, statt Eigenheiten neu zu erfinden.

### Altoclef (gaucho-matrero/altoclef, Fabric, Baritone-basiert)
- These: „any task that can be split into smaller tasks“ — der Bot hat einen **Task-Baum**, keine
  lineare Skriptliste. Jede Aufgabe kann Kind-Aufgaben starten und auf deren Ergebnis warten.
- **Item-Katalog**: Der Bot weiß deterministisch, wie ein Item zu beschaffen ist (Rezept → Zutaten →
  Quelle), statt das LLM raten zu lassen. Er hat damit 400+ Items aus einem frischen Survival-Welt
  beschafft und das Spiel autonom durchgespielt.
- Hat den kompletten Minecraft-Durchlauf autonom geschafft (Mai 2021) — stärkster Beleg, dass
  deterministische Beschaffungspläne + Task-Zerlegung robuster sind als reine LLM-Improvisation.
- **Übernommen**: `EnsureItemTask` (Inventar → Block-Quelle → Mob-Drop) und die Regel im Prompt,
  große Jobs in Stage-1/2/3 zu zerlegen.

### Baritone (cabaletta/baritone, LGPL-3.0)
- Fokus auf **Performance und Zuverlässigkeit** des Pfadfinder; explizite Settings wie
  `allowSprint`, `primaryTimeoutMS`; Goal-Typen (`GoalXZ`, `GoalNear`, `GoalBlock`).
- Pfadberechnung ist ~30x schneller als der Vorgänger MineBot; Bewegung läuft über simulierte
  Spielereingaben, nicht über Teleports.
- **Übernommen**: Goal-Radius (Ziel gilt als erreicht, wenn ein Nachbarblock passt), harte
  Zeitlimits pro Aktion (Task-Timeouts + `actionDeadline` im Agenten), Stuck-Erkennung mit Abbruch.
  Nicht übernommen: Client-Input-Simulation — wir bewegen den ServerPlayer direkt mit
  Kollisionsprüfung, das ist auf einem Dedicated Server schneller und ohneAnticheat-Risiko.

### Carpet (gnembon/fabric-carpet, MIT)
- Fake-Player, `/tick warp`, Hopper-Counter — Werkzeuge für reproduzierbare Tests.
- **Übernommen**: Fake-Player-Technik (bereits in Runde 1), plus die Testhaltung: deterministische
  Serverzustände (`setblock`, `summon`, `gamerule`) statt auf Zufall zu warten.

### Konsequenzen (Runde 2)
6. Beschaffung deterministisch planen (`ensure_item`), nicht das LLM Ketten erfinden lassen.
7. Bauen deterministisch ausführen (`build_box`, Etage für Etage, nächster Block zuerst).
8. Mehrstufige Aufträge explizit trennen: sammeln → craften → bauen → verifizieren.
9. Jede Stufe mit einem Werkzeug verifizieren, nie mit einer Behauptung.

