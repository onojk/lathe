"""CUT T5 — "One Rung Per Revolution", the glyph cut. Song length.

    python work/cut_b.py work/cut_t5.py OneRungGlyph --frames 5634 \
        --chunks 1 --workers 1 --fps 30 --width 1920 --height 1080 \
        --out work/films/t5/t5_silent.mp4

T4a's approved shape — a glyph's outlines mirrored into a folded annulus, teal on
near-black, counters reading as nested rectangles — carried to the whole song and
given layers, colour and a filled centre. This replaces the mm26 first cut and D1
as the music video.

The centre, filled but quieter
------------------------------
The empty centre was doing compositional work: the piece reads as a *ring*
because of the void. Filling it with more of the same would flatten it into
allover texture, which is E3's mud arriving through a new door. So the rings get
quieter inward — smaller, fainter, and depositing less — and a true void is kept
at the very centre.

Placement is the choreographer's own solve, not a new one
(``superanimator/choreograph.py``)::

    rad  = (u ** centre_crowd) * R
    t    = (rad / R) ** size_gradient          #  == u ** (centre_crowd*size_gradient)
    frac = size_min + (size_max - size_min) * t

with his defaults ``centre_crowd = 1.5``, ``size_gradient = 1.1``. His comment is
the reason it is the right solve here: *"u**0.5 is uniform over the disc; a
larger exponent crowds the centre... and size grows with radius, so they get
SMALL toward the middle too. Together those give fine detail at the core opening
out into large forms at the rim, which is how a mandala is built."* The innermost
ring's inner edge is held above his ``band_min = 0.18`` of R, which is his own
convention for the void.

One thing his solve cannot give, stated rather than faked: **"shorter memory"
cannot be per-layer.** Decay is a property of the single feedback buffer and the
buffer is the whole frame. What a layer *can* control is how much it deposits per
frame, so the inward quieting is done with stroke opacity — which changes the
level a redrawn mark converges to, ``a/(1-(1-a)d)``, and therefore how long it
takes to read as solid. That is an opacity effect wearing a memory costume, and
it is worth knowing which it actually is.

Layers, and the envelope arithmetic
-----------------------------------
The buffer fold M=7 applies to the whole frame, so every geometry layer beats
against it separately. Geometry period is ``180/N`` degrees; the buffer's image
period is ``360/2M = 25.714`` degrees.

===== ======  ========  ==========================================
  N   images   period    against the buffer
===== ======  ========  ==========================================
  6      12    30.000    envelope 180 deg  (6 geometry x 7 buffer)
  7      14    25.714    MATCHED, 1x1 — agrees with the history
  5      10    36.000    envelope 180 deg  (5 geometry x 7 buffer)
===== ======  ========  ==========================================

Pairwise between layers: 6-7, 6-5 and 7-5 all close at **180 degrees**. So every
pair in the piece shares one 2-fold envelope, which is the shape F2 measured as
the most legible beat. (The general fact: any ``N`` coprime to 7 closes at 180
against M=7, and ``N=7`` is the only matched one. That is why the third layer is
N=5 and not, say, N=14.)

Colour
------
Palette only. Outer MARK, middle BONE, inner HOT, ground GROUND. ``feedback_hue``
is on, and cut A's fix is what makes it safe: the fork rotates the *difference
from the ground* rather than absolute RGB, so the ground is a fixed point by
construction and cannot drift off the background the way it did before the
CrankTowerBloom fringe was found. Fresh marks stay palette-true; only the
accumulated history ages.

**What the hue knob actually does, and why the film-length number is a red
herring.** The rotation is applied to the buffer once per frame, so what a viewer
sees is the hue *difference across the memory* — rate times horizon — not rate
times film length. Nothing survives 5634 frames to be rotated by the film-length
integral. Both numbers are reported by :func:`hue_report`; the one that means
something is the per-memory travel.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from manim import VMobject, config
from manim.camera.feedback import FeedbackParams
from manim.mobject.kaleidoscope import Kaleidoscope
from manim.scene.chunked import ChunkedScene

import glyphs
from deck import BONE, Clock, Features, GROUND, HOT, MARK

config.background_color = GROUND

FPS = 30
# Resolved against THIS FILE, not the cwd. `cut_b.py` runs from the repo root and
# a bare probe runs from work/, so a relative path silently means two different
# files -- and `Features.load` FALLS BACK TO A SYNTHETIC 45 s TRACK when the path
# does not exist rather than raising. That fallback is a good default for a demo
# and a trap for a music video: it rendered 198 onsets instead of 650 and bunched
# every outline arrival into the first 36 seconds, with no error anywhere.
FEATURES = str(Path(__file__).with_name("features_mm26.json"))


def _features() -> "Features":
    if not Path(FEATURES).exists():
        raise FileNotFoundError(
            f"{FEATURES} is missing. Features.load would silently synthesise a "
            f"45 s stand-in track instead of failing, so this piece refuses. "
            f"Run: .venv/bin/python ~/manimexperiments/extract.py "
            f"'<wav>' work/features_mm26.json --fps 30"
        )
    f = Features.load(FEATURES)
    if abs(f.duration - 187.8) > 1.0:
        raise ValueError(f"unexpected track duration {f.duration}")
    return f

# --- the choreographer's solve, his defaults ------------------------------
R = 2.55                 # outer ring radius; matches the approved T4a look
CENTRE_CROWD = 1.5       # choreograph.py --centre-crowd
SIZE_GRADIENT = 1.1      # choreograph.py --size-gradient
SIZE_MIN, SIZE_MAX = 0.32, 1.15
BAND_MIN = 0.18          # choreograph.py --band-min; the void

# --- the decay ramp, unchanged from T4a -----------------------------------
DECAY_HI, DECAY_LO = 0.96, 0.88

# --- hue ------------------------------------------------------------------
# Negative, so history ages toward the cold end (WanderFoldHue's direction).
HUE_AMP = -8.0e-4        # turns/frame per unit movement()

# --- onset gating ---------------------------------------------------------
# 650 onsets over 187.8 s is 3.46/s, far more than the 73 outlines this piece
# has. Gating on rms percentile rather than on every Nth onset means arrivals
# land on *audible* events instead of on an arbitrary counter.
ONSET_PCTL = 70          # -> 195 gated onsets, 1.04/s
ARRIVE_FRAC = 0.78       # last outline lands at 78% of the gated list
WRITE_IN = 6.0           # seconds an outline takes to draw once triggered

# --- the outro ------------------------------------------------------------
# The first cut stopped drawing at 0.94*T = 176.5 s and the figure was gone
# 1.5 s later (horizon 44 frames at the ramp's dense end), leaving ~10 s of bare
# ground. It snapped off.
#
# The figure is therefore UN-DRAWN rather than switched off: every outline
# retracts along its own path, in reverse arrival order, so the drawn arc falls
# smoothly instead of to zero in one frame. The decay ramp has always tracked
# accumulated mass and mass is now falling, so the ramp relaxes back up on its
# own -- decay climbs 0.88 -> 0.96 and memory lengthens 44 -> 136 frames exactly
# while the figure is emptying. Nothing special-cases the ending; the ramp just
# stops being monotone because the quantity it measures stops being monotone.
OUTRO_START = 171.5      # last arrival is 169.9 s
OUTRO_END = 184.0        # all outlines fully retracted; residue then dies ~187.9 s
RETRACT_IN = 3.0         # seconds one outline takes to un-draw


def _place(u: float) -> tuple[float, float]:
    """(radius, size) from the choreographer's solve."""
    rad = (u ** CENTRE_CROWD) * R
    t = (rad / R) ** SIZE_GRADIENT
    return rad, SIZE_MIN + (SIZE_MAX - SIZE_MIN) * t


