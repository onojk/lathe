# NOTES

What the git history cannot tell you. The commits record *what* was cut; this
records what broke when it was cut, what that cost, and what was verified rather
than assumed.

Fork of ManimCE v0.20.1 (`main` = upstream `6f20425e`). The goal is a lathe: the
smallest thing that still renders `pieces.py` exactly as stock does, plus three
cuts that stock cannot do at all.

Written 2026-08-01, recovering from a machine shutdown that interrupted cut A.
Appended to as B and C land.

---

## Phase 0 — harness and baseline (`49f76fe6`)

`work/smoke.py` defines `TollS` / `CrankTowerS` / `WanderS` at
`pieces.DURATION = 6.0` — 180 frames at 30fps. Subclasses, not aliases, because
manim only collects `Scene` subclasses whose `__module__` is the file it was
handed.

`baseline/` holds four stills per piece — frames 0, 60, 120, 179 — rendered at
720p30 against **unmodified** v0.20.1. Frame indices, not timestamps: the
comparison is only meaningful frame-for-frame.

Stills, not coverage metrics. A coverage number tells you a line ran; it does not
tell you the tower still has the right skyline. The only question that matters is
whether the pixels moved, so the check is pixels.

**Re-verified 2026-08-01:** a fresh render of `CrankTowerS` on stock 0.20.1
(`~/manim-series/.venv`, untouched by the fork) reproduces all four baseline
stills **byte-identical by md5**. The baseline is still reproducible on stock
today, so it remains a valid reference and the pieces are deterministic across
sessions and machines.

---

## Phase 1 — audit (`622b2f5a`, branch `lathe-base`)

Three independent passes, because no single one is trustworthy alone.

| pass | method | artefact |
|---|---|---|
| static | AST scan of what `pieces.py` + `deck.py` actually name | `work/audit_static.json` |
| import-time | what gets imported by `import manim` | `work/audit_importonly.json` |
| runtime | `sys.settrace` over a real render | `work/audit_runtime.json` |

Merged into `work/audit_final.json`.

### The partition

Of **166 modules shipped**:

| bucket | count | meaning |
|---|---:|---|
| `static` | 8 | named directly by the pieces' source |
| `render_hot` | 21 | **executed during an actual render** |
| `imported` | 134 | pulled in by `import manim`, whether used or not |
| `idle` | 113 | imported but never executed while rendering |
| `never` | 32 | not even imported |
| `cli_reached` | 19 | dead to the render, but live to the CLI |
| `never_even_via_cli` | 13 | dead to both |

The number that governs everything downstream: **21 of 166 modules execute
during a render.** 145 are never touched. `import_time_only` is empty — nothing
runs at import and then goes quiet; a module is either render-hot or it is idle.

### Why `cli_reached` is separated

19 modules are unreachable from any render but reachable from `manim` the
command. Deleting on render-reachability alone would have removed the program's
own entry points and left a library that renders nothing because it can no
longer be invoked. This distinction is the single most useful thing the audit
produced, and it is invisible to a coverage report taken over a render.

The 13 that survive neither test — the genuinely dead:

```
manim.mobject.opengl.opengl_geometry     manim.utils.docbuild.module_parsing
manim.renderer.opengl_renderer_window    manim.utils.ipython_magic
manim.utils.docbuild                     manim.utils.testing
manim.utils.docbuild.autoaliasattr_directive   manim.utils.testing._frames_testers
manim.utils.docbuild.autocolor_directive       manim.utils.testing._show_diff
manim.utils.docbuild.manim_directive           manim.utils.testing._test_class_makers
                                         manim.utils.testing.frames_comparison
```

(Coincidence worth flagging so it is not mistaken for a relationship: this is 13
modules, and the text cut also had 13 forced casualties. Different 13. No
overlap.)

---

## Phase 2 — the delete pass (`28c63eb1` … `70a49a98`, branch `phase2-delete`)

Eight cuts. Modules under `manim/` go **168 → 76**; 90 Python modules deleted,
**40,892 lines removed**.

Each cut was taken separately and its cascade recorded in
`work/cascade_<name>.txt` — the modules that had to die *not because they were
targeted* but because they imported something that was. An empty cascade file is
a result, not an oversight: it means that cut broke nothing beyond its own
target. Six of the eight are empty.

| cut | commit | modules deleted | modules edited | lines | forced casualties |
|---|---|---:|---:|---:|---:|
| text / Tex / LaTeX | `28c63eb1` | 21 | 5 | 15,917 | **13** |
| three_d | `c3acb525` | 7 | 3 | 2,882 | 0 |
| opengl | `f9095386` | 15 (+41 non-py) | 34 | 11,139 | 0 |
| caching | `57d3825a` | 2 | 1 | 468 | 0 |
| cli | `7b2fc5f3` | 10 | 3 | 903 | 0 |
| animation | `929b7b7a` | 15 | 2 | 5,783 | **2** |
| sweep | `f617e3f1` | 18 (+2 non-py) | 1 | 3,552 | 0 |
| sweep2 | `70a49a98` | 2 | 3 | 248 | 0 |

### What the text cut cost — the 13 forced casualties

The most expensive cut by a wide margin, and the only one whose cost is not
obvious from its name. Removing `Tex`/`Text` took thirteen modules with it that
have nothing to do with typesetting, because in stock manim anything that can
*label* itself imports the thing that draws labels.

| casualty | forced by |
|---|---|
| `manim.animation.numbers` | `manim.mobject.text.numbers` |
| `manim.mobject.geometry.labeled` | `manim.mobject.text.tex_mobject` |
| `manim.mobject.graph` | `manim.mobject.text.tex_mobject` |
| `manim.mobject.graphing.scale` | `manim.mobject.text.numbers` |
| `manim.mobject.graphing.functions` | *(cascade, not a direct text import)* |
| `manim.mobject.graphing.number_line` | `manim.mobject.text.numbers` |
| `manim.mobject.graphing.coordinate_systems` | `manim.mobject.text.tex_mobject` |
| `manim.mobject.svg.brace` | `manim.mobject.text.tex_mobject` |
| `manim.mobject.graphing.probability` | `manim.mobject.text.tex_mobject` |
| `manim.mobject.matrix` | `manim.mobject.text.numbers` |
| `manim.mobject.table` | `manim.mobject.text.numbers` |
| `manim.scene.vector_space_scene` | `manim.mobject.text.tex_mobject` |
| `manim.utils.debug` | `manim.mobject.text.numbers` |

`graphing.functions` is recorded with no forcing module: it fell as a second-order
cascade off another casualty rather than by importing text itself. Recorded as it
was found rather than tidied into a cause it does not have.

The whole `graphing` subsystem — number lines, coordinate systems, probability —
is gone as collateral. **For this project that cost is zero**, because the brief
is "no text, no LaTeX, no axes". It is written down because it would be a serious
cost for anyone else, and because it is the reason the lathe cannot be handed to
a different project unchanged.

