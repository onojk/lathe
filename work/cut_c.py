"""CUT C demo — per-object integrated phase, and what it looks like when you
get it wrong.

    python -m manim -ql --fps 30 cut_c.py PhaseField
    python -m manim -ql --fps 30 cut_c.py PhaseFieldSigned

Both scenes are the same field of arms driven by the same seeded rates and the
same track. The only difference is one line:

    PhaseField        ph.advance(scale)          phase += rate*scale, per frame
    PhaseFieldSigned  phase = rate * scale * t   phase computed from t

They look identical while the rate is steady. They stop looking identical the
instant it changes, which is the whole argument for cut C: the integrated field
slows down, and the signed field *jumps* — every arm snaps to wherever
``rate*scale*t`` says it should be, which is somewhere it has never been. Watch
the two stills at the same frame index.

``Teleport`` isolates the same failure to a single arm with a hard rate change,
for when the field is too busy to read.
"""

import numpy as np
from manim import *

from deck import BONE, DIM, HOT, MARK, Features, v2

FPS = 30
DURATION = 6.0
N = 96                 # arms
COLS, ROWS = 16, 6
SEED = 19


def _features():
    return Features.load(None, duration=max(DURATION, 45.0))


def _layout():
    W, H = config.frame_width, config.frame_height
    xs = np.linspace(-W / 2 + 0.9, W / 2 - 0.9, COLS)
    ys = np.linspace(-H / 2 + 0.9, H / 2 - 0.9, ROWS)
    return np.array([[x, y, 0.0] for y in ys for x in xs][:N])


def _rates(n):
    """Per-frame rates, seeded. Spread over roughly one to five turns per
    second at 30fps, so the field visibly shears rather than moving as a block.
    Written per frame because that is the contract — the /FPS is here, once, and
    nowhere else."""
    rng = np.random.default_rng(SEED)
    turns_per_second = 1.0 + 4.0 * rng.random(n)
    return TAU * turns_per_second / FPS


class _Field(Scene):
    """Shared construction. Subclasses supply how phase gets to the arms."""

    SIGNED = False

    def construct(self):
        f = _features()
        pos = _layout()
        rates = _rates(N)
        arm_len = 0.34

        base = VGroup(*[Dot(p, radius=0.028, color=DIM) for p in pos])
        self.add(base)

        arms = VGroup(*[
            Line(p, p + np.array([arm_len, 0.0, 0.0]),
                 stroke_color=MARK, stroke_width=2.0)
            for p in pos
        ])
        self.add(arms)

        # one tick per completed turn, per arm — the ruler sequence again, but
        # now each arm keeps its own count instead of sharing the tower's.
        ticks = VGroup()
        self.add(ticks)

        from manim.mobject.integrated_phase import IntegratedPhase

        ph = IntegratedPhase(N, rate=rates, seed=SEED)
        start = ph.phase.copy()
        done = ph.completed()
        state = {"n": 0, "done": done}

        def step(group, dt):
            # dt is deliberately ignored. A frame is a frame.
            n = state["n"]
            t = n / FPS

            # The rate modulation. Deep in the movement band the field nearly
            # stops; this is the moment the two scenes stop agreeing.
            scale = 0.06 + 1.6 * f.movement(t) ** 2

            if self.SIGNED:
                # THE WRONG WAY, kept runnable so the failure is visible rather
                # than described. Position from a closed form in t: correct only
                # while `scale` is constant, and it is never constant.
                angle = start + rates * scale * n
            else:
                ph.advance(scale)
                angle = ph.wrapped()

            tip = pos + arm_len * np.stack(
                [np.cos(angle), np.sin(angle), np.zeros(N)], axis=1
            )
            for i, a in enumerate(arms):
                a.put_start_and_end_on(pos[i], tip[i])

            if not self.SIGNED:
                turned = ph.completed(since=state["done"])
                if turned.any():
                    for i in np.flatnonzero(turned):
                        self._tick(ticks, pos[i], int(ph.completed()[i]), arm_len)
                    state["done"] = ph.completed()

            state["n"] = n + 1

        arms.add_updater(step)
        self.wait(DURATION)
        arms.remove_updater(step)

    def _tick(self, ticks, p, k, arm_len):
        """A mark per completed turn, reaching by the 2-adic valuation of that
        arm's own turn count. Every arm builds its own little ruler."""
        reach = 0.06 + 0.05 * v2(k)
        deep = v2(k) >= 3
        ticks.add(Line(
            p + np.array([0.0, -arm_len - 0.05, 0.0]),
            p + np.array([0.0, -arm_len - 0.05 - reach, 0.0]),
            stroke_color=HOT if deep else BONE,
            stroke_width=2.0 if deep else 1.0,
            stroke_opacity=0.8,
        ))
        if len(ticks) > 900:
            ticks.remove(ticks[0])


class PhaseField(_Field):
    SIGNED = False


class PhaseFieldSigned(_Field):
    SIGNED = True


class Teleport(Scene):
    """One arm, one hard rate change, both conventions side by side.

    The upper arm integrates; the lower one is signed. At frame 60 the rate is
    cut to a fifth. The upper arm keeps turning from where it was, more slowly.
    The lower arm jumps — and jumps *backwards*, because a fifth of the rate
    times the same elapsed frame count is a smaller angle than it had already
    reached. Nothing about the piece asked for a jump; the closed form put it
    there.
    """

    def construct(self):
        from manim.mobject.integrated_phase import IntegratedPhase

        rate = TAU * 2.0 / FPS          # two turns a second, per frame
        up = np.array([-1.6, 1.2, 0.0])
        dn = np.array([-1.6, -1.2, 0.0])
        L = 1.5

        a_int = Line(up, up + RIGHT * L, stroke_color=HOT, stroke_width=4.0)
        a_sgn = Line(dn, dn + RIGHT * L, stroke_color=MARK, stroke_width=4.0)
        self.add(Dot(up, radius=0.05, color=DIM), Dot(dn, radius=0.05, color=DIM))
        self.add(a_int, a_sgn)

        trail_i = TracedPath(lambda: a_int.get_end(), stroke_color=HOT,
                             stroke_width=2.0, dissipating_time=2.5)
        trail_s = TracedPath(lambda: a_sgn.get_end(), stroke_color=MARK,
                             stroke_width=2.0, dissipating_time=2.5)
        self.add(trail_i, trail_s)

        ph = IntegratedPhase(1, rate=rate)
        state = {"n": 0}

        def step(group, dt):
            n = state["n"]
            scale = 1.0 if n < 60 else 0.2      # the rate change

            ph.advance(scale)
            ai = float(ph.wrapped()[0])

            # signed: angle is a function of the *current* rate and elapsed time
            asg = rate * scale * n

            a_int.put_start_and_end_on(
                up, up + L * np.array([np.cos(ai), np.sin(ai), 0.0]))
            a_sgn.put_start_and_end_on(
                dn, dn + L * np.array([np.cos(asg), np.sin(asg), 0.0]))
            state["n"] = n + 1

        a_int.add_updater(step)
        self.wait(DURATION)
        a_int.remove_updater(step)
