"""
mathmusic26.py -- "One Rung Per Revolution", a film.

A single traced figure, N=16 geometry fold against M=7 buffer fold.
No Text, no axes, no Create/Write/FadeIn.  One self.wait() with updaters
running underneath, per the anti-explainer discipline.

Everything fork-specific is bound in BIND below.  If an import fails, fix
the dotted path there -- one place, not scattered through the file.

Run:  bash work/render_mathmusic26.sh    (do not call manim's CLI directly;
                                          this piece needs the chunked driver)

BIND was written against NOTES.md and checked against the modules on
2026-08-01.  Every rename is recorded in NOTES phase 12; the short version:

  * There is no ``Feedback`` class.  Cut A's feedback path is configured by
    SCENE ATTRIBUTES, read off the scene by ``FeedbackParams.from_scene``
    on EVERY frame (``cairo_renderer.update_frame``).  That per-frame read is
    what lets a section change ``feedback_decay`` / ``feedback_scale`` live.
  * ``Disorder`` takes ``n`` first and spells the shape ``mode=``, not
    ``shape=``, and has no ``deviation(i)`` -- it has ``baked()`` and
    ``increment()``, both whole-array.
  * ``IntegratedPhase``'s first argument is a COUNT, and the phase is read
    off ``.phase`` (an array), not ``.value``.
  * ``deck.Features`` spells its lookups ``r`` / ``phrase`` / ``movement``,
    and deliberately has no ``onset(t)`` -- it has ``onsets_in(t0, t1)``.
"""

import importlib
import math

import numpy as np

TAU = 2.0 * math.pi

# ---------------------------------------------------------------------------
# BIND -- the fork names this piece needs.  Each entry is a list of candidate
# dotted paths, tried in order.  Add yours to the front if it lives elsewhere.
# ---------------------------------------------------------------------------
BIND = {
    "IntegratedPhase": ["manim.mobject.integrated_phase.IntegratedPhase"],
    "Disorder":        ["manim.mobject.integrated_phase.Disorder"],
    "ChunkedScene":    ["manim.scene.chunked.ChunkedScene"],
    # CUT A feedback.  RENAMED: there is no `Feedback` class to construct.
    # `FeedbackParams` is a read-only view the renderer builds FROM the scene;
    # it is bound here only so the piece can report its own horizon().  The
    # knobs themselves are the class attributes on OneRungPerRevolution below.
    "FeedbackParams":  ["manim.camera.feedback.FeedbackParams"],
    # deck.py lives in work/, alongside this file
    "deck":            ["deck"],
}


def _bind(key):
    last = None
    for path in BIND[key]:
        if "." not in path:
            try:
                return importlib.import_module(path)
            except ImportError as e:
                last = e
                continue
        mod, _, name = path.rpartition(".")
        try:
            return getattr(importlib.import_module(mod), name)
        except (ImportError, AttributeError) as e:
            last = e
            continue
    raise ImportError(
        f"could not bind {key!r}; tried {BIND[key]}.  "
        f"Edit BIND at the top of mathmusic26.py.  Last error: {last}"
    )


IntegratedPhase = _bind("IntegratedPhase")
Disorder        = _bind("Disorder")
ChunkedScene    = _bind("ChunkedScene")
FeedbackParams  = _bind("FeedbackParams")
deck            = _bind("deck")

GROUND, DIM, MARK = deck.GROUND, deck.DIM, deck.MARK
HOT, BONE, RUST   = deck.HOT, deck.BONE, deck.RUST
Features, Clock, v2 = deck.Features, deck.Clock, deck.v2

from manim import VGroup, VMobject, config  # noqa: E402  (after the fork is bound)

# The ground is a config-time property of the camera's background plane, the
# same plane `_scale_about_centre` pads with -- setting it on self.camera in
# construct() would be too late and would re-introduce the cut A vignette.
config.background_color = GROUND


# ---------------------------------------------------------------------------
# Fixed parameters.  These are findings, not taste -- see NOTES.md phases E2/F2.
# ---------------------------------------------------------------------------
N_GEOM   = 16      # geometry fold: 2N images, wedge = pi/16 = 11.25 deg
M_BUFF   = 7       # buffer fold: 16/7 envelope closes at 180 deg (2-fold)
FPS      = 30
W, H     = 1920, 1080

WEDGE    = math.pi / N_GEOM          # the law's own period for the rosette
SLACK_Q  = 0.003                     # quiet: well under the 0.006 identity break
SLACK_L  = 0.018                     # verse 2: identity gone, structure intact