The animation cut's 2 casualties (`manim.mobject.logo`, `manim.mobject.vector_field`)
are likewise recorded with no forcing module — both second-order.

### Verification: 12/12 byte-identical

The delete pass is verified against pixels, not against a test suite.

All three pieces re-rendered at 720p30/6s on the fork at `70a49a98`, stills
pulled at frames 0/60/120/179 and compared to `baseline/`:

```
CrankTowerS  f0 f60 f120 f179   IDENTICAL
TollS        f0 f60 f120 f179   IDENTICAL
WanderS      f0 f60 f120 f179   IDENTICAL
```

**12 of 12 byte-identical.** 90 modules and 40,892 lines removed without moving a
single pixel.

---

## Phase 3 — cut A: frame feedback / no-clear (branch `cut-a-feedback`)

### Recovered, not rewritten

A machine shutdown interrupted this cut mid-authoring. On resume the working tree
held three uncommitted files. They were **kept, not discarded**, against the
standing rule of distrusting interrupted work — because that rule targets
*corruption*, and there was no corruption signature: all three files were
syntactically complete, the package imported, `FeedbackParams.horizon()`
evaluated, every mp4 in the tree probed clean, and every ffmpeg concat list named
exactly one segment. Nothing was mid-write and nothing was mid-render.

Committed as-is at `f37b7360`, before any fix, so the recovered state is its own
point in history. The code was *unvalidated*, not *suspect* — and rewriting it
would have produced the same lines, equally unvalidated. Validation was cheaper
than suspicion.

### What it does

Stock manim gives a frame exactly two possible grounds: the cached static image,
or a wipe to the background colour. Cut A adds a third — **last frame**, decayed,
scaled and hue-rotated — and lets a scene ask for it with four class attributes.

All three knobs are **per frame, never per second**. A decay of 0.9 is 0.9 per
frame at any frame rate. `FeedbackParams.horizon()` returns how many frames of
history a frame actually depends on — `log(1/255)/log(decay)`, so decay 0.93 is
77 frames — and returns `-1` for decay 1.0, which never forgets. **Cut B depends
on this number** to warm the buffer across chunk boundaries.

Two collisions with stock had to be resolved:

- **The static-image optimisation owns the same slot.** It bakes non-moving
  mobjects into a fixed ground and reuses it every frame; that would freeze the
  trails at frame 0. Feedback wins, and static mobjects are redrawn each frame.
- **What gets retained is the *composited* frame, not the mobject layer**, so
  trails feed on trails. This is the fork's only piece of deliberate inter-frame
  state, and therefore the only thing cut B cannot treat as stateless.

### Defect found and fixed (`02443f9b`)

`_scale_about_centre` pasted the shrunken frame into `np.zeros` — true black —
while the ground is `#07090b`. Any `scale < 1.0` ringed the frame in a colour
that is not the background, and decay then pulled that ring toward the background
over the following frames: a dark vignette creeping inward, an artefact of the
implementation rather than of the piece. `WanderBurn` (scale 0.9985) was the
scene that would have shown it.

Now pads with the camera's background **plane** rather than a single colour, so a
non-uniform background pads correctly too. Unit-checked: corner pixel lands on
`[7 9 11]` exactly; scaling up is unaffected because it crops the centre back out
and invents no pixels at all.

### Rendered

Five scenes at 480p30/6s, 180 frames each, all probing clean. Stills at
0/60/120/179 in `baseline/cutA_*.png`, at the same frame indices as the stock
baseline so the two can be laid side by side.

- **TollTrail** — the ghosts of arrivals fill the field; the crust still assembles
  at the wall and the buffer strip beyond it is still visibly empty.
- **CrankTowerBloom** — the prediction in the docstring holds: the skyline becomes
  a solid ruler-sequence relief instead of a set of lines, and the crank draws
  itself as a starburst of its own history, hue-aged from HOT toward the cold end.
- **WanderBurn** / **WanderTunnel** — the two scale directions, `0.9985` and
  `1.0015`. Which is the default is an eyes decision and is **still open**.
- **CrankTowerPure** — decay 1.0, nothing ever forgotten.

Cut A is validated. It renders, it is deterministic, and the defect it shipped
with is fixed.

---

## Phase 4 — cut B: time-driven chunked render loop

> **CORRECTED IN PHASE 11.** The "8/8 scenes, 960 frames, all byte-identical"
> result below was measured while the driver was rendering frozen scenes, and
> `--verify` could not detect that because it compared two renders that were both
> frozen in the same way. The conclusion survives — all eleven scene families
> were re-verified on genuinely moving scenes after the fix — but the evidence
> quoted below is not the evidence that supports it. See phase 11.

`manim/scene/chunked.py`, driver `work/cut_b.py`.

### What changed

Stock manim derives the frame index from a float time progression:
`np.arange(0, run_time, 1/fps)`, with `dt` recovered by subtracting consecutive
`t`. Cut B inverts that. **The frame index is primary**, a render is a half-open
range `[n0, n1)`, time is `n/fps`, and **`dt` is exactly `1/fps` on every frame**.
Frame 0 is the initial state and takes no step, so frame `n` is the state after
exactly `n` steps — in a chunked run and a whole run alike. There is no `dt` in
the per-frame rate path at all.

That buys three things: ranges can be rendered by separate workers, a render
killed halfway can resume at a frame number instead of from the beginning, and a
rate written per frame means the same thing at every frame rate.

### The exactness question, answered honestly

**A chunk cannot start cold at its first frame.** These scenes are not closed-form
in `t`. Frame `n` depends on its whole history through four separate accumulators:

| accumulator | where | forgets? |
|---|---|---|
| seeded RNG streams | `Toll` `default_rng(11)` per spawn, `Wander` `default_rng(3)` per hop | **no** |
| integrated phase | `CrankTower` `phase += omega*dt` | **no** |
| accumulated geometry | crust front, tally, rung list, sink offset, hopper sites | **no** |
| feedback buffer | cut A | in principle, yes |

Only the last one forgets, so **warm-up replays from frame 0**. What the horizon
*does* buy is that during warm-up the scene must be *stepped* every frame but only
*composited* once the buffer is within reach — and compositing is the expensive
half, especially since cut A disables the static-image optimisation.

### What chunking found in cut A

Testing that claim is what exposed two real defects. Both were silent, both
predate cut B, and both made the buffer never forget at all.

**1. `astype(np.uint8)` truncates, so decay stalls.**
`clip(bg + (rgb-bg)*decay).astype(uint8)` does not converge. The cast truncates
toward zero, so a channel approaching the ground *from below* is pushed back down
as much as the decay pulled it up. With ground `#07090b` and decay 0.90 a channel
entering at 0 stalls at 2 — `11 -> (2-11)*0.9+11 = 2.9 -> 2` — and stays there
forever. Rounding instead of truncating moves the stall to 6 rather than removing
it. Measured residue: **9/255, permanent**.

