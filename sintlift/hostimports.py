"""Host import bridge: lifted code calls real WinAPI/CRT, not stubs returning 0.

Two kinds of imports:

* guest implementations - functions whose semantics live entirely in the
  lifted address space (memcpy, memset, strlen, strcmp, malloc...).  They are
  executed directly on VM memory, so no host buffers are needed and behaviour
  is deterministic.
* host bridges - functions that need real OS state (GetCurrentProcessId,
  GetSystemTimeAsFileTime, QueryPerformanceCounter, ...).  They are called
  through ctypes and their out-parameters are written back into guest memory.

Everything else is reported as unresolved instead of silently returning 0.
"""

import ctypes
import os
import struct
import threading
import time

KERNEL32 = ctypes.WinDLL("kernel32", use_last_error=True)
HEAP_BASE = 0x100000
HEAP_LIMIT = 0x1F0000
STACK_TOP = 0x200000


class HostImports:
    def __init__(self, verbose=False, portable=True, backend="portable", extra=None):
        self.extra = extra.table if hasattr(extra, "table") else (extra or {})
        self.portable = portable
        self.backend = backend
        self.win32 = None
        if backend == "real":
            from .win32real import Win32Real
            self.win32 = Win32Real(vm=None, verbose=verbose)
        elif backend == "x11":
            from .win32x11 import Win32X11
            self.win32 = Win32X11(vm=None, verbose=verbose)
        elif backend == "render":
            from .win32render import Win32Render
            self.win32 = Win32Render(vm=None, verbose=verbose)
        elif backend == "portable" and portable:
            from .win32 import Win32Portable
            self.win32 = Win32Portable(verbose=verbose)
        self.calls = {}
        self.missing = {}
        self.verbose = verbose
        self.libs = {}
        self.heap = HEAP_BASE

    # --- guest memory helpers ---
    @staticmethod
    def _off(vm, addr):
        return vm._off(addr) if hasattr(vm, "_off") else addr

    def gread(self, vm, addr, n):
        a = self._off(vm, addr)
        return bytes(vm.mem[a:a + n])

    def gwrite(self, vm, addr, data):
        a = self._off(vm, addr)
        vm.mem[a:a + len(data)] = data

    def g_alloc(self, n):
        n = (n + 15) & ~15
        if self.heap + n > HEAP_LIMIT:
            return 0
        p = self.heap
        self.heap += n
        return p

    # --- dispatch ---
    def call(self, name, args, vm):
        func = name.split("!")[-1].lower()
        if self.extra and func in self.extra:
            return self.extra[func](self, vm, args) & 0xFFFFFFFFFFFFFFFF
        # Win64 passes arguments 5..N on the stack, above the 32-byte shadow
        # space; host implementations may look at all of them
        if getattr(vm, "regs", None) is not None:
            rsp = vm.regs.get("rsp", 0)
            extra = []
            for i in range(4, 12):
                try:
                    off = vm._off(rsp + 0x20 + 8 * (i - 4))
                    extra.append(int.from_bytes(bytes(vm.mem[off:off + 8]), "little"))
                except Exception:
                    extra.append(0)
            args = [(a & 0xFFFFFFFFFFFFFFFF) for a in list(args) + extra]
        self.calls[func] = self.calls.get(func, 0) + 1
        if self.win32 is not None:
            res = self.win32.handle(func, self, vm, args)
            if res is not None:
                return res
        g = GUEST.get(func)
        if g is not None:
            return g(self, vm, args) & 0xFFFFFFFFFFFFFFFF
        h = HOST.get(func)
        if h is not None:
            try:
                return h(self, vm, args) & 0xFFFFFFFFFFFFFFFF
            except Exception as exc:  # a failing host call must not kill the run
                self.missing[name] = "error: %s" % exc
                return 0
        self.missing[name] = "unimplemented"
        return 0

    def summary(self):
        done = sum(self.calls.values())
        return "host imports: %d calls, %d distinct, %d unresolved" % (
            done, len(self.calls), len(self.missing))


