#!/usr/bin/env bash
# Smoke-render all three pieces and compare fixed frames against the phase-0
# baseline. Purely a breakage detector: identical md5 means the deletion did not
# perturb a single pixel. It says nothing about whether the film is any good.
#
#   usage: ./check.sh <tag>
set -u
cd "$(dirname "$0")"
TAG="${1:-check}"
FORK=..
VID=media/videos/smoke/720p30
OUT=/tmp/lathe_check_$TAG
rm -rf "$OUT"; mkdir -p "$OUT"

rc=0
for S in CrankTowerS TollS WanderS; do
  log=$OUT/$S.log
  if ! timeout 300 $FORK/.venv/bin/manim -qm --disable_caching -o "$S" smoke.py "$S" >"$log" 2>&1; then
    echo "FAIL  $S  -- render errored"
    grep -E "Error|Exception|ModuleNotFound|ImportError" "$log" | head -3 | sed 's/^/        /'
    rc=1; continue
  fi
  for N in 0 60 120 179; do
    ffmpeg -loglevel error -y -i "$VID/$S.mp4" -vf "select=eq(n\,$N)" \
           -vsync 0 -frames:v 1 "$OUT/${S}_f${N}.png" 2>/dev/null
  done
  same=0; diff=0
  for N in 0 60 120 179; do
    a=$(md5sum "$FORK/baseline/${S}_f${N}.png" 2>/dev/null | cut -d' ' -f1)
    b=$(md5sum "$OUT/${S}_f${N}.png" 2>/dev/null | cut -d' ' -f1)
    if [ "$a" = "$b" ]; then same=$((same+1)); else diff=$((diff+1)); fi
  done
  if [ $diff -eq 0 ]; then echo "OK    $S  4/4 frames bit-identical to baseline"
  else echo "DRIFT $S  $same/4 identical, $diff changed  (stills in $OUT)"; rc=1; fi
done
exit $rc
