"""Capture the VM call trace right after CBN_SELCHANGE is posted."""
import ctypes, sys, threading, time
from ctypes import wintypes
from collections import Counter

sys.path.insert(0, ".")
import sintlift.vm as vmm
from sintlift.framework import Pipeline

u = ctypes.WinDLL("user32", use_last_error=True)
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
u.GetDlgItem.restype = wintypes.HWND
u.GetDlgItem.argtypes = [wintypes.HWND, ctypes.c_int]
u.SendMessageW.restype = ctypes.c_longlong
u.SendMessageW.argtypes = [wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM]
u.PostMessageW.argtypes = [wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM]

state = {"rec": None, "out": []}
orig = vmm.VM.call


def call(self, name, args, *a, **k):
    if state["rec"] is not None:
        state["rec"].append(str(name).split("!")[-1])
    res = orig(self, name, args, *a, **k)
    base = str(name).split("!")[-1]
    if base in ("sub_14000B85C", "_o_calloc", "_o_malloc", "_o_realloc"):
        state.setdefault("ret", []).append((base, [hex(int(x)) for x in args[:3]], hex(int(res or 0))))
    return res


vmm.VM.call = call


def selector():
    dlg = 0
    for _ in range(400):
        dlg = u.FindWindowW("#32770", "Character Map")
        if dlg:
            break
        time.sleep(0.2)
    if not dlg:
        print("[sel] no dialog", flush=True)
        return
    time.sleep(0.8)
    combo = u.GetDlgItem(ctypes.c_void_p(dlg), 0x69)
    n = u.SendMessageW(ctypes.c_void_p(combo), 0x146, 0, 0)
    print("[sel] combo items=%d" % n, flush=True)
    u.SendMessageW(ctypes.c_void_p(combo), 0x14E, 0, 0)          # CB_SETCURSEL 0
    state["rec"] = []
    u.PostMessageW(ctypes.c_void_p(dlg), 0x0111, 0x00010069, combo)
    time.sleep(1.5)
    state["out"] = state["rec"]
    state["rec"] = None
    cs = u.GetDlgItem(ctypes.c_void_p(dlg), 130)
    n2 = u.SendMessageW(ctypes.c_void_p(cs), 0x146, 0, 0) if cs else -1
    cur2 = u.SendMessageW(ctypes.c_void_p(cs), 0x147, 0, 0) if cs else -1
    print("[sel] charset combo 0x82 items=%s cur=%s" % (n2, cur2), flush=True)
    cnt = Counter(state["out"])
    print("[trace] calls=%d distinct=%d" % (len(state["out"]), len(cnt)), flush=True)
    for k, v in cnt.most_common(40):
        print("   %-30s %d" % (k, v), flush=True)
    names = ["sub_140017078", "sub_14000B85C", "sub_1400114C0", "sub_14000B664",
             "enumfontfamiliesexw", "sub_14001890C", "sub_140016490", "sub_140016280",
             "sub_140016AB4", "sub_14001982C", "sub_14001AC44", "sub_14001AE50",
             "sub_14001DE64", "sub_140017204", "sub_1400139C0", "sub_140019610",
             "sub_14001B8EC", "sub_14001DA20", "sub_14001A490"]
    print("[trace] ret:", state.get("ret"), flush=True)
    print("[trace] key:", {k: cnt.get(k, 0) for k in names}, flush=True)
    tail = state["out"][-40:]
    print("[trace] tail:", " -> ".join(t[:26] for t in tail), flush=True)


t = threading.Thread(target=selector, daemon=True)
t.start()
p = Pipeline("C:/Windows/System32/charmap.exe", backend="real", steps=900000)
p.lift()
r = p.run(func="sub_14001EC70", pump=5)
print("steps=%s res=%s" % (r["steps"], r["result"]))
