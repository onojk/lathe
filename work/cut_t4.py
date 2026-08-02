"""CUT T4 — the glyph pieces. Everything behind the fold, always.

    python work/cut_b.py work/cut_t4.py UnfoldTortoise --frames 2250 \
        --chunks 1 --workers 1 --fps 30 --width 1920 --height 1080 \
        --out work/films/t4_UnfoldTortoise/UnfoldTortoise.mp4

Both folds in both pieces. The geometry fold (N=6) replicates the objects; the
buffer fold (M=7) kaleidoscopes the history. There is no unfolded view of
anything here — the fold is the lens, not an effect applied to a picture.

T4a ``Unfold*`` — the mandala unfolds. One glyph authored in the wedge, twelve
images, arriving outline by outline over forty seconds, then holding, then
burning down.

T4b ``Written*`` — written by the pen. The same glyph in the same wedge, but the
glyph is never drawn: only a pen is, moving along its outline at constant
arc-length rate. The geometry fold replicates the pen twelvefold and the buffer
fold kaleidoscopes where it has been, so the rosette is painted by the *act* of
writing. E2's ``WanderFold`` with a letterform as the pen, and E2's ruling is why
it should work — folding rewards a piece with exactly one thing worth tracing.

The unfolding is not an animation
---------------------------------
Phase 2 deleted the animation queue, so ``Write``, ``Create`` and
``AddTextLetterByLetter`` do not exist here and are not coming back — they are
reveal beats and the discipline forbids them. What ``Write`` uses underneath is
:meth:`~.VMobject.pointwise_become_partial`, which is not an animation at all: it
is **geometry**, a map from a scalar to a shorter spline. The unfolding is that
map driven by ``t`` from inside a single ``wait()``, like every other motion in
this fork.

Each subpath gets its own alpha window, in order. **Font outline order is not
calligraphic stroke order** — a Han glyph's outlines come out in the order the
type designer stored them, not the order a hand would write them, and the
hieroglyph's fifty-three outlines have no canonical order at all. Noted and moved
past; the piece is about a figure assembling, not about penmanship.

The glyph enters as a shape source at construction and the ``Text`` object is
destroyed before the first frame. No frame contains a readable word.

The envelope, checked
---------------------
Geometry N=6 emits 12 images, so its angular period is ``360/12 = 30`` degrees.
The buffer fold at M=7 has a fundamental wedge of ``180/7 = 25.714`` degrees.
Solving ``k*30 = m*180/7`` gives ``7k = 6m``, least solution ``k=6, m=7``: the
envelope closes after 6 geometry periods and 7 buffer wedges, **both at 180
degrees**. A 2-fold envelope, which F2 measured as the most legible beat. The
arithmetic in the brief is right and M=7 is the M to use against N=6.

The decay ramp
--------------
Two recorded findings that look contradictory are both true, at different moments
of the same piece:

* **F2** — both folds at ``decay = 0.96`` buries the strokes; the real E3 cost
  was the accumulation, not the fold.
* **mm26 cut 1** — ``decay = 0.85`` starves a sparse figure; that film had
  nothing in it.

One glyph unfolding over forty seconds is sparse at the start and dense at the
end, so no constant serves both. The decay is therefore **ramped against drawn
arc length** — not against a clock, so it tracks what is actually on screen. A
piece that stalled halfway through its unfold would hold its decay where its mass
held.

Two things this has to get right, and does:

**It ramps the decay, never the buffer.** ``feedback_decay`` is a scene attribute
that ``FeedbackParams.from_scene`` re-reads every frame in
``cairo_renderer.update_frame``. Nothing here reaches into ``_feedback_buf``;
history already accumulated is never touched, it simply decays at whatever rate
is current from that frame on.

**``horizon()`` moves under the ramp, and one thing does assume it is fixed.**
See :func:`horizon_report` — the visibility horizon travels from 136 frames
(4.5 s) at the sparse end to 43 frames (1.4 s) at the dense end, a factor of 3.2.
``ChunkPlan`` samples the horizon *once*, at plan time, from whatever
``feedback_decay`` happens to be at construction, which for these pieces is the
high end. That value is load-bearing only for the opt-in ``--warm`` path, which
uses it to size the rebuild. So **``--warm horizon`` is wrong for a ramped scene**
and optimistically so: it would size the warm-up off a 0.96 memory and apply it
where the memory is 0.88. The exact default (``warm=None``, ``step_only=0``) is
unaffected, because it replays composition from frame 0 whatever the decay is —
another reason these render serial and exact.
"""

