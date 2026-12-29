#!/usr/bin/env python3
"""Every photo_file in the atlas must resolve on the photos repo.

The app prefers photo_file, so a path that 404s is a broken frame on a page
that used to draw something from a hotlinked URL. Run after any photo pass, and
before shipping a change to how frames are chosen.

    python3 tools/photo_sweep.py           # misses only
    python3 tools/photo_sweep.py --all     # every path with its code

Exit code 1 when anything does not resolve.
"""
import concurrent.futures as cf
import glob
import http.client
import json
import sys
import urllib.parse

BASE = "https://raw.githubusercontent.com/harshucheri/atlas-photos/main/"
HOST = "raw.githubusercontent.com"
PREFIX = "/harshucheri/atlas-photos/main/"


def paths():
    out = set()
    for fp in glob.glob("data/cities/*.json"):
        rows = json.load(open(fp))
        if not isinstance(rows, list):
            continue
        for r in rows:
            if isinstance(r, dict):
                p = str(r.get("photo_file") or "").strip()
                if p:
                    out.add(p)
    return sorted(out)


def head(path):
    conn = http.client.HTTPSConnection(HOST, timeout=10)
    try:
        conn.request("HEAD", PREFIX + urllib.parse.quote(path, safe="/"))
        return path, conn.getresponse().status
    except Exception as exc:                      # noqa: BLE001 - reported, not raised
        return path, "ERR:%s" % type(exc).__name__
    finally:
        conn.close()


def main():
    all_paths = paths()
    print("%d distinct photo_file paths" % len(all_paths), file=sys.stderr)
    results = []
    with cf.ThreadPoolExecutor(max_workers=32) as pool:
        for path, code in pool.map(head, all_paths):
            results.append((path, code))
    bad = [(p, c) for p, c in results if c != 200]
    print("checked %d paths, %d did not resolve" % (len(results), len(bad)), file=sys.stderr)
    show = results if "--all" in sys.argv else bad
    for p, c in show:
        print("%s %s%s" % (c, BASE, p))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
