"""Full binary map: sections, symbols, imports, strings, functions, call graph.

Everything here is derived from objdump output and the raw file; nothing is
guessed.  The map is emitted twice: JSON for tools, S-expressions for the same
AI/human audience that reads the IR.
"""

import json
import re

from . import x86, lift
from .sexpr import dump

SECTION_RE = re.compile(r"^\s*(\d+)\s+(\S+)\s+([0-9a-f]+)\s+([0-9a-f]+)\s+([0-9a-f]+)\s+([0-9a-f]+)")
SYM_A_RE = re.compile(
    r"^\[\s*\d+\]\(sec\s+(\d+)\)\(fl\s+0x[0-9a-f]+\)\(ty\s+(\d+)\)\(scl\s+(\d+)\).*?\s(0x[0-9a-f]+)\s+(\S+)")
SYM_B_RE = re.compile(
    r"^([0-9a-f]{8,16})\s+(\S)\s+(\S+)\s+(\S+)\s+([0-9a-f]{8,16})\s+(\S+)\s*$")
IMPORT_DLL_RE = re.compile(r"^\s*DLL Name:\s*(\S+)")
IMPORT_SYM_RE = re.compile(r"^\s+([0-9a-f]{8}|[0-9a-f]{16})\s+([0-9a-f]{1,4})\s+(\S+)")


def printable_runs(data, minlen=4):
    out, cur, start = [], [], 0
    for i, b in enumerate(data):
        if 32 <= b < 127 or b in (9,):
            if not cur:
                start = i
            cur.append(chr(b))
        else:
            if len(cur) >= minlen:
                out.append(("".join(cur), start))
            cur = []
    if len(cur) >= minlen:
        out.append(("".join(cur), start))
    return out


def parse_sections(text):
    secs = []
    for line in text.splitlines():
        m = SECTION_RE.match(line)
        if not m:
            continue
        idx, name, size, vma, lma, off = m.groups()
        if name in ("Idx", "Name"):
            continue
        secs.append({"index": int(idx), "name": name, "size": int(size, 16),
                     "addr": int(vma, 16), "offset": int(off, 16)})
    return secs


def parse_symbols(text, sections):
    syms = []
    for line in text.splitlines():
        m = SYM_A_RE.match(line)
        if m:
            sec, ty, scl, addr, name = m.groups()
            syms.append({"name": name, "addr": int(addr, 16), "type": int(ty),
                         "section": int(sec), "kind": sym_kind(int(ty)),
                         "scope": "global" if int(scl) in (1, 2) else "local"})
            continue
        m = SYM_B_RE.match(line)
        if m:
            addr, flag, sec, scl, size, name = m.groups()
            if flag in ("d", "D"):     # debug/absolute noise
                continue
            syms.append({"name": name, "addr": int(addr, 16), "size": int(size, 16),
                         "section": sec, "kind": "F" if flag in "tT" else "D",
                         "scope": "global" if flag.isupper() else "local"})
    return syms


def sym_kind(ty):
    return {2: "F", 0: "?", 1: "D", 6: "?"}.get(ty, "?")


def parse_imports(text):
    out, cur = [], None
    in_imports = False
    for line in text.splitlines():
        if line.startswith("The Import Tables"):
            in_imports = True
            continue
        if not in_imports:
            continue
        m = IMPORT_DLL_RE.match(line)
        if m:
            cur = m.group(1)
            continue
        m = IMPORT_SYM_RE.match(line)
        if m and cur and not line.strip().startswith("vma:"):
            sym = m.group(3)
            if sym and sym not in ("Member-Name",):
                out.append({"dll": cur, "name": sym})
    return out


def build_map(disasm_text, headers_text, symbols_text, private_text, binary_path,
              raw_bytes, base=0, max_strings=400):
    secs = parse_sections(headers_text)
    syms = parse_symbols(symbols_text, secs)
    imports = parse_imports(private_text)
    strings = printable_runs(raw_bytes)
    funcs, order = x86.parse_objdump(disasm_text, base)

    lifted, failed = {}, {}
    for name in order:
        try:
            fn = lift.lift_function(name, funcs[name])
            lifted[name] = fn
        except lift.LiftError as exc:
            failed[name] = str(exc)

    # call graph from lifted functions plus raw call instructions
    edges = []
    for name in order:
        for ins in funcs[name]:
            if ins.mnem.startswith("call") and ins.target_sym:
                callee = ins.target_sym.split("+")[0]
                edges.append({"caller": name, "callee": callee, "addr": ins.addr})

    fmeta = []
    for name in order:
        insns = funcs[name]
        fn = lifted.get(name)
        nblocks = len(fn.blocks) if fn else 0
        nedges = sum(len(b.succ) for b in fn.blocks) if fn else 0
        cyclo = (nedges - nblocks + 2) if fn and nblocks else 0
        fmeta.append({
            "name": name,
            "addr": insns[0].addr if insns else 0,
            "insns": len(insns),
            "blocks": nblocks,
            "cyclomatic": cyclo,
            "lift": "ok" if fn else "fail",
            "error": failed.get(name, ""),
            "params": fn.params if fn else [],
            "calls": sorted({e["callee"] for e in edges if e["caller"] == name}),
        })

    m = {
        "binary": binary_path,
        "format": "pe-x86-64" if b"MZ" == raw_bytes[:2] else "elf",
        "base": base,
        "sections": secs,
        "symbols": syms,
        "imports": imports,
        "strings": [{"text": s, "offset": off} for s, off in strings[:max_strings]],
        "strings_total": len(strings),
        "functions": fmeta,
        "edges": edges,
        "stats": {
            "functions": len(order),
            "lifted": len(lifted),
            "failed": len(failed),
            "instructions": sum(len(v) for v in funcs.values()),
            "imports": len(imports),
            "strings": len(strings),
        },
    }
    return m, lifted, failed


