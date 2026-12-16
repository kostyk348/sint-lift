import ctypes, struct, sys
from ctypes import wintypes

u = ctypes.WinDLL("user32", use_last_error=True)
g = ctypes.WinDLL("gdi32", use_last_error=True)

u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
h = u.FindWindowW("#32770", "Character Map")
if not h:
    print("window not found")
    sys.exit(1)

rc = wintypes.RECT()
u.GetWindowRect(ctypes.c_void_p(h), ctypes.byref(rc))
w, ht = rc.right - rc.left, rc.bottom - rc.top
print("hwnd=%#x rect=%d,%d %dx%d" % (h, rc.left, rc.top, w, ht))


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", ctypes.c_long),
                ("biHeight", ctypes.c_long), ("biPlanes", wintypes.WORD),
                ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", ctypes.c_long),
                ("biYPelsPerMeter", ctypes.c_long), ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD)]


def clip(hdc_dst, use_printwindow):
    hdc = g.CreateCompatibleDC(ctypes.c_void_p(hdc_dst))
    bmp = g.CreateCompatibleBitmap(ctypes.c_void_p(hdc_dst), w, ht)
    g.SelectObject(ctypes.c_void_p(hdc), ctypes.c_void_p(bmp))
    if use_printwindow:
        u.PrintWindow(ctypes.c_void_p(h), ctypes.c_void_p(hdc), 0)
    else:
        u.PrintWindow(ctypes.c_void_p(h), ctypes.c_void_p(hdc), 2)
    bi = BITMAPINFOHEADER()
    bi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bi.biWidth = w
    bi.biHeight = -ht
    bi.biPlanes = 1
    bi.biBitCount = 32
    bi.biCompression = 0
    buf = ctypes.create_string_buffer(w * ht * 4)
    g.GetDIBits(ctypes.c_void_p(hdc), ctypes.c_void_p(bmp), 0, ht,
                ctypes.cast(buf, ctypes.c_void_p), ctypes.byref(bi), 0)
    g.DeleteObject(ctypes.c_void_p(bmp))
    g.DeleteDC(ctypes.c_void_p(hdc))
    return buf.raw


def save_bmp(path, pixels, w, ht):
    hdr = b"BM" + struct.pack("<IHHI", 14 + 40 + len(pixels), 0, 0, 54)
    hdr += struct.pack("<IiiHHIIiiII", 40, w, -ht, 1, 32, 0, len(pixels), 0, 0, 0, 0)
    with open(path, "wb") as f:
        f.write(hdr + pixels)


for flag, name in ((0, "charmap_pw0.bmp"), (2, "charmap_pw2.bmp")):
    px = clip(0, flag)
    save_bmp(name, px, w, ht)
    nz = sum(1 for i in range(0, len(px), 4 * 97) if px[i:i + 3] != b"\x00\x00\x00")
    print("saved", name, "sampled nonzero:", nz)
