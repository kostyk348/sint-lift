import io


def patch(path, pairs):
    s = io.open(path, encoding='utf-8').read()
    for a, b in pairs:
        assert a in s, "%s: missing %r" % (path, a[:70])
        s = s.replace(a, b, 1)
    io.open(path, 'w', encoding='utf-8').write(s)
    print("patched", path)


patch('sintlift/cemit.py', [
    ('''static inline unsigned __int128 ldm128(uint64_t a) {''',
     '''static inline float f32_of(unsigned __int128 v) {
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
  float f; uint32_t b = (uint32_t)ldm(a, 4); memcpy(&f, &b, 4); return f;
}
static inline double ldf64(uint64_t a) {
  double d; uint64_t b = ldm(a, 8); memcpy(&d, &b, 8); return d;
}
#define ST0     (ST[TOP - 1])
#define STN(i)  (ST[TOP - 1 - (i)])
#define FPUSH(v) (ST[TOP++] = (v))
#define FPOP()   (ST[--TOP])
static inline unsigned __int128 ldm128(uint64_t a) {'''),
])

s = io.open('sintlift/cemit.py', encoding='utf-8').read()

ops = '''    if k in ("fadd", "fsub", "fmul", "fdiv", "fmin", "fmax", "fsqrt"):
        w = op[1]
        dst = op[2]
        ftype = "float" if w == 4 else "double"
        acc = "f32_of(%s)" % rd(dst, 16) if isinstance(dst, str) and dst.startswith(":xmm") \\
            else "ldf%d(%s)" % (w * 8, addr_expr(dst))
        if len(op) > 3:
            src = op[3]
            b = "f32_of(%s)" % rd(src, 16) if isinstance(src, str) and src.startswith(":xmm") \\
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
        return ["%s{ %s _v = (%s)(%s); stm(%s, wrd((uint64_t)(%s == %s ? 1 : 1), 8), 8); (void)_v; }"
                % (ind, ftype, ftype, expr, addr_expr(dst), ftype, ftype)]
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
        f = ("f32_of(%s)" % rd(src, 16)) if (isinstance(src, str) and src.startswith(":xmm")) \\
            else ("ldf%d(%s)" % (w * 8, addr_expr(src)))
        return ["%s%s" % (ind, wr(dst, "(uint64_t)(int64_t)(%s)" % f, width_of(dst)))]
    if k in ("f2f64", "f2f32"):
        dst, src = op[2], op[3]
        w = 4 if k == "f2f64" else 8
        f = ("f32_of(%s)" % rd(src, 16)) if (isinstance(src, str) and src.startswith(":xmm")) \\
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
        return ["%sSTN(%d) = %s; FPOP();" % (ind, i, expr)]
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
'''

s = s.replace('''    if k == "mov128":''', ops + '''    if k == "mov128":''', 1)

# x87 stack locals + math header
s = s.replace('''#include <stdint.h>
#include <string.h>''', '''#include <stdint.h>
#include <string.h>
#include <math.h>''', 1)
s = s.replace('''    lines.append("  unsigned __int128 " + ", ".join("xmm%d = 0" % i for i in range(16)) + ";")''',
'''    lines.append("  unsigned __int128 " + ", ".join("xmm%d = 0" % i for i in range(16)) + ";")
    lines.append("  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;")''', 1)
io.open('sintlift/cemit.py', 'w', encoding='utf-8').write(s)
print("cemit: SSE + x87 emission")
