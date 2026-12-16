import sys, collections
sys.path.insert(0, ".")
from sintlift.framework import Pipeline
p = Pipeline("C:/Windows/System32/charmap.exe", backend="real", steps=400000)
p.lift()
r = p.run(func="sub_14001EC70", pump=2)
print("steps=%s calls=%s stopped=%r" % (r["steps"], r["calls"], r.get("stopped")))
calls = p.vm.calls
tail = calls[-400:]
cnt = collections.Counter(c[1].split("!")[-1] for c in tail)
print("hot:", cnt.most_common(8))
print("last:", [c[1].split("!")[-1] for c in calls[-14:]])
