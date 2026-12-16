#!/usr/bin/env bash
# Ein Befehl zum Pruefen. Vor jedem Push, nach jedem Pull.
#
#   scripts/check.sh                  Sekunden: Ruff, Python-Tests, Skilltree aktuell
#   scripts/check.sh --java           dazu Mod bauen und Logik-Tests (T1), braucht Java 21
#   scripts/check.sh --labor U1.2     dazu ein Test im echten Spiel (T2)
#   scripts/check.sh --labor gruen    dazu alle Labortests, die schon gruen waren, je 3 Durchgaenge
#
# Alle Stufen laufen durch, damit ein Aufruf alles Kaputte zeigt. Exit 1, sobald eine rot ist.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
PATH="$PATH:$HOME/.local/bin"
mode="${1:-}"
case "$mode" in
  ''|--java) ;;
  --labor) [ -n "${2:-}" ] || { echo "Welcher Test? Zum Beispiel: scripts/check.sh --labor U1.2" >&2; exit 2; } ;;
  *) echo "Unbekannt: $mode" >&2; exit 2 ;;
esac

red=()
step() {
  local name="$1"; shift
  echo "== $name"
  "$@" || red+=("$name")
}

step "Ruff" ruff check --select F scripts body/lab brain
step "Python-Tests" python3 -m unittest discover -s scripts -p 'test_*.py'
step "Gehirn" python3 -m unittest discover -s brain -p 'test_*.py'
step "Labor-Tests ohne Minecraft" python3 -m unittest discover -s body/lab -p 'test_*.py'
step "Skilltree aktuell" python3 scripts/skilltree.py --check
if [ -n "$mode" ]; then
  step "Mod und Logik-Tests (T1)" ./body/gradlew -p body build labCommands --console=plain -q
fi
if [ "$mode" = --labor ]; then
  runs=8; [ "$2" = gruen ] && runs=3
  step "Labor $2 (T2)" python3 body/lab/lab.py "$2" --runs "$runs"
fi

if [ "${#red[@]}" -gt 0 ]; then
  printf 'ROT: %s\n' "${red[@]}" >&2
  exit 1
fi
echo "ALLES GRUEN"
