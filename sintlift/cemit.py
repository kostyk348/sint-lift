"""IR -> C emitter.

The generated C is a plain, self-contained translation of the IR: registers are
uint64_t locals, flags live in a FL struct, memory is one static array, blocks
become labels + goto.  No cleverness, because this file is also the hot-reload
payload: the AI edits IR text, we re-emit this C, rebuild a DLL and swap it in a
running process.

Exports (for ctypes / hot reload):
    int  sl_count(void);
    const char* sl_name(int i);
    uint64_t sl_call(int i, uint64_t, uint64_t, uint64_t, uint64_t);
    void sl_mem_reset(void);
"""

from . import ir as irmod

PRELUDE = r"""/* generated from s-expression IR by sint-lift cemit.py */
#include <stdint.h>
#include <string.h>
#include <math.h>

#define MEMSZ 0x240000u
#define STACK_TOP 0x200000ull

#ifdef _WIN32
#define SL_EXPORT __declspec(dllexport)
#else
#define SL_EXPORT __attribute__((visibility("default")))
#endif

static uint8_t MEM[MEMSZ];

#ifndef IMAGE_BASE
#define IMAGE_BASE 0ull
#endif
static inline size_t sl_off(uint64_t a) {
  return (a >= IMAGE_BASE) ? (size_t)((a - IMAGE_BASE) % MEMSZ) : (size_t)(a % MEMSZ);
}

typedef struct { int cf, zf, sf, of, pf, af, df; } FL;

static inline void sl_teb_init(void) {
  uint64_t top = 0x2000000ull, lim = top - 0x100000, self = 0x8000ull, peb = 0x9000ull;
  memcpy(MEM + sl_off(0x8008), &top, 8);
  memcpy(MEM + sl_off(0x8010), &lim, 8);
  memcpy(MEM + sl_off(0x8030), &self, 8);
  memcpy(MEM + sl_off(0x8060), &peb, 8);
}

static inline unsigned __int128 sl_packcvt_2_4_8_i(uint64_t s) {
  int32_t a[2]; memcpy(a, &s, 8);
  double d[2] = {(double)a[0], (double)a[1]};
  unsigned __int128 v = 0; memcpy(&v, d, 16); return v;
}
static inline unsigned __int128 sl_packcvt_2_4_8_f(uint64_t s) {
  float f[2]; memcpy(f, &s, 8);
  double d[2] = {(double)f[0], (double)f[1]};
  unsigned __int128 v = 0; memcpy(&v, d, 16); return v;
}
static inline unsigned __int128 sl_packcvt_4_4_4_i(unsigned __int128 s) {
  int32_t a[4]; memcpy(a, &s, 16);
  float f[4] = {(float)a[0], (float)a[1], (float)a[2], (float)a[3]};
  unsigned __int128 v = 0; memcpy(&v, f, 16); return v;
}
static inline unsigned __int128 sl_packcvt_2_8_4_f(unsigned __int128 s) {
  double d[2]; memcpy(d, &s, 16);
  int32_t a[2] = {(int32_t)d[0], (int32_t)d[1]};
  unsigned __int128 v = 0; memcpy(&v, a, 8); return v;
}
static inline unsigned __int128 sl_packcvt_4_4_4_f(unsigned __int128 s) {
  float f[4]; memcpy(f, &s, 16);
  int32_t a[4] = {(int32_t)f[0], (int32_t)f[1], (int32_t)f[2], (int32_t)f[3]};
  unsigned __int128 v = 0; memcpy(&v, a, 16); return v;
}

static inline uint64_t msk(unsigned w) {
  return w == 8 ? ~0ull : (w == 4 ? 0xFFFFFFFFull : (w == 2 ? 0xFFFFull : 0xFFull));
}
static inline uint64_t wrd(uint64_t r, unsigned w) { return r & msk(w); }
static inline void wwr(uint64_t *r, uint64_t v, unsigned w) {
  if (w == 8) *r = v;
  else if (w == 4) *r = (uint32_t)v;          /* 32-bit write zero-extends */
  else if (w == 2) *r = (*r & ~0xFFFFull) | (v & 0xFFFF);
  else *r = (*r & ~0xFFull) | (v & 0xFF);
}
static inline float f32_of(unsigned __int128 v) {
  float f; uint32_t b = (uint32_t)v; memcpy(&f, &b, 4); return f;
}
static inline double f64_of(unsigned __int128 v) {
  double d; uint64_t b = (uint64_t)v; memcpy(&d, &b, 8); return d;
}
static inline void f32_set(unsigned __int128 *v, float f) {
  uint32_t b; memcpy(&b, &f, 4);
  *v = (*v & ~(unsigned __int128)0xFFFFFFFFu) | b;
}
static inline void f64_set(unsigned __int128 *v, double d) {
  uint64_t b; memcpy(&b, &d, 8);
  *v = (*v & ~(unsigned __int128)0xFFFFFFFFFFFFFFFFull) | b;
}
static inline float ldf32(uint64_t a) {
  float f; memcpy(&f, MEM + sl_off(a), 4); return f;
}
static inline double ldf64(uint64_t a) {
  double d; memcpy(&d, MEM + sl_off(a), 8); return d;
}
#define ST0     (ST[TOP - 1])
#define STN(i)  (ST[TOP - 1 - (i)])
#define FPUSH(v) (ST[TOP++] = (v))
#define FPOP()   (ST[--TOP])
static inline unsigned __int128 ldm128(uint64_t a) {
  unsigned __int128 v; memcpy(&v, MEM + sl_off(a), 16); return v;
}
static inline void stm128(uint64_t a, unsigned __int128 v) {
  memcpy(MEM + sl_off(a), &v, 16);
}
static inline void sl_div(uint64_t hi, uint64_t lo, uint64_t d, int w, uint64_t *q, uint64_t *r) {
  if (w == 8) { unsigned __int128 n = ((unsigned __int128)hi << 64) | lo;
                *q = (uint64_t)(n / d); *r = (uint64_t)(n % d); }
  else { uint64_t n = ((uint64_t)(hi & 0xFFFFFFFFu) << 32) | (lo & 0xFFFFFFFFu);
         *q = (uint32_t)(n / d); *r = (uint32_t)(n % d); }
}
static inline void sl_idiv(int64_t hi, int64_t lo, int64_t d, int w, uint64_t *q, uint64_t *r) {
  if (w == 8) { __int128 n = ((__int128)hi << 64) | (uint64_t)lo;
                *q = (uint64_t)(n / d); *r = (uint64_t)(n % d); }
  else { int64_t n = ((int64_t)(int32_t)hi << 32) | (uint32_t)lo;
         *q = (uint32_t)(n / (int64_t)(int32_t)d); *r = (uint32_t)(n % (int64_t)(int32_t)d); }
}
static inline void sl_xmm_write(unsigned __int128 *x, uint64_t v, unsigned size) {
  unsigned __int128 m = (size == 8) ? (unsigned __int128)0xFFFFFFFFFFFFFFFFull
                                    : (unsigned __int128)0xFFFFFFFFull;
  *x = (*x & ~m) | ((unsigned __int128)v & m);
}
static inline uint64_t ldm(uint64_t a, unsigned w) {
  uint64_t v = 0; memcpy(&v, MEM + sl_off(a), w); return v;
}
static inline void stm(uint64_t a, uint64_t v, unsigned w) {
  memcpy(MEM + sl_off(a), &v, w);
}

static inline uint64_t alu(int op, uint64_t a, uint64_t b, unsigned w, FL *f) {
  uint64_t m = msk(w); int bits = (int)w * 8;
  uint64_t sign = 1ull << (bits - 1);
  uint64_t r;
  a &= m; b &= m;
  switch (op) {
    case 0: { unsigned __int128 t = (unsigned __int128)a + b;
              r = (uint64_t)t & m; f->cf = (t >> bits) != 0;
              f->of = ((a ^ r) & (b ^ r) & sign) != 0;
              f->af = ((a ^ b ^ r) & 0x10) != 0; break; }
    case 1: { r = (a - b) & m; f->cf = a < b;
              f->of = ((a ^ b) & (a ^ r) & sign) != 0;
              f->af = ((a ^ b ^ r) & 0x10) != 0; break; }
    case 2: r = a & b; f->cf = f->of = 0; break;
    case 3: r = a | b; f->cf = f->of = 0; break;
    default: r = a ^ b; f->cf = f->of = 0; break;
  }
  f->zf = (r & m) == 0;
  f->sf = (r & sign) != 0;
  f->pf = __builtin_parity(r & 0xFF) ? 0 : 1;
  return r;
}

static inline uint64_t alu_carry(int op, uint64_t a, uint64_t b, int cin, unsigned w, FL *f) {
  uint64_t m = msk(w); int bits = (int)w * 8;
  uint64_t sign = 1ull << (bits - 1);
  a &= m; b &= m;
  uint64_t r;
  if (op == 0) {                       /* adc */
    unsigned __int128 t = (unsigned __int128)a + b + (unsigned)cin;
    r = (uint64_t)t & m;
    f->cf = (t >> bits) != 0;
    f->of = ((a ^ r) & (b ^ r) & sign) != 0;
    f->af = ((a ^ b ^ r) & 0x10) != 0;
  } else {                             /* sbb */
    unsigned __int128 t = (unsigned __int128)a - b - (unsigned)cin;
    r = (uint64_t)t & m;
    f->cf = ((unsigned __int128)a < (unsigned __int128)b + (unsigned)cin);
    f->of = ((a ^ b) & (a ^ r) & sign) != 0;
    f->af = ((a ^ b ^ r) & 0x10) != 0;
  }
  f->zf = (r & m) == 0;
  f->sf = (r & sign) != 0;
  f->pf = __builtin_parity(r & 0xFF) ? 0 : 1;
  return r;
}

static inline uint64_t shf(int op, uint64_t a, uint64_t cnt, unsigned w, FL *f) {
  int bits = (int)w * 8; uint64_t m = msk(w);
  cnt &= 0x3F;
  a &= m;
  if (op < 3 && cnt == 0) return a;
  if (op >= 3) { cnt %= (unsigned)bits; if (!cnt) return a; }
  uint64_t r;
  switch (op) {
    case 0: r = (a << cnt) & m; f->cf = (cnt <= (unsigned)bits) ? ((a >> (bits - cnt)) & 1) : 0; break;
    case 1: r = a >> cnt; f->cf = (a >> (cnt - 1)) & 1; break;
    case 2: { int64_t sa = (int64_t)(a << (64 - bits)) >> (64 - bits);
              r = ((uint64_t)sa >> cnt) & m; f->cf = (sa >> (cnt - 1)) & 1; break; }
    case 3: r = ((a << cnt) | (a >> (bits - cnt))) & m; f->cf = r & 1; break;
    default: r = ((a >> cnt) | (a << (bits - cnt))) & m; f->cf = (r >> (bits - 1)) & 1; break;
  }
  f->zf = (r & m) == 0;
  f->sf = (r & (1ull << (bits - 1))) != 0;
  f->pf = __builtin_parity(r & 0xFF) ? 0 : 1;
  return r;
}

static inline int cc(int c, const FL *f) {
  switch (c) {
    case 0: return f->zf;   case 1: return !f->zf;
    case 2: return f->sf;   case 3: return !f->sf;
    case 4: return f->of;   case 5: return !f->of;
    case 6: return f->pf;   case 7: return !f->pf;
    case 8: return !f->cf && !f->zf;
    case 9: return !f->cf;  case 10: return f->cf;
    case 11: return f->cf || f->zf;
    case 12: return !f->zf && f->sf == f->of;
    case 13: return f->sf == f->of;
    case 14: return f->sf != f->of;
    default: return f->zf || f->sf != f->of;
  }
}

#define ALU_ADD 0
#define ALU_SUB 1
#define ALU_AND 2
#define ALU_OR  3
#define ALU_XOR 4
"""

