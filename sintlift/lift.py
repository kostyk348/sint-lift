"""CFG construction and x86-64 -> S-expression IR lifting.

IR contract (levels 1-2, deliberately low so nothing is guessed):

  (:module :arch "x86-64" :abi "win64" :base 0x401000)
  (:func add3 :addr 0x401000 :params (:rcx :rdx :r8) :ret :rax :calls ()
    (:bb b0
      (:add :rcx :rdx)
      (:lea :rax (:m :rcx :r8 1 0 8))
      (:jmp b1))
    (:bb b1
      (:ret)))

Every block ends with exactly one explicit terminator - `(:jmp bN)`,
`(:jcc :cond bT bF)` or `(:ret)` - so blocks can be reordered, edited and
re-emitted without hidden fallthrough.

Operand forms
  reg     :rax / :eax / :al        (width is encoded in the name)
  imm     integer                  (already resolved; no hex strings)
  mem     (:m base index scale disp width)
          base: a register name, (:abs ADDR) for resolved rip-relative, or _
"""

from dataclasses import dataclass, field

from . import x86
from .x86 import Reg, Imm, Mem, insn_kind


class LiftError(Exception):
    pass


TEB_BASE = 0x8000     # emulated TEB window inside the lifted address space


@dataclass
class Block:
    addr: int
    ops: list = field(default_factory=list)
    term: str = "fall"            # "fall" | "jmp" | "jcc" | "ret" | "switch"
    cases: list = field(default_factory=list)   # [(target_addr, bid), ...]
    target_addr: int | None = None
    fthrough_addr: int | None = None
    cond: str | None = None
    insns: list = field(default_factory=list)
    bid: int = -1
    target: int | None = None      # block ids, filled by finalize()
    fthrough: int | None = None

    @property
    def succ(self):
        if self.term == "jmp":
            return [self.target]
        if self.term == "jcc":
            return [self.fthrough, self.target]
        return []


@dataclass
class Func:
    name: str
    addr: int
    blocks: list
    calls: list = field(default_factory=list)
    params: list = field(default_factory=list)
    lifted: bool = True
    error: str = ""
    n_insns: int = 0
    gaps: list = field(default_factory=list)   # structural compromises, reported

    def block(self, bid):
        return self.blocks[bid]


# --- operand translation -----------------------------------------------------

def tr(op, insn=None):
    """x86 operand -> IR operand."""
    if isinstance(op, Reg):
        return ":" + op.name
    if isinstance(op, Imm):
        return int(op.value)
    if isinstance(op, Mem):
        width = op.width or 8
        if op.seg in ("gs", "fs"):
            # Win64 TEB / TLS access: the TEB window starts at TEB_BASE, so a
            # register-relative access becomes TEB_BASE + disp + reg*scale
            base = (":" + op.base) if op.base else "_"
            index = (":" + op.index) if op.index else "_"
            if op.base or op.index:
                return ["m", base, index, op.scale, op.disp + TEB_BASE, width]
            return ["m", ["abs", TEB_BASE + op.disp], "_", 1, 0, width]
        if op.seg in ("cs", "ds", "es", "ss"):
            # flat model: these selectors do not change the address
            base = (":" + op.base) if op.base else "_"
            index = (":" + op.index) if op.index else "_"
            return ["m", base, index, op.scale, op.disp, width]
        if op.seg:
            raise LiftError("segment-relative memory not supported: %r" % (op,))
        if op.rip or op.base == "rip":
            if insn is not None and insn.length:
                # objdump prints negative displacements as 0xffffffff...; keep u64
                return ["m", ["abs", (insn.addr + insn.length + op.disp) & ((1 << 64) - 1)],
                        "_", 1, 0, width]
            return ["m", ":rip", "_", 1, op.disp, width]
        return ["m", ":" + op.base if op.base else "_",
                ":" + op.index if op.index else "_",
                op.scale, op.disp, width]
    if isinstance(op, str):
        return op
    raise LiftError("cannot translate operand %r" % (op,))


# --- CFG ---------------------------------------------------------------------

