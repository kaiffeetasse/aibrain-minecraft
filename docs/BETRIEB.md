# Dauerbetrieb

Gehirn und Oberfläche laufen als Dienst auf einem Linux-Rechner. Agenten legt man in der Oberfläche an, mit „Neuer
Agent“. Minecraft startet erst mit „Beitreten“ und endet mit „Verlassen“. Nach einem Neustart des Dienstes geht der Bot von allein zurück auf seinen Server und macht
mit dem offenen Auftrag weiter.

## Einrichten

Nötig sind Python 3.10, Java 21, `xvfb` und etwa 3 GB freier Arbeitsspeicher, solange der Bot spielt.

1. Eigener Ordner, getrennt vom Nachtlauf, und einmal bauen:

   ```bash
   git clone https://github.com/kaiffeetasse/aibrain-minecraft.git ~/workspace/blockmate-dienst
   ```
   ```bash
   cd ~/workspace/blockmate-dienst/body && JAVA_HOME=~/.local/jdk-21 ./gradlew labCommands
   ```

2. `~/.secrets/blockmate.env` anlegen, Rechte 600. Alle Einstellungen stehen im
   [Gehirn](../brain/README.md#einstellungen).

   ```
   BLOCKMATE_CHEFS=DeinName
   BLOCKMATE_WEB=127.0.0.1:8421
   BLOCKMATE_WEB_TOKEN=<openssl rand -hex 16>
   ```

3. Dienst starten:

   ```bash
   cp deploy/blockmate.service ~/.config/systemd/user/ && systemctl --user daemon-reload
   ```
   ```bash
   systemctl --user enable --now blockmate
   ```

`loginctl show-user $USER -p Linger` muss `yes` zeigen, sonst endet der Dienst mit der Anmeldung.

## Von außen erreichbar

Davor gehört ein Proxy mit HTTPS, der `X-Forwarded-Proto: https` setzt. Das Kennwort ist `BLOCKMATE_WEB_TOKEN`. Der
Proxy darf es **nicht** selbst mitschicken, sonst steuert jeder den Bot, der die Adresse kennt.

## Aktualisieren

Nur wenn der Bot auf keinem Server ist, denn gebaut wird nie, während er spielt:

```bash
cd ~/workspace/blockmate-dienst && python3 scripts/nachtlauf.py --frei && git pull --ff-only
```
```bash
cd ~/workspace/blockmate-dienst/body && JAVA_HOME=~/.local/jdk-21 ./gradlew labCommands && systemctl --user restart blockmate
```

## Gut zu wissen

- **Bot und Nachtlauf zugleich geht nicht**, dafür reicht der Speicher nicht. Wer zuerst da ist, gewinnt: Spielt der Bot
  um 01:30, fällt der Nachtlauf aus. Läuft der Nachtlauf, lehnt „Beitreten“ mit Begründung ab.
- **Ein Konto, ein Server.** Meldet sich derselbe Name ein zweites Mal an, fliegt der erste raus.
- Protokolle: `journalctl --user -u blockmate` und `~/.local/share/blockmate/spiel/minecraft.log`