DECAY_CRISP = 0.85                   # Beat167Crisp -- strokes survive the trail
DECAY_BURN  = 0.90                   # bridge only, so the freeze has something to lose

# ---------------------------------------------------------------------------
# D1 -- density.  Cut 1 rendered clean and was far too sparse: 13 rungs alive at
# frame 3900, max v2 of 4 over the whole film, so the ruler sequence the crank
# exists to draw was mathematically absent rather than faint.
#
# RUNG_RATE_A/B are per SECOND (the piece's rates are; the module's are per
# frame, and dt is exactly 1/fps under cut B, so the two are consistent).
# ---------------------------------------------------------------------------
RUNG_RATE_A = 7.5      # ~a rung per 0.7 s -> 271 laid, ~85 alive, v2 reaching 8
RUNG_RATE_B = 3.0

# Span is NOT the 0.30 that was suggested, and the reason is a measurement.  At
# this density the median radial gap between live rungs is 0.0347 units, so
# 0.30*reach is 8.7x-51.6x the gap and every rung fuses with 9-52 neighbours
# into a solid radial bar -- the ruler disappears into mud instead of into
# absence.  0.30 was right for the OLD density (where 0.055 really was invisible
# at 0.2-0.5x a 0.35 gap); raising density 10x shrank the gap 10x underneath it.
#
# Consecutive rungs alternate v2 and so sit at different ANGLES, which means the
# spacing that matters is same-class spacing, gap * 2^(v+1).  0.070 lands every
# class just under its own: v2=0 1.01x, v2=1 0.82x, v2=2 0.57x.  Ticks that read
# individually at every depth, with the deep ones visibly longer.
RUNG_SPAN = 0.070

# The angular signature of the ruler.  The old `0.10 + 0.028*reach` runs to
# 0.267 rad against a WEDGE of 0.196 and WRAPS -- wedge_clamp reflects it, so a
# v2=8 rung lands back on top of a v2=1 rung and the ruler's angular reading is
# destroyed at exactly the depths D1 exists to reach.  (It already wrapped in
# cut 1, marginally, at max reach 3.48 -> 0.197.)  Rebased so the whole reach
# range 1.0..5.96 maps monotonically into 0.056..0.185, inside the wedge.
RUNG_TH_A = 0.030
RUNG_TH_B = 0.026

# Toll.  It won by default in cut 1 -- a 0.42 s gate over a 26 s life held ~62
# marks, 1984 hairlines after the fold, and it read as the object rather than as
# punctuation on the rim.  E2 is explicit that a hairline FIELD folds into dense
# order and takes the figure with it.
TOLL_GAP  = 1.6        # seconds between admitted arrivals (~0.6/s of 3.46/s)
TOLL_LIFE = 12.0       # seconds a mark survives -> ~6 alive, 192 after the fold

# The traced mark's rate is DECOUPLED from the crank's, and that is deliberate.
# Cut 1 drove it as `base_rate * 0.41`, so raising the crank 12x for D1 would
# have swept the wander across its wedge 12x faster -- 0.59 Hz instead of
# 0.04 Hz -- turning the one continuous figure the fold exists for into a
# vibrating blur.  D1 is a density change; the figure keeps cut 1's speed, and
# whether it should travel further per unit of memory is D2's question, because
# that is what decay decides.
WANDER_RATE_A = 0.62 * 0.41
WANDER_RATE_B = 0.55 * 0.41
SCALE_BURN  = 0.9985                 # shrinking away
SCALE_TUNNEL = 1.0015                # tunnelling in

RUNG_CAP = 512     # Disorder needs its population size at construction; the
                   # crank lays ~40 rungs over the song, so this is slack.


# ---------------------------------------------------------------------------
# Sections.  Fractions of the song, overridden by SECTION_TIMES if you have
# real cue points.  movement() (~25 s, the movement scale) is used to shade
# within a section, never to pick one -- section boundaries must be exact so the
# chunk boundaries are reproducible.
# ---------------------------------------------------------------------------
SECTION_FRACS = [
    ("verse1",  0.00),
    ("chorus1", 0.12),
    ("verse2",  0.22),
    ("chorus2", 0.36),
    ("bridge",  0.46),
    ("verse3",  0.62),
    ("outro",   0.82),
]
SECTION_TIMES = None   # e.g. [("verse1",0.0),("chorus1",24.5),...] in seconds


def sections_for(duration):
    if SECTION_TIMES:
        return list(SECTION_TIMES)
    return [(name, f * duration) for name, f in SECTION_FRACS]


