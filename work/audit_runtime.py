"""Phase 1, runtime half.

Two coverage passes over the fork's own source tree:

  pass 1  `import manim`                      -> import-time cost only
  pass 2  import + actually render a scene    -> import time + render time

Difference tells you which modules do work while frames are being produced;
union tells you which modules are touched at all. The complement of the union
is what the fork ships and these pieces never reach.

Why coverage rather than sys.modules: manim/__init__.py star-imports the whole
package, so *every* module ends up in sys.modules regardless of use. Executed
lines are the only honest signal.
"""

import json
import os
import sys

import coverage

MANIM_ROOT = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)  # ~/manimfork
PKG = os.path.join(MANIM_ROOT, "manim")


def modname(path):
    rel = os.path.relpath(path, MANIM_ROOT)
    if not rel.endswith(".py"):
        return None
    rel = rel[:-3]
    parts = rel.split(os.sep)
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def executed(cov):
    """{module: n_executed_lines} for every manim file coverage knows about."""
    data = cov.get_data()
    out = {}
    for f in data.measured_files():
        if not f.startswith(PKG):
            continue
        m = modname(f)
        if m:
            out[m] = len(data.lines(f) or [])
    return out


def all_modules():
    out = set()
    for root, _dirs, files in os.walk(PKG):
        for fn in files:
            if fn.endswith(".py"):
                m = modname(os.path.join(root, fn))
                if m:
                    out.add(m)
    return out


def pass_import():
    cov = coverage.Coverage(source=["manim"], data_file=None)
    cov.start()
    import manim  # noqa: F401

    cov.stop()
    return executed(cov)


def pass_render(scene_name):
    # manim is already imported by pass_import; coverage only records lines that
    # execute while it is running, which is exactly what we want here.
    from manim import tempconfig

    import pieces

    pieces.DURATION = 2.0

    cov = coverage.Coverage(source=["manim"], data_file=None)
    cov.start()
    with tempconfig(
        {
            "quality": "low_quality",
            "frame_rate": 30,
            "disable_caching": True,
            "write_to_movie": True,
            "verbosity": "ERROR",
            "media_dir": "./media_audit",
        }
    ):
        scene = getattr(pieces, scene_name)()
        scene.render()
    cov.stop()
    return executed(cov)


def main():
    imp = pass_import()
    ren = {}
    for s in ("Toll", "CrankTower", "Wander"):
        for k, v in pass_render(s).items():
            ren[k] = max(ren.get(k, 0), v)

    every = all_modules()
    reached = {m for m, n in {**imp, **ren}.items() if n > 0}
    render_hot = {m for m, n in ren.items() if n > 0}
    import_only = reached - render_hot
    never = every - reached

    report = {
        "total_modules_shipped": len(every),
        "reached_any": sorted(reached),
        "reached_during_render": sorted(render_hot),
        "import_time_only": sorted(import_only),
        "never_touched": sorted(never),
    }
    json.dump(report, open("audit_runtime.json", "w"), indent=1)

    print(f"manim ships            : {len(every)} modules")
    print(f"reached at all         : {len(reached)}")
    print(f"  of those, run frames : {len(render_hot)}")
    print(f"  import-time only     : {len(import_only)}")
    print(f"never touched          : {len(never)}")
    print()
    print("### executes during rendering (%d)" % len(render_hot))
    for m in sorted(render_hot):
        print("   ", m)


if __name__ == "__main__":
    sys.exit(main())
