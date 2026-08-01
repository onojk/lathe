"""Cut A at smoke length, so its stills line up frame-for-frame with baseline/.

cut_a.py runs at 14s because feedback needs time to build. That is the right
length to *watch*; it is the wrong length to *compare*, because baseline/ is
180 frames at 30fps and a still is only worth anything against the same frame
index. So: import cut_a for the scene definitions, then pull DURATION back to
6.0. Order matters — cut_a sets it to 14.0 on import, so the override has to
come after.

Subclasses rather than aliases because manim only collects Scene subclasses
whose __module__ is this file (same reason as smoke.py).

Both scale directions (WanderBurn, WanderTunnel) render here so they can be
looked at side by side at identical frame indices.
"""

import cut_a
import pieces

pieces.DURATION = 6.0  # 180 frames at 30fps, same as baseline/


class TollTrailS(cut_a.TollTrail):
    pass


class CrankTowerBloomS(cut_a.CrankTowerBloom):
    pass


class WanderBurnS(cut_a.WanderBurn):
    pass


class CrankTowerPureS(cut_a.CrankTowerPure):
    pass


class WanderTunnelS(cut_a.WanderTunnel):
    pass
