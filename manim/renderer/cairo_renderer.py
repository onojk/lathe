from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING, Any

import numpy as np


from .. import config, logger
from ..camera.camera import Camera
from ..camera.feedback import FeedbackParams, apply_feedback
from ..mobject.mobject import Mobject, _AnimationBuilder
from ..scene.scene_file_writer import SceneFileWriter
from ..utils.exceptions import EndSceneEarlyException
from ..utils.iterables import list_update

if TYPE_CHECKING:
    from manim.animation.animation import Animation
    from manim.scene.scene import Scene

    from ..typing import PixelArray

__all__ = ["CairoRenderer"]


class CairoRenderer:
    """A renderer using Cairo.

    Attributes
    ----------
    num_plays : int
        Number of play() functions in the scene.

    time : float
        Time elapsed since initialisation of scene.
    """

    def __init__(
        self,
        file_writer_class: type[SceneFileWriter] = SceneFileWriter,
        camera_class: type[Camera] | None = None,
        skip_animations: bool = False,
        **kwargs: Any,
    ):
        # All of the following are set to EITHER the value passed via kwargs,
        # OR the value stored in the global config dict at the time of
        # _instance construction_.
        self._file_writer_class = file_writer_class
        camera_cls = camera_class if camera_class is not None else Camera
        self.camera = camera_cls()
        self._original_skipping_status = skip_animations
        self.skip_animations = skip_animations
        self.animations_hashes: list[str | None] = []
        self.num_plays = 0
        self.time = 0.0
        self.static_image: PixelArray | None = None
        # CUT A: previous composited frame, and the scene's feedback settings.
        self._feedback_buf: PixelArray | None = None
        self.feedback = FeedbackParams()
        # CUT E2: the buffer fold's sampling map. Depends only on M and the frame
        # size, never on the contents or the frame number, so it is built once and
        # reused — which is also what makes it trivially deterministic.
        self._folder: Any = None
        self._folder_key: tuple | None = None

    def init_scene(self, scene: Scene) -> None:
        self.file_writer: Any = self._file_writer_class(
            self,
            scene.__class__.__name__,
        )

    def play(
        self,
        scene: Scene,
        *args: Animation | Mobject | _AnimationBuilder,
        **kwargs: Any,
    ) -> None:
        # Reset skip_animations to the original state.
        # Needed when rendering only some animations, and skipping others.
        self.skip_animations = self._original_skipping_status
        self.update_skipping_status()

        scene.compile_animation_data(*args, **kwargs)

        if self.skip_animations:
            logger.debug(f"Skipping animation {self.num_plays}")
            hash_current_animation = None
            self.time += scene.duration
        else:
            # STUB (phase 2, caching cut). Upstream hashed the scene, camera,
            # animation list and every mobject to decide whether a partial movie
            # file could be reused. The `disable_caching` path already existed and
            # just numbers the segment instead; that path is now the only one.
            # An engine whose scenes are one long wait() with updaters underneath
            # never gets a cache hit anyway — the hash covers state that changes
            # every frame — so this only ever cost time.
            hash_current_animation = f"uncached_{self.num_plays:05}"
        # adding None as a partial movie file will make file_writer ignore the latter.
        self.file_writer.add_partial_movie_file(hash_current_animation)
        self.animations_hashes.append(hash_current_animation)
        logger.debug(
            "List of the first few animation hashes of the scene: %(h)s",
            {"h": str(self.animations_hashes[:5])},
        )

        self.file_writer.begin_animation(not self.skip_animations)
        scene.begin_animations()

        # Save a static image, to avoid rendering non moving objects.
        self.save_static_frame_data(scene, scene.static_mobjects)

        if scene.is_current_animation_frozen_frame():
            self.update_frame(scene, mobjects=scene.moving_mobjects)
            # self.duration stands for the total run time of all the animations.
            # In this case, as there is only a wait, it will be the length of the wait.
            self.freeze_current_frame(scene.duration)
        else:
            scene.play_internal()
        self.file_writer.end_animation(not self.skip_animations)

        self.num_plays += 1

    def update_frame(  # TODO Description in Docstring
        self,
        scene: Scene,
        mobjects: Iterable[Mobject] | None = None,
        include_submobjects: bool = True,
        ignore_skipping: bool = True,
        **kwargs: Any,
    ) -> None:
        """Update the frame.

        Parameters
        ----------
        scene

        mobjects
            list of mobjects

        include_submobjects

        ignore_skipping

        **kwargs
        """
        if self.skip_animations and not ignore_skipping:
            return
        if not mobjects:
            mobjects = list_update(
                scene.mobjects,
                scene.foreground_mobjects,
            )
        # CUT A. Stock manim has exactly two grounds for a frame: the cached
        # static image, or a wipe to the background colour. A third is added
        # here — last frame, decayed/scaled/hue-rotated — and it takes priority
        # over the wipe whenever the scene asks for it.
        self.feedback = FeedbackParams.from_scene(scene)
        if self.static_image is not None:
            self.camera.set_frame_to_background(self.static_image)
        elif self.feedback.enabled and self._feedback_buf is not None:
            self.camera.set_frame_to_background(
                apply_feedback(
                    self._feedback_buf,
                    self.camera.background,
                    self.feedback,
                    self._folder_for(self._feedback_buf),
                )
            )
        else:
            self.camera.reset()

        kwargs["include_submobjects"] = include_submobjects
        self.camera.capture_mobjects(mobjects, **kwargs)

    def _folder_for(self, frame: PixelArray):
        """The CUT E2 fold map for the current settings, built at most once.

        Keyed on ``(M, height, width, bilinear)``. If the scene is not folding,
        this is ``None`` and ``apply_feedback`` skips the fold entirely.
        """
        if not self.feedback.fold:
            return None
        h, w = frame.shape[:2]
        key = (self.feedback.fold, h, w, self.feedback.fold_bilinear)
        if key != self._folder_key:
            from ..camera.buffer_fold import BufferFold

            self._folder = BufferFold(
                self.feedback.fold, w, h, bilinear=self.feedback.fold_bilinear
            )
            self._folder_key = key
        return self._folder

    def compose_frame(
        self,
        scene: Scene,
        moving_mobjects: Iterable[Mobject] | None = None,
    ) -> PixelArray:
        """Composite one frame and advance the feedback buffer, without writing
        it anywhere.

        CUT B calls this directly. A chunk that does not start at frame 0 has to
        rebuild the feedback buffer before it may capture anything, which means
        composing frames it then throws away — so composing and writing cannot be
        the same operation. :meth:`render` is now just this plus a write, so the
        warm-up path and the capture path are the same code and cannot drift.
        """
        self.update_frame(scene, moving_mobjects)
        frame = self.get_frame()
        # Retain the composited result, not the mobject layer, so trails feed on
        # trails. This is the fork's only piece of deliberate inter-frame state,
        # and cut B has to reconstruct it at every chunk boundary.
        if self.feedback.enabled:
            self._feedback_buf = frame
        return frame

    def render(
        self,
        scene: Scene,
        time: float,
        moving_mobjects: Iterable[Mobject] | None = None,
    ) -> None:
        self.add_frame(self.compose_frame(scene, moving_mobjects))

    def get_frame(self) -> PixelArray:
        """Gets the current frame as NumPy array.

        Returns
        -------
        PixelArray
            NumPy array of pixel values of each pixel in screen.
            The shape of the array is height x width x 3.
        """
        return np.array(self.camera.pixel_array)

    def add_frame(self, frame: PixelArray, num_frames: int = 1) -> None:
        """Adds a frame to the video_file_stream

        Parameters
        ----------
        frame
            The frame to add, as a pixel array.
        num_frames
            The number of times to add frame.
        """
        dt = 1 / self.camera.frame_rate
        if self.skip_animations:
            return
        self.time += num_frames * dt
        self.file_writer.write_frame(frame, num_frames=num_frames)

    def freeze_current_frame(self, duration: float) -> None:
        """Adds a static frame to the movie for a given duration. The static frame is the current frame.

        Parameters
        ----------
        duration
            [description]
        """
        dt = 1 / self.camera.frame_rate
        self.add_frame(
            self.get_frame(),
            num_frames=int(duration / dt),
        )

    def show_frame(self, scene: Scene) -> None:
        """Opens the current frame in the Default Image Viewer
        of your system.
        """
        self.update_frame(scene, ignore_skipping=True)
        self.camera.get_image().show()

    def save_static_frame_data(
        self,
        scene: Scene,
        static_mobjects: Iterable[Mobject],
    ) -> PixelArray | None:
        """Compute and save the static frame, that will be reused at each frame
        to avoid unnecessarily computing static mobjects.

        Parameters
        ----------
        scene
            The scene played.
        static_mobjects
            Static mobjects of the scene. If None, self.static_image is set to None.

        Returns
        -------
        PixelArray | None
            The static image computed. The return value is None if there are no static mobjects in the scene.
        """
        self.static_image = None
        if not static_mobjects:
            return None
        # CUT A. The static-image optimisation bakes the non-moving mobjects into
        # a fixed ground and reuses it every frame. That is exactly the slot the
        # feedback buffer needs, and the two cannot both own it: baking would
        # freeze the trails at frame 0. Feedback wins, and the static mobjects
        # get redrawn each frame like everything else.
        if FeedbackParams.from_scene(scene).enabled:
            return None
        self.update_frame(scene, mobjects=static_mobjects)
        self.static_image = self.get_frame()
        return self.static_image

    def update_skipping_status(self) -> None:
        """This method is used internally to check if the current
        animation needs to be skipped or not. It also checks if
        the number of animations that were played correspond to
        the number of animations that need to be played, and
        raises an EndSceneEarlyException if they don't correspond.
        """
        # there is always at least one section -> no out of bounds here
        if self.file_writer.sections[-1].skip_animations:
            self.skip_animations = True
        if config["save_last_frame"]:
            self.skip_animations = True
        if (
            config.from_animation_number > 0
            and self.num_plays < config.from_animation_number
        ):
            self.skip_animations = True
        if (
            config.upto_animation_number >= 0
            and self.num_plays > config.upto_animation_number
        ):
            self.skip_animations = True
            raise EndSceneEarlyException()

    def scene_finished(self, scene: Scene) -> None:
        # If no animations in scene, render an image instead
        if self.num_plays:
            self.file_writer.finish()
        elif config.write_to_movie:
            config.save_last_frame = True
            config.write_to_movie = False
        else:
            self.static_image = None
            self.update_frame(scene)

        if config["save_last_frame"]:
            self.static_image = None
            self.update_frame(scene)
            self.file_writer.save_image(self.camera.get_image())
