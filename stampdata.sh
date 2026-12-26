#!/usr/bin/env bash
# Stamp the data cut into every data URL.
#
#   ./stampdata.sh <version> [precache-urls...]
#
# <version> is the cut the shell is being built against - for example
# 20261226-1605-88705. Every data request carries it as ?d=<version>, so a data
# push is a new URL and no cache can answer it from the previous copy. The
# service worker's precache list is stamped with the same version, so the files
# it saves are the files the page asks for.
set -euo pipefail
cd "$(dirname "$0")"
V="${1:?usage: ./stampdata.sh <version> [precache-urls...]}"

python3 - "$V" <<'PY'
import re, sys
v = sys.argv[1]
s = open('app.js').read()
s = re.sub(r"const DATA_V = '[^']*';", "const DATA_V = '%s';" % v, s, count=1)
open('app.js', 'w').write(s)

w = open('sw.js').read()
def stamp(m):
    url = m.group(1)
    base = url.split('?')[0]
    return "'%s?d=%s'," % (base, v)
w = re.sub(r"'(\./data/[^']*)',", stamp, w)
open('sw.js', 'w').write(w)
print('data version', v)
print([l.strip() for l in w.split('\n') if '/data/' in l])
PY

grep -m1 "const DATA_V" app.js
