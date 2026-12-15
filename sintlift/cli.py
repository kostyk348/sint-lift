"""sintlift command line: lift, map, run, test, hot, repl."""

import argparse
import json
import os
import subprocess
import sys
import time

from . import binmap, cemit, ir as irmod, lift, vm as vmmod, x86, tools


def _gcc():
    return tools.require("gcc", tools.gcc())


def _objdump():
    return tools.require("objdump", tools.objdump())


def sh(*args, cwd=None, quiet=True):
    p = subprocess.run(args, capture_output=True, text=True, cwd=cwd)
    if p.returncode != 0:
        raise SystemExit("command failed: %s\n%s" % (" ".join(args), p.stderr[:3000]))
    return p.stdout


def objdump_disasm(binary):
    return sh(_objdump(), "-d", "-M", "intel", "--no-show-raw-insn", binary)


def cmd_lift(args):
    text = objdump_disasm(args.binary)
    base = args.base or 0
    # PE with .pdata: function boundaries must come from the exception
    # directory, because release binaries carry no symbols at all
    pe = None
    try:
        from . import pe as pemod
        cand = pemod.PE(args.binary)
        if len(cand.functions) >= 4:
            pe = cand
    except Exception:
        pe = None
    if pe is not None:
        lifted, failed, raw, order = lift.lift_binary(pe, text)
        base = 0
        src = lift.module_ir(lifted, base=0, source=os.path.basename(args.binary),
                             image_base=pe.image_base)
    else:
        ctx = {"pe": pe} if pe is not None else None
        lifted, failed, raw, order = lift.lift_module(text, base=base, ctx=ctx)
        src = lift.module_ir(lifted, base=base, source=os.path.basename(args.binary))
    out = args.output or os.path.splitext(args.binary)[0] + ".sx"
    with open(out, "w", encoding="utf-8") as f:
        f.write(src)
    n_insns = sum(f.n_insns for f in lifted)
    print("lifted %d/%d functions (%d instructions) -> %s"
          % (len(lifted), len(order), n_insns, out))
    for f in failed:
        print("  FAILED %-20s %s" % (f.name, f.error))
    return 0 if not failed or not args.strict else 1


def cmd_map(args):
    binary = args.binary
    raw = open(binary, "rb").read()
    text = objdump_disasm(binary)
    try:
        from . import pe as pemod
        pe = pemod.PE(binary)
        m, lifted, failed = binmap.build_map_pe(pe, text, os.path.basename(binary),
                                                max_strings=args.max_strings)
    except Exception:
        m, lifted, failed = binmap.build_map(
            text, sh(_objdump(), "-h", binary), sh(_objdump(), "-t", binary),
            sh(_objdump(), "-p", binary), os.path.basename(binary), raw,
            base=args.base or 0, max_strings=args.max_strings)
    stem = os.path.splitext(os.path.basename(binary))[0]
    js = args.json or os.path.join(os.getcwd(), stem + ".map.json")
    sx = args.sx or os.path.join(os.getcwd(), stem + ".map.sx")
    with open(js, "w", encoding="utf-8") as f:
        json.dump(m, f, indent=1)
    with open(sx, "w", encoding="utf-8") as f:
        f.write(binmap.to_sexpr(m))
    s = m["stats"]
    print("map: %d functions (%d lifted), %d instructions, %d imports, %d strings"
          % (s["functions"], s["lifted"], s["instructions"], s["imports"], s["strings"]))
    print("  -> %s\n  -> %s" % (js, sx))
    return 0


def cmd_run(args):
    src = open(args.ir, encoding="utf-8").read()
    mod = irmod.load(src)
    fn = mod.func(args.function)
    m = vmmod.VM(mod)
    argv = [int(x, 0) for x in args.args]
    m.regs["rsp"] = vmmod.STACK_TOP - 8
    for reg, val in zip(("rcx", "rdx", "r8", "r9"), argv + [0] * (4 - len(argv))):
        m.set_reg(reg, val)
    t0 = time.perf_counter()
    m._run(fn)
    dt = (time.perf_counter() - t0) * 1e6
    print("rax = %d (0x%x)  steps=%d  %.1f us"
          % (m.regs["rax"], m.regs["rax"], m.steps, dt))
    if m.unknown_calls:
        print("unknown callees (returned 0): %s" % sorted(set(m.unknown_calls)))
    return 0


