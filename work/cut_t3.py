"""CUT T3 — the slack ladder on a mark with NO rotational symmetry.

    python -m manim -ql --fps 30 cut_t3.py G20

Cut D's threshold was read on a field of ``Line`` marks and came with a
hypothesis, held loosely and never tested:

    "a `Line` has 180 deg symmetry, so orientation becomes uniform once the
    deviation range approaches 90 deg. Illegibility arriving at roughly half of
    that is consistent with the law dying when the spread reaches about half the
    symmetry period. Whether that generalises to marks with different symmetry
    is untested."

Every mark tested since — cut D, cut E1, cut F1, all four laws — has been a
``Line`` or a rosette image. A glyph is the clean probe, because a glyph has no
rotational symmetry at any order: its period is a full turn.

What the hypothesis predicts
----------------------------
The law here is the arm field's: *every mark points the same way*. Its period is
the mark's own symmetry period, because that is the angle at which "pointing the
same way" stops being distinguishable. So:

    Line  (180 deg symmetry)  period = pi    broke at 0.13 turns  = 0.26 slack
    glyph (360 deg symmetry)  period = tau   predicted ~0.26 turns

In SLACK — F1's denominator, a fraction of the law's own period — the prediction
is that the glyph field breaks in the **same 0.15-0.25 band** as F1's four laws,
because slack already divides out the period. In TURNS the prediction is that it
breaks at **twice** the Line's 0.13, because the period doubled.

That is the whole content of the test: slack threshold unchanged, turn threshold
doubled. If instead the glyph breaks at roughly the same number of TURNS as the
Line, the period denominator is not doing what F1 says it does for marks (as
opposed to for laws), and cut D's symmetry hypothesis is wrong rather than merely
untested.

Everything except the mark is held at cut D's values: same lattice, same
``DISORDER_SEED = 5``, same rate, same modulation, same frame indices, same
ladder rungs as F1. Only ``Line`` becomes a glyph and ``PERIOD`` becomes ``tau``.

The glyph
---------
``F``. Chosen for the absence of accidental symmetry, which is the one property
this test cannot tolerate in its mark:

* no rotational symmetry of any order — unlike ``o`` (continuous), ``H`` ``I``
  ``N`` ``S`` ``Z`` ``x`` (180 deg), ``+`` (90 deg);
* no mirror symmetry either, so a reflected ``F`` is also distinguishable —
  ``A`` ``T`` ``V`` ``M`` have a vertical axis and ``B`` ``C`` ``D`` ``E`` a
  horizontal one, and a mirror axis makes *some* misorientations read as correct;
* mass strongly off-centre about its own centroid, so orientation is
  unambiguous at small angular differences rather than only at large ones.

It is also the canonical orientation probe in the mental-rotation literature for
exactly these reasons. Verified numerically by :func:`symmetry_report` below
rather than asserted.
"""

from __future__ import annotations

import numpy as np
from manim import *

import glyphs
from deck import DIM, HOT, MARK, Features

FPS = 30
DURATION = 6.0
COLS, ROWS = 18, 8
N = COLS * ROWS
DISORDER_SEED = 5          # cut D's. held fixed across the whole ladder.
ARM = 0.30                 # cut D's arm length; the glyph is scaled to match
GLYPH = "F"
GLYPH_FONT = None          # default family; F is Latin and universally present

LADDER = (0.05, 0.10, 0.15, 0.20, 0.25, 0.35)   # F1's rungs, unchanged


def _features():
    return Features.load(None, duration=max(DURATION, 45.0))


def _sites():
    W, H = config.frame_width, config.frame_height
    xs = np.linspace(-W / 2 + 0.8, W / 2 - 0.8, COLS)
    ys = np.linspace(-H / 2 + 0.7, H / 2 - 0.7, ROWS)
    return np.array([[x, y, 0.0] for y in ys for x in xs])


# ---------------------------------------------------------------------------
# Is the mark actually asymmetric?  Measured, not assumed.
# ---------------------------------------------------------------------------
def symmetry_report(char: str = GLYPH, font: str | None = GLYPH_FONT) -> dict:
    """Self-overlap of the glyph's point cloud under rotation and reflection.

    A mark with k-fold rotational symmetry matches itself at ``360/k`` degrees.
    This resamples the outline to a fixed polyline, rotates it about the
    normalisation centre, and reports the mean nearest-neighbour distance to the
    unrotated cloud, normalised by RMS radius (which is 1 by construction). Small
    means "looks the same rotated"; the point of choosing F is that nothing but
    0 deg should be small.
    """
    pts = glyphs.glyph_points(char, font=font)
    poly = np.concatenate(glyphs.flatten(pts, per_curve=10))[:, :2]

    def mean_nn(a, b):
        d = np.linalg.norm(a[:, None, :] - b[None, :, :], axis=2)
        return float(d.min(axis=1).mean())

    out = {}
    for deg in (0, 45, 90, 120, 180, 240, 270):
        th = np.deg2rad(deg)
        R = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]])
        out[f"rot{deg}"] = round(mean_nn(poly @ R.T, poly), 4)
    out["mirror_x"] = round(mean_nn(poly * [1.0, -1.0], poly), 4)
    out["mirror_y"] = round(mean_nn(poly * [-1.0, 1.0], poly), 4)
    return out


