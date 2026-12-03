"""x86-64 instruction layer: objdump text -> typed instructions.

Why objdump and not a decoder library: the whole point of the project is a
zero-dependency lifter that runs anywhere an AI agent has a shell.  objdump is
the disassembler of record (GNU binutils), it already handles every encoding and
prefix, and its Intel-syntax text carries exactly the information the lifter
needs (mnemonic, operand sizes, memory addressing, branch targets).

A Capstone adapter can be dropped in later behind `decode_bytes()`; the IR and
everything above it never see the difference.
"""

import re
from dataclasses import dataclass, field

# --- registers ---------------------------------------------------------------

GPR64 = ["rax", "rbx", "rcx", "rdx", "rsi", "rdi", "rbp", "rsp",
         "r8", "r9", "r10", "r11", "r12", "r13", "r14", "r15"]
GPR32 = ["eax", "ebx", "ecx", "edx", "esi", "edi", "ebp", "esp",
         "r8d", "r9d", "r10d", "r11d", "r12d", "r13d", "r14d", "r15d"]
GPR16 = ["ax", "bx", "cx", "dx", "si", "di", "bp", "sp",
         "r8w", "r9w", "r10w", "r11w", "r12w", "r13w", "r14w", "r15w"]
GPR8 = ["al", "bl", "cl", "dl", "sil", "dil", "bpl", "spl",
        "r8b", "r9b", "r10b", "r11b", "r12b", "r13b", "r14b", "r15b"]
GPR8H = ["ah", "bh", "ch", "dh"]

XMM = ["xmm%d" % i for i in range(16)]
ALLREGS = GPR64 + XMM

REGINFO = {}
for _i in range(16):
    REGINFO["xmm%d" % _i] = ("xmm%d" % _i, 16, 0)
for _lst, _w, _hi in ((GPR64, 8, False), (GPR32, 4, False), (GPR16, 2, False),
                      (GPR8, 1, False), (GPR8H, 1, True)):
    for _i, _n in enumerate(_lst):
        if _hi:
            REGINFO[_n] = (GPR64[_i], 1, 8)  # ah/ch/dh/bh live in bits 8..15
        else:
            REGINFO[_n] = (GPR64[_i], _w, 0)

SIZE_PTR = {"BYTE": 1, "WORD": 2, "DWORD": 4, "QWORD": 8,
            "TBYTE": 10, "XMMWORD": 16, "YMMWORD": 32, "ZMMWORD": 64}

PREFIXES = {p.lower() for p in {"data16", "data32", "addr32", "cs", "ds", "es", "fs", "gs", "ss",
            "lock", "rep", "repe", "repz", "repne", "repnz", "bnd", "notrack", "rex",
            "rex.W", "rex.R", "rex.X", "rex.B", "rex.WR", "rex.WB", "rex.WRB",
            "rex.RB", "rex.WX", "rex.WRXB"}}

# --- operands ----------------------------------------------------------------


@dataclass(frozen=True)
class Reg:
    name: str          # as printed, e.g. "ecx"
    parent: str        # "rcx"
    width: int         # 1,2,4,8
    hi: int            # bit offset inside parent (8 for ah/ch/dh/bh)

    def __str__(self):
        return self.name


@dataclass(frozen=True)
class Imm:
    value: int
    text: str

    def __str__(self):
        return self.text


@dataclass(frozen=True)
class Mem:
    base: str | None
    index: str | None
    scale: int
    disp: int
    width: int
    rip: bool = False
    seg: str | None = None

    def __str__(self):
        s = "["
        parts = []
        if self.base:
            parts.append(self.base)
        if self.index:
            parts.append("%s*%d" % (self.index, self.scale))
        if self.disp >= 0:
            parts.append("+0x%x" % self.disp if parts else "0x%x" % self.disp)
        else:
            parts.append("-0x%x" % -self.disp)
        return s + "".join(parts) + "]"


@dataclass
class Insn:
    addr: int
    text: str
    mnem: str
    ops: list = field(default_factory=list)
    target: int | None = None      # absolute branch target when resolvable
    target_sym: str | None = None  # "<name+0x10>" hint from objdump
    prefixes: tuple = ()
    length: int = 0                # bytes; needed for rip-relative resolution