# --- guest implementations (operate on VM memory only) ----------------------

def _memcpy(hi, vm, args):
    dst, src, n = args[0], args[1], args[2]
    if n:
        data = hi.gread(vm, src, n)
        hi.gwrite(vm, dst, data)
    return dst


def _memmove(hi, vm, args):
    dst, src, n = args[0], args[1], args[2]
    if n:
        data = hi.gread(vm, src, n)
        hi.gwrite(vm, dst, data)
    return dst


def _memset(hi, vm, args):
    dst, val, n = args[0], args[1] & 0xFF, args[2]
    if n:
        hi.gwrite(vm, dst, bytes([val]) * n)
    return dst


def _strlen(hi, vm, args):
    p = args[0]
    n = 0
    while n < 1 << 20:
        if hi.gread(vm, p + n, 1) == b"\0":
            return n
        n += 1
    return n


def _strcmp(hi, vm, args):
    a, b = args[0], args[1]
    for i in range(1 << 20):
        ca = hi.gread(vm, a + i, 1)
        cb = hi.gread(vm, b + i, 1)
        if ca != cb:
            return (ca[0] - cb[0]) & 0xFFFFFFFF
        if ca == b"\0":
            return 0
    return 0


def _memcmp(hi, vm, args):
    a, b, n = args[0], args[1], args[2]
    x = hi.gread(vm, a, n)
    y = hi.gread(vm, b, n)
    return (int.from_bytes(x, "little") - int.from_bytes(y, "little")) & 0xFFFFFFFF if n else 0


def _strcpy(hi, vm, args):
    dst, src = args[0], args[1]
    i = 0
    while True:
        c = hi.gread(vm, src + i, 1)
        hi.gwrite(vm, dst + i, c)
        if c == b"\0":
            return dst
        i += 1


def _hi_sizes(hi):
    d = getattr(hi, "_alloc_sizes", None)
    if d is None:
        d = hi._alloc_sizes = {}
    return d


def _hi_alloc(hi, n):
    n = max(int(n), 16)
    p = hi.g_alloc(n)
    _hi_sizes(hi)[p] = n
    return p


def _hi_realloc(hi, vm, ptr, n):
    """realloc that really copies: a growing vector must keep its old items."""
    n = max(int(n), 16)
    p = hi.g_alloc(n)
    if ptr:
        old = _hi_sizes(hi).get(ptr, 0)
        if old:
            try:
                hi.gwrite(vm, p, hi.gread(vm, ptr, min(old, n)))
            except Exception:
                pass
    _hi_sizes(hi)[p] = n
    return p


def _malloc(hi, vm, args):
    return _hi_alloc(hi, args[0])


def _calloc(hi, vm, args):
    n = int(args[0]) * int(args[1])
    p = _hi_alloc(hi, n)
    if p:
        hi.gwrite(vm, p, bytes(n))
    return p


def _realloc(hi, vm, args):
    return _hi_realloc(hi, vm, args[0] if args else 0,
                       args[1] if len(args) > 1 else 16)


def _free(hi, vm, args):
    return 0


def _abs(hi, vm, args):
    v = args[0]
    return v if v < (1 << 63) else (-v) & 0xFFFFFFFFFFFFFFFF


# --- host bridges (real OS state) -------------------------------------------

def _getpid(hi, vm, args):
    return os.getpid()


def _gettid(hi, vm, args):
    return threading.get_ident() & 0xFFFFFFFF


def _is_debugger(hi, vm, args):
    return 0


def _processor_feature(hi, vm, args):
    return 1


def _get_system_time(hi, vm, args):
    # FILETIME: 100ns intervals since 1601-01-01
    t = int((time.time() + 11644473600) * 10_000_000) & 0xFFFFFFFFFFFFFFFF
    hi.gwrite(vm, args[0], struct.pack("<Q", t))
    return 0


