"""Frame feedback — CUT A.

Stock behaviour is that the camera wipes its pixel array to the background colour
before every frame, so a frame can only ever show the mobjects that exist at that
instant. Here that wipe becomes optional. When it is off, the previous frame is
composited back *under* the current one, having first been decayed toward the
background, scaled slightly about the centre, and rotated in hue.

Three knobs, all per-frame (never per-second — this fork integrates against a
frame index, so a decay of 0.9 means 0.9 per frame at any frame rate):

    decay  1.0 = the previous frame is kept exactly -> unbounded accumulation.
           0.0 = the previous frame is gone -> identical to the stock wipe.
           Anything between is a trail whose 1/255 visibility horizon is
           log(1/255)/log(decay) frames. That number matters in cut B.

    scale  1.0 = still. >1 zooms the feedback outward each frame, so trails
           bloom away from centre; <1 sucks them inward. A few thousandths is
           already a strong effect at 30fps because it compounds.

    hue    turns of hue rotation per frame, applied to the decayed buffer only.
           A trail therefore drifts in colour as it ages while the freshly-drawn
           mobjects stay their true colour.

Set them on the Scene:

    class Piece(Scene):
        clear_each_frame = False
        feedback_decay   = 0.94
        feedback_scale   = 1.003
        feedback_hue     = 0.002

Everything here is pure numpy + PIL and carries no state of its own, so it stays
deterministic and is safe to call from a worker rendering an arbitrary frame
range.
"""

from __future__ import annotations

import numpy as np
from PIL import Image

__all__ = ["FeedbackParams", "hue_rotation_matrix", "apply_feedback"]


class FeedbackParams:
    """Scene-level feedback settings, read off a Scene by :meth:`from_scene`."""

    __slots__ = ("clear", "decay", "scale", "hue")

    def __init__(
        self,
        clear: bool = True,
        decay: float = 1.0,
        scale: float = 1.0,
        hue: float = 0.0,
    ):
        self.clear = clear
        self.decay = float(decay)
        self.scale = float(scale)
        self.hue = float(hue)

    @classmethod
    def from_scene(cls, scene) -> FeedbackParams:
        return cls(
            clear=bool(getattr(scene, "clear_each_frame", True)),
            decay=getattr(scene, "feedback_decay", 1.0),
            scale=getattr(scene, "feedback_scale", 1.0),
            hue=getattr(scene, "feedback_hue", 0.0),
        )

    @property
    def enabled(self) -> bool:
        return not self.clear

    def horizon(self) -> int:
        """Frames until a pixel of the feedback buffer decays below 1/255 — i.e.
        how much history a frame actually depends on. Cut B needs this to know
        how far to warm up before a chunk boundary."""
        if not self.enabled:
            return 0
        if self.decay >= 1.0:
            return -1  # never forgets
        if self.decay <= 0.0:
            return 0
        return int(np.ceil(np.log(1.0 / 255.0) / np.log(self.decay)))

    def __repr__(self) -> str:
        return (
            f"FeedbackParams(clear={self.clear}, decay={self.decay}, "
            f"scale={self.scale}, hue={self.hue})"
        )


def hue_rotation_matrix(turns: float) -> np.ndarray:
    """3x3 RGB hue rotation, via the usual YIQ luma-preserving construction."""
    theta = float(turns) * 2.0 * np.pi
    c, s = np.cos(theta), np.sin(theta)
    return np.array(
        [
            [
                0.299 + 0.701 * c + 0.168 * s,
                0.587 - 0.587 * c + 0.330 * s,
                0.114 - 0.114 * c - 0.497 * s,
            ],
            [
                0.299 - 0.299 * c - 0.328 * s,
                0.587 + 0.413 * c + 0.035 * s,
                0.114 - 0.114 * c + 0.292 * s,
            ],
            [
                0.299 - 0.300 * c + 1.250 * s,
                0.587 - 0.588 * c - 1.050 * s,
                0.114 + 0.886 * c - 0.203 * s,
            ],
        ],
        dtype=np.float32,
    )


def _scale_about_centre(rgb: np.ndarray, scale: float) -> np.ndarray:
    """Zoom about the frame centre, keeping the frame size. Uses PIL bilinear so
    the result is identical on every machine for a given input."""
    if abs(scale - 1.0) < 1e-9:
        return rgb
    h, w = rgb.shape[:2]
    nh, nw = max(1, int(round(h * scale))), max(1, int(round(w * scale)))
    img = Image.fromarray(rgb).resize((nw, nh), Image.BILINEAR)
    out = np.asarray(img, dtype=np.uint8)
    if scale > 1.0:  # crop the centre back out
        y0, x0 = (nh - h) // 2, (nw - w) // 2
        return out[y0 : y0 + h, x0 : x0 + w]
    # scale < 1: paste the shrunken frame into the centre of a black field
    pad = np.zeros((h, w, rgb.shape[2]), dtype=np.uint8)
    y0, x0 = (h - nh) // 2, (w - nw) // 2
    pad[y0 : y0 + nh, x0 : x0 + nw] = out
    return pad


def apply_feedback(
    prev: np.ndarray, background: np.ndarray, params: FeedbackParams
) -> np.ndarray:
    """Turn last frame into this frame's ground.

    Order is scale -> hue -> decay-toward-background. Decay is last so that a
    fully decayed pixel lands exactly on the background colour rather than on a
    hue-rotated version of it; otherwise an empty frame slowly drifts colour.
    """
    out = prev.copy()
    rgb = out[..., :3]

    rgb = _scale_about_centre(rgb, params.scale)

    if abs(params.hue) > 1e-12:
        m = hue_rotation_matrix(params.hue)
        flat = rgb.reshape(-1, 3).astype(np.float32)
        rgb = np.clip(flat @ m.T, 0, 255).astype(np.uint8).reshape(rgb.shape)

    if params.decay < 1.0:
        bg = background[..., :3].astype(np.float32)
        rgb = np.clip(
            bg + (rgb.astype(np.float32) - bg) * params.decay, 0, 255
        ).astype(np.uint8)

    out[..., :3] = rgb
    if out.shape[2] == 4:
        out[..., 3] = background[..., 3]
    return out
