# Hermes

Hermes is the agent on the Linux machine. The night run runs there at 01:30 (without LLM), and once a day the
assignment below. The same [working rules](../AGENTS.md) apply to it as to everyone.

| Before | After |
|---|---|
| 7 schedules, two of them hourly with LLM | 2 schedules, one of them without LLM |
| Bot plays on the real server | Bot plays in its own test worlds on the Linux machine |
| own mod for 26.x | AltoClef for 1.21.1 |

`mc.kai.gg` has been running on 1.21.1 with a new world since 16.12.2026. **The old client (26.x) can no longer join.**
Whoever wants the bot to play there uses [`scripts/mitspielen.py`](../README.md#join-in).

The old console (`aibrain-web`) has been off since 16.12.2026. Instead the `blockmate` service from
`~/workspace/blockmate-dienst` runs ([continuous operation](BETRIEB.md)). If the bot plays at 01:30, the night run is skipped.

## Daily assignment

Prompt of the Hermes schedule `blockmate-bauen` (daily 09:00). The rules are in the repo, the prompt only points
to them. If the rules change, the schedule stays as it is.

```text
Work in /home/kai/workspace/blockmate, with JAVA_HOME=$HOME/.local/jdk-21. In docs/IN_ARBEIT.md your name is "Hermes".
First send me ~/.cache/blockmate/nachtlauf.txt as a message, at most 12 lines.
Then git pull --rebase and do what is in CONTRIBUTING.md. At most 60 tool calls.
```

## Migration (one time, 16.12.2026)

The text in the box switched off the old schedules, brought the new state onto `main` and started the two new
ones.

````text
Move the Minecraft project to the new version. Repo: github.com/kaiffeetasse/aibrain-minecraft, branch "neuanfang".

RULES
- Work through the steps in order. If something differs, stop and ask me.
- Never output tokens, passwords or contents of .env files.
- Delete nothing: pause old schedules, stop services, leave the old folder in place.
- Do not touch the Minecraft server or its world. If you need sudo, name the command and wait.

1. LOOK
   Old folder: /home/kai/workspace/minecraft-aibrain
   Briefly show me: `hermes cron list`, `systemctl list-units --all 'aibrain*' 'mclogin*'` (also with --user),
   `git status -sb` in the old folder, `free -g`, `df -h /home`.

2. STOP THE OLD ONE, in this order
   a) Pause schedule 985e71246af6 (aibrain-client-waechter). It kills foreign Minecraft processes
      and would shoot down the new tests.
   b) Pause 361abe754d5c, 1ae55c6da1d5, c7e74029ef87, 39ce7d747605, 67cde043508a, 79a75ab2e1e1,
      plus every other one that works with the old folder.
   c) Wait until no old run is active. Then stop and disable aibrain-client and aibrain-chat. aibrain-web may
      keep running from the old folder.
   d) If something unpushed is in the old folder: commit on a new branch "alt-rest" (name files individually,
      no secrets) and push, not to main.
   e) So nothing lands on main from there anymore:
      git -C /home/kai/workspace/minecraft-aibrain remote set-url --push origin gesperrt

3. NEW FOLDER
   cd /home/kai/workspace
   git clone "$(git -C minecraft-aibrain remote get-url origin)" blockmate && cd blockmate
   git config user.name kaiffeetasse && git config user.email qyp@web.de
   Read AGENTS.md and docs/ERKENNTNISSE.md. From now on these rules apply.

4. BRING THE NEW STATE ONTO MAIN
   First check whether anyone has worked on the new part since the tag. This output must be empty, otherwise ask me:
   git diff --stat altes-projekt origin/main -- body docs/skilltree docs/superpowers scripts/recherche.py scripts/skilltree.py
   Then:
   git tag -a altes-projekt-ende -m "main directly before the new start" origin/main
   git switch neuanfang
   git merge -s ours origin/main -m "merge: neuanfang replaces the old state"
   git switch main && git merge --ff-only neuanfang
   git push origin main altes-projekt-ende
   "-s ours" is intentional: the content of neuanfang counts, the old history stays. No force push.

5. PREPARE THE MACHINE
   - Java 21 to ~/.local/jdk-21 (Temurin or Microsoft, official source, compare checksum).
     The existing Java 25 stays. Before every command: export JAVA_HOME=$HOME/.local/jdk-21
   - Must be present: python3 from 3.10, ruff, xvfb-run, Mesa (libgl1-mesa-dri, libglx-mesa0).

6. CHECK
   scripts/check.sh --labor U1.2
   Expected: "U1.2: 16 of 16" and "ALLES GRUEN" at the end. The first time the download takes a few minutes.
   python3 body/lab/lauf.py --minutes 5
   Expected: exit 0 and at least "Erreicht: E1".
   python3 scripts/modelle.py probe
   Costs under 0.001 USD. Show me the table. If the free model is wrong at least 2 of 3 times, remove it from
   MODELS (scripts/modelle.py) and record the result in docs/MODELLE.md.

7. TWO NEW SCHEDULES
   a) Night run, 01:30, without LLM, lasts up to 3 hours, so as a service and not a Hermes schedule:
      mkdir -p ~/.config/systemd/user && cp deploy/blockmate-nachtlauf.* ~/.config/systemd/user/
      systemctl --user daemon-reload && systemctl --user enable --now blockmate-nachtlauf.timer
      To run without login, "loginctl show-user $USER -p Linger" must be yes.
   b) Hermes schedule "blockmate-bauen", daily 09:00, with the model that is best for code, and a
      cheaper fallback. Prompt (since 18.12. the short one under "Daily assignment" above):

      "Work in /home/kai/workspace/blockmate, with JAVA_HOME=$HOME/.local/jdk-21. Read AGENTS.md.
      First send me ~/.cache/blockmate/nachtlauf.txt as a message, at most 12 lines.
      If `python3 scripts/nachtlauf.py --frei` does not exit 0, stop here.
      Work directly on main, no branches. git pull --rebase, then scripts/check.sh.
      If something is red or CI on main is red, fix only that.
      Otherwise take exactly one open ability, the first under 'Next up' in the README that is not assigned in
      docs/IN_ARBEIT.md. Enter it there with 'Hermes' and the date and push that immediately. Then follow
      'How an ability is created' in AGENTS.md. Test first, it must be red. Never change existing tests.
      Before pushing run scripts/check.sh; for code in body/ additionally the matching scripts/check.sh --labor TEST.
      The full lab test runs daily in CI. Afterwards look at CI.
      If it is red because of your commit and cannot be fixed quickly: git revert and push.
      At most three attempts and 60 tool calls. Never read whole logs, only matching lines.
      At the end the folder is clean: pushed or reverted, otherwise the night run is skipped.
      Your line in docs/IN_ARBEIT.md is gone again.
      Report in three sentences: what works now, what proves it, what is open."

   No more schedules. What can be checked without a model is checked by CI.

8. START
   systemctl --user start --no-block blockmate-nachtlauf.service
   After 10 minutes check whether body/run/lauf/timeline.jsonl is growing.

9. REPORT, at most 10 lines
   What is paused, what runs now, result of step 6, when the first report comes, what you need from me.

ROLLBACK
Stop the new schedules, resume the old ones, reactivate aibrain-client and aibrain-chat, in the old folder
"git remote set-url --delete --push origin gesperrt". The old state is the tag altes-projekt-ende.
````
