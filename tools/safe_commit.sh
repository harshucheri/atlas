#!/usr/bin/env bash
# Commit and push only when something actually changed.
#
# Three times on 29 Dec a commit went out with a message describing work that a
# crashed applier never did (d46a99162, e07e00001 and the no-op Dubai hours
# commit 4752bfd87). The applier is the thing that fails; the commit line is the
# thing that must notice. So the count is taken here, at the file, against HEAD,
# and a zero stops everything.
#
# Usage: tools/safe_commit.sh "commit message"
set -euo pipefail
msg="${1:?commit message required}"
cd "$(dirname "$0")/.."

changed_rows=0
changed_files=0
while read -r f; do
  [ -n "$f" ] || continue
  changed_files=$((changed_files+1))
  case "$f" in
    # 29 Dec: bash case lets * cross a slash, so data/cities/idx/*.json matched
    # the city-file pattern and the row count died on a shard with no rows key.
    # Shards are generated from the city files; they carry no rows to count.
    data/cities/idx/*) ;;
    data/cities/*.json)
      n=$(python3 - "$f" <<'PY'
import json, subprocess, sys
f=sys.argv[1]
try:
    old=json.loads(subprocess.check_output(['git','show','HEAD:'+f], stderr=subprocess.DEVNULL).decode())
except subprocess.CalledProcessError:
    print(0); raise SystemExit
new=json.load(open(f, encoding='utf-8'))
o=old['rows'] if isinstance(old,dict) else old
n=new['rows'] if isinstance(new,dict) else new
if not isinstance(o,list) or not isinstance(n,list):
    print(0); raise SystemExit
c=0
for a,b in zip(o,n):
    if not isinstance(a,dict) or not isinstance(b,dict):
        c+=1; continue
    if any(a.get(k)!=b.get(k) for k in set(a)|set(b)): c+=1
c+=abs(len(o)-len(n))
print(c)
PY
)
      echo "  $f: $n row(s) changed"
      changed_rows=$((changed_rows+n))
      ;;
  esac
done < <(git diff --name-only; git diff --cached --name-only; git ls-files --others --exclude-standard)

# A documentation, record or code commit may legitimately change no rows. What
# may not is a commit whose only non-doc change is a generated artifact - the
# build stamp, the index, the manifest - while the data the message talks about
# did not move. That is the shape of every empty commit tonight.
non_doc=0
generated=0
while read -r f; do
  [ -n "$f" ] || continue
  case "$f" in
    docs/*|tools/*) ;;
    index.html|data/cities/index.json|data/cities/idx/manifest.json|data/geo.json) generated=$((generated+1)) ;;
    *) non_doc=$((non_doc+1)) ;;
  esac
done < <(git diff --name-only; git diff --cached --name-only; git ls-files --others --exclude-standard)

echo "changed files: $changed_files, changed city rows: $changed_rows, non-doc files: $non_doc, generated only: $generated"
if [ "$changed_rows" -eq 0 ] && [ "$non_doc" -eq 0 ] && [ "$generated" -gt 0 ]; then
  echo "STOP: files changed but no city row did. Not committing - an applier that died looks exactly like this." >&2
  exit 3
fi
if [ "$changed_files" -eq 0 ]; then
  echo "STOP: nothing changed at all." >&2
  exit 3
fi
git add -A
git -c user.name=atlas -c user.email=atlas@local commit -q -m "$msg"
git push -q origin main
git log --oneline -1
