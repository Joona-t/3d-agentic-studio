#!/bin/bash
# The one command before a commit: rebuild, gate, audit. Stops at the first failure.
#
#   scripts/check.sh            everything (Lighthouse included, ~3 min)
#   scripts/check.sh --fast     skip Lighthouse
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
step() { printf '\n== %s\n' "$1"; }

step "budget self-test (the gate must be able to fail)"
python3 scripts/budget.py --selftest

step "no home folders, scratch paths or personal emails in tracked files"
bash scripts/no_private_paths.sh

PY=".venv/bin/python3"; [ -x "$PY" ] || PY=python3

step "catalog, viewer meshes, project data, pages"
$PY scripts/build_catalog.py >/dev/null          # raw mesh paths first
$PY scripts/viewer_meshes.py                     # decimated + gzipped viewer copies (cached by source hash)
$PY scripts/build_catalog.py >/dev/null          # now pointing at media/viewer
$PY scripts/build_projects.py >/dev/null
$PY scripts/build_pages.py >/dev/null

step "publish build + link check"
python3 scripts/build_site.py --check-links

step "page-weight budget on dist/ (+ iCloud eviction check)"
python3 scripts/budget.py dist

step "layout + contrast: every page x 4 widths x 7 themes, every reading font (headless Chrome, self-tests must fail)"
LAYOUT="$(node scripts/layout_check.mjs)" || { echo "$LAYOUT" | python3 -c 'import json,sys; r=json.load(sys.stdin); [print(k, v) for k, v in r.items() if k not in ("runs", "total") and v]'; exit 1; }

# Contrast and other accessibility checks come from Lighthouse's accessibility category in perf.sh (gate: >= 95);
# the LoveSpark audit-contrast.py script audits the browser extensions' token sheets, not this site.

if [ "${1:-}" != "--fast" ]; then
  step "Lighthouse (mobile) on dist/"
  bash scripts/perf.sh
fi

echo
echo "check: all green"
