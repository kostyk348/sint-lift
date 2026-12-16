import sys
sys.path.insert(0, ".")
from sintlift.framework import Pipeline
p = Pipeline("C:/Windows/System32/charmap.exe", backend="real", steps=500000)
p.lift()
r = p.run(func="sub_14001EC70", pump=4)
ev = r.get("events") or r.get("backend_events") or []
print("keys:", sorted(r.keys()))
print("events:", len(ev))
for e in ev:
    if True:
        print("  ", e)
