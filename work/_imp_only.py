import json, os, coverage
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "manim")
def modname(p):
    rel = os.path.relpath(p, ROOT)[:-3].split(os.sep)
    if rel[-1] == "__init__": rel = rel[:-1]
    return ".".join(rel)
cov = coverage.Coverage(source=["manim"], data_file=None)
cov.start()
import manim
cov.stop()
d = cov.get_data()
out = sorted({modname(f) for f in d.measured_files() if f.startswith(PKG) and d.lines(f)})
json.dump(out, open("audit_importonly.json","w"), indent=1)
print("import-time executed modules:", len(out))