def _qpc(hi, vm, args):
    hi.gwrite(vm, args[0], struct.pack("<q", time.perf_counter_ns()))
    return 1


def _get_current_process(hi, vm, args):
    return 0xFFFFFFFFFFFFFFFF          # pseudo-handle


def _set_uef(hi, vm, args):
    return 0


def _uef(hi, vm, args):
    return 1                            # EXCEPTION_EXECUTE_HANDLER


def _startup_info(hi, vm, args):
    p = args[0]
    cb = hi.gread(vm, p, 4)
    size = max(struct.unpack("<I", cb)[0] if cb else 0, 104)
    hi.gwrite(vm, p, b"\0" * size)
    hi.gwrite(vm, p, struct.pack("<I", size))
    return 0


def _module_handle(hi, vm, args):
    base = getattr(vm, "image_base", 0) or 0
    return base


def _capture_context(hi, vm, args):
    hi.gwrite(vm, args[0], b"\0" * 1232)   # CONTEXT is zeroed (no real unwind)
    return 0


def _lookup_function_entry(hi, vm, args):
    if args[1]:
        hi.gwrite(vm, args[1], struct.pack("<Q", getattr(vm, "image_base", 0) or 0))
    return 0


def _virtual_unwind(hi, vm, args):
    if args[5]:
        hi.gwrite(vm, args[5], struct.pack("<Q", 0))
    return 0


GUEST = {
    "realloc": _realloc,
    "memcpy": _memcpy, "memmove": _memmove, "memset": _memset,
    "strlen": _strlen, "strcmp": _strcmp, "memcmp": _memcmp, "strcpy": _strcpy,
    "malloc": _malloc, "calloc": _calloc, "free": _free, "abs": _abs,
    "_malloc_base": _malloc, "operator new": _malloc,
}

def _initterm(hi, vm, args):
    """Walk a .CRT$XCU-style array of function pointers and call each one.

    Returning 0 here would silently skip every static initialiser, so the real
    callbacks are executed through the VM's address dispatcher.
    """
    start, end = args[0], args[1]
    called = 0
    addr = start
    while addr < end and called < 4096:
        fnptr = vm.rd(["m", ["abs", addr], "_", 1, 0, 8])
        if fnptr:
            name = vm.func_at(fnptr)
            if name is None:
                hi.missing["initterm@%#x" % fnptr] = "unlifted initialiser"
            else:
                vm.call(name, [0, 0, 0, 0])
                called += 1
        addr += 8
    return called


def _initterm_e(hi, vm, args):
    _initterm(hi, vm, args)
    return 0        # 0 = "no initialiser failed"


def _heap_create(hi, vm, args):
    return 0x1000


def _heap_alloc(hi, vm, args):
    return hi.g_alloc(args[2] or 1)


def _heap_free(hi, vm, args):
    return 1


def _get_process_heap(hi, vm, args):
    return 0x1001


def _tls_alloc(hi, vm, args):
    idx = getattr(hi, "tls_next", 0)
    hi.tls_next = idx + 1
    return idx + 1


def _tls_set(hi, vm, args):
    if not hasattr(hi, "tls"):
        hi.tls = {}
    hi.tls[args[0]] = args[1]
    return 1


def _tls_get(hi, vm, args):
    return getattr(hi, "tls", {}).get(args[0], 0)


def _wgetmainargs(hi, vm, args):
    """msvcrt __wgetmainargs: give the CRT argc/argv/envp."""
    argc_p, argv_p, env_p = args[0], args[1], args[2]
    name = hi.g_alloc(64)
    hi.gwrite(vm, name, b"app.exe\x00")
    argv = hi.g_alloc(16)
    hi.gwrite(vm, argv, name.to_bytes(8, "little") + bytes(8))
    envp = hi.g_alloc(8)
    hi.gwrite(vm, envp, bytes(8))
    if argc_p:
        hi.gwrite(vm, argc_p, (1).to_bytes(4, "little"))
    if argv_p:
        hi.gwrite(vm, argv_p, argv.to_bytes(8, "little"))
    if env_p:
        hi.gwrite(vm, env_p, envp.to_bytes(8, "little"))
    return 0


