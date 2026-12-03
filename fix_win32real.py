import io

p = "sintlift/win32real.py"
s = io.open(p, encoding="utf-8").read()

# 1) allow construction before the VM exists
s = s.replace(
    '''    def __init__(self, vm, verbose=False):
        self.vm = vm
        self.verbose = verbose
        self.classes = {}          # class atom -> guest wndproc address
        self.hwnds = {}            # real HWND -> guest wndproc address
        self.trampolines = []      # keep callbacks alive
        self.log = []''',
    '''    def __init__(self, vm=None, verbose=False):
        self.vm = vm
        self.verbose = verbose
        self.classes = {}          # class atom -> guest wndproc address
        self.hwnds = {}            # real HWND -> guest wndproc address
        self.trampolines = []      # keep callbacks alive
        self.keep = []             # keep name buffers alive
        self.log = []
        self.paints = 0''')

# 2) attach the VM on first use
s = s.replace(
    '''    def handle(self, fn, hi, vm, args):
        try:''',
    '''    def handle(self, fn, hi, vm, args):
        if self.vm is None:
            self.vm = vm
        try:''')

# 3) correct RegisterClass: both WNDCLASSA and WNDCLASSW share the same layout
old_start = s.index('        if fn in ("registerclassa", "registerclassw"):')
old_end = s.index('        if fn in ("createwindowexa", "createwindowexw"):')
new_reg = '''        if fn in ("registerclassa", "registerclassw"):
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

'''
s = s[:old_start] + new_reg + s[old_end:]

# 4) ANSI window creation needs byte strings
s = s.replace(
    '''                hwnd = user32.CreateWindowExA(ex, cls, title, style, x, y, w, h,
                                              parent or None, menu or None, inst or None, param)''',
    '''                hwnd = user32.CreateWindowExA(ex, (cls or "").encode(),
                                              (title or "").encode(), style, x, y, w, h,
                                              parent or None, menu or None,
                                              inst or None, param)''')

# 5) typo in the invalidate branch
s = s.replace('if fn == "invalidateRrect" or fn == "invalidaterect":',
              'if fn == "invalidaterect":')

io.open(p, "w", encoding="utf-8").write(s)
print("win32real.py updated")
