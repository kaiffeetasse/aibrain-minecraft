#!/usr/bin/env bash
# Runtime smoke test for the console API — catches features that build fine but
# answer 5xx at runtime (missing config dirs, empty env, broken RCON session).
set -euo pipefail

BASE="${BASE:-http://127.0.0.1:3101}"
TOKEN="${AIBRAIN_WEB_TOKEN:-$(head -1 "$HOME/.secrets/aibrain-web.env" 2>/dev/null | cut -d= -f2)}"
fails=0

check() {
  local path="$1" expect="$2"
  local code
  code=$(curl -s -o /tmp/smoke-body.json -w "%{http_code}" -H "x-aibrain-token: ${TOKEN}" "${BASE}${path}")
  if [ "$code" = "$expect" ]; then
    echo "  ok   ${path} ${code}"
  else
    echo "  FAIL ${path} ${code} (erwartet ${expect}): $(head -c 160 /tmp/smoke-body.json)"
    fails=$((fails + 1))
  fi
}

echo "[smoke] ${BASE}"
check /api/health 200
check /api/roles 200
check /api/defaults 200
check /api/session 200
check /api/status 200
check /api/quota 200
# /api/sessions gehört zum Connector-Manager (AIBRAIN_MANAGER_TOKEN); im LAN-Betrieb 503 by design.
code=$(curl -s -o /dev/null -w "%{http_code}" -H "x-aibrain-token: ${TOKEN}" "${BASE}/api/sessions")
[ "$code" = "200" ] || [ "$code" = "503" ] && echo "  ok   /api/sessions ${code} (Manager optional)" || { echo "  FAIL /api/sessions ${code}"; fails=$((fails+1)); }

page_code=$(curl -s -o /tmp/smoke-page.html -w "%{http_code}" "${BASE}/connect")
css_path=$(grep -oE '/_next/static/[^"]+\.css' /tmp/smoke-page.html | head -1)
css_code=$(curl -s -o /dev/null -w "%{http_code}" "${BASE}${css_path}")
echo "  page /connect ${page_code}, css ${css_code}"
[ "$page_code" = "200" ] && [ "$css_code" = "200" ] || fails=$((fails + 1))

if [ "$fails" -gt 0 ]; then
  echo "[smoke] ${fails} Fehler" >&2
  exit 1
fi
echo "[smoke] alles grün"
