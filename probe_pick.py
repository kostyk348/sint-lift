"""Press the real Select button (by control id) and inspect the dialog state."""
import ctypes, sys, threading, time
from ctypes import wintypes

sys.path.insert(0, ".")
from sintlift.framework import Pipeline

u = ctypes.WinDLL("user32", use_last_error=True)
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
u.GetDlgItem.restype = wintypes.HWND
u.GetDlgItem.argtypes = [wintypes.HWND, ctypes.c_int]
u.PostMessageW.argtypes = [wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM]
u.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
u.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
PROC = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HWND, wintypes.LPARAM)

dlg_holder = [0]


def children(dlg):
    out = []
    p = PROC(lambda h, l: (out.append(h), 1)[1])
    u.EnumChildWindows(ctypes.c_void_p(dlg), p, 0)
    return out


def clicker():
    dlg = 0
    for _ in range(300):
        dlg = u.FindWindowW("#32770", "Character Map")
        if dlg:
            break
        time.sleep(0.2)
    if not dlg:
        print("[click] no dialog", flush=True)
        return
    dlg_holder[0] = dlg
    time.sleep(0.8)
    btn = u.GetDlgItem(ctypes.c_void_p(dlg), 0x67)     # Select button
    print("[click] dialog=%#x select=%#x" % (dlg, btn or 0), flush=True)
    if btn:
        u.PostMessageW(ctypes.c_void_p(btn), 0x00F5, 0, 0)   # BM_CLICK
        time.sleep(0.8)


t = threading.Thread(target=clicker, daemon=True)
t.start()

p = Pipeline("C:/Windows/System32/charmap.exe", backend="real", steps=900000)
p.lift()
r = p.run(func="sub_14001EC70", pump=6)
w = p.host.win32
print("steps=%s calls=%s res=%s" % (r["steps"], r["calls"], r["result"]))
cmds = [rec for rec in getattr(w, "dlg_log", []) if rec[1] == 0x111]
print("WM_COMMAND:", [(hex(rec[2]), rec[3]) for rec in cmds])

dlg = dlg_holder[0]
if dlg:
    for h in children(dlg):
        cb = ctypes.create_unicode_buffer(128)
        u.GetClassNameW(ctypes.c_void_p(h), cb, 128)
        tb = ctypes.create_unicode_buffer(512)
        u.GetWindowTextW(ctypes.c_void_p(h), tb, 512)
        if tb.value:
            print("  %-14s %r" % (cb.value, tb.value))