from __future__ import annotations

import numpy as np
from manim import VMobject, config
from manim.camera.feedback import FeedbackParams
from manim.mobject.kaleidoscope import Kaleidoscope
from manim.scene.chunked import ChunkedScene

import glyphs
from deck import BONE, GROUND, MARK

config.background_color = GROUND

FPS = 30

DECAY_HI = 0.96      # sparse: long memory, so the first outlines survive
DECAY_LO = 0.88      # dense: short memory, so the strokes are not buried


def horizon_report(hi: float = DECAY_HI, lo: float = DECAY_LO) -> list[tuple]:
    """How far the visibility horizon travels across the ramp."""
    out = []
    for f in (0.0, 0.25, 0.5, 0.75, 1.0):
        d = hi + (lo - hi) * f
        p = FeedbackParams(clear=False, decay=d, scale=0.9985, fold=7)
        out.append((f, round(d, 4), p.horizon(), round(p.horizon() / FPS, 2)))
    return out


# ---------------------------------------------------------------------------
# Partial paths — the unfolding, as geometry
# ---------------------------------------------------------------------------
def _windows(k: int, total: float, overlap: float = 0.35):
    """``k`` alpha windows spread over ``[0, total]``, in order, overlapping.

    Overlapping matters: with hard windows the piece stops dead between outlines
    and reads as a slideshow. At 0.35 the next outline starts while the previous
    is still finishing, which is what makes it read as writing.
    """
    if k <= 1:
        return [(0.0, total)]
    w = min(total, total / k * (1.0 + overlap))
    step = (total - w) / (k - 1)
    return [(i * step, i * step + w) for i in range(k)]


