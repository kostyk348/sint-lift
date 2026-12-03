import io


def patch(path, pairs):
    s = io.open(path, encoding='utf-8').read()
    for a, b in pairs:
        assert a in s, "%s: missing %r" % (path, a[:70])
        s = s.replace(a, b, 1)
    io.open(path, 'w', encoding='utf-8').write(s)
    print("patched", path)


# ---------------- VM: SSE arithmetic + x87 stack ----------------
patch('sintlift/vm.py', [
    ('''from . import x86''', '''import struct as _st
from . import x86'''),
    ('''        self.depth_limit = 64''', '''        self.depth_limit = 64
        self.st = []          # x87 stack, top of stack at the end'''),
])

s = io.open('sintlift/vm.py', encoding='utf-8').read()

helpers = '''
    # --- float helpers ---
    @staticmethod
    def _f32(bits):
        return _st.unpack("<f", _st.pack("<I", bits & 0xFFFFFFFF))[0]

    @staticmethod
    def _f64(bits):
        return _st.unpack("<d", _st.pack("<Q", bits & M64))[0]

    @staticmethod
    def _b32(f):
        return _st.unpack("<I", _st.pack("<f", f))[0]

    @staticmethod
    def _b64(f):
        return _st.unpack("<Q", _st.pack("<d", f))[0]

    def xmm_f(self, op, w):
        """Read a float operand: xmm register, memory or (for cvtsi2ss) a GPR."""
        if self._is_mem(op):
            raw = self.rd(op, w)
        elif isinstance(op, str) and op.startswith(":xmm"):
            raw = self.regs[op[1:]]
        elif isinstance(op, str) and op.startswith(":"):
            raw = self.rd(op, w)
        else:
            raw = op
        return self._f32(raw) if w == 4 else self._f64(raw)

    def xmm_put_f(self, op, value, w):
        bits = self._b32(value) if w == 4 else self._b64(value)
        if isinstance(op, str) and op.startswith(":xmm"):
            cur = self.regs[op[1:]]
            mask = 0xFFFFFFFF if w == 4 else M64
            self.regs[op[1:]] = (cur & ~mask) | (bits & mask)
        else:
            self.wr(op, bits, w)

    # --- x87 (80-bit extended approximated through Python float) ---
    def f80_read(self, addr):
        raw = int.from_bytes(self.mem[self._off(addr):self._off(addr) + 10], "little")
        mant = raw & ((1 << 64) - 1)
        se = (raw >> 64) & 0xFFFF
        sign = -1.0 if se & 0x8000 else 1.0
        exp = se & 0x7FFF
        if exp == 0 and mant == 0:
            return 0.0
        return sign * mant * (2.0 ** (exp - 16383 - 63))

    def f80_write(self, addr, value):
        if value == 0.0:
            raw = 0
        else:
            sign = 0x8000 if value < 0 else 0
            v = abs(value)
            exp = 16383
            while v >= 2.0:
                v /= 2.0
                exp += 1
            while v < 1.0:
                v *= 2.0
                exp -= 1
            mant = int(v * (1 << 63)) & ((1 << 64) - 1)
            raw = mant | ((sign | exp) << 64)
        a = self._off(addr)
        self.mem[a:a + 10] = raw.to_bytes(10, "little")
'''

s = s.replace('''    # --- operand helpers ---''', helpers + '''
    # --- operand helpers ---''', 1)