def prescan_switch_targets(insns, ctx):
    """Find `jmp reg` dispatch tables before block construction.

    The table targets must become basic-block leaders, otherwise the CFG never
    contains the case bodies and the switch cannot be resolved.
    """
    import struct as _s
    pe = (ctx or {}).get("pe")
    out = {}
    if pe is None:
        return out
    for i, ins in enumerate(insns):
        if ins.mnem != "jmp" or not ins.ops or not isinstance(ins.ops[0], Reg):
            continue
        for j in range(max(0, i - 10), i):
            prev = insns[j]
            if prev.mnem == "lea" and len(prev.ops) == 2 and isinstance(prev.ops[1], Mem):
                m = prev.ops[1]
                if not m.rip:
                    continue
                table = (prev.addr + (prev.length or 0) + m.disp) & ((1 << 64) - 1)
                targets = []
                for k in range(512):
                    try:
                        off = pe.rva2off((table + k * 4) - pe.image_base)
                        delta = _s.unpack_from("<i", pe.data, off)[0]
                    except Exception:
                        break
                    targets.append((table + delta) & ((1 << 64) - 1))
                if targets:
                    out[ins.addr] = targets
                break
    return out


def build_cfg(insns, extra_leaders=()):
    """Split into basic blocks; targets stay addresses until finalize()."""
    if not insns:
        raise LiftError("empty function")
    idx_of = {ins.addr: i for i, ins in enumerate(insns)}
    leaders = {0}
    for a in extra_leaders:
        if a in idx_of:
            leaders.add(idx_of[a])
    for i, ins in enumerate(insns):
        k = insn_kind(ins)
        if k in ("jcc", "jmp"):
            if ins.target in idx_of:
                leaders.add(idx_of[ins.target])
            if i + 1 < len(insns):
                leaders.add(i + 1)
        elif k == "ret":
            if i + 1 < len(insns):
                leaders.add(i + 1)
    starts = sorted(leaders)
    blocks = []
    for n, st in enumerate(starts):
        end = starts[n + 1] if n + 1 < len(starts) else len(insns)
        blocks.append(Block(insns[st].addr, insns=insns[st:end]))
    return blocks


# --- lifting -----------------------------------------------------------------

