# manimfork — a lathe

Manim Community Edition v0.20.1 with the explanatory-video machinery cut away,
leaving a small Cairo engine for abstract art. What survives is the part of manim
that is good at exact, lawful, countable construction: an object is never
*placed*, it integrates from where it was, and every quantity in a piece is
authored rather than tuned.

The reasoning is in **[NOTES.md](NOTES.md)** — twelve phases of it, including the
results that came out wrong. Most forks publish code and no reasoning. This one
is mostly the reasoning; the code is what the reasoning produced.

---

## What was removed, and why

The brief was "no text, no LaTeX, no axes, no animation queue" — so the audit
asked which modules actually *execute during a render*. The answer was **21 of
166**. Eight cuts followed, each taken separately with its cascade recorded in
`work/cascade_<name>.txt`.

| cut | what went | lines |
|---|---|---:|
| text / Tex / LaTeX | typesetting, and 13 modules forced out with it | 15,917 |
| three_d | 3D scenes, cameras, mobjects | 2,882 |
| opengl | the entire second renderer and its shaders | 11,139 |
| caching | the partial-movie hash cache | 468 |
| cli | the `manim` command and its config plumbing | 903 |
| animation | the `play()`/`Animation` queue | 5,783 |
| sweep, sweep2 | everything the first seven left unreachable | 3,800 |

**90 Python modules, 40,892 lines.** Modules under `manim/` went 168 → 76.

The cost is stated rather than glossed: removing `Tex`/`Text` also took
`graph`, `matrix`, `table`, `number_line`, `coordinate_systems` and the whole
`graphing` subsystem, because in stock manim anything that can *label* itself
imports the thing that draws labels. For this project that cost is zero. For
anyone else it would be serious, and it is why this cannot be handed to a
different project unchanged.

**The delete pass moved no pixels.** Three stock pieces re-rendered at 720p30 and
compared to `baseline/` frame-for-frame: **12 of 12 stills byte-identical** by
md5. Verified against pixels, not against a test suite — a coverage number tells
you a line ran, not that the tower still has the right skyline.

### The one thing that came back

Cut T1 restored the **Pango path only** — `Text` and `MarkupText`, plus
`svg_mobject` because `Text` is built on it. It is deliberately narrower than
what was deleted: a **glyph geometry source**, not a way to render words. A glyph
enters as a point array at construction and the mobject it came from is thrown
away, so no `Text` is alive at render time and no frame contains a readable word.
The thirteen forced casualties stayed deleted, because they are machinery for
*labelling*, and a label is a thing you read. LaTeX is not a dependency of this
fork and must not become one again.

---

## What was added

| cut | module | what it is |
|---|---|---|
| A | `manim/camera/feedback.py` | **frame feedback** — a third possible ground for a frame: the last *composited* frame, decayed, scaled and hue-rotated. All three knobs are per frame, never per second. |
| B | `manim/scene/chunked.py` | **chunked, time-driven render** — the frame index is primary, a render is a half-open range `[n0, n1)`, and `dt` is exactly `1/fps` on every frame. |
| C | `manim/mobject/integrated_phase.py` | **per-object integrated phase** — `advance()` is `+=` and there is no setter. Phase is integrated, never assigned. |
| D | `Disorder` (same module) | **the disorder dial** — Vera Molnár's 1%, as a second *authored* quantity rather than noise on top of the first. |
| E1 | `manim/mobject/kaleidoscope.py` | **geometry fold** — one wedge of `pi/N` authored, `2N` images, alternating reflection, each built as one general affine. |
| E2 | `manim/camera/buffer_fold.py` | **buffer fold** — the same fold applied per pixel to the feedback buffer, so one continuous mark that never repeats paints a rosette purely by moving. |
| F | `slack` + `period` | **a second denominator** for the dial — deviation as a fraction of the law's own period rather than of a full turn. |
| T | `work/glyphs.py` | **glyphs as a shape source** — outlines with their counters intact, stroked never filled, normalised so scripts are comparable. |

Everything is opt-in. Feedback engages only when a scene sets
`clear_each_frame = False`, the chunked driver is a separate entry point, and the
new mobject modules are imported by nothing that already existed. The stock
pieces still render byte-identically after all of it.

---

## Findings

Each links into [NOTES.md](NOTES.md), where the measurement is.

