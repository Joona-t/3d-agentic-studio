#!/bin/bash
# Build vendor/three.bundle.js: three.js core + STLLoader + OrbitControls, one minified ES module.
# Sources stay in vendor/ (MIT, see THREE-LICENSE.txt); only the bundle ships in dist/.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/vendor"
npx -y esbuild@0.25.4 three-entry.js --bundle --minify --format=esm --target=es2022 --legal-comments=none --outfile=three.bundle.js
ls -l three.bundle.js | awk '{print "three.bundle.js", $5, "bytes"}'
