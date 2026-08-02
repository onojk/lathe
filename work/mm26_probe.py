#!/usr/bin/env python3
"""Raw-frame probe and warm-up preflight for mathmusic26.

`work/cut_b.py` is the cut B driver and is left alone: it takes a whole render
or a whole chunked render, and it has no way to render ONE chunk or to dump the
raw md5s to a file.  Both are needed here -- the preflight compares chunk 3 of 8
rendered exactly against the same chunk rendered `--warm`, and every colour
claim about the ground has to be made on the buffer BEFORE the encoder, because
h264 at yuv420p moves #07090b to #06070a all by itself.

    # per-frame md5 of one chunk, exact
    python work/mm26_probe.py md5 --frames 5634 --chunks 8 --chunk 3 -o a.md5

    # same chunk, warm-up bounded at horizon()
    python work/mm26_probe.py md5 --frames 5634 --chunks 8 --chunk 3 --warm horizon -o b.md5

    # raw PNGs, no encoder in the path
    python work/mm26_probe.py dump --frames 240 --at 60,150,239 -o work/checks/raw
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import sys
from pathlib import Path

SCENE_FILE = Path(__file__).with_name("mathmusic26.py")
SCENE_NAME = "OneRungPerRevolution"


def load_scene_class():
    sys.path.insert(0, str(SCENE_FILE.parent))
    spec = importlib.util.spec_from_file_location(SCENE_FILE.stem, SCENE_FILE)
    module = importlib.util.module_from_spec(spec)
    sys.modules[SCENE_FILE.stem] = module
    spec.loader.exec_module(module)
    return getattr(module, SCENE_NAME)


def configure(fps, width, height):
    from manim import config

    config.frame_rate = fps
    config.pixel_width = width
    config.pixel_height = height


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["md5", "dump"])
    ap.add_argument("--frames", type=int, required=True)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--height", type=int, default=1080)
    ap.add_argument("--chunks", type=int, default=1)
    ap.add_argument("--chunk", type=int, default=0)
    ap.add_argument("--warm", default=None)
    ap.add_argument("--at", default=None, help="dump mode: comma-separated frame indices")
    ap.add_argument("-o", "--out", required=True)
    a = ap.parse_args()

    configure(a.fps, a.width, a.height)
    from manim.camera.feedback import FeedbackParams
    from manim.scene.chunked import ChunkPlan, build, drive, frame_range

    cls = load_scene_class()
    ranges = list(frame_range(a.frames, a.chunks))
    n0, n1 = ranges[a.chunk]

    scene, _ = build(cls)
    horizon = FeedbackParams.from_scene(scene).horizon()
    warm = None
    if a.warm is not None:
        warm = horizon if a.warm == "horizon" else int(a.warm)

    plan = ChunkPlan(n0=n0, n1=n1, fps=a.fps, horizon=horizon, warm=warm)
    print(f"chunk {a.chunk}/{a.chunks}  frames [{n0}, {n1})  horizon {horizon}  "
          f"warm {warm}  step-only {plan.step_only}  "
          f"warm-composite {plan.warm_composite_frames}  {plan.exactness()}",
          file=sys.stderr)

    if a.mode == "md5":
        lines = []

        def on_frame(n, frame):
            lines.append(f"{n:07d} {hashlib.md5(frame.tobytes()).hexdigest()}")

        drive(scene, plan, on_frame)
        Path(a.out).write_text("\n".join(lines) + "\n")
        print(f"wrote {len(lines)} md5s to {a.out}", file=sys.stderr)
        return 0

    import numpy as np
    from PIL import Image

    want = {int(x) for x in a.at.split(",")} if a.at else {n1 - 1}
    outdir = Path(a.out)
    outdir.mkdir(parents=True, exist_ok=True)

    def on_frame(n, frame):
        if n in want:
            arr = np.asarray(frame)
            np.save(outdir / f"raw_{n:07d}.npy", arr)
            Image.fromarray(arr[..., :3]).save(outdir / f"raw_{n:07d}.png")

    drive(scene, plan, on_frame)
    print(f"dumped {sorted(want)} to {outdir}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