def to_sexpr(m):
    lines = ['(:map :binary "%s" :format "%s" :base 0x%x'
             % (m["binary"], m["format"], m["base"])]
    lines.append("  (:stats " + " ".join(":%s %d" % (k, v) for k, v in m["stats"].items()) + ")")
    lines.append("  (:sections")
    for s in m["sections"]:
        lines.append('    (:sec "%s" :addr 0x%x :size 0x%x)'
                     % (s["name"], s["addr"], s["size"]))
    lines.append("  )")
    lines.append("  (:imports")
    for imp in m["imports"]:
        lines.append('    (:import "%s" "%s")' % (imp["dll"], imp["name"]))
    lines.append("  )")
    lines.append("  (:funcs")
    for f in m["functions"]:
        lines.append('    (:fn "%s" :addr 0x%x :insns %d :blocks %d :cyc %d :lift "%s" :params (%s)%s)'
                     % (f["name"], f["addr"], f["insns"], f["blocks"], f["cyclomatic"],
                        f["lift"], " ".join(f["params"]),
                        (' :error "%s"' % f["error"].replace('"', "'")) if f["error"] else ""))
    lines.append("  )")
    lines.append("  (:calls")
    for e in m["edges"]:
        lines.append('    (:call "%s" "%s"%s)' % (e["caller"], e["callee"],
                     (' :at 0x%x' % e["addr"]) if "addr" in e else ""))
    lines.append("  )")
    lines.append("  (:strings")
    for s in m["strings"][:120]:
        txt = s["text"].replace('"', "'")
        lines.append('    (:str 0x%x "%s")' % (s["offset"], txt))
    lines.append("  )")
    lines.append(")")
    return "\n".join(lines) + "\n"


def build_map_pe(pe, objdump_text, binary_path, max_strings=400):
    """Map from a stripped PE: functions via .pdata, imports via PE directories."""
    lifted, failed, insns, names = lift.lift_binary(pe, objdump_text)
    name_of = dict(names)
    fmeta = []
    for fn in lifted + failed:
        blocks = len(fn.blocks) if fn.lifted else 0
        edges = sum(len(b.succ) for b in fn.blocks) if fn.lifted else 0
        fmeta.append({
            "name": fn.name,
            "addr": fn.addr,
            "insns": fn.n_insns,
            "blocks": blocks,
            "cyclomatic": (edges - blocks + 2) if blocks else 0,
            "lift": "ok" if fn.lifted else "fail",
            "error": fn.error,
            "params": fn.params,
            "calls": sorted(set(fn.calls)),
        })
    edges = []
    for fn in lifted:
        for callee in fn.calls:
            edges.append({"caller": fn.name, "callee": callee})
    strings = pe.strings(minlen=5)
    m = {
        "binary": binary_path,
        "format": "pe-x86-64",
        "base": pe.image_base,
        "sections": [{"name": s["name"], "addr": pe.image_base + s["addr"],
                      "size": s["vsize"]} for s in pe.sections],
        "symbols": [{"name": n, "addr": a} for a, n in [(a, n) for a, n in names]],
        "imports": [{"dll": full.split("!")[0], "name": full.split("!")[1]}
                    for _slot, full in pe.imports],
        "strings": [{"text": t, "offset": off} for t, off in strings[:max_strings]],
        "strings_total": len(strings),
        "functions": fmeta,
        "edges": edges,
        "stats": {
            "functions": len(fmeta),
            "lifted": sum(1 for f in fmeta if f["lift"] == "ok"),
            "failed": sum(1 for f in fmeta if f["lift"] != "ok"),
            "instructions": sum(f["insns"] for f in fmeta),
            "imports": len(pe.imports),
            "seh": len(getattr(pe, "unwind", {})),
            "strings": len(strings),
        },
    }
    return m, lifted, failed
