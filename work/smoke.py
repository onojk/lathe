"""Smoke harness: the stock pieces at a short duration, so every cut can be
compared against the same frames. Subclasses (not aliases) because manim only
collects Scene subclasses whose __module__ is this file."""
import pieces

pieces.DURATION = 6.0          # 180 frames at 30fps

class TollS(pieces.Toll): pass
class CrankTowerS(pieces.CrankTower): pass
class WanderS(pieces.Wander): pass
