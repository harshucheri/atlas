#!/usr/bin/env python3
"""Refuse a push whose build output the commit forgot, or whose worker disagrees with its own page.

1 Jan: glasgow part 8 went out with the city file, the manifest, the city index and the photov map committed
and sw.js left in the working tree, so the tree named gp-v942 while the data was 943. An installed copy would
have kept serving the previous shell: the user opens the app, sees yesterday's data, and concludes the work
never landed. That is the worst failure this project has, because it reads as the work not happening at all.

build_index.py --verify could not catch it. It compares the WORKING TREE, where the build had already made the
page and the worker agree; the mistake only exists in what was committed. The push is the last moment it is
free, so both questions are asked here, of the commit rather than of the tree:

    --sha SHA   the committed sw.js and the committed index.html must name the same shell version, the same
                app.vNNN.js and the same styles.vNNN.css.
    --tree      nothing the build writes may still be uncommitted when a push goes out. A modified or staged
                path under data/, or index.html, sw.js or app.vNNN.js, is an output the commit left behind.

The outputs are found by asking git what is uncommitted under those paths rather than by keeping a list, so
the next file the build starts writing is caught without anyone remembering to add it here.

Usage:
  python3 tools/check_build_outputs.py --sha <sha>     # per pushed commit, from the pre-push hook
  python3 tools/check_build_outputs.py --tree          # once per push
Exit 1 on a problem, 0 otherwise.
"""
import argparse
import os
import re
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = re.compile(r'^app\.v\d+\.js$')


def _git(*args):
    return subprocess.run(['git'] + list(args), capture_output=True, text=True, cwd=REPO)


def committed(sha, path):
    r = _git('show', '%s:%s' % (sha, path))
    return r.stdout if r.returncode == 0 else None


def check_sha(sha):
    """The worker and the page, as committed. Returns a list of problems."""
    page = committed(sha, 'index.html')
    sw = committed(sha, 'sw.js')
    if page is None or sw is None:
        return ['%s carries no index.html and sw.js to compare' % sha[:9]]
    problems = []
    m = re.search(r'id="build">v(\d+)<', page)
    w = re.search(r"const VERSION = 'gp-v(\d+)';", sw)
    if not m:
        problems.append('index.html carries no id="build">vNNN< stamp')
    if not w:
        problems.append('sw.js carries no VERSION line')
    if m and w and m.group(1) != w.group(1):
        problems.append('sw.js is gp-v%s while index.html says v%s - the worker serves the previous shell'
                        % (w.group(1), m.group(1)))
    app = re.search(r'src="\./(app\.v\d+\.js)"', page)
    if app and ("'./%s'" % app.group(1)) not in sw:
        problems.append('sw.js does not precache %s, which the page loads' % app.group(1))
    css = re.search(r'href="\./(styles\.v\d+\.css)"', page)
    if css and ("'./%s'" % css.group(1)) not in sw:
        problems.append('sw.js does not precache %s, which the page loads' % css.group(1))
    return problems


def build_output_path(path):
    """True when the build can write this path."""
    p = path.strip().strip('"')
    return (p.startswith('data/') or p in ('index.html', 'sw.js')
            or bool(APP.match(p)) or bool(APP.match(os.path.basename(p))))


def check_tree():
    """Everything the build writes that is still uncommitted. Returns a list of problems."""
    r = _git('status', '--porcelain')
    if r.returncode != 0:
        return ['cannot read git status: %s' % r.stderr.strip()]
    problems = []
    for line in r.stdout.splitlines():
        if not line.strip():
            continue
        # A rename reads "R  old -> new"; the new path is the one that would be left behind.
        path = line[3:].strip()
        if ' -> ' in path:
            path = path.split(' -> ', 1)[1]
        if build_output_path(path):
            problems.append('%s is uncommitted' % path)
    return problems


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--sha')
    ap.add_argument('--tree', action='store_true')
    a = ap.parse_args(argv[1:])
    if not a.sha and not a.tree:
        ap.error('one of --sha or --tree is required')
    status = 0
    if a.sha:
        problems = check_sha(a.sha)
        for p in problems:
            print('sw/page: %s' % p, file=sys.stderr)
        if problems:
            status = 1
    if a.tree:
        problems = check_tree()
        for p in problems:
            print('build output left behind: %s' % p, file=sys.stderr)
        if problems:
            print('%d build output(s) this push would leave uncommitted' % len(problems), file=sys.stderr)
            status = 1
    if status == 0:
        print('build outputs: the committed worker matches its page%s'
              % (' and nothing the build writes is left uncommitted' if a.tree else ''))
    return status


if __name__ == '__main__':
    sys.exit(main(sys.argv))