COND_CODE = {"e": 0, "ne": 1, "s": 2, "ns": 3, "o": 4, "no": 5, "p": 6, "np": 7,
             "a": 8, "ae": 9, "b": 10, "be": 11, "g": 12, "ge": 13, "l": 14, "le": 15}

SHIFT_CODE = {"shl": 0, "shr": 1, "sar": 2, "rol": 3, "ror": 4}
ALU_CODE = {"add": "ALU_ADD", "sub": "ALU_SUB", "and": "ALU_AND",
            "or": "ALU_OR", "xor": "ALU_XOR"}

REGS = ["rax", "rbx", "rcx", "rdx", "rsi", "rdi", "rbp", "rsp",
        "r8", "r9", "r10", "r11", "r12", "r13", "r14", "r15"]

from .x86 import REGINFO   # noqa: E402


class CEmitError(Exception):
    pass


def cname(name):
    out = "".join(c if c.isalnum() else "_" for c in name)
    if not out or out[0].isdigit():
        out = "f_" + out
    return "f_" + out


def width_of(x):
    if isinstance(x, list) and x and x[0] == "m":
        return x[5]
    if isinstance(x, str) and x.startswith(":"):
        nm = x[1:]
        if nm not in REGINFO:
            raise CEmitError("unknown register %r" % nm)
        return REGINFO[nm][1]
    return 8


