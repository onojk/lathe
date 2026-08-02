#!/usr/bin/env python3
"""assert_motion.py -- the check --verify could not make.

--verify md5s raw frames and compares them against a reference. A frozen scene
passes that trivially: every frame is identical, so every md5 matches, so eight
workers turning nothing reports clean. That was 322e723b.

This asserts the opposite property. Consecutive frames must DIFFER -- but that
alone is not the right test either, and T5 is what showed it. A film that opens
on bare ground before its first mark, or ends on bare ground after its last, has
runs of identical frames that are not a freeze at all: there is simply nothing
drawn. T5 was flagged FROZEN twice for exactly that, once at each end, and both
flags were right about the pixels and wrong about the film.

Excluding those stretches by section name is what the previous version did, and
it is the wrong fix -- it hard-codes one film's structure into a general check,
and it would hide a real freeze that happened to fall inside a named section.

So the test is now INK-AWARE:

    a frame passes if it DIFFERS from its predecessor, OR it is BARE GROUND.

A bare frame may repeat forever; it is empty, not frozen. A frame that HAS ink
and does not change is a freeze wherever it occurs, in any section, and is
reported with its time and duration. That closes the blind spot from both sides
without knowing anything about the piece.

  python work/assert_motion.py film.mp4 --duration 177.53
"""

import argparse
import hashlib
import itertools
import subprocess
import sys

import numpy as np

# Sections are for REPORTING only now -- they localise a freeze, they never
# decide whether one counts.
SECTION_FRACS = [
    ("verse1", 0.00), ("chorus1", 0.12), ("verse2", 0.22), ("chorus2", 0.36),
    ("bridge", 0.46), ("verse3", 0.62), ("outro", 0.82),
]


def sections(duration):
    return [(n, f * duration) for n, f in SECTION_FRACS]


def section_at(secs, t):
    cur = secs[0][0]
    for name, t0 in secs:
        if t >= t0:
            cur = name
        else:
            break
    return cur


def frames(path, w, h):
    """Decode to raw gray, yielding (index, md5, ink_pixel_count).

    Gray is enough for both jobs: a frozen scene is frozen in every channel, and
    ground is the darkest thing in these films by construction, so ink separates
    from it on luma alone.
    """
    cmd = ["ffmpeg", "-v", "error", "-i", path,
           "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}", "-"]
    n = w * h
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, bufsize=n * 4)
    i = 0
    while True:
        buf = p.stdout.read(n)
        if len(buf) < n:
            break
        a = np.frombuffer(buf, dtype=np.uint8)
        # The ground value is whatever the frame is mostly made of, taken PER
        # FRAME rather than assumed -- an encoder that shifts #07090b to #06070a,
        # which h264 at yuv420p does, must not break the test.
        mode = int(np.bincount(a, minlength=256).argmax())
        ink = int(np.count_nonzero(np.abs(a.astype(np.int16) - mode) > 2))
        yield i, hashlib.md5(buf).hexdigest(), ink
        i += 1
    p.stdout.close()
    p.wait()


def probe(path):
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,r_frame_rate",
        "-of", "csv=p=0", path]).decode().strip().split(",")
    w, h = int(out[0]), int(out[1])
    num, den = out[2].split("/")
    return w, h, float(num) / float(den)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("film")
    ap.add_argument("--duration", type=float, required=True)
    ap.add_argument("--min-changed-frac", type=float, default=0.985,
                    help="of the INKED frames in a section, the fraction that "
                         "must differ from their predecessor")
    ap.add_argument("--empty-frac", type=float, default=0.0005,
                    help="a frame with fewer than this fraction of pixels off "
                         "the modal value counts as bare ground")
    ap.add_argument("--exclude", action="append", default=[],
                    help="accepted for compatibility and IGNORED; ink-awareness "
                         "supersedes excluding sections by name")
    a = ap.parse_args()

    w, h, fps = probe(a.film)
    secs = sections(a.duration)
    ink_thresh = a.empty_frac * w * h

    prev_hash = None
    per = {}
    frozen, empty = [], []
    total = n_empty = 0

    for i, hsh, ink in frames(a.film, w, h):
        t = i / fps
        name = section_at(secs, t)
        d = per.setdefault(name, [0, 0, 0])      # inked pairs, changed, bare
        is_empty = ink < ink_thresh
        if is_empty:
            n_empty += 1
            empty.append(i)
            d[2] += 1
        if prev_hash is not None:
            total += 1
            if not is_empty:
                d[0] += 1
                if hsh == prev_hash:
                    frozen.append(i)
                else:
                    d[1] += 1
        prev_hash = hsh

    if total == 0:
        print("FAIL: no frames decoded", file=sys.stderr)
        return 2

    def runs_of(xs):
        out = []
        for _, g in itertools.groupby(enumerate(xs), lambda x: x[1] - x[0]):
            g = [x[1] for x in g]
            out.append((g[0], g[-1]))
        return sorted(out, key=lambda r: -(r[1] - r[0]))

    print(f"{total + 1} frames, {w}x{h} @ {fps:g}   "
          f"({n_empty} bare-ground frames, {n_empty / (total + 1) * 100:.1f}%)")
    if a.exclude:
        print(f"  note: --exclude {a.exclude} ignored — the check is ink-aware")

    ok = True
    for name, (inked, changed, bare) in per.items():
        if inked == 0:
            print(f"  {name:8s} {bare:5d} frames  all bare ground  (empty, fine)")
            continue
        frac = changed / inked
        flag = ""
        if frac < a.min_changed_frac:
            flag = "  <-- FROZEN (inked frames not changing)"
            ok = False
        extra = f"  +{bare} bare" if bare else ""
        print(f"  {name:8s} {inked:5d} inked  {frac * 100:6.2f}% changed"
              f"{extra}{flag}")

    if frozen:
        rs = runs_of(frozen)
        print(f"  {len(frozen)} INKED frames repeated, in {len(rs)} run(s):")
        for s, e in rs[:5]:
            print(f"    frames {s}-{e} ({e - s + 1}) "
                  f"t={s / fps:.2f}-{e / fps:.2f}s")
    if empty:
        rs = runs_of(empty)
        print("  bare-ground runs (allowed): "
              + ", ".join(f"{s / fps:.2f}-{e / fps:.2f}s" for s, e in rs[:4]))

    print("MOTION OK" if ok else "MOTION FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
