# Hermes

Hermes is the agent on the Linux machine. Two schedules run there: the nightly run at 01:30 (without LLM) and the
daily coding task at 09:00. The same [working rules](../AGENTS.md) apply to it as to everyone.

`mc.kai.gg` has been running on Minecraft 1.21.1 with a new world since 16.12.2026. The old client (26.x) can no
longer join. Whoever wants the bot to play there uses [`scripts/play.py`](../README.md#join-in).

The `blockmate` service from `~/workspace/blockmate-service` runs the UI and brain continuously
([continuous operation](OPERATIONS.md)). If the bot is playing at 01:30, the nightly run is skipped.

## Nightly run

A systemd user service, not a Hermes schedule:

```bash
mkdir -p ~/.config/systemd/user
cp deploy/blockmate-nightly.* ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now blockmate-nightly.timer
```

`loginctl show-user $USER -p Linger` must say `yes`, otherwise it stops at logout. Logs are in
`body/run/full/` and `~/.cache/blockmate/nightly.txt`.

## Daily assignment

Prompt of the Hermes schedule `blockmate-bauen` (daily 09:00). The rules live in the repo; the prompt only points to
them.

```text
Work in /home/kai/workspace/blockmate, with JAVA_HOME=$HOME/.local/jdk-21.
In docs/IN_PROGRESS.md your name is "Hermes".
First send me ~/.cache/blockmate/nightly.txt as a message, at most 12 lines.
Then git pull --rebase and do what is in CONTRIBUTING.md. At most 60 tool calls.
```
