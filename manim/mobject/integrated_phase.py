"""CUT C — per-object integrated phase.

``CrankTower`` already makes the argument for one object: ``phase += omega*dt``,
never ``phase = omega*t``. The difference only shows when the rate changes. With
an integrated phase a slowdown is a slowdown — the crank keeps turning, more
slowly, from where it was. With a signed phase the arm is wherever
``omega(t) * t`` says it should be, so halving omega *teleports* it backwards
half a revolution. Same lesson as the superanimator reversals: you cannot
retrofit a rate change onto a closed-form position.

Cut C gives every object its own accumulator instead of sharing one. That is
what lets a population respond to the same signal without moving as a block: 130
hoppers with 130 phases, each integrating its own rate, drift apart on their own
and come back together on their own, and none of them is ever *placed*.

Two rules, both load-bearing:

**Rates are per frame, never per second.** ``advance()`` adds ``rate`` once per
call and a call is one frame. There is no ``dt`` anywhere in this module — not
multiplied in, not divided out. A rate of 0.01 means one hundredth of a turn per
frame at any frame rate, and changing the frame rate changes the duration of the
piece rather than silently rescaling every motion in it. (This is the opposite of
the usual convention and it is deliberate: per-second rates re-derive ``dt`` from
float timestamps, and cut B showed what that costs — see
``manim/scene/chunked.py``.)

**Phase is integrated, never assigned.** :meth:`advance` is ``+=`` and there is
no setter. The only way to move a phase is to add to it. A rate may be scaled,
zeroed, or made negative between frames and the phase responds continuously,
because there is no closed form for it to jump to.

Determinism is by construction: phases start from an explicit array or from a
seeded generator, and :meth:`advance` is pure arithmetic on a float64 array in a
fixed order. Two runs with the same seed produce bit-identical phases, which is
what lets cut B replay a chunk and get the same frames.
"""

from __future__ import annotations

import numpy as np

__all__ = ["IntegratedPhase"]

TAU = 2.0 * np.pi


class IntegratedPhase:
    """``n`` phase accumulators advanced once per frame.

    Parameters
    ----------
    n
        How many objects.
    rate
        Per-frame increment. A scalar applies to every object; an array gives
        each its own. **Per frame, not per second.**
    seed
        If given, phases start spread over ``[0, spread)`` using
        ``default_rng(seed)``. Without it they start at zero, or at ``phase0``.
    spread
        Width of the seeded starting spread. Defaults to a full turn.
    phase0
        Explicit starting phases, overriding ``seed``.

    Examples
    --------
    A population whose rates differ by object, advanced one frame::

        ph = IntegratedPhase(130, rate=0.01 + 0.004 * np.arange(130) / 130, seed=3)
        ph.advance()                 # every phase += its own rate
        ph.advance(scale=0.25)       # a slowdown: still moving, from where it was
        ph.advance(scale=0.0)        # a stop. not a jump to zero.
    """

    __slots__ = ("_phase", "_rate", "_n", "_frames")

    def __init__(
        self,
        n: int,
        rate: float | np.ndarray = 0.0,
        seed: int | None = None,
        spread: float = TAU,
        phase0: np.ndarray | None = None,
    ):
        if n < 0:
            raise ValueError("n must be >= 0")
        self._n = int(n)
        self._frames = 0

        if phase0 is not None:
            ph = np.asarray(phase0, dtype=np.float64)
            if ph.shape != (self._n,):
                raise ValueError(f"phase0 must have shape ({self._n},)")
            self._phase = ph.copy()
        elif seed is not None:
            self._phase = np.random.default_rng(seed).random(self._n) * float(spread)
        else:
            self._phase = np.zeros(self._n, dtype=np.float64)

        self._rate = self._broadcast(rate)

    def _broadcast(self, rate: float | np.ndarray) -> np.ndarray:
        arr = np.asarray(rate, dtype=np.float64)
        if arr.ndim == 0:
            return np.full(self._n, float(arr))
        if arr.shape != (self._n,):
            raise ValueError(f"rate must be scalar or shape ({self._n},)")
        return arr.astype(np.float64).copy()

    # -- reading ---------------------------------------------------------
    @property
    def phase(self) -> np.ndarray:
        """The accumulated phases. A read-only view — writing to a phase is the
        one thing this class exists to prevent."""
        view = self._phase.view()
        view.flags.writeable = False
        return view

    @property
    def rate(self) -> np.ndarray:
        view = self._rate.view()
        view.flags.writeable = False
        return view

    @property
    def frames(self) -> int:
        """How many frames have been advanced. The only clock in the module."""
        return self._frames

    def turns(self) -> np.ndarray:
        """Phase in whole turns, as a float. ``floor()`` it for completed turns."""
        return self._phase / TAU

    def wrapped(self) -> np.ndarray:
        """Phase folded into ``[0, TAU)``, for feeding a trig function.

        Note this is derived on read and never written back: the accumulator
        itself keeps growing, so "how many turns have happened" is still
        answerable at frame 10,000. Wrapping in place would throw that away and
        is how a phase quietly becomes a position.
        """
        return np.mod(self._phase, TAU)

    def completed(self, since: np.ndarray | None = None) -> np.ndarray:
        """Whole turns completed per object, as ints.

        Pass the previous result as ``since`` to get how many turns each object
        completed *this frame* — the ``while laid < want`` pattern from
        ``CrankTower``, vectorised over a population.
        """
        done = np.floor(self._phase / TAU).astype(np.int64)
        return done if since is None else done - since

    # -- writing (the only two ways) -------------------------------------
    def advance(self, scale: float | np.ndarray = 1.0) -> None:
        """One frame. Every phase gains ``rate * scale``.

        ``scale`` is how a signal modulates the population: a scalar slows or
        speeds everything, an array of length ``n`` gives each object its own
        response. Setting it to 0 stops motion without moving anything; setting
        it negative runs the phase backwards *through* its history rather than
        reflecting it.
        """
        self._phase += self._rate * np.asarray(scale, dtype=np.float64)
        self._frames += 1

    def set_rate(self, rate: float | np.ndarray) -> None:
        """Change the per-frame rate. The phase is untouched — that is the point.

        This is the operation a signed phase cannot survive: the position is
        already integrated, so a new rate simply applies from here.
        """
        self._rate = self._broadcast(rate)

    def __len__(self) -> int:
        return self._n

    def __repr__(self) -> str:
        if not self._n:
            return "IntegratedPhase(empty)"
        return (
            f"IntegratedPhase(n={self._n}, frames={self._frames}, "
            f"turns {self.turns().min():.2f}..{self.turns().max():.2f})"
        )
