"""CUT B — time-driven chunked render loop.

Stock manim renders a scene by walking an *animation*: ``play()`` compiles a list
of Animations, derives a run time from them, builds a float time progression with
``np.arange(0, run_time, 1/fps)``, and hands each ``t`` to ``update_to_time``,
which recovers a ``dt`` by subtracting the previous ``t``. Three things follow
from that which this fork does not want:

1. **The frame index is derived, not primary.** Everything downstream thinks in
   seconds, and the frame number is whatever the float arithmetic lands on.
2. **``dt`` is not constant.** ``arange`` gives ``t_i = i*step`` in floating
   point, so ``t_i - t_{i-1}`` is only *approximately* ``step`` and wobbles in
   the last bits. Any rate written per second inherits that wobble.
3. **The loop is not addressable.** You cannot ask for frames 300..600. You get
   the whole run or nothing, which means a long render cannot be split across
   workers and cannot be resumed after a machine dies mid-way — which is exactly
   how this fork lost an afternoon.

Cut B makes the frame index primary. A render is a half-open range of integer
frame numbers ``[n0, n1)``. Time is ``n / fps``, derived from the index rather
than the other way round, and **``dt`` is exactly ``1/fps`` on every frame** — a
rate is per frame, never per second. Frame 0 is the initial state and takes no
step, so frame ``n`` is the state after exactly ``n`` steps. That is the whole
contract, and it is what makes a chunk boundary meaningful.

Exactness
---------
A chunk cannot simply start at its first frame, because these scenes are not
closed-form in ``t``. What frame ``n`` looks like depends on the whole history
before it, through at least four separate accumulators:

* **Seeded RNG streams.** ``Toll`` draws from ``default_rng(11)`` once per spawn
  and ``Wander`` from ``default_rng(3)`` once per hop. How far the stream has
  advanced by frame ``n`` depends on how many spawns and hops happened, which
  depends on the onset history. There is no formula for the stream position.
* **Integrated phase.** ``CrankTower`` does ``phase += omega*dt`` and never
  assigns — deliberately, so a slowdown reads as a slowdown. That makes phase a
  Riemann sum over every previous frame, not a function of ``t``.
* **Accumulated geometry.** ``Toll``'s crust front, its tally, the tower's rung
  list and its accumulated sink offset, ``Wander``'s per-hopper sites.
* **The feedback buffer** from cut A.

Only the last of these forgets. Everything else has infinite memory, so
**warm-up must replay from frame 0** — there is no shortcut, and this module
does not pretend otherwise. See :class:`ChunkPlan` for what that costs.

What the horizon does buy is narrower but real: during warm-up the scene state
must be *stepped* every frame, but frames only need to be *composited* once the
feedback buffer is within reach of the truth. Compositing is the expensive half
(cairo rasterises every mobject; cut A also disables the static-image
optimisation). So warm-up splits into a cheap part and an expensive part, and
``horizon()`` is what sets the boundary between them.

Read :meth:`ChunkPlan.exactness` before trusting a chunked render — it says in
plain terms which of the three regimes a given scene is in.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Callable, Iterator

from .. import config, logger
from ..camera.feedback import FeedbackParams
from .scene import Scene

if TYPE_CHECKING:
    from ..typing import PixelArray

__all__ = ["ChunkedScene", "ChunkPlan", "frame_range", "drive"]


class _WaitReached(Exception):
    """Raised by :meth:`ChunkedScene.wait` to stop ``construct`` at the wait.

    Not an error. See :class:`ChunkedScene` for why aborting is the only correct
    thing to do here.
    """

    def __init__(self, duration: float):
        super().__init__(duration)
        self.duration = float(duration)


class ChunkedScene(Scene):
    """A Scene whose one long ``wait()`` is driven from outside, frame by frame.

    The pieces are all shaped::

        construct():
            ... add mobjects ...
            group.add_updater(step)
            self.wait(DURATION)
            group.remove_updater(step)

    Cut B needs the first part to happen and the wait not to. **It also needs
    everything after the wait not to happen**, and that is the subtle part: if
    ``wait()`` merely records its duration and returns, ``construct`` runs on and
    calls ``remove_updater``, so the driver then steps a scene with no updaters
    attached and renders the same frozen frame for the whole chunk.

    That is exactly the bug this class shipped with from cut B until cut G2 —
    see NOTES phase 11. It was invisible because ``--verify`` compares a whole
    render against a chunked one and *both* went through this path, so both were
    frozen in the same way and agreed perfectly.

    So ``wait()`` raises :class:`_WaitReached` instead, and :func:`build` catches
    it. ``construct`` stops at the wait with the scene exactly as the author left
    it, updaters attached.

    **Limitation, stated rather than worked around:** driving stops at the
    *first* ``wait()``. A scene with several waits will only have its first one
    driven. Every piece in this fork is one long wait by design, so this is the
    right trade — but it is a real restriction and a multi-wait scene must not be
    driven through this path expecting the later waits to appear.

    Outside a driver this is an ordinary Scene and ``wait`` does what it always
    did, so the same class still renders through the stock CLI.
    """

    _driving: bool = False
    _driven_seconds: float = 0.0

    def wait(self, duration=..., stop_condition=None, frozen_frame=None):  # type: ignore[override]
        if not self._driving:
            return super().wait(duration, stop_condition, frozen_frame)
        if stop_condition is not None:
            # A stop condition makes the frame count depend on scene state, so
            # the range [n0, n1) is not knowable before rendering it. Refusing is
            # better than silently rendering a different number of frames in a
            # chunked run than in a whole one.
            raise ValueError(
                "ChunkedScene cannot drive a wait() with a stop_condition: the "
                "frame count would not be knowable in advance, so chunk "
                "boundaries would not line up."
            )
        raise _WaitReached(duration)


@dataclass(frozen=True)
class ChunkPlan:
    """What one worker must do to produce frames ``[n0, n1)`` correctly.

    Three spans, in order:

    ``[0, step_only)``     step the scene, composite nothing. Cheap.
    ``[step_only, n0)``    step *and* composite, throwing the frames away. This
                           is the feedback warm-up, and it is the expensive part.
    ``[n0, n1)``           step, composite, and capture.
    """

    n0: int
    n1: int
    fps: int
    horizon: int
    """From :meth:`FeedbackParams.horizon`. 0 = no feedback, -1 = never forgets."""
    warm: int | None = None
    """Frames of feedback warm-up. ``None`` (the default) means *replay from
    frame 0* — the only setting that is exact. An integer trades exactness for
    speed and must be verified per scene; see :meth:`exactness`.

    ``horizon`` is deliberately **not** the default. It bounds how long the decay
    takes to attenuate history below one quantum, which is a necessary condition
    for the buffer to have forgotten but not a sufficient one: bilinear
    resampling under ``scale`` diffuses a bright pixel into its neighbours, so
    content outlives its own decay curve. Measured on ``WanderBurn`` (decay 0.90,
    horizon 53): a 53-frame warm-up reproduces 108 of 120 frames exactly and
    misses the first 6 frames of each warmed chunk. Close is not exact, and a
    default that is close would be the quiet approximation this fork is trying
    not to ship."""

    @property
    def step_only(self) -> int:
        """First frame that must be composited rather than merely stepped."""
        if self.horizon == 0:  # no feedback: nothing to rebuild
            return self.n0
        if self.horizon < 0:  # decay >= 1.0: never forgets, composite everything
            return 0
        if self.warm is None:  # exact: replay the whole composite history
            return 0
        return max(0, self.n0 - self.warm)

    @property
    def warm_composite_frames(self) -> int:
        return self.n0 - self.step_only

    def exactness(self) -> str:
        """Which regime this chunk is in. Say this out loud rather than assuming.

        ``"exact"``
            The chunk starts at frame 0, or the scene has no feedback. Every
            frame is reached by the same sequence of steps as in a whole render,
            so the output is byte-identical by construction.
        ``"exact-by-replay"``
            decay >= 1.0. The buffer never forgets, so warm-up composites from
            frame 0. Byte-identical, and costs a full render per chunk.
        ``"bounded"``
            A finite ``warm`` was asked for. Scene state is still replayed
            exactly — only the feedback buffer is approximated. The error is
            small and localised to the first frames of the chunk, but it is
            **not** zero and must be measured, not assumed. ``work/cut_b.py
            --verify`` measures it.
        """
        if self.n0 == 0 or self.horizon == 0:
            return "exact"
        if self.horizon < 0:
            return "exact-by-replay"
        if self.warm is None:
            return "exact-by-replay"
        return "bounded"


def frame_range(total: int, chunks: int) -> Iterator[tuple[int, int]]:
    """Split ``total`` frames into ``chunks`` contiguous half-open ranges.

    Remainder goes to the earliest chunks, so sizes differ by at most one and no
    chunk is empty unless ``chunks > total``.
    """
    if chunks < 1:
        raise ValueError("chunks must be >= 1")
    base, extra = divmod(total, chunks)
    n = 0
    for i in range(chunks):
        size = base + (1 if i < extra else 0)
        if size:
            yield n, n + size
        n += size


def drive(
    scene: Scene,
    plan: ChunkPlan,
    on_frame: Callable[[int, PixelArray], None],
) -> int:
    """Run the frame loop for ``plan``, calling ``on_frame(n, frame)`` on capture.

    The scene must already be built (``setup()`` and ``construct()`` run under
    ``_driving``). Returns the number of frames captured.

    ``dt`` is exactly ``1/fps`` on every stepped frame — this is the per-frame
    rate contract. Frame 0 takes no step, so frame ``n`` is the state after
    exactly ``n`` steps, in a chunked run and a whole run alike.
    """
    dt = 1.0 / plan.fps
    renderer = scene.renderer
    captured = 0

    for n in range(plan.n1):
        if n:  # frame 0 is the initial state
            scene.update_mobjects(dt)
            scene.update_meshes(dt)
            scene.update_self(dt)

        if n < plan.step_only:
            continue  # stepped only; nothing composited, nothing kept

        frame = renderer.compose_frame(scene)

        if n >= plan.n0:
            on_frame(n, frame)
            captured += 1

    return captured


def build(scene_class: type[Scene], **kwargs) -> tuple[Scene, float]:
    """Instantiate and build a scene without consuming its wait.

    Returns the scene and the number of seconds it asked to wait for.
    """
    scene = scene_class(**kwargs)
    if not isinstance(scene, ChunkedScene):
        # Any Scene can be driven; it just needs wait() neutralised. Doing it by
        # instance attribute rather than requiring the class to inherit means the
        # existing pieces are drivable unmodified.
        scene.__class__ = type(
            f"Driven{scene_class.__name__}",
            (ChunkedScene, scene_class),
            {},
        )
    scene._driving = True
    scene._driven_seconds = 0.0
    scene.setup()
    try:
        scene.construct()
    except _WaitReached as w:
        scene._driven_seconds = w.duration
    else:
        # construct finished without ever waiting: nothing to drive.
        logger.warning(
            "%s.construct() returned without calling wait(); there is nothing "
            "for the chunked driver to run.", scene_class.__name__,
        )
    if not any(m.get_updaters() for m in scene.mobjects):
        # Cheap guard against the exact failure this class used to have. A scene
        # with no updaters renders the same frame forever, and a chunked render
        # of it would "verify" perfectly while being wrong.
        logger.warning(
            "%s has no updaters attached after build(); every frame will be "
            "identical. If that is not intended, the scene's updaters were "
            "removed before the driver could run them.", scene_class.__name__,
        )
    return scene, scene._driven_seconds


def plan_for(
    scene: Scene,
    n0: int,
    n1: int,
    fps: int | None = None,
    warm: int | None = None,
) -> ChunkPlan:
    """Build the :class:`ChunkPlan` for a chunk of an already-built scene."""
    return ChunkPlan(
        n0=n0,
        n1=n1,
        fps=int(fps if fps is not None else config.frame_rate),
        horizon=FeedbackParams.from_scene(scene).horizon(),
        warm=warm,
    )
