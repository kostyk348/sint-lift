"""Trace sub_14000B85C (the function behind global 5369021592)."""
import sys
sys.path.insert(0, ".")
import sintlift.vm as vmm
from sintlift.framework import Pipeline

calls = []
orig = vmm.VM.call


def call(self, name, args, *a, **k):
    res = orig(self, name, args, *a, **k)
    if name == "sub_14000B85C":
        calls.append(([hex(x) for x in args[:4]], hex(res or 0)))
    return res


vmm.VM.call = call
p = Pipeline("C:/Windows/System32/charmap.exe", backend="real", steps=900000)
p.lift()
r = p.run(func="sub_14001EC70", pump=4)
print("steps=%s res=%s" % (r["steps"], r["result"]))
print("sub_14000B85C calls:", calls[:12], "total:", len(calls))
w = p.host.win32
print("api calloc:", w.api_counts.get("_o_calloc"), "callers api:",
      {k: w.api_counts.get(k, 0) for k in ("getlocaleinfow", "enumfontfamiliesexw")})
