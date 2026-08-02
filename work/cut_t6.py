"""CUT T6 — "The Whole Wide Open Number". The frame filled, edge to edge.

    python work/cut_b.py work/cut_t6.py WholeWideOpen --frames 5326 \
        --chunks 1 --workers 1 --fps 30 --width 1920 --height 1080 \
        --out work/films/t6/t6_silent.mp4

The compositional opposite of T5. There, the void was load-bearing and the piece
read as a ring *because* of it. Here there is no void and no edge: rings run from
r = 0.18 out to r = 10.56 against a corner radius of 8.16, so the outermost ring
bleeds off-frame and the frame reads as a window onto something larger.

Why 16:9 and not a square canvas
--------------------------------
The worry was that a rosette inscribes a circle and a 16:9 frame's corners do
not fit inside one, so the buffer fold could not reach them: inscribed radius
4.0, corner radius 8.16.

That is the wrong bound. ``BufferFold`` samples the source at ``(r, local)``
where ``local`` lies in the FUNDAMENTAL WEDGE, so what limits it is the frame's
extent *in the wedge direction*, not in the worst direction. At M=7 the wedge is
``[0, 25.714]`` degrees measured from +x — it opens along the **wide** axis — so
the source stays in-frame out to r = 7.10 units at local 0, rising to 7.88 at
local 25.7. Measured at 1920x1080: **2.81% of destination pixels clamp**, all of
them in the thin corner shell r in [7.10, 8.16], and 94.4% of those are ground.

``BufferFold`` clamps rather than filling with ground — ``np.clip(sx, 0, w-1)``
on both the nearest and bilinear paths, with the bilinear weights taken from the
*unclamped* coordinates — so the residue is edge replication, and at under 3% of
the frame it is invisible.

A square canvas would be **strictly worse on both axes**: half-width equals
half-height at 4.0, so the source limit collapses to 3.99-4.43 against a corner
of 5.66 and **17.51%** of the frame clamps — six times more — while costing
2.34x the pixels. Measured, not assumed. The lever for corner fill is wedge
orientation against frame aspect, and M=7 on 16:9 is already the good case.

Rings
-----
The choreographer's solve again (``superanimator/choreograph.py``), with his
``centre_crowd = 1.5`` and ``size_gradient = 1.1``, but his ``band_min`` dropped
from 0.18 to 0.022 so the void closes::

    rad  = (u ** 1.5) * R
    frac = size_min + (size_max - size_min) * (rad/R) ** 1.1

Seven rings. Radial coverage is continuous — every ring's inner edge sits inside
the next one out — from 0.18 to 10.56.

Envelope
--------
By the phase-12 law ``envelope = 180 / gcd(N, M)``: at M=7 every N coprime to 7
gives the same 180-degree, 2-fold envelope, so **N is free to vary per ring**.
N = 13, 11, 9, 8, 6, 5, 4 — all coprime to 7, all sharing one envelope, with
image counts falling inward (26 down to 8) because circumference does.

The mud risk, stated
--------------------
No void plus seven rings is exactly the E3/F2 accumulation condition. Two things
hold it off, and neither is a new mechanism:

* the decay floor drops from T5's 0.88 to **0.84**, because mass is much higher;
* per phase 12 T5d the quieting knob is **opacity, not memory** — there is only
  one buffer and one memory — so the rings run 0.22 down to 0.12, well under
  T5's 0.30, and a mark redrawn in place converges to ``a/(1-(1-a)d)``.

If it still reads as mud that is a finding, not a thing to hide.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from manim import VMobject, config
from manim.camera.feedback import FeedbackParams
from manim.mobject.kaleidoscope import Kaleidoscope
from manim.scene.chunked import ChunkedScene

import glyphs
from deck import BONE, Clock, Features, GROUND, HOT, MARK, RUST

config.background_color = GROUND

FPS = 30
FEATURES = str(Path(__file__).with_name("features_mm27.json"))
SONG_SECONDS = 177.53


def _features() -> "Features":
    """Refuse rather than silently synthesise — see NOTES phase 12 T5c."""
    if not Path(FEATURES).exists():
        raise FileNotFoundError(
            f"{FEATURES} is missing. Features.load would silently synthesise a "
            f"45 s stand-in instead of failing, so this piece refuses."
        )
    f = Features.load(FEATURES)
    if abs(f.duration - SONG_SECONDS) > 1.0:
        raise ValueError(
            f"track duration {f.duration} is not the expected {SONG_SECONDS}; "
            f"this is what the synthetic fallback looks like from outside"
        )
    return f


# --- the choreographer's solve, band_min dropped so the void closes -------
R = 8.16                 # the corner radius: the outermost ring sits ON it
CENTRE_CROWD = 1.5
SIZE_GRADIENT = 1.1
SIZE_MIN, SIZE_MAX = 0.16, 2.40

DECAY_HI, DECAY_LO = 0.96, 0.84      # floor lower than T5's 0.88: more mass
HUE_AMP = -8.0e-4

ONSET_PCTL = 50
FIRST_ONSET_ANY = True   # seed the first arrival on the first onset of ANY
                         # strength. At p50 the earliest gated onset here is
                         # 8.33 s, which would open the film on eight seconds of
                         # black — worse than the 4.3 s T5 was faulted for. The
                         # song's first onset of any strength is at 0.67 s.
ARRIVE_FRAC = 0.74
WRITE_IN = 5.0
OUTRO_START = 158.0
OUTRO_END = 175.5        # residue then dies ~177.5 s, on the final note
RETRACT_IN = 3.0


def _place(u: float) -> tuple[float, float]:
    rad = (u ** CENTRE_CROWD) * R
    t = (rad / R) ** SIZE_GRADIENT
    return rad, SIZE_MIN + (SIZE_MAX - SIZE_MIN) * t


LAYERS = [
    dict(n=13, u=1.00, glyph="靈", font="Noto Sans CJK HK",
         colour=MARK, opacity=0.22, width=1.9),
    dict(n=11, u=0.84, glyph="\U00013189", font="Noto Sans Egyptian Hieroglyphs",
         colour=BONE, opacity=0.20, width=1.6),
    dict(n=9, u=0.68, glyph="\U00014400",
         font="Noto Sans Anatolian Hieroglyphs",
         colour=HOT, opacity=0.18, width=1.5),
    dict(n=8, u=0.53, glyph="한", font="Noto Sans CJK HK",
         colour=MARK, opacity=0.16, width=1.4),
    # These three were अ (Devanagari, 1 outline), ᚠ (Runic, 1) and 𒀀
    # (Cuneiform, 2). A one-outline glyph has no piecewise arrival: it appears
    # WHOLE the instant it is triggered, and the t=140 probe showed the अ
    # reading plainly as a character at mid-right. That breaks the standing rule
    # that no frame contains a readable glyph. Replaced with multi-outline
    # scripts so these rings assemble like the others and never resolve.
    dict(n=6, u=0.39, glyph="ꕥ", font="Noto Sans Vai",
         colour=BONE, opacity=0.14, width=1.3),
    dict(n=5, u=0.26, glyph="Ⰸ", font="Noto Sans Glagolitic",
         colour=RUST, opacity=0.13, width=1.2),
    dict(n=4, u=0.14, glyph="ጨ", font="Noto Sans Ethiopic",
         colour=HOT, opacity=0.12, width=1.1),
]


def geometry_report():
    from math import gcd
    rows = []
    for L in LAYERS:
        rad, size = _place(L["u"])
        rows.append((L["n"], 2 * L["n"], 180.0 / L["n"], L["u"], rad, size,
                     rad - size, rad + size, (rad - size) / R, gcd(L["n"], 7)))
    return rows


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


class _Layer:
    def __init__(self, spec, arrive_times):
        self.spec = spec
        rad, size = _place(spec["u"])
        self.radius, self.size = rad, size
        wedge = np.pi / spec["n"]
        src = glyphs.glyph_points(spec["glyph"], font=spec["font"],
                                  norm="max").copy()
        src[:, :2] = src[:, :2] * size + np.array(
            [rad * np.cos(wedge / 2.0), rad * np.sin(wedge / 2.0)])
        m = VMobject(); m.set_points(src)
        self.models, self.outs, self.cums = [], [], []
        for sp in m.get_subpaths():
            a = np.asarray(sp, dtype=np.float64)
            mm = VMobject(); mm.set_points(a)
            self.models.append(mm)
            self.outs.append(VMobject())
            self.cums.append(_curve_arcs(a))
        self.total_arc = float(sum(c[-1] for c in self.cums)) or 1.0
        self.trigger = list(arrive_times)
        self.retract = [1e9] * len(self.models)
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


def gated_onsets(f) -> np.ndarray:
    ons = np.asarray(f.onset, dtype=np.float64)
    rms = np.asarray(f.rms, dtype=np.float64)
    idx = np.flatnonzero(ons > 0.5)
    thr = np.percentile(rms[idx], ONSET_PCTL)
    gated = idx[rms[idx] >= thr] / float(f.fps)
    if FIRST_ONSET_ANY and len(idx):
        first = idx[0] / float(f.fps)
        if first < gated[0]:
            gated = np.concatenate([[first], gated])
    return gated


def arrival_schedule(gated: np.ndarray, counts: list[int]) -> list[list[float]]:
    """Rank-staggered arrivals, spread from the START of the gated list.

    T5 offset each layer by a fraction of its own STRIDE, which is fine when
    every layer has tens of outlines. Here three rings have one or two, so their
    stride is the whole film and that offset pushed their single arrival to
    118-134 s — the inner rings simply were not there for most of a film whose
    brief is to fill the frame. The stagger is now a fixed handful of onsets, so
    every layer starts near the beginning and only the SPACING differs.
    """
    usable = max(1, int(len(gated) * ARRIVE_FRAC))
    out = []
    for L, k in enumerate(counts):
        off = L * 0.8                      # ~one gated onset between layers
        stride = max(1e-9, (usable - off) / max(1, k))
        idx = np.clip(np.round(off + np.arange(k) * stride).astype(int),
                      0, len(gated) - 1)
        out.append([float(gated[i]) for i in idx])
    return out


class WholeWideOpen(ChunkedScene):

    clear_each_frame = False
    feedback_fold = 7
    feedback_scale = 0.9985
    feedback_fold_bilinear = True
    feedback_decay = DECAY_HI
    feedback_hue = 0.0

    def construct(self):
        f = _features()
        self.f = f
        counts = []
        for spec in LAYERS:
            m = VMobject()
            m.set_points(glyphs.glyph_points(spec["glyph"], font=spec["font"],
                                             norm="max"))
            counts.append(len(m.get_subpaths()))
        sched = arrival_schedule(gated_onsets(f), counts)
        self.layers = [_Layer(spec, s) for spec, s in zip(LAYERS, sched)]
        self.total_arc = sum(L.total_arc for L in self.layers)
        for L in self.layers:
            self.add(L.kal)

        allout = [(L.trigger[i], li, i)
                  for li, L in enumerate(self.layers)
                  for i in range(len(L.models))]
        allout.sort(key=lambda x: -x[0])
        span = max(1e-6, (OUTRO_END - RETRACT_IN) - OUTRO_START)
        k = max(1, len(allout) - 1)
        for rank, (_, li, i) in enumerate(allout):
            self.layers[li].retract[i] = OUTRO_START + span * rank / k

        self.clock = Clock()
        self.layers[0].kal.add_updater(lambda m, dt: self._tick(dt))
        self.wait(float(f.duration))

    def _tick(self, dt):
        t0, t = self.clock.tick(dt)
        f = self.f
        rms, phrase, movement = f.r(t), f.phrase(t), f.movement(t)

        drawn = 0.0
        for L in self.layers:
            pts, d = L.at(t)
            drawn += d
            if len(pts):
                pts = pts * (1.0 + 0.045 * (phrase - 0.5))
            L.kal.refold(pts)
            L.restyle(rms)

        frac = min(1.0, drawn / self.total_arc)
        self.feedback_decay = float(np.clip(
            DECAY_HI + (DECAY_LO - DECAY_HI) * frac
            + 0.015 * (movement - 0.5), 0.78, 0.985))
        self.feedback_hue = HUE_AMP * movement


if __name__ == "__main__":
    print("=== rings ===")
    print(f"  {'N':>3} {'img':>4} {'period':>8} {'u':>5} {'radius':>7} {'size':>6} "
          f"{'inner':>7} {'outer':>7} {'in/R':>6} {'gcd7':>5}")
    for n, im, per, u, rad, size, inn, outn, fr, g in geometry_report():
        print(f"  {n:3d} {im:4d} {per:8.3f} {u:5.2f} {rad:7.3f} {size:6.3f} "
              f"{inn:7.3f} {outn:7.3f} {fr:6.3f} {g:5d}")
    print(f"  corner radius {R}; outermost bleeds to "
          f"{geometry_report()[0][7]:.2f} (off-frame = no edge)")
    f = _features()
    g = gated_onsets(f)
    counts = []
    for spec in LAYERS:
        m = VMobject()
        m.set_points(glyphs.glyph_points(spec["glyph"], font=spec["font"],
                                         norm="max"))
        counts.append(len(m.get_subpaths()))
    sched = arrival_schedule(g, counts)
    print(f"\n=== onsets: p{ONSET_PCTL} -> {len(g)} gated, first {g[0]:.2f}s ===")
    for spec, c, s in zip(LAYERS, counts, sched):
        print(f"  N={spec['n']:3d} {c:3d} outlines  first {s[0]:6.2f}s  "
              f"last {s[-1]:6.2f}s")
    print(f"  total outlines {sum(counts)}   film opens at {min(s[0] for s in sched):.2f}s")
    print(f"\n=== decay ramp ===")
    for fr in (0.0, 0.5, 1.0):
        d = DECAY_HI + (DECAY_LO - DECAY_HI) * fr
        h = FeedbackParams(clear=False, decay=d, fold=7).horizon()
        print(f"  arc {fr:.2f} decay {d:.4f} horizon {h:4d} ({h/30:.2f}s)")
