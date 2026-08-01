"""CUT F2 — a bigger mismatch, and the comparison that actually matters.

`Beat1610` read as `Matched1616` slightly wrong because `18/11.25 = 8/5` is too
close to unity: the envelope closes every 90 degrees, which is often enough that
it looks like a manufacturing error rather than a subject.

The geometry at N=16 has period `2*pi/32 = 11.25 deg`. The buffer wedges:

    M=10   pi/10 = 18.000 deg   ratio 8/5    envelope closes at  90 deg  (4-fold)
    M=7    pi/7  = 25.714 deg   ratio 16/7   envelope closes at 180 deg  (2-fold)
    M=6    pi/6  = 30.000 deg   ratio 8/3    envelope closes at  90 deg  (4-fold)

M=7 is the interesting one: a 2-fold envelope is the coarsest variation available
here, so the beat should read as large-scale structure rather than as jitter.
M=6 is a second point at the same 4-fold envelope as M=10 but with a much larger
wedge, which separates "how often the envelope closes" from "how big the
mismatch is".

**The comparison is against E1 alone, not against the matched control.** The open
question is not whether the beat exists — E3 settled that — but whether the beat
is worth what it costs. E3 trades E1's crisp strokes and visible mirror pairing
for broad soft petals under accumulation, and no still rendered so far puts those
two side by side.

`Plain16` is that reference: the E1 geometry fold at N=16 with **no buffer fold
and no feedback at all**, so it is exactly what the beat variants gave up.
"""

import cut_e1
import cut_e3


class Plain16(cut_e1.E000):
    """E1 alone at N=16. No feedback, no buffer fold. The thing being traded."""


class Beat167(cut_e3._Both):
    # 16/7 — envelope closes at 180 deg, the coarsest beat available.
    feedback_fold = 7


class Beat166(cut_e3._Both):
    # 8/3 — same 4-fold envelope as M=10, much larger wedge.
    feedback_fold = 6


class Beat1610(cut_e3._Both):
    # Carried over unchanged so all four render from one file at one setting.
    feedback_fold = 10


class Beat167Crisp(Beat167):
    # The crispness E1 loses is caused by the ACCUMULATION, not by the fold —
    # decay 0.96 keeps ~150 frames of history and that mass is what buries the
    # strokes. Same beat, short memory: if this keeps the linework and still
    # beats, the trade-off in the other three was never necessary.
    feedback_decay = 0.85