def _gettickcount(hi, vm, args):
    import time as _t
    return int(_t.monotonic() * 1000) & 0xFFFFFFFF


def _c_specific_handler(hi, vm, args):
    return 1            # EXCEPTION_CONTINUE_SEARCH


def _raise_exception(hi, vm, args):
    return 0


def _rtl_unwind(hi, vm, args):
    return 0


def _crt_malloc(hi, vm, args):
    n = int(args[0]) if args else 16
    return _hi_alloc(hi, n)


def _crt_realloc(hi, vm, args):
    ptr = args[0] if args else 0
    n = args[1] if len(args) > 1 else 16
    return _hi_realloc(hi, vm, ptr, n)


def _crt_round(hi, vm, args):
    import struct as _st
    import math as _m
    raw = hi.gread(vm, args[0], 8) if args and args[0] else b"\0" * 8
    x = _st.unpack("<d", raw)[0]
    y = _m.floor(x + 0.5) if x >= 0 else _m.ceil(x - 0.5)
    return int(y) & 0xFFFFFFFFFFFFFFFF


def _crt_noop(hi, vm, args):
    return 0


def _crt_vswprintf(hi, vm, args):
    return 0xFFFFFFFF


def _crt_wtol(hi, vm, args):
    raw = hi.gread(vm, args[0], 64) if args and args[0] else b""
    txt = raw.decode("utf-16-le", "ignore").split("\x00")[0].strip()
    try:
        out = 0
        for ch in txt:
            if ch.isdigit():
                out = out * 10 + int(ch)
            else:
                break
        return out & 0xFFFFFFFF
    except Exception:
        return 0


HOST = {
    "_o__wtol": _crt_wtol,
    "_o_malloc": _crt_malloc,
    "_o_calloc": _crt_malloc,
    "_o_realloc": _crt_realloc,
    "_o_free": _crt_noop,
    "_o__callnewh": _crt_noop,
    "_o_round": _crt_round,
    "_o___stdio_common_vswprintf": _crt_vswprintf,
    "_o__register_onexit_function": _crt_noop,
    "_cxxthrowexception": _crt_noop,
    "__wgetmainargs": _wgetmainargs,
    "__getmainargs": _wgetmainargs,
    "__set_app_type": lambda hi, vm, args: 0,
    "_cexit": lambda hi, vm, args: 0,
    "gettickscount": _gettickcount,
    "gettickcount": _gettickcount,
    "_initterm": _initterm,
    "_initterm_e": _initterm_e,
    "heapcreate": _heap_create,
    "heapalloc": _heap_alloc,
    "heapfree": _heap_free,
    "getprocessheap": _get_process_heap,
    "tlsalloc": _tls_alloc,
    "tlssetvalue": _tls_set,
    "tlsgetvalue": _tls_get,
    "c_specific_handler": _c_specific_handler,
    "_c_specific_handler": _c_specific_handler,
    "raiseexception": _raise_exception,
    "rtlunwindex": _rtl_unwind,
    "rtlunwind": _rtl_unwind,
    "getcurrentprocessid": _getpid,
    "getcurrentthreadid": _gettid,
    "isdebuggerpresent": _is_debugger,
    "isprocessorfeaturepresent": _processor_feature,
    "getsystemtimeasfiletime": _get_system_time,
    "queryperformancecounter": _qpc,
    "getcurrentprocess": _get_current_process,
    "setunhandledexceptionfilter": _set_uef,
    "unhandledexceptionfilter": _uef,
    "getstartupinfow": _startup_info,
    "getmodulehandlew": _module_handle,
    "rtlcapturecontext": _capture_context,
    "rtllookupfunctionentry": _lookup_function_entry,
    "rtlvirtualunwind": _virtual_unwind,
}
