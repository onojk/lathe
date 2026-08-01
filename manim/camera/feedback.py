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

    __slots__ = ("clear", "decay", "scale", "hue", "fold", "fold_bilinear")

    def __init__(
        self,
        clear: bool = True,
        decay: float = 1.0,
        scale: float = 1.0,
        hue: float = 0.0,
        fold: int = 0,
        fold_bilinear: bool = True,
    ):
        self.clear = clear
        self.decay = float(decay)
        self.scale = float(scale)
        self.hue = float(hue)
        # CUT E2: M-fold of the buffer itself. 0 = off.
        self.fold = int(fold)
        self.fold_bilinear = bool(fold_bilinear)

    @classmethod
    def from_scene(cls, scene) -> FeedbackParams:
        return cls(
            clear=bool(getattr(scene, "clear_each_frame", True)),
            decay=getattr(scene, "feedback_decay", 1.0),
            scale=getattr(scene, "feedback_scale", 1.0),
            hue=getattr(scene, "feedback_hue", 0.0),
            fold=getattr(scene, "feedback_fold", 0),
            fold_bilinear=getattr(scene, "feedback_fold_bilinear", True),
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
            f"scale={self.scale}, hue={self.hue}, fold={self.fold})"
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


def _scale_about_centre(
    rgb: np.ndarray, scale: float, pad_rgb: np.ndarray
) -> np.ndarray:
    """Zoom about the frame centre, keeping the frame size. Uses PIL bilinear so
    the result is identical on every machine for a given input.

    Scaling up crops the centre back out, so every output pixel came from the
    buffer and nothing has to be invented. Scaling down cannot do that — it
    leaves a border with no history behind it, and that border has to be filled
    with the *ground colour*, not with black. Filling it with black rings the
    frame in something that is not the background and then decays that ring
    toward the background over the following frames, which reads as a dark
    vignette creeping inward. ``pad_rgb`` is the camera's own background plane,
    so the border is indistinguishable from a region the trail has finished
    leaving. Taking the whole plane rather than one colour means a non-uniform
    background (a gradient, an image) pads correctly too.
    """
    if abs(scale - 1.0) < 1e-9:
        return rgb
    h, w = rgb.shape[:2]
    nh, nw = max(1, int(round(h * scale))), max(1, int(round(w * scale)))
    img = Image.fromarray(rgb).resize((nw, nh), Image.BILINEAR)
    out = np.asarray(img, dtype=np.uint8)
    if scale > 1.0:  # crop the centre back out — no invented pixels
        y0, x0 = (nh - h) // 2, (nw - w) // 2
        return out[y0 : y0 + h, x0 : x0 + w]
    # scale < 1: paste the shrunken frame into the centre of a field of ground
    pad = np.ascontiguousarray(pad_rgb[..., : rgb.shape[2]]).astype(np.uint8)
    y0, x0 = (h - nh) // 2, (w - nw) // 2
    pad[y0 : y0 + nh, x0 : x0 + nw] = out
    return pad


def _decay_toward(
    rgb: np.ndarray, background: np.ndarray, decay: float
) -> np.ndarray:
    """Move every channel a fraction ``decay`` of the way toward the background,
    quantised so that it actually arrives.

    The obvious implementation — ``clip(bg + (rgb-bg)*decay).astype(uint8)`` —
    does not converge, and the failure is silent. ``astype`` truncates toward
    zero, so a channel approaching the background *from below* gets pushed back
    down by the cast as much as the decay pulled it up, and sticks. With ground
    ``#07090b`` and decay 0.90 a channel entering at 0 stalls at 2 and stays
    there for the rest of the render: ``11 -> (2-11)*0.9 + 11 = 2.9 -> 2``.

    Rounding instead of truncating moves the stall rather than removing it — the
    fixed point lands wherever ``rint(bg + (v-bg)*decay) == v`` first holds,
    which for the same numbers is 6.

    The consequence is not academic. It means a trail never fades to the ground;
    it fades to a permanent residue a few quanta off, and every frame the scene
    has ever drawn stays faintly visible forever. It also means the feedback
    buffer never forgets, which makes :meth:`FeedbackParams.horizon` — and
    therefore cut B's chunk warm-up — describe a convergence that is not
    happening.

    So: round, then force the step. Any channel that should have moved toward
    the background but did not is moved one quantum by hand. Convergence in at
    most 255 frames is then guaranteed by construction rather than by hope, and
    the only frames whose appearance changes are the last two or three of a
    trail's life, where the difference is a single quantum.
    """
    bgf = background.astype(np.float32)
    cur = rgb.astype(np.float32)
    stepped = np.rint(np.clip(bgf + (cur - bgf) * decay, 0, 255))

    bgq = np.rint(bgf)
    # Channels that are not yet at the background but did not move this frame.
    stalled = (stepped == cur) & (cur != bgq)
    stepped = stepped + stalled * np.sign(bgq - cur)

    return stepped.astype(np.uint8)


def apply_feedback(
    prev: np.ndarray,
    background: np.ndarray,
    params: FeedbackParams,
    folder=None,
) -> np.ndarray:
    """Turn last frame into this frame's ground.

    Order is scale -> hue -> decay-toward-background. Decay is last so that a
    fully decayed pixel lands exactly on the background colour rather than on a
    hue-rotated version of it; otherwise an empty frame slowly drifts colour.

    Decay is quantised carefully — see :func:`_decay_toward`. The buffer is uint8,
    and a decay that is correct in real arithmetic can stall permanently in 8-bit.
    """
    out = prev.copy()
    rgb = out[..., :3]
    bg = background[..., :3]

    # CUT E2. Fold the history before anything is done to it, so what decays is
    # the folded figure rather than a figure that gets folded on the way out.
    # Folding last would kaleidoscope a already-decayed frame every time and the
    # 2M images would each carry a different amount of decay.
    if params.fold and folder is not None:
        rgb = folder.apply(rgb)

    rgb = _scale_about_centre(rgb, params.scale, bg)

    if abs(params.hue) > 1e-12:
        # Rotate the trail's colour *relative to the ground*, not its absolute
        # colour. Rotating absolute RGB rotates the ground too — ground #07090b
        # maps to (7.03, 8.97, 11.05) — so every frame the hue nudges the whole
        # field off the background while decay pulls it back, and the two settle
        # into a standoff instead of converging. Measured: ~1% of pixels stall
        # permanently 8/255 off the ground and stay there for the rest of the
        # render.
        #
        # Rotating the difference makes the ground a fixed point by construction
        # (zero difference rotates to zero difference), which is also what the
        # knob is documented to do: age the trail, not the field it sits on.
        # np.rint, not a bare cast: hue rotation preserves the magnitude of the
        # difference (it is a rotation in chroma), so truncating here reintroduces
        # exactly the stall that _decay_toward exists to prevent — the cast eats
        # the fraction that decay was about to remove.
        m = hue_rotation_matrix(params.hue)
        bgf = bg.astype(np.float32)
        diff = (rgb.astype(np.float32) - bgf).reshape(-1, 3)
        rgb = (
            np.rint(np.clip(bgf + (diff @ m.T).reshape(rgb.shape), 0, 255))
            .astype(np.uint8)
        )

    if params.decay < 1.0:
        rgb = _decay_toward(rgb, bg, params.decay)

    out[..., :3] = rgb
    if out.shape[2] == 4:
        out[..., 3] = background[..., 3]
    return out
