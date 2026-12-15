import sys
sys.path.insert(0, ".")
from sintlift.framework import Pipeline
import sintlift.vm as vmmod

p = Pipeline("C:/Windows/System32/charmap.exe", backend="real", steps=400000)
p.lift()

orig = vmmod.VM.call
INTEREST = ("regcreatekeyex", "initcommoncontrols", "cocreateinstance", "loadlibrary", "createdialog")


def call(self, name, args, site=None):
    r = orig(self, name, args) if site is None else orig(self, name, args, site)
    low = name.lower()
    if any(k in low for k in INTEREST):
        print("%-34s ret=%#x  (signed %d)" % (name.split("!")[-1][:32],
                                              r & 0xFFFFFFFFFFFFFFFF,
                                              (r & 0xFFFFFFFF) - (1 << 32)
                                              if (r & 0x80000000) else r & 0xFFFFFFFF))
    return r


vmmod.VM.call = call
res = p.run(func="sub_14001EC70")
print("steps", res["steps"], "calls", res["calls"], "result", hex(res["result"]))
vm = p.vm
for g in (5369021584, 5369021608, 5369021680):
    off = vm._off(g)
    val = int.from_bytes(bytes(vm.mem[off:off+8]), "little")
    print("global %#x = %#x" % (g, val))
wm = [t for t in getattr(p.vm, "trace_blocks", []) or [] if t[0] == "sub_14001EC70"]
print("WinMain blocks:", [t[1] for t in wm])
