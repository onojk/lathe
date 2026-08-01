"""How wrong is a bounded warm-up, actually?

cut_b.py --verify answers "identical or not" with an md5. That is the right
question for a claim of exactness and the wrong question for everything else: a
single least-significant bit in one pixel fails it just as loudly as a completely
wrong frame. This measures the magnitude instead, so the bounded regime can be
described honestly rather than only failed.

    python cut_b_error.py cut_a.py WanderBurn --seconds 4 --chunks 4
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from cut_b import _configure, _load_scene_class


def frames_for(scene_file, scene_name, n0, n1, fps, w, h, duration):
    _configure(fps, w, h)
    from manim.scene.chunked import build, drive, plan_for

    cls = _load_scene_class(Path(scene_file), scene_name)
    import sys

    if "pieces" in sys.modules:
        sys.modules["pieces"].DURATION = duration
    scene, _ = build(cls)
    plan = plan_for(scene, n0, n1, fps=fps)
    out = {}
    drive(scene, plan, lambda n, f: out.__setitem__(n, f.copy()))
    return out, plan


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scene_file")
    ap.add_argument("scene_name")
    ap.add_argument("--seconds", type=float, default=4.0)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--width", type=int, default=854)
    ap.add_argument("--height", type=int, default=480)
    ap.add_argument("--chunks", type=int, default=4)
    a = ap.parse_args()

    total = round(a.seconds * a.fps)
    dur = total / a.fps

    _configure(a.fps, a.width, a.height)
    from manim.scene.chunked import ChunkPlan, frame_range

    whole, _ = frames_for(a.scene_file, a.scene_name, 0, total,
                          a.fps, a.width, a.height, dur)

    print(f"{a.scene_name}: {total} frames, {a.chunks} chunks")
    print(f"{'frame':>7} {'regime':>16} {'maxabs':>7} {'mean':>8} {'pixels>1':>9} {'pct':>7}")

    worst = 0
    for n0, n1 in frame_range(total, a.chunks):
        part, plan = frames_for(a.scene_file, a.scene_name, n0, n1,
                                a.fps, a.width, a.height, dur)
        regime = plan.exactness()
        for n in (n0, n1 - 1):
            d = np.abs(part[n].astype(np.int16) - whole[n].astype(np.int16))
            npx = int((d > 1).sum())
            worst = max(worst, int(d.max()))
            print(f"{n:7d} {regime:>16} {int(d.max()):7d} {d.mean():8.4f} "
                  f"{npx:9d} {100.0 * npx / d.size:6.3f}%")

    print()
    print(f"worst single-channel deviation anywhere: {worst}/255")
    if worst <= 1:
        print("=> within one 8-bit quantum. The bound holds; md5 fails on rounding only.")
    else:
        print("=> exceeds one quantum. The bound does NOT hold; warm-up is insufficient.")


if __name__ == "__main__":
    main()