- **The envelope law: `envelope = 180° / gcd(N, M)`.** Every beat measured in the
  project — E2, E3, F2, T4, T5 — is one equation, and it was solved by hand five
  times before it was written down. Verified over all 1600 pairs `N, M` in 1..40
  with zero mismatches. The consequence is that the envelope is **quantised, not
  tunable**: only `180/g` is reachable, so a 2-fold envelope is *exactly* the
  coprime case. → [T5a](NOTES.md#t5a--the-envelope-law-envelope--180-deg--gcdn-m)

- **Chunking a feedback scene buys resumability and nothing else.** Under exact
  replay every chunk composites from frame 0 to its own end, so the last chunk
  alone does the whole film's compositing while the others compete with it for
  cores. Measured at 5634 frames / 1080p: 8 workers took **34:39 wall and
  10,480 s CPU**; 1 worker took **30:10 wall and 1,980 s CPU** — 5.3× the CPU to
  be slower. → [phase 4](NOTES.md#phase-4--cut-b-time-driven-chunked-render-loop)

- **The frozen-scene bug, and two complementary blind spots.** The chunked driver
  was rendering frozen scenes, and `--verify` could not detect it because it
  compared two renders that were frozen in the same way; `assert_motion` had the
  opposite blind spot. Both checks passed and the film was still. Two sections of
  NOTES.md carry **CORRECTED** banners rather than being quietly edited to look
  right. → [phase 11](NOTES.md#phase-11--cut-g)

- **`astype(np.uint8)` truncates, so decay never converges.** A channel
  approaching the ground from below is pushed back down as much as decay pulled
  it up; with ground `#07090b` and decay 0.90 it stalls at 2 and stays there
  forever. Measured residue **9/255, permanent** — so every frame the scene had
  ever drawn stayed faintly visible for the rest of the render. Rounding instead
  of truncating moves the stall, it does not remove it.
  → [phase 4](NOTES.md#what-chunking-found-in-cut-a)

- **Hue rotation on absolute RGB rotates the background too.** Ground `#07090b`
  is not a fixed point of a hue rotation, so hue nudged the whole field off the
  background while decay pulled it back, and the two settled into a standoff:
  **~1% of pixels stuck 10/255 off the ground, permanently.** Fixed by rotating
  the *difference* from the ground, which makes the ground a fixed point by
  construction and is what the knob was documented to do — age the trail, not the
  field it sits on. → [phase 4](NOTES.md#what-chunking-found-in-cut-a)

- **Legibility thresholds sit at 0.15–0.25 of a law's own period**, across four
  laws with periods spanning 32×. The metric built to replace the eye **failed** —
  it measures registration, the eye measures identity — so the finer ladder was
  not run and the thresholds stand as eye readings at 0.05 resolution.
  → [F1](NOTES.md#f1--slack-and-the-20-26-rule-tested-on-four-laws),
  [G1](NOTES.md#g1--the-legibility-metric-failed-no-finer-ladder-was-run)

---

## Scope

This is a personal instrument, published because the notes are worth reading. It
is **not maintained as a general-purpose renderer** and no support is offered.

Not present, by design rather than by omission:

- no LaTeX, no `Tex`/`MathTex`, no `DecimalNumber`, no axes or graphing
- no animation system — no `play()`, no `Animation`, no timeline
- no 3D, no OpenGL renderer, no shaders
- no CLI (`manim …` does not exist here; scenes are driven from `work/*.py`)
- no partial-movie caching
- single-threaded Cairo — and per the finding above, chunking will not fix that
  for a feedback scene

Who it is for: anyone who wants **frame feedback, integrated phase, an authored
disorder dial, or a kaleidoscopic fold**, and would rather read how they were
verified than take it on trust. If you want to make explanatory math videos, you
want [Manim Community Edition](https://github.com/ManimCommunity/manim), not
this.

---

## Lineage and licence

Forked from **[Manim Community Edition](https://github.com/ManimCommunity/manim)
v0.20.1**, at commit
[`1157b746`](https://github.com/ManimCommunity/manim/commit/1157b746c37130685e0a02d8aa0871d1f164d5f4).
Kept as a standalone repository rather than a GitHub fork, because after 90
modules and ~40.9k lines deleted this is not a contribution branch and should not
sit in Manim's network as though it were. [FORK.md](FORK.md) records the
divergence commit by commit.

**Unaffiliated with, and not endorsed by, the Manim Community.** The name "Manim"
belongs to that project and is used here only to say what this came from.

MIT, throughout:

- [`LICENSE`](LICENSE) — Copyright (c) 2018 3Blue1Brown LLC
- [`LICENSE.community`](LICENSE.community) — Copyright (c) 2024, the Manim Community Developers
- [`LICENSE.fork`](LICENSE.fork) — changes made in this fork

Both upstream licence files are present and unmodified.
