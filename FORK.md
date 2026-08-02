# FORK

Where this diverged from Manim Community Edition, and what each commit did.

## Divergence point

    upstream  ManimCommunity/manim
    tag       v0.20.1
    commit    1157b746c37130685e0a02d8aa0871d1f164d5f4
              "Prepare new release: `v0.20.1` (#4615)"

Everything below is this fork. Nothing above it was modified. Upstream history is
retained in this repository so `git log 1157b746..HEAD` gives exactly the
divergence and nothing else — but the repository is **standalone, not a GitHub
fork**, so it does not appear in Manim's network graph.

To diff the whole fork against stock:

    git diff 1157b746 HEAD -- manim/

---

## Phase 0–1 — harness and audit

| commit | what |
|---|---|
| `49f76fe6` | Work harness, plus four baseline stills per piece (frames 0/60/120/179) rendered at 720p30 against **unmodified** v0.20.1. Everything after this is measured against those pixels. |
| `622b2f5a` | Three independent module audits — AST scan, import-time, and `sys.settrace` over a real render — merged into `work/audit_final.json`. Result: **21 of 166 modules execute during a render**; 19 more are dead to the render but live to the CLI; 13 are dead to both. |

## Phase 2 — the delete pass

Eight cuts, taken separately so each one's cascade is attributable. The cascade —
modules that died because they *imported* something targeted, not because they
were targeted — is recorded per cut in `work/cascade_<name>.txt`. **Six of the
eight cascade files are empty**, which is a result and not an oversight.

| commit | cut | modules | edited | lines | forced casualties |
|---|---|---:|---:|---:|---:|
| `28c63eb1` | **text / Tex / LaTeX** — typesetting removed. By far the most expensive cut, and the only one whose cost is not obvious from its name: it took `graph`, `matrix`, `table`, `number_line`, `coordinate_systems`, `probability`, `brace`, `vector_space_scene` and the rest of `graphing` with it, because anything that can label itself imports the thing that draws labels. | 21 | 5 | 15,917 | **13** |
| `c3acb525` | **three_d** — 3D scenes, cameras and mobjects. | 7 | 3 | 2,882 | 0 |
| `f9095386` | **opengl** — the entire second renderer, its mobject hierarchy and its shader tree (41 non-Python files). | 15 | 34 | 11,139 | 0 |
| `57d3825a` | **caching** — the partial-movie hash cache. | 2 | 1 | 468 | 0 |
| `7b2fc5f3` | **cli** — the `manim` command and its config plumbing. Cut last among the "real" targets precisely because the audit separated CLI-reachable from render-reachable; deleting on render-reachability alone would have left a library that renders nothing because it can no longer be invoked. | 10 | 3 | 903 | 0 |
| `929b7b7a` | **animation** — the `play()` / `Animation` queue and its rate functions. | 15 | 2 | 5,783 | **2** |
| `f617e3f1` | **sweep** — everything the first six cuts left unreachable. | 18 | 1 | 3,552 | 0 |
| `70a49a98` | **sweep2** — the residue of the residue. | 2 | 3 | 248 | 0 |
| `d2c1938e` | *(not a cut)* — a probe scene added mid-pass. | — | — | — | — |

**Totals: 90 Python modules deleted, 40,892 lines removed.** Modules under
`manim/` go 168 → 76.

### Verification of the delete pass

All three stock pieces re-rendered at 720p30/6s on the fork at `70a49a98`, stills
pulled at frames 0/60/120/179 and md5'd against `baseline/`:

    CrankTowerS  f0 f60 f120 f179   IDENTICAL
    TollS        f0 f60 f120 f179   IDENTICAL
    WanderS      f0 f60 f120 f179   IDENTICAL

**12 of 12 byte-identical.** 90 modules and 40,892 lines removed without moving a
single pixel.

---

## Phase 3–12 — what was added back

These commits are additive. Nothing here changes what stock manim renders; the
12/12 regression was re-run after cuts A/B/C and still passed.

| commit | what |
|---|---|
| `f37b7360` | cut A frame feedback, committed **as recovered** from a session an unclean shutdown interrupted — unvalidated but not corrupted, kept as its own point in history before any fix. |
| `02443f9b` | cut A defect: the shrinking feedback buffer was padded with true black instead of the camera's background plane, ringing every `scale < 1.0` scene in a colour that is not the background. |
| `e582e9dd` | cut A validated — five scenes rendered, stills placed next to baseline at matching frame indices. |
| `ca9022d8` | cut B (`manim/scene/chunked.py`) — frame index primary, `dt` exactly `1/fps`; and cut C (`manim/mobject/integrated_phase.py`) — phase integrated, never assigned. |
| `d4631967` | post-cut regression recorded: 12/12 against baseline, plus what was left open. |
| `33cc4c91` | cut D — the disorder dial, an authored deviation rather than noise; rank drawn once and held fixed so a ladder of renders is comparable rung for rung. |
| `05bb63ea` | cut E1 — geometry fold (`manim/mobject/kaleidoscope.py`), `2N` images from one `pi/N` wedge, ported function-by-function from superanimator's `--mirror` path. |
| `7ed392fe` | cut E2 — buffer fold (`manim/camera/buffer_fold.py`), the same fold resolved per pixel on the feedback buffer instead of per object. |
| `7e49f2b6` | cut E3 — both folds at once, geometry N=16 against buffer M=10 (incommensurate), plus the matched N=M=16 control. |
| `f384f58f` | cut F — `slack` + `period`, disorder denominated in the law's own period; tested on four laws spanning 32× in period. |
| `e5774a40` | chore — transient regression render dirs dropped from the tree. |
| `1d471b15` | cut G1 — the legibility metric **failed** to track the eye. Reported as a failure; the finer ladder it was built to justify was not run. |
| `322e723b` | cut B **FIX** — the chunked driver was stripping updaters before the frame loop and therefore rendering frozen scenes, and `--verify` could not detect it because it compared two renders frozen in the same way. Two earlier NOTES.md sections gained CORRECTED banners rather than being edited to look right. |

### Uncommitted at the time of publication

- **Cut T1 — the Pango restore.** `manim/mobject/svg/` and `manim/mobject/text/`
  return from the `28c63eb1` cut, deliberately narrower: a glyph *geometry*
  source, not a way to render words. The thirteen forced casualties stay deleted
  because they are machinery for labelling. LaTeX does not come back.
- **Cut T2–T6** — `work/glyphs.py`, `work/cut_t3.py` … `work/cut_t6.py`,
  `work/assert_motion.py`, and NOTES.md phase 12.

---

## Modules that exist only in this fork

    manim/camera/feedback.py            cut A — frame feedback
    manim/camera/buffer_fold.py         cut E2 — per-pixel fold of the buffer
    manim/scene/chunked.py              cut B — frame-indexed chunked render
    manim/mobject/integrated_phase.py   cut C — IntegratedPhase, cut D/F — Disorder
    manim/mobject/kaleidoscope.py       cut E1 — geometry fold
    manim/mobject/_metaclass.py         supporting

The reasoning behind each, and what broke while building it, is in
[NOTES.md](NOTES.md).