def _lift_one_raw(ins, fn, ctx=None):
    """Translate one instruction into IR ops (terminators included as ops)."""
    k = insn_kind(ins)
    m = ins.mnem
    if k == "nop":
        return []
    if k == "ret":
        return [["ret"]]
    if k == "jmp":
        if ins.target is None:
            tgt = _indirect_target(ins, ctx)
            if tgt:
                # tail call: jmp [IAT] == call + ret
                fn.calls.append(tgt)
                return [["call", tgt], ["ret"]]
            src = ins.ops[0] if ins.ops else "?"
            if isinstance(src, Reg):
                # indirect tail dispatch (thunk): structurally lifted, not executable
                fn.gaps.append("indirect jmp :%s at 0x%x" % (src.name, ins.addr))
                return [["jmp-ind", ":" + src.name]]
            raise LiftError("indirect jmp at 0x%x (%s)" % (ins.addr, ins.text))
        return [["jmp", ins.target]]
    if k == "jcc":
        if ins.target is None:
            raise LiftError("jcc without target at 0x%x" % ins.addr)
        return [["jcc", ":" + x86.JCC[m], ins.target]]
    if k == "ssearith":
        w, opname = x86.SSE_ARITH[m]
        dst, src = ins.ops
        return [[":" + opname, w, tr(dst, ins), tr(src, ins)]]
    if k == "ssepack":
        lanes, sw, tw, kind = x86.SSE_PACK[m]
        trunc = 1 if m.startswith("cvtt") else 0
        dst, src = ins.ops
        return [["packcvt", lanes, sw, tw, kind, trunc, tr(dst, ins), tr(src, ins)]]
    if k == "bswap":
        dst = ins.ops[0]
        w = x86.width_of_reg(dst) if hasattr(x86, "width_of_reg") else 4
        return [["bswap", tr(dst, ins), w]]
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
        if isinstance(op, Reg) and op.name.startswith("st"):
            i = _x87_index(op)
            tag = {"fld": "fld-st", "fst": "fst-st", "fstp": "fstp-st"}.get(m, "fld-st")
            return [[":" + tag, i]]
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
        # the stack index is whichever operand is written as st(i):
        #   fmul st, st(2)      -> 2      fdivrp st(1), st -> 1
        idx = 0
        for o in ins.ops:
            if isinstance(o, x86.Reg) and o.name.startswith("st") and any(c.isdigit() for c in o.name):
                idx = _x87_index(o)
                break
        return [[":" + name, idx]]
    if k == "leave":
        return [["leave"]]
    if k == "mov128":
        dst, src = ins.ops
        return [["mov128", tr(dst, ins), tr(src, ins)]]
    if k == "xor128":
        dst, src = ins.ops
        return [["xor128", tr(dst, ins), tr(src, ins)]]
    if k == "call":
        if ins.target_sym:
            callee = ins.target_sym.split("+")[0]
            # mingw IAT thunks are named __imp_<WinAPI>: the import itself is
            # what the host bridge can answer, so strip the pointer prefix
            if callee.startswith("__imp_"):
                callee = callee[6:]
            if callee.startswith("__imp"):
                callee = callee[5:]
            fn.calls.append(callee)
            return [["call", callee]]
        tgt = _indirect_target(ins, ctx)
        if tgt:
            fn.calls.append(tgt)
            return [["call", tgt]]
        if ins.ops and isinstance(ins.ops[0], Reg):
            fn.gaps.append("indirect call via :%s at 0x%x" % (ins.ops[0].name, ins.addr))
            return [["call-ind", tr(ins.ops[0], ins)]]
        if ins.ops and isinstance(ins.ops[0], Mem):
            fn.gaps.append("indirect call via memory at 0x%x" % ins.addr)
            return [["call-ind", tr(ins.ops[0], ins)]]
        if ins.target is not None:
            callee = "sub_%X" % ins.target
            fn.calls.append(callee)
            return [["call", callee]]
        raise LiftError("indirect call at 0x%x (%s)" % (ins.addr, ins.text))
    if k == "mov":
        dst, src = ins.ops
        if not isinstance(dst, (Reg, Mem)):
            raise LiftError("bad mov dst: %s" % ins.text)
        return [["mov", tr(dst, ins), tr(src, ins)]]
    if k == "movzx":
        dst, src = ins.ops
        if not isinstance(dst, Reg):
            raise LiftError("movzx dst not reg: %s" % ins.text)
        return [["movzx", ":" + dst.name, tr(src, ins)]]
    if k == "movsx":
        dst, src = ins.ops
        if not isinstance(dst, Reg):
            raise LiftError("movsx dst not reg: %s" % ins.text)
        tag = "movsxd" if m == "movsxd" else "movsx"
        return [[tag, ":" + dst.name, tr(src, ins)]]
    if k == "lea":
        dst, memop = ins.ops
        if not isinstance(dst, Reg) or not isinstance(memop, Mem):
            raise LiftError("bad lea: %s" % ins.text)
        if memop.rip or memop.base == "rip":
            if not ins.length:
                raise LiftError("lea rip-relative with unknown length at 0x%x" % ins.addr)
            # lea computes an ADDRESS, not a load: keep it as a constant
            return [["mov", ":" + dst.name,
                     ["const", (ins.addr + ins.length + memop.disp) & ((1 << 64) - 1)]]]
        return [["lea", ":" + dst.name, tr(memop, ins)]]
    if k == "alu":
        dst, src = ins.ops
        return [[m, tr(dst, ins), tr(src, ins)]]
    if k == "shift":
        dst, cnt = ins.ops
        opname = {"sal": "shl"}.get(m, m)
        if isinstance(cnt, Reg) and cnt.parent != "rcx":
            raise LiftError("shift count must be cl: %s" % ins.text)
        return [[opname, tr(dst, ins), tr(cnt, ins)]]
    if k == "cmp":
        a, b = ins.ops
        return [[m, tr(a, ins), tr(b, ins)]]
    if k == "unary":
        return [[m, tr(ins.ops[0], ins)]]
    if k == "imul":
        if len(ins.ops) == 1:
            return [["imul1", tr(ins.ops[0], ins)]]
        return [["imul"] + [tr(o, ins) for o in ins.ops]]
    if k == "pshift128":
        return [[":" + m, tr(ins.ops[0], ins), tr(ins.ops[1], ins)]]
    if k == "cmov":
        dst, src = ins.ops
        return [["cmov", ":" + x86.CMOV[m], tr(dst, ins), tr(src, ins)]]
    if k == "setcc":
        return [["setcc", ":" + x86.SETCC[m], tr(ins.ops[0], ins)]]
    if k == "push":
        return [["push", tr(ins.ops[0], ins)]]
    if k == "pop":
        return [["pop", tr(ins.ops[0], ins)]]
    if k == "xchg":
        if len(ins.ops) == 2 and isinstance(ins.ops[0], Reg) and isinstance(ins.ops[1], Reg) \
                and ins.ops[0].parent == ins.ops[1].parent:
            return []  # xchg ax,ax == nop
        return [["xchg", tr(ins.ops[0], ins), tr(ins.ops[1], ins)]]
    if k == "stos":
        w = 1
        if ins.ops and isinstance(ins.ops[0], Mem):
            w = ins.ops[0].width or 1
        elif m.endswith("b"):
            w = 1
        elif m.endswith("w"):
            w = 2
        elif m.endswith("d"):
            w = 4
        elif m.endswith("q"):
            w = 8
        return [["stos", w]]
    if k == "flagset":
        return [[":" + m]]
    if k == "atomic":
        return [[":" + m, tr(ins.ops[0], ins), tr(ins.ops[1], ins)]]
    if k == "bit":
        return [[":" + m, tr(ins.ops[0], ins), tr(ins.ops[1], ins)]]
    if k == "div1":
        return [[":" + m, tr(ins.ops[0], ins)]]
    if k == "mul1":
        return [["mul1", tr(ins.ops[0], ins)]]
    if k == "movsse":
        return [["movsse", tr(ins.ops[0], ins), tr(ins.ops[1], ins)]]
    if k == "movq":
        return [["movq", tr(ins.ops[0], ins), tr(ins.ops[1], ins)]]
    if k == "trap":
        fn.gaps.append("trap at 0x%x" % ins.addr)
        return [["trap"], ["ret"]]
    if k == "misc":
        if m.startswith("prefetch"):
            return []
        fn.gaps.append("%s at 0x%x" % (m, ins.addr))
        return [[":" + m]]
    if k == "extend_acc":
        return [["cdqe"]]
    if k == "sign_acc":
        return [["cqo"]]
    raise LiftError("unsupported instruction at 0x%x: %s" % (ins.addr, ins.text))


