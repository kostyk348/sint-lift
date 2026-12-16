import sys
sys.path.insert(0, ".")
from sintlift.framework import Pipeline
p = Pipeline("C:/Windows/System32/charmap.exe", backend="real", steps=900000)
p.lift()
r = p.run(func="sub_14001EC70", pump=3)
w = p.host.win32
print("steps=%s calls=%s res=%s" % (r["steps"], r["calls"], r["result"]))
c = w.api_counts
for k, v in sorted(c.items(), key=lambda kv: -kv[1])[:70]:
    print("  %-28s %d" % (k, v))
print("distinct:", len(c))