ops = '''        elif k in ("fadd", "fsub", "fmul", "fdiv", "fmin", "fmax", "fsqrt"):
            w = op[1]
            dst = op[2]
            a = self.xmm_f(dst, w)
            b = self.xmm_f(op[3], w) if len(op) > 3 else 0.0
            if k == "fadd":
                r = a + b
            elif k == "fsub":
                r = a - b
            elif k == "fmul":
                r = a * b
            elif k == "fdiv":
                r = a / b if b != 0 else float("inf") if a > 0 else float("-inf")
            elif k == "fmin":
                r = a if a < b else b
            elif k == "fmax":
                r = a if a > b else b
            else:
                r = a ** 0.5 if a >= 0 else float("nan")
            self.xmm_put_f(dst, r, w)
        elif k == "si2f":
            w = op[1]
            dst, src = op[2], op[3]
            sw = self.width_of(src)
            v = self.rd(src, sw)
            sign = 1 << (8 * sw - 1)
            if v & sign:
                v -= 1 << (8 * sw)
            self.xmm_put_f(dst, float(v), w)
        elif k == "f2si":
            w = op[1]
            dst, src = op[2], op[3]
            f = self.xmm_f(src, w)
            self.wr(dst, int(f) & ((1 << (8 * self.width_of(dst))) - 1))
        elif k in ("f2f64", "f2f32"):
            dst, src = op[2], op[3]
            f = self.xmm_f(src, 4 if k == "f2f64" else 8)
            self.xmm_put_f(dst, f, 8 if k == "f2f64" else 4)
        elif k == "ucomis":
            w = op[1]
            a = self.xmm_f(op[2], w)
            b = self.xmm_f(op[3], w)
            f = self.flags
            if a != a or b != b:
                f["zf"] = f["pf"] = f["cf"] = 1
            else:
                f["zf"] = 1 if a == b else 0
                f["pf"] = 0
                f["cf"] = 1 if a < b else 0
            f["of"] = f["sf"] = f["af"] = 0
        elif k in ("and128", "or128"):
            dst, src = op[1], op[2]
            a = self.rd(dst, 16)
            b = self.rd(src, 16)
            self.wr(dst, (a & b) if k == "and128" else (a | b), 16)
        elif k in ("fld", "fild"):
            w = op[1]
            if k == "fild":
                v = self.rd(op[2], w)
                sign = 1 << (8 * w - 1)
                if v & sign:
                    v -= 1 << (8 * w)
                self.st.append(float(v))
            else:
                if w == 10:
                    self.st.append(self.f80_read(self.addr(op[2])))
                else:
                    self.st.append(self.xmm_f(op[2], w))
        elif k in ("fstp", "fst", "fistp", "fist"):
            w = op[1]
            v = self.st.pop() if k in ("fstp", "fistp") else self.st[-1]
            if k in ("fistp", "fist"):
                self.wr(op[2], int(v) & ((1 << (8 * w)) - 1), w)
            elif w == 10:
                self.f80_write(self.addr(op[2]), v)
            else:
                bits = self._b32(v) if w == 4 else self._b64(v)
                self.wr(op[2], bits, w)
        elif k == "fxch":
            i = op[1]
            self.st[-1], self.st[-1 - i] = self.st[-1 - i], self.st[-1]
        elif k in ("faddp", "fmulp", "fsubp", "fsubrp", "fdivp", "fdivrp"):
            i = op[1]
            a = self.st[-1 - i]
            b = self.st[-1]
            if k == "faddp":
                r = a + b
            elif k == "fmulp":
                r = a * b
            elif k == "fsubp":
                r = a - b
            elif k == "fsubrp":
                r = b - a
            elif k == "fdivp":
                r = a / b if b else float("inf")
            else:
                r = b / a if a else float("inf")
            self.st.pop()
            self.st[-1 - i] = r
        elif k in ("fadd-st", "fmul-st", "fsub-st", "fdiv-st"):
            i = op[1]
            a = self.st[-1]
            b = self.st[-1 - i]
            if k == "fadd-st":
                self.st[-1] = a + b
            elif k == "fmul-st":
                self.st[-1] = a * b
            elif k == "fsub-st":
                self.st[-1] = a - b
            else:
                self.st[-1] = a / b if b else float("inf")
        elif k == "fldz":
            self.st.append(0.0)
        elif k == "fld1":
            self.st.append(1.0)
        elif k == "fchs":
            self.st[-1] = -self.st[-1]
        elif k == "fabs":
            self.st[-1] = abs(self.st[-1])
        elif k == "fsqrt-st":
            self.st[-1] = self.st[-1] ** 0.5
        elif k in ("fcomip", "fucomip"):
            i = op[1]
            a = self.st[-1]
            b = self.st[-1 - i]
            f = self.flags
            f["zf"] = 1 if a == b else 0
            f["cf"] = 1 if a < b else 0
            f["pf"] = 0
            self.st.pop()
        elif k == "fnstsw":
            self.wr(op[1], 0) if op[1] else None
        elif k == "leave":
            self.regs["rsp"] = self.regs["rbp"]
            v = int.from_bytes(self.mem[self._off(self.regs["rsp"]):self._off(self.regs["rsp"]) + 8], "little")
            self.regs["rbp"] = v
            self.regs["rsp"] = (self.regs["rsp"] + 8) & M64
'''

s = s.replace('''        elif k == "cdqe":''', ops + '''        elif k == "cdqe":''', 1)
io.open('sintlift/vm.py', 'w', encoding='utf-8').write(s)
print("vm: SSE + x87 ops added")
