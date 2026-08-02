#!/usr/bin/env bash
# render_mathmusic26.sh -- "One Rung Per Revolution", full render.
#
# Run from ~/manimfork:   bash work/render_mathmusic26.sh
#
# Deliberately NOT a copy of the cut G2 driver line: that one opens with
# rm -f films/*.mp4, which will eat any finished render sitting beside it.
#
# Rewritten against the real cut B CLI.  `work/cut_b.py` takes its scene as two
# POSITIONAL arguments and sizes with --width/--height; it has no --scene,
# --features, --chunk, -r, --md5-frames or --no-encode.  The preflight needs a
# single chunk and a raw-md5 dump, neither of which cut B offers, so it runs
# through work/mm26_probe.py instead and cut B is left untouched.

set -euo pipefail

FORK=/home/onojk123/manimfork
PY=$FORK/.venv/bin/python
EXTRACT=/home/onojk123/manimexperiments/extract.py
WAV="/home/onojk123/Downloads/mathmusic26/One Rung Per Revolution.wav"
SCENE_FILE=work/mathmusic26.py
SCENE=OneRungPerRevolution
FEAT=work/features_mm26.json
# Its OWN directory, and that is load-bearing.  cut_b.py writes its per-chunk
# temporaries as .cutb_chunk_NNNN.mp4 NEXT TO --out and unlinks them after the
# concat, so two renders sharing an output directory silently eat each other's
# chunks -- which is how this run destroyed chunk 0 of the interrupted G2
# Figure render before the directory was split.  Leaving out `rm -f films/*.mp4`
# is not sufficient protection on its own.
OUT=work/films/mm26/mm26_OneRungPerRevolution
CHUNKS=8
WORKERS=8
FPS=30

cd "$FORK"
mkdir -p work/films/mm26 work/checks

# --------------------------------------------------------------------------
# 1. features.json  (ffmpeg + numpy only, same three timescales as always)
# --------------------------------------------------------------------------
if [ ! -f "$FEAT" ]; then
  echo "######## extract ########"
  "$PY" "$EXTRACT" "$WAV" "$FEAT" --fps "$FPS"
fi

# The frame count and the section boundaries both come from the FEATURES file,
# not from ffprobe on the wav.  They differ (187.80 vs 187.92 s -- extract.py
# floors to a whole frame), and the scene computes its sections from
# Features.duration, so anything that has to agree with the scene has to read
# the same number or every boundary lands ~4 frames out.
read -r DUR FRAMES < <("$PY" - "$FEAT" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
print(d["duration"], len(d["rms"]))
PY
)
echo "features: ${DUR}s, ${FRAMES} frames @ ${FPS}fps"

# --------------------------------------------------------------------------
# 2. PREFLIGHT: is --warm exact for THIS piece?
#
# E2 found horizon() sufficient and 2-4x conservative once a buffer fold is in
# the path, because the fold is lossy -- it throws away everything outside the
# wedge every frame, so history dies faster than the decay curve predicts.  But
# E2 tested the fold ALONE.  This piece also has a scale in the path, and plain
# scale ADVECTS without destroying, which is exactly what outlived its curve in
# the unfolded case.  So prove it on one chunk before trusting it on eight.
#
# If this passes, chunk cost drops from ~3.5x the frame count to ~1.0x.
# If it fails, drop --warm below and pay the 3.5x.  Do not skip this step.
# --------------------------------------------------------------------------
if [ ! -s work/checks/mm26_c3_exact.md5 ] || [ ! -s work/checks/mm26_c3_warm.md5 ]; then
  echo "######## warm-up preflight (chunk 3 of 8, exact vs warm) ########"
  "$PY" work/mm26_probe.py md5 --frames "$FRAMES" --chunks 8 --chunk 3 \
        --fps "$FPS" --width 1920 --height 1080 \
        -o work/checks/mm26_c3_exact.md5
  "$PY" work/mm26_probe.py md5 --frames "$FRAMES" --chunks 8 --chunk 3 \
        --fps "$FPS" --width 1920 --height 1080 --warm horizon \
        -o work/checks/mm26_c3_warm.md5
fi

if diff -q work/checks/mm26_c3_exact.md5 work/checks/mm26_c3_warm.md5 >/dev/null; then
  echo "warm-up is EXACT on chunk 3 -- using --warm horizon"
  WARM=(--warm horizon)
else
  # `|| true` is load-bearing under `set -euo pipefail`: diff exits 1 when the
  # files differ, pipefail propagates that through `| wc -l`, and a failing
  # command substitution in an assignment aborts the script -- so the FAILING
  # branch of the preflight would kill the driver before it rendered anything,
  # and silently, because the message it was about to print never gets printed.
  N_DIFF=$(diff -y --suppress-common-lines \
           work/checks/mm26_c3_exact.md5 work/checks/mm26_c3_warm.md5 | wc -l || true)
  echo "warm-up NOT exact ($N_DIFF frames differ) -- falling back to full replay"
  WARM=()
fi

# --------------------------------------------------------------------------
# 3. Render
# --------------------------------------------------------------------------
echo "######## $SCENE  ($CHUNKS chunks / $WORKERS workers) ########"
/usr/bin/time -v "$PY" work/cut_b.py "$SCENE_FILE" "$SCENE" \
  --frames "$FRAMES" --chunks "$CHUNKS" --workers "$WORKERS" \
  --fps "$FPS" --width 1920 --height 1080 "${WARM[@]}" \
  --out "${OUT}_silent.mp4" \
  2> work/checks/mm26_render.time

# --------------------------------------------------------------------------
# 4. Motion check -- NOT md5-identity.
#
# 322e723b: the chunked driver was rendering frozen scenes and --verify hid it,
# because identical frames md5 identical and the check passed on nothing moving.
# The fix landed, but the blind spot was in the SHAPE of the check, so this
# asserts the opposite property: consecutive frames must DIFFER.
# The bridge is an exception by design and is excluded by name below.
# --------------------------------------------------------------------------
echo "######## motion check ########"
"$PY" work/assert_motion.py "${OUT}_silent.mp4" \
      --duration "$DUR" --exclude bridge --min-changed-frac 0.985

# --------------------------------------------------------------------------
# 5. Mux the song back on, +faststart
# --------------------------------------------------------------------------
echo "######## mux ########"
ffmpeg -y -v error \
  -i "${OUT}_silent.mp4" -i "$WAV" \
  -map 0:v:0 -map 1:a:0 \
  -c:v copy -c:a aac -b:a 320k -shortest \
  -movflags +faststart \
  "${OUT}.mp4"

ffprobe -v error -show_entries format=duration,size \
        -show_entries stream=codec_name,width,height,nb_frames \
        -of default=noprint_wrappers=1 "${OUT}.mp4"
echo "done: ${OUT}.mp4"