def section_at(secs, t):
    cur = secs[0][0]
    for name, t0 in secs:
        if t >= t0:
            cur = name
        else:
            break
    return cur


def ramp(t, t0, t1):
    if t1 <= t0:
        return 1.0
    return min(1.0, max(0.0, (t - t0) / (t1 - t0)))


# ---------------------------------------------------------------------------
# Geometry.  One wedge authored, 2N images packed as 2N SUBPATHS of a single
# VMobject -- Cairo charges per mobject, not per point (perf finding, Jul 30).
# ---------------------------------------------------------------------------
_ROT = np.stack([
    np.array([[math.cos(TAU * k / N_GEOM), -math.sin(TAU * k / N_GEOM)],
              [math.sin(TAU * k / N_GEOM),  math.cos(TAU * k / N_GEOM)]])
    for k in range(N_GEOM)
])


def fold_images(points, n=N_GEOM):
    """points: (k,2) in the wedge [0, pi/n].  Returns 2n affine copies.

    Odd images are reflected.  Reflection has negative determinant, so this is
    reflect-then-rotate as one general affine, never a rotate applied to an
    already-mirrored path.  Odd images also run BACKWARDS from their far edge,
    which is what keeps the seam continuous.

    Image pair (2k, 2k+1) shares the rotation TAU*k/n and differs by the flip,
    so the pair covers [(2k-1)*wedge, (2k+1)*wedge] -- two wedges.  n pairs
    therefore tile the full turn with no bare alternate wedge.  Checked
    numerically by ``self_check()`` below.
    """
    P_even = np.asarray(points, dtype=np.float64)
    P_odd = P_even[::-1] * np.array([1.0, -1.0])
    out = []
    for k in range(n):
        Rt = _ROT[k].T
        out.append(P_even @ Rt)
        out.append(P_odd @ Rt)
    return out


def pack_subpaths(images, stroke, width, opacity):
    """2n outlines -> ONE VMobject, as 2n SUBPATHS.

    ``add_points_as_corners`` continues the CURRENT path from its last point,
    so calling it once per image would join every image to the next with a
    spurious chord straight across the rosette.  ``start_new_path`` first is
    what makes it a subpath rather than a continuation -- the same idiom
    cut_e1._build_source uses.
    """
    m = VMobject(stroke_color=stroke, stroke_width=width, stroke_opacity=opacity)
    m.set_fill(opacity=0.0)
    first = True
    for P in images:
        pts = np.hstack([P, np.zeros((len(P), 1))])
        if first:
            m.set_points_as_corners(pts)
            first = False
        else:
            m.start_new_path(pts[0])
            m.add_points_as_corners(pts[1:])
    return m


def wedge_clamp(th):
    """Fold an angle back into [0, WEDGE] every frame.  Doing this once at
    construction is the bug; it has to happen per frame or the mark walks out
    of its own wedge and the rosette loses images."""
    th = math.fmod(th, 2.0 * WEDGE)
    if th < 0:
        th += 2.0 * WEDGE
    return th if th <= WEDGE else 2.0 * WEDGE - th


def self_check():
    """The three E1 rulings, checked on this file's own fold rather than
    assumed from the module it was ported from.  Returns a dict."""
    P = np.array([[1.0, 0.0], [2.0, 0.1]])
    imgs = fold_images(P)
    # 1. 2N images.
    n_images = len(imgs)
    # 2. determinants alternate +1 / -1.  The reversal `points[::-1]` is a
    #    reparametrisation of the polyline, NOT part of the linear map, so the
    #    map to test is diag(1,-1) @ R.T -- reflect and rotate as one affine.
    flip = np.array([[1.0, 0.0], [0.0, -1.0]])
    dets = []
    for k in range(N_GEOM):
        Rt = _ROT[k].T
        dets.append(round(float(np.linalg.det(Rt)), 9))
        dets.append(round(float(np.linalg.det(flip @ Rt)), 9))
    # 3. full angular coverage: sweep the wedge and check every image's angle
    #    lands in a distinct sector, 32 sectors covering the turn.
    ths = np.linspace(0.0, WEDGE, 9)[1:-1]
    hit = set()
    for th in ths:
        Q = np.array([[math.cos(th), math.sin(th)]])
        for img in fold_images(Q):
            a = math.atan2(img[0, 1], img[0, 0]) % TAU
            hit.add(int(a / WEDGE) % (2 * N_GEOM))
    # 4. odd images run BACKWARDS from their far edge: as th sweeps 0 -> wedge,
    #    image 2k+1's angle must DECREASE from 2k*wedge to (2k-1)*wedge.
    lo, hi = 0.02 * WEDGE, 0.98 * WEDGE
    a_lo = fold_images(np.array([[math.cos(lo), math.sin(lo)]]))
    a_hi = fold_images(np.array([[math.cos(hi), math.sin(hi)]]))
    def ang(img):
        return math.atan2(img[0, 1], img[0, 0]) % TAU
    backwards = all(
        (ang(a_hi[i]) - ang(a_lo[i])) % TAU > math.pi   # decreasing
        for i in range(1, 2 * N_GEOM, 2)
    )
    forwards = all(
        (ang(a_hi[i]) - ang(a_lo[i])) % TAU < math.pi   # increasing
        for i in range(0, 2 * N_GEOM, 2)
    )
    return {
        "n_images": n_images,
        "dets_ok": dets == [1.0, -1.0] * N_GEOM,
        "dets_head": dets[:4],
        "sectors_covered": len(hit),
        "sectors_expected": 2 * N_GEOM,
        "odd_images_run_backwards": backwards,
        "even_images_run_forwards": forwards,
    }


