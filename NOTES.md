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

## Cut B — time-driven chunked render loop

*(pending — appended when it lands)*

Carried in from cut A: the feedback buffer is the one piece of per-frame state
that is not stateless, so a chunk cannot simply start at its first frame. It must
fast-forward through `horizon()` frames without capture before it begins writing.

## Cut C — per-object integrated phase

*(pending — appended when it lands)*