LAYERS = [
    # outer — 靈, approved. beats against the buffer.
    dict(n=6, u=1.00, glyph="靈", font="Noto Sans CJK HK",
         colour=MARK, opacity=0.30, width=2.0),
    # middle — Egyptian U+13189, 53 outlines. MATCHED to the buffer at N=7.
    dict(n=7, u=0.76, glyph="\U00013189", font="Noto Sans Egyptian Hieroglyphs",
         colour=BONE, opacity=0.22, width=1.6),
    # inner accent — Anatolian U+14400, 6 outlines. beats against the buffer.
    dict(n=5, u=0.60, glyph="\U00014400",
         font="Noto Sans Anatolian Hieroglyphs",
         colour=HOT, opacity=0.16, width=1.5),
]


def geometry_report():
    out = []
    for L in LAYERS:
        rad, size = _place(L["u"])
        out.append((L["n"], 2 * L["n"], 180.0 / L["n"], L["u"], rad, size,
                    rad - size, (rad - size) / R))
    return out


def hue_report(path: str = FEATURES):
    f = _features()
    mv = np.asarray(f.centroid_vslow, dtype=np.float64)
    mean_rate = abs(HUE_AMP) * mv.mean()
    nominal = abs(HUE_AMP) * mv.sum() * 360.0
    rows = []
    for frac, d in ((0.0, DECAY_HI), (0.5, (DECAY_HI + DECAY_LO) / 2),
                    (1.0, DECAY_LO)):
        h = FeedbackParams(clear=False, decay=d, fold=7).horizon()
        rows.append((frac, d, h, mean_rate * h * 360.0))
    return nominal, rows


