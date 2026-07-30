#!/usr/bin/env bash
# Extract fixed frames from a rendered mp4 and print their md5s.
# Purpose: detect BREAKAGE across cuts, not to score the look.
set -u
MP4="$1"; OUT="$2"; TAG="$3"
mkdir -p "$OUT"
for N in 0 60 120 179; do
  ffmpeg -loglevel error -y -i "$MP4" -vf "select=eq(n\,$N)" -vsync 0 -frames:v 1 "$OUT/${TAG}_f${N}.png"
done
md5sum "$OUT/${TAG}"_f*.png | sed "s|$OUT/||"
