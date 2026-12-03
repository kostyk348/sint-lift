import io


def patch(path, pairs):
    s = io.open(path, encoding='utf-8').read()
    for a, b in pairs:
        assert a in s, "%s: missing %r" % (path, a[:70])
        s = s.replace(a, b, 1)
    io.open(path, 'w', encoding='utf-8').write(s)
    print("patched", path)


# ---------------- x86: classify SSE / x87 / leave ----------------
patch('sintlift/x86.py', [
    ('''    if m in ("movups", "movaps", "movdqa", "movdqu", "movdqa64", "movdqu64", "movapd", "movupd"):
        return "mov128"''',
     '''    if m in ("movups", "movaps", "movdqa", "movdqu", "movdqa64", "movdqu64", "movapd", "movupd"):
        return "mov128"
    if m in SSE_ARITH:
        return "ssearith"
    if m in SSE_CVT:
        return "ssecvt"
    if m in SSE_CMP:
        return "ssecmp"
    if m in SSE_BIT:
        return "ssebit"
    if m in X87_MEM:
        return "x87mem"
    if m in X87_REG:
        return "x87reg"
    if m == "leave":
        return "leave"'''),
    ('''ALU2 = {"add", "sub", "and", "or", "xor", "adc", "sbb"}''',
     '''ALU2 = {"add", "sub", "and", "or", "xor", "adc", "sbb"}

SSE_ARITH = {"addss": (4, "fadd"), "subss": (4, "fsub"), "mulss": (4, "fmul"),
             "divss": (4, "fdiv"), "addsd": (8, "fadd"), "subsd": (8, "fsub"),
             "mulsd": (8, "fmul"), "divsd": (8, "fdiv"),
             "sqrtss": (4, "fsqrt"), "sqrtsd": (8, "fsqrt"),
             "minss": (4, "fmin"), "maxss": (4, "fmax"),
             "minsd": (8, "fmin"), "maxsd": (8, "fmax")}
SSE_CVT = {"cvtsi2ss": (4, "si2f"), "cvtsi2sd": (8, "si2f"),
           "cvttss2si": (4, "f2si"), "cvttsd2si": (8, "f2si"),
           "cvtss2si": (4, "f2si"), "cvtsd2si": (8, "f2si"),
           "cvtss2sd": (4, "f2f64"), "cvtsd2ss": (8, "f2f32")}
SSE_CMP = {"ucomiss": 4, "comiss": 4, "ucomisd": 8, "comisd": 8}
SSE_BIT = {"andps": "and128", "andpd": "and128", "orps": "or128",
           "orpd": "or128", "xorpd": "xor128"}
X87_MEM = {"fld": "fld", "fstp": "fstp", "fst": "fst", "fild": "fild",
           "fistp": "fistp", "fist": "fist"}
X87_REG = {"fldz": "fldz", "fld1": "fld1", "fxch": "fxch", "faddp": "faddp",
           "fmulp": "fmulp", "fsubp": "fsubp", "fsubrp": "fsubrp",
           "fdivp": "fdivp", "fdivrp": "fdivrp", "fadd": "fadd-st",
           "fmul": "fmul-st", "fsub": "fsub-st", "fdiv": "fdiv-st",
           "fchs": "fchs", "fabs": "fabs", "fsqrt": "fsqrt-st",
           "fcomip": "fcomip", "fucomip": "fucomip", "fnstsw": "fnstsw",
           "fldcw": "fldcw", "fnstcw": "fnstcw", "ffree": "ffree"}'''),
])

# ---------------- lift: emit IR ops ----------------
patch('sintlift/lift.py', [
    ('''    if k == "mov128":''',
     '''    if k == "ssearith":
        w, opname = x86.SSE_ARITH[m]
        dst, src = ins.ops
        return [[":" + opname, w, tr(dst, ins), tr(src, ins)]]
    if k == "ssecvt":
        w, opname = x86.SSE_CVT[m]
        dst, src = ins.ops
        return [[":" + opname, w, tr(dst, ins), tr(src, ins)]]
    if k == "ssecmp":
        w = x86.SSE_CMP[m]
        a, b = ins.ops
        return [["ucomis", w, tr(a, ins), tr(b, ins)]]
    if k == "ssebit":
        dst, src = ins.ops
        return [[":" + x86.SSE_BIT[m], tr(dst, ins), tr(src, ins)]]
    if k == "x87mem":
        op = ins.ops[0]
        w = getattr(op, "width", 10) or 10
        if m in ("fild", "fistp", "fist") and w in (0, 8):
            w = 4
        return [[":" + x86.X87_MEM[m], w, tr(op, ins)]]
    if k == "x87reg":
        name = x86.X87_REG[m]
        if m in ("fldz", "fld1", "fchs", "fabs", "fsqrt", "fnstsw", "fldcw", "fnstcw", "ffree"):
            if m == "fnstsw":
                return [["fnstsw", tr(ins.ops[0], ins)] if ins.ops else ["fnstsw", 0]]
            if m in ("fldcw", "fnstcw", "ffree"):
                return [["nop"]]
            return [[":" + name]]
        if m == "fxch":
            i = 1
            if ins.ops and isinstance(ins.ops[0], x86.Reg):
                i = _x87_index(ins.ops[0])
            return [["fxch", i]]
        if ins.ops and isinstance(ins.ops[0], x86.Reg) and ins.ops[0].parent.startswith("st"):
            i = _x87_index(ins.ops[0])
            return [[":" + name, i]]
        return [[":" + name, 1]]
    if k == "leave":
        return [["leave"]]
    if k == "mov128":'''),
    ('''def _indirect_target(ins, ctx):''',
     '''def _x87_index(reg):
    """st(3) / st3 / st -> index."""
    name = reg.name if hasattr(reg, "name") else str(reg)
    digits = "".join(c for c in name if c.isdigit())
    return int(digits) if digits else 0


def _indirect_target(ins, ctx):'''),
])