def addr_expr(memop):
    _, base, index, scale, disp, _w = memop
    parts = []
    if isinstance(base, list) and base and base[0] == "abs":
        parts.append("0x%xull" % (base[1] & ((1 << 64) - 1)))
    elif isinstance(base, str) and base.startswith(":"):
        if base == ":rip":
            raise CEmitError("unresolved rip-relative operand")
        parts.append(base[1:])
    if isinstance(index, str) and index.startswith(":"):
        parts.append("%s*%d" % (index[1:], scale))
    if disp or not parts:
        parts.append("%d" % disp if disp < 0 else ("%d" % disp if not parts else "+%d" % disp))
    return "(" + " + ".join(parts) + ")"


def rd(op, w=None):
    if w is None:
        w = width_of(op)
    if w == 16:
        if isinstance(op, str) and op.startswith(":xmm"):
            return op[1:]
        if isinstance(op, list) and op and op[0] == "m":
            return "ldm128(%s)" % addr_expr(op)
        raise CEmitError("cannot read 128-bit operand %r" % (op,))
    if isinstance(op, int):
        return "(0x%xull)" % (op & ((1 << 64) - 1))
    if isinstance(op, str) and op.startswith(":"):
        nm = op[1:]
        parent, rw, hi = REGINFO[nm]
        if hi:
            return "((%s >> 8) & 0xFF)" % parent
        return "wrd(%s, %d)" % (parent, w)
    if isinstance(op, list) and op and op[0] == "m":
        return "ldm(%s, %d)" % (addr_expr(op), w or op[5])
    if isinstance(op, list) and op and op[0] == "const":
        return "(0x%xull)" % (op[1] & ((1 << 64) - 1))
    raise CEmitError("cannot read operand %r" % (op,))


def wr(op, expr, w):
    if w == 16:
        if isinstance(op, str) and op.startswith(":xmm"):
            return "%s = (unsigned __int128)(%s);" % (op[1:], expr)
        if isinstance(op, list) and op and op[0] == "m":
            return "stm128(%s, (unsigned __int128)(%s));" % (addr_expr(op), expr)
        raise CEmitError("cannot write 128-bit operand %r" % (op,))
    if isinstance(op, str) and op.startswith(":"):
        nm = op[1:]
        parent, rw, hi = REGINFO[nm]
        if hi:
            return "%s = (%s & ~0xFF00ull) | (((%s) & 0xFF) << 8);" % (parent, parent, expr)
        return "wwr(&%s, %s, %d);" % (parent, expr, w)
    if isinstance(op, list) and op and op[0] == "m":
        return "stm(%s, %s, %d);" % (addr_expr(op), expr, op[5])
    raise CEmitError("cannot write operand %r" % (op,))