def _table_addr(block, ctx):
    """Static resolution of `jmp reg` through the classic relative table.

        lea  rX,[rip+TABLE] ; movsxd rY,[rX+rY*4] ; add rY,rX ; jmp rY

    Reading the table straight from the image makes this a fact, not a guess.
    """
    import struct as _s
    pe = (ctx or {}).get("pe")
    if pe is None:
        return []
    base = None
    for op in block.ops:
        if not isinstance(op, list) or len(op) < 3:
            continue
        # lea rX,[rip+T]  or  mov rX, (:const T)   (lea is lifted to a constant)
        if op[0] in (":lea", ":mov"):
            src = op[2]
            if isinstance(src, list) and src and src[0] == "const":
                base = src[1]
            elif isinstance(src, list) and src and src[0] == "m" and isinstance(src[1], list):
                base = src[1][1]
    if base is None:
        return []
    out = []
    for i in range(512):
        try:
            off = pe.rva2off((base + i * 4) - pe.image_base)
            delta = _s.unpack_from("<i", pe.data, off)[0]
        except Exception:
            break
        out.append((base + delta) & ((1 << 64) - 1))
    return out


def _x87_index(reg):
    """st(3) / st3 / st -> index."""
    name = reg.name if hasattr(reg, "name") else str(reg)
    digits = "".join(c for c in name if c.isdigit())
    return int(digits) if digits else 0


