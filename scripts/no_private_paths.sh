#!/bin/bash
# Fails if any tracked file holds a home folder, a Claude scratch path or a personal email (the ~/CLAUDE.md
# pre-push pattern, applied to the whole tree because this repo has never been pushed). Quotes are excluded after
# /Users/ so the leak guards' own string literals ("/Users/") don't match.
#   scripts/no_private_paths.sh            check the tracked files
#   scripts/no_private_paths.sh <dir>      check a folder (used for the self-test)
set -uo pipefail
P='/Users/[^/"'"'"' ]+/|/home/[^/"'"'"' ]+/|claude-[0-9]+|scratch-workspaces|@gmail\.com'
if [ $# -gt 0 ]; then
  hits=$(grep -rIlE "$P" "$1")
else
  cd "$(dirname "$0")/.." && hits=$(git ls-files -z -- . ':!scripts/no_private_paths.sh' | xargs -0 grep -sIlE "$P")
fi
if [ -n "$hits" ]; then echo "private path or email in:"; echo "$hits"; exit 1; fi
echo "no private paths: ok"