def rax_name(w):
    return ":rax" if w == 8 else ":eax"


def rdx_name(w):
    return ":rdx" if w == 8 else ":edx"


def emit_op(op, ind="  "):
    k = op[0]
    if k == "mov":
        dst, src = op[1], op[2]
        w = width_of(dst)
        return ["%s%s" % (ind, wr(dst, rd(src, w), w))]
    if k in ("adc", "sbb"):
        dst, src = op[1], op[2]
        w = width_of(dst)
        code = "ALU_ADD" if k == "adc" else "ALU_SUB"
        return ["%s{ uint64_t _a = %s, _b = %s;" % (ind, rd(dst, w), rd(src, w)),
                "%s  uint64_t _r = alu_carry(%s, _a, _b, F.cf, %d, &F);" % (ind, code, w),
                "%s  %s }" % (ind, wr(dst, "_r", w))]
    if k in ("add", "sub", "and", "or", "xor"):
        dst, src = op[1], op[2]
        w = width_of(dst)
        return ["%s{ uint64_t _a = %s, _b = %s;" % (ind, rd(dst, w), rd(src, w)),
                "%s  uint64_t _r = alu(%s, _a, _b, %d, &F);" % (ind, ALU_CODE[k], w),
                "%s  %s }" % (ind, wr(dst, "_r", w))]
    if k in ("cmp", "test"):
        a, b = op[1], op[2]
        w = width_of(a)
        code = "ALU_SUB" if k == "cmp" else "ALU_AND"
        return ["%s{ uint64_t _a = %s, _b = %s; (void)alu(%s, _a, _b, %d, &F); }"
                % (ind, rd(a, w), rd(b, w), code, w)]
    if k == "lea":
        return ["%s%s" % (ind, wr(op[1], addr_expr(op[2]), width_of(op[1])))]
    if k == "movzx":
        dst, src = op[1], op[2]
        sw = width_of(src)
        return ["%s%s" % (ind, wr(dst, rd(src, sw), width_of(dst)))]
    if k in ("movsx", "movsxd"):
        dst, src = op[1], op[2]
        sw = width_of(src)
        bits = sw * 8
        return ["%s%s" % (ind, wr(dst, "((int64_t)(%s << (64 - %d)) >> (64 - %d))"
                              % (rd(src, sw), bits, bits), width_of(dst)))]
    if k == "imul":
        dst = op[1]
        w = width_of(dst)
        a = op[1] if len(op) == 3 else op[2]
        b = op[2] if len(op) == 3 else op[3]
        return ["%s{ uint64_t _a = %s, _b = %s, _r = _a * _b;" % (ind, rd(a, w), rd(b, w)),
                "%s  int64_t _s = (int64_t)(_a << (64 - %d)) >> (64 - %d);" % (ind, w * 8, w * 8),
                "%s  int64_t _t = (int64_t)(_b << (64 - %d)) >> (64 - %d);" % (ind, w * 8, w * 8),
                "%s  int64_t _p = (int64_t)(_r << (64 - %d)) >> (64 - %d);" % (ind, w * 8, w * 8),
                "%s  F.cf = F.of = (_p != _s * _t);" % ind,
                "%s  %s }" % (ind, wr(dst, "_r", w))]
    if k in ("neg", "not"):
        dst = op[1]
        w = width_of(dst)
        if k == "not":
            return ["%s{ uint64_t _a = %s; %s }" % (ind, rd(dst, w), wr(dst, "(~_a) & msk(%d)" % w, w))]
        return ["%s{ uint64_t _a = %s, _r = (0 - _a) & msk(%d);" % (ind, rd(dst, w), w),
                "%s  F.cf = _a != 0; F.of = _a == (1ull << (%d - 1));" % (ind, w * 8),
                "%s  F.zf = _r == 0; F.sf = (_r & (1ull << (%d - 1))) != 0;" % (ind, w * 8),
                "%s  %s }" % (ind, wr(dst, "_r", w))]
    if k in ("inc", "dec"):
        dst = op[1]
        w = width_of(dst)
        code = "ALU_ADD" if k == "inc" else "ALU_SUB"
        return ["%s{ uint64_t _a = %s; int _cf = F.cf;" % (ind, rd(dst, w)),
                "%s  uint64_t _r = alu(%s, _a, 1, %d, &F); F.cf = _cf;" % (ind, code, w),
                "%s  %s }" % (ind, wr(dst, "_r", w))]
    if k in SHIFT_CODE:
        dst = op[1]
        w = width_of(dst)
        return ["%s{ uint64_t _a = %s, _c = %s;" % (ind, rd(dst, w), rd(op[2], 8)),
                "%s  uint64_t _r = shf(%d, _a, _c, %d, &F);" % (ind, SHIFT_CODE[k], w),
                "%s  %s }" % (ind, wr(dst, "_r", w))]
    if k == "cmov":
        cond, dst, src = op[1].lstrip(":"), op[2], op[3]
        w = width_of(dst)
        return ["%sif (cc(%d, &F)) { %s }" % (ind, COND_CODE[cond], wr(dst, rd(src, w), w))]
    if k == "setcc":
        cond, dst = op[1].lstrip(":"), op[2]
        return ["%s%s" % (ind, wr(dst, "cc(%d, &F)" % COND_CODE[cond], 1))]
    if k in ("fadd", "fsub", "fmul", "fdiv", "fmin", "fmax", "fsqrt"):
        w = op[1]
        dst = op[2]
        ftype = "float" if w == 4 else "double"
        acc = "f32_of(%s)" % rd(dst, 16) if isinstance(dst, str) and dst.startswith(":xmm") \
            else "ldf%d(%s)" % (w * 8, addr_expr(dst))
        if len(op) > 3:
            src = op[3]
            b = "f32_of(%s)" % rd(src, 16) if isinstance(src, str) and src.startswith(":xmm") \
                else "ldf%d(%s)" % (w * 8, addr_expr(src))
        else:
            b = "0.0"
        if k == "fsqrt":
            expr = "sqrtf(%s)" % acc if w == 4 else "sqrt(%s)" % acc
        elif k == "fmin":
            expr = "fminf(%s, %s)" % (acc, b) if w == 4 else "fmin(%s, %s)" % (acc, b)
        elif k == "fmax":
            expr = "fmaxf(%s, %s)" % (acc, b) if w == 4 else "fmax(%s, %s)" % (acc, b)
        else:
            sym = {"fadd": "+", "fsub": "-", "fmul": "*", "fdiv": "/"}[k]
            expr = "(%s %s %s)" % (acc, sym, b)
        if isinstance(dst, str) and dst.startswith(":xmm"):
            fn = "f32_set" if w == 4 else "f64_set"
            return ["%s%s(&%s, (%s)(%s));" % (ind, fn, dst[1:], ftype, expr)]
        return ["%s{ %s _v = (%s)(%s); unsigned __int128 _x = 0; %s(&_x, _v); stm(%s, (uint64_t)_x, %d); }"
                % (ind, ftype, ftype, expr, "f32_set" if w == 4 else "f64_set",
                   addr_expr(dst), w)]
    if k == "si2f":
        w = op[1]
        dst, src = op[2], op[3]
        sw = width_of(src)
        cast = "int64_t" if sw == 8 else "int32_t" if sw == 4 else "int16_t" if sw == 2 else "int8_t"
        val = "(%s)(%s)" % (cast, rd(src, sw))
        return ["%s%s(&%s, (%s)%s);" % (ind, "f32_set" if w == 4 else "f64_set",
                                        dst[1:], "float" if w == 4 else "double", val)]
    if k == "f2si":
        w = op[1]
        dst, src = op[2], op[3]
        f = ("f32_of(%s)" % rd(src, 16)) if (isinstance(src, str) and src.startswith(":xmm")) \
            else ("ldf%d(%s)" % (w * 8, addr_expr(src)))
        return ["%s%s" % (ind, wr(dst, "(uint64_t)(int64_t)(%s)" % f, width_of(dst)))]
    if k == "bswap":
        dst, w = op[1], op[2]
        src = rd(dst, w)
        if w == 8:
            return [wr(dst, "__builtin_bswap64((uint64_t)%s)" % src, 8)]
        return [wr(dst, "__builtin_bswap32((uint32_t)%s)" % src, 4)]
    if k == "packcvt":
        lanes, sw, tw, skind, trunc, dst, src = op[1:8]
        kind = "i" if skind == "i" else "f"
        helper = "sl_packcvt_%d_%d_%d_%s" % (lanes, sw, tw, kind)
        if isinstance(src, str):
            arg = src[1:]
        else:
            arg = "ldm(%s, %d)" % (addr_expr(src), lanes * sw)
        return ["%s = %s(%s);" % (dst[1:], helper, arg)]
    if k in ("f2f64", "f2f32"):
        dst, src = op[2], op[3]
        w = 4 if k == "f2f64" else 8
        f = ("f32_of(%s)" % rd(src, 16)) if (isinstance(src, str) and src.startswith(":xmm")) \
            else ("ldf%d(%s)" % (w * 8, addr_expr(src)))
        return ["%s%s(&%s, (%s)(%s));" % (ind, "f32_set" if w == 4 else "f64_set",
                                          dst[1:], "float" if w == 4 else "double", f)]
    if k == "ucomis":
        w = op[1]
        a_op, b_op = op[2], op[3]

        def fval(x):
            if isinstance(x, str) and x.startswith(":xmm"):
                return "f32_of(%s)" % rd(x, 16) if w == 4 else "f64_of(%s)" % rd(x, 16)
            return "ldf%d(%s)" % (w * 8, addr_expr(x))

        return ["%s{ %s _a = %s, _b = %s;"
                % (ind, "float" if w == 4 else "double", fval(a_op), fval(b_op)),
                "%s  F.zf = (_a == _b) ? 1 : 0; F.cf = (_a < _b) ? 1 : 0; F.pf = 0; }" % ind]
    if k in ("and128", "or128"):
        dst, src = op[1], op[2]
        sym = "&" if k == "and128" else "|"
        return ["%s%s = %s %s %s;" % (ind, dst[1:], dst[1:], sym, rd(src, 16))]
    if k in ("fld", "fild"):
        w = op[1]
        if k == "fild":
            cast = {2: "int16_t", 4: "int32_t", 8: "int64_t"}.get(w, "int64_t")
            return ["%sFPUSH((long double)(%s)ldm(%s, %d));" % (ind, cast, addr_expr(op[2]), w)]
        if w == 10:
            return ["%s{ long double _v; memcpy(&_v, MEM + sl_off(%s), 10); FPUSH(_v); }"
                    % (ind, addr_expr(op[2]))]
        return ["%sFPUSH((long double)ldf%d(%s));" % (ind, w * 8, addr_expr(op[2]))]
    if k in ("fstp", "fst", "fistp", "fist"):
        w = op[1]
        pop = "FPOP()" if k in ("fstp", "fistp") else "ST0"
        if k in ("fistp", "fist"):
            cast = {2: "int16_t", 4: "int32_t", 8: "int64_t"}.get(w, "int64_t")
            return ["%s{ %s _v = (%s)%s; stm(%s, (uint64_t)_v, %d); }"
                    % (ind, "long double", cast, pop, addr_expr(op[2]), w)]
        if w == 10:
            return ["%s{ long double _v = %s; memcpy(MEM + sl_off(%s), &_v, 10); }"
                    % (ind, pop, addr_expr(op[2]))]
        fn = "f32_set" if w == 4 else "f64_set"
        tmp = "unsigned __int128"
        return ["%s{ long double _v = %s; %s _x = 0; %s(&_x, (%s)_v); stm(%s, (uint64_t)_x, %d); }"
                % (ind, pop, tmp, fn, "float" if w == 4 else "double",
                   addr_expr(op[2]), w)]
    if k == "fld-st":
        return ["%sFPUSH(STN(%d));" % (ind, op[1])]
    if k == "fst-st":
        return ["%sSTN(%d) = ST0;" % (ind, op[1])]
    if k == "fstp-st":
        return ["%sSTN(%d) = ST0; FPOP();" % (ind, op[1])]
    if k == "fxch":
        i = op[1]
        return ["%s{ long double _t = ST0; ST0 = STN(%d); STN(%d) = _t; }" % (ind, i, i)]
    if k in ("faddp", "fmulp", "fsubp", "fsubrp", "fdivp", "fdivrp"):
        i = op[1]
        sym = {"faddp": "+", "fmulp": "*", "fsubp": "-", "fsubrp": "-",
               "fdivp": "/", "fdivrp": "/"}[k]
        expr = "(STN(%d) %s ST0)" % (i, sym)
        if k == "fsubrp":
            expr = "(ST0 - STN(%d))" % i
        if k == "fdivrp":
            expr = "(ST0 / STN(%d))" % i
        return ["%s{ long double _r = %s; FPOP(); if (%d >= 1) STN(%d - 1) = _r; else ST0 = _r; }"
                % (ind, expr, i, i)]
    if k in ("fadd-st", "fmul-st", "fsub-st", "fdiv-st"):
        i = op[1]
        sym = {"fadd-st": "+", "fmul-st": "*", "fsub-st": "-", "fdiv-st": "/"}[k]
        return ["%sST0 = (ST0 %s STN(%d));" % (ind, sym, i)]
    if k == "fldz":
        return ["%sFPUSH(0.0L);" % ind]
    if k == "fld1":
        return ["%sFPUSH(1.0L);" % ind]
    if k == "fchs":
        return ["%sST0 = -ST0;" % ind]
    if k == "fabs":
        return ["%sST0 = fabsl(ST0);" % ind]
    if k == "fsqrt-st":
        return ["%sST0 = sqrtl(ST0);" % ind]
    if k in ("fcomip", "fucomip"):
        i = op[1]
        return ["%s{ F.zf = (ST0 == STN(%d)); F.cf = (ST0 < STN(%d)); F.pf = 0; FPOP(); }"
                % (ind, i, i)]
    if k == "fnstsw":
        return ["%sif (%s) wwr(&ax, 0, 2);" % (ind, "1" if not op[1] else "1")]
    if k == "leave":
        return ["%srsp = rbp; rbp = ldm(rsp, 8); rsp += 8;" % ind]
    if k == "mov128":
        return ["%s" % wr(op[1], rd(op[2], 16), 16)]
    if k == "xor128":
        dst, src = op[1], op[2]
        return ["%s" % wr(dst, "(%s ^ %s)" % (rd(dst, 16), rd(src, 16)), 16)]
    if k == "stos":
        w = op[1]
        acc = {1: ":al", 2: ":ax", 4: ":eax", 8: ":rax"}[w]
        return ["%s{ uint64_t _v = %s, _n = rcx, _step = F.df ? -%d : %d;"
                % (ind, rd(acc, w), w, w),
                "%s  while (_n--) { stm(rdi, _v, %d); rdi += _step; } rcx = 0; }" % (ind, w)]
    if k == "cld":
        return ["%sF.df = 0;" % ind]
    if k == "std":
        return ["%sF.df = 1;" % ind]
    if k == "clc":
        return ["%sF.cf = 0;" % ind]
    if k == "stc":
        return ["%sF.cf = 1;" % ind]
    if k == "cmpxchg":
        dst, src = op[1], op[2]
        w = width_of(dst)
        acc = "rax" if w == 8 else "eax"
        return ["%s{ uint64_t _cur = %s, _acc = %s;" % (ind, rd(dst, w), rd(rax_name(w), w)),
                "%s  if (_cur == _acc) { F.zf = 1; %s } else { F.zf = 0; %s } }"
                % (ind, wr(dst, rd(src, w), w), wr(rax_name(w), "_cur", w))]
    if k == "xadd":
        dst, src = op[1], op[2]
        w = width_of(dst)
        return ["%s{ uint64_t _old = %s, _r = alu(ALU_ADD, _old, %s, %d, &F);"
                % (ind, rd(dst, w), rd(src, w), w),
                "%s  %s %s }" % (ind, wr(src, "_old", w), wr(dst, "_r", w))]
    if k in ("bt", "bts", "btr", "btc"):
        dst, src = op[1], op[2]
        w = width_of(dst)
        bits = w * 8
        out = ["%s{ uint64_t _a = %s; unsigned _i = (unsigned)(%s) & %d;"
               % (ind, rd(dst, w), rd(src), bits - 1),
               "%s  F.cf = (int)((_a >> _i) & 1);" % ind]
        if k != "bt":
            if k == "bts":
                out.append("%s  _a |= 1ull << _i;" % ind)
            elif k == "btr":
                out.append("%s  _a &= ~(1ull << _i);" % ind)
            else:
                out.append("%s  _a ^= 1ull << _i;" % ind)
            out.append("%s  %s }" % (ind, wr(dst, "_a", w)))
        else:
            out[-1] += " }"
        return out
    if k in ("div", "idiv"):
        src = op[1]
        w = width_of(src)
        rn = "rax" if w == 8 else "eax"
        dn = "rdx" if w == 8 else "edx"
        fn = "sl_div" if k == "div" else "sl_idiv"
        return ["%s{ uint64_t _d = %s, _q = 0, _r = 0; if (_d) { %s(%s, %s, (int64_t)_d, %d, &_q, &_r);"
                % (ind, rd(src, w), fn, rd(rdx_name(w), w), rd(rax_name(w), w), w),
                "%s  %s %s } else { rax = rdx = 0; } }"
                % (ind, wr(rax_name(w), "_q", w), wr(rdx_name(w), "_r", w))]
    if k in ("mul1", "imul1"):
        src = op[1]
        w = width_of(src)
        rn = "rax" if w == 8 else "eax"
        dn = "rdx" if w == 8 else "edx"
        cast = "int64_t" if k == "imul1" else "uint64_t"
        return ["%s{ %s _a = (%s)%s, _b = (%s)%s;"
                % (ind, cast, cast, rd(rax_name(w), w), cast, rd(src, w)),
                "%s  unsigned __int128 _p = (unsigned __int128)((uint64_t)_a * (uint64_t)_b);" % ind,
                "%s  %s %s }" % (ind, wr(rax_name(w), "(uint64_t)_p", w),
                                  wr(rdx_name(w), "(uint64_t)(_p >> %d)" % (w * 8), w))]
    if k in ("movsse", "movq"):
        dst, src = op[1], op[2]
        size = None
        for o in (dst, src):
            if isinstance(o, list) and o and o[0] == "m":
                size = o[5]
        if size is None:
            for o in (dst, src):
                if isinstance(o, str) and o.startswith(":") and not o.startswith(":xmm"):
                    size = REGINFO[o[1:]][1]
        if size is None:
            size = 8
        if isinstance(dst, str) and dst.startswith(":xmm"):
            return ["%ssl_xmm_write(&%s, %s, %d);" % (ind, dst[1:], rd(src, size), size)]
        return ["%s%s" % (ind, wr(dst, rd(src, size), size))]
    if k in ("psrldq", "pslldq"):
        dst = op[1]
        c = op[2] if isinstance(op[2], int) else 0
        if k == "psrldq":
            return ["%s%s = %s >> %d;" % (ind, dst[1:], dst[1:], 8 * c)]
        return ["%s%s = %s << %d;" % (ind, dst[1:], dst[1:], 8 * c)]
    if k == "cpuid":
        return ["%srax = rbx = rcx = rdx = 0;" % ind]
    if k == "rdtsc":
        return ["%srax = rdx = 0;" % ind]
    if k == "xgetbv":
        return ["%srax = 7; rdx = 0;" % ind]
    if k == "trap":
        return ["%s__builtin_trap();" % ind]
    if k == "jmp-ind":
        return ["%s/* unresolved indirect jump via %s: returns instead */" % (ind, op[1])]
    if k == "push":
        return ["%s{ uint64_t _v = %s; rsp -= 8; stm(rsp, _v, 8); }" % (ind, rd(op[1], 8))]
    if k == "pop":
        return ["%s{ uint64_t _v = ldm(rsp, 8); rsp += 8; %s }" % (ind, wr(op[1], "_v", 8))]
    if k == "xchg":
        a, b = op[1], op[2]
        w = width_of(a)
        return ["%s{ uint64_t _a = %s, _b = %s; %s %s }"
                % (ind, rd(a, w), rd(b, w), wr(a, "_b", w), wr(b, "_a", w))]
    if k == "call-ind":
        return ["%srax = sl_call_addr(%s, rcx, rdx, r8, r9);" % (ind, rd(op[1]))]
    if k == "call":
        return ["%srax = %s(rcx, rdx, r8, r9);" % (ind, cname(op[1]))]
    if k == "cdqe":
        return ["%srax = (uint64_t)(int64_t)(int32_t)(uint32_t)rax;" % ind]
    if k == "cqo":
        return ["%srdx = ((int64_t)rax < 0) ? ~0ull : 0ull;" % ind]
    if k == "nop":
        return []
    raise CEmitError("no C emission for IR op %r" % (k,))


