"""Portable Win32 layer for lifted Windows binaries.

The lifted IR calls imports by name; this module answers them with *portable*
semantics instead of touching the real OS window system.  That is what makes
the lifted program runnable anywhere: the runtime is a replaceable backend,
and the lifted code keeps calling the same names.

Design:

* no real HWND - a fake handle identifies the single emulated window;
* the application's own WndProc (a lifted function) is called back through the
  VM address dispatcher, so the program's real UI code runs;
* a message pump produces WM_CREATE / WM_SIZE / WM_PAINT and finally WM_QUIT,
  so a normal message loop terminates instead of spinning.
"""

import struct

WM_CREATE = 0x0001
WM_DESTROY = 0x0002
WM_SIZE = 0x0005
WM_PAINT = 0x000F
WM_CLOSE = 0x0010
WM_QUIT = 0x0012
WM_NOTIFY = 0x004E
WM_COMMAND = 0x0111

FAKE_HWND = 0x00010001
FAKE_HINSTANCE = 0x00400000
FAKE_HDC = 0x00020002
FAKE_HMENU = 0x00030003

MSG_FMT = "<QIIQQiiI"          # hwnd, msg, pad, wParam, lParam, pt.x, pt.y, time
MSG_SIZE = struct.calcsize(MSG_FMT)