def _indirect_target(ins, ctx):
    """Resolve `call/jmp QWORD PTR [rip+X]` via IAT, else via a static pointer."""
    if not ctx or not ins.ops:
        return None
    op = ins.ops[0]
    if isinstance(op, Mem) and (op.rip or op.base == "rip"):
        slot = ins.addr + (ins.length or 0) + op.disp
        hit = ctx.get("iat", {}).get(slot)
        if hit:
            return hit
        pe = ctx.get("pe")
        if pe is not None:
            try:
                off = pe.rva2off(slot - pe.image_base)
                val = int.from_bytes(pe.data[off:off + 8], "little")
            except Exception:
                return None
            for begin, end in pe.functions:
                if begin <= val < end:
                    return "sub_%X" % val
        return None
    return None


def _lift_one(ins, fn, ctx=None):
    """Wrap raw ops so every op head is an IR keyword (`:add`, `:ret`, ...)."""
    return [[":" + o[0]] + list(o[1:]) if o and isinstance(o[0], str) else o
            for o in _lift_one_raw(ins, fn, ctx)]


def lift_function(name, insns, ctx=None):
    sw = prescan_switch_targets(insns, ctx)
    extra = set()
    for tg in sw.values():
        extra.update(tg)
    raw = build_cfg(insns, extra)
    fn = Func(name, insns[0].addr, [], n_insns=len(insns))
    by_addr = {b.addr: b for b in raw}

    for b in raw:
        for ins in b.insns:
            ops = _lift_one(ins, fn, ctx)
            b.ops.extend(ops)
            last = ops[-1] if ops else None
            if last and last[0].lstrip(":") in ("ret", "jmp", "jcc", "jmp-ind"):
                b.term = last[0].lstrip(":")
                if b.term == "jmp-ind":
                    addrs = _table_addr(b, ctx)
                    if addrs:
                        b.term = "switch"
                        b.cases = addrs
                    else:
                        b.term = "ret"
                        b.ops.append([":ret"])
                    break
                if b.term == "jmp":
                    b.target_addr = last[1]
                elif b.term == "jcc":
                    b.cond = last[1].lstrip(":")
                    b.target_addr = last[2]
                break

    # prune unreachable blocks (compiler padding and cold fragments)
    reach, stack = set(), [raw[0]]
    while stack:
        b = stack.pop()
        if id(b) in reach:
            continue
        reach.add(id(b))
        if b.term == "jcc":
            nxt = by_addr.get(b.insns[-1].addr + b.insns[-1].length)
            if nxt is not None:
                stack.append(nxt)
            tgt = by_addr.get(b.target_addr)
            if tgt is not None:
                stack.append(tgt)
        elif b.term == "switch":
            for a in b.cases:
                t = by_addr.get(a)
                if t is not None:
                    stack.append(t)
        elif b.term not in ("ret",):
            nxt = by_addr.get(b.insns[-1].addr + b.insns[-1].length)
            if nxt is not None:
                stack.append(nxt)
    kept = [b for b in raw if id(b) in reach]

    # renumber in address order and resolve edges
    kept.sort(key=lambda b: b.addr)
    for i, b in enumerate(kept):
        b.bid = i
    addr_to_bid = {b.addr: b.bid for b in kept}
    fn.blocks = kept
    for b in kept:
        if b.term == "switch":
            mapped = [(a, addr_to_bid[a]) for a in b.cases if a in addr_to_bid]
            if mapped:
                b.cases = mapped
                # the indirect jump is now an explicit switch
                b.ops = [op for op in b.ops
                         if not (isinstance(op, list) and op and op[0] == ":jmp-ind")]
            else:
                b.term = "ret"
                b.cases = []
                b.ops.append([":ret"])
                fn.gaps.append("unresolved jump table at 0x%x" % b.addr)
    for b in kept:
        if b.term == "fall":
            nxt = by_addr.get(b.insns[-1].addr + b.insns[-1].length)
            if nxt is None or nxt.addr not in addr_to_bid:
                # function ends without a terminator (padding, EH split, noreturn):
                # make it explicit instead of guessing control flow
                b.ops.append([":ret"])
                b.term = "ret"
                fn.gaps.append("implicit ret at 0x%x" % b.addr)
                continue
            b.fthrough = addr_to_bid[nxt.addr]
        elif b.term == "jmp":
            if b.target_addr not in addr_to_bid:
                # tail call: jmp <other function> == call + ret
                tgt = b.target_addr or 0
                sym = getattr(b.insns[-1], "target_sym", None) if b.insns else None
                name = (sym.split("+")[0] if sym else "sub_%X" % tgt)
                if b.ops and isinstance(b.ops[-1], list) and b.ops[-1][0].lstrip(":") == "jmp":
                    b.ops.pop()
                b.ops.append([":call", name])
                b.ops.append([":ret"])
                b.term = "ret"
                fn.calls.append(name)
                fn.gaps.append("tail call to 0x%x" % tgt)
                continue
            b.target = addr_to_bid[b.target_addr]
        elif b.term == "jcc":
            if b.target_addr not in addr_to_bid:
                raise LiftError("jcc at 0x%x leaves the function" % b.addr)
            b.target = addr_to_bid[b.target_addr]
            nxt = by_addr.get(b.insns[-1].addr + b.insns[-1].length)
            if nxt is None or nxt.addr not in addr_to_bid:
                raise LiftError("jcc at 0x%x with no fallthrough" % b.addr)
            b.fthrough = addr_to_bid[nxt.addr]
    # a kept function must still be able to terminate
    fn.params = guess_params(fn)
    return fn