class _Layer:
    """One geometry fold, one glyph, its own arrival schedule."""

    def __init__(self, spec, arrive_times):
        self.spec = spec
        rad, size = _place(spec["u"])
        self.radius, self.size = rad, size
        wedge = np.pi / spec["n"]

        src = glyphs.glyph_points(spec["glyph"], font=spec["font"],
                                  norm="max").copy()
        src[:, :2] = src[:, :2] * size + np.array(
            [rad * np.cos(wedge / 2.0), rad * np.sin(wedge / 2.0)])
        self.base = src

        m = VMobject()
        m.set_points(src)
        subs = m.get_subpaths()
        self.models, self.outs, self.cums = [], [], []
        for sp in subs:
            a = np.asarray(sp, dtype=np.float64)
            mm = VMobject(); mm.set_points(a)
            self.models.append(mm)
            self.outs.append(VMobject())
            self.cums.append(_curve_arcs(a))
        self.total_arc = float(sum(c[-1] for c in self.cums)) or 1.0
        self.trigger = list(arrive_times)          # one per outline
        self.retract = [1e9] * len(self.models)    # filled by the scene

        self.kal = Kaleidoscope(spec["n"])
        self.restyle(1.0)

    def restyle(self, rms):
        self.kal.set_stroke(
            color=self.spec["colour"],
            width=self.spec["width"] * (0.80 + 0.50 * rms),
            opacity=min(0.95, self.spec["opacity"] * (0.65 + 0.70 * rms)))
        self.kal.set_fill(opacity=0.0)

    def at(self, t):
        parts, drawn = [], 0.0
        for i, (m, o) in enumerate(zip(self.models, self.outs)):
            t0 = self.trigger[i]
            a = 0.0 if t <= t0 else min(1.0, (t - t0) / WRITE_IN)
            # Retraction: the outline un-draws along its own path from its far
            # end, capping how much of it may be shown.
            r0 = self.retract[i]
            if t > r0:
                a = min(a, max(0.0, 1.0 - (t - r0) / RETRACT_IN))
            if a <= 0.0:
                continue
            cum = self.cums[i]
            nc = len(cum) - 1
            drawn += float(np.interp(a * nc, np.arange(nc + 1), cum))
            if a >= 1.0:
                parts.append(m.points)
            else:
                o.pointwise_become_partial(m, 0.0, a)
                if len(o.points):
                    parts.append(o.points)
        pts = np.concatenate(parts) if parts else np.zeros((0, 3))
        return pts, drawn


