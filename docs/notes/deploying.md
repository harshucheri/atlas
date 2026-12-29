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

## A source edit is not a deploy either

The page does not load `styles.css` or `app.js`. It loads the versioned copies the
build cuts: `styles.vNNN.css` and `app.vNNN.js`, named in `index.html`. Editing the
source file and rebuilding can leave the live page on the old rules, with the build
number moved and nothing else changed - that happened on 29 Dec with the 9px read
mark, where `styles.css` was correct and the page still served `styles.v171.css`.

So after any CSS change: copy `styles.css` to the next `styles.vNNN.css` and point
`index.html` at it in the same commit. For app.js the build does this itself. Then
check that the file the page actually names is the one you edited, by reading that
file from the edge, not the source. A commit is not proof; a rebuild is not proof;
the file the live page names is the proof.
