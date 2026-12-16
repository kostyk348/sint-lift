import sys
sys.path.insert(0, ".")
from sintlift.framework import Pipeline
p = Pipeline("C:/Windows/System32/charmap.exe", backend="real", steps=800000)
p.lift()
r = p.run(func="sub_14001EC70", pump=3)
w = p.host.win32
print("steps=%s res=%s" % (r["steps"], r["result"]))
c = w.api_counts
for k in ("enumfontfamiliesexw", "sendmessagew", "createsolidbrush", "textoutw", "createfontw",
          "createfontindirectw", "getglyphindicesw", "getstockobject", "loadstringw",
          "findfirstfilew", "getlocaleinfow", "drawtextw", "selectobject", "movetoex", "lineto",
          "patblt", "gettextmetricsw", "getobjectw", "translatecharsetinfo", "regqueryvalueexw",
          "regopenkeyexw", "enumsystemcodepagesw", "getsystemdirectoryw"):
    print("   %-24s %s" % (k, c.get(k, 0)))
print("total distinct:", len(c))

print("text-ish APIs:", {k:v for k,v in c.items() if "text" in k or "out" in k or "bit" in k})
sh = getattr(w, "sm_hist", {})
print("SendMessageW msgs:", sorted(((hex(k),v) for k,v in sh.items()), key=lambda x:-x[1])[:15])
; print("enum_info:", getattr(w, "enum_info", None))
print("dlg_log:", len(getattr(w, "dlg_log", [])))
