#!/usr/bin/env bash
# One subsystem removal, start to finish:
#   delete the named paths -> prune every import of them -> let the cascade run
#   -> smoke render -> compare to baseline -> commit.
#
#   usage: ./cut.sh <label> <path> [path...]
set -u
cd /home/onojk123/manimfork
LABEL="$1"; shift
echo "=== cut: $LABEL ==="
before=$(find manim -name '*.py' | wc -l)

for p in "$@"; do
  [ -e "$p" ] || { echo "  (already gone: $p)"; continue; }
  git rm -rqf "$p" 2>/dev/null || rm -rf "$p"
done

# prune references to anything now missing, then chase the cascade
.venv/bin/python work/prune.py "$@"
.venv/bin/python work/cascade.py "$LABEL"

if ! .venv/bin/python -c "import manim" 2>/dev/null; then
  echo "  IMPORT STILL BROKEN"; exit 1
fi

after=$(find manim -name '*.py' | wc -l)
echo "  modules: $before -> $after  (-$((before-after)))"
./work/check.sh "$LABEL"
rc=$?
find manim -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null
git add -A
git -c user.email=onojk123@gmail.com -c user.name=onojk123 commit -q -m "cut: $LABEL" && echo "  committed"
exit $rc
