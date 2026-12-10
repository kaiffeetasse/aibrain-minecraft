#!/usr/bin/env bash
# Deploy the web console without breaking the running process.
#
# WHY: `next start` keeps the build manifest in memory. Building into the same
# `.next` while the service runs swaps the asset hashes underneath it, so every
# page still references the old chunk names and CSS/JS answer 500. This script
# builds in the repo and publishes the standalone output into `web/live/`,
# which is what the systemd unit serves. Cron builds can then change `.next`
# without touching the live console.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WEB="$HERE/../web"
LIVE="${AIBRAIN_WEB_RELEASE:-/home/kai/aibrain-web-release}"
SERVICE="aibrain-web"

cd "$WEB"
echo "[deploy] build"
pnpm build

echo "[deploy] publish to $LIVE"
rm -rf "$LIVE"
mkdir -p "$LIVE"
rm -rf "$LIVE.tmp"
mkdir -p "$LIVE.tmp"
cp -r .next/standalone/. "$LIVE.tmp/"
mkdir -p "$LIVE.tmp/.next"
cp -r .next/static "$LIVE.tmp/.next/static"
[ -d public ] && cp -r public "$LIVE.tmp/public"

# Swap atomically so the service never sees a half-copied tree.
rm -rf "$LIVE.old"
[ -d "$LIVE" ] && mv "$LIVE" "$LIVE.old"
mv "$LIVE.tmp" "$LIVE"
rm -rf "$LIVE.old"

if systemctl is-enabled --quiet "$SERVICE" 2>/dev/null; then
  echo "[deploy] restart $SERVICE"
  sudo systemctl restart "$SERVICE"
  sleep 3
  systemctl is-active "$SERVICE"
fi

echo "[deploy] smoke test"
[ "${SKIP_SMOKE:-0}" = "1" ] || bash "$HERE/smoke_web.sh" || { echo "[deploy] FEHLER: Smoke-Test rot — Deployment gilt als gescheitert" >&2; exit 1; }

echo "[deploy] asset check"
# Eine Oberfläche: `/` ist der Einstieg. Die alte Konsole `/connect` ist seit
# dem Client-Agenten-Umbau (2026-12-10) nur noch eine Weiterleitung auf `/`.
PAGE_STATUS=$(curl -s -o /tmp/deploy-page.html -w "%{http_code}" http://127.0.0.1:3101/)
CSS_PATH=$(grep -oE '/_next/static/[^"]+\.css' /tmp/deploy-page.html | head -1)
CSS_STATUS=$(curl -s -o /dev/null -w "%{http_code}" "http://127.0.0.1:3101${CSS_PATH}")
LEGACY_STATUS=$(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:3101/connect)
echo "[deploy] /=$PAGE_STATUS css=$CSS_STATUS ($CSS_PATH), /connect=$LEGACY_STATUS (Weiterleitung erwartet)"
if [ "$PAGE_STATUS" != "200" ] || [ "$CSS_STATUS" != "200" ]; then
  echo "[deploy] FEHLER: Seite oder Stylesheet antwortet nicht mit 200" >&2
  exit 1
fi
if [ "$LEGACY_STATUS" != "307" ] && [ "$LEGACY_STATUS" != "308" ]; then
  echo "[deploy] FEHLER: /connect leitet nicht mehr auf / um ($LEGACY_STATUS)" >&2
  exit 1
fi

echo "[deploy] done"
