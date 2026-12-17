"""Real Win32 backend: the lifted code drives actual windows.

Instead of faking HWNDs, this backend registers the application's window class
with the *real* USER32, installs a ctypes trampoline as its WNDPROC and calls
the lifted function from that trampoline.  Strings and structs are translated
between guest memory and host buffers, and GDI calls are forwarded to the live
GDI32.

What the user sees: a real window on the desktop, painted by lifted code.
"""

import ctypes
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

for _fn, _args, _rt in [
    ("GetClassNameW", [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int], ctypes.c_int),
    ("GetFontData", [ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint], ctypes.c_uint),
]:
    try:
        _f = getattr(user32 if _fn == "GetClassNameW" else gdi32, _fn)
        _f.argtypes = _args
        _f.restype = _rt
    except Exception:
        pass

# ---- signatures for the extended shims (handles are 64-bit: never default to c_int)
for _fn, _args in {
    "MoveToEx": [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_void_p],
    "LineTo": [wintypes.HDC, ctypes.c_int, ctypes.c_int],
    "PatBlt": [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.DWORD],
    "TranslateCharsetInfo": [ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD],
    "GetObjectW": [wintypes.HGDIOBJ, ctypes.c_int, ctypes.c_void_p],
    "EnumFontFamiliesExW": [wintypes.HDC, ctypes.c_void_p, ctypes.c_void_p, wintypes.LPARAM, wintypes.DWORD],
    "CreateFontW": [ctypes.c_int] * 13 + [wintypes.LPCWSTR],
    "CreateFontIndirectW": [ctypes.c_void_p],
    "CreatePen": [ctypes.c_int, ctypes.c_int, wintypes.DWORD],
    "CreateSolidBrush": [wintypes.DWORD],
    "CreateHatchBrush": [ctypes.c_int, wintypes.DWORD],
    "DeleteObject": [ctypes.c_void_p],
    "SelectObject": [ctypes.c_void_p, ctypes.c_void_p],
    "CreateCompatibleDC": [ctypes.c_void_p],
    "CreateCompatibleBitmap": [ctypes.c_void_p, ctypes.c_int, ctypes.c_int],
    "DeleteDC": [ctypes.c_void_p],
    "SetTextColor": [ctypes.c_void_p, wintypes.DWORD],
    "SetBkColor": [ctypes.c_void_p, wintypes.DWORD],
    "SetBkMode": [ctypes.c_void_p, ctypes.c_int],
    "GetDeviceCaps": [ctypes.c_void_p, ctypes.c_int],
    "GetTextMetricsW": [ctypes.c_void_p, ctypes.c_void_p],
    "GetTextExtentPoint32W": [ctypes.c_void_p, wintypes.LPCWSTR, ctypes.c_int, ctypes.c_void_p],
    "GetGlyphIndicesW": [ctypes.c_void_p, wintypes.LPCWSTR, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD],
}.items():
    try:
        _f = getattr(gdi32, _fn)
        _f.argtypes = _args
        _f.restype = ctypes.c_longlong if _fn in ("CreateFontW", "CreateFontIndirectW",
                                                  "CreatePen", "CreateSolidBrush",
                                                  "CreateHatchBrush", "SelectObject",
                                                  "CreateCompatibleDC", "CreateCompatibleBitmap",
                                                  "GetObjectW") else ctypes.c_int
    except Exception:
        pass

for _fn, _args, _rt in [
    ("GetSysColor", [ctypes.c_int], ctypes.c_ulong),
    ("GetWindowDC", [wintypes.HWND], ctypes.c_void_p),
    ("GetWindowRect", [wintypes.HWND, ctypes.c_void_p], wintypes.BOOL),
    ("GetWindowTextLengthW", [wintypes.HWND], ctypes.c_int),
    ("MoveWindow", [wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.BOOL], wintypes.BOOL),
    ("SetWindowPos", [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint], wintypes.BOOL),
    ("EnableWindow", [wintypes.HWND, wintypes.BOOL], wintypes.BOOL),
    ("IsWindowEnabled", [wintypes.HWND], wintypes.BOOL),
    ("ClientToScreen", [wintypes.HWND, ctypes.c_void_p], wintypes.BOOL),
    ("ScreenToClient", [wintypes.HWND, ctypes.c_void_p], wintypes.BOOL),
    ("LoadIconW", [wintypes.HINSTANCE, ctypes.c_void_p], ctypes.c_void_p),
    ("MapDialogRect", [wintypes.HWND, ctypes.c_void_p], wintypes.BOOL),
    ("GetAncestor", [wintypes.HWND, ctypes.c_uint], wintypes.HWND),
    ("GetDpiForWindow", [wintypes.HWND], ctypes.c_uint),
    ("GetWindowInfo", [wintypes.HWND, ctypes.c_void_p], wintypes.BOOL),
    ("EnumChildWindows", [wintypes.HWND, ctypes.c_void_p, wintypes.LPARAM], wintypes.BOOL),
    ("SendMessageW", [wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, ctypes.c_void_p], ctypes.c_longlong),
    ("EnumSystemCodePagesW", [ctypes.c_void_p, wintypes.DWORD], wintypes.BOOL),
    ("FillRect", [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p], ctypes.c_int),
    ("DrawTextW", [ctypes.c_void_p, wintypes.LPCWSTR, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint], ctypes.c_int),
]:
    try:
        _f = getattr(user32, _fn)
        _f.argtypes = _args
        _f.restype = _rt
    except Exception:
        pass

for _fn, _args, _rt in [
    ("MulDiv", [ctypes.c_int, ctypes.c_int, ctypes.c_int], ctypes.c_int),
    ("GetACP", [], ctypes.c_uint),
    ("ExpandEnvironmentStringsW", [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD], wintypes.DWORD),
    ("GetSystemDirectoryW", [wintypes.LPWSTR, wintypes.UINT], wintypes.UINT),
    ("GetWindowsDirectoryW", [wintypes.LPWSTR, wintypes.UINT], wintypes.UINT),
    ("GetLastError", [], wintypes.DWORD),
    ("SetLastError", [wintypes.DWORD], None),
]:
    try:
        _f = getattr(kernel32, _fn)
        _f.argtypes = _args
        _f.restype = _rt
    except Exception:
        pass

LRESULT = ctypes.c_longlong
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT,
                             wintypes.WPARAM, wintypes.LPARAM)

user32.DefWindowProcW.restype = LRESULT
user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT,
                                  wintypes.WPARAM, wintypes.LPARAM]
user32.DefWindowProcA.restype = LRESULT
user32.DefWindowProcA.argtypes = [wintypes.HWND, wintypes.UINT,
                                  wintypes.WPARAM, wintypes.LPARAM]
user32.CreateWindowExW.restype = wintypes.HWND
user32.CreateWindowExA.restype = wintypes.HWND
user32.RegisterClassW.restype = wintypes.ATOM
user32.RegisterClassA.restype = wintypes.ATOM
user32.GetMessageW.restype = ctypes.c_int
user32.GetMessageA.restype = ctypes.c_int
user32.BeginPaint.restype = wintypes.HDC
user32.CreateDialogIndirectParamW.restype = wintypes.HWND
user32.CreateDialogIndirectParamW.argtypes = [wintypes.HINSTANCE, ctypes.c_void_p,
                                              wintypes.HWND, ctypes.c_void_p,
                                              wintypes.LPARAM]
user32.GetDC.restype = wintypes.HDC
gdi32.GetStockObject.restype = wintypes.HGDIOBJ
user32.RegisterClassA.argtypes = [ctypes.c_void_p]
user32.RegisterClassW.argtypes = [ctypes.c_void_p]
user32.CreateWindowExA.argtypes = [wintypes.DWORD, wintypes.LPCSTR, wintypes.LPCSTR,
                                   wintypes.DWORD, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, wintypes.HWND,
                                   wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
user32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR,
                                   wintypes.DWORD, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, wintypes.HWND,
                                   wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.UpdateWindow.argtypes = [wintypes.HWND]
user32.BeginPaint.argtypes = [wintypes.HWND, ctypes.c_void_p]
user32.EndPaint.argtypes = [wintypes.HWND, ctypes.c_void_p]
user32.GetMessageW.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.c_void_p]
gdi32.TextOutA.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.LPCSTR, ctypes.c_int]
gdi32.TextOutW.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.LPCWSTR, ctypes.c_int]


class WNDCLASS(ctypes.Structure):
    _fields_ = [("style", ctypes.c_uint),
                ("lpfnWndProc", ctypes.c_void_p),
                ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int),
                ("hInstance", ctypes.c_void_p),
                ("hIcon", ctypes.c_void_p),
                ("hCursor", ctypes.c_void_p),
                ("hbrBackground", ctypes.c_void_p),
                ("lpszMenuName", ctypes.c_void_p),
                ("lpszClassName", ctypes.c_void_p)]


