"""Repoint every core import of an OpenGL name at the stub, before the OpenGL
modules are deleted. Run once, from the fork root."""

import os
import re

FORK = "/home/onojk123/manimfork"
STUB = "manim.mobject._metaclass"

DOOMED = (
    "manim/mobject/opengl/",
    "manim/renderer/opengl_renderer",
    "manim/renderer/shader",
    "manim/renderer/vectorized_mobject_rendering",
    "manim/opengl/",
)

# any `from <something opengl-ish> import <names>` -> from the stub instead
SRC = r"(?:manim\.mobject\.opengl\.\w+|\.{1,3}mobject\.opengl\.\w+|\.{1,2}opengl\.\w+|manim\.renderer\.opengl_renderer|\.{1,2}renderer\.opengl_renderer|manim\.opengl|\.{1,2}opengl)"
LINE = re.compile(rf"^(\s*)from {SRC} import ([^\n(]+)$", re.M)
PAREN = re.compile(rf"^(\s*)from {SRC} import \(([^)]*)\)", re.M)
MODIMP = re.compile(r"^(\s*)from \.{1,3}mobject\.opengl import opengl_mobject$", re.M)


def rewrite(path):
    s = open(path).read()
    o = s
    s = MODIMP.sub(rf"\1from {STUB} import _metaclass_self as opengl_mobject", s)
    s = PAREN.sub(rf"\1from {STUB} import (\2)", s)
    s = LINE.sub(rf"\1from {STUB} import \2", s)
    # `from ..utils import opengl, space_ops` -> utils/opengl.py is pure numpy and
    # survives, so this one is left alone.
    if s != o:
        open(path, "w").write(s)
        return True
    return False


def main():
    n = 0
    for root, dirs, files in os.walk(f"{FORK}/manim"):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for fn in files:
            if not fn.endswith(".py"):
                continue
            p = os.path.join(root, fn)
            rel = os.path.relpath(p, FORK)
            if any(rel.startswith(d) for d in DOOMED):
                continue
            if rel.endswith("mobject/_metaclass.py"):
                continue
            if rewrite(p):
                n += 1
                print("  rewrote", rel)
    print(f"{n} files repointed at the stub")


if __name__ == "__main__":
    main()