class Win32Portable:
    def __init__(self, verbose=False):
        self.verbose = verbose
        self.wndproc = 0
        self.hwnd = 0
        self.queue = []
        self.sent = 0
        self.quit = False
        self.class_name = b""
        self.window_text = b"sint-lift window"
        self.client = (800, 600)
        self.log = []

    # ---- helpers -------------------------------------------------------
    def _note(self, what):
        if len(self.log) < 200:
            self.log.append(what)

    def _post(self, msg, wp=0, lp=0):
        self.queue.append((msg, wp, lp))

    def _ensure_window(self):
        if not self.hwnd:
            self.hwnd = FAKE_HWND
            self._post(WM_CREATE)
            self._post(WM_SIZE, 0, (self.client[1] << 16) | self.client[0])
            self._post(WM_PAINT)
        return self.hwnd


    def _mui_string(self, vm, res_id):
        import os
        from . import pe as _pemod
        path = getattr(vm, "exe_path", None)
        if not path:
            return None
        try:
            ex = _pemod.PE(path)
        except Exception:
            return None
        block, index = res_id // 16 + 1, res_id % 16
        for c in ex.mui_paths():
            try:
                sat = _pemod.PE(c)
                blob = sat.resource(6, block)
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
    def handle(self, fn, hi, vm, args):
        """Return an int result, or None if this name is not ours."""
        if fn in ("registerwindowmessagew", "registerwindowmessagea"):
            return 0xC001
        if fn in ("getcommandlinew", "getcommandlinea"):
            if not hasattr(self, "_cmdline"):
                text = "notepad.exe".encode("utf-16-le")
                self._cmdline = hi.g_alloc(len(text) + 2)
                hi.gwrite(vm, self._cmdline, text)
            return self._cmdline
        if fn in ("eventregister", "eventsetinformation", "etweventwrite",
                  "coinitializeex", "couninitialize"):
            return 0
        if fn == "initoncebegininitialize":
            key = args[0]
            state = getattr(self, "_init_once", None)
            if state is None:
                state = self._init_once = {}
            done, ctx = state.get(key, (False, 0))
            pending = 0 if done else 1
            if args[2]:
                hi.gwrite(vm, args[2], pending.to_bytes(4, "little"))
            if args[3]:
                hi.gwrite(vm, args[3], ctx.to_bytes(8, "little") if done else bytes(8))
            return 1
        if fn == "initoncecomplete":
            state = getattr(self, "_init_once", None)
            if state is None:
                state = self._init_once = {}
            if args[2]:
                ctx = int.from_bytes(hi.gread(vm, args[2], 8), "little")
                state[args[0]] = (True, ctx)
            return 1
        if fn in ("initoncerinitialize", "initonceexecuteonce"):
            return 1
        if fn in ("cocreateinstance", "cocreateinstanceex", "cogetclassobject",
                  "cocreatefreezethreaded", "cogetobject"):
            out = args[4] if len(args) > 4 else (args[3] if len(args) > 3 else 0)
            if out:
                hi.gwrite(vm, out, (0x70000000).to_bytes(8, "little"))
            return 0
        if fn in ("regcreatekeyexw", "regopenkeyexw", "regopenkeyw", "regcreatekeyw"):
            if fn.endswith("exw") and len(args) > 7 and args[7]:
                hi.gwrite(vm, args[7], (0x80000001).to_bytes(8, "little"))
            elif len(args) > 4 and args[4]:
                hi.gwrite(vm, args[4], (0x80000001).to_bytes(8, "little"))
            return 0
        if fn in ("regqueryvalueexw", "regqueryvaluew"):
            if len(args) > 4 and args[4]:
                hi.gwrite(vm, args[4], b"\x00\x00\x00\x00")        # type
            if len(args) > 5 and args[5]:
                hi.gwrite(vm, args[5], b"\x00\x00\x00\x00")        # size = 0
            return 2        # ERROR_FILE_NOT_FOUND -> the app uses defaults
        if fn in ("regsetvalueexw", "regclosekey", "regflushkey", "regdeletevaluew"):
            return 0
        if fn in ("heapsetinformation", "setprocessdpiaware", "setthreaddpiawarenesscontext",
                  "setprocessdpiawarenesscontext", "getstartupinfo"):
            return 1
        if fn in ("loadlibraryw", "loadlibrarya", "loadlibraryexw", "loadlibraryexa"):
            return 0x50000001
        if fn in ("getprocaddress",):
            return 0
        if fn in ("freelibrary", "freelibraryandexitthread"):
            return 1
        if fn in ("getmodulehandlew", "getmodulehandlea"):
            pe = getattr(vm, "pe", None)
            return pe.image_base if pe is not None else FAKE_HINSTANCE
        if fn in ("initcommoncontrolsex", "initcommoncontrols", "inittaskdialog",
                  "registerclassw", "getuserdefaultuilanguage", "getsystemdefaultuilanguage",
                  "setthreaduilanguage", "getsystemdefaultlangid", "getuserdefaultlangid"):
            return 1
        if fn in ("getmodulefilenamew", "getmodulefilenamea"):
            return 0
        if fn in ("registerclassexw", "registerclassexa"):
            self._register_class(hi, vm, args)
            return 1
        if fn in ("loadstringw", "loadstringa"):
            res_id = int(args[1]) if len(args) > 1 else 0
            buf = int(args[2]) if len(args) > 2 else 0
            cap = int(args[3]) if len(args) > 3 else 0
            txt = self._mui_string(vm, res_id)
            if txt is None:
                return 0
            data = (txt[:cap - 1] if cap else txt).encode("utf-16-le") + b"\x00\x00"
            if buf:
                hi.gwrite(vm, buf, data)
            return len(txt[:cap - 1] if cap else txt)
        if fn in ("registerclassw", "registerclassa"):
            self._register_class(hi, vm, args)
            return 1
        if fn in ("createwindowexw", "createwindowexa", "createwindoww"):
            return self._ensure_window()
        if fn in ("getmessagew", "getmessagea"):
            return self._get_message(hi, vm, args)
        if fn in ("peekmessagew", "peekmessagea"):
            return self._peek_message(hi, vm, args)
        if fn in ("dispatchmessagew", "dispatchmessagea"):
            return self._dispatch(hi, vm, args)
        if fn in ("translatemessage", "updatelayeredwindow"):
            return 1
        if fn in ("defwindowprocw", "defwindowproca"):
            return 0
        if fn in ("postquitmessage", "postmessagew", "sendmessagew", "sendmessagea"):
            if fn == "postquitmessage":
                self.quit = True
            return 1
        if fn == "destroywindow":
            self.hwnd = 0
            return 1
        if fn == "showwindow":
            return 0
        if fn == "updatewindow":
            self._post(WM_PAINT)
            return 1
        if fn in ("getdc", "getwindowdc", "begindrain", "beginpaint"):
            return FAKE_HDC
        if fn in ("releasedc", "endpaint", "enddrain"):
            return 1
        if fn == "getclientrect":
            self._write_rect(hi, vm, args[1], 0, 0, self.client[0], self.client[1])
            return 1
        if fn == "getwindowrect":
            self._write_rect(hi, vm, args[1], 100, 100, 100 + self.client[0], 100 + self.client[1])
            return 1
        if fn in ("getstockobject", "loadcursorw", "loadiconw", "loadcursora"):
            return 0x00040004
        if fn in ("getsystemmetrics",):
            return 96 if args[0] in (4, 5) else 0
        if fn in ("setwindowlongptrw", "setwindowlongw", "setwindowpos"):
            return 0
        if fn in ("getwindowlongptrw", "getwindowlongw"):
            return 0
        if fn in ("setwindowtextw", "setwindowtexta"):
            self._note("SetWindowText")
            return 1
        if fn in ("menu", "getmenu", "setmenu", "createmenu", "appendmenuw", "insertmenuw"):
            return FAKE_HMENU
        if fn in ("checkmenuradiobutton", "checkmenuitem", "enablemenuitem", "deletemenu"):
            return 1
        if fn == "messageboxw":
            self._note("MessageBox: " + str(hi.gread(vm, args[1], 64).decode("utf-16-le", "replace")
                                            if args[1] else ""))
            return 1
        if fn in ("iswindowvisible", "iswindow", "iswindowenabled"):
            return 1
        if fn in ("invalidaterect", "invalidate", "redrawwindow"):
            return 1
        if fn in ("gettickcount",):
            return 1000
        if fn in ("gettickcount64", "getcurrenttime", "getmessagepos"):
            return 1000
        if fn in ("findwindoww", "findwindowa", "getforegroundwindow", "getactivewindow"):
            return self.hwnd or FAKE_HWND
        if fn in ("setforegroundwindow", "setfocus", "setactivewindow", "bringwindowtotop"):
            return 1
        if fn in ("getfocus",):
            return 0
        if fn in ("enddialog",):
            return 0
        if fn in ("iswindowunicode",):
            return 0
        return None

    # ---- pieces --------------------------------------------------------
    def _register_class(self, hi, vm, args):
        if not args:
            return 1
        ptr = args[0]
        try:
            wndproc = struct.unpack_from("<Q", hi.gread(vm, ptr + 8, 8), 0)[0]
        except Exception:
            wndproc = 0
        self.wndproc = wndproc
        self._note("RegisterClassEx: wndproc=%#x" % wndproc)
        return 1

    def _write_rect(self, hi, vm, addr, left, top, right, bottom):
        if addr:
            hi.gwrite(vm, addr, struct.pack("<iiii", left, top, right, bottom))

    def _fill_msg(self, hi, vm, addr, msg, wp, lp):
        if addr:
            hi.gwrite(vm, addr, struct.pack(MSG_FMT, self.hwnd or 0, msg, 0, wp, lp,
                                            10, 10, 1000))

    def _next_message(self):
        if self.quit:
            return None
        if self.queue:
            return self.queue.pop(0)
        # keep the app alive for a bounded number of paints, then quit
        if self.sent < 3:
            self.sent += 1
            return (WM_PAINT, 0, 0)
        self.quit = True
        return None

    def _get_message(self, hi, vm, args):
        nxt = self._next_message()
        if nxt is None:
            return 0                      # WM_QUIT: the loop exits
        msg, wp, lp = nxt
        self._fill_msg(hi, vm, args[0], msg, wp, lp)
        self._note("GetMessage %#x" % msg)
        return 1

    def _peek_message(self, hi, vm, args):
        nxt = self._next_message()
        if nxt is None:
            return 0
        msg, wp, lp = nxt
        self._fill_msg(hi, vm, args[0], msg, wp, lp)
        return 1

    def _dispatch(self, hi, vm, args):
        ptr = args[0]
        if not ptr or not self.wndproc:
            return 0
        raw = hi.gread(vm, ptr, MSG_SIZE)
        hwnd, msg, _pad, wp, lp, _x, _y, _t = struct.unpack(MSG_FMT, raw)
        name = vm.func_at(self.wndproc)
        self._note("Dispatch %s msg=%#x" % (name, msg))
        if name is None:
            return 0
        vm.call(name, [hwnd, msg, wp, lp])
        return 0
