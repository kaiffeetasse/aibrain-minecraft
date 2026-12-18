#!/usr/bin/env bash
# One command to check. Before every push, after every pull.
#
#   scripts/check.sh                  seconds: Ruff, skilltree and only tests for changed files
#   scripts/check.sh --all            all fast Python and Java unit tests
#   scripts/check.sh --java           fast tests, build mod and logic tests (T1), needs Java 21
#   scripts/check.sh --lab U1.2       also one test in the real game (T2)
#   scripts/check.sh --lab all        all green lab tests, 3 runs each
#   scripts/check.sh --from REV       comparison base for selection (CI: state before the push)
#   scripts/check.sh --no-java        skip Java tests (quick CI; body builds T1)
#
# All stages run so one call shows everything broken. Exit 1 as soon as one is red.
# The full lab suite is no longer run on every push, only daily in CI or with --lab all.
# Sets up Git hooks (scripts/hooks.py) and author on first run.
set -uo pipefail
# Started from a Git hook, GIT_DIR and friends point at the real repo. Tests build their own repos
# and would otherwise modify the real one (core.bare, commits, origin/main); that has happened.
while IFS= read -r var; do unset "$var"; done < <(env | sed -n 's/^\(GIT_[A-Z_]*\)=.*/\1/p')
cd "$(dirname "$0")/.." || exit 1
PATH="$PATH:$HOME/.local/bin"
mode=""
labor=""
base=""
ohne_java=0
while [ "$#" -gt 0 ]; do
  case "$1" in
    --from) [ "$#" -ge 2 ] || { echo "--from needs a Git revision" >&2; exit 2; }; base="$2"; shift 2 ;;
    --no-java) ohne_java=1; shift ;;
    --all|--java) [ -z "$mode" ] || { echo "Only one mode: $1" >&2; exit 2; }; mode="$1"; shift ;;
    --lab)
      [ -z "$mode" ] && [ "$#" -ge 2 ] && [ -n "$2" ] || { echo "Which test? Example: scripts/check.sh --lab U1.2" >&2; exit 2; }
      mode="--lab"; labor="$2"; shift 2 ;;
    *) echo "Unknown: $1" >&2; exit 2 ;;
  esac
done

# Hooks and author so every fresh clone has the same rules.
if [ "$(git config core.hooksPath)" != .githooks ]; then
  git config core.hooksPath .githooks && echo "Git hooks installed (.githooks, scripts/hooks.py)"
fi
if [ -z "$(git config --local user.email)" ]; then
  git config --local user.name kaiffeetasse && git config --local user.email qyp@web.de && echo "Author configured"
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
  python3 scripts/selection.py "${args[@]}"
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
  step "Python tests" python3 -m unittest discover -s scripts -p 'test_*.py'
  step "Brain" python3 -m unittest discover -s brain -p 'test_*.py'
  step "Lab unit tests" python3 -m unittest discover -s body/lab -p 'test_*.py'
}

step "Ruff" ruff check --select F scripts body/lab brain
if [ -n "$mode" ]; then
  all_python
else
  selected_step scripts "Python tests (targeted)"
  selected_step brain "Brain (targeted)"
  selected_step body/lab "Lab unit tests (targeted)"
  if [ "$ohne_java" -eq 0 ]; then
    classes=$(selector_args java) || red+=("Java tests (T1)")
    if [ -n "${classes:-}" ]; then
      java_args=()
      for cls in $classes; do java_args+=(--tests "$cls"); done
      step "Java tests (T1)" ./body/gradlew -p body test "${java_args[@]}" --console=plain -q
    fi
  fi
fi
step "Skilltree current" python3 scripts/skilltree.py --check
if [ "$mode" = --all ]; then
  [ "$ohne_java" -eq 1 ] || step "Java tests (T1)" ./body/gradlew -p body test --console=plain -q
elif [ "$mode" = --java ] || [ "$mode" = --lab ]; then
  step "Mod and logic tests (T1)" ./body/gradlew -p body build labCommands --console=plain -q
fi
if [ "$mode" = --lab ]; then
  runs=8; if [ "$labor" = all ]; then runs=3; fi
  step "Lab $labor (T2)" python3 body/lab/lab.py "$labor" --runs "$runs"
fi

if [ "${#red[@]}" -gt 0 ]; then
  printf 'RED: %s\n' "${red[@]}" >&2
  exit 1
fi
echo "ALL GREEN"
