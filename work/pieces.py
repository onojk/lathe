"""
pieces.py — three pieces. No narration, no labels, no LaTeX, no reveal grammar.

    manim -qm -p pieces.py Toll
    manim -qm -p pieces.py CrankTower
    manim -qm -p pieces.py Wander

Every scene is ONE long self.wait() with updaters running underneath. That is
the whole trick: Manim's explainer smell comes from Create/Write/FadeIn beats
marching a viewer through a list. Continuous motion over a fixed duration reads
as a film instead.

To drive them from a real song:
    python extract.py ~/Downloads/mathmusic25/"The Tower Forgets Its Name.wav" features.json
then set TRACK = "features.json" below (and SOUND to the wav for a muxed preview).
"""

import math
import numpy as np
from manim import *

from deck import GROUND, DIM, MARK, HOT, BONE, RUST, Features, Clock, v2, blend

# --------------------------------------------------------------- config
TRACK = None          # path to features.json, or None for the synthetic track
SOUND = None          # path to the wav, or None
DURATION = 45.0       # seconds. raise once you like the look.

config.background_color = GROUND


def _features():
    return Features.load(TRACK, duration=DURATION)


# =====================================================================
# 1. TOLL
#     A field drifts right. Nothing draws the wall. Nothing draws the
#     buffer. You find out where they are because a flat edge assembles
#     itself out of arrivals and then a strip of nothing sits beyond it.
#     Every arrival costs one tick along the floor.
# =====================================================================
class Toll(Scene):
    ROWS = 46
    BUFFER = 1.15         # width of the band nothing enters
    SPAWN_PER_ONSET = 7

    def construct(self):
        f = _features()
        self.add_sound(SOUND) if SOUND else None

        W, H = config.frame_width, config.frame_height
        left, right = -W / 2, W / 2
        wall_x = right - 1.6
        floor_y = -H / 2 + 0.55

        row_h = (H - 1.6) / self.ROWS
        row_y = np.array([-H / 2 + 1.25 + (i + 0.5) * row_h for i in range(self.ROWS)])
        front = np.full(self.ROWS, wall_x - self.BUFFER)   # crust edge, per row

        mark_w = row_h * 0.86

        # the limit, drawn at almost nothing. it is not the subject; the crust is.
        self.add(Line([wall_x, -H / 2, 0], [wall_x, H / 2, 0],
                      stroke_color=RUST, stroke_width=1.2, stroke_opacity=0.28))

        moving = []       # dicts: mob, row, speed
        pool = VGroup()
        self.add(pool)

        tally = VGroup()
        self.add(tally)
        paid = [0]

        clock = Clock()
        rng = np.random.default_rng(11)

        def spawn(n, t):
            for _ in range(n):
                r = int(rng.integers(0, self.ROWS))
                m = Rectangle(width=mark_w, height=row_h * 0.72,
                              stroke_width=0, fill_color=MARK, fill_opacity=0.82)
                m.move_to([left - 0.4 - rng.random() * 2.0, row_y[r], 0])
                moving.append({"m": m, "r": r, "v": 1.6 + 3.4 * rng.random()})
                pool.add(m)

        def step(group, dt):
            t0, t = clock.tick(dt)
            hits = f.onsets_in(t0, t)
            if hits:
                spawn(self.SPAWN_PER_ONSET * hits, t)

            drive = 0.55 + 1.9 * f.r(t)          # the field's urgency
            for item in list(moving):
                m, r = item["m"], item["r"]
                x = m.get_x() + item["v"] * drive * dt
                stop = front[r] - mark_w / 2
                if x >= stop:
                    m.set_x(stop)
                    m.set_fill(BONE, opacity=0.95)
                    front[r] -= mark_w * 1.02
                    moving.remove(item)
                    paid[0] += 1
                    self._tick(tally, paid[0], left, floor_y, W)
                else:
                    m.set_x(x)

        pool.add_updater(step)
        spawn(60, 0.0)
        self.wait(DURATION)
        pool.remove_updater(step)

    def _tick(self, tally, n, left, y, W):
        # the toll ledger: one hairline per arrival, wrapping when it fills.
        per_row, pitch = 240, (W - 1.2) / 240
        i, row = (n - 1) % per_row, (n - 1) // per_row
        tally.add(Line([left + 0.6 + i * pitch, y + row * 0.16, 0],
                       [left + 0.6 + i * pitch, y + row * 0.16 + 0.11, 0],
                       stroke_color=blend(BONE, HOT, min(1.0, row / 6)),
                       stroke_width=1.1, stroke_opacity=0.75))


