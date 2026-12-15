"""X11 backend: the same lifted Win32 code, running on a Linux window system.

The lifted application still calls `RegisterClassA` / `CreateWindowExA` /
`TextOutA`; this module answers those names with libX11 calls.  Nothing in the
IR or the VM changes — only the runtime backend is swapped, which is exactly
what "porting the app to Linux" means here.

On a machine without libX11 (Windows, CI) the library is loaded lazily and can
be replaced by an object with the same methods, so the translation logic stays
testable everywhere.
"""

import ctypes

from .win32 import Win32Portable, WM_CREATE, WM_PAINT, WM_QUIT, WM_DESTROY, WM_SIZE

KEY_PRESS = 2
EXPOSURE = 12
CLIENT_MESSAGE = 33
WM_X11_PAINT = WM_PAINT


class Win32X11(Win32Portable):
    def __init__(self, vm=None, out=None, x11=None, verbose=False):
        super().__init__(verbose=verbose)
        self.vm = vm
        self.x11 = x11
        self.display = None
        self.window = None
        self.gc = None
        self.texts = []
        self.events = []
        self._queue = []

    # ---- library -------------------------------------------------------
    def _lib(self):
        if self.x11 is not None:
            return self.x11
        lib = ctypes.CDLL("libX11.so.6")
        lib.XOpenDisplay.restype = ctypes.c_void_p
        lib.XOpenDisplay.argtypes = [ctypes.c_char_p]
        lib.XCreateSimpleWindow.restype = ctypes.c_ulong
        lib.XCreateSimpleWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong,
                                            ctypes.c_int, ctypes.c_int,
                                            ctypes.c_uint, ctypes.c_uint,
                                            ctypes.c_uint, ctypes.c_ulong,
                                            ctypes.c_ulong]
        lib.XDefaultRootWindow.restype = ctypes.c_ulong
        lib.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
        lib.XMapWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        lib.XCreateGC.restype = ctypes.c_void_p
        lib.XCreateGC.argtypes = [ctypes.c_void_p, ctypes.c_ulong,
                                  ctypes.c_ulong, ctypes.c_void_p]
        lib.XDrawString.argtypes = [ctypes.c_void_p, ctypes.c_ulong,
                                    ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                                    ctypes.c_char_p, ctypes.c_int]
        lib.XFlush.argtypes = [ctypes.c_void_p]
        lib.XNextEvent.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        self.x11 = lib
        return lib

    def _open(self):
        if self.display is not None:
            return
        lib = self._lib()
        self.display = lib.XOpenDisplay(None)
        if not self.display:
            raise RuntimeError("cannot open X display (set DISPLAY)")

    def _wstr(self, vm, addr):
        if not addr:
            return None
        out = bytearray()
        for i in range(0, 8192, 2):
            ch = bytes(vm.mem[vm._off(addr + i):vm._off(addr + i) + 2])
            if len(ch) < 2 or ch == b"\x00\x00":
                break
            out += ch
        return out.decode("utf-16-le", "replace")

    def _astr(self, vm, addr):
        if not addr:
            return None
        out = bytearray()
        for i in range(8192):
            c = vm.mem[vm._off(addr + i)]
            if c == 0:
                break
            out.append(c)
        return out.decode("latin-1")

    # ---- Win32 surface -------------------------------------------------
    def handle(self, fn, hi, vm, args):
        self.vm = vm
        if fn in ("registerclassa", "registerclassw", "registerclassexa",
                  "registerclassexw"):
            self._register_class(hi, vm, args)
            return 1
        if fn in ("createwindowexa", "createwindowexw"):
            self._open()
            lib = self._lib()
            root = lib.XDefaultRootWindow(self.display)
            x, y, w, h = args[4], args[5], args[6] or 520, args[7] or 240
            self.window = lib.XCreateSimpleWindow(self.display, root, x, y, w, h,
                                                  0, 0, 0xFFFFFF)
            self.gc = lib.XCreateGC(self.display, self.window, 0, None)
            self._queue = [WM_CREATE, WM_SIZE, WM_PAINT, WM_PAINT]
            return self.window
        if fn == "showwindow":
            lib = self._lib()
            lib.XMapWindow(self.display, self.window)
            lib.XFlush(self.display)
            return 1
        if fn == "updatewindow":
            self._queue.append(WM_PAINT)
            return 1
        if fn in ("getmessagea", "getmessagew"):
            if not self._queue:
                self._queue.append(WM_QUIT)
            msg = self._queue.pop(0)
            if msg == WM_QUIT:
                return 0
            self._fill_msg(hi, vm, args[0], msg if msg != WM_SIZE else WM_SIZE, 0, 0)
            return 1
        if fn == "shellaboutw":
            app = self._wstr(vm, args[1]) if len(args) > 1 else "Windows"
            other = self._wstr(vm, args[2]) if len(args) > 2 else ""
            self._open()
            lib = self._lib()
            root = lib.XDefaultRootWindow(self.display)
            self.window = lib.XCreateSimpleWindow(self.display, root, 100, 100, 480, 360,
                                                  0, 0, 0xFFFFFF)
            self.gc = lib.XCreateGC(self.display, self.window, 0, None)
            lib.XMapWindow(self.display, self.window)
            for i, line in enumerate((app or "Windows", other or "")):
                if not line:
                    continue
                data = line.encode("utf-8", "replace")
                lib.XDrawString(self.display, self.gc, 16, 32 + i * 28, data, len(data))
                self.texts.append((16, 32 + i * 28, line))
            lib.XFlush(self.display)
            return 1
        if fn in ("textouta", "textoutw"):
            s = self._wstr(vm, args[3]) if fn.endswith("w") else self._astr(vm, args[3])
            if s is None:
                return 0
            self.texts.append((int(args[1]), int(args[2]), s))
            lib = self._lib()
            data = s.encode("utf-8", "replace")
            lib.XDrawString(self.display, self.gc, int(args[1]), int(args[2]),
                            data, len(data))
            return 1
        if fn in ("beginpaint", "endpaint", "releasedc"):
            if fn == "endpaint":
                self._lib().XFlush(self.display)
            return 1
        if fn == "destroywindow":
            return 1
        return super().handle(fn, hi, vm, args)

    # ---- notes ---------------------------------------------------------
    def close(self):
        if self.display is not None and self.window:
            try:
                self._lib().XDestroyWindow(self.display, self.window)
                self._lib().XFlush(self.display)
            except Exception:
                pass