The consequence is not academic: a trail never faded to the ground, it faded to a
permanent residue a few quanta off, so every frame the scene had ever drawn stayed
faintly visible for the rest of the render.

Fixed in `_decay_toward`: round, then force the step — any channel that should
have moved toward the ground but did not is moved one quantum by hand. Convergence
in at most 255 frames is guaranteed by construction.

**2. Hue rotation rotated the ground too.**
Hue was applied to absolute RGB, and ground `#07090b` maps to `(7.03, 8.97,
11.05)` — so every frame the hue nudged the whole field off the background while
decay pulled it back, and the two settled into a standoff. Measured: **~1% of
pixels stuck 10/255 off the ground, permanently**.

Fixed by rotating the difference from the ground rather than the absolute colour,
which makes the ground a fixed point by construction and is also what the knob is
documented to do — age the trail, not the field it sits on. The same `np.rint`
lesson applies to the cast after the rotation.

Both fixes are visible in the stills: the magenta/blue fringe on
`CrankTowerBloom`'s crank starburst was defect 2. The trail now ages within the
HOT-to-cold family, as documented.

Isolated convergence measurements after the fixes, from a random buffer:

| scene params | `horizon()` | reaches ground exactly at |
|---|---:|---:|
| TollTrail (decay .93, no scale, no hue) | 77 | frame 55 |
| CrankTowerBloom (.96, 1.0025, .0016) | 136 | frame 89 |
| WanderBurn (.90, 0.9985, -.0035) | 53 | frame 45 |
| WanderTunnel (.90, 1.0015, -.0035) | 53 | frame 45 |

Scale alone converges perfectly; hue alone was the sole blocker.

### `horizon()` is still not a sufficient warm-up — and the default is exact

Even with the buffer genuinely forgetting, **a `horizon()`-length warm-up is not
byte-exact**. Measured on `WanderBurn` (horizon 53, 120 frames, 4 chunks): 108 of
120 frames reproduce exactly and **12 do not** — the first 6 frames of each warmed
chunk. `horizon()` bounds how long *decay* takes to attenuate history below one
quantum; it does not bound *convergence*, because bilinear resampling under
`scale` diffuses a bright pixel into its neighbours and the content outlives its
own decay curve.

Rather than add a fudge margin that happens to pass on the scenes tested:

**The default is exact.** `warm=None` replays composition from frame 0 whenever
feedback is on. `--warm N` (or `--warm horizon`) is opt-in, prints
`NOTE: ... NOT guaranteed exact`, and should be checked with `--verify`.

### Verification: 8/8 scenes byte-identical

`work/cut_b.py --verify` renders whole and chunked and compares the **md5 of every
raw frame before any encoder touches it** — two mp4s can differ byte-for-byte
while showing identical pixels, and vice versa.

At 120 frames / 4 chunks, default settings:

```
pieces.py   CrankTower  Toll  Wander                     VERIFIED 120/120 each
cut_a.py    TollTrail  CrankTowerBloom  WanderBurn
            WanderTunnel  CrankTowerPure                 VERIFIED 120/120 each
```

**8 of 8 scenes, 960 frames, all byte-identical.** The opt-in bounded mode
correctly fails the same test (12/120 differ), which is the point of having it
report rather than assume.

Cost of exactness: redundant compositing. Four chunks of a feedback scene
composite 1.50x the frame count. Chunking buys parallelism and resumability, not
a reduction in total work — and for a feedback scene it never will.

> **CORRECTED IN PHASE 12 — it does not buy parallelism either.** Under exact
> replay every chunk composites from frame 0 to its *own end*, so the last chunk
> alone does the whole film's compositing while the other seven compete with it
> for cores. The wall clock of a chunked feedback render is therefore bounded
> below by the serial render, and the contention makes it worse. Measured on
> `OneRungPerRevolution`, 5634 frames at 1080p: **8 workers / 8 chunks took
> 34:39 wall and 10,480 s CPU; 1 worker / 1 chunk took 30:10 wall and 1,980 s
> CPU** — 5.3x the CPU to be *slower*. (The serial run was contended for most of
> its life and the 8-worker run was not, so the true gap is wider: the
> uncontended single-process rate of 0.248 s/frame puts serial at ~23:17.)
> **Chunking a feedback scene buys resumability, and only that.** Render them
> serial. Chunking still buys real parallelism for a scene with `decay = 0`,
> where `step_only == n0` and no chunk replays anything.

### Refused rather than approximated

`ChunkedScene.wait()` raises on a `stop_condition`. The frame count would depend
on scene state and so would not be knowable before rendering, meaning chunk
boundaries could not line up. Refusing beats silently rendering a different number
of frames in a chunked run than in a whole one.

---

## Phase 5 — cut C: per-object integrated phase

`manim/mobject/integrated_phase.py`, demos `work/cut_c.py`.

`CrankTower` already made the argument for one object. Cut C gives every object
its own accumulator, which is what lets a population respond to one signal without
moving as a block — 96 arms with 96 phases, each integrating its own rate, and
none of them ever *placed*.

Two rules, both load-bearing and both enforced by the API rather than by
convention:

**Rates are per frame, never per second.** `advance()` adds `rate` once per call
and a call is one frame. There is no `dt` in the module — not multiplied in, not
divided out. Changing the frame rate changes the duration of the piece rather than
silently rescaling every motion in it.

**Phase is integrated, never assigned.** `advance()` is `+=` and there is no
setter; `phase` is returned as a read-only view, so assignment raises. `wrapped()`
is derived on read and never written back — wrapping in place would throw away
"how many turns have happened" and is precisely how a phase quietly becomes a
position.

Verified: 10 frames at rate 0.1 gives exactly 1.0; a slowdown from rate 1.0 to
0.2·rate continues from 10.0 rather than jumping; `scale=0` holds position
exactly; `set_rate` leaves the phase untouched; two instances with the same seed
stay bit-identical across 25 frames; writing to `.phase` raises `ValueError`.

### The demo is the argument

`PhaseField` and `PhaseFieldSigned` are the same field, same seed, same rates,
same track, differing in one line — `ph.advance(scale)` versus
`phase = rate*scale*n`. They agree while the rate is steady and diverge the
instant it changes.

`Teleport` isolates it to a single arm with a hard rate cut at frame 60, both
conventions side by side with traced paths. The integrated arm keeps turning from
where it was, more slowly, and its trail stays a clean arc. The signed arm
**jumps** — its trail cuts a straight chord across the circle, a path it never
travelled. Nothing in the piece asked for a jump; the closed form put it there.

Stills at `baseline/cutC_*.png`, frames 0/60/120/179.

*(Caveat on the field pair: ticks are only drawn in the integrated branch, so the
tick marks are not part of the comparison. The arm angles are. `Teleport` is the
cleaner artifact and is the one to read.)*

