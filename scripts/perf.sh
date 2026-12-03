#!/bin/bash
# Lighthouse gate for the built site: serves dist/ on a local port, audits every page on the mobile preset
# (simulated 4G, throttled CPU) and fails under the thresholds in perf_gate.py. Writes perf/<stamp>/<page>.json
# and prints a table. Needs Google Chrome; Lighthouse comes through npx (pinned major).
#
#   scripts/perf.sh            audit dist/
#   scripts/perf.sh --quick    home + plaques only
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PORT=8798
[ -d "$ROOT/dist" ] || { echo "no dist/: run scripts/build_site.py first" >&2; exit 2; }
python3 "$ROOT/scripts/serve_gz.py" "$ROOT/dist" "$PORT" >/dev/null 2>&1 &   # gzips text like GitHub Pages
SRV=$!
trap 'kill $SRV 2>/dev/null || true' EXIT
for _ in 1 2 3 4 5; do curl -s -o /dev/null "http://127.0.0.1:$PORT/" && break; sleep 1; done
STAMP="$(date +%Y%m%d-%H%M)"
OUT="$ROOT/perf/$STAMP"
mkdir -p "$OUT"
if [ "${1:-}" = "--quick" ]; then PAGES="index plaques"; else PAGES="index learn make projects plaques phone-cases bookmarks anime-plaques sculptures resources"; fi
lh() {  # page, output name
  npx -y lighthouse@12 "http://127.0.0.1:$PORT/$1.html" --quiet \
    --chrome-flags="--headless=new --no-sandbox --disable-gpu" --preset=perf --form-factor=mobile \
    --only-categories=performance,accessibility,best-practices \
    --output=json --output-path="$OUT/$2.json" >"$OUT/$2.log" 2>&1 || echo "lighthouse failed on $1 (see $OUT/$2.log)"
}
for p in $PAGES; do lh "$p" "$p"; done
# one run swings ~400 ms of LCP: a page that fails gets two more runs and is judged on the median of three
FAILED="$({ python3 "$ROOT/scripts/perf_gate.py" "$OUT" || true; } | sed -n 's/^FAIL \([a-z0-9-]*\):.*/\1/p' | sort -u)"
for p in $FAILED; do lh "$p" "$p.2"; lh "$p" "$p.3"; done
python3 "$ROOT/scripts/perf_gate.py" "$OUT"
