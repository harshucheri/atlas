# Proving a change is live

## A commit is not proof the site serves it

GitHub Pages deploys per commit. When commits land faster than deployments
finish, the site serves an older build while origin/main already has the change.
On 29 December the Mumbai file on origin carried three corrected links for
several minutes while the deployed copy still had the old ones, then caught up
at 12:58:30 GMT with `age: 0` and `x-cache: MISS`.

So a read-back proves nothing until the response says the file changed:

    curl -sI "https://harshucheri.github.io/atlas/data/cities/<city>.json?x=$RANDOM" \
      | grep -i 'last-modified\|etag\|age\|x-cache'

A `last-modified` older than the commit, or a non-zero `age`, means you are
reading the previous build. Check `origin/main` first to confirm the file is
right, then wait for `last-modified` to move and read the value.

The same applies to the page's own stamp: `id="build">vNNN` moves when the
build moves, and the script it names is the one a reader actually runs.