def _curve_arcs(sp: np.ndarray, samples: int = 12) -> np.ndarray:
    q = sp[: len(sp) // 4 * 4].reshape(-1, 4, 3)
    t = np.linspace(0.0, 1.0, samples)[:, None]
    lens = []
    for c in q:
        p0, p1, p2, p3 = c[:, :2]
        pts = ((1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1
               + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3)
        lens.append(float(np.linalg.norm(np.diff(pts, axis=0), axis=1).sum()))
    return np.concatenate([[0.0], np.cumsum(lens)])


def gated_onsets(f) -> np.ndarray:
    """Onset times whose rms clears the percentile gate.

    ``Features.onsets_in`` counts onsets in an interval but cannot apply an
    amplitude gate, so the gated list is built here from the same two arrays and
    counted against the same ``(prev, t]`` pair ``Clock.tick`` returns. Same
    semantics, plus the gate.
    """
    ons = np.asarray(f.onset, dtype=np.float64)
    rms = np.asarray(f.rms, dtype=np.float64)
    idx = np.flatnonzero(ons > 0.5)
    thr = np.percentile(rms[idx], ONSET_PCTL)
    return idx[rms[idx] >= thr] / float(f.fps)


def arrival_schedule(gated: np.ndarray, counts: list[int]) -> list[list[float]]:
    """Rank-staggered arrivals: each layer walks the gated list at its own
    stride, offset so the layers do not all land on the same onset.

    A layer with many outlines therefore arrives often and one with few arrives
    rarely, which is the same hierarchy the choreographer's size gradient gives
    in space — fine detail at the core, large slow forms at the rim.
    """
    usable = max(1, int(len(gated) * ARRIVE_FRAC))
    out = []
    for L, k in enumerate(counts):
        stride = usable / max(1, k)
        off = (L + 0.5) * stride / len(counts)
        idx = np.clip(np.round(off + np.arange(k) * stride).astype(int),
                      0, len(gated) - 1)
        out.append([float(gated[i]) for i in idx])
    return out


class OneRungGlyph(ChunkedScene):

    clear_each_frame = False
    feedback_fold = 7
    feedback_scale = 0.9985           # Burn
    feedback_fold_bilinear = True
    feedback_decay = DECAY_HI
    feedback_hue = 0.0

    def construct(self):
        f = _features()
        self.f = f
        T = float(f.duration)
        self.T = T

        gated = gated_onsets(f)
        counts = []
        for spec in LAYERS:
            m = VMobject()
            m.set_points(glyphs.glyph_points(spec["glyph"], font=spec["font"],
                                             norm="max"))
            counts.append(len(m.get_subpaths()))
        sched = arrival_schedule(gated, counts)

        self.layers = [_Layer(spec, s) for spec, s in zip(LAYERS, sched)]
        self.total_arc = sum(L.total_arc for L in self.layers)

        # Retraction schedule: the mirror of the arrival schedule. Every outline
        # in the piece is ranked by trigger time DESCENDING, so the last thing
        # written is the first thing un-written, and the starts are spread over
        # [OUTRO_START, OUTRO_END - RETRACT_IN].
        allout = [(L.trigger[i], li, i)
                  for li, L in enumerate(self.layers)
                  for i in range(len(L.models))]
        allout.sort(key=lambda x: -x[0])
        span = max(1e-6, (OUTRO_END - RETRACT_IN) - OUTRO_START)
        k = max(1, len(allout) - 1)
        for rank, (_, li, i) in enumerate(allout):
            self.layers[li].retract[i] = OUTRO_START + span * rank / k
        for L in self.layers:
            self.add(L.kal)

        self.clock = Clock()
        self.layers[0].kal.add_updater(lambda m, dt: self._tick(dt))
        self.wait(T)

    def _tick(self, dt):
        t0, t = self.clock.tick(dt)
        f = self.f
        rms = f.r(t)
        phrase = f.phrase(t)
        movement = f.movement(t)

        drawn = 0.0
        for L in self.layers:
            # Real t, not a frozen high-water mark: after OUTRO_START the drawn
            # arc FALLS, which is what lets the ramp relax back up.
            pts, d = L.at(t)
            drawn += d
            # f.phrase breathes the ring radius by a few percent. The glyph is
            # re-placed about the same wedge bisector, so the fold is unaffected.
            if len(pts):
                pts = pts * (1.0 + 0.045 * (phrase - 0.5))
            L.kal.refold(pts)
            L.restyle(rms)

        frac = min(1.0, drawn / self.total_arc)
        # movement() shades the ramp: the same drawn-arc position sits a little
        # longer or shorter in memory depending where the song is.
        self.feedback_decay = float(np.clip(
            DECAY_HI + (DECAY_LO - DECAY_HI) * frac
            + 0.015 * (movement - 0.5), 0.80, 0.985))
        self.feedback_hue = HUE_AMP * movement


if __name__ == "__main__":
    print("=== layers: envelope and the choreographer's placement ===")
    print(f"  {'N':>2} {'img':>4} {'period':>8} {'u':>5} {'radius':>7} "
          f"{'size':>6} {'inner':>7} {'/R':>6}")
    for n, im, per, u, rad, size, inner, frac in geometry_report():
        print(f"  {n:2d} {im:4d} {per:8.4f} {u:5.2f} {rad:7.3f} {size:6.3f} "
              f"{inner:7.3f} {frac:6.3f}")
    print(f"  band_min = {BAND_MIN}; the void survives if the last /R exceeds it")
    print()
    nominal, rows = hue_report()
    print("=== hue ===")
    print(f"  nominal film-length integral: {nominal:.0f} deg "
          f"(NOT what is seen — nothing persists that long)")
    print(f"  {'arc':>5} {'decay':>7} {'horizon':>8} {'travel across memory':>22}")
    for frac, d, h, deg in rows:
        print(f"  {frac:5.2f} {d:7.4f} {h:8d} {deg:19.1f} deg")
    print()
    f = _features()
    g = gated_onsets(f)
    counts = []
    for spec in LAYERS:
        m = VMobject()
        m.set_points(glyphs.glyph_points(spec["glyph"], font=spec["font"],
                                         norm="max"))
        counts.append(len(m.get_subpaths()))
    sched = arrival_schedule(g, counts)
    print(f"=== onsets: rms >= p{ONSET_PCTL} -> {len(g)} gated of "
          f"{int(np.sum(np.asarray(f.onset) > 0.5))} ({len(g)/f.duration:.2f}/s) ===")
    for spec, c, s in zip(LAYERS, counts, sched):
        print(f"  N={spec['n']}  {c:3d} outlines  first {s[0]:6.2f}s  "
              f"last {s[-1]:6.2f}s  mean gap {np.mean(np.diff(s)):5.2f}s")
    print(f"  total outlines: {sum(counts)}")