def cmd_lift_pe(args):
    """Lift a symbol-less PE using .pdata ranges (release binaries)."""
    from . import pe as pemod
    pe = pemod.PE(args.binary)
    text = objdump_disasm(args.binary)
    lifted, failed, insns, names = lift.lift_binary(pe, text)
    src = lift.module_ir(lifted, base=0, source=os.path.basename(args.binary),
                         image_base=pe.image_base)
    out = args.output or os.path.splitext(args.binary)[0] + ".sx"
    with open(out, "w", encoding="utf-8") as f:
        f.write(src)
    gaps = sum(len(f.gaps) for f in lifted)
    print("lifted %d functions (%d instructions), %d structural gaps -> %s"
          % (len(lifted), sum(f.n_insns for f in lifted), gaps, out))
    for f in failed[:10]:
        print("  FAILED %-20s %s" % (f.name, f.error))
    return 0


def cmd_emit(args):
    mod = irmod.load(open(args.ir, encoding="utf-8").read())
    out = args.output or os.path.splitext(args.ir)[0] + ".c"
    src = cemit.emit_module(mod, export=args.export)
    with open(out, "w", encoding="utf-8") as f:
        f.write(src)
    print("emitted %d functions -> %s (%d KiB)"
          % (len(mod.order), out, len(src) // 1024))
    if args.compile:
        cc = args.cc or _gcc()
        t0 = time.perf_counter()
        p = subprocess.run([cc, "-c", "-O1", "-w", "-o", os.path.splitext(out)[0] + ".o", out],
                           capture_output=True, text=True)
        dt = (time.perf_counter() - t0) * 1000
        if p.returncode != 0:
            print("gcc FAILED in %.0f ms: %s" % (dt, p.stderr[:3000]))
            return 1
        print("gcc -c: OK in %.0f ms -> %s.o" % (dt, os.path.splitext(out)[0]))
    return 0


def cmd_build(args):
    from . import build as buildmod
    args4 = [int(x, 0) for x in (args.args or [])] + [0, 0, 0, 0]
    exe, ms = buildmod.build(args.ir, args.entry, out_exe=args.output,
                             image=args.image, args=args4[:4], keep_sources=True,
                             cc=args.cc or _gcc())
    print("built %s in %.0f ms" % (exe, ms))
    if args.run:
        rc, out, err = buildmod.run_exe(exe, args.entry, args4[:4])
        print(out or err)
        print("exit", rc)
    return 0


def cmd_test(args):
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    p = subprocess.run([sys.executable, os.path.join(here, "tests", "harness.py")],
                       cwd=here)
    return p.returncode


def cmd_hot(args):
    from . import hot
    h = hot.HotModule(args.ir, args.workdir or os.path.dirname(os.path.abspath(args.ir)))
    ms = h.reload()
    print("gen %d built+loaded in %.0f ms (%s)" % (h.gen, ms, h.path))
    idx = h.index_of(args.function)
    res = h.call_raw(idx, [int(x, 0) for x in args.args])
    print("%s(%s) = %d" % (args.function, ", ".join(args.args), res))
    print("watching %s for edits (Ctrl-C to stop)" % h.ir_path)
    mtime = os.path.getmtime(h.ir_path)
    try:
        while True:
            time.sleep(args.interval)
            t = os.path.getmtime(h.ir_path)
            if t == mtime:
                continue
            mtime = t
            try:
                ms = h.reload()
                res = h.call_raw(h.index_of(args.function), [int(x, 0) for x in args.args])
                print("[reload] gen %d in %.0f ms -> %s = %d"
                      % (h.gen, ms, args.function, res))
            except Exception as exc:
                print("[reload] FAILED: %s" % exc)
    except KeyboardInterrupt:
        print("stopped after %d generation(s)" % h.gen)
    return 0


def cmd_runapp(args):
    """Execute the binary's entry point in the VM and report how far it gets."""
    from . import hostimports, lift as liftmod, pe as pemod, vm as vmmod, x86 as x86mod
    pe = pemod.PE(args.binary)
    if getattr(args, "load_ir", None):
        mod = irmod.load(open(args.load_ir, encoding="utf-8").read())
        lifted = list(mod.funcs.values())
        text = ""
        irp = args.load_ir
    else:
        text = objdump_disasm(args.binary)
        lifted, failed, insns, names = liftmod.lift_binary(pe, text)
    if not getattr(args, "load_ir", None):
        irp = args.ir or os.path.splitext(os.path.basename(args.binary))[0] + ".sx"
        with open(irp, "w", encoding="utf-8") as f:
            f.write(liftmod.module_ir(lifted, source=os.path.basename(args.binary),
                                      image_base=pe.image_base))
        mod = irmod.load(open(irp, encoding="utf-8").read())
    else:
        mod = irmod.load(open(args.load_ir, encoding="utf-8").read())
        irp = args.load_ir
    entry_va = pe.image_base + pe.entry_rva
    cands = [f for f in lifted if f.addr == entry_va]
    if not cands:
        cands = sorted([f for f in lifted if f.addr <= entry_va < f.addr + 0x2000],
                       key=lambda f: f.addr)
    if not cands:
        print("entry 0x%x is not inside any lifted function" % entry_va)
        return 2
    entry = cands[-1].name
    # symbol aliases: calls are recorded by objdump symbol names
    try:
        import re as _re
        sym = {}
        for line in text.splitlines():
            m = _re.match(r"^([0-9a-fA-F]+) <([^>]+)>:", line)
            if m:
                sym["sub_%X" % int(m.group(1), 16)] = m.group(2)
        added = 0
        for sub_name, sym_name in sym.items():
            fn = mod.funcs.get(sub_name)
            if fn is not None and sym_name not in mod.funcs:
                mod.funcs[sym_name] = fn
                added += 1
        import os as _os3
        if _os3.environ.get("SINTLIFT_DEBUG_ALIAS"):
            print("[alias] symbols=%d added=%d" % (len(sym), added))
    except Exception as exc:
        import os as _os4
        if _os4.environ.get("SINTLIFT_DEBUG_ALIAS"):
            print("[alias] failed: %s" % str(exc)[:100])

    backend = getattr(args, "backend", "portable")
    host = hostimports.HostImports(backend=backend) if backend != "none" else None
    vm = vmmod.VM(mod, host=host, pe=pe)
    vm.max_steps = args.steps
    vm.depth_limit = 32
    hdr = pe.data[:pe.size_of_headers]
    vm.mem[0:len(hdr)] = hdr
    for s in pe.sections:
        n = min(s["rawsize"], s["vsize"] or s["rawsize"]) if s["rawsize"] else 0
        if n:
            vm.mem[s["addr"]:s["addr"] + n] = pe.data[s["rawptr"]:s["rawptr"] + n]
    trace_n = int(getattr(args, "trace", 0) or 0)
    if trace_n:
        stack, printed = [], [0]
        orig_call = vm.call

        def traced(name, args_, site=None):
            stack.append(name)
            try:
                res = orig_call(name, args_) if site is None else orig_call(name, args_, site)
            finally:
                stack.pop()
            if printed[0] < trace_n:
                printed[0] += 1
                print("  %s%-34s ret=%#x" % ("  " * min(len(stack), 8),
                                             name.split("!")[-1][:34], res & 0xFFFFFFFF))
            return res

        vm.call = traced

    if not getattr(args, "load_ir", None) and text:
        import bisect as _bisect
        addrs = [i.addr for i in insns]
        code = [sec for sec in pe.sections
                if sec["vsize"] and (sec.get("exec") or sec.get("flags", 0) & 0x20000000
                                     or sec.get("name") == ".text")]
        if not code:
            code = pe.sections
        base = pe.image_base
        lo_code = min(base + sec["addr"] for sec in code)
        hi_code = max(base + sec["addr"] + sec["vsize"] for sec in code)

        def lazy_lift(target):
            """Lift a function on demand (code reachable only by indirect jump)."""
            import os as _os
            if _os.environ.get("SINTLIFT_DEBUG_LAZY"):
                print("[lazy] target=%#x range=%#x..%#x" % (target, lo_code, hi_code))
            if not (lo_code <= target <= hi_code + 0x1000):
                return None
            i = _bisect.bisect_left(addrs, target)
            if i >= len(insns) or insns[i].addr != target:
                return None
            window = []
            for ins in insns[i:i + 600]:
                window.append(ins)
                if x86mod.insn_kind(ins) == "ret":
                    break
            try:
                fn = liftmod.lift_function("sub_%X" % target, window, {"pe": pe})
            except Exception as exc:
                import os as _os2
                if _os2.environ.get("SINTLIFT_DEBUG_LAZY"):
                    print("[lazy] lift failed: %s: %s" % (type(exc).__name__, str(exc)[:120]))
                return None
            text_fn = liftmod.module_ir([fn], source="lazy", image_base=pe.image_base)
            temp = irmod.load(text_fn)
            mod.funcs[fn.name] = temp.funcs[fn.name]
            if _os.environ.get("SINTLIFT_DEBUG_LAZY"):
                print("[lazy] lifted %s -> IR" % fn.name)
            return fn.name

        vm.lazy = lazy_lift

    try:
        bound = vm.bind_imports(pe)
        print("IAT bound: %d imports" % bound)
    except Exception as exc:
        print("IAT bind failed: %s" % str(exc)[:120])
    vm.regs["rsp"] = vmmod.STACK_TOP - 8
    vm.regs["rcx"] = pe.image_base      # hInstance placeholder
    vm.mem[vmmod.STACK_TOP - 0x40000:vmmod.STACK_TOP] = bytes(0x40000)
    t0 = time.perf_counter()
    status = "returned"
    err = ""
    call_name = getattr(args, "func_name", None)
    if call_name:
        if call_name not in mod.funcs:
            print("function %s is not in the lifted module" % call_name)
            return 2
        vals = [int(x, 0) for x in (args.args or [])] + [0, 0, 0, 0]
        if not args.args:
            vals = [pe.image_base, 0, 0, 1]      # hInstance, prev, cmd, SW_SHOW
    try:
        if call_name:
            vm.call(call_name, vals[:4])
        else:
            vm._run(mod.func(entry))
    except Exception as exc:
        status = "stopped"
        err = str(exc)[:300]
    dt = (time.perf_counter() - t0) * 1000
    print("entry:  %s (0x%x)" % (entry, entry_va))
    print("ran:    %d steps, %d calls, %.1f ms -> %s" % (vm.steps, len(vm.calls), dt, status))
    if vm.calls:
        print("first calls: " + " -> ".join(c[1] for c in vm.calls[:6]))
    if getattr(vm, "host", None) and vm.host.calls:
        print("host imports hit: %d call(s), %d distinct" % (sum(vm.host.calls.values()),
                                                             len(vm.host.calls)))
        print("  " + ", ".join(sorted(vm.host.calls)[:8]))
    if vm.unknown_calls:
        print("unresolved imports: %s" % sorted(set(vm.unknown_calls))[:6])
    if backend == "real" and getattr(host, "win32", None) is not None:
        print("win32 backend events:")
        for line in host.win32.log[-12:]:
            print("  " + line)
    pump_s = float(getattr(args, "pump", 0) or 0)
    if pump_s and backend == "real" and getattr(host, "win32", None) and host.win32.hwnds:
        import ctypes
        from . import win32real as wr
        hwnd, guest = next(iter(host.win32.hwnds.items()))
        pname = host.win32._guest_wndproc(vm, guest)
        print("pumping messages for hwnd %#x -> %s" % (hwnd, pname))
        msg = wr.wintypes.MSG()
        deadline = time.time() + pump_s
        while time.time() < deadline:
            if wr.user32.GetMessageW(ctypes.byref(msg), None, 0, 0) <= 0:
                break
            if int(getattr(msg, "message", 0)) == 0x0012:
                break
            try:
                vm.call(pname, [int(getattr(msg, "hwnd", 0) or 0),
                                int(getattr(msg, "message", 0)),
                                int(getattr(msg, "wParam", 0)),
                                int(getattr(msg, "lParam", 0))])
            except Exception as exc:
                print("  dispatch fault: %s" % str(exc)[:110])
        print("paints: %d" % host.win32.paints)
    if err:
        print("stopped at: %s" % err)
    print("IR written to %s" % irp)
    return 0 if status == "returned" else 1


def cmd_hotpatch(args):
    """Rewrite one lifted function in the IR (live edit, binary untouched)."""
    from . import hotpatch as hp
    out = hp.patch_file(args.ir, args.fn, args.ret, out=args.out)
    print("patched %s -> %s (returns %#x)" % (args.fn, out, args.ret & 0xFFFFFFFF))
    return 0


def cmd_pipeline(args):
    """One command: lift -> map -> run, with the chosen runtime backend."""
    from .framework import Pipeline
    import json as _json
    p = Pipeline(args.binary, workdir=args.workdir, backend=args.backend,
                 steps=args.steps, verbose=args.verbose)
    p.lift(force=args.force)
    out = {"binary": args.binary, "backend": args.backend}
    out["lift"] = p.lift_report
    if not args.skip_run:
        out["run"] = p.run(func=args.func_name, pump=args.pump, trace=args.trace,
                           scene=(args.out if args.backend == "render" else None))
    if args.json:
        print(_json.dumps(out, indent=2, ensure_ascii=False, default=str))
    else:
        lr = out["lift"]
        print("lint  : %s functions (%s failed, %s gaps) -> %s"
              % (lr.get("functions"), lr.get("failed"), lr.get("gaps"), lr.get("ir")))
        r = out.get("run")
        if r:
            print("run   : %s  steps=%d calls=%d -> %#x%s  (%.1f ms)"
                  % (r["function"], r["steps"], r["calls"], r["result"],
                     "  stopped: " + r["stopped"] if r["stopped"] else "", r["ms"]))
            print("window: %d created, %d paints" % (r["windows"], r["paints"]))
            if r.get("texts"):
                print("drawn : " + " | ".join(t[2] for t in r["texts"][:4]))
            if r.get("scene"):
                print("scene : %s" % r["scene"])
            miss = r.get("missing_apis") or []
            if miss:
                print("missing APIs (%d): %s" % (len(miss), ", ".join(miss[:8])))
            for ev in r["backend_events"][-6:]:
                print("   " + ev)
    return 0


def cmd_doctor(args):
    od, cc = tools.doctor()
    if not od or not cc:
        print("install GNU binutils (objdump) and gcc, or set SINTLIFT_OBJDUMP / SINTLIFT_GCC")
        return 1
    return 0


def cmd_demo(args):
    """End-to-end demo on the bundled corpus: lift -> run -> build -> execute."""
    import tempfile
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    src = os.path.join(here, "corpus", "corpus.c")
    if not os.path.isfile(src):
        raise SystemExit("corpus/corpus.c not found next to the package")
    cc = _gcc()
    work = args.workdir or tempfile.mkdtemp(prefix="sintlift-demo-")
    os.makedirs(work, exist_ok=True)
    obj = os.path.join(work, "corpus.o")
    irp = os.path.join(work, "corpus.sx")
    print("[1/4] compile corpus + lift to S-expressions")
    subprocess.run([cc, "-O2", "-g", "-fno-asynchronous-unwind-tables",
                    "-fno-stack-protector", "-c", src, "-o", obj], check=True)
    cmd_lift(argparse.Namespace(binary=obj, output=irp, base=None, strict=False))
    print("[2/4] execute lifted functions in the VM")
    mod = irmod.load(open(irp, encoding="utf-8").read())
    for name, argv in (("add3", [1, 2, 3]), ("crc32_step", [4294967295, 49]), ("fib", [10])):
        m = vmmod.VM(mod)
        m.regs["rsp"] = vmmod.STACK_TOP - 8
        for reg, val in zip(("rcx", "rdx", "r8", "r9"), argv + [0] * 4):
            m.set_reg(reg, val)
        m._run(mod.func(name))
        print("      %s(%s) = %d" % (name, ", ".join(map(str, argv)), m.regs["rax"]))
    print("[3/4] link the IR into a runnable .exe")
    from . import build as buildmod
    exe, ms = buildmod.build(irp, "crc32_step", args=[4294967295, 49, 0, 0], cc=cc)
    print("      built in %.0f ms: %s" % (ms, exe))
    print("[4/4] run the generated executable")
    rc, out, err = buildmod.run_exe(exe, None, [])
    print("      " + (out or err))
    print("demo complete; workspace: %s" % work)
    return 0


def cmd_app(args):
    from . import app as appmod
    return appmod.run_shell(args.binary, args.ir)


def cmd_repl(args):
    src = open(args.ir, encoding="utf-8").read()
    mod = irmod.load(src)
    print("sintlift repl: %d functions: %s" % (len(mod.order), ", ".join(mod.order)))
    print("usage: <fn> arg1 arg2 ...   |   :list   |   :reload   |   :ir <fn>   |   quit")
    while True:
        try:
            line = input("ir> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not line:
            continue
        if line in ("quit", "q", ":q"):
            return 0
        if line == ":list":
            print(" ".join(mod.order))
            continue
        if line == ":reload":
            mod = irmod.load(open(args.ir, encoding="utf-8").read())
            print("reloaded %d functions" % len(mod.order))
            continue
        if line.startswith(":ir "):
            name = line[4:].strip()
            fn = mod.func(name)
            for bid in fn.order:
                b = fn.blocks[bid]
                print("  %s: %s %s" % (bid, " ".join(map(str, b.ops)),
                                       {"ret": "ret", "jmp": "-> " + str(b.target),
                                        "jcc": "j%s -> %s else %s" % (b.cond, b.target, b.fthrough)}[b.term]))
            continue
        parts = line.split()
        name, argv = parts[0], parts[1:]
        fn = mod.func(name)
        m = vmmod.VM(mod)
        m.regs["rsp"] = vmmod.STACK_TOP - 8
        for reg, val in zip(("rcx", "rdx", "r8", "r9"), [int(x, 0) for x in argv] + [0] * 4):
            m.set_reg(reg, val)
        m._run(fn)
        print("= %d (0x%x)" % (m.regs["rax"], m.regs["rax"]))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="sintlift", description="ASM -> S-expression IR lifter")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("lift", help="lift a binary (objdump) to S-expression IR")
    p.add_argument("binary")
    p.add_argument("-o", "--output")
    p.add_argument("--base", type=lambda x: int(x, 0))
    p.add_argument("--strict", action="store_true", help="exit 1 if any function fails")
    p.set_defaults(func=cmd_lift)

    p = sub.add_parser("map", help="full binary map: sections, symbols, imports, strings, callgraph")
    p.add_argument("binary")
    p.add_argument("--json")
    p.add_argument("--sx")
    p.add_argument("--base", type=lambda x: int(x, 0))
    p.add_argument("--max-strings", type=int, default=400)
    p.set_defaults(func=cmd_map)

    p = sub.add_parser("run", help="execute a lifted function in the VM")
    p.add_argument("ir")
    p.add_argument("function")
    p.add_argument("args", nargs="*")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("lift-pe", help="lift a stripped PE via .pdata ranges")
    p.add_argument("binary")
    p.add_argument("-o", "--output")
    p.set_defaults(func=cmd_lift_pe)

    p = sub.add_parser("emit", help="emit C from IR (optionally compile it)")
    p.add_argument("ir")
    p.add_argument("-o", "--output")
    p.add_argument("--export", action="store_true")
    p.add_argument("--compile", action="store_true")
    p.add_argument("--cc")
    p.set_defaults(func=cmd_emit)

    p = sub.add_parser("build", help="link lifted IR into a runnable .exe")
    p.add_argument("ir")
    p.add_argument("entry")
    p.add_argument("-o", "--output")
    p.add_argument("--image", help="original binary (embeds its image for globals)")
    p.add_argument("--args", nargs="*", default=[])
    p.add_argument("--cc")
    p.add_argument("--run", action="store_true")
    p.set_defaults(func=cmd_build)

    p = sub.add_parser("pipeline", help="lift -> map -> run in one command")
    p.add_argument("binary")
    p.add_argument("--workdir", default="ir")
    p.add_argument("--backend", default="portable",
                   choices=["portable", "real", "render", "x11", "none"])
    p.add_argument("--func", dest="func_name")
    p.add_argument("--out", default="scene.svg", help="SVG output for --backend render")
    p.add_argument("--steps", type=int, default=0, help="0 = no step limit")
    p.add_argument("--pump", type=float, default=0.0)
    p.add_argument("--trace", type=int, default=0)
    p.add_argument("--force", action="store_true", help="re-lift instead of reusing the IR")
    p.add_argument("--skip-run", action="store_true")
    p.add_argument("--json", action="store_true")
    p.add_argument("--verbose", action="store_true")
    p.set_defaults(func=cmd_pipeline)

    p = sub.add_parser("run-app", help="execute the entry point in the VM and report progress")
    p.add_argument("binary")
    p.add_argument("--ir")
    p.add_argument("--load-ir", dest="load_ir", help="run an existing IR instead of lifting")
    p.add_argument("--func", dest="func_name", help="call this function instead of the entry point")
    p.add_argument("--args", nargs="*", default=None, help="integer arguments for --func")
    p.add_argument("--backend", default="portable", choices=["portable", "real", "none"],
                   help="Win32 backend: portable (offline), real (live windows), none")
    p.add_argument("--steps", type=int, default=2_000_000)
    p.add_argument("--pump", type=float, default=0.0,
                   help="seconds to keep pumping real window messages after the call")
    p.add_argument("--trace", type=int, default=0,
                   help="print the first N calls as a tree with return values")
    p.set_defaults(func=cmd_runapp)

    p = sub.add_parser("hotpatch", help="rewrite a lifted function's body in the IR")
    p.add_argument("--ir", required=True)
    p.add_argument("--func", dest="fn", required=True)
    p.add_argument("--ret", required=True, type=lambda x: int(x, 0))
    p.add_argument("--out")
    p.set_defaults(func=cmd_hotpatch)

    p = sub.add_parser("doctor", help="check objdump/gcc availability")
    p.set_defaults(func=cmd_doctor)

    p = sub.add_parser("demo", help="end-to-end demo on the bundled corpus")
    p.add_argument("--workdir")
    p.set_defaults(func=cmd_demo)

    p = sub.add_parser("app", help="interactive shell over a lifted binary")
    p.add_argument("binary")
    p.add_argument("--ir")
    p.set_defaults(func=cmd_app)

    p = sub.add_parser("test", help="differential harness vs native gcc build")
    p.set_defaults(func=cmd_test)

    p = sub.add_parser("hot", help="watch IR, rebuild DLL, reload live")
    p.add_argument("ir")
    p.add_argument("--function")
    p.add_argument("--args", nargs="*", default=[])
    p.add_argument("--interval", type=float, default=0.2)
    p.add_argument("--workdir")
    p.set_defaults(func=cmd_hot)

    p = sub.add_parser("repl", help="interactive IR shell")
    p.add_argument("ir")
    p.set_defaults(func=cmd_repl)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
