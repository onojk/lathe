"""
deck.py — shared ground for the manimexperiments pieces.

Nothing in here is Manim-specific except the palette. The point is that every
scene reads the SAME control track that superanimator's choreographer reads,
so a Manim layer and a punch/kaleidoscope layer can be cut against each other
frame for frame.

Feature track schema (JSON), all arrays length fps*duration:
  {
    "fps": 30,
    "duration": 192.43,
    "rms":            [...],   # 0..1, instantaneous
    "onset":          [...],   # 0 or 1, instantaneous
    "centroid_slow":  [...],   # 0..1, ~4s  -> a phrase
    "centroid_vslow": [...],   # 0..1, ~25s -> a movement
    "energy_vslow":   [...]    # 0..1, ~25s
  }

If no JSON is supplied, Features.load() synthesises a deterministic track so
every scene runs immediately with nothing but manim installed.
"""

import json
import math
import os

import numpy as np

# ---------------------------------------------------------------- palette
# Deliberately not Manim's defaults. Manim looks like a lecture mostly because
# of BLUE/YELLOW on #000000 and Tex everywhere. Kill both and it stops.
GROUND = "#07090b"   # near-black, slightly cold
DIM    = "#16222a"   # lattice / anything structural that should recede
MARK   = "#6fa8b0"   # the many
HOT    = "#e2bd63"   # the few
BONE   = "#ded7c6"   # accumulation, crust, tally
RUST   = "#b6432f"   # the limit itself. use it almost never.

FPS = 30


# ---------------------------------------------------------------- features
class Features:
    def __init__(self, d):
        self.fps = int(d.get("fps", FPS))
        self.rms = np.asarray(d["rms"], dtype=np.float32)
        self.onset = np.asarray(d["onset"], dtype=np.float32)
        self.centroid_slow = np.asarray(d["centroid_slow"], dtype=np.float32)
        self.centroid_vslow = np.asarray(d["centroid_vslow"], dtype=np.float32)
        self.energy_vslow = np.asarray(d.get("energy_vslow", d["rms"]), dtype=np.float32)
        self.n = len(self.rms)
        self.duration = float(d.get("duration", self.n / self.fps))
        self._onset_idx = np.flatnonzero(self.onset > 0.5)

    # -- lookups ---------------------------------------------------------
    def _i(self, t):
        return int(np.clip(t * self.fps, 0, self.n - 1))

    def r(self, t):            return float(self.rms[self._i(t)])
    def phrase(self, t):       return float(self.centroid_slow[self._i(t)])
    def movement(self, t):     return float(self.centroid_vslow[self._i(t)])
    def energy(self, t):       return float(self.energy_vslow[self._i(t)])

    def onsets_in(self, t0, t1):
        """How many onsets fell in (t0, t1]. Use this, never onset(t) — at 30fps
        you will miss half of them."""
        a, b = t0 * self.fps, t1 * self.fps
        return int(np.count_nonzero((self._onset_idx > a) & (self._onset_idx <= b)))

    def snap_to_onset(self, t, window=2.0):
        """Nudge a nominal time onto the nearest real onset within `window`, so a
        structural turn lands on something audible. Straight from choreograph.py."""
        if len(self._onset_idx) == 0:
            return t
        times = self._onset_idx / self.fps
        j = int(np.argmin(np.abs(times - t)))
        return float(times[j]) if abs(times[j] - t) <= window else t

    # -- construction ----------------------------------------------------
    @classmethod
    def load(cls, path=None, duration=45.0, bpm=129.2, onset_rate=4.4, seed=7):
        if path and os.path.exists(path):
            with open(path) as fh:
                return cls(json.load(fh))
        return cls(cls.synth(duration, bpm, onset_rate, seed))

    @staticmethod
    def synth(duration=45.0, bpm=129.2, onset_rate=4.4, seed=7):
        """A stand-in track. Deterministic, so a scene looks the same every run.
        Defaults are lifted from The Leftover's survey figures."""
        rng = np.random.default_rng(seed)
        n = int(duration * FPS)
        t = np.arange(n) / FPS

        beat = bpm / 60.0
        env = (
            0.55
            + 0.30 * np.abs(np.sin(math.pi * beat * t))
            + 0.15 * np.sin(2 * math.pi * t / 11.3)
        )
        rms = np.clip(env * (0.9 + 0.1 * rng.standard_normal(n)), 0, 1.4) / 1.4

        onset = np.zeros(n, dtype=np.float32)
        step = FPS / onset_rate
        k, pos = 0, 0.0
        while pos < n:
            jitter = rng.normal(0, step * 0.18)
            i = int(np.clip(pos + jitter, 0, n - 1))
            onset[i] = 1.0
            pos += step
            k += 1

        # slow: a phrase. vslow: a movement. the vslow band is what structural
        # choices key on — the 4s band moves ~4x as much inside a song as across
        # a song boundary, so it cannot tell you where you are.
        slow = 0.5 + 0.35 * np.sin(2 * math.pi * t / 17.0 + 1.1)
        vslow = 0.5 + 0.42 * np.sin(2 * math.pi * t / 63.0 + 0.4)
        evslow = 0.5 + 0.38 * np.sin(2 * math.pi * t / 51.0 + 2.2)

        return {
            "fps": FPS,
            "duration": duration,
            "rms": rms.tolist(),
            "onset": onset.tolist(),
            "centroid_slow": np.clip(slow, 0, 1).tolist(),
            "centroid_vslow": np.clip(vslow, 0, 1).tolist(),
            "energy_vslow": np.clip(evslow, 0, 1).tolist(),
        }


# ---------------------------------------------------------------- helpers
class Clock:
    """Manim hands updaters dt, not t. Accumulate once, read everywhere."""

    def __init__(self):
        self.t = 0.0
        self.prev = 0.0

    def tick(self, dt):
        self.prev = self.t
        self.t += dt
        return self.prev, self.t


def v2(k):
    """2-adic valuation: how many times 2 divides k. The ruler sequence.
    0,1,0,2,0,1,0,3,... — self-similar, and the reason the tower has a skyline
    instead of a straight edge."""
    if k <= 0:
        return 0
    c = 0
    while k % 2 == 0:
        k //= 2
        c += 1
    return c


def lerp(a, b, u):
    return a + (b - a) * max(0.0, min(1.0, u))


def blend(c0, c1, u):
    """Hex -> hex, linear. Manim's interpolate_color also works; this keeps deck.py
    importable without manim for offline checks."""
    u = max(0.0, min(1.0, u))
    p0 = [int(c0[i:i + 2], 16) for i in (1, 3, 5)]
    p1 = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{int(a + (b - a) * u):02x}" for a, b in zip(p0, p1))