# ---------------------------------------------------------------------------
# The field.  Cut D's _DisorderField with one substitution.
# ---------------------------------------------------------------------------
class _GlyphField(Scene):
    """The law: every mark points the same way. Period = a full turn.

    Structurally identical to ``cut_d._DisorderField`` — same sites, same single
    rate, same seed, same per-arm HOT colouring of the deviation (kept because
    the recorded Line thresholds were read from renders that had it, and
    removing it would make the ladders incomparable). The one change is that the
    mark is a glyph outline instead of a ``Line``, and PERIOD is tau instead of
    pi because the mark no longer maps onto itself at half a turn.
    """

    SLACK = 0.0
    MODE = "fixed"
    PERIOD = 2.0 * np.pi        # a glyph has NO rotational symmetry

    def construct(self):
        from manim.mobject.integrated_phase import Disorder, IntegratedPhase

        f = _features()
        pos = _sites()

        # The glyph, once, at construction. The Text object is gone before the
        # first frame — T2's rule, and the reason this is not a text piece.
        src = glyphs.glyph_points(GLYPH, font=GLYPH_FONT, norm="rms")
        polys = glyphs.flatten(src, per_curve=6)
        # Scale to cut D's arm: a Line of length ARM drawn from the site has RMS
        # radius ARM/sqrt(3) about its own centroid, so matching RMS radius makes
        # the glyph the same visual weight as the arm it replaces.
        scale = ARM / np.sqrt(3.0)
        polys = [p * scale for p in polys]

        lattice = VGroup(*[Dot(p, radius=0.022, color=DIM) for p in pos])
        self.add(lattice)

        marks = VGroup(*[
            VMobject(stroke_color=MARK, stroke_width=2.2, stroke_opacity=1.0)
            for _ in range(N)
        ])
        for m in marks:
            m.set_fill(opacity=0.0)
        self.add(marks)

        rate = TAU * 0.5 / FPS      # cut D's rate, per frame

        dis = Disorder(N, slack=self.SLACK, period=self.PERIOD,
                       mode=self.MODE, seed=DISORDER_SEED)
        ph = IntegratedPhase(N, rate=rate, disorder=dis)
        law = IntegratedPhase(N, rate=rate)

        state = {"n": 0}

        def step(group, dt):
            n = state["n"]
            t = n / FPS
            sc = 0.35 + 1.3 * f.movement(t)

            ph.advance(sc)
            law.advance(sc)

            angle = ph.wrapped()
            dev = np.abs(ph.phase - law.phase)
            hot = dev / dev.max() if dev.max() > 1e-12 else np.zeros(N)

            for i, m in enumerate(marks):
                a = float(angle[i])
                c, s = np.cos(a), np.sin(a)
                R = np.array([[c, -s], [s, c]])
                first = True
                for p in polys:
                    q = p @ R.T + pos[i, :2]
                    q3 = np.hstack([q, np.zeros((len(q), 1))])
                    if first:
                        m.set_points_as_corners(q3)
                        first = False
                    else:
                        m.start_new_path(q3[0])
                        m.add_points_as_corners(q3[1:])
                if hot[i] > 0.0:
                    m.set_stroke(color=interpolate_color(
                        ManimColor(MARK), ManimColor(HOT), float(hot[i])))

            state["n"] = n + 1

        marks.add_updater(step)
        self.wait(DURATION)
        marks.remove_updater(step)


def _name(s):
    return f"G{int(round(s * 100)):02d}"


_g = globals()
_g["G00"] = type("G00", (_GlyphField,), {"SLACK": 0.0})
for _s in LADDER:
    _g[_name(_s)] = type(_name(_s), (_GlyphField,), {"SLACK": _s})


if __name__ == "__main__":
    import json

    print(f"glyph {GLYPH!r} self-overlap (mean nearest-neighbour / RMS radius):")
    print(json.dumps(symmetry_report(), indent=2))
    print()
    print("ladder:", ["G00"] + [_name(s) for s in LADDER])
    print(f"PERIOD = tau = {2*np.pi:.4f} rad")
    for s in LADDER:
        print(f"  slack {s:.2f}  ->  max deviation "
              f"{s * 2*np.pi / (2*np.pi):.4f} turns = {s*360:.1f} deg")
