import ctypes, sys, time
from ctypes import wintypes

u = ctypes.WinDLL("user32", use_last_error=True)
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
u.SendMessageW.restype = ctypes.c_longlong
u.SendMessageW.argtypes = [wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM]
u.PostMessageW.argtypes = [wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM]
u.GetDlgCtrlID.argtypes = [wintypes.HWND]
u.GetDlgCtrlID.restype = ctypes.c_int
u.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
u.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]


def text_of(h):
    b = ctypes.create_unicode_buffer(512)
    u.GetWindowTextW(h, b, 512)
    return b.value


def cls_of(h):
    b = ctypes.create_unicode_buffer(128)
    u.GetClassNameW(h, b, 128)
    return b.value


dlg = 0
for _ in range(240):
    dlg = u.FindWindowW("#32770", "Character Map")
    if dlg:
        break
    time.sleep(0.5)
print("dialog:", hex(dlg or 0), flush=True)
if not dlg:
    sys.exit(1)

kids = []
PROC = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HWND, wintypes.LPARAM)


def _cb(h, l):
    kids.append(h)
    return 1


proc = PROC(_cb)
u.EnumChildWindows(ctypes.c_void_p(dlg), proc, 0)
by_id = {}
for h in kids:
    cid = u.GetDlgCtrlID(ctypes.c_void_p(h))
    by_id[cid] = (h, cls_of(h), text_of(h))
    print(" child id=%#x %-14s %r" % (cid, cls_of(h), text_of(h)), flush=True)


def snapshot():
    return {cid: text_of(h) for cid, (h, c, t) in by_id.items() if c in ("Edit", "ComboBox")}


before = snapshot()
print("before:", before, flush=True)

# click the Select button like a user would
target = None
for cid, (h, c, t) in by_id.items():
    if c == "Button" and "lect" in t:
        target = (cid, h, t)
        break
print("select button:", target, flush=True)
if target:
    cid, bh, bt = target
    # a real click goes through the dialog: BM_CLICK on the button makes it
    # notify its parent with WM_COMMAND BN_CLICKED
    u.PostMessageW(ctypes.c_void_p(bh), 0x00F5, 0, 0)   # BM_CLICK
    time.sleep(1.0)
    after = snapshot()
    print("after :", after, flush=True)
    print("CHANGED:", before != after, flush=True)
