import sys; sys.path.insert(0,'.')
from sintlift.framework import Pipeline
p = Pipeline("C:/Windows/System32/charmap.exe", backend="real", steps=400000)
p.lift()
r = p.run(func="sub_14001EC70")
print("steps=%d calls=%d result=%#x" % (r["steps"], r["calls"], r["result"]))
com = getattr(p.vm, "com_calls", []) or []
print("COM method calls:", len(com))
for name, this in com[:15]:
    print("   %-8s this=%#x" % (name, this))