def _curve_arcs(sp: np.ndarray, samples: int = 12) -> np.ndarray:
    """Cumulative arc length at each curve boundary of one cubic subpath."""
    q = sp[: len(sp) // 4 * 4].reshape(-1, 4, 3)
    t = np.linspace(0.0, 1.0, samples)[:, None]
    lens = []
    for c in q:
        p0, p1, p2, p3 = c[:, :2]
        pts = ((1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1
               + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3)
        lens.append(float(np.linalg.norm(np.diff(pts, axis=0), axis=1).sum()))
    return np.concatenate([[0.0], np.cumsum(lens)])


class _PartialSource:
    """A glyph held as per-subpath models, yielding a partially-drawn copy.

    Also reports **drawn arc length**, which is what the decay ramp is driven
    off. ``pointwise_become_partial`` parameterises uniformly in curve index, not
    in arc length, so alpha is converted through each subpath's own cumulative
    arc table rather than used as if it were a length fraction.
    """

    def __init__(self, subpaths: list[np.ndarray], unfold: float,
                 overlap: float = 0.35):
        self.models, self.outs, self.cums = [], [], []
        for sp in subpaths:
            a = np.asarray(sp, dtype=np.float64)
            m = VMobject()
            m.set_points(a)
            self.models.append(m)
            self.outs.append(VMobject())
            self.cums.append(_curve_arcs(a))
        self.win = _windows(len(subpaths), unfold, overlap)
        self.total_arc = float(sum(c[-1] for c in self.cums)) or 1.0

    def _alpha(self, i: int, t: float) -> float:
        t0, t1 = self.win[i]
        if t <= t0:
            return 0.0
        if t >= t1:
            return 1.0
        return (t - t0) / (t1 - t0)

    def at(self, t: float) -> tuple[np.ndarray, float]:
        """``(points, drawn_arc_fraction)``."""
        parts, drawn = [], 0.0
        for i, (m, o) in enumerate(zip(self.models, self.outs)):
            a = self._alpha(i, t)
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
        return pts, min(1.0, drawn / self.total_arc)


# ---------------------------------------------------------------------------
# Shared placement: the glyph, authored inside its own wedge
# ---------------------------------------------------------------------------
def _place_in_wedge(char, font, n_fold, gscale, gradius):
    wedge = np.pi / n_fold
    src = glyphs.glyph_points(char, font=font, norm="max").copy()
    cx = gradius * np.cos(wedge / 2.0)
    cy = gradius * np.sin(wedge / 2.0)
    src[:, :2] = src[:, :2] * gscale + np.array([cx, cy])
    return src


class _FoldedGlyph(ChunkedScene):
    """Both folds, the ramp, and the wedge placement. Subclasses supply motion."""

    GLYPH = "R"
    FONT = None
    N_FOLD = 6
    GSCALE = 1.10
    GRADIUS = 2.55
    WIDTH = 2.2
    OPACITY = 0.30
    RAMP_HI = DECAY_HI
    RAMP_LO = DECAY_LO
    COLOUR = MARK

    clear_each_frame = False
    feedback_fold = 7
    feedback_scale = 0.9985          # Burn — keeps marks as marks
    feedback_hue = 0.0
    feedback_fold_bilinear = True
    feedback_decay = DECAY_HI        # the sparse end; the ramp moves it down

    def _build_fold(self):
        self.kal = Kaleidoscope(self.N_FOLD)
        self._restyle()
        self.add(self.kal)

    def _restyle(self):
        self.kal.set_stroke(color=self.COLOUR, width=self.WIDTH,
                            opacity=self.OPACITY)
        self.kal.set_fill(opacity=0.0)

    def _ramp(self, frac: float) -> None:
        """Decay as a function of drawn arc length.

        Sets the SCENE attribute, which ``FeedbackParams.from_scene`` re-reads
        every frame. The buffer itself is never touched.
        """
        self.feedback_decay = self.RAMP_HI + (self.RAMP_LO - self.RAMP_HI) * frac


# ---------------------------------------------------------------------------
# T4a — the mandala unfolds
# ---------------------------------------------------------------------------
class _Unfold(_FoldedGlyph):
    UNFOLD = 40.0
    HOLD = 15.0
    BURN = 20.0

    def construct(self):
        src = _place_in_wedge(self.GLYPH, self.FONT, self.N_FOLD,
                              self.GSCALE, self.GRADIUS)
        model = VMobject()
        model.set_points(src)
        self.src = _PartialSource(model.get_subpaths(), self.UNFOLD)
        self._build_fold()

        self.t = 0.0
        self.kal.add_updater(lambda m, dt: self._tick(dt))
        self.wait(self.UNFOLD + self.HOLD + self.BURN)

    def _tick(self, dt):
        self.t += dt
        pts, frac = self.src.at(min(self.t, self.UNFOLD))
        self._ramp(frac)
        if self.t > self.UNFOLD + self.HOLD:
            # Stop drawing. Nothing fades out; the mark simply stops being
            # re-drawn and decay does the rest.
            pts = np.zeros((0, 3))
        self.kal.refold(pts)
        self._restyle()


class UnfoldR(_Unfold):
    """Latin. Two outlines — the bowl's counter is the second."""
    GLYPH = "R"


class UnfoldLing(_Unfold):
    """Han 靈 U+9748. Fourteen outlines."""
    GLYPH = "靈"
    FONT = "Noto Sans CJK HK"
    GSCALE = 1.15
    WIDTH = 2.0


class UnfoldTortoise(_Unfold):
    """Egyptian Hieroglyph U+13189. Fifty-three outlines over forty seconds."""
    GLYPH = "\U00013189"
    FONT = "Noto Sans Egyptian Hieroglyphs"
    GSCALE = 1.18
    WIDTH = 1.7
    OPACITY = 0.26


# ---------------------------------------------------------------------------
# T4b — written by the pen
# ---------------------------------------------------------------------------
class _Written(_FoldedGlyph):
    """The pen is the only object. The glyph is where it goes, never what is drawn.

    The pen path is authored **in the wedge**, so the geometry fold replicates the
    pen twelvefold and the buffer fold folds its history. That placement is what
    makes the piece work at all: measured on an earlier cut with the glyph centred
    on the origin, a pen sweeping all angles sits inside the buffer fold's
    fundamental wedge only about ``1/2M`` of the time, so almost everything it
    drew was discarded before it could accumulate and the render came out as
    fourteen short arcs with no figure.
    """

    WRITE = 50.0
    BURN = 25.0
    PEN = 0.105              # pen mark half-length, scene units
    WIDTH = 3.0
    OPACITY = 1.0
    COLOUR = BONE
    # The ramp's DIRECTION is right for T4a and structurally wrong here, and the
    # difference is what the buffer is for. In T4a the glyph is re-drawn every
    # frame, so the buffer is only glow and shortening it sharpens the strokes.
    # In T4b the buffer IS the drawing: the pen deposits along the outline over
    # fifty seconds and nothing else ever draws the figure. Shortening memory as
    # mass accumulates therefore erases the figure exactly as it completes --
    # measured at RAMP_LO 0.935 (horizon 83 frames, 2.8 s against a 50 s write),
    # which rendered as a bare twelve-fold ring of the last few seconds of pen.
    #
    # So T4b ramps in the same direction but between two LONG values, both
    # comparable to the write: 2216 frames (74 s) down to 1229 (41 s). The ramp
    # still tracks accumulating mass; it just never cuts below the thing being
    # accumulated.
    RAMP_HI = 0.9975
    RAMP_LO = 0.9955
    # Burn, re-denominated. 0.9985 per frame contracts to 0.80 over T4a's
    # 136-frame memory but to 0.105 over T4b's 1500, which collapses the figure
    # before the write ends. 0.99985 reproduces the same 0.80 total contraction
    # across the memory this piece actually has -- the same Burn character at a
    # different time constant.
    feedback_scale = 0.99985
    feedback_decay = 0.9975

    def construct(self):
        src = _place_in_wedge(self.GLYPH, self.FONT, self.N_FOLD,
                              self.GSCALE, self.GRADIUS)
        polys = glyphs.flatten(src, per_curve=14)

        self.segs, total = [], 0.0
        for p in polys:
            d = np.linalg.norm(np.diff(p, axis=0), axis=1)
            c = np.concatenate([[0.0], np.cumsum(d)])
            if c[-1] <= 0:
                continue
            self.segs.append((p, c, total))
            total += float(c[-1])
        self.total_arc = total or 1.0

        self._build_fold()
        self.t = 0.0
        self.kal.add_updater(lambda m, dt: self._tick(dt))
        self.wait(self.WRITE + self.BURN)

    def _at(self, s: float):
        for p, c, base in self.segs:
            if s <= base + c[-1]:
                u = s - base
                i = int(np.searchsorted(c, u, side="right") - 1)
                i = max(0, min(i, len(p) - 2))
                span = c[i + 1] - c[i]
                f = 0.0 if span <= 0 else (u - c[i]) / span
                pos = p[i] + (p[i + 1] - p[i]) * f
                tan = p[i + 1] - p[i]
                n = np.linalg.norm(tan)
                return pos, (tan / n if n > 0 else np.array([1.0, 0.0]))
        p, c, base = self.segs[-1]
        return p[-1], np.array([1.0, 0.0])

    def _tick(self, dt):
        self.t += dt
        frac = min(1.0, self.t / self.WRITE)
        self._ramp(frac)
        if self.t >= self.WRITE:
            self.kal.refold(np.zeros((0, 3)))     # pen lifted; the figure burns
            return
        pos, tan = self._at(self.total_arc * frac)
        a = pos - tan * self.PEN
        b = pos + tan * self.PEN
        self.kal.refold(np.array([[a[0], a[1], 0.0], [b[0], b[1], 0.0]]))
        self._restyle()


class WrittenTortoise(_Written):
    GLYPH = "\U00013189"
    FONT = "Noto Sans Egyptian Hieroglyphs"
    GSCALE = 1.18


class WrittenLing(_Written):
    GLYPH = "靈"
    FONT = "Noto Sans CJK HK"
    GSCALE = 1.15


if __name__ == "__main__":
    print("decay ramp -> horizon:")
    print(f"  {'arc':>5}  {'decay':>7}  {'horizon':>8}  {'seconds':>8}")
    for f, d, h, s in horizon_report():
        print(f"  {f:5.2f}  {d:7.4f}  {h:8d}  {s:8.2f}")
    print("  T4b floor 0.935 ->",
          FeedbackParams(clear=False, decay=0.935, fold=7).horizon(), "frames")
    print()
    for cls in (UnfoldR, UnfoldLing, UnfoldTortoise):
        src = _place_in_wedge(cls.GLYPH, cls.FONT, cls.N_FOLD,
                              cls.GSCALE, cls.GRADIUS)
        m = VMobject(); m.set_points(src)
        k = len(m.get_subpaths())
        print(f"  {cls.__name__:16s} {k:3d} outlines  {cls.UNFOLD/k:5.2f} s each")
