import sys, traceback
sys.path.insert(0, ".")
from sintlift.framework import Pipeline
try:
    p = Pipeline("C:/Windows/System32/charmap.exe", backend="real", steps=400000)
    p.lift()
    r = p.run(func="sub_14001EC70", pump=2)
    print("steps=%s calls=%s res=%s" % (r["steps"], r["calls"], hex(r["result"])), flush=True)
    for m in r.get("missing_apis", []):
        print("  ", m, flush=True)
except Exception:
    traceback.print_exc()