class RECT(ctypes.Structure):
    _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG),
                ("right", wintypes.LONG), ("bottom", wintypes.LONG)]

WM_DESTROY = 0x0002
WM_QUIT = 0x0012


class Win32Real:
    """Backend that talks to the real window system."""

    def __init__(self, vm=None, verbose=False):
        self.vm = vm
        self.verbose = verbose
        self.classes = {}          # class atom -> guest wndproc address
        self.hwnds = {}            # real HWND -> guest wndproc address
        self.trampolines = []      # keep callbacks alive
        self.keep = []             # keep name buffers alive
        self.log = []
        self.paints = 0

    # ---- helpers -------------------------------------------------------
    def _note(self, text):
        self.log.append(text)
        if self.verbose:
            print("[win32] " + text)

    def _wstr(self, vm, addr):
        if not addr:
            return None
        out = bytearray()
        for i in range(0, 4096, 2):
            ch = vm.mem[vm._off(addr + i):vm._off(addr + i) + 2]
            if len(ch) < 2 or ch == b"\x00\x00":
                break
            out += ch
        return out.decode("utf-16-le", "replace")

    def _astr(self, vm, addr):
        if not addr:
            return None
        out = bytearray()
        for i in range(4096):
            c = vm.mem[vm._off(addr + i)]
            if c == 0:
                break
            out.append(c)
        return out.decode("latin-1")

    def _guest_proc(self, vm, addr):
        return self._guest_wndproc(vm, addr)

    def _guest_wndproc(self, vm, addr):
        name = vm.func_at(addr)
        if name is None and getattr(vm, "lazy", None) is not None:
            name = vm.lazy(addr)
        return name

    # ---- window procedure trampoline ----------------------------------
    def _make_trampoline(self, guest_addr):
        vm = self.vm

        def proc(hwnd, msg, wp, lp):
            name = self._guest_wndproc(vm, guest_addr)
            if name is None:
                return user32.DefWindowProcW(hwnd, msg, wp, lp)
            try:
                res = vm.call(name, [int(hwnd or 0), int(msg), int(wp), int(lp)])
            except Exception as exc:                     # guest fault
                self._note("wndproc fault: %s" % str(exc)[:120])
                return 0
            wh = getattr(self, "wp_hist", None)
            if wh is None:
                wh = self.wp_hist = {}
            k = (int(guest_addr or 0), int(msg))
            wh[k] = wh.get(k, 0) + 1
            self._note("wndproc %#x msg=%#x -> %#x" % (guest_addr, msg, res & 0xFFFFFFFF))
            if msg in (0x000F, 0x0001):
                self.paints += 1
            if msg == 0x0081:            # WM_NCCREATE must report success
                return 1
            return res

        cb = WNDPROC(proc)
        self.trampolines.append(cb)
        return cb


    def _dialog_template(self, vm, res_id):
        """RT_DIALOG from the app's MUI satellite (charmap keeps dialogs there)."""
        import os as _os
        from . import pe as _pemod
        path = getattr(vm, "exe_path", None)
        if not path:
            return None
        d = _os.path.dirname(path)
        name = _os.path.basename(path)
        cands = [_os.path.join(d, "en-US", name + ".mui"),
                 _os.path.join(d, "ru-RU", name + ".mui"),
                 path]
        for c in cands:
            if not _os.path.exists(c):
                continue
            try:
                ex = _pemod.PE(c)
                blob = ex.resource(5, res_id)
                if blob:
                    self._note("dialog template %d from %s (%d bytes)"
                               % (res_id, _os.path.basename(c), len(blob)))
                    return blob
            except Exception:
                continue
        return None

    def _dialog_proc(self, guest_addr):
        vm = self.vm

        def proc(hwnd, msg, wp, lp):
            lg = getattr(self, "dlg_log", None)
            if lg is None:
                lg = self.dlg_log = []
            try:
                name = self._guest_proc(vm, guest_addr)
                if name is None:
                    if len(lg) < 300:
                        lg.append(("NOGUEST %#x" % guest_addr, int(msg), int(wp or 0), 0))
                    return 0
                res = int(vm.call(name, [int(hwnd or 0), int(msg), int(wp), int(lp)]) & 0xFFFFFFFF)
                if len(lg) < 300:
                    lg.append((name, int(msg), int(wp or 0), res))
                return res
            except Exception as exc:
                if len(lg) < 300:
                    lg.append(("FAULT", int(msg), str(exc)[:100], 0))
                try:
                    import traceback as _tb
                    self.dlg_tb = _tb.format_exc()[-1200:]
                except Exception:
                    pass
                return 0

        cb = WNDPROC(proc)
        self.trampolines.append(cb)
        return cb


    def _string_resource(self, vm, res_id):
        """RT_STRING (6) lookup in the app's MUI satellite."""
        import os as _os
        from . import pe as _pemod
        path = getattr(vm, "exe_path", None)
        if not path:
            return None
        d = _os.path.dirname(path)
        name = _os.path.basename(path)
        block = res_id // 16 + 1
        index = res_id % 16
        for c in (_os.path.join(d, "en-US", name + ".mui"),
                  _os.path.join(d, "ru-RU", name + ".mui")):
            if not _os.path.exists(c):
                continue
            try:
                ex = _pemod.PE(c)
                blob = ex.resource(6, block)
                if not blob:
                    continue
                off = 0
                for i in range(index + 1):
                    ln = int.from_bytes(blob[off:off + 2], "little")
                    off += 2
                    txt = blob[off:off + ln * 2].decode("utf-16-le", "replace")
                    off += ln * 2
                    if i == index:
                        return txt
            except Exception:
                continue
        return None

    # ---- dispatch ------------------------------------------------------
    def _enum_fonts(self, hi, vm, args):
        """EnumFontFamiliesExW with a trampoline into the lifted callback."""
        hdc, lp_lf, cb, lp_param, flags = args[0], args[1], args[2], args[3], args[4] or 0
        lf = hi.gread(vm, lp_lf, 92) if lp_lf else bytes(92)
        FONTENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p,
                                          ctypes.c_void_p, wintypes.DWORD, wintypes.LPARAM)
        state = {"n": 0}

        def _cb(pelfe, pntm, ftype, lparam):
            state["n"] += 1
            if state["n"] > 4000 or not cb:
                return 0
            try:
                gfe = hi.g_alloc(1024)
                gtm = hi.g_alloc(64)
                try:
                    hi.gwrite(vm, gfe, ctypes.string_at(pelfe, 348))
                except Exception:
                    pass
                try:
                    hi.gwrite(vm, gtm, ctypes.string_at(pntm, 60))
                except Exception:
                    pass
                name = vm.func_at(cb)
                st = getattr(self, "enum_info", None)
                if st is None:
                    st = self.enum_info = {"total": 0, "resolved": 0, "true": 0, "none": 0}
                st["total"] += 1
                try:
                    raw = ctypes.string_at(pelfe, 348)
                    face = raw[28:28 + 64].decode("utf-16-le", "ignore").split("\x00")[0]
                    nm = getattr(self, "font_sample", None)
                    if nm is None:
                        nm = self.font_sample = []
                    if len(nm) < 12:
                        nm.append((face, int(ftype), raw[23], raw[27]))
                except Exception:
                    pass
                if name is None:
                    st["none"] += 1
                    return 0
                st["resolved"] += 1
                res = self.vm.call(name, [gfe, gtm, int(ftype), int(lparam)])
                if res:
                    st["true"] += 1
                return 1 if res else 0
            except Exception:
                return 0

        proc = FONTENUMPROC(_cb)
        buf = ctypes.create_string_buffer(lf, 92)
        gdi32.EnumFontFamiliesExW.argtypes = [wintypes.HDC, ctypes.c_void_p,
                                              FONTENUMPROC, wintypes.LPARAM, wintypes.DWORD]
        ok = gdi32.EnumFontFamiliesExW(wintypes.HDC(hdc), buf, proc, int(lp_param), int(flags))
        self._note("EnumFontFamiliesExW -> %d fonts" % state["n"])
        return int(ok)

    def _enum_child(self, hi, vm, args):
        """EnumChildWindows with a trampoline into the lifted callback."""
        hwnd, cb, lparam = args[0], args[1], args[2]
        if not cb:
            return 0
        state = {"n": 0}
        PROC = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HWND, wintypes.LPARAM)

        def _cb(child, lp):
            state["n"] += 1
            if state["n"] > 4000:
                return 0
            try:
                name = vm.func_at(cb)
                if name is None:
                    return 0
                res = self.vm.call(name, [int(child), int(lp or 0)])
                return 1 if res else 0
            except Exception:
                return 0

        proc = PROC(_cb)
        ok = user32.EnumChildWindows(args[0] or None, proc, int(lparam))
        return int(ok)

    def _enum_codepages(self, hi, vm, args):
        """EnumSystemCodePagesW: feed a few code pages to the guest callback."""
        cb, flags = args[0], args[1] or 0
        if not cb:
            return 0
        state = {"n": 0}
        PROC = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.LPCWSTR)
        # CP_INSTALLED=1, CP_SUPPORTED=2
        pages = ["65001", "1252", "1251", "1250", "437"] if flags in (1, 2) else ["65001"]

        def _cb(name):
            state["n"] += 1
            if state["n"] > 8:
                return 0
            try:
                g = hi.g_alloc(16)
                hi.gwrite(vm, g, (name + "\0").encode("utf-16-le"))
                fn = vm.func_at(cb)
                if fn is None:
                    return 0
                res = self.vm.call(fn, [g])
                return 1 if res else 0
            except Exception:
                return 0

        proc = PROC(_cb)
        for name in pages:
            if not proc(name):
                break
        return 1

    def handle(self, fn, hi, vm, args):
        if self.vm is None:
            self.vm = vm
        cnt = getattr(self, "api_counts", None)
        if cnt is None:
            cnt = self.api_counts = {}
        cnt[fn] = cnt.get(fn, 0) + 1
        try:
            import os as _os
            if _os.environ.get("SL_TRACE"):
                print("[api] %-28s %s" % (fn, [hex(int(a)) if isinstance(a, int) else a for a in args[:5]]), flush=True)
            return self._handle(fn, hi, vm, args)
        except Exception as exc:
            self._note("error in %s: %s" % (fn, str(exc)[:120]))
            return 0

    def _res_id(self, vm, val, wide):
        """Resource name: integer id or a guest string pointer."""
        if not val:
            return None
        if val < 0x10000:
            return val
        return self._wstr(vm, val) if wide else self._astr(vm, val)

    def _guest_resource(self, vm, rtype, rname):
        """Resource bytes from the app's image or its MUI satellite."""
        import os as _os
        from . import pe as _pemod
        types = {1: 1, 2: 2, 3: 3, 4: 4, 5: 5, 6: 6, 10: 10, 12: 12, 14: 14, 16: 16, 24: 24}
        rt = types.get(rtype, rtype)
        path = getattr(vm, "exe_path", None)
        if not path:
            return None
        try:
            ex = _pemod.PE(path)
            data = ex.resource(rt, rname) if rname is not None else None
            if data:
                return data
        except Exception:
            pass
        try:
            ex = _pemod.PE(path)
            for c in ex.mui_paths():
                sat = _pemod.PE(c)
                data = sat.resource(rt, rname) if rname is not None else None
                if data:
                    return data
        except Exception:
            pass
        return None

    def _hinst(self):
        """Real host module handle: USER32 probes HINSTANCE and a guest VA faults."""
        h = getattr(self, "_hinst_val", None)
        if h is None:
            try:
                kernel32.GetModuleHandleW.restype = ctypes.c_void_p
                kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
                h = self._hinst_val = int(kernel32.GetModuleHandleW(None) or 0)
            except Exception:
                h = self._hinst_val = 0
        return h or None

    def _handle(self, fn, hi, vm, args):
        if fn in ("registerclassa", "registerclassw"):
            wide = fn.endswith("w")
            raw = hi.gread(vm, args[0], 72)
            wndproc = int.from_bytes(raw[8:16], "little")
            hinst = int.from_bytes(raw[24:32], "little")
            hbr = int.from_bytes(raw[48:56], "little")
            name_ptr = int.from_bytes(raw[64:72], "little")
            cls = self._wstr(vm, name_ptr) if wide else self._astr(vm, name_ptr)
            cb = self._make_trampoline(wndproc)
            wc = WNDCLASS()
            wc.style = 0
            wc.lpfnWndProc = ctypes.cast(cb, ctypes.c_void_p)
            wc.hInstance = self._hinst()
            wc.hbrBackground = hbr
            name_buf = (ctypes.create_unicode_buffer(cls or "SintLift") if wide
                        else ctypes.create_string_buffer((cls or "SintLift").encode()))
            self.keep.append(name_buf)
            wc.lpszClassName = ctypes.cast(name_buf, ctypes.c_void_p)
            import os as _os2
            if _os2.environ.get("SL_TRACE"):
                print("[rc] wide=%s cls=%r wndproc=%#x hinst=%#x hbr=%#x name=%#x size=%d"
                      % (wide, cls, wndproc, hinst, hbr, name_ptr, ctypes.sizeof(wc)), flush=True)
            atom = (user32.RegisterClassW(ctypes.byref(wc)) if wide
                    else user32.RegisterClassA(ctypes.byref(wc)))
            if _os2.environ.get("SL_TRACE"):
                print("[rc] atom=%#x" % (atom or 0), flush=True)
            if atom:
                self.classes[atom] = wndproc
            self._note("RegisterClass(%s) atom=%#x wndproc=%#x err=%d"
                       % (cls, atom or 0, wndproc, ctypes.get_last_error()))
            return atom

        if fn in ("createwindowexa", "createwindowexw"):
            wide = fn.endswith("w")
            ex, cls_p, title_p, style, x, y, w, h, parent, menu, inst, param = args[:12]
            cls = self._wstr(vm, cls_p) if wide else self._astr(vm, cls_p)
            title = self._wstr(vm, title_p) if wide else self._astr(vm, title_p)
            if wide:
                hwnd = user32.CreateWindowExW(ex, cls, title, style, x, y, w, h,
                                              parent or None, menu or None,
                                              self._hinst(), param)
            else:
                hwnd = user32.CreateWindowExA(ex, (cls or "").encode(),
                                              (title or "").encode(), style, x, y, w, h,
                                              parent or None, menu or None,
                                              self._hinst(), param)
            if hwnd:
                guess = None
                for atom, wndproc in self.classes.items():
                    guess = wndproc
                if guess:
                    self.hwnds[int(hwnd)] = guess
                self._note("CreateWindowEx(%s) -> %#x" % (cls, int(hwnd)))
            return int(hwnd or 0)

        if fn == "showwindow":
            user32.ShowWindow(args[0], args[1])
            return 1
        if fn == "updatewindow":
            return user32.UpdateWindow(args[0])
        if fn in ("getmessagea", "getmessagew"):
            msg = wintypes.MSG()
            ps = getattr(self, "pump_seconds", None)
            if not ps:
                r = user32.GetMessageW(ctypes.byref(msg), args[1] or None,
                                       args[2], args[3])
            else:
                # real blocking GetMessageW (messages from input/other threads
                # arrive in order); one watchdog posts WM_QUIT to this thread at
                # the deadline so a headless run ends even with app timers
                import threading as _th, time as _time
                if getattr(self, "_pump_deadline", None) is None:
                    self._pump_deadline = _time.time() + float(ps)
                    try:
                        kernel32.GetCurrentThreadId.restype = wintypes.DWORD
                        tid = int(kernel32.GetCurrentThreadId())
                    except Exception:
                        tid = 0
                    if tid:
                        dl = self._pump_deadline

                        def _watch(tid=tid, dl=dl):
                            import time as __t
                            while True:
                                left = dl - __t.time()
                                if left <= 0:
                                    break
                                __t.sleep(min(left, 0.2))
                            try:
                                user32.PostThreadMessageW(ctypes.c_uint(tid),
                                                          0x0012, 0, 0)
                            except Exception:
                                pass

                        _th.Thread(target=_watch, daemon=True).start()
                r = user32.GetMessageW(ctypes.byref(msg), args[1] or None,
                                       args[2], args[3])
                if r == 0:
                    self._note("pump %.1fs elapsed -> WM_QUIT" % float(ps))
            if r > 0 and args[0]:
                buf = (int(getattr(msg, 'hWnd', 0) or 0) & 0xFFFFFFFFFFFFFFFF).to_bytes(8, "little")
                buf += int(getattr(msg, 'message', 0) or 0).to_bytes(4, "little") + b"\x00" * 4
                buf += (int(getattr(msg, 'wParam', 0) or 0) & 0xFFFFFFFFFFFFFFFF).to_bytes(8, "little")
                buf += (int(getattr(msg, 'lParam', 0) or 0) & 0xFFFFFFFFFFFFFFFF).to_bytes(8, "little")
                buf += int(getattr(msg, 'time', 0) or 0).to_bytes(4, "little")
                buf += int(getattr(msg.pt, 'x', 0) or 0).to_bytes(4, "little", signed=True)
                buf += int(getattr(msg.pt, 'y', 0) or 0).to_bytes(4, "little", signed=True)
                hi.gwrite(vm, args[0], buf)
            return r
        if fn in ("dispatchmessagea", "dispatchmessagew"):
            # let USER32 dispatch: the dialog manager, DefDlgProc, painting and
            # control notifications all live there; our trampolines call back in
            ptr = args[0]
            msg = wintypes.MSG.from_buffer_copy(hi.gread(vm, ptr, 48))
            r = user32.DispatchMessageW(ctypes.byref(msg))
            dh = getattr(self, "disp_hist", None)
            if dh is None:
                dh = self.disp_hist = {}
            k = (int(msg.hWnd or 0), int(msg.message))
            dh[k] = dh.get(k, 0) + 1
            self._note("Dispatch msg=%#x -> %#x" % (msg.message, r & 0xFFFFFFFF))
            return int(r)
        if fn == "defwindowproca":
            return int(user32.DefWindowProcA(args[0], args[1], args[2], args[3]))
        if fn == "defwindowprocw":
            return int(user32.DefWindowProcW(args[0], args[1], args[2], args[3]))
        if fn == "postquitmessage":
            user32.PostQuitMessage(args[0])
            return 0
        if fn == "destroywindow":
            return int(user32.DestroyWindow(args[0]))
        if fn in ("beginpaint",):
            ps = ctypes.create_string_buffer(72)
            hdc = user32.BeginPaint(args[0], ctypes.cast(ps, ctypes.c_void_p))
            if args[1]:
                hi.gwrite(vm, args[1], bytes(72))
                hi.gwrite(vm, args[1], int(hdc or 0).to_bytes(8, "little"))
            return int(hdc or 0)
        if fn == "endpaint":
            ps = ctypes.create_string_buffer(bytes(hi.gread(vm, args[1], 72)) if args[1] else bytes(72))
            return int(user32.EndPaint(args[0], ctypes.cast(ps, ctypes.c_void_p)))
        if fn == "getdc":
            return int(user32.GetDC(args[0] or None) or 0)
        if fn == "releasedc":
            return int(user32.ReleaseDC(args[0] or None, args[1]))
        if fn == "getclientrect":
            rc = wintypes.RECT()
            ok = user32.GetClientRect(args[0], ctypes.byref(rc))
            if args[1]:
                hi.gwrite(vm, args[1], bytes(ctypes.string_at(ctypes.byref(rc), 16)))
            return int(ok)
        if fn == "getstockobject":
            return int(gdi32.GetStockObject(args[0]) or 0)
        if fn in ("textouta", "textoutw"):
            s = self._astr(vm, args[3]) if fn.endswith("a") else self._wstr(vm, args[3])
            if s is None:
                return 0
            if fn.endswith("a"):
                buf = s.encode("latin-1", "replace")
                return int(gdi32.TextOutA(args[0], args[1], args[2], buf, len(buf)))
            buf = s.encode("utf-16-le")
            return int(gdi32.TextOutW(args[0], args[1], args[2], buf, len(buf) // 2))
        if fn == "invalidaterect":
            return int(user32.InvalidateRect(args[0], None, args[2] or 0))
        if fn in ("setwindowtexta", "setwindowtextw"):
            s = self._astr(vm, args[1]) if fn.endswith("a") else self._wstr(vm, args[1])
            return int(user32.SetWindowTextW(args[0], s) if s is not None else 0)
        if fn in ("loadcursora", "loadcursorw"):
            return int(user32.LoadCursorW(None, args[1]) or 0)
        if fn in ("registerclassw",):
            return 0
        if fn == "getmodulehandlew":
            pe = getattr(vm, "pe", None)
            return pe.image_base if pe is not None else 0x400000
        if fn in ("postmessagea", "postmessagew"):
            return int(user32.PostMessageW(args[0], args[1], args[2], args[3]))
        if fn in ("translatemessage",):
            return 1
        if fn == "initoncebegininitialize":
            state = getattr(self, "_init_once", None)
            if state is None:
                state = self._init_once = {}
            done, ctx = state.get(args[0], (False, 0))
            if args[2]:
                hi.gwrite(vm, args[2], (0 if done else 1).to_bytes(4, "little"))
            if args[3]:
                hi.gwrite(vm, args[3], ctx.to_bytes(8, "little") if done else bytes(8))
            self._note("InitOnce begin %#x -> pending=%s" % (args[0], 0 if done else 1))
            return 1
        if fn == "initoncecomplete":
            state = getattr(self, "_init_once", None)
            if state is None:
                state = self._init_once = {}
            if args[2]:
                ctx = int.from_bytes(hi.gread(vm, args[2], 8), "little")
                state[args[0]] = (True, ctx)
            return 1
        if fn in ("initonceexecuteonce", "initoncerinitialize"):
            return 1
        if fn in ("initcommoncontrolsex", "initcommoncontrols"):
            self._note("InitCommonControlsEx -> 1")
            return 1
        if fn in ("createdialogparamw", "createdialogparamw"):
            res_id = int(args[1]) if len(args) > 1 and int(args[1]) < 0x10000 else None
            dlgproc = int(args[3]) if len(args) > 3 else 0
            blob = self._dialog_template(vm, res_id) if res_id is not None else None
            if blob is None:
                self._note("CreateDialogParamW: no template for id %r" % (res_id,))
                return 0
            buf = ctypes.create_string_buffer(blob, len(blob))
            self.keep.append(buf)
            cb = self._dialog_proc(dlgproc)
            hwnd = user32.CreateDialogIndirectParamW(self._hinst(),
                                                     ctypes.cast(buf, ctypes.c_void_p),
                                                     args[2] or None, cb, args[4] if len(args) > 4 else 0)
            self.dlg_windows = getattr(self, "dlg_windows", [])
            if hwnd:
                self.dlg_windows.append(int(hwnd))
                self.hwnds[int(hwnd)] = dlgproc
            self.dlg_created = (int(dlgproc or 0), int(hwnd or 0))
            cr = getattr(self, "creations", None)
            if cr is None:
                cr = self.creations = []
            cr.append((int(res_id or 0), int(dlgproc or 0), int(hwnd or 0)))
            self._note("CreateDialogIndirectParamW(proc=%#x) -> %#x (err=%d)"
                       % (dlgproc, int(hwnd or 0), ctypes.get_last_error()))
            return int(hwnd or 0)
        if fn in ("loadstringw", "loadstringa"):
            res_id = int(args[1]) if len(args) > 1 else 0
            buf = int(args[2]) if len(args) > 2 else 0
            cap = int(args[3]) if len(args) > 3 else 0
            txt = self._string_resource(vm, res_id)
            if txt is None:
                return 0
            data = (txt[:cap - 1] if cap else txt).encode("utf-16-le") + b"\x00\x00"
            if buf:
                hi.gwrite(vm, buf, data)
            self._note("LoadStringW(%d) -> %r" % (res_id, txt[:40]))
            return len(txt[:cap - 1] if cap else txt)
        if fn in ("getdlgitem",):
            return int(user32.GetDlgItem(args[0], args[1]) or 0)
        if fn in ("setdlgitemtextw",):
            s2 = self._wstr(vm, args[2])
            return int(user32.SetDlgItemTextW(args[0], args[1], s2))
        if fn in ("getwindowlongptrw", "getwindowlongw"):
            return int(user32.GetWindowLongPtrW(args[0], args[1]) or 0)
        if fn in ("setwindowlongptrw", "setwindowlongw"):
            return int(user32.SetWindowLongPtrW(args[0], args[1], args[2]) or 0)
        if fn in ("setfocus",):
            return int(user32.SetFocus(args[0]) or 0)
        if fn in ("senddlgitemmessagew",):
            import os as _os3
            if _os3.environ.get("SL_TRACE"):
                print("[sdim] hwnd=%#x id=%#x msg=%#x wp=%#x lp=%#x" % tuple(int(a) for a in args[:5]),
                      flush=True)
            return int(user32.SendDlgItemMessageW(args[0], args[1], args[2], args[3], args[4]) or 0)
        if fn in ("getdlgitemtextw",):
            return int(user32.GetDlgItemTextW(args[0], args[1], None, 0) or 0)
        if fn == "createfontw":
            face = self._wstr(vm, args[13]) if len(args) > 13 and args[13] else ""
            a13 = [int(a) for a in args[:13]]
            return int(gdi32.CreateFontW(*([int(a) for a in args[:12]] + [a13[12]] +
                                           [ctypes.c_wchar_p(face or "")])) or 0)
        if fn in ("createfontindirectw", "createfontindirecta"):
            raw = hi.gread(vm, args[0], 92)
            return int(gdi32.CreateFontIndirectW(ctypes.create_string_buffer(raw, 92)) or 0)
        if fn == "createpen":
            return int(gdi32.CreatePen(int(args[0]), int(args[1]), int(args[2])) or 0)
        if fn == "createsolidbrush":
            return int(gdi32.CreateSolidBrush(int(args[0])) or 0)
        if fn == "createhatchbrush":
            return int(gdi32.CreateHatchBrush(int(args[0]), int(args[1])) or 0)
        if fn == "deleteobject":
            return int(gdi32.DeleteObject(wintypes.HGDIOBJ(args[0])) or 0)
        if fn == "selectobject":
            return int(gdi32.SelectObject(wintypes.HDC(args[0]),
                                          wintypes.HGDIOBJ(args[1])) or 0)
        if fn == "createcompatibledc":
            return int(gdi32.CreateCompatibleDC(wintypes.HDC(args[0] or None)) or 0)
        if fn == "createcompatiblebitmap":
            return int(gdi32.CreateCompatibleBitmap(wintypes.HDC(args[0] or None),
                                                    int(args[1]), int(args[2])) or 0)
        if fn == "deletedc":
            return int(gdi32.DeleteDC(wintypes.HDC(args[0])) or 0)
        if fn == "settextcolor":
            return int(gdi32.SetTextColor(wintypes.HDC(args[0]), int(args[1])) & 0xFFFFFFFF)
        if fn == "setbkcolor":
            return int(gdi32.SetBkColor(wintypes.HDC(args[0]), int(args[1])) & 0xFFFFFFFF)
        if fn == "setbkmode":
            return int(gdi32.SetBkMode(wintypes.HDC(args[0]), int(args[1]) or 0))
        if fn == "getdevicecaps":
            return int(gdi32.GetDeviceCaps(wintypes.HDC(args[0]), int(args[1])) or 0)
        if fn == "gettextmetricsw":
            tm = ctypes.create_string_buffer(64)
            ok = gdi32.GetTextMetricsW(wintypes.HDC(args[0]), tm)
            if args[1]:
                hi.gwrite(vm, args[1], tm.raw[:60])
            return int(ok)
        if fn == "gettextextentpoint32w":
            sz = wintypes.SIZE()
            s2 = self._wstr(vm, args[2]) or ""
            ok = gdi32.GetTextExtentPoint32W(wintypes.HDC(args[0]), ctypes.c_wchar_p(s2),
                                             len(s2), ctypes.byref(sz))
            if args[1]:
                hi.gwrite(vm, args[1], bytes(ctypes.string_at(ctypes.byref(sz), 8)))
            return int(ok)
        if fn == "fillrect":
            r = wintypes.RECT.from_buffer_copy(hi.gread(vm, args[1], 16))
            return int(user32.FillRect(wintypes.HDC(args[0]), ctypes.byref(r),
                                       wintypes.HBRUSH(args[2])) or 0)
        if fn in ("drawtextw", "drawtexta"):
            s2 = self._wstr(vm, args[1]) if fn.endswith("w") else self._astr(vm, args[1])
            r = wintypes.RECT.from_buffer_copy(hi.gread(vm, args[2], 16))
            buf = s2 or ""
            r2 = user32.DrawTextW(wintypes.HDC(args[0]), ctypes.c_wchar_p(buf), len(buf),
                                  ctypes.byref(r), int(args[4]))
            if args[2]:
                hi.gwrite(vm, args[2], bytes(ctypes.string_at(ctypes.byref(r), 16)))
            return int(r2)
        if fn == "enumfontfamiliesexw":
            return self._enum_fonts(hi, vm, args)
        if fn == "getglyphindicesw":
            s2 = self._wstr(vm, args[1]) or ""
            buf = (ctypes.c_ushort * max(1, len(s2)))()
            r = gdi32.GetGlyphIndicesW(wintypes.HDC(args[0]), ctypes.c_wchar_p(s2), len(s2),
                                       buf, int(args[3]))
            if args[2]:
                hi.gwrite(vm, args[2], bytes(buf)[:2 * max(1, len(s2))])
            return int(r)
        # ---- patch_gdi2_done: extra GDI/USER32/KERNEL32 shims ----------------
        if fn in ("movetoex",):
            pt = wintypes.POINT()
            ok = gdi32.MoveToEx(wintypes.HDC(args[0]), int(args[1]), int(args[2]),
                                ctypes.byref(pt) if args[3] else None)
            if args[3]:
                hi.gwrite(vm, args[3], bytes(ctypes.string_at(ctypes.byref(pt), 8)))
            return int(ok)
        if fn in ("lineto",):
            return int(gdi32.LineTo(wintypes.HDC(args[0]), int(args[1]), int(args[2])))
        if fn in ("patblt",):
            return int(gdi32.PatBlt(wintypes.HDC(args[0]), int(args[1]), int(args[2]),
                                    int(args[3]), int(args[4]), int(args[5])))
        if fn in ("translatecharsetinfo",):
            src = ctypes.create_string_buffer(4)
            if args[0]:
                src.raw = hi.gread(vm, args[0], 4)
            cs = ctypes.create_string_buffer(32)
            ok = gdi32.TranslateCharsetInfo(ctypes.cast(src, ctypes.c_void_p),
                                            ctypes.cast(cs, ctypes.c_void_p),
                                            int(args[2]))
            if args[1]:
                hi.gwrite(vm, args[1], cs.raw[:24])
            return int(ok)
        if fn in ("unrealizeobject",):
            return 1
        if fn in ("getobjectw", "getobjecta"):
            cap = int(args[1]) or 0
            buf = ctypes.create_string_buffer(max(cap, 1))
            r = gdi32.GetObjectW(wintypes.HGDIOBJ(args[0]), cap, buf)
            if args[2] and r:
                hi.gwrite(vm, args[2], buf.raw[:r])
            return int(r)
        if fn in ("getsyscolor",):
            return int(user32.GetSysColor(int(args[0])))
        if fn in ("getwindowdc",):
            return int(user32.GetWindowDC(args[0] or None) or 0)
        if fn in ("getwindowrect",):
            rc = wintypes.RECT()
            ok = user32.GetWindowRect(args[0] or None, ctypes.byref(rc))
            if args[1]:
                hi.gwrite(vm, args[1], bytes(ctypes.string_at(ctypes.byref(rc), 16)))
            return int(ok)
        if fn in ("getwindowtextlengthw",):
            return int(user32.GetWindowTextLengthW(args[0] or None))
        if fn in ("movewindow",):
            return int(user32.MoveWindow(args[0] or None, int(args[1]), int(args[2]),
                                         int(args[3]), int(args[4]), int(args[5])))
        if fn in ("setwindowpos",):
            return int(user32.SetWindowPos(args[0] or None, args[1] or None, int(args[2]),
                                           int(args[3]), int(args[4]), int(args[5]),
                                           int(args[6])))
        if fn in ("enablewindow",):
            if args[0] and not user32.IsWindow(args[0]):
                return 0
            if getattr(self, "skip_enablewindow", True):
                return 1
            try:
                return int(user32.EnableWindow(args[0] or None, int(args[1])))
            except Exception:
                return 0
        if fn in ("iswindowenabled",):
            return int(user32.IsWindowEnabled(args[0] or None))
        if fn in ("clienttoscreen", "screentoclient"):
            pt = wintypes.POINT()
            if args[1]:
                raw = hi.gread(vm, args[1], 8)
                pt.x = int.from_bytes(raw[:4], "little", signed=True)
                pt.y = int.from_bytes(raw[4:], "little", signed=True)
            f = user32.ClientToScreen if fn == "clienttoscreen" else user32.ScreenToClient
            ok = f(args[0] or None, ctypes.byref(pt))
            if args[1]:
                hi.gwrite(vm, args[1], bytes(ctypes.string_at(ctypes.byref(pt), 8)))
            return int(ok)
        if fn in ("loadiconw", "loadicona"):
            hi_h = args[0] if args[0] and args[0] < 0x100000000 else self._hinst()
            r = user32.LoadIconW(hi_h or None, args[1] if args[1] > 0xFFFF else
                                 ctypes.c_wchar_p(self._wstr(vm, args[1]) or ""))
            return int(r or 0)
        if fn in ("mapdialogrect",):
            rc = wintypes.RECT()
            if args[1]:
                rc = wintypes.RECT.from_buffer_copy(hi.gread(vm, args[1], 16))
            ok = user32.MapDialogRect(args[0] or None, ctypes.byref(rc))
            if args[1]:
                hi.gwrite(vm, args[1], bytes(ctypes.string_at(ctypes.byref(rc), 16)))
            return int(ok)
        if fn in ("getancestor",):
            return int(user32.GetAncestor(args[0] or None, int(args[1])) or 0)
        if fn in ("getdpiforwindow",):
            try:
                return int(user32.GetDpiForWindow(args[0] or None) or 96)
            except Exception:
                return 96
        if fn in ("getwindowinfo",):
            raw = hi.gread(vm, args[1], 60) if args[1] else bytes(60)
            buf = ctypes.create_string_buffer(raw, 60)
            ok = user32.GetWindowInfo(args[0] or None, buf)
            if args[1] and ok:
                hi.gwrite(vm, args[1], buf.raw[:60])
            return int(ok)
        if fn in ("setdialogcontroldpichangebehavior",):
            return 1
        if fn in ("enumchildwindows",):
            return self._enum_child(hi, vm, args)
        if fn in ("muldiv",):
            return int(kernel32.MulDiv(int(args[0]), int(args[1]), int(args[2])))
        if fn in ("getacp",):
            return int(kernel32.GetACP())
        if fn in ("expandenvironmentstringsw",):
            s2 = self._wstr(vm, args[0]) or ""
            buf = ctypes.create_unicode_buffer(1024)
            r = kernel32.ExpandEnvironmentStringsW(ctypes.c_wchar_p(s2), buf, 1024)
            if args[1]:
                hi.gwrite(vm, args[1], (buf.value + "\0").encode("utf-16-le"))
            return int(r or 0)
        if fn in ("getsystemdirectoryw",):
            buf = ctypes.create_unicode_buffer(512)
            r = kernel32.GetSystemDirectoryW(buf, 512)
            if args[0]:
                hi.gwrite(vm, args[0], (buf.value + "\0").encode("utf-16-le"))
            return int(r or 0)
        if fn in ("getwindowdirectoryw", "getwindowsdirectoryw"):
            buf = ctypes.create_unicode_buffer(512)
            r = kernel32.GetWindowsDirectoryW(buf, 512)
            if args[0]:
                hi.gwrite(vm, args[0], (buf.value + "\0").encode("utf-16-le"))
            return int(r or 0)
        if fn in ("encodepointer", "decodepointer"):
            return int(args[0])
        if fn in ("getlasterror",):
            return int(kernel32.GetLastError() or 0)
        if fn in ("setlasterror",):
            kernel32.SetLastError(int(args[0]))
            return 0
        if fn in ("comparatstringw", "comparestringw", "comparestringex"):
            if fn == "comparestringex":
                s1 = self._wstr(vm, args[2]) or ""
                s2 = self._wstr(vm, args[4]) or ""
            else:
                s1 = self._wstr(vm, args[2]) or ""
                s2 = self._wstr(vm, args[4]) or ""
            c1 = int(args[3]) if len(args) > 3 else -1
            c2 = int(args[5]) if len(args) > 5 else -1
            a1 = s1[:c1] if 0 <= c1 < len(s1) else s1
            a2 = s2[:c2] if 0 <= c2 < len(s2) else s2
            if a1 < a2:
                return 1
            if a1 > a2:
                return 3
            return 2
        if fn in ("acquiresrwlockexclusive", "acquiresrwlockshared",
                  "releasesrwlockexclusive", "releasesrwlockshared",
                  "initializesrwlock", "initializeconditionvariable",
                  "wakeconditionvariable", "sleepconditionvariablecs",
                  "acquirecriticalsection", "releasecriticalsection"):
            return 0
        if fn in ("interlockedpushentryslist",):
            return 0
        if fn in ("initializeslisthead",):
            if args[0]:
                hi.gwrite(vm, args[0], bytes(16))
            return 0
        if fn in ("createthreadpooltimer",):
            return 0x52000000 + (abs(hash(str(args[:2]))) % 0x1000)
        if fn in ("closethreadpooltimer", "setthreadpooltimer",
                  "waitforthreadpooltimer", "registerapplicationrestart",
                  "heapsetinformation"):
            return 0 if fn != "heapsetinformation" else 1
        if fn in ("eventregister", "eventwrite", "eventunregister", "eventsetinformation"):
            if fn == "eventregister" and len(args) > 1 and args[1]:
                hi.gwrite(vm, args[1], (0x53000001).to_bytes(8, "little"))
            return 0
        if fn in ("enumsystemcodepagesw",):
            return self._enum_codepages(hi, vm, args)
        if fn in ("regqueryvalueexw", "regopenkeyexw", "regcreatekeyexw"):
            pass
        # ---- patch_gdi3_done: files, font data, class names -----------------
        if fn in ("createfilew", "createfilea"):
            wide = fn.endswith("w")
            path = self._wstr(vm, args[0]) if wide else self._astr(vm, args[0])
            if not hasattr(self, "_files"):
                self._files = {}
                self._file_ids = {}
            data = None
            if path:
                try:
                    with open(path, "rb") as fh:
                        data = fh.read()
                except Exception:
                    data = None
            if data is None:
                return 0xFFFFFFFFFFFFFFFF        # INVALID_HANDLE_VALUE
            key = path.lower()
            if key in self._file_ids:
                h = self._file_ids[key]
            else:
                h = 0x54000000 + len(self._files) + 1
                self._file_ids[key] = h
                self._files[h] = data
            self._note("CreateFileW(%r) -> %d bytes" % (path, len(data)))
            return h
        if fn in ("getfilesize",):
            h = args[0]
            data = getattr(self, "_files", {}).get(h)
            if data is None:
                return 0xFFFFFFFF
            if len(args) > 1 and args[1]:
                hi.gwrite(vm, args[1], (0).to_bytes(4, "little"))
            return len(data)
        if fn in ("createfilemappingw", "createfilemappinga"):
            h = args[0]
            data = getattr(self, "_files", {}).get(h)
            if data is None:
                return 0
            m = 0x55000000 + len(data) % 0x10000
            self._maps = getattr(self, "_maps", {})
            self._maps[m] = data
            return m
        if fn in ("mapviewoffile",):
            m = args[0]
            data = getattr(self, "_maps", {}).get(m)
            if data is None:
                return 0
            off = int(args[2]) if len(args) > 2 else 0
            nb = int(args[3]) if len(args) > 3 else 0
            chunk = data[off:off + nb] if nb else data[off:]
            mem = hi.g_alloc(len(chunk) or 1)
            hi.gwrite(vm, mem, chunk)
            return mem
        if fn in ("unmapviewoffile", "closehandle"):
            return 1
        if fn in ("getsystemwindowsdirectoryw",):
            buf = ctypes.create_unicode_buffer(512)
            r = kernel32.GetWindowsDirectoryW(buf, 512)
            if args[0]:
                hi.gwrite(vm, args[0], (buf.value + "\0").encode("utf-16-le"))
            return int(r or 0)
        if fn in ("getclassnamew", "getclassnamea"):
            cap = int(args[2]) if len(args) > 2 else 0
            buf = ctypes.create_unicode_buffer(max(cap, 256))
            r = user32.GetClassNameW(args[0] or None, buf, max(cap, 256))
            if args[1] and r:
                hi.gwrite(vm, args[1], (buf.value + "\0").encode("utf-16-le"))
            return int(r or 0)
        if fn in ("getfontdata",):
            cap = int(args[4]) if len(args) > 4 else 0
            buf = ctypes.create_string_buffer(max(cap, 1))
            r = gdi32.GetFontData(wintypes.HDC(args[0]), int(args[1]), int(args[2]),
                                  buf if args[3] else None, cap)
            if args[3] and r and r != 0xFFFFFFFF:
                hi.gwrite(vm, args[3], buf.raw[:r])
            return int(r)
        if fn in ("regenumvaluew",):
            return 259                          # ERROR_NO_MORE_ITEMS
        # ---- patch_win4_done: file find, locale, resources, user32 bits ------
        if fn in ("findfirstfilew", "findfirstfilea"):
            wide = fn.endswith("w")
            path = self._wstr(vm, args[0]) if wide else self._astr(vm, args[0])
            buf = ctypes.create_string_buffer(1024)
            if wide:
                h = kernel32.FindFirstFileW(ctypes.c_wchar_p(path or ""), buf)
            else:
                h = kernel32.FindFirstFileA(ctypes.c_char_p((path or "").encode()), buf)
            hv = ctypes.cast(h, ctypes.c_void_p).value if not isinstance(h, int) else h
            if hv in (None, 0xFFFFFFFFFFFFFFFF, -1):
                return 0xFFFFFFFFFFFFFFFF
            if args[1]:
                hi.gwrite(vm, args[1], buf.raw[:592])
            return int(hv) & 0xFFFFFFFFFFFFFFFF
        if fn in ("findnextfilew", "findnextfilea"):
            buf = ctypes.create_string_buffer(1024)
            ok = (kernel32.FindNextFileW(ctypes.c_void_p(args[0]), buf) if fn.endswith("w")
                  else kernel32.FindNextFileA(ctypes.c_void_p(args[0]), buf))
            if ok and args[1]:
                hi.gwrite(vm, args[1], buf.raw[:592])
            return int(bool(ok))
        if fn in ("findclose",):
            return int(bool(kernel32.FindClose(ctypes.c_void_p(args[0]))))
        if fn in ("getlocaleinfow", "getlocaleinfoa"):
            wide = fn.endswith("w")
            cap = int(args[3]) if len(args) > 3 else 0
            buf = ctypes.create_unicode_buffer(max(cap, 256))
            r = kernel32.GetLocaleInfoW(int(args[0]), int(args[1]), buf, max(cap, 256))
            if args[2] and r:
                hi.gwrite(vm, args[2], (buf.value + "\0").encode("utf-16-le"))
            return int(r or 0)
        if fn in ("getthreadlocale",):
            return int(kernel32.GetThreadLocale() or 0)
        if fn in ("isvalidcodepage",):
            return int(kernel32.IsValidCodePage(int(args[0])) or 0)
        if fn in ("lstrlenw", "lstrlena"):
            if fn.endswith("w"):
                s2 = self._wstr(vm, args[0])
                return len(s2) if s2 is not None else 0
            return len(self._astr(vm, args[0]) or "")
        if fn in ("lstrcmpw", "lstrcmplexw"):
            a = self._wstr(vm, args[0]) or ""
            b = self._wstr(vm, args[1]) or ""
            return 0 if a == b else (-1 if a < b else 1)
        if fn in ("lstrcmpw2",):
            pass
        if fn in ("findresourcew", "findresourceexw", "findresourcea"):
            wide = fn.endswith("w")
            rname = args[1] if fn != "findresourceexw" else args[2]
            rtype = args[2] if fn != "findresourceexw" else args[3]
            name = self._res_id(vm, rname, wide)
            typ = self._res_id(vm, rtype, wide)
            data = self._guest_resource(vm, typ, name)
            if data is None:
                return 0
            h = 0x56000000 + len(getattr(self, "_res", {})) + 1
            self._res = getattr(self, "_res", {})
            self._res[h] = data
            return h
        if fn in ("loadresource",):
            return int(args[1])
        if fn in ("sizeofresource",):
            data = getattr(self, "_res", {}).get(args[1])
            return len(data) if data is not None else 0
        if fn in ("lockresource",):
            data = getattr(self, "_res", {}).get(args[0])
            if data is None:
                return 0
            addr = getattr(self, "_res_addr", {}).get(args[0])
            if addr is None:
                addr = hi.g_alloc(len(data) or 1)
                hi.gwrite(vm, addr, data)
                if not hasattr(self, "_res_addr"):
                    self._res_addr = {}
                self._res_addr[args[0]] = addr
            return addr
        if fn in ("drawfocusrect",):
            rc = wintypes.RECT.from_buffer_copy(hi.gread(vm, args[1], 16))
            return int(user32.DrawFocusRect(wintypes.HDC(args[0]), ctypes.byref(rc)))
        if fn in ("getdpiforsystem",):
            try:
                return int(user32.GetDpiForSystem() or 96)
            except Exception:
                return 96
        if fn in ("getkeyboardlayout",):
            return 0x04090409
        if fn in ("getparent",):
            return int(user32.GetParent(args[0] or None) or 0)
        if fn in ("isdialogmessagew",):
            msg = wintypes.MSG.from_buffer_copy(hi.gread(vm, args[1], 48))
            r = user32.IsDialogMessageW(args[0] or None, ctypes.byref(msg))
            return int(r or 0)
        if fn in ("mapwindowpoints",):
            n = int(args[3]) if len(args) > 3 else 1
            raw = hi.gread(vm, args[2], 8 * n)
            pts = (wintypes.POINT * n).from_buffer_copy(raw)
            r = user32.MapWindowPoints(args[0] or None, args[1] or None, pts, n)
            hi.gwrite(vm, args[2], bytes(pts)[:8 * n])
            return int(r or 0)
        if fn in ("releasecapture",):
            return int(user32.ReleaseCapture() or 0)
        if fn in ("systemparametersinfow",):
            return 0
        if fn in ("_o__wtol", "_wtol"):
            s2 = self._wstr(vm, args[0]) or "0"
            try:
                return int(s2.strip().split("\0")[0] or 0) & 0xFFFFFFFF
            except Exception:
                return 0
        if fn in ("getthreadlocale",):
            return int(kernel32.GetThreadLocale() or 0)
        if fn in ("sendmessagew",):
            hwnd, msg, wp, lp = args[0], args[1], args[2], args[3]
            sh = getattr(self, "sm_hist", None)
            if sh is None:
                sh = self.sm_hist = {}
            sh[int(msg)] = sh.get(int(msg), 0) + 1
            if msg == 0x000C:                       # WM_SETTEXT
                return int(user32.SendMessageW(hwnd, msg, wp,
                                               ctypes.c_wchar_p(self._wstr(vm, lp) or "")) or 0)
            if msg == 0x000D:                       # WM_GETTEXT
                cap = int(wp) if 0 < wp < 0x10000 else 1024
                buf = ctypes.create_unicode_buffer(cap + 1)
                r = user32.SendMessageW(hwnd, msg, cap, buf)
                if lp:
                    hi.gwrite(vm, lp, (buf.value[:cap] + "\0").encode("utf-16-le"))
                return int(r or 0)
            if msg == 0x000E:                       # WM_GETTEXTLENGTH
                return int(user32.SendMessageW(hwnd, msg, 0, 0) or 0)
            if msg in (0x0143, 0x0180):             # CB_ADDSTRING / LB_ADDSTRING
                return int(user32.SendMessageW(hwnd, msg, 0,
                                               ctypes.c_wchar_p(self._wstr(vm, lp) or "")) or 0)
            if msg in (0x0148, 0x0189):             # CB_GETLBTEXT / LB_GETTEXT
                buf = ctypes.create_unicode_buffer(512)
                r = user32.SendMessageW(hwnd, msg, wp, buf)
                if lp:
                    hi.gwrite(vm, lp, (buf.value + "\0").encode("utf-16-le"))
                return int(r or 0)
            if msg in (0x0149, 0x018A):             # CB_GETLBTEXTLEN / LB_GETTEXTLEN
                return int(user32.SendMessageW(hwnd, msg, wp, 0) or 0)
            # a pointer-shaped lParam is a guest VA: never let USER32 dereference it
            if 0x10000 < int(lp or 0) < 0x400000000:
                if hwnd in getattr(self, "hwnds", {}):
                    name = self._guest_wndproc(vm, self.hwnds[hwnd])
                    if name:
                        try:
                            return int(vm.call(name, [hwnd, msg, wp, lp]) & 0xFFFFFFFF)
                        except Exception:
                            return 0
                return 0
            return int(user32.SendMessageW(hwnd, msg, wp, lp) or 0)
        if fn in ("showwindow",):
            user32.ShowWindow(args[0], args[1])
            return 1
        if fn == "shellaboutw":
            app = self._wstr(vm, args[1]) if len(args) > 1 else None
            other = self._wstr(vm, args[2]) if len(args) > 2 else None
            self._note("ShellAboutW(%r, %r)" % (app, other))
            shell32 = ctypes.WinDLL("shell32", use_last_error=True)
            shell32.ShellAboutW.restype = ctypes.c_int
            shell32.ShellAboutW.argtypes = [wintypes.HWND, wintypes.LPCWSTR,
                                            wintypes.LPCWSTR, wintypes.HICON]
            self.dialogs = getattr(self, "dialogs", [])
            self.dialogs.append((app, other))
            keep = float(getattr(self, "dialog_seconds", 0) or 0)

            def closer():
                import time as _t
                _t.sleep(keep)
                h = user32.FindWindowW("#32770", app) if app else None
                if h:
                    user32.PostMessageW(h, 0x0010, 0, 0)   # WM_CLOSE

            if keep:
                import threading
                threading.Thread(target=closer, daemon=True).start()
            return int(shell32.ShellAboutW(args[0] or None, app, other, args[3] or None))
        if fn in ("loadlibraryw", "loadlibrarya", "loadlibraryexw", "loadlibraryexa"):
            # load the DLL for real: its window classes must register in this process
            if not hasattr(self, "_real_libs"):
                self._real_libs = {}
            name = None
            if fn in ("loadlibraryw", "loadlibraryexw"):
                name = self._wstr(vm, args[0]) if args else None
            else:
                name = self._astr(vm, args[0]) if args else None
            if name:
                try:
                    import ctypes as _ct
                    handle = _ct.WinDLL("kernel32").LoadLibraryW(_ct.c_wchar_p(name))
                    if handle:
                        self._real_libs[name.lower()] = handle
                        self._note("LoadLibraryW(%s) -> real %#x" % (name, handle))
                except Exception:
                    pass
            return 0x50000001
        if fn in ("getprocaddress",):
            return 0
        if fn in ("freelibrary", "freelibraryandexitthread"):
            return 1
        if fn in ("rogetactivationfactory", "rogetactivationfactoryex"):
            out = args[2] if len(args) > 2 else 0
            stub = vm.make_stub() if hasattr(vm, "make_stub") else 0
            if out and stub:
                hi.gwrite(vm, out, stub.to_bytes(8, "little"))
            self._note("RoGetActivationFactory -> stub %#x" % stub)
            return 0 if stub else 0x80004005
        if fn in ("windowscreatestring", "windowscreatestringh"):
            src, ln, out = args[0], args[1], args[2]
            buf = hi.g_alloc(16)
            hi.gwrite(vm, buf, (src or 0).to_bytes(8, "little") + int(ln or 0).to_bytes(4, "little"))
            if out:
                hi.gwrite(vm, out, buf.to_bytes(8, "little"))
            return 0
        if fn in ("windowsgetstringrawbuffer",):
            return 0
        if fn in ("windowsdeletestring", "winrtuninitialize", "roinitialize",
                  "roinitializeex"):
            return 0
        if fn in ("cocreateinstance", "cocreateinstanceex", "cogetclassobject"):
            # hand out a guest-side stub object whose vtable entries are
            # synthetic addresses the VM answers (QI/AddRef/Release/E_NOTIMPL)
            if getattr(vm, "fake_calls", None) is None:
                vm.fake_calls = {}
            obj = hi.g_alloc(16)
            vtable = hi.g_alloc(8 * 16)
            names = ["queryinterface", "addref", "release"] + ["m%d" % i for i in range(13)]
            for i, method in enumerate(names):
                addr = 0x7F100000 + (len(vm.fake_calls) + 1) * 8
                vm.fake_calls[addr] = (method,)
                hi.gwrite(vm, vtable + i * 8, addr.to_bytes(8, "little"))
            hi.gwrite(vm, obj, vtable.to_bytes(8, "little"))
            out = args[4] if len(args) > 4 else (args[3] if len(args) > 3 else 0)
            if out:
                hi.gwrite(vm, out, obj.to_bytes(8, "little"))
            self._note("CoCreateInstance -> stub object %#x" % obj)
            return 0
        if fn in ("coinitializeex", "couninitialize", "couninitializeex"):
            return 0
        if fn in ("regopenkeyexw", "regopenkeyexa", "regcreatekeyexw", "regcreatekeyexa"):
            if fn.endswith("w"):
                if len(args) > 7 and args[7]:
                    hi.gwrite(vm, args[7], (0x80000001).to_bytes(8, "little"))
            elif len(args) > 4 and args[4]:
                hi.gwrite(vm, args[4], (0x80000001).to_bytes(8, "little"))
            return 0
        if fn in ("regqueryvalueexw", "regqueryvalueexa"):
            return 2                    # ERROR_FILE_NOT_FOUND -> defaults
        if fn in ("regsetvalueexw", "regsetvalueexa", "regclosekey"):
            return 0
        return None


# ---- explicit signatures: 64-bit handles must never pass through default c_int ----
def _decl(dll, name, args, res):
    try:
        f = getattr(dll, name)
        f.argtypes = args
        f.restype = res
    except Exception:
        pass


_H = ctypes.c_void_p
_B = wintypes.BOOL
for _n in ("ShowWindow", "UpdateWindow", "DestroyWindow", "IsWindow", "SetFocus"):
    _a = [wintypes.HWND, ctypes.c_int] if _n == "ShowWindow" else [wintypes.HWND]
    _decl(user32, _n, _a, wintypes.HWND if _n == "SetFocus" else _B)
_decl(user32, "PostMessageW", [wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM], _B)
_decl(user32, "PostMessageA", [wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM], _B)
_decl(user32, "GetDC", [wintypes.HWND], _H)
_decl(user32, "ReleaseDC", [wintypes.HWND, _H], ctypes.c_int)
_decl(user32, "GetClientRect", [wintypes.HWND, ctypes.c_void_p], _B)
_decl(user32, "SetWindowTextW", [wintypes.HWND, wintypes.LPCWSTR], _B)
_decl(user32, "LoadCursorW", [wintypes.HINSTANCE, ctypes.c_void_p], _H)
_decl(user32, "InvalidateRect", [wintypes.HWND, ctypes.c_void_p, _B], _B)
_decl(user32, "SetWindowLongPtrW", [wintypes.HWND, ctypes.c_int, ctypes.c_longlong], ctypes.c_longlong)
_decl(user32, "GetWindowLongPtrW", [wintypes.HWND, ctypes.c_int], ctypes.c_longlong)
_decl(user32, "SendDlgItemMessageW", [wintypes.HWND, ctypes.c_int, ctypes.c_uint,
                                      wintypes.WPARAM, wintypes.LPARAM], ctypes.c_longlong)
_decl(user32, "DefWindowProcA", [wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM], ctypes.c_longlong)
_decl(user32, "DefWindowProcW", [wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM], ctypes.c_longlong)
_decl(user32, "PeekMessageW", [ctypes.c_void_p, wintypes.HWND, ctypes.c_uint, ctypes.c_uint, ctypes.c_uint], _B)
_decl(user32, "GetMessageW", [ctypes.c_void_p, wintypes.HWND, ctypes.c_uint, ctypes.c_uint], ctypes.c_int)
_decl(user32, "TranslateMessage", [ctypes.c_void_p], _B)
_decl(user32, "DispatchMessageW", [ctypes.c_void_p], ctypes.c_longlong)
_decl(user32, "DispatchMessageA", [ctypes.c_void_p], ctypes.c_longlong)
_decl(user32, "GetDlgItem", [wintypes.HWND, ctypes.c_int], wintypes.HWND)
_decl(user32, "SetDlgItemTextW", [wintypes.HWND, ctypes.c_int, wintypes.LPCWSTR], _B)
_decl(user32, "GetDlgItemTextW", [wintypes.HWND, ctypes.c_int, wintypes.LPWSTR, ctypes.c_int], ctypes.c_uint)
_decl(user32, "GetWindowTextW", [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int], ctypes.c_int)
_decl(user32, "GetWindowTextA", [wintypes.HWND, ctypes.c_char_p, ctypes.c_int], ctypes.c_int)
_decl(user32, "GetWindowThreadProcessId", [wintypes.HWND, ctypes.c_void_p], wintypes.DWORD)
_decl(user32, "PostQuitMessage", [ctypes.c_int], None)
_decl(user32, "CreateDialogIndirectParamW", [wintypes.HINSTANCE, ctypes.c_void_p, wintypes.HWND,
                                             ctypes.c_void_p, wintypes.LPARAM], wintypes.HWND)
_decl(user32, "RegisterClassW", [ctypes.c_void_p], wintypes.ATOM)
_decl(user32, "RegisterClassA", [ctypes.c_void_p], wintypes.ATOM)
_decl(user32, "CreateWindowExW", [ctypes.c_uint, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_uint,
                                  ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                  wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, ctypes.c_void_p],
      wintypes.HWND)
_decl(user32, "CreateWindowExA", [ctypes.c_uint, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint,
                                  ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                  wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, ctypes.c_void_p],
      wintypes.HWND)
_decl(gdi32, "GetStockObject", [ctypes.c_int], _H)
_decl(gdi32, "TextOutW", [_H, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_int], _B)
_decl(gdi32, "TextOutA", [_H, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_int], _B)

# ---- signatures for the patch_win4 group ----
for _fn, _args, _rt in [
    ("FindFirstFileW", [wintypes.LPCWSTR, ctypes.c_void_p], ctypes.c_void_p),
    ("FindFirstFileA", [ctypes.c_char_p, ctypes.c_void_p], ctypes.c_void_p),
    ("FindNextFileW", [ctypes.c_void_p, ctypes.c_void_p], wintypes.BOOL),
    ("FindNextFileA", [ctypes.c_void_p, ctypes.c_void_p], wintypes.BOOL),
    ("FindClose", [ctypes.c_void_p], wintypes.BOOL),
    ("GetLocaleInfoW", [wintypes.DWORD, wintypes.DWORD, wintypes.LPWSTR, ctypes.c_int], ctypes.c_int),
    ("GetThreadLocale", [], wintypes.LCID),
    ("IsValidCodePage", [wintypes.UINT], wintypes.BOOL),
]:
    try:
        _f = getattr(kernel32, _fn)
        _f.argtypes = _args
        _f.restype = _rt
    except Exception:
        pass
for _fn, _args, _rt in [
    ("DrawFocusRect", [ctypes.c_void_p, ctypes.c_void_p], wintypes.BOOL),
    ("GetDpiForSystem", [], ctypes.c_uint),
    ("GetParent", [wintypes.HWND], wintypes.HWND),
    ("IsDialogMessageW", [wintypes.HWND, ctypes.c_void_p], wintypes.BOOL),
    ("MapWindowPoints", [wintypes.HWND, wintypes.HWND, ctypes.c_void_p, wintypes.UINT], ctypes.c_int),
    ("ReleaseCapture", [], wintypes.BOOL),
    ("SystemParametersInfoW", [wintypes.UINT, wintypes.UINT, ctypes.c_void_p, wintypes.UINT], wintypes.BOOL),
]:
    try:
        _f = getattr(user32, _fn)
        _f.argtypes = _args
        _f.restype = _rt
    except Exception:
        pass

_decl(user32, "PostThreadMessageW", [wintypes.DWORD, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM], wintypes.BOOL)
_decl(kernel32, "GetCurrentThreadId", [], wintypes.DWORD)
