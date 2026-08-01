"""CUT E2 — buffer fold. Kaleidoscope the *history* rather than the objects.

Cut E1 folds geometry: it emits 2N images of an authored wedge, so every image is
a copy of something that exists. This folds the **feedback buffer** instead —
the previous frame, reflected and rotated into 2M images before it is composited
back as this frame's ground.

The difference is what can be symmetric. E1 can only fold things that are
*objects*. E2 folds whatever was on screen, which means **one continuous thing
that never repeats can paint a symmetric rosette purely by moving**, and its
trail is the mandala. The geometry path cannot do that at all — there is no
mobject to replicate, only a history.

How the fold works
------------------
Same fundamental domain as E1, same alternating reflection, but resolved per
*pixel* rather than per object. For an output pixel at polar ``(r, theta)`` about
the centre:

    k     = floor(theta / wedge)
    local = theta - k*wedge
    local = wedge - local        if k is odd
    sample the source at (r, local)

so every sector is filled by reading the fundamental wedge back out. Content that
was outside the wedge is discarded; content inside it is replicated 2M times.

Two properties worth knowing, both of which fall out of that formulation:

**The fold is very nearly, but not exactly, idempotent on the wedge.** Inside
sector 0, ``k = 0`` and ``local = theta``, so the source coordinate *is* the
destination coordinate — analytically. In floating point it is not: ``r`` and
``theta`` come from ``hypot``/``arctan2`` and go back through ``cos``/``sin``, and
the round trip lands a fraction of a pixel off. Under bilinear that fraction is a
real blend, so re-folding does blur slightly.

Measured on random noise at M=10: ``fold(fold(x)) != fold(x)`` in both sampling
modes. Repeated folding **converges to a fixed point rather than diverging** —
after 51 applications with bilinear, after 3 with nearest. So the blur is bounded
and self-limiting, not cumulative-without-end; but it is not zero, and the
docstring claim that sector 0 samples "the same pixel" would have been wrong.

**The map is fixed for the whole render.** It depends only on ``M``, the frame
size and the centre — never on the frame contents or the frame number. So it is
computed once and applied as a gather. That also makes it trivially deterministic:
the same integer indices and the same float weights every frame, every run, every
chunk.

Exactness
---------
This was the open question, since a fold is a resample at arbitrary wedge angles
that lands off pixel centres, and cut B already found bilinear diffusion
outliving its own decay curve. See NOTES phase 8 for the measured answer.
"""

from __future__ import annotations

import numpy as np

__all__ = ["BufferFold"]


class BufferFold:
    """A precomputed 2M-image fold of a frame buffer.

    Parameters
    ----------
    m_fold
        ``M``. The wedge is ``pi/M`` and there are ``2M`` images.
    width, height
        Frame size in pixels. The map is built for exactly this size.
    centre
        ``(x, y)`` in pixels. Defaults to the frame centre.
    bilinear
        ``True`` samples with bilinear weights, ``False`` snaps to the nearest
        source pixel. Nearest is exactly reproducible by construction and aliases
        visibly on thin strokes; bilinear is smooth. Both are deterministic.
    """

    __slots__ = ("m_fold", "wedge", "shape", "_idx", "_w", "_nearest")

    def __init__(
        self,
        m_fold: int,
        width: int,
        height: int,
        centre: tuple[float, float] | None = None,
        bilinear: bool = True,
    ):
        if m_fold < 1:
            raise ValueError("m_fold must be >= 1")
        self.m_fold = int(m_fold)
        self.wedge = np.pi / self.m_fold
        self.shape = (int(height), int(width))
        self._nearest = not bilinear

        h, w = self.shape
        cx, cy = (w / 2.0, h / 2.0) if centre is None else centre

        yy, xx = np.mgrid[0:h, 0:w]
        dx = xx - cx
        dy = yy - cy
        r = np.hypot(dx, dy)
        theta = np.arctan2(dy, dx)

        # Fold into [0, wedge] with alternating reflection — the same rule as the
        # geometry fold, resolved per pixel.
        k = np.floor(theta / self.wedge)
        local = theta - k * self.wedge
        odd = (np.mod(k, 2) != 0)
        local = np.where(odd, self.wedge - local, local)

        sx = cx + r * np.cos(local)
        sy = cy + r * np.sin(local)

        if self._nearest:
            ix = np.clip(np.rint(sx).astype(np.int64), 0, w - 1)
            iy = np.clip(np.rint(sy).astype(np.int64), 0, h - 1)
            self._idx = (iy * w + ix).ravel()
            self._w = None
        else:
            x0 = np.floor(sx).astype(np.int64)
            y0 = np.floor(sy).astype(np.int64)
            fx = (sx - x0).astype(np.float32)
            fy = (sy - y0).astype(np.float32)
            x0c = np.clip(x0, 0, w - 1)
            x1c = np.clip(x0 + 1, 0, w - 1)
            y0c = np.clip(y0, 0, h - 1)
            y1c = np.clip(y0 + 1, 0, h - 1)
            # four gather indices and their weights, flattened once
            self._idx = np.stack([
                (y0c * w + x0c).ravel(),
                (y0c * w + x1c).ravel(),
                (y1c * w + x0c).ravel(),
                (y1c * w + x1c).ravel(),
            ])
            self._w = np.stack([
                ((1 - fx) * (1 - fy)).ravel(),
                (fx * (1 - fy)).ravel(),
                ((1 - fx) * fy).ravel(),
                (fx * fy).ravel(),
            ])

    def apply(self, frame: np.ndarray) -> np.ndarray:
        """Return ``frame`` folded into ``2M`` images.

        Shape and dtype are preserved. An alpha channel, if present, is folded
        with everything else — it is part of the history too.
        """
        h, w = self.shape
        if frame.shape[:2] != (h, w):
            raise ValueError(
                f"BufferFold built for {(h, w)}, got {frame.shape[:2]}"
            )
        ch = frame.shape[2] if frame.ndim == 3 else 1
        flat = frame.reshape(h * w, ch)

        if self._nearest:
            out = flat[self._idx]
        else:
            acc = np.zeros((h * w, ch), dtype=np.float32)
            for i in range(4):
                acc += flat[self._idx[i]].astype(np.float32) * self._w[i][:, None]
            # Round rather than truncate, for the same reason _decay_toward does:
            # a truncating cast here biases every folded pixel downward and the
            # bias compounds because the result is fed back in next frame.
            out = np.rint(acc)

        return np.clip(out, 0, 255).astype(frame.dtype).reshape(frame.shape)