---

## Regression, after all three cuts

The three stock pieces re-rendered at 720p30/6s on the fork at `ca9022d8`, stills
compared to `baseline/`:

```
CrankTowerS  TollS  WanderS   f0 f60 f120 f179   12/12 IDENTICAL
```

Cuts A, B and C add capability without touching what stock renders. The feedback
path only engages when a scene sets `clear_each_frame = False`, the chunked driver
is opt-in, and `IntegratedPhase` is a new module nothing existing imports.

## Phase 6 — cut D: the disorder dial

`Disorder` in `manim/mobject/integrated_phase.py`, demos `work/cut_d.py`.

Vera Molnar's 1% disorder: author the rule, then author a small deliberate
deviation from it, and the deviation is the content. Not noise on top of order — a
**second authored quantity** that happens to be small. `Wander` already did this
with one object; cut D makes it a dial any object can carry.

### The dial

One scalar in `[0, 1]`. Per-object magnitude is the dial times a seeded per-object
**rank**, exactly the way rates already work:

```
deviation_i = TAU * disorder * rank_i        rank_i ~ U[0, 1)
```

so the dial reads as a fraction of a turn: `0.01` spreads the population over 1% of
a turn (**3.60° at the worst object** — Molnar's figure, checked), and `1.0`
spreads it over a full turn, which is the same as having no law at all.

Rank is drawn once from its own seed and **held fixed across the whole ladder**, so
turning the dial up moves the same objects further along deviations they already
had rather than reshuffling who is odd. Verified: every object's amplitude scales
by exactly 20× going from `0.01` to `0.20`. That is what makes a ladder of renders
comparable frame for frame.

### Both shapes stay inside cut C's rules

| shape | what it is | how it enters the phase |
|---|---|---|
| `FIXED` | a **flawed lattice** — each object permanently a little off | baked into the accumulator once, at construction |
| `WANDER` | a **breathing lattice** — each object drifts around its lawful phase | a per-frame **increment**, added like any rate |

`WANDER` contributes the *exact difference* of its slow oscillation across the
frame, not a `cos` derivative. Differencing telescopes back to `amp·sin(wphase)`
exactly, so the deviation stays bounded by its amplitude however long the render
runs; a derivative would accumulate its own error and the "small" deviation would
slowly stop being small. Measured over 3000 frames: max deviation `0.253822`
against an amplitude bound of `0.253822` — bounded to the last digit.

The disorder increment is deliberately **not** multiplied by the signal `scale`.
The deviation is authored independently of the signal, so stopping the field does
not stop it breathing. That is the difference between a second authored quantity
and a modulation of the first — checked: `scale=0` holds the law and not the
wander.

Nothing is ever assigned. A disordered object is still never *placed*; it
integrates from somewhere slightly else.

### Seeded, and it survives `--verify`

This was the condition — an authored deviation must be reproducible or it is
noise. Cut B's frame-by-frame md5 comparison, 120 frames over 4 chunks:

```
D000  D001  D020  W001  W020  D001Trail  W001Trail    VERIFIED 120/120 each
```

**7 of 7, including both trail scenes.** The disorder rides through the chunked
renderer without a special case.

### Where the law stops being legible

The demo field's law is deliberately the most legible one available: **every arm
points the same way**, one rate and one modulation shared by all 144 arms, so at
`disorder = 0` the field is a single arrow repeated and the rule is readable from
any one frame.

Reading the ladder at frame 120 (`baseline/cutD_D0*_f120.png`):

| disorder | max deviation | reading |
|---|---:|---|
| 0.00 | 0° | one arrow repeated |
| 0.01 | 3.6° | reads as uniform; the deviation shows as colour, not angle |
| 0.02 | 7.2° | still uniform at a glance |
| 0.05 | 18° | angles visibly vary, shared direction unmistakable |
| 0.10 | 36° | variation obvious, shared direction still readable |
| **0.13** | **47°** | **ambiguous — the field starts reading as a mix** |
| 0.16 | 58° | a bias is detectable but the law is essentially gone |
| 0.20 | 72° | no shared direction; reads as random orientation |

**The threshold is ~0.13, and the law is gone by 0.16.** The last setting where a
viewer can still see there *is* a rule is 0.10.

There is a plausible geometric reason and I'd hold it loosely: a `Line` has 180°
symmetry, so orientation becomes uniform once the deviation range approaches 90°
(`disorder = 0.25`). Illegibility arriving at roughly half of that is consistent
with the law dying when the spread reaches about half the symmetry period. Whether
that generalises to marks with different symmetry is untested.

### The pairing: 1% written into a trail

`D001Trail` and `W001Trail` are the 1% ladder rung with cut A feedback on. A
permanent 1% error is exactly the thing a single frame cannot show, and this is
what the trail does with it: **each arm becomes a dial face**, a swept fan of its
own history, and the deviation appears as the *angular position of the bright wedge
within each fan*.

The two shapes separate clearly under a trail, and not in the way the still ladder
suggests:

- **`FIXED` reads better with a trail.** Because the error is permanent, an arm
  that is always 3° early is 3° early for all six seconds, so its whole fan is
  shifted and each cell carries a distinct, persistent signature. At frame 179 the
  field is a lattice of differently-oriented gold wedges — the flaw has become a
  property of the object, legible at a glance.
- **`WANDER` mostly cancels under a trail.** A wandering arm is correct on
  average, so its smear closes back on itself and the fan fills evenly. At frame
  179 the right-hand field is noticeably more homogeneous — fewer distinct wedges,
  more uniform teal.

So the two are not interchangeable settings of one effect, they are different
pieces, and the trail is what tells them apart:

> **`FIXED` is for a still or a trail — the deviation is a signature.
> `WANDER` is for motion — the deviation is a liveliness you feel rather than a
> mark you read.** Rendering `WANDER` over feedback largely throws away what makes
> it worth having.

That is an eyes judgement from these stills, offered as a reading rather than a
measurement. The stills are at `baseline/cutD_*.png`, frames 0/60/120/179.

---

## Phase 7 — cut E1: geometry fold

`manim/mobject/kaleidoscope.py`, demo `work/cut_e1.py`.

**Source note:** there is no `mirror.py` on this machine. The wedge geometry was
ported from superanimator's `--mirror` path — `choreograph.py` (wedge sizing,
copy count) and `render.py` (`tri`, `affine`) — which matches every ruling in the
brief. This is a port of that code, not a reimplementation from the description.

### The construction

One wedge of `pi/N` authored; **2N** images, alternating reflection. `2N` and not
`N` because reflection alone leaves every other wedge bare — the mirror *pair* is
the unit that tiles. Sector `k` spans `[k*wedge, (k+1)*wedge]`, and odd sectors
run backwards from their far edge:

```
ang = k*wedge + (wedge - th  if k odd  else th)
```

All three rulings carried across and checked:

