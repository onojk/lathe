"""CUT G2 — the two candidates at full song length, on the real track.

Six seconds is the worst possible duration for something whose subject is a
180-degree envelope: at 30fps the M=7 beat closes once and you never see it
recur. This is the same two treatments over the whole of *The Tower Forgets Its
Name* — 192.33 s, 5770 frames, 534 onsets — driven by `work/tower.json`, which
`extract.py` produced from the wav.

    python extract.py "~/Downloads/mathmusic25/The Tower Forgets Its Name.wav" work/tower.json

Two candidates, because cut E2 established that folding rewards a piece with
*one thing worth tracing* and these are the two sides of that:

`Field` — Beat167Crisp at length. Geometry fold N=16, buffer fold M=7, decay
0.85. A **field**: the subject is the interference between two symmetries, and
there is no single mark to follow.

`Figure` — WanderFold at length. No geometry fold at all; one continuous
unquantised mark whose *history* is folded into 20 images. A **figure**: the
subject is one thing moving, and the rosette is what it leaves behind.

Rendered through cut B's chunked parallel path, which is what that path was
built for.
"""

import cut_e1
import cut_e2
import cut_e3
import pieces

TRACK = "tower.json"
DURATION = 192.33

# Both module families need pointing at the real track. cut_e1 drives the
# geometry rosette; pieces drives Wander.
cut_e1.TRACK = TRACK
cut_e1.DURATION = DURATION
pieces.TRACK = TRACK
pieces.DURATION = DURATION


class Field(cut_e3._Both):
    """Beat167Crisp at length. N=16 geometry x M=7 buffer, short memory."""

    feedback_fold = 7
    feedback_decay = 0.85


class Figure(cut_e2.WanderFold):
    """WanderFold at length. One continuous mark, its history folded 20 ways."""


class FieldShort(Field):
    """A 20-second cut of the same thing, for timing probes and quick looks."""


class FigureShort(Figure):
    pass
