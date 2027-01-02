#!/usr/bin/env python3
"""Prove that every key the hours applier accepts either lands on the row or is consumed on purpose.

2 January: `hours` sat in KNOWN_KEYS and nothing ever wrote it, so the Osaka supplement's readable
week was accepted and silently dropped - 0 of 13 rows carried the string the patch shipped, while
the run reported success. The applier's own comment warns about exactly this ("a whitelisted key
that nothing writes is accepted and then dropped"), and the only thing missing was a check.

So the applier now classifies every accepted key as WRITTEN or CHECKED and refuses to load if any
key is in neither. This test pins that, and pins the writer itself: a patch that states the string
gets it on the row, and an empty one does not overwrite what the row holds.

The applier runs its work at import, so the test reads the source and executes only the pieces it
needs rather than importing the module.

    python3 tests/apply_hours_keys_check.py
"""
import ast
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'tools', 'apply_hours.py')

failures = []


def check(ok, what):
    if not ok:
        failures.append(what)


source = open(SRC, encoding='utf-8').read()
tree = ast.parse(source)

sets = {}
funcs = {}
for node in tree.body:
    if isinstance(node, ast.Assign):
        for t in node.targets:
            if isinstance(t, ast.Name) and t.id in ('KNOWN_KEYS', 'WRITTEN_KEYS', 'CHECKED_KEYS'):
                sets[t.id] = ast.literal_eval(node.value)
    if isinstance(node, ast.FunctionDef) and node.name == 'write_hours_string':
        funcs['write_hours_string'] = ast.get_source_segment(source, node)

for name in ('KNOWN_KEYS', 'WRITTEN_KEYS', 'CHECKED_KEYS'):
    check(name in sets, '%s is not a literal set in apply_hours.py, so this test cannot read it' % name)

known = sets.get('KNOWN_KEYS', set())
written = sets.get('WRITTEN_KEYS', set())
checked = sets.get('CHECKED_KEYS', set())

check('hours' in written, 'the readable week is not classified as written, which is the bug itself')
check(not (written & checked), 'a key is classified both written and checked: %s' % sorted(written & checked))
unclassified = known - written - checked
check(not unclassified,
      'accepted but classified neither way, so it could be dropped in silence: %s' % sorted(unclassified))
extra = (written | checked) - known
check(not extra, 'classified but not accepted, which means the classification is stale: %s' % sorted(extra))

check('write_hours_string' in funcs, 'write_hours_string is missing from the applier')

ns = {}
if 'write_hours_string' in funcs:
    exec(funcs['write_hours_string'], ns)  # noqa: S102 - the applier's own function, read from source
    write = ns['write_hours_string']

    row = {}
    check(write(row, {'hours': 'Mon 11:00-22:00; Tue 11:00-22:00'}) is True, 'a stated string is not reported as written')
    check(row.get('hours') == 'Mon 11:00-22:00; Tue 11:00-22:00', 'a stated string did not land on the row')

    row = {'hours': 'old string'}
    check(write(row, {'hours': '   '}) is False, 'a blank string is reported as written')
    check(row.get('hours') == 'old string', 'a blank string overwrote what the row held')

    row = {}
    check(write(row, {}) is False, 'a patch with no string is reported as written')
    check('hours' not in row, 'a patch with no string wrote one anyway')

    row = {}
    check(write(row, {'hours': None}) is False, 'a null string is reported as written')
    check('hours' not in row, 'a null string wrote a value')

# The writer has to be reached from every path a patch can take, and a strings-only patch
# (mode note, no hours_week anywhere) reaches exactly one branch. 2 Jan: the writer existed and was
# called from the fill paths, and the Frankfurt strings patch still landed nothing because that
# branch had no call - so the call sites are checked here, not just the function.
calls = source.count('write_hours_string(r, pr)')
check(calls >= 3, 'the writer is called from %d place(s); the fill, the identical-week and the '
                  'strings-only paths each need one' % calls)
note_block = source.split("if not _has_week:")[-1][:400]
check('write_hours_string(r, pr)' in note_block,
      'the strings-only path (no hours_week on the row) does not call the writer, so a mode note '
      'patch carrying only the readable week would land nothing')

# 2 Jan: a helper that moved into identity_allowlist.py stayed called from this file, and every fill
# row raised NameError at the identity gate. Nothing caught it because the run that followed had no
# fills and the key checks look at names, not at bindings. So: any helper the applier calls bare has
# to be bound in the applier - imported, aliased or defined - and the binding is checked here.
import re as _re
for _helper in ('_flat', 'row_place_ids', 'allowlist_hit'):
    # a qualified call - identity_allowlist._flat(...) - is bound by definition; only a bare one
    # needs a binding in this file
    if _re.search(r'(?<![\.\w])' + _re.escape(_helper) + r'\(', source):
        _bound = (('def %s(' % _helper) in source
                  or ('%s = ' % _helper) in source
                  or ('%s,' % _helper) in source)
        check(_bound, 'apply_hours.py calls %s() but never binds it: it moved to identity_allowlist.py, '
                      'and every fill row would raise NameError at the identity gate'
                      % _helper)

if failures:
    for f in failures:
        print('FAIL: %s' % f)
    print('%d failure(s)' % len(failures))
    sys.exit(1)
print('hours applier keys: %d checks pass' % 17)