class DecodeError(Exception):
    pass


# --- operand parsing ---------------------------------------------------------

_MEM_RE = re.compile(r"^\[(.*)\]$")
_TERM_RE = re.compile(r"([+-]?)(?:(rax|rbx|rcx|rdx|rsi|rdi|rbp|rsp|r8|r9|r10|r11|r12|r13|r14|r15|rip)"
                      r"(?:\*([1248]))?|(0x[0-9a-fA-F]+|\d+))")


def parse_mem(body, width, insn_addr=0):
    base = index = None
    scale = 1
    disp = 0
    rip = False
    if body.strip() in ("", "0x0"):
        return Mem(None, None, 1, 0, width)
    pos = 0
    body = body.replace(" ", "")
    while pos < len(body):
        m = _TERM_RE.match(body, pos)
        if not m:
            raise DecodeError("bad memory operand: [%s]" % body)
        sign, reg, sc, num = m.groups()
        neg = sign == "-"
        if reg:
            if reg == "rip":
                rip = True
            if sc:
                index = reg
                scale = int(sc)
            elif base is None:
                base = reg
            elif index is None:
                index = reg
            else:
                raise DecodeError("two bases in [%s]" % body)
        else:
            v = int(num, 0)
            disp += -v if neg else v
        pos = m.end()
    return Mem(base, index, scale, disp, width, rip)


def split_operands(s):
    out, depth, cur = [], 0, []
    for ch in s:
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
        if ch == "," and depth == 0:
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    if cur:
        out.append("".join(cur).strip())
    return [x for x in out if x != ""]


def parse_operand(tok, insn_addr):
    """Return Reg | Imm | Mem | raw string (branch target / symbol ref)."""
    t = tok.strip()
    width = None
    m = re.match(r"^(BYTE|WORD|DWORD|QWORD|TBYTE|XMMWORD|YMMWORD|ZMMWORD)\s+PTR\s+(.*)$", t)
    if m:
        width = SIZE_PTR[m.group(1)]
        t = m.group(2).strip()
    segm = re.match(r"^(cs|ds|es|fs|gs|ss):(.+)$", t)
    if segm and not segm.group(2).startswith("["):
        try:
            disp = int(segm.group(2), 0)
        except ValueError:
            disp = None
        if disp is not None:
            return Mem(None, None, 1, disp, width if width else 8, False, segm.group(1))
    segm = re.match(r"^(cs|ds|es|fs|gs|ss):\[(.*)\]$", t)
    if segm:
        m = parse_mem(segm.group(2), width if width else 8, insn_addr)
        return Mem(m.base, m.index, m.scale, m.disp, m.width, m.rip, segm.group(1))
    if t.startswith("["):
        body = t[1:-1]
        return parse_mem(body, width if width else 8, insn_addr)
    low = t.lower()
    stm = re.match(r"^st(?:\((\d)\))?$", low)
    if stm:
        return Reg(low, "st%d" % (int(stm.group(1)) if stm.group(1) else 0), 10, 0)
    if low in REGINFO:
        p, w, hi = REGINFO[low]
        return Reg(low, p, w, hi)
    if width is None:
        try:
            return Imm(int(t, 0), t)
        except ValueError:
            return t
    raise DecodeError("sized non-memory operand: %r" % tok)


def _strip_prefixes(mnem):
    pre = []
    toks = mnem.split()
    while toks and toks[0] in PREFIXES:
        pre.append(toks.pop(0))
    if not toks:
        return "nop", tuple(pre)
    return toks[0], tuple(pre)


HEX16 = re.compile(r"^[0-9a-f]{16} <([^>]+)>:$")
INSN_LINE = re.compile(r"^\s*([0-9a-f]+):\t(.*)$")


