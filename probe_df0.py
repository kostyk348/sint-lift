import sys
sys.path.insert(0, ".")
from sintlift.framework import Pipeline
import sintlift.vm as vmmod

p = Pipeline("C:/Windows/System32/charmap.exe", backend="real", steps=400000)
p.lift()
orig = vmmod.VM.call
hits = [0]


def call(self, name, args, site=None):
    if name in ("sub_140011DF0", "sub_14001271C") and hits[0] < 6:
        hits[0] += 1
        print("%s(rcx=%#x rdx=%#x r8=%#x r9=%#x)" % (name, args[0], args[1], args[2], args[3]))
    return orig(self, name, args) if site is None else orig(self, name, args, site)


vmmod.VM.call = call
r = p.run(func="sub_14001EC70")
print("stopped:", r["stopped"][:70])
print("last calls:", [c[1].split("!")[-1] for c in p.vm.calls[-14:]])
