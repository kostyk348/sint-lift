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
            self._note("wndproc msg=%#x -> %#x" % (msg, res & 0xFFFFFFFF))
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
            name = self._guest_proc(vm, guest_addr)
            if name is None:
                return 0
            try:
                return int(vm.call(name, [int(hwnd or 0), int(msg), int(wp), int(lp)]) & 0xFFFFFFFF)
            except Exception as exc:
                self._note("dlgproc fault: %s" % str(exc)[:120])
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
                if name is None:
                    return 0
                res = self.vm.call(name, [gfe, gtm, int(ftype), int(lparam)])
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

    def handle(self, fn, hi, vm, args):
        if self.vm is None:
            self.vm = vm
        try:
            return self._handle(fn, hi, vm, args)
        except Exception as exc:
            self._note("error in %s: %s" % (fn, str(exc)[:120]))
            return 0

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
            wc.hInstance = hinst or None
            wc.hbrBackground = hbr
            name_buf = (ctypes.create_unicode_buffer(cls or "SintLift") if wide
                        else ctypes.create_string_buffer((cls or "SintLift").encode()))
            self.keep.append(name_buf)
            wc.lpszClassName = ctypes.cast(name_buf, ctypes.c_void_p)
            atom = (user32.RegisterClassW(ctypes.byref(wc)) if wide
                    else user32.RegisterClassA(ctypes.byref(wc)))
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
                                              parent or None, menu or None, inst or None, param)
            else:
                hwnd = user32.CreateWindowExA(ex, (cls or "").encode(),
                                              (title or "").encode(), style, x, y, w, h,
                                              parent or None, menu or None,
                                              inst or None, param)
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
            deadline = getattr(self, "deadline", None)
            if deadline is None:
                r = user32.GetMessageW(ctypes.byref(msg), args[1] or None,
                                       args[2], args[3])
            else:
                import time as _time
                r = 0
                while _time.time() < deadline:
                    if user32.PeekMessageW(ctypes.byref(msg), args[1] or None,
                                           args[2], args[3], 1):
                        r = 1
                        break
                    _time.sleep(0.01)
                if r == 0:
                    self._note("pump deadline reached -> WM_QUIT")
            if r > 0 and args[0]:
                buf = (int(getattr(msg, 'hwnd', 0) or 0) & 0xFFFFFFFFFFFFFFFF).to_bytes(8, "little")
                buf += int(getattr(msg, 'message', 0) or 0).to_bytes(4, "little") + b"\x00" * 4
                buf += (int(getattr(msg, 'wParam', 0) or 0) & 0xFFFFFFFFFFFFFFFF).to_bytes(8, "little")
                buf += (int(getattr(msg, 'lParam', 0) or 0) & 0xFFFFFFFFFFFFFFFF).to_bytes(8, "little")
                buf += int(getattr(msg, 'time', 0) or 0).to_bytes(4, "little")
                buf += int(getattr(msg.pt, 'x', 0) or 0).to_bytes(4, "little", signed=True)
                buf += int(getattr(msg.pt, 'y', 0) or 0).to_bytes(4, "little", signed=True)
                hi.gwrite(vm, args[0], buf)
            return r
        if fn in ("dispatchmessagea", "dispatchmessagew"):
            ptr = args[0]
            raw = hi.gread(vm, ptr, 48)
            hwnd = int.from_bytes(raw[0:8], "little")
            msg = int.from_bytes(raw[8:12], "little")
            wp = int.from_bytes(raw[16:24], "little")
            lp = int.from_bytes(raw[24:32], "little")
            guest = self.hwnds.get(hwnd) or next(iter(self.classes.values()), 0)
            if not guest:
                return 0
            name = self._guest_wndproc(vm, guest)
            if name is None:
                return 0
            res = vm.call(name, [hwnd, msg, wp, lp])
            self._note("Dispatch msg=%#x -> %#x" % (msg, res & 0xFFFFFFFF))
            return res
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
            hwnd = user32.CreateDialogIndirectParamW(args[0] or None,
                                                     ctypes.cast(buf, ctypes.c_void_p),
                                                     args[2] or None, cb, args[4] if len(args) > 4 else 0)
            self.dlg_windows = getattr(self, "dlg_windows", [])
            if hwnd:
                self.dlg_windows.append(int(hwnd))
                self.hwnds[int(hwnd)] = dlgproc
            self._note("CreateDialogIndirectParamW -> %#x (err=%d)" % (int(hwnd or 0), ctypes.get_last_error()))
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
        if fn in ("sendmessagew",):
            hwnd, msg, wp, lp = args[0], args[1], args[2], args[3]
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
