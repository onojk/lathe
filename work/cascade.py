"""Delete-pass driver.

Repeatedly `import manim`. Whenever a module fails because something it imports
at module scope is gone, remove that module too and prune every reference to it,
recording the edge (victim <- casualty). The printed chain IS the phase-2 finding
for a subsystem: how far the blast radius reaches past the files you meant to cut.

  usage: python cascade.py <label>          # runs until import succeeds
         python cascade.py <label> --dry    # show the next casualty only
"""

import os
import re
import subprocess
import sys

FORK = "/home/onojk123/manimfork"
PY = f"{FORK}/.venv/bin/python"


def try_import():
    """-> (ok, failing_file, missing_name)"""
    r = subprocess.run(
        [PY, "-c", "import manim"], capture_output=True, text=True, cwd=FORK
    )
    if r.returncode == 0:
        return True, None, None
    tb = r.stderr
    # last 'File "...manim/...", line N, in <module>' frame before the error
    frames = re.findall(r'File "([^"]*/manim/[^"]*\.py)", line \d+, in <module>', tb)
    missing = re.search(r"No module named '([^']+)'|cannot import name '([^']+)'", tb)
    name = None
    if missing:
        name = missing.group(1) or missing.group(2)
    victim = None
    for f in reversed(frames):
        if not f.endswith("/manim/__init__.py"):
            victim = f
            break
    return False, victim, name


def mod_of(path):
    rel = os.path.relpath(path, FORK)[:-3].split(os.sep)
    if rel[-1] == "__init__":
        rel = rel[:-1]
    return ".".join(rel)


def prune_refs(modname):
    """Remove every `from .x.y import *`-style line naming this module."""
    tail = modname[len("manim.") :]
    dotted = re.escape(tail)
    pats = [
        re.compile(rf"^from \.{dotted} import .*\n", re.M),
        re.compile(rf"^from manim\.{dotted} import .*\n", re.M),
        re.compile(rf"^import manim\.{dotted}\n", re.M),
    ]
    touched = []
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
                touched.append(mod_of(p))
    return touched


def main():
    label = sys.argv[1] if len(sys.argv) > 1 else "cut"
    dry = "--dry" in sys.argv
    chain = []
    for _ in range(200):
        ok, victim, name = try_import()
        if ok:
            break
        if victim is None:
            print("!! cannot localise failure; stderr follows")
            subprocess.run([PY, "-c", "import manim"], cwd=FORK)
            return 1
        vmod = mod_of(victim)
        if chain and chain[-1][0] == vmod:
            # removing it did not clear the error -> this one needs a hand-written
            # stub, not deletion. Stop rather than spin.
            print(f"\n!! {vmod} did not resolve by deletion — needs manual surgery")
            subprocess.run([PY, "-c", "import manim"], cwd=FORK)
            return 2
        chain.append((vmod, name))
        print(f"  {vmod:<48} needs missing {name}")
        if dry:
            return 0
        subprocess.run(["git", "rm", "-rqf", os.path.relpath(victim, FORK)], cwd=FORK)
        prune_refs(vmod)
    else:
        print("!! did not converge in 200 steps")
        return 1

    print(f"\n[{label}] cascade: {len(chain)} further modules removed")
    with open(f"{FORK}/work/cascade_{label}.txt", "w") as fh:
        for v, n in chain:
            fh.write(f"{v}\t{n}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