1. **Odd images run backwards from the far edge.** Verified numerically for
   images 0,1,2,3,7 — each lands exactly on `(k+1)*wedge - th` or `k*wedge + th`.
2. **`th` folded into `[0, wedge]` every frame** by `fold()` (superanimator's
   `tri`), analytically, so it stays closed form and costs nothing at an
   arbitrary frame index. Reflecting rather than wrapping means an element
   reaching a seam turns back, and since the neighbour is its mirror the turn
   reads as continuing straight across.
3. **Reflect, then rotate, then translate, as one general affine.** The linear
   part is built first *including* the flip; translation is solved after.
   Determinants of the first four images: `[1, -1, 1, -1]` — the reflection's
   negative determinant is in the linear map, where it belongs, not patched up
   afterwards.

**Subpath packing held.** A contiguous source gives 32 subpaths in **one**
VMobject with zero submobjects; a 3-stroke motif gives 96 subpaths, still one
mobject. Cairo sees 1 object, not 32.

### Disorder is per IMAGE, not per element

A mandala's claim is that all 2N images are identical, so that is what the dial
breaks. The deviation is an angular offset on each image's placement angle,
carried in an `IntegratedPhase` over `2N` entries with `rate=0` — the images do
not turn on their own, and the only thing that moves them is the authored
deviation. Cut C's rules hold: integrated, per frame, never assigned. A
disordered image is in the wrong *place*, not the wrong *shape*.

Chunk-exact: `E000`, `E0006`, `E020` all **VERIFIED 90/90** frames over 3 chunks.

### The expectation did not hold — it went the other way

The prediction was that a rosette would tolerate *more* disorder than the arm
field's 0.13, because 2N images repeating one mark is a stronger law than 144
arms pointing one way.

**It tolerates roughly twenty times less.** At `disorder = 0.01` — invisible in
the arm field — the rosette is already visibly irregular.

The reason is that the dial is absolute (a fraction of a **full turn**) while the
rosette's law operates at the scale of the **wedge**, which at N=16 is 1/32 of a
turn. The same dial setting is therefore 2N times harsher on a rosette. "Stronger
law" turned out to mean "finer law", and finer laws are broken by smaller
absolute errors.

Finer ladder, deviation expressed as a fraction of the wedge:

| disorder | % of wedge | reading |
|---|---:|---|
| 0.000 | 0% | perfectly even |
| 0.002 | 6% | still reads as perfect |
| 0.004 | 13% | slight irregularity on a close look |
| **0.006** | **19%** | **irregularity plainly visible — spacing uneven** |
| 0.008 | 26% | clearly irregular, images beginning to clump |
| 0.010 | 32% | definite clumping |
| 0.20 | 640% | heavily clumped; reads as a scattered star |

**Two different laws are being read, and they have different thresholds:**

- *"All 2N images are identical"* — broken at **~0.006** (19% of the wedge).
- *"There is rotational structure here"* — survives past **0.20**. Even heavily
  clumped, it still reads as a rosette.

The arm field had only one claim and so only one threshold. That is the real
difference between the two demos, and it is more interesting than the prediction
would have been.

**The unifying number:** both thresholds sit at roughly 20-26% of the law's own
angular period. The arm field's period is 180° (a `Line` has 180° symmetry) and
it broke at 47° — 26%. The rosette's identity period is the wedge, 11.25°, and it
broke at 2.16° — 19%. The dial is absolute; legibility is relative to whatever
period the law is stated in. Stills at `baseline/cutE1_*.png`.

---

## Phase 8 — cut E2: buffer fold (branch `cut-e2-bufferfold`)

> **CORRECTED IN PHASE 11.** The exactness measurements in this section were
> taken through cut B's chunked driver while it was silently rendering *frozen*
> scenes — updaters were stripped before the frame loop ran. The feedback buffer
> still evolved, so the numbers below are not nonsense, but they describe a
> static drawing decaying, not a moving piece. **The headline conclusion here —
> that the fold made chunk-exactness easier and `horizon()` was sufficient and
> conservative — is wrong.** Redone on a moving scene, a `horizon()`-length
> warm-up gets an entire chunk wrong. See phase 11. The *description* of what the
> fold does, and the corrected idempotence claim, both stand.

`manim/camera/buffer_fold.py`, wired into cut A's feedback path, demo
`work/cut_e2.py`.

E1 folds geometry, so it can only fold things that are *objects*. E2 folds the
**feedback buffer** — the previous frame, reflected and rotated into 2M images
before it is composited back as this frame's ground. What that buys is the thing
the geometry path cannot do at all: **one continuous mark that never repeats
paints a symmetric rosette purely by moving**, and its trail is the mandala.

Same fundamental domain and same alternating reflection as E1, resolved per pixel
instead of per object. The map depends only on `M`, the frame size and the centre
— never on contents or frame number — so it is built once and applied as a
gather, which is also what makes it trivially deterministic.

### A claim I got wrong and had to correct

The first version of the module asserted the fold was *idempotent* on the
fundamental wedge: inside sector 0, `k = 0` and `local = theta`, so the source
coordinate is the destination coordinate and the sample should be the identity.

Analytically true, numerically false. `r` and `theta` come out of
`hypot`/`arctan2` and go back through `cos`/`sin`, and the round trip lands a
fraction of a pixel off — so under bilinear it is a real blend. Measured on
random noise at M=10, `fold(fold(x)) != fold(x)` in **both** sampling modes.

What is true is weaker and still useful: repeated folding **converges to a fixed
point rather than diverging** — 51 applications under bilinear, 3 under nearest.
The blur is bounded and self-limiting, not cumulative without end. The docstring
now says that instead.

### Exactness — run first, as instructed, and the worry was backwards

The concern was that a fold is a resample at arbitrary wedge angles landing off
pixel centres, and cut B had already found bilinear diffusion outliving its own
decay curve.

**Default (exact) mode: `WanderFold` and `WanderFoldNearest` both VERIFIED
90/90.** Expected — full composite replay from frame 0 reproduces every
operation.

The interesting result is the **bounded** mode. Run long enough to actually
exercise it (300 frames against a horizon of 182, so the last chunk genuinely
starts cold):

| warm-up | frames wrong (of 300) |
|---:|---|
| 182 (`horizon`) | **0 — exact** |
| 90 | **0 — exact** |
| 40 | 27 |
| 20 | 87 |
| 10 | 117 |
| 5 | 132 |

So with the fold, `horizon()` is **sufficient, and about two to four times more
conservative than necessary** — the real requirement sits between 40 and 90
frames. Compare the unfolded case (`WanderBurn`, decay 0.90, horizon 53) where
`horizon()` was **insufficient**, missing 12 of 120 frames.

