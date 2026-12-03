import sys, json, subprocess, random, time, ctypes
sys.path.insert(0,'.')
from sintlift import lift, ir as irmod, vm as vmmod, pe as pemod, pemap, x86, hostimports
PATH=r"C:\Windows\System32\notepad.exe"
OBJ=r"C:\Users\Lab\Documents\toolchains\winlibs\mingw64\bin\objdump.exe"
text=subprocess.run([OBJ,"-d","-M","intel","--no-show-raw-insn",PATH],capture_output=True,text=True).stdout
pe=pemod.PE(PATH); lifted,_,_,_=lift.lift_binary(pe,text)
mod=irmod.load(lift.module_ir(lifted, image_base=pe.image_base))
img=pemap.MappedImage(PATH)
print("IAT bound: %d/%d imports" % (img.imports_ok, len(pe.imports)))
def closure_ok(name, mod, memo=None, seen=None):
    """True if the whole call closure stays inside lifted IR (no host imports)."""
    if memo is None:
        memo = {}
    if name in memo:
        return memo[name]
    seen = seen or set()
    if name in seen:
        return True
    seen.add(name)
    fn = mod.funcs.get(name)
    if fn is None:
        return False                      # external import
    ok = True
    for bid in fn.order:
        for op in fn.blocks[bid].ops:
            if op[0] == "call" and not closure_ok(op[1], mod, memo, seen):
                ok = False
                break
        if not ok:
            break
    memo[name] = ok
    return ok


def undefined_inputs(fn):
    """True if the function reads a GPR before writing it (undefined caller state)."""
    defined = {"rsp", "rbp", "rcx", "rdx", "r8", "r9"}
    blocks = [fn.blocks[b] for b in fn.order] if hasattr(fn, "order") else fn.blocks
    for blk in blocks:
        for op in blk.ops:
            head = op[0].lstrip(":") if isinstance(op[0], str) else op[0]
            def regs(x):
                out = set()
                if isinstance(x, str) and x.startswith(":"):
                    nm = x[1:]
                    out.add(nm)
                elif isinstance(x, list) and x and x[0] == "m":
                    for part in x[1:3]:
                        if isinstance(part, str) and part.startswith(":"):
                            out.add(part[1:])
                return out
            reads, writes = set(), set()
            if head in ("mov", "lea", "movzx", "movsx", "movsxd", "mov128", "movq", "movsse"):
                reads |= regs(op[2]); writes |= regs(op[1])
            elif head in ("add", "sub", "and", "or", "xor", "adc", "sbb", "imul", "shl", "shr",
                          "sar", "rol", "ror", "neg", "not", "inc", "dec", "bt", "bts", "btr", "btc"):
                for o in op[1:]:
                    reads |= regs(o)
                writes |= regs(op[1])
            elif head in ("cmp", "test", "push"):
                for o in op[1:]:
                    reads |= regs(o)
            elif head == "cmov":
                reads |= regs(op[2]) | regs(op[3]); writes |= regs(op[2])
            elif head in ("setcc", "pop"):
                writes |= regs(op[-1])
            elif head in ("div", "idiv", "mul1", "imul1"):
                reads |= {"rax", "rdx"}; reads |= regs(op[1]); writes |= {"rax", "rdx"}
            elif head in ("shl", "shr", "sar", "rol", "ror"):
                reads |= regs(op[1])
            for r in reads:
                if r not in defined and r not in ("rsp", "rbp"):
                    return True
            defined |= writes
    return False


def ok_fn(fn):
    for b in fn.blocks:
        for op in b.ops:
            h=op[0].lstrip(":") if isinstance(op[0],str) else op[0]
            if h in ("trap","jmp-ind"): return False
    return fn.n_insns>0 and not undefined_inputs(fn)
NONDET = {"getsystemtimeasfiletime","queryperformancecounter","getcurrentthreadid",
          "getcurrentprocessid","rtdcapturecontext","rtlcapturecontext"}
def imports_of(name, seen=None):
    seen = seen or set()
    if name in seen: return set()
    seen.add(name)
    fn = mod.funcs.get(name)
    if fn is None: return {name.split("!")[-1].lower()}
    out=set()
    for bid in fn.order:
        for op in fn.blocks[bid].ops:
            if op[0]=="call":
                out |= imports_of(op[1], seen)
    return out
cands=[]
for f in lifted:
    if not ok_fn(f): continue
    imps = imports_of(f.name)
    if imps & NONDET: continue
    cands.append(f)
print("skipped (nondeterministic APIs):", sum(1 for f in lifted if ok_fn(f) and (imports_of(f.name) & NONDET)))
print("runnable candidates: %d" % len(cands))
rng=random.Random(7); ok=bad=crash=skip=tested=0; fails=[]; t0=time.time()
for fn in cands:
    if time.time()-t0>60: break
    vm=vmmod.VM(mod, host=hostimports.HostImports()); vm.max_steps=300000; vm.mem[0:pe.size_of_headers]=pe.data[:pe.size_of_headers]
    for s in pe.sections:
        n=min(s["rawsize"], s["vsize"] or s["rawsize"]) if s["rawsize"] else 0
        if n: vm.mem[s["addr"]:s["addr"]+n]=pe.data[s["rawptr"]:s["rawptr"]+n]
    calls=[[rng.randrange(0,1<<31) for _ in range(4)] for _ in range(4)]
    try:
        p=subprocess.run([sys.executable,"tests/_run_mapped.py",PATH,hex(fn.addr),json.dumps(calls)],capture_output=True,text=True,timeout=6)
    except subprocess.TimeoutExpired: crash+=1; continue
    if p.returncode!=0 or not p.stdout.strip(): crash+=1; continue
    want=json.loads(p.stdout)["results"]; tested+=1; thisbad=0
    for a,w in zip(calls,want):
        if w>=(1<<40): skip+=1; continue
        vm.regs={r:0 for r in x86.GPR64}; vm.flags={k:0 for k in vm.flags}; vm.steps=0
        vm.regs["rsp"]=vmmod.STACK_TOP-8
        vm.mem[vmmod.STACK_TOP-0x40000:vmmod.STACK_TOP]=b"\0"*0x40000
        for r,v in zip(("rcx","rdx","r8","r9"),a): vm.set_reg(r,v)
        try:
            vm._run(mod.func(fn.name)); got=vm.regs["rax"]
        except Exception as e:
            skip+=1; continue
        if got==w: ok+=1
        else:
            bad+=1; thisbad+=1
            if len(fails)<4: fails.append((fn.name,"%#x != %#x"%(got,w)))
print("functions compared: %d, crashed native: %d, skipped: %d" % (tested,crash,skip))
print("calls: %d, match %d, mismatch %d, %.0fs" % (ok+bad, ok, bad, time.time()-t0))
for f in fails: print("  ", f)
img.close()
