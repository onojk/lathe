"""CUT D demo — the disorder dial.

    python -m manim -ql --fps 30 cut_d.py D000    # the law, undisturbed
    python -m manim -ql --fps 30 cut_d.py D001    # 1% — Molnar's figure
    python -m manim -ql --fps 30 cut_d.py D020    # 20%

One field, one law: **every arm points the same way**. They share a single rate
and a single modulation, so at ``disorder = 0`` the lattice is perfectly uniform
and the rule is legible from any single frame — the whole field is one arrow
repeated. That is deliberate. A law you can read at a glance is the only kind
whose breaking you can also read at a glance.

The dial is the content. Same seed at every setting, so the same arms deviate the
same way and turning it up moves them further along deviations they already had,
rather than reshuffling who is odd. The ladder is therefore comparable frame for
frame: `D000`, `D001`, `D002`, `D005`, `D010`, `D020`.

``W*`` are the same ladder in ``wander`` mode. ``D001Trail`` is `D001` with cut A
feedback on, because a permanent 1% error is exactly the kind of thing a single
frame cannot show and a trail can.
"""

import numpy as np
from manim import *

from deck import BONE, DIM, HOT, MARK, Features

FPS = 30
DURATION = 6.0
COLS, ROWS = 18, 8
N = COLS * ROWS
SEED = 11              # the lattice's own seed
DISORDER_SEED = 5      # who is odd. held fixed across the whole ladder.
ARM = 0.30


def _features():
    return Features.load(None, duration=max(DURATION, 45.0))


def _sites():
    W, H = config.frame_width, config.frame_height
    xs = np.linspace(-W / 2 + 0.8, W / 2 - 0.8, COLS)
    ys = np.linspace(-H / 2 + 0.7, H / 2 - 0.7, ROWS)
    return np.array([[x, y, 0.0] for y in ys for x in xs])


class _DisorderField(Scene):
    """The law: every arm turns at the same rate, so every arm agrees.

    Subclasses set DISORDER and MODE. Nothing else differs between them — same
    seed, same rate, same track, same frame indices.
    """

    DISORDER = 0.0
    MODE = "fixed"
    # CUT F1. If SLACK is set it replaces DISORDER and is denominated in PERIOD.
    # The arm field's law is "every arm points the same way"; a Line has 180
    # degree symmetry, so its period is pi. Declared here, not inferred.
    SLACK = None
    PERIOD = np.pi

    def construct(self):
        from manim.mobject.integrated_phase import Disorder, IntegratedPhase

        f = _features()
        pos = _sites()

        # ONE rate for the whole population. Half a turn a second, per frame.
        rate = TAU * 0.5 / FPS

        lattice = VGroup(*[Dot(p, radius=0.022, color=DIM) for p in pos])
        self.add(lattice)

        arms = VGroup(*[
            Line(p, p + np.array([ARM, 0.0, 0.0]),
                 stroke_color=MARK, stroke_width=2.2)
            for p in pos
        ])
        self.add(arms)

        dis = (
            Disorder(N, slack=self.SLACK, period=self.PERIOD,
                     mode=self.MODE, seed=DISORDER_SEED)
            if self.SLACK is not None
            else Disorder(N, self.DISORDER, mode=self.MODE, seed=DISORDER_SEED)
        )
        ph = IntegratedPhase(N, rate=rate, disorder=dis)

        # The lawful phase, carried alongside so the deviation can be coloured.
        # It is a second accumulator, not a formula — same rules.
        law = IntegratedPhase(N, rate=rate)

        state = {"n": 0}

        def step(group, dt):
            # dt ignored. A frame is a frame.
            n = state["n"]
            t = n / FPS
            scale = 0.35 + 1.3 * f.movement(t)

            ph.advance(scale)
            law.advance(scale)

            angle = ph.wrapped()
            tip = pos + ARM * np.stack(
                [np.cos(angle), np.sin(angle), np.zeros(N)], axis=1)

            # How far each arm is from the law it belongs to, as a fraction of
            # the largest deviation in the field. The odd ones warm toward HOT so
            # the deviation is visible as itself and not only as a wrong angle.
            dev = np.abs(ph.phase - law.phase)
            hot = dev / dev.max() if dev.max() > 1e-12 else np.zeros(N)

            for i, a in enumerate(arms):
                a.put_start_and_end_on(pos[i], tip[i])
                if hot[i] > 0.0:
                    a.set_stroke(color=interpolate_color(
                        ManimColor(MARK), ManimColor(HOT), float(hot[i])))

            state["n"] = n + 1

        arms.add_updater(step)
        self.wait(DURATION)
        arms.remove_updater(step)


# ── the ladder: fixed offsets, a flawed lattice ────────────────────────────
class D000(_DisorderField):
    DISORDER = 0.0


class D001(_DisorderField):
    DISORDER = 0.01          # Molnar's 1% — 3.6 degrees at the worst arm


class D002(_DisorderField):
    DISORDER = 0.02


class D005(_DisorderField):
    DISORDER = 0.05


class D010(_DisorderField):
    DISORDER = 0.10


class D020(_DisorderField):
    DISORDER = 0.20


# ── the same ladder, wandering offsets, a breathing lattice ────────────────
class W001(_DisorderField):
    DISORDER, MODE = 0.01, "wander"


class W005(_DisorderField):
    DISORDER, MODE = 0.05, "wander"


class W020(_DisorderField):
    DISORDER, MODE = 0.20, "wander"


# ── 1% with cut A feedback: the deviation written down over time ───────────
class D001Trail(D001):
    # A permanent 1% error is invisible in one frame and unmistakable in a trail:
    # every arm smears along the arc it actually travelled, so an arm that is
    # always 3 degrees early smears 3 degrees early for six seconds. The trail is
    # the integral of the deviation, which is exactly the quantity a still cannot
    # show.
    clear_each_frame = False
    feedback_decay = 0.94
    feedback_scale = 1.0
    feedback_hue = 0.0


class W001Trail(W001):
    # The same trail over a breathing lattice. Because a wandering arm is correct
    # on average, its smear should close back on itself rather than sitting
    # permanently to one side — the difference between the two shapes, recorded.
    clear_each_frame = False
    feedback_decay = 0.94
    feedback_scale = 1.0
    feedback_hue = 0.0


# ── bracketing the threshold: where does the law stop being legible? ───────
class D013(_DisorderField):
    DISORDER = 0.13


class D016(_DisorderField):
    DISORDER = 0.16