The fold made chunk-exactness *easier*, not harder, and the reason is that the
fold is aggressively **lossy**. Every frame it discards everything outside the
fundamental wedge and rewrites it from the wedge — at M=10 that is 95% of the
frame overwritten per frame. History dies far faster than the decay curve alone
predicts. The plain `scale` resample, by contrast, *advects* content without
destroying it, which is exactly why it outlived its decay curve.

**Nothing was tuned.** The default remains full replay from frame 0, `--warm`
remains opt-in and still announces that it is not guaranteed exact. That
`horizon()` happens to be sufficient at these fold settings is a measurement on
one scene at one `M` and one decay, not a derivation, and it is not enough to
change a default on.

### What it looks like

`WanderFold` (M=10, 20 images, decay 0.97) is the pairing worth having. The
wanderer — the one thing in `Wander` that is not quantised, never lands on a
site, and never repeats — draws a symmetric 20-pointed star out of nothing but
its own history. At frame 60 the rosette is still assembling and reads as a few
disconnected gold hooks; by frame 179 it has closed into a figure. The single
un-folded arm visible at lower-left is the wanderer's *current* position, the one
piece of the trail that has not yet been folded — the live edge of the drawing.

The hopper lattice folds too, into concentric ring structure, so the piece keeps
its quantised-versus-continuous contrast: discrete stamps arranged in rings,
one continuous line crossing them.

`TollFold` is the control and confirms the reading. `Toll` is already a field of
many marks with no single continuous thing to trace, so folding it produces a
dense ordered mandala rather than a figure emerging — more order, no new subject.
Folding rewards a piece that has **one** thing worth tracing.

Stills at `baseline/cutE2_*.png`.

---

## Phase 9 — cut E3: both folds (branch `cut-e2-bufferfold`)

`work/cut_e3.py`. Geometry fold at N=16, buffer fold at M=10, deliberately
incommensurate; plus the matched N=M=16 control.

### The arithmetic

The geometry at N=16 emits 2N=32 images, so its angular period is
`2*pi/32 = 11.25 deg`. The buffer fold at M=10 has a fundamental wedge of
`pi/10 = 18 deg`. Eighteen is not a multiple of 11.25, so the buffer's wedge
contains **1.6 geometry periods** — what gets replicated is a fragment that does
not tile the thing it came from. `18/11.25 = 8/5`, so the beat envelope closes
after 5 buffer wedges = 8 geometry periods = **90 degrees**, predicting a 4-fold
variation riding on top of the 20-fold figure.

The control at M=16 gives a buffer wedge of `pi/16 = 11.25 deg` — exactly the
geometry's own period. The two fundamental domains coincide, so the buffer fold
should reproduce the pattern it was handed and add nothing.

### Which is which

- **`Beat1610` — incommensurate.** 20 petals of **visibly unequal width**, dark
  radial seams at irregular intervals, and a rim of arcs that does **not** line
  up with the petal boundaries. The inequality varies slowly around the ring
  rather than randomly, which is what a beat looks like and is consistent with
  the predicted 90-degree envelope.
- **`Matched1616` — the control.** 32 regular, evenly spaced petals; the rim arcs
  align with the petals; one coherent symmetry throughout. Exactly as predicted:
  the buffer fold added no structure the geometry did not already have.

So the control did its job — it confirms that the irregularity in `Beat1610` is
the interference and not an artefact of running two folds at once.

Both are chunk-exact: **VERIFIED 90/90** over 3 chunks.

### The honest reading

It is neither the best thing in the project nor mud. Two things are true:

**The beat is real and it is structure, not noise.** The petal widths vary
periodically, and that variation is a quantity neither fold produces alone. As a
demonstration that the moire idea transfers from space to time, it works.

**Both E3 variants lose what made E1 good.** E1's rosette is crisp thin strokes
with visible mirror pairing at the seams. Under accumulation both variants become
broad soft petals — the linework is gone, replaced by mass. E3 is a different
aesthetic from E1, not an enhancement of it. If the appeal of the geometry fold
was the drawing quality, E3 trades it away.

And a caution about the beat specifically: at a glance `Beat1610` reads as
`Matched1616` *slightly wrong* rather than as its own object. The interference is
legible once you know to look for unequal petals; it does not announce itself.
That is the same failure mode as cut D at low disorder, and it suggests the
mismatch wants to be larger — M=7 or M=6 against N=16 — before the beat becomes
the subject rather than a defect. Untested; worth a render before deciding
anything.

Given all that: **the matched control is the better still, and the incommensurate
one is the more interesting film.** The beat's slow variation around the ring is a
temporal quantity, and a single frame is the worst possible way to look at it —
which is exactly the argument for judging this one in motion rather than from the
stills here. `Beat1610Hue` is also rendered, ageing the history as it folds so the
interference reads in colour as well as placement.

Stills at `baseline/cutE3_*.png`.

---

## Phase 10 — cut F: re-denominating the dial, and a bigger mismatch

### F1 — `slack`, and the 20-26% rule tested on four laws

Cut E1's result was a units result. `disorder` is a fraction of a **full turn**,
an absolute quantity; a rosette's law lives at the scale of its **wedge**. So the
same setting is 2N times harsher on a rosette, and the two ladders were never
comparable.

`Disorder` now takes a second denominator. They are deliberately **different
words**, not one word with a flag, because a reader must never have to guess
which is meant:

| parameter | denominated in | meaning |
|---|---|---|
| `disorder` | a full turn | absolute — the same angle whatever the scene is |
| `slack` + `period` | the law's own period | relative — "deviate by 0.20 of my own period" |

They convert as `disorder * TAU == slack * period`, and giving both, or `slack`
without `period`, or `period` without `slack`, all raise. The period is
**declared by the scene**, never inferred — the class has no way to know what law
a scene thinks it is obeying. (`Kaleidoscope` is the one exception, and it is not
an assumption: for a 2N-image rosette the wedge *is* the law's period by
construction.)

The turn-denominated form is untouched; every cut D and E1 scene still renders
and still verifies.

#### The test

Four laws, periods spanning 32x, the *same* six-rung slack ladder on all four so
they are comparable rung for rung. 28 scenes, one seed.

| law | period | breaks at (slack) |
|---|---:|---:|
| arm field — 144 arms one way (`Line`, 180° symmetry) | 180° | **0.20 – 0.25** |
| rosette N=8 — 16 images | 22.5° | **~0.20** |
| rosette N=16 — 32 images | 11.25° | **~0.15** |
| rosette N=32 — 64 images | 5.625° | **0.15 – 0.20** |

Read from the stills, with the rosettes unrolled to polar (angle across, radius
down) so image-to-image spacing is directly comparable across N — at N=8 a period
is 22.5° and at N=32 it is 5.625°, so a fair comparison cannot be made at a fixed
zoom.

The two historical numbers convert into the same band:
cut D's arm field, 0.13 turn ÷ 0.5 turn period = **0.26 slack**; cut E1's N=16
rosette, 0.006 turn ÷ 0.03125 turn period = **0.19 slack**.

