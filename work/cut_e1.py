"""CUT E1 demo — geometry fold, with cut D's dial on the images.

    python -m manim -ql --fps 30 cut_e1.py E000    # a perfect 16-fold rosette
    python -m manim -ql --fps 30 cut_e1.py E020    # 20% disorder

One motif is authored inside a single wedge of ``pi/16``. It moves — its angular
position integrates per frame and is folded back into the wedge every frame, its
radius breathes with the track — and the fold emits 32 images of it, alternating
reflection, as ONE VMobject.

The law here is stronger than cut D's arm field. There, the claim was "144 arms
point the same way". Here it is "these 32 images are the same image", which a
viewer checks against 31 other copies simultaneously rather than against a
remembered average. The ladder tests whether that stronger law tolerates more
disorder before it stops being legible.

Ladder: E000, E001, E002, E005, E010, E020 — same seed throughout, so the same
images deviate and the dial only moves them further.
"""

import numpy as np
from manim import *

from deck import BONE, DIM, HOT, MARK, Features

FPS = 30
DURATION = 6.0
N_FOLD = 16
DISORDER_SEED = 23
SEED = 11
TRACK = None           # path to a features.json, or None for the synthetic track
SOUND = None           # path to the wav, for a muxed preview


def _features():
    return Features.load(TRACK, duration=max(DURATION, 45.0))


def _motif(wedge):
    """The authored wedge element, in polar, at th measured from the wedge's
    lower edge. Everything lives in [0, wedge] — that is the fundamental domain
    and the fold assumes it."""
    marks = []
    # a radial spine, off-centre in the wedge so the reflection is visible
    marks.append(("line", 1.05, 0.30 * wedge, 2.55, 0.30 * wedge, MARK, 2.0))
    # two cross-strokes at different radii — these are what make the seams read
    marks.append(("line", 1.70, 0.10 * wedge, 1.70, 0.78 * wedge, HOT, 2.4))
    marks.append(("line", 2.25, 0.16 * wedge, 2.25, 0.62 * wedge, BONE, 1.4))
    # a short arc near the rim
    marks.append(("arc", 2.95, 0.12 * wedge, 0.62 * wedge, MARK, 1.6))
    return marks


def _build_source(marks, r_scale, th_off, wedge):
    """Realise the motif at the element's current (r_scale, th_off) as a single
    VMobject. th_off is already folded into [0, wedge] by the caller."""
    vm = VMobject()
    first = True
    for m in marks:
        if m[0] == "line":
            _, r0, t0, r1, t1, col, w = m
            a0, a1 = t0 + th_off, t1 + th_off
            p0 = np.array([r0 * r_scale * np.cos(a0), r0 * r_scale * np.sin(a0), 0.0])
            p1 = np.array([r1 * r_scale * np.cos(a1), r1 * r_scale * np.sin(a1), 0.0])
            pts = Line(p0, p1).points
        else:
            _, r, ta, tb, col, w = m
            pts = ArcBetweenPoints(
                np.array([r * r_scale * np.cos(ta + th_off),
                          r * r_scale * np.sin(ta + th_off), 0.0]),
                np.array([r * r_scale * np.cos(tb + th_off),
                          r * r_scale * np.sin(tb + th_off), 0.0]),
                angle=0.35,
            ).points
        if first:
            vm.append_points(pts)
            first = False
        else:
            vm.start_new_path(pts[0])
            vm.append_points(pts[1:])
    return vm


class _Rosette(Scene):
    """Subclasses set DISORDER and MODE. Everything else is identical."""

    DISORDER = 0.0
    MODE = "fixed"
    # CUT F1. NFOLD lets one class serve N=8/16/32; SLACK denominates the dial in
    # the wedge instead of in a full turn.
    NFOLD = N_FOLD
    SLACK = None

    def construct(self):
        from manim.mobject.integrated_phase import IntegratedPhase
        from manim.mobject.kaleidoscope import Kaleidoscope, fold

        f = _features()
        wedge = np.pi / self.NFOLD
        marks = _motif(wedge)

        kal = (
            Kaleidoscope(self.NFOLD, slack=self.SLACK, disorder_mode=self.MODE,
                         disorder_seed=DISORDER_SEED)
            if self.SLACK is not None
            else Kaleidoscope(self.NFOLD, disorder=self.DISORDER,
                              disorder_mode=self.MODE,
                              disorder_seed=DISORDER_SEED)
        )
        kal.set_stroke(color=MARK, width=1.8, opacity=0.9)
        self.add(kal)

        # The element's own angular travel. Per frame, integrated, never
        # assigned — and folded into the wedge on read, not written back, so the
        # accumulator still knows how far it has actually gone.
        travel = IntegratedPhase(1, rate=wedge * 0.9 / FPS)

        state = {"n": 0}

        def step(group, dt):
            n = state["n"]
            t = n / FPS

            travel.advance(0.30 + 1.5 * f.movement(t))
            th = float(fold(travel.phase[0], wedge))

            r_scale = 0.72 + 0.20 * f.r(t)

            src = _build_source(marks, r_scale, th, wedge)
            kal.advance()          # the per-image deviation, one frame
            kal.refold(src.points)
            kal.set_stroke(color=MARK, width=1.8, opacity=0.9)

            state["n"] = n + 1

        kal.add_updater(step)
        self.wait(DURATION)
        kal.remove_updater(step)


class E000(_Rosette):
    DISORDER = 0.0


class E001(_Rosette):
    DISORDER = 0.01


class E002(_Rosette):
    DISORDER = 0.02


class E005(_Rosette):
    DISORDER = 0.05


class E010(_Rosette):
    DISORDER = 0.10


class E020(_Rosette):
    DISORDER = 0.20


# ── finer ladder: the rosette broke well below 0.01, so bracket underneath ──
class E0002(_Rosette):
    DISORDER = 0.002


class E0004(_Rosette):
    DISORDER = 0.004


class E0006(_Rosette):
    DISORDER = 0.006


class E0008(_Rosette):
    DISORDER = 0.008
