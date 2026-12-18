# Continuous operation

The brain and UI run as a service on a Linux machine. Agents are created in the UI with "Neuer Agent".
Minecraft starts only with "Beitreten" and stops with "Verlassen". After a service restart the bot returns to its
server on its own and continues with the open order.

## Setup

Required: Python 3.10, Java 21, `xvfb` and about 3 GB of free memory while the bot is playing.

1. Own folder, separate from the night run, and build once:

   ```bash
   git clone https://github.com/kaiffeetasse/blockmate.git ~/workspace/blockmate-service
   ```
   ```bash
   cd ~/workspace/blockmate-service/body && JAVA_HOME=~/.local/jdk-21 ./gradlew labCommands
   ```

2. Create `~/.secrets/blockmate.env`, permissions 600. All settings are in the
   [brain](../brain/README.md#settings).

   ```
   BLOCKMATE_CHEFS=YourName
   BLOCKMATE_WEB=127.0.0.1:8421
   BLOCKMATE_WEB_TOKEN=<openssl rand -hex 16>
   ```

3. Start the service:

   ```bash
   cp deploy/blockmate.service ~/.config/systemd/user/ && systemctl --user daemon-reload
   ```
   ```bash
   systemctl --user enable --now blockmate
   ```

`loginctl show-user $USER -p Linger` must say `yes`, otherwise the service ends when you log out.

## Reachable from outside

The hosted UI runs at `https://blockmate.kai.gg` (and the alias `https://play.kai.gg`). Put a proxy with HTTPS in front that sets `X-Forwarded-Proto: https`. The password is `BLOCKMATE_WEB_TOKEN`. The
proxy must **not** send it itself, otherwise anyone who knows the address controls the bot.

## Updating

Only when the bot is on no server, because we never build while it is playing:

```bash
cd ~/workspace/blockmate-service && python3 scripts/nightly.py --free && git pull --ff-only
```
```bash
cd ~/workspace/blockmate-service/body && JAVA_HOME=~/.local/jdk-21 ./gradlew labCommands && systemctl --user restart blockmate
```

## Good to know

- **Bot and night run at the same time do not work**, memory is not enough. Whoever gets there first wins: if the bot
  plays at 01:30, the night run is skipped. If the night run is active, "Beitreten" refuses with a reason.
- **One account, one server.** If the same name logs in a second time, the first one is kicked.
- Logs: `journalctl --user -u blockmate` and `~/.local/share/blockmate/spiel/minecraft.log`