#### The rule holds — with a stated limit on the claim

**All four laws stop being legible between 0.15 and 0.25 of their own period**,
across periods from 5.625° to 180°. In turn-denominated units those same four
thresholds span 0.0026 to 0.125 — a factor of 48 — so the period denominator is
doing real work and is not a rescaling that flatters itself.

What must not be claimed: the ladder has 0.05 resolution and the readings are eye
judgements, so **0.15 and 0.20 are not distinguishable here**. The finding is "all
four fall in 0.15–0.25", not "all four are 0.20".

There is a *hint* that coarser laws tolerate slightly more — the arm field at
0.20–0.25 against N=16 at 0.15 — but that is one rung, inside the resolution, and
should not be reported as a trend. A ladder at 0.02 steps between 0.10 and 0.30
would settle it; that is the next experiment, not a conclusion from this one.

### F2 — M=7 and M=6, against E1 alone

Beat arithmetic, geometry period 11.25°:

| buffer | wedge | ratio | envelope closes |
|---|---:|---:|---:|
| M=10 | 18.000° | 8/5 | 90° (4-fold) |
| M=7 | 25.714° | 16/7 | **180° (2-fold)** |
| M=6 | 30.000° | 8/3 | 90° (4-fold) |

**M=7 gives the most legible beat**, as predicted — a 2-fold envelope reads as a
slow asymmetry across the whole figure rather than as jitter. M=6 shares M=10's
4-fold envelope and reads much like it despite the far larger wedge, which
suggests it is the *envelope period*, not the size of the mismatch, that governs
whether a beat reads as structure.

All new scenes chunk-exact: `Plain16`, `Beat167`, `Beat166`, `Beat167Crisp` —
**VERIFIED 90/90** over 3 chunks.

#### The crispness question — and the answer is that it was a false trade

Comparing each variant against `Plain16` (E1 alone, no fold, no feedback) makes
the cost obvious: E1 alone is line drawing — thin strokes, visible mirror pairing
at the seams, distinct rim arcs. All three beat variants are mass and glow.

But the cause is **not the fold**. It is the *accumulation*. At `decay = 0.96` the
buffer holds ~150 frames and that mass buries the strokes. `Beat167Crisp` is the
same beat at `decay = 0.85`: the cross-strokes and rim arcs survive inside the
petals **and the beat is still there**.

So the trade-off in the earlier E3 renders was never necessary — it conflated two
independent choices, fold and memory length. It is still not free: the fold's
resampling softens things, and `Beat167Crisp` remains softer than `Plain16`. But
the honest statement is that **most of what E3 appeared to cost was the decay
constant, not the kaleidoscope**.

Films at `work/pairs/` (gitignored — regenerate with `cut_f2.py`):
`pair_Plain16_vs_Beat167.mp4`, `..._Beat166.mp4`, `..._Beat1610.mp4`,
`..._Beat167Crisp.mp4`. Stills at `baseline/cutF1_*.png`, `baseline/cutF2_*.png`.

### Provenance

Corrected in `manim/mobject/kaleidoscope.py`: **there is no `mirror.py`** anywhere
on this machine. The source is `superanimator/choreograph.py` (`wedge = pi/mirror`,
`copies = 2*mirror`) and `superanimator/render.py` (`tri()`, `affine()`), now named
function by function. If a `mirror.py` turns up later and disagrees, the module
needs re-checking against it.

---

## Phase 11 — cut G

### G1 — the legibility metric FAILED. No finer ladder was run.

Every threshold in cuts D, E1 and F1 was read by eye. The plan was to replace
that with a criterion and only then run a 0.02 ladder. The criterion does not
work, so **the ladder was not run**.

#### What was built

Every law here is a **symmetry operation** — some transform `T` the image should
be invariant under — so legibility can be one number for all of them:

    L = corr(I, T(I))            Pearson

    arm field    "every cell is identical"    -> translate by one lattice pitch (44.58 px)
    2N-rosette   "these images are one image" -> rotate by 2*wedge = 2*pi/N

(2*wedge, not wedge: adjacent images are *mirrored*, so one wedge maps an image
onto its own reflection. Two lands like-on-like.)

Rosettes are measured on a polar unroll where the rotation is a circular shift
and has no edge effects at all.

#### One confound found and removed

Nearest-neighbour polar sampling scored a **perfect** rosette at only 0.75-0.82
instead of ~1.0 — it was measuring raster aliasing as if it were disorder, because
rotating a figure drawn on a pixel grid resamples its thin strokes differently.
Bilinear sampling lifts slack-0 to 0.89-0.96. That is a real improvement and it
is why the failure below can be blamed on the metric rather than on the sampling.

#### The measurements (bilinear, `f120` stills, cut F1 renders)

| slack | Arm (orientation) | R08 | R16 | R32 |
|---|---:|---:|---:|---:|
| 0.00 | 0.8284 | 0.8899 | 0.9438 | 0.9619 |
| 0.05 | 0.8043 | 0.7662 | 0.8985 | 0.9485 |
| 0.10 | 0.7716 | 0.6002 | 0.7912 | 0.9122 |
| 0.15 | 0.7391 | 0.5040 | 0.6915 | 0.8621 |
| 0.20 | 0.7033 | 0.4480 | 0.5971 | 0.8084 |
| 0.25 | 0.6516 | 0.4209 | 0.5403 | 0.7558 |
| 0.35 | 0.5118 | 0.3684 | 0.4790 | 0.6678 |

#### Why it fails — three independent ways

**1. No absolute threshold exists.** For each law, the L-value the metric would
have to cross inside the eye's band:

| law | eye band | required L range |
|---|---|---|
| Arm | 0.20-0.25 | 0.703 - 0.652 |
| R08 | 0.175-0.225 | 0.476 - 0.435 |
| R16 | 0.125-0.175 | 0.741 - 0.644 |
| R32 | 0.15-0.20 | 0.862 - 0.808 |

The intersection of those four ranges is **empty** — `[0.808, 0.476]` is not an
interval. No single cutoff can agree with the eye on all four.

**2. No relative criterion either.** Normalised over each law's own range, the
curves are different *shapes*:

```
Arm  1.00 0.92 0.82 0.72 0.60 0.44 0.00
R08  1.00 0.76 0.44 0.26 0.15 0.10 0.00
R16  1.00 0.90 0.67 0.46 0.25 0.13 0.00
R32  1.00 0.95 0.83 0.66 0.48 0.30 0.00
```

R08 has already fallen 56% of its range by slack 0.10, where R32 has fallen 17%.
A "50% of the way down" knee gives 3/4 in band and misses R08 by a factor of two
(0.091 against an eye band of 0.175-0.225). The curves also have not bottomed out
by 0.35, so "the way down" depends on where the ladder happens to stop — the
criterion is not even well defined.

