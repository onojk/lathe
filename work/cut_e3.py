"""CUT E3 — both folds at once.

    python -m manim -ql --fps 30 cut_e3.py Beat1610    # incommensurate
    python -m manim -ql --fps 30 cut_e3.py Matched1616 # the control

The geometry fold (E1) replicates the *objects* into 2N images. The buffer fold
(E2) replicates the *history* into 2M images. Running both means the trails
inherit neither symmetry on its own but the interference of the two — the moire
of the Interference scene, applied to time rather than to space.

The geometry at N=16 has angular period ``2*pi/32 = 11.25 deg``. The buffer fold
at M=10 has a fundamental wedge of ``pi/10 = 18 deg``. Eighteen is not a multiple
of 11.25, so the buffer's wedge contains 1.6 periods of the geometry and what
gets replicated is a *fragment* that does not tile the thing it came from. That
mismatch is the whole point and is why the pairing is deliberately
incommensurate.

``Matched1616`` is the control: the buffer wedge at M=16 is ``pi/16 = 11.25
deg``, exactly the geometry's own period. The buffer fold's fundamental domain
then coincides with the geometry's, so folding the history should very nearly
reproduce the pattern it was given and add no new structure.
"""

import cut_e1


class _Both(cut_e1._Rosette):
    """E1's rosette with cut A feedback and E2's buffer fold on top."""

    DISORDER = 0.0
    clear_each_frame = False
    feedback_decay = 0.96
    feedback_scale = 1.0
    feedback_hue = 0.0
    feedback_fold = 10


class Beat1610(_Both):
    # Geometry N=16 (period 11.25 deg), buffer M=10 (wedge 18 deg).
    feedback_fold = 10


class Matched1616(_Both):
    # Buffer wedge == geometry period. The control.
    feedback_fold = 16


class Beat1610Hue(_Both):
    # The same beat, with the history ageing as it folds, so the interference is
    # legible in colour as well as in placement.
    feedback_fold = 10
    feedback_hue = -0.0018
