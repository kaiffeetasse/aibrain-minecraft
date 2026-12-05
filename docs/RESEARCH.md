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
