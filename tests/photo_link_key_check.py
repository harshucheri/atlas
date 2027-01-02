#!/usr/bin/env python3
"""Prove a photo patch can reach a row that states no place id, by its exact link, and only by it.

2 January, Jalandhar: the city's rows carry district.in links and no place id anywhere - not on the
row, not in the link - so the photo applier's place-id match refused all 46 of the lane's rows as
"names no place_id" while the lane's own idcheck had verified them by address. Main's rule for that
shape is to match on the link and refuse a row whose link does not match the live file rather than
guess. This pins the three outcomes in a throwaway repo, through the real applier:

  a row with no place id takes a frame when the patch's link matches it exactly;
  a patch whose link matches no row in the file is refused, and nothing is written;
  a patch whose link matches two rows is refused rather than picking one.

    python3 tests/photo_link_key_check.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, 'tools')
MODULES = ('apply_photo_patch.py', 'cityfile.py', 'placeid.py', 'place_id.py', 'patch_counts.py')
PHOTO_SRC = '/tmp/atlas-photos/photos'

failures = []


def check(ok, what, detail=''):
    if not ok:
        failures.append(what + (': ' + detail if detail else ''))
    print(('ok   ' if ok else 'FAIL ') + what)


def main():
    tmp = tempfile.mkdtemp(prefix='photo-link-')
    try:
        repo = os.path.join(tmp, 'repo')
        os.makedirs(os.path.join(repo, 'tools'))
        os.makedirs(os.path.join(repo, 'data', 'cities'))
        for m in MODULES:
            shutil.copy2(os.path.join(TOOLS, m), os.path.join(repo, 'tools', m))

        # A frame to place, copied from the photos repo so the size check has real bytes.
        src = None
        for city in sorted(os.listdir(PHOTO_SRC))[:40]:
            d = os.path.join(PHOTO_SRC, city)
            if os.path.isdir(d):
                for f in sorted(os.listdir(d)):
                    if f.endswith('.webp'):
                        src = os.path.join(d, f)
                        break
            if src:
                break
        if not src:
            print('SKIP: no webp in %s to test with' % PHOTO_SRC)
            return 0
        photos = os.path.join(tmp, 'photos')
        os.makedirs(os.path.join(photos, 'testville'))
        shutil.copy2(src, os.path.join(photos, 'testville', 'alpha-cafe.webp'))
        shutil.copy2(src, os.path.join(photos, 'testville', 'beta-bakery.webp'))

        link_a = 'https://www.district.in/dining/testville/alpha-cafe-model-town'
        link_b = 'https://www.district.in/dining/testville/beta-bakery-model-town'
        rows = [
            {'name': 'Alpha Cafe', 'link': link_a, 'area': 'Model Town'},
            {'name': 'Beta Bakery', 'link': link_b, 'area': 'Model Town'},
        ]
        city = os.path.join(repo, 'data', 'cities', 'testville.json')
        with open(city, 'w', encoding='utf-8') as fh:
            fh.write('[' + ',\n'.join(json.dumps(r, ensure_ascii=False, separators=(',', ':'))
                                      for r in rows) + ']\n')

        def patch(name, body):
            p = os.path.join(tmp, name)
            # The applier refuses a patch with no verification line, and it is right to: an
            # unverified patch cannot be told from a guessed one. Each case below is one row whose
            # heading was checked, with no mismatch.
            body.setdefault('counts', {})
            body['counts'].setdefault('page_title_checked', 1)
            body['counts'].setdefault('page_title_mismatch', 0)
            with open(p, 'w', encoding='utf-8') as fh:
                json.dump(body, fh, ensure_ascii=False)
            return p

        def run(p):
            r = subprocess.run([sys.executable, os.path.join(repo, 'tools', 'apply_photo_patch.py'),
                                p, '--curated', '--photos', photos, '--apply'],
                               cwd=repo, capture_output=True, text=True)
            return r.returncode, (r.stdout or '') + (r.stderr or '')

        def framed():
            with open(city, encoding='utf-8') as fh:
                doc = json.load(fh)
            got = doc if isinstance(doc, list) else doc['rows']
            return [r.get('name') for r in got if r.get('photo_file')]

        # 1. exact link, no place id: the frame lands.
        p = patch('ok.json', {'city': 'testville', 'rows': [
            {'link': link_a, 'name': 'Alpha Cafe', 'place_id': '',
             'photo_file': 'photos/testville/alpha-cafe.webp', 'photo_source': 'venue gallery',
             'frame_note': 'row area Model Town'}]})
        rc, out = run(p)
        check(rc == 0 and framed() == ['Alpha Cafe'], 'a link-keyed row takes its frame', out.strip()[-400:])

        # 2. a link that matches no row: refused, nothing written.
        p = patch('nomatch.json', {'city': 'testville', 'rows': [
            {'link': link_a + '-wrong', 'name': 'Beta Bakery', 'place_id': '',
             'photo_file': 'photos/testville/beta-bakery.webp', 'photo_source': 'venue gallery',
             'frame_note': 'row area Model Town'}]})
        rc, out = run(p)
        check(rc != 0 and 'matches 0 rows' in out, 'a link matching no row is refused', out.strip()[-400:])
        check(framed() == ['Alpha Cafe'], 'the refusal wrote nothing', str(framed()))

        # 3. one link, two rows: refused rather than picking one.
        rows.append({'name': 'Alpha Cafe Annex', 'link': link_a, 'area': 'Model Town'})
        with open(city, 'w', encoding='utf-8') as fh:
            fh.write('[' + ',\n'.join(json.dumps(r, ensure_ascii=False, separators=(',', ':'))
                                      for r in rows) + ']\n')
        p = patch('ambiguous.json', {'city': 'testville', 'rows': [
            {'link': link_a, 'name': 'Alpha Cafe', 'place_id': '',
             'photo_file': 'photos/testville/alpha-cafe.webp', 'photo_source': 'venue gallery',
             'frame_note': 'row area Model Town'}]})
        rc, out = run(p)
        check(rc != 0 and 'matches 2 rows' in out, 'a link matching two rows is refused', out.strip()[-400:])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    if failures:
        print('\n%d failure(s):' % len(failures))
        for f in failures:
            print('  ' + f)
        return 1
    print('\na photo patch reaches a row with no place id by its exact link, and only by it')
    return 0


if __name__ == '__main__':
    sys.exit(main())
