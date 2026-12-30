#!/usr/bin/env python3
"""Every applier reconciles what a patch asked for against what it did.

On 30 December a 114-row spelling merge matched 0 rows and reported "changed 0, left
alone 0, unmatched 0" - a clean zero - because the patch keyed on one link shape and
the tree stored another. Nothing downstream could tell that from having worked, which
makes it worse than a wrong number: a wrong number is visible, a wrong silence is not.

The contract here is narrow on purpose:

  total     the rows the patch carries
  changed   rows this run wrote
  already   rows already in the state the patch wants (a re-apply, not a failure)
  unmatched rows whose target was not found, or was found twice

A run passes when changed + already == total and unmatched == 0. Anything else is
refused, with the counts printed whether it passes or not, because the count is the
evidence.
"""
import sys


def reconcile(what, total, changed, already, unmatched, applying=True):
    print('%s: patch %d, changed %d, already %d, unmatched %d'
          % (what, total, changed, already, unmatched))
    if unmatched:
        print('REFUSING: %s could not place %d of %d rows' % (what, unmatched, total), file=sys.stderr)
        return 3
    if total and changed + already != total:
        print('REFUSING: %s accounted for %d of %d rows' % (what, changed + already, total), file=sys.stderr)
        return 3
    if total and not applying and changed == 0 and already == 0:
        print('REFUSING: %s matched none of its %d rows' % (what, total), file=sys.stderr)
        return 3
    return 0
