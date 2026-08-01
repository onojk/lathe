"""CUT E2 demo — buffer fold. The history kaleidoscoped, not the objects.

    python -m manim -ql --fps 30 cut_e2.py WanderFold

`Wander` is the piece to fold, and specifically the one thing in it that is *not*
quantised: the hopper lattice is discrete stamps, but the wanderer is a single
continuous mark that never lands on a site and never repeats. Fold the buffer and
that one non-repeating thing paints a symmetric rosette **by moving** — its trail
is the mandala. E1 cannot do this at all: there is no mobject to replicate, only
a history.

`WanderFoldNearest` is the same scene with nearest-neighbour sampling instead of
bilinear, for the exactness question. See NOTES phase 8.
"""

import pieces

pieces.DURATION = 6.0


class WanderFold(pieces.Wander):
    # Feedback on, so there is a history; folded into 2M images before it is
    # composited back. decay is slow because the rosette is built out of where
    # the wanderer has been, and a short memory has nothing to fold.
    clear_each_frame = False
    feedback_decay = 0.97
    feedback_scale = 1.0
    feedback_hue = 0.0
    feedback_fold = 10          # M — 20 images


class WanderFoldNearest(WanderFold):
    feedback_fold_bilinear = False


class WanderFoldHue(WanderFold):
    # The trail ages as it is folded, so older arms of the rosette sit at a
    # different hue than the arm currently being drawn.
    feedback_hue = -0.0022


class TollFold(pieces.Toll):
    # The other direction: a piece that is already a field of many marks. Folding
    # it should read as denser and more ordered rather than as a figure emerging,
    # because there is no single continuous thing to trace.
    clear_each_frame = False
    feedback_decay = 0.95
    feedback_scale = 1.0
    feedback_hue = 0.0
    feedback_fold = 10
