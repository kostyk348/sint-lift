"""Click the Select button while charmap is pumping; log what the guest sees."""
import ctypes, sys, threading, time
from ctypes import wintypes

sys.path.insert(0, ".")
from sintlift.framework import Pipeline

u = ctypes.WinDLL("user32", use_last_error=True)
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
u.PostMessageW.argtypes = [wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM]

PROC = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HWND, wintypes.LPARAM)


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
    time.sleep(1.0)
    # BM_CLICK to the Select button (posted: it comes back through the pump)
    kids = children(dlg)
    btn = kids[2] if len(kids) > 2 else 0
    print("[click] dialog=%#x kids=%d posting BM_CLICK to %s" % (dlg, len(kids), btn), flush=True)
    u.PostMessageW(ctypes.c_void_p(btn), 0x00F5, 0, 0)
    time.sleep(0.2)
    u.PostMessageW(ctypes.c_void_p(dlg), 0x0111, 0x00000067, 0)   # WM_COMMAND BN_CLICKED id=0x67


t = threading.Thread(target=clicker, daemon=True)
t.start()

p = Pipeline("C:/Windows/System32/charmap.exe", backend="real", steps=900000)
p.lift()
r = p.run(func="sub_14001EC70", pump=8)
w = p.host.win32
print("steps=%s calls=%s res=%s" % (r["steps"], r["calls"], r["result"]))
lg = getattr(w, "dlg_log", [])
cmds = [rec for rec in lg if rec[1] == 0x111]
print("dialog WM_COMMAND total:", len(cmds))
print("dlg_log tail:", [(str(r[0])[:14], hex(r[1]) if isinstance(r[1], int) else r[1], r[2], r[3]) for r in getattr(w, "dlg_log", [])[-6:]])
print("disp_hist:", sorted(((hex(k[1]), v) for k, v in getattr(w, "disp_hist", {}).items()), key=lambda x: -x[1])[:10])
print("notes tail:", list(getattr(w, "log", []))[-8:])
print("loop apis:", {k: w.api_counts.get(k, 0) for k in ("getmessagew", "peekmessagew", "isdialogmessagew", "translatemessage", "dispatchmessagew", "postquitmessage")})
print("pump_seconds:", getattr(w, "pump_seconds", None), "getmessagew:", w.api_counts.get("getmessagew"))
print("gm_hist:", sorted(((hex(k[0]), hex(k[1]), v) for k, v in getattr(w, "gm_hist", {}).items()), key=lambda x: -x[2])[:12])
print("disp_hist:", sorted(((hex(k[0]), hex(k[1]), v) for k, v in getattr(w, "disp_hist", {}).items()), key=lambda x: -x[2])[:12])
for rec in cmds[-10:]:
    nm, msg, wp, res = rec
    print("   wp=%#x -> %s" % (wp, hex(res) if isinstance(res, int) else res))
