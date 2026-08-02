"""CUT G1 — a legibility criterion that is not a person squinting at a still.

RESULT: IT DOES NOT WORK. Kept, with the measurements, because the negative is
the finding. Do not use these numbers as a threshold; see NOTES phase 11 and
`calibrate_legibility.py` for what was measured and why it fails.


Every threshold in cuts D, E1 and F1 was read by eye. That is not a complaint
about the readings — it is a complaint about their *resolution*. A finer slack
ladder does not help, because adjacent rungs get closer than the eye can
separate, so the honest move is to build a criterion first and only then run the
finer ladder.

The idea
--------
Every law in this project is a **symmetry operation**: some transform ``T`` that
the image should be invariant under.

    arm field      "every cell is identical"      -> translate by one lattice pitch
    2N-rosette     "these images are one image"   -> rotate by 2*wedge = 2*pi/N

(2*wedge, not wedge. Adjacent images are *mirrored*, so rotating by one wedge
maps an image onto its own reflection. Rotating by two lands like-on-like, and
that is the actual rotational symmetry of the figure.)

So legibility is one number for both:

    L = corr(I, T(I))          Pearson, over the valid overlap

``L = 1`` means the law holds exactly. As the deviation grows the images stop
landing on each other and ``L`` falls. The law's own period is baked into ``T``,
so ``L`` is already denominated the way cut F1's ``slack`` is — which is the
whole reason it might be comparable across laws with different periods.

Rosettes are measured on the polar unroll, where the rotation is a *circular*
shift along the angle axis and therefore has no edge effects at all. The arm
field is measured on the raw frame, where the translation does have an edge, so
only the overlap is compared.

Two alternatives are implemented for the case where autocorrelation does not
track the eye — see :func:`spectral_purity` and :func:`orientation_concentration`.
A metric that disagrees with the reading is worse than no metric; the point of
having alternatives is to be able to say "none of these tracked" with evidence.
"""

from __future__ import annotations

import numpy as np
from PIL import Image

__all__ = [
    "unroll_polar",
    "symmetry_correlation",
    "spectral_purity",
    "orientation_concentration",
]

CX, CY = 427.0, 240.0          # 854x480 frame centre
R0, R1 = 55.0, 195.0           # annulus that contains the rosette
NA, NR = 1440, 110             # 0.25 deg per angular sample


def unroll_polar(path, cx=CX, cy=CY, r0=R0, r1=R1, na=NA, nr=NR,
                 bilinear=True) -> np.ndarray:
    """Sample a frame on a polar grid: angle across, radius down.

    Bilinear by default. Nearest-neighbour sampling turned out to measure raster
    aliasing as if it were disorder: a perfect rosette scored only 0.75-0.82
    instead of ~1.0, because rotating a figure drawn on a pixel grid resamples
    its thin strokes differently. Bilinear lifts that to 0.89-0.96. It does not
    rescue the metric, but it removes one confound from the failure so the
    failure can be attributed to the right cause.
    """
    a = np.asarray(Image.open(path).convert("L"), dtype=np.float64)
    th = np.linspace(0.0, 2.0 * np.pi, na, endpoint=False)
    rr = np.linspace(r0, r1, nr)
    TH, RR = np.meshgrid(th, rr)
    x = cx + RR * np.cos(TH)
    y = cy + RR * np.sin(TH)
    H, W = a.shape
    if not bilinear:
        return a[np.clip(np.rint(y).astype(int), 0, H - 1),
                 np.clip(np.rint(x).astype(int), 0, W - 1)]
    x0 = np.floor(x).astype(int)
    y0 = np.floor(y).astype(int)
    fx, fy = x - x0, y - y0
    c = lambda i, m: np.clip(i, 0, m - 1)
    return (a[c(y0, H), c(x0, W)] * (1 - fx) * (1 - fy)
            + a[c(y0, H), c(x0 + 1, W)] * fx * (1 - fy)
            + a[c(y0 + 1, H), c(x0, W)] * (1 - fx) * fy
            + a[c(y0 + 1, H), c(x0 + 1, W)] * fx * fy)


def _pearson(u: np.ndarray, v: np.ndarray) -> float:
    u = u.ravel().astype(np.float64)
    v = v.ravel().astype(np.float64)
    u = u - u.mean()
    v = v - v.mean()
    d = np.sqrt((u * u).sum() * (v * v).sum())
    return float((u * v).sum() / d) if d > 0 else 0.0


def symmetry_correlation(img: np.ndarray, shift: int, circular: bool) -> float:
    """``corr(I, T(I))`` where ``T`` shifts by ``shift`` columns.

    ``circular=True`` for a polar unroll (angle wraps, so nothing is lost);
    ``False`` for a raw frame, where only the overlap is compared.
    """
    if circular:
        return _pearson(img, np.roll(img, shift, axis=1))
    if shift <= 0 or shift >= img.shape[1]:
        raise ValueError("shift out of range")
    return _pearson(img[:, shift:], img[:, :-shift])


def spectral_purity(img: np.ndarray, images_per_turn: int) -> float:
    """Alternative 1: how much of the angular spectrum sits on the law's own
    fundamental and its harmonics, versus everywhere else.

    A perfect rosette puts all its angular variation at multiples of
    ``images_per_turn``; disorder scatters power into the neighbouring bins. This
    is scale-free in a way autocorrelation is not, so it is the natural fallback
    if ``L`` turns out to be dominated by how much ink a scene happens to have.
    """
    prof = img.mean(axis=0)
    prof = prof - prof.mean()
    p = np.abs(np.fft.rfft(prof)) ** 2
    total = p[1:].sum()
    if total <= 0:
        return 0.0
    k = images_per_turn
    on = p[k::k].sum() if k < len(p) else 0.0
    return float(on / total)


def orientation_concentration(path, cx=CX, cy=CY) -> float:
    """Alternative 2, for the arm field only: how concentrated the local edge
    orientations are.

    The arm field's law is "every arm points the same way", which is a statement
    about an orientation *distribution*, not about a repeat. This measures it
    directly as the circular concentration of gradient orientation, doubled
    because a stroke has 180-degree symmetry.
    """
    a = np.asarray(Image.open(path).convert("L"), dtype=np.float64)
    gy, gx = np.gradient(a)
    mag = np.hypot(gx, gy)
    m = mag > mag.max() * 0.15          # edges only; the ground has no orientation
    if m.sum() < 10:
        return 0.0
    ang = 2.0 * np.arctan2(gy[m], gx[m])    # doubled: 180-deg symmetry
    w = mag[m]
    return float(np.abs((w * np.exp(1j * ang)).sum()) / w.sum())
