import ctypes
from ctypes import wintypes

u = ctypes.WinDLL("user32", use_last_error=True)
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
h = u.FindWindowW("#32770", "Character Map")
print("hwnd=%#x" % (h or 0))
if h:
    u.ShowWindow(ctypes.c_void_p(h), 5)
    u.BringWindowToTop(ctypes.c_void_p(h))
    u.SetForegroundWindow(ctypes.c_void_p(h))
    rc = wintypes.RECT()
    u.GetWindowRect(ctypes.c_void_p(h), ctypes.byref(rc))
    print("rect=%d %d %d %d" % (rc.left, rc.top, rc.right, rc.bottom))