# ---------------------------------------------------------------------------
# The three elements, all from the deck.
#
# Disorder note.  `Disorder` has no per-object `deviation(i)` accessor -- it has
# `baked()` (the whole population's construction-time offset) and `increment()`
# (the whole population's one-frame delta, WANDER only).  Both are built here at
# **slack = 1.0**, so a read is denominated in whole periods, and the live slack
# multiplies it.  That is exact: `_amp` is linear in slack, so
# `baked_at_slack_1 * s` is bit-for-bit what `Disorder(slack=s)` would have
# baked, and it lets verse 2 ramp the dial without rebuilding -- which for a
# WANDER disorder would reset its oscillation phase and put a discontinuity in
# the deviation.  Scaling the accumulated VALUE also keeps cut D's telescoping
# bound intact; scaling the per-frame INCREMENT would have destroyed it.
# ---------------------------------------------------------------------------
class Rungs:
    """The crank lays one rung per revolution; rung reach = v2(k); the built
    tower sinks INWARD at the laying rate, so the rosette has no outside."""

    def __init__(self, r_out=3.2, sink=0.052):
        self.k = 0
        self.laid = []          # (radius, reach, born)
        self.r_out = r_out
        self.sink = sink
        # rate 1.0 so `advance(scale)` IS the per-frame increment; the module's
        # rates are per frame and this piece's are per second, so the seconds
        # rate times dt is handed in as the scale.
        self.phase = IntegratedPhase(1, rate=1.0)
        self.dis = Disorder(RUNG_CAP, slack=1.0, period=WEDGE,
                            mode=Disorder.FIXED, seed=1607)
        self.dev = self.dis.baked()          # FIXED: constant, in whole periods
        self.slack = SLACK_Q
        self.mob = VMobject()

    def step(self, t, dt, rate, laying):
        self.phase.advance(rate * dt)        # integrated, never signed
        turns = float(self.phase.phase[0]) / TAU
        while laying and turns > self.k + 1:
            self.k += 1
            self.laid.append((self.r_out, 1.0 + 0.62 * v2(self.k), t))
        self.laid = [(r - self.sink * dt * (1 if laying else 0.35), reach, born)
                     for (r, reach, born) in self.laid if r > 0.18]

    def draw(self, t, ink):
        segs = []
        for i, (r, reach, born) in enumerate(self.laid):
            d = self.dev[i % RUNG_CAP] * self.slack     # baked, never rescaled
            th = wedge_clamp(RUNG_TH_A + RUNG_TH_B * reach + d)
            span = RUNG_SPAN * reach
            P = np.array([
                [r * math.cos(th), r * math.sin(th)],
                [(r - span) * math.cos(th), (r - span) * math.sin(th)],
            ])
            segs.extend(fold_images(P))
        new = pack_subpaths(segs, MARK, 2.1, ink) if segs else VMobject()
        self.mob.become(new)