def emit_func(fn, export=False):
    lines = []
    sig = "uint64_t %s(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3)" % cname(fn.name)
    lines.append("static %s;" % sig)
    lines.append(("SL_EXPORT " if export else "") + sig + " {")
    lines.append("  uint64_t " + ", ".join("%s = 0" % r for r in REGS) + ";")
    lines.append("  unsigned __int128 " + ", ".join("xmm%d = 0" % i for i in range(16)) + ";")
    lines.append("  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;")
    lines.append("  rcx = a0; rdx = a1; r8 = a2; r9 = a3;")
    lines.append("  rsp = STACK_TOP - 8;")
    lines.append("  FL F; memset(&F, 0, sizeof F);")
    for bid in fn.order:
        b = fn.blocks[bid]
        lines.append("%s: ;" % bid)
        for op in b.ops:
            lines.extend(emit_op(op))
        if b.term == "ret":
            lines.append("  return rax;")
        elif b.term == "jmp":
            lines.append("  goto %s;" % b.target)
        elif b.term == "switch":
            lines.append("  switch (%s) {" % (b.reg or "rax"))
            for addr, bid in b.cases:
                lines.append("    case 0x%xull: goto %s;" % (addr, bid))
            lines.append("    default: __builtin_trap();")
            lines.append("  }")
        elif b.term == "jcc":
            lines.append("  if (cc(%d, &F)) goto %s; else goto %s;"
                         % (COND_CODE[b.cond], b.target, b.fthrough))
        else:
            raise CEmitError("%s/%s unterminated" % (fn.name, bid))
    lines.append("}")
    return "\n".join(lines)


