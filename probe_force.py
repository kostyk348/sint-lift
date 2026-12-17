"""Select a font in the Font combo during the pump; watch the grid populate."""
import ctypes, sys, threading, time
from ctypes import wintypes

sys.path.insert(0, ".")
from sintlift.framework import Pipeline

u = ctypes.WinDLL("user32", use_last_error=True)
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
u.GetDlgItem.restype = wintypes.HWND
u.GetDlgItem.argtypes = [wintypes.HWND, ctypes.c_int]
u.SendMessageW.restype = ctypes.c_longlong
u.SendMessageW.argtypes = [wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM]
u.PostMessageW.argtypes = [wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM]
u.InvalidateRect.argtypes = [wintypes.HWND, ctypes.c_void_p, wintypes.BOOL]

done = [False]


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
    n = u.SendMessageW(ctypes.c_void_p(combo), 0x146, 0, 0)     # CB_GETCOUNT
    print("[sel] dialog=%#x combo=%#x items=%d" % (dlg, combo or 0, n), flush=True)
    if combo and n > 0:
        r = u.SendMessageW(ctypes.c_void_p(combo), 0x14E, 0, 0)  # CB_SETCURSEL 0
        print("[sel] CB_SETCURSEL -> %s" % r, flush=True)
        # notify the dialog like a user pick would
        u.PostMessageW(ctypes.c_void_p(dlg), 0x0111, 0x00010069, combo)
        print("[sel] posted WM_COMMAND CBN_SELCHANGE id=0x69", flush=True)
        time.sleep(0.5)
        try:
            vm = getattr(p, "vm", None)
            if vm is None:
                vm = getattr(p.host, "vm", None)
            vm.put(5369019532, 1, 4)
            print("[force] set state[76]=1 via", type(vm).__name__, flush=True)
            grid = u.GetDlgItem(ctypes.c_void_p(dlg), 0x6c)
            u.InvalidateRect(ctypes.c_void_p(grid), None, 1)
            print("[force] invalidated grid", hex(grid or 0), flush=True)
        except Exception as exc:
            print("[force] failed:", exc, flush=True)
        time.sleep(1.0)
        done[0] = True


t = threading.Thread(target=selector, daemon=True)
t.start()

from collections import Counter as _C
import sintlift.vm as _vmm
_cnt = _C()
_orig = _vmm.VM.call
def _call(self, name, args, *a, **k):
    _cnt[str(name).split("!")[-1]] += 1
    return _orig(self, name, args, *a, **k)
_vmm.VM.call = _call

p = Pipeline("C:/Windows/System32/charmap.exe", backend="real", steps=900000)
p.lift()
r = p.run(func="sub_14001EC70", pump=6)
w = p.host.win32
print("selected:", done[0], "steps=%s calls=%s res=%s" % (r["steps"], r["calls"], r["result"]))
c = w.api_counts
print("draw:", {k: c.get(k, 0) for k in ("textoutw", "drawtextw", "exttextoutw", "getglyphindicesw", "sub_14001890C",
                                          "movetoex", "lineto", "patblt", "selectobject",
                                          "createfontindirectw", "getfontdata")})
cnt = _cnt
print("fn calls:", {k: cnt.get(k, 0) for k in ("sub_14001890C", "sub_140018598", "sub_140016490", "sub_14001A490", "sub_14000EEF0", "sub_14000FC40", "sub_14001FBB8", "sub_14001BCB0", "sub_140013D30", "sub_14001DA20", "sub_140016A2C", "sub_140017078", "sub_140015550", "sub_14000FF94", "sub_140016CB4", "sub_140015B80", "sub_14000DA8C", "sub_140016280", "sub_140016AB4", "WndProc")})
print("wndproc hist:", sorted(((hex(k[0]), hex(k[1]), v) for k, v in getattr(w, "wp_hist", {}).items()), key=lambda x: -x[2])[:20])
print("beginpaint:", w.api_counts.get("beginpaint"), "getdc:", w.api_counts.get("getdc"))
print("all APIs:", sorted((k, v) for k, v in c.items() if any(x in k for x in ("bit", "dib", "out", "poly", "script", "font", "glyph", "draw", "exttext", "rect", "region", "clip"))))
cmds = [rec for rec in getattr(w, "dlg_log", []) if rec[1] == 0x111]
print("WM_COMMAND:", [(hex(rec[2]), rec[3]) for rec in cmds][-12:])
