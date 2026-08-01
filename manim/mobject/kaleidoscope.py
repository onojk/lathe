"""CUT E1 — kaleidoscopic mirroring, geometry fold.

Ported from superanimator's ``--mirror`` path, which is where this geometry is
already correct. **There is no ``mirror.py``** — anywhere on this machine. The
source of truth is:

* ``superanimator/choreograph.py`` — ``wedge = pi/mirror``, ``copies = 2*mirror``,
  and the wedge-area coverage arithmetic.
* ``superanimator/render.py`` — ``tri()`` (the fold into ``[0, wedge]``) and
  ``affine()`` (reflect-then-rotate-then-translate, flip inside the linear part).

The rulings below are lifted from those two files, which is why this is a port
rather than a rewrite. If a ``mirror.py`` turns up later and disagrees, this
module needs re-checking against it.

The construction
----------------
Author **one wedge** of ``pi / N``. Emit **2N images** of it, alternating
reflection, and the circle is full. ``2N`` and not ``N`` because a reflection
alone leaves every other wedge bare — a mirror pair is the unit that tiles, not a
single mirror.

Sector ``k`` spans ``[k*wedge, (k+1)*wedge]``. Odd sectors are the mirror of the
sector before them, so **their angle runs backwards from their far edge**::

    ang = k*wedge + (wedge - th   if k odd   else th)

Reflecting about zero instead of about the shared edge is the classic way to get
a rosette with alternate wedges empty.

Three rulings carried across, each of which is load-bearing:

1. **Odd images run backwards from the far edge.** Above. Without it the seams
   do not join and the figure reads as N copies with gaps rather than 2N images
   of one thing.

2. **``th`` is folded back into ``[0, wedge]`` every frame**, by :func:`fold`
   (superanimator's ``tri``). An element that drifts out of the fundamental
   domain lands in its neighbour's sector and the symmetry silently stops
   holding — silently, because every image is still drawn, just from the wrong
   place. Reflecting at the wedge edge rather than wrapping also means an element
   reaching a seam *turns back*, and because the neighbouring sector is its
   mirror image the turn reads as the element continuing straight across.

3. **Reflect, then rotate, then translate — as one general affine.** The linear
   part is built first *including* the flip, and the translation is solved
   afterwards so the element lands exactly on its target point. Reflection has
   **negative determinant**, so any bounding-box or offset arithmetic done before
   the flip shifts every mirrored image off its own radius and breaks the
   symmetry by a few pixels everywhere. See :func:`image_linear`.

Cairo charges per mobject, not per point. **All 2N images of one element stay a
single VMobject**, packed as subpaths — manim splits subpaths wherever
consecutive curves are not end-to-start contiguous, so concatenating the
transformed point arrays is all that is required. 32 images of a 13-curve motif
is one mobject with 32 subpaths, not 32 mobjects.

Disorder
--------
A mandala's whole claim is that all 2N images are identical. Cut D's
:class:`~manim.mobject.integrated_phase.Disorder` breaks exactly that claim, and
it is wired in **per image, not per element**: image ``k`` sits slightly off where
the fold says it should. The deviation is an angular offset added to that image's
placement angle, carried in an :class:`~manim.mobject.integrated_phase.IntegratedPhase`
over ``2N`` entries, so it obeys cut C's rules — integrated, per frame, never
assigned.
"""

from __future__ import annotations

import numpy as np

from .integrated_phase import Disorder, IntegratedPhase
from .types.vectorized_mobject import VMobject

__all__ = ["fold", "sectors", "image_linear", "Kaleidoscope"]

TAU = 2.0 * np.pi


def fold(x: float | np.ndarray, wedge: float) -> float | np.ndarray:
    """Reflect ``x`` into ``[0, wedge]``. superanimator's ``tri``.

    Analytic, so it stays closed form per frame and costs nothing to evaluate at
    an arbitrary frame index — which is what lets cut B start a chunk anywhere.
    Reflecting rather than wrapping is deliberate: see ruling 2 in the module
    docstring.
    """
    if wedge <= 0:
        return x
    m = np.mod(x, 2.0 * wedge)
    return wedge - np.abs(m - wedge)


def sectors(n_fold: int) -> list[tuple[float, bool]]:
    """``(sector_start, reflect)`` for each of the ``2N`` images."""
    if n_fold < 1:
        raise ValueError("n_fold must be >= 1")
    wedge = np.pi / n_fold
    return [(k * wedge, k % 2 == 1) for k in range(2 * n_fold)]