class Toll:
    """Wall and buffer are never drawn.  Each arrival costs one hairline on the
    floor -- kept sparse on purpose; a hairline FIELD folds into mud."""

    def __init__(self):
        self.marks = []
        self.last = -1e9
        self.n = 0
        self.mob = VMobject()

    def step(self, t0, t, onsets, gate):
        # deck.Features has no onset(t) and says so: at 30fps a per-frame probe
        # of an impulse array misses half the onsets.  `onsets` is the COUNT
        # that fell in (t0, t], from Features.onsets_in.
        if gate and onsets > 0 and (t - self.last) > TOLL_GAP:
            self.last = t
            self.marks.append((t, self.n))
            self.n += 1
        self.marks = [m for m in self.marks if t - m[0] < TOLL_LIFE]

    def draw(self, t, ink):
        segs = []
        for m, i in self.marks:
            age = (t - m) / TOLL_LIFE
            r = 3.42 - 0.30 * age
            th = wedge_clamp(WEDGE * (0.17 + 0.66 * ((i * 7919) % 1000) / 1000.0))
            P = np.array([
                [r * math.cos(th), r * math.sin(th)],
                [(r + 0.13) * math.cos(th), (r + 0.13) * math.sin(th)],
            ])
            segs.extend(fold_images(P))
        new = pack_subpaths(segs, RUST, 1.3, ink * 0.6) if segs else VMobject()
        self.mob.become(new)


class Wander:
    """One thing continuous, never on a lattice site, and it leaves.  This is
    the figure the fold is for -- its own history paints the star."""

    def __init__(self):
        self.phase = IntegratedPhase(1, rate=1.0)
        self.rad = IntegratedPhase(1, rate=1.0)
        self.dis = Disorder(1, slack=1.0, period=WEDGE,
                            mode=Disorder.WANDER, seed=451)
        self.dev = self.dis.baked()          # accumulates by telescoping delta
        self.slack = SLACK_Q
        self.mob = VMobject()
        self.tail = []

    def step(self, t, dt, rate, breathe, phrase):
        self.phase.advance(rate * dt)
        self.rad.advance(dt * 0.36 * math.sin(0.19 * t + 1.7 * phrase))
        # One increment per frame, exactly.  The sum telescopes back to
        # amp*sin(wphase), so the deviation stays bounded by amp however long
        # the render runs -- that is cut D's whole argument for differencing.
        self.dev = self.dev + self.dis.increment()
        d = float(self.dev[0]) * self.slack * breathe
        th = wedge_clamp(0.5 * WEDGE
                         + 0.44 * WEDGE * math.sin(float(self.phase.phase[0])) + d)
        r = 1.35 + 0.85 * (0.5 + 0.5 * math.sin(float(self.rad.phase[0])))
        self.tail.append((r * math.cos(th), r * math.sin(th)))
        if len(self.tail) > 5:
            self.tail = self.tail[-5:]

    def draw(self, ink, width):
        if len(self.tail) < 2:
            return
        P = np.array(self.tail)
        self.mob.become(pack_subpaths(fold_images(P), BONE, width, ink))


class Spokes:
    """Bridge only.  Eight arms turning at exactly the fold rate: motion that
    produces no new content in the folded frame."""

    def __init__(self):
        self.phase = IntegratedPhase(1, rate=1.0)
        self.mob = VMobject()

    def step(self, dt, rate):
        self.phase.advance(rate * dt)

    def draw(self, ink):
        if ink <= 0.0:
            # Outside the bridge there is nothing to draw.  An 8-arm rosette is
            # 256 subpaths; rasterising them at opacity 0 costs the same as
            # rasterising them visibly and shows nothing.
            #
            # `become` NESTS: an empty host ends up with 0 points and one
            # submobject carrying every subpath (measured -- it does not
            # re-split them, so the packing still holds).  So "am I already
            # empty" has to be asked of the family, not of self.points.
            if any(len(m.points) for m in self.mob.get_family()):
                self.mob.become(VMobject())
            return
        segs = []
        for j in range(8):
            th = wedge_clamp(float(self.phase.phase[0]) + j * WEDGE / 8.0)
            P = np.array([[0.55 * math.cos(th), 0.55 * math.sin(th)],
                          [2.90 * math.cos(th), 2.90 * math.sin(th)]])
            segs.extend(fold_images(P))
        self.mob.become(pack_subpaths(segs, DIM, 1.6, ink))


