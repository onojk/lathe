"""How many warm-up frames does a chunk actually need?

horizon() says 53 for decay 0.90. Measurement says 53 is not enough. This sweeps
the warm-up length for one chunk start and reports the deviation from the whole
render at each, so the real requirement is a measured number rather than a
derived one.

    python cut_b_warmsweep.py cut_a.py WanderBurn --start 90 --seconds 4
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

from cut_b import _configure, _load_scene_class


def run(scene_file, scene_name, n0, n1, step_only, fps, w, h, duration):
    """Same as chunked.drive, but with step_only forced rather than derived."""
    _configure(fps, w, h)
    from manim.scene.chunked import build

    cls = _load_scene_class(Path(scene_file), scene_name)
    if "pieces" in sys.modules:
        sys.modules["pieces"].DURATION = duration
    scene, _ = build(cls)

    dt = 1.0 / fps
    out = {}
    for n in range(n1):
        if n:
            scene.update_mobjects(dt)
            scene.update_meshes(dt)
            scene.update_self(dt)
        if n < step_only:
            continue
        frame = scene.renderer.compose_frame(scene)
        if n >= n0:
            out[n] = frame.copy()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scene_file")
    ap.add_argument("scene_name")
    ap.add_argument("--start", type=int, default=90)
    ap.add_argument("--seconds", type=float, default=4.0)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--width", type=int, default=854)
    ap.add_argument("--height", type=int, default=480)
    a = ap.parse_args()

    total = round(a.seconds * a.fps)
    dur = total / a.fps
    n0, n1 = a.start, min(a.start + 4, total)

    truth = run(a.scene_file, a.scene_name, n0, n1, 0, a.fps, a.width, a.height, dur)

    _configure(a.fps, a.width, a.height)
    from manim.camera.feedback import FeedbackParams
    from manim.scene.chunked import build

    probe, _ = build(_load_scene_class(Path(a.scene_file), a.scene_name))
    horizon = FeedbackParams.from_scene(probe).horizon()
    del probe

    print(f"{a.scene_name}: chunk starts at frame {n0}, horizon() says {horizon}")
    print(f"{'warm':>6} {'step_only':>10} {'maxabs':>7} {'mean':>9} {'exact?':>7}")

    for warm in sorted({horizon, horizon * 2, horizon * 3, n0 - 1, n0}):
        if warm < 0 or warm > n0:
            continue
        step_only = n0 - warm
        got = run(a.scene_file, a.scene_name, n0, n1, step_only,
                  a.fps, a.width, a.height, dur)
        d = np.abs(got[n0].astype(np.int16) - truth[n0].astype(np.int16))
        print(f"{warm:6d} {step_only:10d} {int(d.max()):7d} {d.mean():9.5f} "
              f"{'YES' if d.max() == 0 else 'no':>7}")


if __name__ == "__main__":
    main()