def image_linear(k: int, wedge: float, deviation: float = 0.0) -> np.ndarray:
    """The 2x2 linear part for image ``k``. Reflection included, applied first.

    For an even image this is a plain rotation by ``k*wedge``. For an odd image it
    is ``R((k+1)*wedge) @ diag(1, -1)`` — flip about the x-axis, *then* rotate —
    which sends ``th`` to ``(k+1)*wedge - th``, exactly the backwards-from-the-far-
    edge rule. Building it in that order is the whole point: the flip is part of
    the linear map, not a correction applied to an already-placed copy.

    ``deviation`` (cut D) is added to the image's angle. It rotates the image as a
    whole, so a disordered image is still a rigid image of the wedge — it is in
    the wrong *place*, not the wrong *shape*.
    """
    a = ((k + 1) * wedge if k % 2 else k * wedge) + deviation
    c, s = np.cos(a), np.sin(a)
    L = np.array([[c, -s], [s, c]], dtype=np.float64)
    if k % 2:
        L = L @ np.array([[1.0, 0.0], [0.0, -1.0]], dtype=np.float64)
    return L


class Kaleidoscope(VMobject):
    """``2N`` images of one authored wedge, packed into a single VMobject.

    Parameters
    ----------
    n_fold
        ``N``. The wedge is ``pi/N`` and there are ``2N`` images.
    centre
        The point everything is folded about.
    disorder
        Cut D's dial, in ``[0, 1]``. ``0`` is a perfect mandala.
    disorder_mode
        ``"fixed"`` (a flawed rosette — each image permanently off) or
        ``"wander"`` (a breathing one).
    disorder_seed
        Held fixed across a ladder of renders so the same images deviate.

    Use :meth:`refold` once per frame with the source element's points.
    """

    def __init__(
        self,
        n_fold: int = 6,
        centre: np.ndarray | None = None,
        disorder: float | None = None,
        disorder_mode: str = Disorder.FIXED,
        disorder_seed: int = 0,
        wander_frames: float = 90.0,
        slack: float | None = None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        if n_fold < 1:
            raise ValueError("n_fold must be >= 1")
        self.n_fold = int(n_fold)
        self.wedge = np.pi / self.n_fold
        self.centre = np.zeros(3) if centre is None else np.asarray(centre, float)
        self._sectors = sectors(self.n_fold)

        n_images = 2 * self.n_fold
        # Per-IMAGE deviation. rate=0 because the images do not turn on their own
        # — the only thing that moves them is the authored deviation, which is
        # exactly the claim cut D is making. In "fixed" mode advance() is a no-op
        # and the offset is constant; in "wander" mode it breathes.
        # CUT F1. A rosette's law is "these 2N images are the same image", and the
        # scale that law lives at is the wedge — so for this construction the
        # period is not an assumption, it is the definition. `slack=0.2` therefore
        # means the same relative thing at N=8 and N=32, where `disorder=0.2`
        # would not.
        self._dis = (
            Disorder(
                n_images,
                slack=slack,
                period=self.wedge,
                mode=disorder_mode,
                seed=disorder_seed,
                wander_frames=wander_frames,
            )
            if slack is not None
            else Disorder(
                n_images,
                disorder=0.0 if disorder is None else disorder,
                mode=disorder_mode,
                seed=disorder_seed,
                wander_frames=wander_frames,
            )
        )
        self._phase = IntegratedPhase(n_images, rate=0.0, disorder=self._dis)

    # -- the fold --------------------------------------------------------
    @property
    def deviations(self) -> np.ndarray:
        """Current per-image angular deviation, radians."""
        return self._phase.phase

    def advance(self) -> None:
        """One frame of the deviation. Per frame, integrated, never assigned."""
        self._phase.advance()

    def refold(self, source_points: np.ndarray) -> None:
        """Rebuild all ``2N`` images from the element's current points.

        ``source_points`` are the authored wedge element's points, in world
        coordinates. They are taken relative to ``centre``, mapped by each image's
        linear part, and shifted back — translation solved after the linear map,
        never before.
        """
        src = np.asarray(source_points, dtype=np.float64)
        if src.size == 0:
            self.points = np.zeros((0, 3))
            return

        rel = src[:, :2] - self.centre[:2]
        dev = self._phase.phase
        out = np.empty((len(self._sectors) * len(src), 3), dtype=np.float64)

        for k in range(len(self._sectors)):
            L = image_linear(k, self.wedge, float(dev[k]))
            block = out[k * len(src):(k + 1) * len(src)]
            block[:, :2] = rel @ L.T + self.centre[:2]
            block[:, 2] = self.centre[2]

        # One VMobject. Subpaths fall out of concatenation because manim splits
        # wherever consecutive curves are not end-to-start contiguous, and two
        # different images of the same element are never contiguous.
        self.points = out
