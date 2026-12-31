#!/bin/sh
# Install this repo's git hooks. Run once per clone: sh tools/install-hooks.sh
#
# Why this file exists: on 31 December the clone's core.hooksPath was /dev/null, so the pre-push
# trailer check never ran and a commit with a wrong venues trailer was pushed. The hook was fine;
# nothing was running it. A hook that lives only in .git/ is a hook that one clone can lose silently,
# so the source of truth is tools/hooks/ and this script puts it in place.
set -e
cd "$(git rev-parse --show-toplevel)"
git config --local core.hooksPath .git/hooks
cp tools/hooks/pre-push .git/hooks/pre-push
chmod +x .git/hooks/pre-push
echo "installed: .git/hooks/pre-push (core.hooksPath = $(git config --local core.hooksPath))"
sh tools/hooks/pre-push </dev/null >/dev/null 2>&1 || echo "note: the hook ran and reported - see its output on your next push"
