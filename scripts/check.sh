#!/usr/bin/env bash
# Ein Befehl zum Pruefen. Vor jedem Push, nach jedem Pull.
#
#   scripts/check.sh                  Sekunden: Ruff, Skilltree und nur die Tests zu geaenderten Dateien
#   scripts/check.sh --alles          alle schnellen Python- und Java-Unit-Tests
#   scripts/check.sh --java           alle schnellen Tests, Mod bauen und Logik-Tests (T1), braucht Java 21
#   scripts/check.sh --labor U1.2     dazu ein Test im echten Spiel (T2)
#   scripts/check.sh --labor gruen    dazu alle Labortests, die schon gruen waren, je 3 Durchgaenge
#   scripts/check.sh --from REV       Vergleichsbasis fuer die Auswahl (CI: der Stand vor dem Push)
#   scripts/check.sh --ohne-java      die Java-Tests auslassen (macht die CI im schnellen Lauf, body baut T1)
#
# Alle Stufen laufen durch, damit ein Aufruf alles Kaputte zeigt. Exit 1, sobald eine rot ist.
# Der volle Labortest laeuft nicht mehr bei jedem Push, sondern taeglich in der CI oder mit --labor gruen.
# Richtet beim ersten Aufruf die Git-Hooks (scripts/wache.py) und den Autor ein.
set -uo pipefail
# Aus einem Git-Hook gestartet, zeigen GIT_DIR und Co. aufs echte Repo. Die Tests bauen eigene Repos
# und wuerden sonst das echte veraendern (core.bare, Commits, origin/main), das ist passiert.
while IFS= read -r var; do unset "$var"; done < <(env | sed -n 's/^\(GIT_[A-Z_]*\)=.*/\1/p')
cd "$(dirname "$0")/.." || exit 1
PATH="$PATH:$HOME/.local/bin"
mode=""
labor=""
base=""
ohne_java=0
while [ "$#" -gt 0 ]; do
  case "$1" in
    --from) [ "$#" -ge 2 ] || { echo "--from braucht einen Git-Stand" >&2; exit 2; }; base="$2"; shift 2 ;;
    --ohne-java) ohne_java=1; shift ;;
    --alles|--java) [ -z "$mode" ] || { echo "Nur ein Modus: $1" >&2; exit 2; }; mode="$1"; shift ;;
    --labor)
      [ -z "$mode" ] && [ "$#" -ge 2 ] && [ -n "$2" ] || { echo "Welcher Test? Zum Beispiel: scripts/check.sh --labor U1.2" >&2; exit 2; }
      mode="--labor"; labor="$2"; shift 2 ;;
    *) echo "Unbekannt: $1" >&2; exit 2 ;;
  esac
done

# Hooks und Autor, damit jeder frische Klon dieselben Regeln hat.
if [ "$(git config core.hooksPath)" != .githooks ]; then
  git config core.hooksPath .githooks && echo "Git-Hooks eingerichtet (.githooks, scripts/wache.py)"
fi
if [ -z "$(git config --local user.email)" ]; then
  git config --local user.name kaiffeetasse && git config --local user.email qyp@web.de && echo "Autor eingerichtet"
fi

red=()
step() {
  local name="$1"; shift
  echo "== $name"
  "$@" || red+=("$name")
}
selector_args() {
  local suite="$1"
  local args=(--suite "$suite")
  [ -n "$base" ] && args+=(--from "$base")
  python3 scripts/auswahl.py "${args[@]}"
}
selected_step() {
  local suite="$1" name="$2" files failed=0
  files=$(selector_args "$suite") || { red+=("$name"); return; }
  [ -n "$files" ] || return 0
  echo "== $name"
  for file in $files; do
    echo "  $file"
    python3 -m unittest discover -s "$suite" -p "$file" || failed=1
  done
  [ "$failed" -eq 0 ] || red+=("$name")
}
all_python() {
  step "Python-Tests" python3 -m unittest discover -s scripts -p 'test_*.py'
  step "Gehirn" python3 -m unittest discover -s brain -p 'test_*.py'
  step "Labor-Tests ohne Minecraft" python3 -m unittest discover -s body/lab -p 'test_*.py'
}

step "Ruff" ruff check --select F scripts body/lab brain
if [ -n "$mode" ]; then
  all_python
else
  selected_step scripts "Python-Tests (gezielt)"
  selected_step brain "Gehirn (gezielt)"
  selected_step body/lab "Labor-Tests ohne Minecraft (gezielt)"
  if [ "$ohne_java" -eq 0 ]; then
    classes=$(selector_args java) || red+=("Java-Tests (T1)")
    if [ -n "${classes:-}" ]; then
      java_args=()
      for cls in $classes; do java_args+=(--tests "$cls"); done
      step "Java-Tests (T1)" ./body/gradlew -p body test "${java_args[@]}" --console=plain -q
    fi
  fi
fi
step "Skilltree aktuell" python3 scripts/skilltree.py --check
if [ "$mode" = --alles ]; then
  [ "$ohne_java" -eq 1 ] || step "Java-Tests (T1)" ./body/gradlew -p body test --console=plain -q
elif [ "$mode" = --java ] || [ "$mode" = --labor ]; then
  step "Mod und Logik-Tests (T1)" ./body/gradlew -p body build labCommands --console=plain -q
fi
if [ "$mode" = --labor ]; then
  runs=8; [ "$labor" = gruen ] && runs=3
  step "Labor $labor (T2)" python3 body/lab/lab.py "$labor" --runs "$runs"
fi

if [ "${#red[@]}" -gt 0 ]; then
  printf 'ROT: %s\n' "${red[@]}" >&2
  exit 1
fi
echo "ALLES GRUEN"
