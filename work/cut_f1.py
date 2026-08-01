"""CUT F1 — the same slack across four laws with four different periods.

Cut E1 left a residue: the arm field broke at 0.13 of a turn and the N=16 rosette
at ~0.006, and both of those land at roughly 20-26% of the law's **own** angular
period. Two points fitted with one line is not a rule, so this tests it on four.

The four laws, and the period each one declares:

    ArmSlack*   144 arms all pointing one way.  Line has 180 deg symmetry -> pi
    R08Slack*   16-image rosette                 wedge = pi/8   = 22.5   deg
    R16Slack*   32-image rosette                 wedge = pi/16  = 11.25  deg
    R32Slack*   64-image rosette                 wedge = pi/32  = 5.625  deg

Every scene runs the *same* slack ladder, so if the 20-26% rule holds they should
all stop being legible at the same rung. If a fine law breaks at a different
fraction of its own period than a coarse one, the rule is wrong and the numbers
say so — which is the more interesting outcome and the reason the ladder is
identical across all four.

Same seed throughout, so the same objects deviate in every scene and the ladder
is comparable rung for rung.
"""

import cut_d
import cut_e1

LADDER = (0.05, 0.10, 0.15, 0.20, 0.25, 0.35)


def _name(prefix, s):
    return f"{prefix}{int(round(s * 100)):02d}"


# ── law 1: the arm field. period = pi (a Line has 180 deg symmetry) ────────
class _ArmSlack(cut_d._DisorderField):
    SLACK = 0.0


# ── laws 2-4: rosettes at N=8, 16, 32. period = the wedge ──────────────────
class _R08(cut_e1._Rosette):
    NFOLD = 8


class _R16(cut_e1._Rosette):
    NFOLD = 16


class _R32(cut_e1._Rosette):
    NFOLD = 32


# Generated so the four ladders are guaranteed identical rung for rung — writing
# 24 classes by hand is 24 chances to typo one of them into a different test.
_g = globals()
for _s in LADDER:
    _g[_name("Arm", _s)] = type(_name("Arm", _s), (_ArmSlack,), {"SLACK": _s})
    _g[_name("R08", _s)] = type(_name("R08", _s), (_R08,), {"SLACK": _s})
    _g[_name("R16", _s)] = type(_name("R16", _s), (_R16,), {"SLACK": _s})
    _g[_name("R32", _s)] = type(_name("R32", _s), (_R32,), {"SLACK": _s})

# slack = 0 references, one per law
_g["Arm00"] = type("Arm00", (_ArmSlack,), {"SLACK": 0.0})
_g["R0800"] = type("R0800", (_R08,), {"SLACK": 0.0})
_g["R1600"] = type("R1600", (_R16,), {"SLACK": 0.0})
_g["R3200"] = type("R3200", (_R32,), {"SLACK": 0.0})