def external_callees(mod):
    seen = []
    for name in mod.order:
        fn = mod.funcs[name]
        for bid in fn.order:
            for op in fn.blocks[bid].ops:
                if op[0] == "call" and op[1] not in mod.funcs and op[1] not in seen:
                    seen.append(op[1])
    return seen


def emit_module(mod, export=False, stubs=True):
    image_base = mod.meta.get(":image_base", 0) or 0
    # IMAGE_BASE must be defined BEFORE the prelude's fallback (#ifndef)
    out = ["#define IMAGE_BASE 0x%xull\n" % image_base + PRELUDE, ""]
    extern = external_callees(mod) if stubs else []
    for name in mod.order:
        out.append("static uint64_t %s(uint64_t, uint64_t, uint64_t, uint64_t);" % cname(name))
    for name in extern:
        out.append("static uint64_t %s(uint64_t, uint64_t, uint64_t, uint64_t);" % cname(name))
    out.append("")
    if stubs:
        for name in extern:
            out.append("/* external: %s (stub returns 0) */" % name)
            out.append("static uint64_t %s(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {"
                       % cname(name))
            out.append("  (void)a; (void)b; (void)c; (void)d; return 0; }")
        out.append("")
    for name in mod.order:
        out.append(emit_func(mod.funcs[name], export=export))
        out.append("")
    out.append("static uint64_t sl_call_addr(uint64_t va, uint64_t a, uint64_t b, uint64_t c, uint64_t d) {")
    out.append("  switch (va) {")
    for name in mod.order:
        fn = mod.funcs[name]
        out.append("    case 0x%xull: return %s(a, b, c, d);" % (fn.addr, cname(name)))
    out.append("    default: return 0;")
    out.append("  }")
    out.append("}")
    out.append("SL_EXPORT int sl_count(void) { return %d; }" % len(mod.order))
    out.append("SL_EXPORT const char *sl_name(int i) {")
    out.append("  static const char *N[] = {%s, 0};" % ",".join('"%s"' % n for n in mod.order))
    out.append("  return (i >= 0 && i < sl_count()) ? N[i] : 0;")
    out.append("}")
    out.append("SL_EXPORT uint64_t sl_call(int i, uint64_t a, uint64_t b, uint64_t c, uint64_t d) {")
    out.append("  switch (i) {")
    for i, name in enumerate(mod.order):
        out.append("    case %d: return %s(a, b, c, d);" % (i, cname(name)))
    out.append("    default: return 0;")
    out.append("  }")
    out.append("}")
    out.append("SL_EXPORT void sl_mem_reset(void) {")
    out.append("  memset(MEM + (STACK_TOP - 0x10000), 0, 0x10000);")
    out.append("}")
    out.append("SL_EXPORT unsigned char *sl_mem_base(void) { return MEM; }")
    out.append("SL_EXPORT unsigned sl_mem_size(void) { return MEMSZ; }")
    return "\n".join(out) + "\n"