def _insn_from_body(addr, body):
    """One objdump instruction line -> Insn (shared by both parsers).

    objdump may print prefixes as separate tokens (`rex.W call ...`, `cs nop ...`),
    so the mnemonic is found by skipping every prefix token - splitting on the
    first whitespace would turn `rex.W` into the mnemonic and drop the call.
    """
    body = body.strip()
    if not body:
        return None
    toks = body.split()
    i = 0
    while i < len(toks) and toks[i].lower() in PREFIXES:
        i += 1
    if i >= len(toks):
        return None
    mnem = toks[i].lower()
    pre = tuple(t.lower() for t in toks[:i])
    ops_raw = " ".join(toks[i + 1:])
    target = None
    target_sym = None
    tm = re.search(r"([0-9a-f]+)\s+<([^>]+)>$", ops_raw)
    if tm and (mnem.startswith("j") or mnem.startswith("call")):
        target = int(tm.group(1), 16)
        target_sym = tm.group(2)
        ops_raw = ops_raw[:tm.start()].strip()
    else:
        ops_raw = re.sub(r"\s*#.*$", "", ops_raw).strip()
        # stripped binaries: "je 0x140001234" / "call 0x140001234"
        if mnem in ("jmp", "call") or mnem in JCC:
            hm = re.match(r"^(0x[0-9a-f]+)$", ops_raw)
            if hm:
                target = int(hm.group(1), 16)
                ops_raw = ""
    ops = []
    for o in split_operands(ops_raw) if ops_raw else []:
        try:
            ops.append(parse_operand(o, addr))
        except DecodeError:
            ops.append(o)   # lifter rejects it with a reason; the map survives
    return Insn(addr, body, mnem, ops, target, target_sym, pre)


def parse_objdump_flat(text, base_addr=0):
    """Flat instruction stream with absolute addresses (no symbol grouping)."""
    out = []
    for line in text.splitlines():
        m = INSN_LINE.match(line)
        if not m:
            continue
        addr = int(m.group(1), 16) + base_addr
        ins = _insn_from_body(addr, m.group(2))
        if ins is not None:
            out.append(ins)
    for i, ins in enumerate(out):
        if i + 1 < len(out):
            ins.length = out[i + 1].addr - ins.addr
    return out


def parse_objdump(text, base_addr=0):
    """Parse objdump text into symbol -> [Insn] (works when symbols exist)."""
    funcs = {}
    order = []
    cur = None
    for line in text.splitlines():
        line = line.rstrip("\n")
        if line.startswith("Disassembly of section"):
            cur = None
            continue
        m = HEX16.match(line.strip())
        if m and ":" in line:
            name = m.group(1)
            cur = name
            if name not in funcs:
                funcs[name] = []
                order.append(name)
            continue
        m = INSN_LINE.match(line)
        if not m:
            continue
        addr = int(m.group(1), 16) + base_addr
        ins = _insn_from_body(addr, m.group(2))
        if ins is None:
            continue
        if cur is None:
            cur = "@%x" % addr
            if cur not in funcs:
                funcs[cur] = []
                order.append(cur)
        funcs[cur].append(ins)
    for name, lst in funcs.items():
        for i, ins in enumerate(lst):
            if i + 1 < len(lst):
                ins.length = lst[i + 1].addr - ins.addr
    return funcs, order


# --- classification ----------------------------------------------------------

JCC = {"je": "e", "jz": "e", "jne": "ne", "jnz": "ne",
       "jl": "l", "jnge": "l", "jle": "le", "jng": "le",
       "jg": "g", "jnle": "g", "jge": "ge", "jnl": "ge",
       "jb": "b", "jc": "b", "jnae": "b", "jbe": "be", "jna": "be",
       "ja": "a", "jnbe": "a", "jae": "ae", "jnb": "ae", "jnc": "ae",
       "js": "s", "jns": "ns", "jo": "o", "jno": "no",
       "jp": "p", "jpe": "p", "jnp": "np", "jpo": "np"}

SETCC = {("set" + k[1:] if False else "set" + cond): cond for cond in JCC.values()}
SETCC.update({"sete": "e", "setz": "e", "setne": "ne", "setnz": "ne",
              "setl": "l", "setle": "le", "setg": "g", "setge": "ge",
              "setb": "b", "setbe": "be", "seta": "a", "setae": "ae",
              "sets": "s", "setns": "ns", "seto": "o", "setno": "no",
              "setp": "p", "setnp": "np"})

