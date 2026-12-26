#!/usr/bin/env bash
# Bump the build everywhere at once: the service worker's VERSION, the stamp in
# index.html, and the ?v= on every asset URL. Asset URLs carry the version so a
# stale worker can never paint the previous build's CSS or JS: the new build is
# a different URL, and the old one simply is not asked for.
#
#   ./bump.sh 95
set -euo pipefail
cd "$(dirname "$0")"
N="${1:?usage: ./bump.sh <number>}"
OLD=$(grep -m1 "const VERSION = 'gp-v" sw.js | sed "s/.*gp-v\([0-9]*\)'.*/\1/")

sed -i "s/const VERSION = 'gp-v$OLD';/const VERSION = 'gp-v$N';/" sw.js
sed -i "s/id=\"build\">v$OLD</id=\"build\">v$N</" index.html
sed -i "s/?v=$OLD/?v=$N/g" index.html app.js sw.js

echo "bumped gp-v$OLD -> gp-v$N"
grep -m1 "const VERSION" sw.js
grep -m1 'id="build"' index.html
grep -c "?v=$N" index.html app.js sw.js || true