**3. It is not one criterion.** The arm field needed a *different* metric
entirely. Autocorrelation under translation put its knee at 0.090; only
orientation concentration put it at 0.232, inside the band. Two metrics for four
laws is not the thing that was being built.

The spectral alternative was no better: knees at R08 0.111, R16 0.161, R32 0.227
against eye bands of 0.175-0.225, 0.125-0.175, 0.15-0.20 — also 2/4.

#### Why, in one sentence

**The metric measures registration; the eye measures identity.** Correlation asks
"do the images land on each other". A viewer looking at N=8 — sixteen large,
widely separated images — compares them *pairwise* and sees the same shape
slightly misplaced, which still reads as a law. Correlation cannot represent that
distinction: to it, "same shape, moved" and "different shape" are the same
failure. The disagreement is therefore largest exactly where images are big and
few, which is exactly what R08 shows.

**Consequence: the F1 thresholds stand as eye readings, with their 0.05
resolution, and the question of whether coarse laws tolerate more than fine ones
remains open.** A finer ladder would not settle it — it would just produce rungs
closer together than the instrument that reads them. Settling it needs either a
metric that models identity rather than registration, or a different experimental
design (forced-choice between two rungs, several observers), and neither is a
render.

---

## Still open

- **`WanderBurn` vs `WanderTunnel`** — which scale direction is the default. Both
  render, both are committed, both have stills at 6s and 14s. Eyes decision.
- **A measured warm-up bound.** `--warm horizon` is 6 frames short on `WanderBurn`.
  A bound that is *derived* rather than tuned would make bounded chunking usable;
  the current honest position is that the exact default costs redundant
  compositing and that is that.

---

## Phase 12 — cut T: the glyph thread

Three findings that generalise past this thread, then the restore and the film.

### T5a — the envelope law: `envelope = 180 deg / gcd(N, M)`

Every beat measured in this project — E2, E3, F2, T4, T5 — is one equation, and
it was never written down because each case was solved by hand.

A geometry fold at `N` emits `2N` images, so its angular period is `180/N`
degrees. A buffer fold at `M` emits `2M`, period `180/M`. The envelope is the
smallest angle that is a whole number of both:

    envelope = lcm(180/N, 180/M) = 180 / gcd(N, M)

**Verified numerically over all 1600 pairs `N, M` in 1..40: zero mismatches.**
It reproduces every case previously read off a render:

| N | M | gcd | envelope | where |
|---:|---:|---:|---:|---|
| 16 | 10 | 2 | 90 deg | F2 `Beat1610` |
| 16 | 7 | 1 | **180 deg** | F2 `Beat167` |
| 16 | 6 | 2 | 90 deg | F2 `Beat166` |
| 16 | 16 | 16 | 11.25 deg | E3 `Matched1616` |
| 6 | 7 | 1 | **180 deg** | T5 outer |
| 7 | 7 | 7 | 25.71 deg | T5 middle (matched) |
| 5 | 7 | 1 | **180 deg** | T5 inner |

**It settles F2's own open puzzle.** F2 recorded that M=6 "shares M=10's 4-fold
envelope and reads much like it despite the far larger wedge, which suggests it
is the *envelope period*, not the size of the mismatch, that governs whether a
beat reads as structure." That reading was right and now has a reason:
`gcd(16, 6) = gcd(16, 10) = 2`, so both give exactly 90 degrees. The size of the
mismatch is not what the eye is reading; the gcd is.

**The consequence worth stating: the envelope is quantised, not tunable.** The
only values reachable are `180/g` for integer `g` — 180, 90, 60, 45, 36, 30,
25.714, 22.5, ... There is no way to ask for a 120-degree envelope. So a 2-fold
envelope (180 deg, F2's best) is *exactly the coprime case*, and the design rule
is: **choose M first, then N is only a coarse/fine choice** — coprime to M for
the beat, a multiple of M for matched. At M=7 every N from 1..40 except 7, 14,
21, 28, 35 gives 180 degrees, so "which N" is a question about image count and
image size, never about the beat.

### T5b — a per-frame buffer operation cannot accumulate past the horizon

`feedback_hue` is turns *per frame*, and the obvious way to report it is to
integrate over the film. For T5 that integral is **1122 degrees**, three full
turns, which sounds like a lot and means nothing.

The rotation is applied to the *decayed buffer*, and the buffer forgets. Nothing
survives 5634 frames to be rotated 1122 degrees. What a viewer can see is the
hue difference between a fresh mark and the oldest history still visible, which
is `rate x horizon`:

| drawn arc | decay | horizon | visible travel |
|---:|---:|---:|---:|
| 0.00 | 0.9600 | 136 | **27.1 deg** |
| 0.50 | 0.9200 | 67 | 13.3 deg |
| 1.00 | 0.8800 | 44 | 8.8 deg |

**This is general to every per-frame operation on the feedback buffer, not just
hue.** `scale` has the same property — 0.9985 per frame is 0.105 over 1500
frames and 0.80 over a 136-frame memory, and only the second number describes
anything anyone sees. It is why the T4b Burn had to be re-denominated when its
decay changed: the per-frame constant is not the quantity, `constant^horizon`
is. Report per-frame knobs as their effect across the memory, and treat any
film-length integral of one as a units error.

### T5c — `Features.load()` synthesises silently, and what that looks like

`deck.Features.load(path)` falls back to `cls.synth(duration=45.0, ...)` when
`path` does not exist. It does not warn and it does not raise. That is a good
default for a demo — every scene runs with nothing but manim installed, which is
what the docstring promises — and a live hazard for a deliverable.

Recorded as a **symptom**, because the fix is obvious and recognising it is not:

- the track is suddenly **45 seconds** long whatever song was supposed to be there;
- onset count is wrong by a factor of ~3 (198 instead of 650);
- **everything keyed to onsets bunches into the first third of the film** and the
  rest is empty;
- `f.duration` reads 45.0;
- no error, no warning, no traceback, and the render completes normally.

The trigger here was a relative path — `"work/features_mm26.json"` resolves
against the cwd, and `cut_b.py` runs from the repo root while a probe runs from
`work/`, so the same string meant two different files. `cut_t5.py` now resolves
against `Path(__file__)` and refuses to build if the file is missing or the
duration is not the song's.

### T5d — memory cannot be per-layer. The brief asked for it and was wrong.

T5's rings were specified as quieting inward through "smaller GSCALE, lower
stroke opacity, shorter memory". The first two are per-layer properties. The
third is not: **decay belongs to the single feedback buffer and the buffer is
the whole frame**, so there is exactly one memory in a scene and every layer
shares it.

What a layer can control is how much it deposits per frame. A mark redrawn in
the same place converges to `a/(1 - (1-a)d)` of full brightness, so stroke
opacity sets both the level it reaches and how many frames it takes to get
there. That is what the inward quieting actually is — an opacity effect wearing
a memory costume — and the distinction matters because the two come apart the
moment anything stops being redrawn.

