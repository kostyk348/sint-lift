import sys
sys.path.insert(0, ".")
from sintlift.framework import Pipeline
import sintlift.vm as vmmod

p = Pipeline("C:/Windows/System32/charmap.exe", backend="real", steps=400000)
p.lift()
G = 5369021696
orig = vmmod.VM.call


def call(self, name, args, site=None):
    r = orig(self, name, args) if site is None else orig(self, name, args, site)
    if name in ("sub_14001271C", "sub_140012C98"):
        off = self._off(G)
        v = int.from_bytes(bytes(self.mem[off:off + 8]), "little")
        print("%-16s -> global=%#x ret=%#x" % (name, v, r & 0xFFFFFFFFFFFFFFFF))
    return r


vmmod.VM.call = call
r = p.run(func="sub_14001EC70")
print("stopped:", r["stopped"][:90])
