"""Strip every import line referring to paths that were just deleted.

Handles the four shapes manim actually uses:
    from .a.b import *
    from manim.a.b import Thing
    from ..a.b import Thing
    import manim.a.b
plus parenthesised multi-line `from x import (\n a,\n b,\n)` forms.
"""

import os
import re
import sys

FORK = "/home/onojk123/manimfork"


def mods_for(path):
    """Every module name that lived under this deleted path."""
    rel = os.path.relpath(path, FORK)
    if rel.endswith(".py"):
        rel = rel[:-3]
    parts = rel.split(os.sep)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def build_patterns(mod):
    # A deleted *package* takes its submodules with it, so match the dotted
    # prefix rather than the exact name: deleting manim/mobject/three_d must
    # also kill `from manim.mobject.three_d.three_d_utils import (...)`.
    tail = re.escape(mod[len("manim.") :]) + r"(?:\.\w+)*"
    leaf = re.escape(mod.split(".")[-1]) + r"(?:\.\w+)*"
    return [
        # absolute, single or parenthesised
        re.compile(rf"^from manim\.{tail} import \([^)]*\)\n", re.M),
        re.compile(rf"^from manim\.{tail} import .*\n", re.M),
        re.compile(rf"^import manim\.{tail}.*\n", re.M),
        # relative with any number of leading dots
        re.compile(rf"^from \.+{tail} import \([^)]*\)\n", re.M),
        re.compile(rf"^from \.+{tail} import .*\n", re.M),
        # bare relative leaf, e.g. `from .three_d_camera import *`
        re.compile(rf"^from \.+{leaf} import \([^)]*\)\n", re.M),
        re.compile(rf"^from \.+{leaf} import .*\n", re.M),
    ]


def main():
    mods = [mods_for(p) for p in sys.argv[1:]]
    pats = []
    for m in mods:
        pats += build_patterns(m)

    n = 0
    for root, dirs, files in os.walk(f"{FORK}/manim"):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for fn in files:
            if not fn.endswith(".py"):
                continue
            p = os.path.join(root, fn)
            s = open(p).read()
            o = s
            for pat in pats:
                s = pat.sub("", s)
            if s != o:
                open(p, "w").write(s)
                n += 1
    print(f"  pruned imports in {n} files")


if __name__ == "__main__":
    main()