# --- parameter recovery ------------------------------------------------------

ARG_REGS = [":rcx", ":rdx", ":r8", ":r9"]


def _reads_writes(op):
    kind = op[0]
    reads, writes = set(), set()

    def regs(x, into):
        if isinstance(x, str) and x.startswith(":"):
            into.add(x)
        elif isinstance(x, list) and x and x[0] == "m":
            for part in x[1:3]:
                if isinstance(part, str) and part.startswith(":"):
                    into.add(part)

    if kind in ("mov", "lea", "movzx", "movsx"):
        regs(op[2], reads)
        regs(op[1], writes)
    elif kind in ("add", "sub", "and", "or", "xor", "shl", "shr", "sar", "rol", "ror",
                  "neg", "not", "inc", "dec", "imul"):
        for o in op[1:]:
            regs(o, reads)
        regs(op[1], writes)
    elif kind in ("cmp", "test"):
        for o in op[1:]:
            regs(o, reads)
    elif kind == "cmov":
        regs(op[2], reads)
        regs(op[3], reads)
        regs(op[2], writes)
    elif kind == "setcc":
        regs(op[2], writes)
    elif kind == "push":
        regs(op[1], reads)
    elif kind == "pop":
        regs(op[1], writes)
    elif kind == "xchg":
        for o in op[1:]:
            regs(o, reads)
            regs(o, writes)
    elif kind == "ret":
        reads.add(":rax")
    elif kind == "call":
        reads.update(ARG_REGS)
        writes.update({":rax", ":rcx", ":rdx", ":r8", ":r9", ":r10", ":r11"})
    return reads, writes


def guess_params(fn):
    """Heuristic: an ABI arg register read before any write is a parameter.

    Honest limitation: scanned linearly; manifest prototypes override this.
    """
    first = {}
    for b in fn.blocks:
        for op in b.ops:
            r, w = _reads_writes(op)
            for reg in ARG_REGS:
                if reg in r and reg not in first:
                    first[reg] = "r"
            for reg in ARG_REGS:
                if reg in w and reg not in first:
                    first[reg] = "w"
    return [r for r in ARG_REGS if first.get(r) == "r"]


# --- IR emission -------------------------------------------------------------

def _dump(x):
    from .sexpr import dump
    return dump(x)


def func_ir(fn):
    out = ['(:func %s :addr 0x%x :params (%s) :ret :rax :calls (%s)'
           % (fn.name, fn.addr, " ".join(fn.params),
              " ".join('"%s"' % c for c in fn.calls))]
    for b in fn.blocks:
        out.append("  (:bb b%d :at 0x%x" % (b.bid, getattr(b, "addr", 0)))
        for op in b.ops:
            if isinstance(op[0], str) and op[0].lstrip(":") in ("ret", "jmp", "jcc"):
                continue
            out.append("    " + _dump(op))
        if b.term == "ret":
            out.append("    (:ret))")
        elif b.term == "switch":
            reg = "rax"
            for op in reversed(b.ops):
                if isinstance(op, list) and op and op[0] == ":jmp-ind":
                    reg = str(op[1]).lstrip(":")
                    break
            cases = " ".join("0x%x b%d" % (a, bid) for a, bid in b.cases)
            out.append("    (:switch :%s %s))" % (reg, cases))
        elif b.term == "jmp":
            out.append("    (:jmp b%d))" % b.target)
        elif b.term == "jcc":
            out.append("    (:jcc :%s b%d b%d))" % (b.cond, b.target, b.fthrough))
        else:
            out.append("    (:jmp b%d))" % b.fthrough)
    out.append(")")
    return "\n".join(out)


