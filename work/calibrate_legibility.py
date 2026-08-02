"""CUT G1 — calibrate the legibility metric against cut F1's eye readings.

The test is not "does the metric produce a curve". Any metric produces a curve.
The test is whether its knee lands where a person said the law stopped being
legible, on all four laws, using the numbers that already exist:

    arm field   period 180 deg     eye said 0.20-0.25
    rosette N=8   period 22.5 deg  eye said ~0.20
    rosette N=16  period 11.25 deg eye said ~0.15
    rosette N=32  period 5.625 deg eye said 0.15-0.20

If the knees do not land in that band, the metric is reported as failed and the
0.02 ladder does not get run. A metric that disagrees with the reading is worse
than no metric.
"""

from __future__ import annotations

import numpy as np

from legibility import (
    orientation_concentration,
    spectral_purity,
    symmetry_correlation,
    unroll_polar,
)

RUNGS = [0.00, 0.05, 0.10, 0.15, 0.20, 0.25, 0.35]
TAGS = ["00", "05", "10", "15", "20", "25", "35"]
BASE = "../baseline"

# Eye readings from cut F1, as (low, high) of the band the reader gave.
EYE = {
    "Arm": (0.20, 0.25),
    "R08": (0.175, 0.225),
    "R16": (0.125, 0.175),
    "R32": (0.15, 0.20),
}

NA = 1440  # angular samples in the unroll; a full turn


def arm_pitch_px() -> float:
    """The arm lattice pitch in pixels — the law's own translation."""
    import cut_d
    from manim import config

    config.pixel_width, config.pixel_height = 854, 480
    W = config.frame_width
    span = (W / 2 - 0.8) - (-W / 2 + 0.8)
    pitch_units = span / (cut_d.COLS - 1)
    return pitch_units * 854.0 / W


def shift_subpixel(img: np.ndarray, s: float) -> np.ndarray:
    """Linear-interpolated horizontal shift, so a non-integer lattice pitch does
    not get silently rounded into a different law."""
    i = int(np.floor(s))
    f = s - i
    a = np.roll(img, i, axis=1)
    b = np.roll(img, i + 1, axis=1)
    return a * (1 - f) + b * f


def knee(xs, ys, drop=0.5):
    """Where the curve has fallen `drop` of the way from its start to its end.

    Deliberately simple and stated up front: no fitting, no free parameters
    beyond `drop`, linear interpolation between the two rungs that bracket it.
    """
    y0, y1 = ys[0], min(ys)
    if y0 - y1 < 1e-9:
        return None
    target = y0 - drop * (y0 - y1)
    for i in range(1, len(ys)):
        if ys[i] <= target:
            x0, x1 = xs[i - 1], xs[i]
            a, b = ys[i - 1], ys[i]
            t = 0.0 if a == b else (a - target) / (a - b)
            return x0 + t * (x1 - x0)
    return None


def main():
    pitch = arm_pitch_px()
    print(f"arm lattice pitch = {pitch:.2f} px\n")

    results = {}

    # ---- rosettes: rotation by 2*wedge = 2*pi/N -------------------------
    for pre, n in (("R08", 8), ("R16", 16), ("R32", 32)):
        shift = NA // n          # 2*wedge in angular samples
        L, S = [], []
        for t in TAGS:
            u = unroll_polar(f"{BASE}/cutF1_{pre}{t}_f120.png")
            L.append(symmetry_correlation(u, shift, circular=True))
            S.append(spectral_purity(u, n))
        results[pre] = {"L": L, "S": S, "shift": shift}

    # ---- arm field: translation by one lattice pitch --------------------
    from PIL import Image

    L, O = [], []
    for t in TAGS:
        p = f"{BASE}/cutF1_Arm{t}_f120.png"
        a = np.asarray(Image.open(p).convert("L"), dtype=np.float64)
        # crop away the frame edges so the wrap-around of the subpixel shift
        # never compares an arm against empty margin
        a = a[40:440, 60:800]
        sh = shift_subpixel(a, pitch)
        m = int(np.ceil(pitch)) + 1
        from legibility import _pearson

        L.append(_pearson(a[:, m:], sh[:, m:]))
        O.append(orientation_concentration(p))
    results["Arm"] = {"L": L, "O": O}

    # ---- report ---------------------------------------------------------
    print(f"{'slack':>7}", end="")
    for k in ("Arm", "R08", "R16", "R32"):
        print(f"{k:>9}", end="")
    print("     <- L = corr(I, T(I))")
    for i, r in enumerate(RUNGS):
        print(f"{r:7.2f}", end="")
        for k in ("Arm", "R08", "R16", "R32"):
            print(f"{results[k]['L'][i]:9.4f}", end="")
        print()

    print()
    print(f"{'law':>6} {'eye band':>14} {'L knee@50%':>12} {'in band?':>9}")
    ok = True
    for k in ("Arm", "R08", "R16", "R32"):
        kn = knee(RUNGS, results[k]["L"])
        lo, hi = EYE[k]
        hit = kn is not None and lo <= kn <= hi
        ok &= bool(hit)
        kn_s = "none" if kn is None else f"{kn:.3f}"
        print(f"{k:>6} {f'{lo:.2f}-{hi:.2f}':>14} {kn_s:>12} {'YES' if hit else 'no':>9}")

    print()
    print("alternatives:")
    print(f"{'slack':>7}{'R08 spec':>10}{'R16 spec':>10}{'R32 spec':>10}{'Arm orient':>12}")
    for i, r in enumerate(RUNGS):
        print(f"{r:7.2f}{results['R08']['S'][i]:10.4f}{results['R16']['S'][i]:10.4f}"
              f"{results['R32']['S'][i]:10.4f}{results['Arm']['O'][i]:12.4f}")

    print()
    for k, key in (("R08", "S"), ("R16", "S"), ("R32", "S"), ("Arm", "O")):
        kn = knee(RUNGS, results[k][key])
        lo, hi = EYE[k]
        kn_s = "none" if kn is None else f"{kn:.3f}"
        hit = kn is not None and lo <= kn <= hi
        print(f"  alt {k:>4} knee {kn_s:>8}   eye {lo:.2f}-{hi:.2f}   {'YES' if hit else 'no'}")

    print()
    print("VERDICT (autocorrelation):", "CALIBRATES" if ok else "DOES NOT TRACK THE EYE")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
