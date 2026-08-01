"""CUT B driver — render a scene as addressable frame ranges.

    # whole thing, one worker
    python cut_b.py pieces.py CrankTower --seconds 6 --out tower.mp4

    # same output, four chunks, four processes
    python cut_b.py pieces.py CrankTower --seconds 6 --chunks 4 --workers 4 --out tower.mp4

    # prove those two are the same file, frame by frame, without trusting ffmpeg
    python cut_b.py pieces.py CrankTower --seconds 6 --chunks 4 --verify

``--verify`` renders the scene twice — once whole, once chunked — and compares
the md5 of every raw frame before any encoder touches it. That is the only
comparison worth making: two mp4s can differ byte-for-byte while showing
identical pixels, and can also be identical while the pixels are wrong.

Frames are the unit throughout. ``--seconds`` is a convenience that multiplies by
fps immediately and is never used again.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import multiprocessing as mp
import os
import subprocess
import sys
from pathlib import Path


def _load_scene_class(path: Path, name: str):
    """Import a scene file the way manim's CLI does — by path, with its own
    directory importable, so `from deck import ...` works."""
    path = path.resolve()
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[path.stem] = module
    spec.loader.exec_module(module)
    return getattr(module, name)


def _configure(fps: int, width: int, height: int) -> None:
    from manim import config

    config.frame_rate = fps
    config.pixel_width = width
    config.pixel_height = height


def render_chunk(
    scene_file: str,
    scene_name: str,
    n0: int,
    n1: int,
    total: int,
    fps: int,
    width: int,
    height: int,
    duration_override: float | None,
    out_path: str | None,
    warm: int | None = None,
) -> tuple[int, int, list[str]]:
    """Render frames [n0, n1). Returns (n0, captured, per-frame md5 list).

    Runs in its own process when workers > 1, which is why it takes only picklable
    arguments and imports manim itself rather than inheriting anything.
    """
    _configure(fps, width, height)
    from manim.scene.chunked import build, drive, plan_for

    scene_class = _load_scene_class(Path(scene_file), scene_name)

    if duration_override is not None:
        mod = sys.modules.get("pieces")
        if mod is not None:
            mod.DURATION = duration_override

    scene, wanted_seconds = build(scene_class)
    plan = plan_for(scene, n0, n1, fps=fps, warm=warm)

    proc = None
    if out_path:
        proc = subprocess.Popen(
            [
                "ffmpeg", "-v", "error", "-y",
                "-f", "rawvideo", "-pix_fmt", "rgba",
                "-s", f"{width}x{height}", "-r", str(fps),
                "-i", "pipe:0",
                "-an", "-vcodec", "libx264", "-crf", "18",
                "-pix_fmt", "yuv420p", out_path,
            ],
            stdin=subprocess.PIPE,
        )

    hashes: list[str] = []

    def on_frame(n: int, frame) -> None:
        buf = frame.tobytes()
        hashes.append(hashlib.md5(buf).hexdigest())
        if proc is not None:
            proc.stdin.write(buf)

    captured = drive(scene, plan, on_frame)

    if proc is not None:
        proc.stdin.close()
        proc.wait()

    return n0, captured, hashes


def _describe(plan_kind: str, n0: int, n1: int, step_only: int) -> str:
    warm = n0 - step_only
    return (
        f"  [{n0:5d}, {n1:5d})  step-only {step_only:5d}  "
        f"warm-composite {warm:5d}  capture {n1 - n0:5d}   {plan_kind}"
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("scene_file")
    ap.add_argument("scene_name")
    ap.add_argument("--frames", type=int, default=None)
    ap.add_argument("--seconds", type=float, default=None)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--width", type=int, default=854)
    ap.add_argument("--height", type=int, default=480)
    ap.add_argument("--chunks", type=int, default=1)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--out", default=None)
    ap.add_argument("--warm", default=None,
                    help="feedback warm-up frames: an integer, or 'horizon'. "
                         "Omit for an exact render (replays composition from "
                         "frame 0). Anything else trades exactness for speed "
                         "and should be checked with --verify.")
    ap.add_argument("--verify", action="store_true",
                    help="render whole AND chunked, compare every frame's md5")
    args = ap.parse_args()

    if args.frames is None and args.seconds is None:
        ap.error("give --frames or --seconds")
    total = args.frames if args.frames is not None else round(args.seconds * args.fps)
    duration_override = total / args.fps

    _configure(args.fps, args.width, args.height)
    from manim.scene.chunked import ChunkPlan, frame_range

    # Report the plan before doing any work, including which exactness regime
    # each chunk is in. Silence here would be the thing that hides an
    # approximation.
    from manim.camera.feedback import FeedbackParams
    from manim.scene.chunked import build

    probe, _ = build(_load_scene_class(Path(args.scene_file), args.scene_name))
    horizon = FeedbackParams.from_scene(probe).horizon()
    del probe

    warm = None
    if args.warm is not None:
        warm = horizon if args.warm == "horizon" else int(args.warm)
        if warm < 0:
            ap.error("--warm must be >= 0 or 'horizon'")

    ranges = list(frame_range(total, args.chunks))
    print(f"{args.scene_name}: {total} frames @ {args.fps}fps "
          f"({args.width}x{args.height}), feedback horizon = "
          f"{'none' if horizon == 0 else 'never forgets' if horizon < 0 else str(horizon) + ' frames'}")
    kinds = set()
    for n0, n1 in ranges:
        p = ChunkPlan(n0=n0, n1=n1, fps=args.fps, horizon=horizon, warm=warm)
        kinds.add(p.exactness())
        print(_describe(p.exactness(), n0, n1, p.step_only))

    if kinds - {"exact"}:
        if "bounded" in kinds:
            print("  NOTE: --warm is set, so the feedback buffer is "
                  "approximated. This render is NOT guaranteed exact.")
        total_warm = sum(
            ChunkPlan(n0=a, n1=b, fps=args.fps, horizon=horizon, warm=warm).warm_composite_frames
            for a, b in ranges
        )
        print(f"  redundant composited frames: {total_warm} "
              f"({total_warm / max(1, total):.2f}x the frame count)")

    tmp = Path(args.out).parent if args.out else Path(".")
    chunk_paths = [
        str(tmp / f".cutb_chunk_{i:04d}.mp4") for i in range(len(ranges))
    ] if args.out else [None] * len(ranges)

    jobs = [
        (args.scene_file, args.scene_name, n0, n1, total, args.fps,
         args.width, args.height, duration_override, chunk_paths[i], warm)
        for i, (n0, n1) in enumerate(ranges)
    ]

    if args.workers > 1 and len(jobs) > 1:
        with mp.get_context("spawn").Pool(args.workers) as pool:
            results = pool.starmap(render_chunk, jobs)
    else:
        results = [render_chunk(*j) for j in jobs]

    results.sort(key=lambda r: r[0])
    chunked_hashes = [h for _, _, hs in results for h in hs]

    if len(chunked_hashes) != total:
        print(f"FAIL: captured {len(chunked_hashes)} frames, expected {total}")
        return 1
    print(f"captured {len(chunked_hashes)} frames across {len(ranges)} chunk(s)")

    if args.out:
        listing = tmp / ".cutb_concat.txt"
        listing.write_text(
            "".join(f"file '{os.path.abspath(p)}'\n" for p in chunk_paths)
        )
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0",
             "-i", str(listing), "-c", "copy", args.out],
            check=True,
        )
        for p in chunk_paths:
            os.unlink(p)
        listing.unlink()
        print(f"wrote {args.out}")

    if args.verify:
        print("verifying: rendering whole for comparison...")
        _, _, whole = render_chunk(
            args.scene_file, args.scene_name, 0, total, total, args.fps,
            args.width, args.height, duration_override, None, None,
        )
        if whole == chunked_hashes:
            print(f"VERIFIED: all {total} frames byte-identical "
                  f"between whole and {args.chunks}-chunk render")
            return 0
        bad = [i for i, (a, b) in enumerate(zip(whole, chunked_hashes)) if a != b]
        print(f"MISMATCH: {len(bad)} of {total} frames differ")
        print(f"  first differing frame: {bad[0]}")
        print(f"  differing frames: {bad[:20]}{' ...' if len(bad) > 20 else ''}")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
