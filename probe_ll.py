import sys
sys.path.insert(0, ".")
from sintlift.framework import Pipeline
import sintlift.vm as vmmod

p = Pipeline("C:/Windows/System32/charmap.exe", backend="real", steps=400000)
p.lift()

orig = vmmod.VM.call


def call(self, name, args, site=None):
    r = orig(self, name, args) if site is None else orig(self, name, args, site)
    low = name.lower()
    if "loadlibrary" in low or "createdialog" in low:
        print("%-40s ret=%#x" % (name.split("!")[-1][:38], r & 0xFFFFFFFFFFFFFFFF))
    return r


vmmod.VM.call = call
res = p.run(func="sub_14001EC70")
print("steps", res["steps"], "calls", res["calls"], "result", hex(res["result"]))
