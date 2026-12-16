import sys
sys.path.insert(0, ".")
from sintlift.framework import Pipeline
p = Pipeline("C:/Windows/System32/charmap.exe", backend="real", steps=800000)
p.lift()
r = p.run(func="sub_14001EC70", pump=3)
print("steps=%s calls=%s res=%s" % (r["steps"], r["calls"], r["result"]))
for m in r["missing_apis"]:
    print("  ", m)
