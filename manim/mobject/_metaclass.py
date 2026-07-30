"""STUB (phase 2, opengl cut).

The OpenGL renderer reached into core through two mechanisms, and this module
replaces both:

1. ``ConvertToOpenGL``, a metaclass on Mobject, VMobject, VGroup, VDict, Group,
   VectorizedPoint, DashedVMobject and ~15 more. Its entire job was rewriting a
   class's bases to the OpenGL counterparts when ``config.renderer == OPENGL``.
   With the OpenGL renderer gone that branch can never be taken, so the metaclass
   collapses to exactly what it subclassed: ``ABCMeta``. ``_converted_classes`` is
   kept as a dead list because config's renderer setter appends to it.

2. The ``OpenGL*`` classes themselves, which appear across animation/ and scene/
   in ``isinstance`` checks and ``X | OpenGLX`` type unions. They are replaced by
   empty sentinel classes: nothing in a cairo-only engine is ever an instance of
   one, so every ``isinstance`` goes False and every union degrades to its cairo
   half. That is the behaviour the deleted code already had whenever the cairo
   renderer was selected.

This is the largest stub in the fork, and it is the price of the OpenGL cut.
"""

from __future__ import annotations

from abc import ABCMeta

__all__ = [
    "ConvertToOpenGL",
    "OpenGLMobject",
    "OpenGLVMobject",
    "OpenGLGroup",
    "OpenGLVGroup",
    "OpenGLPMobject",
    "OpenGLSurface",
    "OpenGLPoint",
    "OpenGLCamera",
    "OpenGLRenderer",
]


class ConvertToOpenGL(ABCMeta):
    """Formerly swapped bases for the OpenGL renderer. Now plain ABCMeta."""

    _converted_classes: list[type] = []

    def __init__(cls, name, bases, namespace):  # noqa: N805
        super().__init__(name, bases, namespace)
        cls._converted_classes.append(cls)


class _Absent:
    """A class with no instances, ever."""

    __slots__ = ()

    def __init__(self, *a, **k):
        raise TypeError(
            f"{type(self).__name__} was removed with the OpenGL renderer "
            "in this fork; it exists only to keep isinstance() checks honest."
        )


class OpenGLMobject(_Absent):
    pass


class OpenGLVMobject(_Absent):
    pass


class OpenGLGroup(_Absent):
    pass


class OpenGLVGroup(_Absent):
    pass


class OpenGLPMobject(_Absent):
    pass


class OpenGLSurface(_Absent):
    pass


class OpenGLPoint(_Absent):
    pass


class OpenGLCamera(_Absent):
    pass


class OpenGLRenderer(_Absent):
    pass


class _AnimationBuilder(_Absent):
    """`animation.animation` tests `isinstance(anim, opengl_mobject._AnimationBuilder)`."""

_metaclass_self = __import__("sys").modules[__name__]
