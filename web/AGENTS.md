<!-- BEGIN:nextjs-agent-rules -->

## This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->

<!-- BEGIN:nextjs-agent-upgrade -->

## Next.js upgrade reminders

Upgrade reminders emitted by this project's installed Next.js CLI during `next dev` or `next build` are part of the `experimental.agentUpgrade` workflow. Follow these reminders' instructions while respecting user instructions declining upgrades.

<!-- END:nextjs-agent-upgrade -->

## Deploy (verbindlich)

Nach jeder Änderung an `web/` gilt: `bash ../scripts/deploy_web.sh` benutzen. Das Skript baut,
publiziert das Standalone-Output atomar nach `web/live/`, startet `aibrain-web` neu und ruft
`../scripts/smoke_web.sh` (API + Stylesheet). **Kein** `pnpm build` im laufenden Verzeichnis und
kein manueller `systemctl restart`: der laufende Prozess hält die alten Asset-Hashes, danach
liefert jedes CSS 500 und die Seite ist unstyled. Ein 200 auf HTML ist kein Beleg — der Smoke-Log
muss `page /connect 200, css 200` zeigen.
