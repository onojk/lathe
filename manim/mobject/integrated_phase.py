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

__all__ = ["Disorder", "IntegratedPhase"]

TAU = 2.0 * np.pi


class Disorder:
    """CUT D — the authored deviation. Vera Molnar's 1% disorder, as a dial.

    The point is not noise. Noise is what you get when you fail to author
    something; this is a *second authored quantity* that happens to be small.
    ``Wander`` already does it with one object — everything hops on a lattice and
    one thing never lands on a site — and the deviation is what the piece is
    about. Cut D lets any object carry it.

    One scalar, ``disorder``, in ``[0, 1]``. Per-object magnitude comes from that
    dial times a seeded per-object **rank**, exactly the way per-object rates
    already work. Rank is drawn once from ``seed``, so the *same* objects deviate
    the same way at every setting of the dial — turning it up moves them further
    along the deviations they already had, rather than reshuffling who is odd.
    That is what makes a ladder of renders comparable.

    The scale is chosen so the dial reads as a fraction of a turn:

        deviation_i = TAU * disorder * rank_i,   rank_i ~ U[0, 1)

    so ``disorder = 0`` is perfectly lawful, ``disorder = 0.01`` spreads the
    population over 1% of a turn (3.6°, Molnar's figure), and ``disorder = 1.0``
    spreads it over a full turn, which is the same as having no law at all.

    Two shapes, and they are different pieces:

    ``FIXED``
        Each object is permanently a little off its lawful phase. A **flawed
        lattice** — the error is a property of the object, it never resolves, and
        a trail records the same wrongness for the whole run.
    ``WANDER``
        Each object drifts slowly around its lawful phase. A **breathing
        lattice** — every object is correct on average and wrong at any instant,
        and the field is never quite still.

    Both stay inside cut C's rules. ``FIXED`` is baked into the accumulator once,
    at construction, and then simply integrates. ``WANDER`` contributes a
    per-frame **increment** — the exact difference of its slow oscillation
    between this frame and the last — so the phase is still only ever added to,
    and the deviation stays bounded instead of accumulating away. Nothing is ever
    assigned a position.

    Determinism is by construction: rank, wander period and wander starting phase
    all come from ``default_rng(seed)``, and stepping is pure arithmetic on
    float64 in a fixed order. Cut B's ``--verify`` passes on scenes using this.
    """

    FIXED = "fixed"
    WANDER = "wander"

    __slots__ = ("_n", "_disorder", "_mode", "_amp", "_wphase", "_wrate", "_prev")

    def __init__(
        self,
        n: int,
        disorder: float = 0.0,
        mode: str = FIXED,
        seed: int = 0,
        wander_frames: float = 90.0,
        wander_spread: float = 0.6,
    ):
        if not 0.0 <= disorder <= 1.0:
            raise ValueError("disorder must be in [0, 1]")
        if mode not in (self.FIXED, self.WANDER):
            raise ValueError(f"mode must be {self.FIXED!r} or {self.WANDER!r}")
        if wander_frames <= 0:
            raise ValueError("wander_frames must be > 0")

        self._n = int(n)
        self._disorder = float(disorder)
        self._mode = mode

        rng = np.random.default_rng(seed)
        rank = rng.random(self._n)
        # Magnitude from the dial and the rank, nothing else. Drawn before the
        # wander parameters so that rank — hence *who* is odd — does not change
        # when the mode does.
        self._amp = TAU * self._disorder * rank

        if mode == self.WANDER:
            # Per-object period, spread around wander_frames so the field does
            # not breathe in unison. Periods are in FRAMES, like every other rate
            # in this module.
            period = wander_frames * (1.0 - wander_spread + 2.0 * wander_spread * rng.random(self._n))
            self._wrate = TAU / period
            self._wphase = rng.random(self._n) * TAU
            self._prev = self._amp * np.sin(self._wphase)
        else:
            self._wrate = np.zeros(self._n)
            self._wphase = np.zeros(self._n)
            self._prev = np.zeros(self._n)

    # -- what the phase accumulator needs --------------------------------
    def baked(self) -> np.ndarray:
        """The deviation folded into the phase at construction.

        ``FIXED`` puts its whole deviation here — one offset, integrated once,
        carried forever. ``WANDER`` puts its *starting* value here so that frame
        0 already sits where the oscillation says it should, and contributes the
        rest through :meth:`increment`.
        """
        return self._amp * np.sin(self._wphase) if self._mode == self.WANDER else self._amp.copy()

    def increment(self) -> np.ndarray:
        """One frame's contribution to the phase. Advances internal state.

        ``FIXED`` returns zeros — its deviation is already in the accumulator and
        re-adding it every frame would turn a constant offset into a drift.

        ``WANDER`` returns the exact difference of its oscillation across this
        frame. Differencing rather than differentiating matters: the sum of these
        increments telescopes back to ``amp*sin(wphase)`` exactly, so the
        deviation stays bounded by ``amp`` no matter how long the render runs.
        A ``cos``-derivative would accumulate its own truncation error and the
        "small" deviation would slowly stop being small.
        """
        if self._mode != self.WANDER:
            self._prev = self._prev  # no state to advance
            return np.zeros(self._n)
        self._wphase = self._wphase + self._wrate
        cur = self._amp * np.sin(self._wphase)
        delta = cur - self._prev
        self._prev = cur
        return delta

    # -- inspection ------------------------------------------------------
    @property
    def disorder(self) -> float:
        return self._disorder

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def amplitude(self) -> np.ndarray:
        """Per-object deviation magnitude, in radians."""
        view = self._amp.view()
        view.flags.writeable = False
        return view

    def turns(self) -> np.ndarray:
        """Per-object deviation magnitude as a fraction of a turn — the dial's
        own units, for checking that 0.01 really is 1%."""
        return self._amp / TAU

    def __len__(self) -> int:
        return self._n

    def __repr__(self) -> str:
        if not self._n:
            return "Disorder(empty)"
        return (
            f"Disorder(n={self._n}, disorder={self._disorder}, mode={self._mode!r}, "
            f"max {self.turns().max():.4f} turns)"
        )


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

    __slots__ = ("_phase", "_rate", "_n", "_frames", "_disorder")

    def __init__(
        self,
        n: int,
        rate: float | np.ndarray = 0.0,
        seed: int | None = None,
        spread: float = TAU,
        phase0: np.ndarray | None = None,
        disorder: Disorder | None = None,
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

        # CUT D. The deviation is part of the phase from frame 0 — it is not a
        # correction applied on the way out. An object with disorder is still
        # never *placed*; it simply integrates from somewhere slightly else.
        if disorder is not None and len(disorder) != self._n:
            raise ValueError(f"disorder must have n={self._n}, got {len(disorder)}")
        self._disorder = disorder
        if disorder is not None:
            self._phase = self._phase + disorder.baked()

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

        A :class:`Disorder` in ``wander`` mode adds its increment here, so the
        deviation rides in the same accumulator as the law and obeys the same
        rule — added, never assigned. Note the disorder increment is deliberately
        **not** multiplied by ``scale``: the deviation is authored independently
        of the signal, so stopping the field does not stop it breathing. That is
        the difference between a second authored quantity and a modulation of the
        first.
        """
        self._phase += self._rate * np.asarray(scale, dtype=np.float64)
        if self._disorder is not None:
            self._phase += self._disorder.increment()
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
