"""Phase 1, static half.

pieces.py does `from manim import *`, so there is no import list to read. Instead:
parse the AST of deck.py + pieces.py, collect every bare Name and every attribute
root, intersect with manim's public namespace, and resolve each surviving name to
the module that actually defines it.

Output: the set of manim modules reachable by static name resolution.
"""

import ast
import inspect
import json
import sys

import manim

TARGETS = ["deck.py", "pieces.py"]


def names_used(path):
    tree = ast.parse(open(path).read(), path)
    used = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            used.add(node.id)
        elif isinstance(node, ast.Attribute):
            # root of a dotted chain, e.g. `config` in config.frame_width
            n = node
            while isinstance(n, ast.Attribute):
                n = n.value
            if isinstance(n, ast.Name):
                used.add(n.id)
    return used


def defining_module(obj):
    """Where does this object actually live? Falls back through several tricks
    because manim re-exports constants (plain ints/arrays) that carry no origin."""
    mod = getattr(obj, "__module__", None)
    if mod:
        return mod
    try:
        return inspect.getmodule(obj).__name__
    except Exception:
        return None


def main():
    manim_ns = {k: v for k, v in vars(manim).items() if not k.startswith("_")}

    used = set()
    per_file = {}
    for t in TARGETS:
        u = names_used(t)
        per_file[t] = sorted(u & manim_ns.keys())
        used |= u

    hits = sorted(used & manim_ns.keys())

    # constants (ints, floats, ndarrays, str) have no __module__; find them by
    # scanning manim's submodules for the identical object.
    const_home = {}
    for name in hits:
        obj = manim_ns[name]
        m = defining_module(obj)
        if m is None:
            for modname, mod in list(sys.modules.items()):
                if not modname.startswith("manim"):
                    continue
                if getattr(mod, name, None) is obj:
                    m = modname
                    break
        const_home[name] = m

    modules = sorted({m for m in const_home.values() if m and m.startswith("manim")})

    print("### names resolved per file")
    for t, u in per_file.items():
        print(f"{t}: {len(u)}")
        for n in u:
            print(f"    {n:<24} -> {const_home.get(n)}")

    print()
    print("### static module set (%d)" % len(modules))
    for m in modules:
        print("   ", m)

    json.dump(
        {"names": const_home, "modules": modules},
        open("audit_static.json", "w"),
        indent=1,
    )


if __name__ == "__main__":
    main()