CMOV = {"cmove": "e", "cmovz": "e", "cmovne": "ne", "cmovnz": "ne",
        "cmovl": "l", "cmovle": "le", "cmovg": "g", "cmovge": "ge",
        "cmovb": "b", "cmovbe": "be", "cmova": "a", "cmovae": "ae",
        "cmovs": "s", "cmovns": "ns", "cmovo": "o", "cmovno": "no",
        "cmovp": "p", "cmovnp": "np"}

ALU2 = {"add", "sub", "and", "or", "xor", "adc", "sbb"}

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
# packed conversions: (source lane count, source lane width, target lane width, truncate)
SSE_PACK = {"cvtdq2pd": (2, 4, 8, "i"), "cvtdq2ps": (4, 4, 4, "i"),
            "cvtps2pd": (2, 4, 8, "f"), "cvttpd2dq": (2, 8, 4, "f"),
            "cvtpd2dq": (2, 8, 4, "f"), "cvttps2dq": (4, 4, 4, "f"),
            "cvtps2dq": (4, 4, 4, "f")}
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
           "fldcw": "fldcw", "fnstcw": "fnstcw", "ffree": "ffree"}
SHIFTS = {"shl", "sal", "shr", "sar", "rol", "ror"}


def insn_kind(insn):
    m = insn.mnem
    if m in ("nop", "endbr64", "endbr32", "pause", "int3", "hlt",
             "fninit", "finit", "fnclex", "fclex", "fwait", "wait", "fnop"):
        return "nop"
    if m == "ret" or m.startswith("ret"):
        return "ret"
    if m == "jmp":
        return "jmp"
    if m in JCC:
        return "jcc"
    if m == "call":
        return "call"
    if m in CMOV:
        return "cmov"
    if m in SETCC:
        return "setcc"
    if m in ALU2:
        return "alu"
    if m in SHIFTS:
        return "shift"
    if m in ("mov", "movabs"):
        return "mov"
    if m in ("movups", "movaps", "movdqa", "movdqu", "movdqa64", "movdqu64", "movapd", "movupd"):
        return "mov128"
    if m in SSE_ARITH:
        return "ssearith"
    if m in SSE_CVT:
        return "ssecvt"
    if m in SSE_PACK:
        return "ssepack"
    if m == "bswap":
        return "bswap"
    if m in SSE_CMP:
        return "ssecmp"
    if m in SSE_BIT:
        return "ssebit"
    if m in X87_MEM:
        return "x87mem"
    if m in X87_REG:
        return "x87reg"
    if m == "leave":
        return "leave"
    if m in ("xorps", "xorpd", "pxor"):
        return "xor128"
    if m in ("movzx", "movzb", "movzw"):
        return "movzx"
    if m in ("movsx", "movsxd", "movsb", "movsw"):
        return "movsx"
    if m == "lea":
        return "lea"
    if m == "imul":
        return "imul"
    if m == "mul":
        return "mul1"
    if m in ("idiv", "div"):
        return "div1"
    if m in ("bt", "bts", "btr", "btc"):
        return "bit"
    if m in ("cmpxchg", "xadd"):
        return "atomic"
    if m in ("stos", "stosb", "stosw", "stosd", "stosq"):
        return "stos"
    if m in ("cld", "std", "clc", "stc"):
        return "flagset"
    if m in ("movsd", "movss") and insn.ops:
        return "movsse"
    if m in ("movq", "movd") and insn.ops:
        return "movq"
    if m in ("cpuid", "rdtsc", "rdtscp", "prefetch", "prefetchw", "prefetchnta",
             "prefetcht0", "xgetbv", "xsetbv"):
        return "misc"
    if m in ("psrldq", "pslldq"):
        return "pshift128"
    if m == "int":
        return "trap"
    if m in ("neg", "not", "inc", "dec"):
        return "unary"
    if m in ("cmp", "test"):
        return "cmp"
    if m == "push":
        return "push"
    if m == "pop":
        return "pop"
    if m == "xchg":
        return "xchg"
    if m in ("cdqe", "cwde", "cbw"):
        return "extend_acc"
    if m in ("cqo", "cdq", "cwd"):
        return "sign_acc"
    if m in ("lea",):
        return "lea"
    return "unsupported"
