"""CUT A demo — the same three pieces with the wipe turned off.

Nothing about the pieces changes. Only the four scene-level params below, which
tell the renderer to keep the previous frame as this frame's ground.
"""

import pieces

pieces.DURATION = 14.0


class TollTrail(pieces.Toll):
    # The crust already accumulates as geometry; feedback makes the *approach*
    # accumulate too, so the empty buffer strip fills with the ghosts of things
    # that never got there.
    clear_each_frame = False
    feedback_decay = 0.93
    feedback_scale = 1.0
    feedback_hue = 0.0


class CrankTowerBloom(pieces.CrankTower):
    # The tower sinks at exactly the laying rate, so with the wipe off every rung
    # smears downward into the rung below it and the skyline becomes a solid
    # ruler-sequence relief instead of a set of lines. Slight outward scale pulls
    # the smear apart; hue drift ages it from HOT toward the cold end.
    clear_each_frame = False
    feedback_decay = 0.96
    feedback_scale = 1.0025
    feedback_hue = 0.0016


class WanderBurn(pieces.Wander):
    # The hoppers are quantised so their trails are a lattice of discrete stamps;
    # the one that is not quantised draws a continuous curve through them. That
    # contrast is the whole piece, and feedback is what makes it visible at once
    # rather than only in memory.
    clear_each_frame = False
    feedback_decay = 0.90
    feedback_scale = 0.9985
    feedback_hue = -0.0035


class WanderTunnel(pieces.Wander):
    # WanderBurn with the sign of (scale - 1) flipped, and nothing else changed.
    # Scaling up crops the centre of the buffer back out instead of extending it,
    # so no pixel is ever invented at the border and the pad question does not
    # arise at all. It reads differently too: the lattice tunnels inward toward
    # the viewer rather than shrinking away from them. Which one is the default
    # is an eyes decision, not a metric — both are rendered so they can be
    # compared at the same frame indices.
    clear_each_frame = False
    feedback_decay = 0.90
    feedback_scale = 1.0015
    feedback_hue = -0.0035


class CrankTowerPure(pieces.CrankTower):
    # decay = 1.0: nothing is ever forgotten. Pure accumulation, no wipe at all.
    clear_each_frame = False
    feedback_decay = 1.0
    feedback_scale = 1.0
    feedback_hue = 0.0