def module_ir(fn_list, arch="x86-64", abi="win64", base=0, source="", image_base=0):
    head = ('(:module :arch "%s" :abi "%s" :base 0x%x :image_base 0x%x :source "%s")'
            % (arch, abi, base, image_base, source))
    return head + "\n\n" + "\n\n".join(func_ir(f) for f in fn_list) + "\n"


# --- module driver -----------------------------------------------------------

def lift_module(objdump_text, base=0, ctx=None):
    funcs, order = x86.parse_objdump(objdump_text, base)
    lifted, failed = [], []
    for name in order:
        try:
            lifted.append(lift_function(name, funcs[name], ctx))
        except LiftError as exc:
            addr = funcs[name][0].addr if funcs[name] else 0
            failed.append(Func(name, addr, [], lifted=False, error=str(exc),
                               n_insns=len(funcs[name])))
    return lifted, failed, funcs, order


def _slice_function(insns, addrs, start, known_starts, limit=800):
    """Instructions of a function that has no .pdata entry (leaf/CRT helper)."""
    import bisect
    lo = bisect.bisect_left(addrs, start)
    if lo >= len(insns) or insns[lo].addr != start:
        return []
    out = []
    pending_max = start          # farthest forward branch target seen so far
    i = lo
    while i < len(insns) and i - lo < limit:
        ins = insns[i]
        if out and ins.addr in known_starts:
            break
        out.append(ins)
        tgt = getattr(ins, "target", None)
        if tgt and tgt > start:
            pending_max = max(pending_max, tgt)
        i += 1
        # a ret ends the function only when no forward branch jumps past it
        if insn_kind(ins) == "ret" and ins.addr >= pending_max:
            break
    return out


def lift_binary(pe, objdump_text, ctx=None):
    """Lift a symbol-less PE using .pdata function ranges (release binaries).

    Returns (lifted, failed, insns, names) where names maps addr -> name.
    """
    import bisect

    insns = x86.parse_objdump_flat(objdump_text, 0)
    addrs = [i.addr for i in insns]
    ctx = dict(ctx or {})
    ctx.setdefault("iat", getattr(pe, "iat", {}))
    ctx.setdefault("pe", pe)
    lifted, failed, names = [], [], []

    # called targets that have no .pdata record (leaf helpers, CRT internals):
    # lift them too, otherwise those calls fall through to a zero stub
    known_starts = {b for b, _e in pe.functions}
    covered = list(pe.functions)
    extra = []
    for ins in insns:
        if ins.mnem.startswith("call") and ins.target:
            t = ins.target
            if t in known_starts or any(b <= t < e for b, e in covered) or t in extra:
                continue
            extra.append(t)
    for t in extra:
        sl = _slice_function(insns, addrs, t, known_starts)
        if len(sl) < 2:
            continue
        known_starts.add(t)
        try:
            fn = lift_function("sub_%X" % t, sl, ctx)
            lifted.append(fn)
            names.append((t, fn.name))
        except LiftError:
            pass

    for begin, end in pe.functions:
        lo = bisect.bisect_left(addrs, begin)
        hi = bisect.bisect_left(addrs, end)
        while hi > lo and insns[hi - 1].mnem in ("int3", "nop"):
            hi -= 1
        if lo >= hi:
            continue
        name = pe.exports.get(begin - pe.image_base) if pe is not None else None
        name = name or ("sub_%X" % begin)
        names.append((begin, name))
        try:
            lifted.append(lift_function(name, insns[lo:hi], ctx))
        except LiftError as exc:
            failed.append(Func(name, begin, [], lifted=False, error=str(exc),
                               n_insns=hi - lo))
    return lifted, failed, insns, names