# =====================================================================
# 2. CRANKTOWER
#     One crank turns at tempo. Every full revolution lays a rung. The
#     rung's reach is the 2-adic valuation of its index — so the tower
#     builds its own self-similar skyline and nobody ever says why.
#     Phase is INTEGRATED, never signed, so a slowdown is a slowdown.
# =====================================================================
class CrankTower(Scene):
    RUNG_H = 0.30
    BASE_W = 0.42
    STEP_W = 0.52

    def construct(self):
        f = _features()
        self.add_sound(SOUND) if SOUND else None

        H = config.frame_height
        top_y = H / 2 - 1.5
        pivot = np.array([-4.4, -H / 2 + 1.5, 0.0])

        tower = VGroup()
        self.add(tower)

        arm = Line(pivot, pivot + RIGHT * 0.95,
                   stroke_color=HOT, stroke_width=2.4)
        hub = Dot(pivot, radius=0.055, color=HOT)
        self.add(arm, hub)

        clock = Clock()
        phase = [0.0]      # accumulated angle, radians. never assigned, only added.
        laid = [0]

        def step(group, dt):
            t0, t = clock.tick(dt)

            # 129 bpm-ish crank, breathing with the phrase, held down by the movement
            omega = TAU * (0.55 + 1.5 * f.r(t)) * (0.6 + 0.8 * f.phrase(t))
            phase[0] += omega * dt
            arm.put_start_and_end_on(
                pivot,
                pivot + np.array([math.cos(phase[0]), math.sin(phase[0]), 0]) * 0.95)

            want = int(phase[0] // TAU)
            while laid[0] < want:
                laid[0] += 1
                self._lay(tower, laid[0], top_y, f, t)

            # everything already built sinks, so the top never moves and the
            # tower has no top. old rungs cool toward the lattice colour.
            if laid[0]:
                tower.shift(DOWN * self.RUNG_H * (omega / TAU) * dt)
                for i, r in enumerate(tower):
                    u = np.clip((top_y - r.get_y()) / (H * 0.9), 0, 1)
                    r.set_stroke(opacity=float(0.9 * (1 - u) ** 1.6 + 0.05))

        tower.add_updater(step)
        self.wait(DURATION)
        tower.remove_updater(step)

    def _lay(self, tower, k, y, f, t):
        reach = self.BASE_W + self.STEP_W * v2(k)
        # the movement band slides the whole silhouette's register
        reach *= 0.75 + 0.7 * f.movement(t)
        deep = v2(k) >= 3
        rung = Line([-reach, y, 0], [reach, y, 0],
                    stroke_color=HOT if deep else MARK,
                    stroke_width=3.0 if deep else 1.7)
        tower.add(rung)
        if len(tower) > 260:
            tower.remove(tower[0])


# =====================================================================
# 3. WANDER
#     Everything is quantised. Everything hops on the beat, onto sites,
#     in a sweep that crosses the frame. One thing is not quantised, does
#     not hop, and is never on a site. It leaves.
# =====================================================================
class Wander(Scene):
    NX, NY = 34, 20
    HOPPERS = 130
    SWEEP = 0.55       # seconds for the hop to cross the whole population

    def construct(self):
        f = _features()
        self.add_sound(SOUND) if SOUND else None

        W, H = config.frame_width, config.frame_height
        xs = np.linspace(-W / 2 + 0.7, W / 2 - 0.7, self.NX)
        ys = np.linspace(-H / 2 + 0.6, H / 2 - 0.6, self.NY)

        lattice = VGroup(*[
            Dot([x, y, 0], radius=0.017, color=DIM, fill_opacity=0.85)
            for x in xs for y in ys])
        self.add(lattice)

        rng = np.random.default_rng(3)
        site = rng.integers([0, 0], [self.NX, self.NY], size=(self.HOPPERS, 2))
        rank = rng.random(self.HOPPERS)                    # staggers the sweep
        hoppers = VGroup(*[
            Dot([xs[a], ys[b], 0], radius=0.052, color=MARK, fill_opacity=0.9)
            for a, b in site])
        self.add(hoppers)

        # the one that is not on the lattice
        w = Dot(ORIGIN, radius=0.075, color=HOT, fill_opacity=1.0)
        trail = TracedPath(w.get_center, stroke_color=HOT,
                           stroke_width=2.2, dissipating_time=3.2)
        self.add(trail, w)

        clock = Clock()
        pending = []       # (fire_time, index)

        def step(group, dt):
            t0, t = clock.tick(dt)

            for _ in range(f.onsets_in(t0, t)):
                for i in range(self.HOPPERS):
                    pending.append((t + rank[i] * self.SWEEP, i))

            due = [p for p in pending if p[0] <= t]
            for p in due:
                pending.remove(p)
                i = p[1]
                d = rng.integers(0, 4)
                site[i, 0] = int(np.clip(site[i, 0] + (1 if d == 0 else -1 if d == 1 else 0), 0, self.NX - 1))
                site[i, 1] = int(np.clip(site[i, 1] + (1 if d == 2 else -1 if d == 3 else 0), 0, self.NY - 1))
                hoppers[i].move_to([xs[site[i, 0]], ys[site[i, 1]], 0])

            # incommensurate drift: never repeats, never lands on a site
            a = 0.9 + 2.4 * f.movement(t)
            w.move_to([
                (W / 2 - 0.9) * math.sin(0.31 * a * t + 0.7) * math.cos(0.117 * t),
                (H / 2 - 0.8) * math.sin(0.211 * a * t + 2.1),
                0])
            w.set_fill(opacity=0.55 + 0.45 * f.r(t))

        hoppers.add_updater(step)
        self.wait(DURATION)
        hoppers.remove_updater(step)