# ---------------------------------------------------------------------------
# The film.
# ---------------------------------------------------------------------------
class OneRungPerRevolution(ChunkedScene):

    features_path = "work/features_mm26.json"

    # CUT A + CUT E2.  These are the feedback knobs, and they are scene
    # attributes rather than a constructed object: `FeedbackParams.from_scene`
    # re-reads them on EVERY frame in `cairo_renderer.update_frame`, which is
    # what lets `_tick` retune decay and scale per section below.
    #
    # `clear_each_frame = False` is the switch: `FeedbackParams.enabled` is
    # `not clear`, so without this line the whole feedback path -- and with it
    # the buffer fold -- is simply off.
    clear_each_frame      = False
    # D2 turns these two, and nothing else.  `feedback_decay` is what the
    # renderer reads; `decay_base` / `decay_bridge` are what `_tick` retunes it
    # to per section, so a ladder rung only has to override these.
    decay_base            = DECAY_CRISP
    decay_bridge          = DECAY_BURN
    feedback_decay        = DECAY_CRISP
    feedback_scale        = SCALE_BURN
    feedback_hue          = 0.0   # rotates the DIFFERENCE from ground, not RGB
    feedback_fold         = M_BUFF          # cut E2 buffer fold: 2M = 14 images
    feedback_fold_bilinear = True
    # (There is no `ground=` knob: the ground is the camera's background plane,
    #  set from config above, and `_scale_about_centre` pads with that plane.
    #  There is no `round_and_force=` knob either -- rounding and then forcing
    #  the quantum step is unconditional in `_decay_toward`, because a decay
    #  that stalls at 2/255 is a defect and not a mode.)

    def construct(self):
        f = Features.load(self.features_path)
        self.f = f
        T = float(getattr(f, "duration", 187.92))
        self.secs = sections_for(T)

        self.rungs, self.toll = Rungs(), Toll()
        self.wander, self.spokes = Wander(), Spokes()

        grp = VGroup(self.rungs.mob, self.toll.mob, self.wander.mob, self.spokes.mob)
        self.add(grp)

        self.clock = Clock()
        grp.add_updater(lambda m, dt: self._tick(dt))

        self.wait(T)            # one wait; no reveal beats

    # -- one function, all sections; branching on name not on mobject state --
    def _tick(self, dt):
        t0, t = self.clock.tick(dt)
        f = self.f
        sec = section_at(self.secs, t)

        rms      = f.r(t)
        onsets   = f.onsets_in(t0, t)
        c_slow   = f.phrase(t)
        c_vslow  = f.movement(t)

        ink = 0.34 + 0.52 * rms
        base_rate = RUNG_RATE_A + RUNG_RATE_B * c_slow

        laying, breathe, gate = True, 1.0, True
        slack = SLACK_Q
        decay, scale = self.decay_base, SCALE_BURN
        spoke_ink = 0.0

        if sec == "verse2":
            ts = dict(self.secs)["verse2"]
            slack = SLACK_Q + (SLACK_L - SLACK_Q) * ramp(t, ts, ts + 18.0)
        elif sec == "chorus2":
            gate = True
        elif sec == "bridge":
            laying = False                    # nothing new is laid
            scale = SCALE_TUNNEL              # the still rosette draws inward
            decay = self.decay_bridge
            spoke_ink = 0.30 + 0.34 * rms
            gate = False
            self.spokes.step(dt, TAU / (2.0 * M_BUFF) * 1.0)
        elif sec == "verse3":
            breathe = 1.6
        elif sec == "outro":
            ts = dict(self.secs)["outro"]
            laying = t < ts + 12.0
            gate = False
            ink *= (1.0 - 0.85 * ramp(t, ts + 10.0, self.secs[-1][1] + 40.0))
            self.rungs.sink = 0.052 + 0.10 * ramp(t, ts, ts + 20.0)

        self.rungs.slack = slack
        self.wander.slack = slack
        # Read every frame by FeedbackParams.from_scene -- see the class block.
        self.feedback_decay = decay + 0.02 * (c_vslow - 0.5)
        self.feedback_scale = scale

        self.rungs.step(t, dt, base_rate, laying)
        self.toll.step(t0, t, onsets, gate)
        self.wander.step(t, dt, WANDER_RATE_A + WANDER_RATE_B * c_slow,
                         breathe, c_slow)

        self.rungs.draw(t, ink)
        self.toll.draw(t, ink)
        self.wander.draw(min(1.0, ink * 1.25), 2.6 + 2.2 * rms)
        self.spokes.draw(spoke_ink)


if __name__ == "__main__":
    import json
    print(json.dumps(self_check(), indent=2))
    print("horizon @ crisp:", FeedbackParams(
        clear=False, decay=DECAY_CRISP, scale=SCALE_BURN, fold=M_BUFF).horizon())
    print("horizon @ burn :", FeedbackParams(
        clear=False, decay=DECAY_BURN, scale=SCALE_TUNNEL, fold=M_BUFF).horizon())
