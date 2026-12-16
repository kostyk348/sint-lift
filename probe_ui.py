"""Inspect charmap dialog control state right after the lifted run."""
import ctypes, sys
from ctypes import wintypes

sys.path.insert(0, ".")
from sintlift.framework import Pipeline

u = ctypes.WinDLL("user32", use_last_error=True)
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
u.EnumChildWindows.argtypes = [wintypes.HWND, ctypes.c_void_p, wintypes.LPARAM]
u.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
u.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
u.GetDlgCtrlID.argtypes = [wintypes.HWND]
u.GetDlgCtrlID.restype = ctypes.c_int
u.SendMessageW.restype = ctypes.c_longlong
u.SendMessageW.argtypes = [wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, ctypes.c_void_p]
PROC = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HWND, wintypes.LPARAM)

p = Pipeline("C:/Windows/System32/charmap.exe", backend="real", steps=900000)
p.lift()
r = p.run(func="sub_14001EC70", pump=3)
w = p.host.win32
print("steps=%s calls=%s res=%s" % (r["steps"], r["calls"], r["result"]))
print("api: sendmessagew=%d sdim=%d" % (w.api_counts.get("sendmessagew", 0),
                                        w.api_counts.get("senddlgitemmessagew", 0)))
print("sm_hist:", sorted(((hex(k), v) for k, v in getattr(w, "sm_hist", {}).items()),
                         key=lambda kv: -kv[1])[:15])

dlg = u.FindWindowW("#32770", "Character Map")
print("dialog:", hex(dlg or 0))
kids = []
proc = PROC(lambda h, l: (kids.append(h), 1)[1])
u.EnumChildWindows(ctypes.c_void_p(dlg), proc, 0)
for h in kids:
    cb = ctypes.create_unicode_buffer(128)
    u.GetClassNameW(ctypes.c_void_p(h), cb, 128)
    tb = ctypes.create_unicode_buffer(512)
    u.GetWindowTextW(ctypes.c_void_p(h), tb, 512)
    cid = u.GetDlgCtrlID(ctypes.c_void_p(h))
    line = "id=%#-5x %-14s %r" % (cid, cb.value, tb.value[:40])
    if cb.value == "ComboBox":
        n = int(u.SendMessageW(ctypes.c_void_p(h), 0x146, 0, None))     # CB_GETCOUNT
        cur = int(u.SendMessageW(ctypes.c_void_p(h), 0x147, 0, None))   # CB_GETCURSEL
        items = []
        for i in range(min(n, 5) if n > 0 else 0):
            buf = ctypes.create_unicode_buffer(128)
            u.SendMessageW(ctypes.c_void_p(h), 0x148, i, ctypes.cast(buf, ctypes.c_void_p))
            items.append(buf.value)
        line += "  count=%s cur=%s items=%r" % (n, cur, items)
    print(" ", line)
