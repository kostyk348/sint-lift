"""IR virtual machine: executes lifted code with x86-64 semantics.

Registers are 64-bit with correct sub-register write behaviour (a 32-bit write
zero-extends, a 16/8-bit write preserves the upper bits, ah/ch/dh/bh hit bits
8..15).  Flags are computed exactly for the ops gcc emits; documented gaps are
in ARCHITECTURE.md (shift OF, imul flags are computed but only jcc-relevant
bits are relied upon).

Memory is a flat bytearray at address 0.  The stack lives at STACK_TOP and
grows down; pointer arguments are addresses into the same space, so the VM can
run `sum_array(ptr, n)` without any host trickery.
"""

from . import x86

M64 = (1 << 64) - 1
M128 = (1 << 128) - 1
STACK_TOP = 0x200000
MEM_SIZE = 0x240000
MAX_STEPS = 20_000_000

WIDTH_OF = {n: (p, w, hi) for n, (p, w, hi) in x86.REGINFO.items()}


class VMError(Exception):
    pass


class StepLimit(VMError):
    pass


class VM:
    def __init__(self, module, mem=None, image_base=None, host=None):
        self.mod = module
        self.host = host
        self.image_base = image_base if image_base is not None else (module.meta.get(":image_base", 0) or 0)
        self.regs = {r: 0 for r in x86.GPR64}
        self.flags = {"cf": 0, "zf": 0, "sf": 0, "of": 0, "pf": 0, "af": 0, "df": 0}
        self.mem = mem if mem is not None else bytearray(MEM_SIZE)
        self.steps = 0
        self.calls = []          # (caller, callee) log
        self.unknown_calls = []
        self.depth = 0
        self.depth_limit = 64
        self.max_steps = MAX_STEPS

    # --- registers ---
    def get_reg(self, name, width=None):
        parent, w, hi = WIDTH_OF[name]
        v = self.regs[parent]
        if hi:
            v >>= 8
        if width is None:
            width = w
        if width >= 16:
            return v & M128
        if width == 8:
            return v & M64
        return v & ((1 << (8 * width)) - 1)

    def set_reg(self, name, value):
        parent, w, hi = WIDTH_OF[name]
        if w == 16:
            self.regs[parent] = value & M128
            return
        value &= M64
        if hi:
            cur = self.regs[parent]
            self.regs[parent] = (cur & ~(0xFF << 8)) | ((value & 0xFF) << 8)
            return
        if w == 8:
            self.regs[parent] = value
        elif w == 4:
            self.regs[parent] = value & 0xFFFFFFFF      # zero-extend
        else:
            mask = (1 << (8 * w)) - 1
            cur = self.regs[parent]
            self.regs[parent] = (cur & ~mask) | (value & mask)

    # --- memory ---
    def addr(self, memop):
        _, base, index, scale, disp, _w = memop
        a = disp
        if isinstance(base, list) and base and base[0] == "abs":
            a += base[1]
        elif isinstance(base, str) and base.startswith(":"):
            if base == ":rip":
                raise VMError("unresolved rip-relative operand")
            a += self.regs[WIDTH_OF[base[1:]][0]]
        if isinstance(index, str) and index.startswith(":"):
            a += self.regs[WIDTH_OF[index[1:]][0]] * scale
        return a & M64

    def _off(self, a):
        base = getattr(self, "image_base", 0) or 0
        if base and a >= base:
            return (a - base) % MEM_SIZE
        return a % MEM_SIZE

    def load(self, memop):
        w = memop[5]
        a = self._off(self.addr(memop))
        return int.from_bytes(self.mem[a:a + w], "little")

    def store(self, memop, value):
        w = memop[5]
        a = self._off(self.addr(memop))
        self.mem[a:a + w] = (value & ((1 << (8 * w)) - 1)).to_bytes(w, "little")

    # --- operand helpers ---
    def _is_mem(self, x):
        return isinstance(x, list) and x and x[0] == "m"

    def rd(self, x, width=8):
        if isinstance(x, int):
            return x & M64
        if isinstance(x, str) and x.startswith(":"):
            return self.get_reg(x[1:], width)
        if self._is_mem(x):
            return self.load(x)
        if isinstance(x, list) and x and x[0] == "const":
            return x[1] & M64
        raise VMError("bad operand %r" % (x,))

    def wr(self, x, value):
        if isinstance(x, str) and x.startswith(":"):
            self.set_reg(x[1:], value)
        elif self._is_mem(x):
            self.store(x, value)
        else:
            raise VMError("cannot write %r" % (x,))

    def width_of(self, x):
        if self._is_mem(x):
            return x[5]
        if isinstance(x, str) and x.startswith(":"):
            return WIDTH_OF[x[1:]][1]
        return 8

    # --- flags ---
    def _szp(self, r, w):
        m = (1 << (8 * w)) - 1
        sign = 1 << (8 * w - 1)
        self.flags["zf"] = 1 if (r & m) == 0 else 0
        self.flags["sf"] = 1 if (r & sign) else 0
        self.flags["pf"] = 1 if (bin(r & 0xFF).count("1") % 2 == 0) else 0

    def alu(self, op, a, b, w, carry=0):
        m = (1 << (8 * w)) - 1
        sign = 1 << (8 * w - 1)
        a &= m
        b &= m
        if op in ("adc", "sbb"):
            cf = carry & 1
            if op == "adc":
                full = a + b + cf
                r = full & m
                self.flags["cf"] = 1 if full > m else 0
                self.flags["of"] = 1 if ((a ^ r) & (b ^ r) & sign) else 0
                self.flags["af"] = 1 if ((a ^ b ^ r) & 0x10) else 0
            else:
                full = a - b - cf
                r = full & m
                self.flags["cf"] = 1 if a < b + cf else 0
                self.flags["of"] = 1 if ((a ^ b) & (a ^ r) & sign) else 0
                self.flags["af"] = 1 if ((a ^ b ^ r) & 0x10) else 0
            self._szp(r, w)
            return r
        if op == "add":
            full = a + b
            r = full & m
            self.flags["cf"] = 1 if full > m else 0
            self.flags["of"] = 1 if ((a ^ r) & (b ^ r) & sign) else 0
            self.flags["af"] = 1 if ((a ^ b ^ r) & 0x10) else 0
        elif op == "sub":
            full = a - b
            r = full & m
            self.flags["cf"] = 1 if a < b else 0
            self.flags["of"] = 1 if ((a ^ b) & (a ^ r) & sign) else 0
            self.flags["af"] = 1 if ((a ^ b ^ r) & 0x10) else 0
        elif op == "and":
            r = a & b
            self.flags["cf"] = self.flags["of"] = 0
        elif op == "or":
            r = a | b
            self.flags["cf"] = self.flags["of"] = 0
        elif op == "xor":
            r = a ^ b
            self.flags["cf"] = self.flags["of"] = 0
        else:
            raise VMError("bad alu op %s" % op)
        self._szp(r, w)
        return r

    def cond(self, name):
        if isinstance(name, str) and name.startswith(":"):
            name = name[1:]
        f = self.flags
        return {
            "e": f["zf"] == 1, "ne": f["zf"] == 0,
            "s": f["sf"] == 1, "ns": f["sf"] == 0,
            "o": f["of"] == 1, "no": f["of"] == 0,
            "p": f["pf"] == 1, "np": f["pf"] == 0,
            "a": f["cf"] == 0 and f["zf"] == 0,
            "ae": f["cf"] == 0,
            "b": f["cf"] == 1,
            "be": f["cf"] == 1 or f["zf"] == 1,
            "g": f["zf"] == 0 and f["sf"] == f["of"],
            "ge": f["sf"] == f["of"],
            "l": f["sf"] != f["of"],
            "le": f["zf"] == 1 or f["sf"] != f["of"],
        }[name]

    # --- shifts ---
    def shift(self, op, a, cnt, w):
        bits = 8 * w
        m = (1 << bits) - 1
        cnt &= 0x3F
        if op in ("shl", "shr", "sar") and cnt == 0:
            return a & m
        if op in ("rol", "ror"):
            cnt %= bits
            if cnt == 0:
                return a & m
        a &= m
        if op == "shl":
            r = (a << cnt) & m
            self.flags["cf"] = (a >> (bits - cnt)) & 1
        elif op == "shr":
            r = a >> cnt
            self.flags["cf"] = (a >> (cnt - 1)) & 1
        elif op == "sar":
            sa = a - (1 << bits) if a & (1 << (bits - 1)) else a
            r = (sa >> cnt) & m
            self.flags["cf"] = (sa >> (cnt - 1)) & 1
        elif op == "rol":
            r = ((a << cnt) | (a >> (bits - cnt))) & m
            self.flags["cf"] = r & 1
        elif op == "ror":
            r = ((a >> cnt) | (a << (bits - cnt))) & m
            self.flags["cf"] = (r >> (bits - 1)) & 1
        else:
            raise VMError("bad shift %s" % op)
        self._szp(r, w)
        # OF is only defined for count==1 in x86; we keep the previous value
        return r

    # --- execution ---
    def call(self, name, args):
        if name not in self.mod.funcs:
            if self.host is not None:
                return self.host.call(name, args, self) & M64
            self.unknown_calls.append(name)
            self.regs["rax"] = 0
            return 0
        if self.depth >= self.depth_limit:
            raise VMError("recursion deeper than %d at %s" % (self.depth_limit, name))
        fn = self.mod.funcs[name]
        for reg, val in zip(("rcx", "rdx", "r8", "r9"), args):
            self.set_reg(reg, val)
        self.regs["rsp"] = STACK_TOP - 8      # as if the return address was pushed
        self.regs["rbp"] = 0
        self.depth += 1
        try:
            self._run(fn)
        finally:
            self.depth -= 1
        return self.regs["rax"]

    def _run(self, fn):
        bid = fn.order[0]
        while True:
            b = fn.blocks[bid]
            for op in b.ops:
                self.steps += 1
                if self.steps > self.max_steps:
                    raise StepLimit("step limit %d in %s" % (self.max_steps, fn.name))
                self.exec_op(op, fn)
            if b.term == "ret":
                return
            if b.term == "jmp":
                bid = b.target
            elif b.term == "jcc":
                bid = b.target if self.cond(b.cond) else b.fthrough
            else:
                raise VMError("block %s in %s has no terminator" % (bid, fn.name))

    def exec_op(self, op, fn):
        k = op[0]
        if k == "mov":
            dst = op[1]
            w = self.width_of(dst)
            self.wr(dst, self.rd(op[2], w))
        elif k in ("add", "sub", "and", "or", "xor", "adc", "sbb"):
            dst = op[1]
            w = self.width_of(dst)
            carry = self.flags["cf"] if k in ("adc", "sbb") else 0
            r = self.alu(k, self.rd(dst, w), self.rd(op[2], w), w, carry)
            self.wr(dst, r)
        elif k in ("cmp", "test"):
            w = self.width_of(op[1])
            name = "sub" if k == "cmp" else "and"
            self.alu(name, self.rd(op[1], w), self.rd(op[2], w), w)
        elif k == "lea":
            dst = op[1]
            self.wr(dst, self.addr(op[2]) if self._is_mem(op[2]) else self.rd(op[2]))
        elif k in ("movzx", "movsx", "movsxd"):
            dst, src = op[1], op[2]
            w = self.width_of(dst)
            sw = self.width_of(src)
            v = self.rd(src, sw)
            if k != "movzx":
                sign = 1 << (8 * sw - 1)
                if v & sign:
                    v -= 1 << (8 * sw)
            self.wr(dst, v & M64)
        elif k == "imul":
            dst = op[1]
            w = self.width_of(dst)
            a = self.rd(op[1] if len(op) == 3 else op[2], w)
            b = self.rd(op[2] if len(op) == 3 else op[3], w)
            full = a * b
            self.wr(dst, full)
            m = (1 << (8 * w)) - 1
            r = full & m
            sign = 1 << (8 * w - 1)
            trunc = r - (1 << 8 * w) if r & sign else r
            self.flags["cf"] = self.flags["of"] = 0 if trunc == full else 1
        elif k in ("neg", "not"):
            dst = op[1]
            w = self.width_of(dst)
            a = self.rd(dst, w)
            m = (1 << (8 * w)) - 1
            if k == "not":
                self.wr(dst, (~a) & m)
            else:
                r = (-a) & m
                self.flags["cf"] = 1 if a != 0 else 0
                self.flags["of"] = 1 if a == (1 << (8 * w - 1)) else 0
                self._szp(r, w)
                self.wr(dst, r)
        elif k in ("inc", "dec"):
            dst = op[1]
            w = self.width_of(dst)
            cf = self.flags["cf"]
            r = self.alu("add" if k == "inc" else "sub", self.rd(dst, w), 1, w)
            self.flags["cf"] = cf
            self.wr(dst, r)
        elif k in ("shl", "shr", "sar", "rol", "ror"):
            dst = op[1]
            w = self.width_of(dst)
            cnt = self.rd(op[2]) & 0xFF
            self.wr(dst, self.shift(k, self.rd(dst, w), cnt, w))
        elif k == "cmov":
            cond, dst, src = op[1], op[2], op[3]
            if self.cond(cond):
                self.wr(dst, self.rd(src, self.width_of(dst)))
        elif k == "setcc":
            cond, dst = op[1], op[2]
            self.wr(dst, 1 if self.cond(cond) else 0)
        elif k == "push":
            v = self.rd(op[1])
            self.regs["rsp"] = (self.regs["rsp"] - 8) & M64
            a = self._off(self.regs["rsp"]); self.mem[a:a + 8] = v.to_bytes(8, "little")
        elif k == "pop":
            a = self._off(self.regs["rsp"]); v = int.from_bytes(self.mem[a:a + 8], "little")
            self.regs["rsp"] = (self.regs["rsp"] + 8) & M64
            self.wr(op[1], v)
        elif k == "xchg":
            a, b = op[1], op[2]
            w = self.width_of(a)
            va, vb = self.rd(a, w), self.rd(b, w)
            self.wr(a, vb)
            self.wr(b, va)
        elif k == "call":
            name = op[1]
            args = [self.regs[r] for r in ("rcx", "rdx", "r8", "r9")]
            self.calls.append((fn.name, name))
            keep = {r: self.regs[r] for r in
                    ("rbx", "rbp", "rdi", "rsi", "r12", "r13", "r14", "r15", "rsp")}
            res = self.call(name, args)
            self.regs.update(keep)
            self.regs["rax"] = res
        elif k == "stos":
            w = op[1]
            acc = {1: ":al", 2: ":ax", 4: ":eax", 8: ":rax"}[w]
            val = self.rd(acc, w)
            step = -w if self.flags.get("df") else w
            cnt = self.regs["rcx"] & 0xFFFFFFFFFFFFFFFF
            if cnt > 1_000_000:
                raise VMError("rep stos count too large: %d" % cnt)
            rdi = self.regs["rdi"]
            for _ in range(cnt):
                a = self._off(rdi)
                self.mem[a:a + w] = (val & ((1 << (8 * w)) - 1)).to_bytes(w, "little")
                rdi = (rdi + step) & M64
            self.regs["rdi"] = rdi
            self.regs["rcx"] = 0
        elif k == "cld":
            self.flags["df"] = 0
        elif k == "std":
            self.flags["df"] = 1
        elif k == "clc":
            self.flags["cf"] = 0
        elif k == "stc":
            self.flags["cf"] = 1
        elif k == "cmpxchg":
            dst, src = op[1], op[2]
            w = self.width_of(dst)
            m = (1 << (8 * w)) - 1
            acc = self.rd(":rax" if w == 8 else ":eax", w)
            cur = self.rd(dst, w) & m
            if cur == acc:
                self.flags["zf"] = 1
                self.wr(dst, self.rd(src, w))
            else:
                self.flags["zf"] = 0
                self.wr(":rax" if w == 8 else ":eax", cur)
        elif k == "xadd":
            dst, src = op[1], op[2]
            w = self.width_of(dst)
            m = (1 << (8 * w)) - 1
            old = self.rd(dst, w) & m
            r = self.alu("add", old, self.rd(src, w), w)
            self.wr(src, old)
            self.wr(dst, r)
        elif k in ("bt", "bts", "btr", "btc"):
            dst = op[1]
            w = self.width_of(dst)
            bits = 8 * w
            m = (1 << bits) - 1
            a = self.rd(dst, w)
            idx = self.rd(op[2]) % bits
            bit = (a >> idx) & 1
            self.flags["cf"] = bit
            if k != "bt":
                if k == "bts":
                    a |= 1 << idx
                elif k == "btr":
                    a &= ~(1 << idx)
                else:
                    a ^= 1 << idx
                self.wr(dst, a & m)
        elif k in ("div", "idiv"):
            src = op[1]
            w = self.width_of(src)
            bits = 8 * w
            m = (1 << bits) - 1
            sign = 1 << (bits - 1)
            rax_name = ":rax" if w == 8 else ":eax"
            rdx_name = ":rdx" if w == 8 else ":edx"
            d = self.rd(src, w)
            if d == 0:
                raise VMError("divide by zero in %s" % fn.name)
            a = self.rd(rax_name, w)
            hi = self.rd(rdx_name, w)
            num = (hi << bits) | a
            if k == "idiv":
                if hi & sign:
                    num -= 1 << (2 * bits)
                sd = d - (1 << bits) if d & sign else d
                if sd == 0:
                    raise VMError("divide by zero in %s" % fn.name)
                q = abs(num) // abs(sd)
                if (num < 0) != (sd < 0):
                    q = -q
                r = num - q * sd
            else:
                q, r = divmod(num, d)
            if not (-(1 << (bits - 1)) <= q <= m):
                raise VMError("divide overflow in %s" % fn.name)
            self.wr(rax_name, q & m)
            self.wr(rdx_name, r & m)
        elif k == "imul1":
            src = op[1]
            w = self.width_of(src)
            bits = 8 * w
            m = (1 << bits) - 1
            sign = 1 << (bits - 1)
            a = self.rd(":rax" if w == 8 else ":eax", w)
            if a & sign:
                a -= 1 << bits
            b = self.rd(src, w)
            if b & sign:
                b -= 1 << bits
            full = a * b
            lo = full & m
            hi = (full >> bits) & m
            self.wr(":rax" if w == 8 else ":eax", lo)
            self.wr(":rdx" if w == 8 else ":edx", hi)
            trunc = lo - (1 << bits) if lo & sign else lo
            self.flags["cf"] = self.flags["of"] = 0 if trunc == full else 1
        elif k in ("psrldq", "pslldq"):
            dst = op[1]
            cnt = self.rd(op[2]) & 0xFF
            v = self.regs[dst[1:]]
            if k == "psrldq":
                v = (v >> (8 * cnt)) & M128
            else:
                v = (v << (8 * cnt)) & M128
            self.regs[dst[1:]] = v
        elif k == "mul1":
            src = op[1]
            w = self.width_of(src)
            bits = 8 * w
            a = self.rd(":rax" if w == 8 else ":eax", w)
            b = self.rd(src, w)
            full = a * b
            self.wr(":rax" if w == 8 else ":eax", full & ((1 << bits) - 1))
            self.wr(":rdx" if w == 8 else ":edx", (full >> bits) & ((1 << bits) - 1))
            self.flags["cf"] = self.flags["of"] = 1 if (full >> bits) else 0
        elif k == "mov128":
            self.wr(op[1], self.rd(op[2], 16))
        elif k == "xor128":
            self.wr(op[1], self.rd(op[1], 16) ^ self.rd(op[2], 16))
        elif k in ("movsse", "movq"):
            dst, src = op[1], op[2]
            size = None
            if self._is_mem(dst):
                size = dst[5]
            elif self._is_mem(src):
                size = src[5]
            elif isinstance(dst, str) and dst.startswith(":") and not dst.startswith(":xmm"):
                size = WIDTH_OF[dst[1:]][1]
            elif isinstance(src, str) and src.startswith(":") and not src.startswith(":xmm"):
                size = WIDTH_OF[src[1:]][1]
            if size is None:
                size = 8
            val = self.rd(src, size)
            if isinstance(dst, str) and dst.startswith(":xmm"):
                cur = self.regs[dst[1:]]
                mask = (1 << (8 * size)) - 1
                self.regs[dst[1:]] = (cur & ~mask) | (val & mask)
            else:
                self.wr(dst, val)
        elif k == "cpuid":
            self.regs["rax"] = 0
            self.regs["rbx"] = 0
            self.regs["rcx"] = 0
            self.regs["rdx"] = 0
        elif k == "rdtsc":
            self.regs["rax"] = 0
            self.regs["rdx"] = 0
        elif k == "xgetbv":
            self.regs["rax"] = 0x7   # XCR0: SSE+AVX state enabled (documented stub)
            self.regs["rdx"] = 0
        elif k == "trap":
            raise VMError("int/trap executed in %s" % fn.name)
        elif k == "cdqe":
            v = self.regs["rax"] & 0xFFFFFFFF
            if v & 0x80000000:
                v -= 1 << 32
            self.regs["rax"] = v & M64
        elif k == "cqo":
            v = self.regs["rax"]
            if v & (1 << 63):
                self.regs["rdx"] = M64
            else:
                self.regs["rdx"] = 0
        elif k == "nop":
            pass
        elif k == "ud2":
            raise VMError("ud2 executed in %s" % fn.name)
        else:
            raise VMError("unimplemented IR op %r in %s" % (k, fn.name))
