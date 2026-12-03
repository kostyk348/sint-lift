"""Interactive shell over a lifted binary: the 'use it' surface.

Commands
    ls [pat]        list functions (with size / blocks)
    map             map summary (sections, imports, strings, call edges)
    ir <fn>         print the function's S-expression IR
    run <fn> [a..]  execute in the VM (image seeded, host imports available)
    exe <fn> [a..]  build/execute through the compiled C module (DLL)
    hot             watch the IR file and re-run the last command on change
    strings <pat>   search strings from the map
    calls <fn>      show callees / callers
    edit            open the IR file in %EDITOR%
    quit
"""

import ctypes
import os
import subprocess
import sys
import time

from . import build as buildmod, hostimports, ir as irmod, lift, pe as pemod, vm as vmmod
from . import tools, binmap


class Shell:
    def __init__(self, binary, ir_path=None, workdir=None):
        self.binary = binary
        self.pe = pemod.PE(binary)
        self.objdump = tools.require("objdump", tools.objdump())
        self.ir_path = ir_path or os.path.join(os.getcwd(),
                                               os.path.splitext(os.path.basename(binary))[0] + ".sx")
        self.workdir = workdir or os.getcwd()
        self.mod = None
        self.lifted = []
        self.image = buildmod.image_blob(binary) if self.pe.size_of_image < (1 << 24) else b"\0"
        self.last = None

    # --- loading ---
    def disasm(self):
        p = subprocess.run([self.objdump, "-d", "-M", "intel", "--no-show-raw-insn",
                            self.binary], capture_output=True, text=True)
        if p.returncode != 0:
            raise SystemExit(p.stderr[:2000])
        return p.stdout

    def load(self):
        text = self.disasm()
        if os.path.isfile(self.ir_path):
            self.mod = irmod.load(open(self.ir_path, encoding="utf-8").read())
            self.lifted = lift.lift_binary(self.pe, text)[0]
        else:
            lifted, failed, insns, names = lift.lift_binary(self.pe, text)
            os.makedirs(os.path.dirname(os.path.abspath(self.ir_path)), exist_ok=True)
            with open(self.ir_path, "w", encoding="utf-8") as f:
                f.write(lift.module_ir(lifted, source=os.path.basename(self.binary),
                                       image_base=self.pe.image_base))
            self.mod = irmod.load(open(self.ir_path, encoding="utf-8").read())
            self.lifted = lifted
            print("lifted %d functions (%d instructions) -> %s"
                  % (len(lifted), sum(f.n_insns for f in lifted), self.ir_path))
        return self.mod

    # --- execution ---
    def make_vm(self):
        vm = vmmod.VM(self.mod, host=hostimports.HostImports())
        vm.max_steps = 5_000_000
        hdr = self.pe.data[:self.pe.size_of_headers]
        vm.mem[0:len(hdr)] = hdr
        for s in self.pe.sections:
            n = min(s["rawsize"], s["vsize"] or s["rawsize"]) if s["rawsize"] else 0
            if n:
                vm.mem[s["addr"]:s["addr"] + n] = self.pe.data[s["rawptr"]:s["rawptr"] + n]
        vm.regs["rsp"] = vmmod.STACK_TOP - 8
        vm.mem[vmmod.STACK_TOP - 0x40000:vmmod.STACK_TOP] = b"\0" * 0x40000
        return vm

    def run_vm(self, name, args):
        fn = self.mod.func(name)
        vm = self.make_vm()
        for reg, val in zip(("rcx", "rdx", "r8", "r9"), list(args) + [0] * 4):
            vm.set_reg(reg, val)
        vm._run(fn)
        return vm.regs["rax"], vm

    # --- commands ---
    def cmd_ls(self, pattern=""):
        pat = pattern.lower()
        rows = [f for f in self.lifted if pat in f.name.lower()]
        rows.sort(key=lambda f: f.n_insns, reverse=True)
        for f in rows[:40]:
            print("  %-24s %6d insns %3d blocks  %s"
                  % (f.name, f.n_insns, len(f.blocks),
                     ("params " + " ".join(f.params)) if f.params else ""))
        print("  %d function(s)%s" % (len(rows), ", showing 40" if len(rows) > 40 else ""))

    def cmd_map(self):
        m, _, _ = binmap.build_map_pe(self.pe, self.disasm(), os.path.basename(self.binary))
        s = m["stats"]
        print("  sections %d | functions %d (lifted %d) | instructions %d"
              % (len(m["sections"]), s["functions"], s["lifted"], s["instructions"]))
        print("  imports %d | strings %d | call edges %d"
              % (s["imports"], s["strings"], len(m["edges"])))
        dlls = sorted({i["dll"] for i in m["imports"]})
        print("  dlls:", ", ".join(dlls[:8]) + (" ..." if len(dlls) > 8 else ""))

    def cmd_ir(self, name):
        fn = self.mod.func(name)
        for bid in fn.order:
            b = fn.blocks[bid]
            print("  %s:" % bid)
            for op in b.ops:
                print("    " + _fmt(op))
            if b.term == "ret":
                print("    (ret)")
            elif b.term == "jmp":
                print("    (jmp %s)" % b.target)
            elif b.term == "jcc":
                print("    (jcc :%s %s %s)" % (b.cond, b.target, b.fthrough))

    def cmd_run(self, name, args):
        rax, vm = self.run_vm(name, args)
        print("  %s(%s) = %d (0x%x)  steps=%d"
              % (name, ", ".join(map(str, args)), rax, rax, vm.steps))
        if vm.host and vm.host.calls:
            print("  " + vm.host.summary())
        if vm.unknown_calls:
            print("  unresolved:", sorted(set(vm.unknown_calls))[:6])
        return rax

    def cmd_exe(self, name, args):
        exe, ms = buildmod.build(self.ir_path, name, image=self.binary,
                                 args=list(args) + [0, 0, 0, 0], cc=tools.require("gcc", tools.gcc()))
        print("  built %s in %.0f ms" % (os.path.basename(exe), ms))
        rc, out, err = buildmod.run_exe(exe, name, args)
        print("  " + (out or err))
        return out

    def cmd_strings(self, pattern=""):
        pat = pattern.lower()
        hits = [(t, off) for t, off in self.pe.strings(minlen=5) if pat in t.lower()]
        for t, off in hits[:30]:
            print("  0x%-10x %s" % (off, t[:100]))
        print("  %d match(es)" % len(hits))

    def cmd_calls(self, name):
        fn = self.mod.func(name)
        callees = sorted({op[1] for bid in fn.order for op in fn.blocks[bid].ops
                          if op[0] == "call"})
        callers = [f.name for f in self.lifted
                   if any(op[0] == "call" and op[1] == name
                          for b in f.blocks for op in b.ops)]
        print("  calls:  ", ", ".join(callees) or "-")
        print("  called by:", ", ".join(sorted(set(callers))[:12]) or "-")

    def cmd_hot(self):
        if not self.last:
            print("  nothing to repeat - run a command first")
            return
        name, args = self.last
        stamp = os.path.getmtime(self.ir_path)
        print("  watching %s (Ctrl-C to stop); last: %s(%s)"
              % (self.ir_path, name, ", ".join(map(str, args))))
        try:
            while True:
                time.sleep(0.3)
                t = os.path.getmtime(self.ir_path)
                if t == stamp:
                    continue
                stamp = t
                self.mod = irmod.load(open(self.ir_path, encoding="utf-8").read())
                try:
                    rax, _ = self.run_vm(name, args)
                    print("  [reload] %s(%s) = %d (0x%x)"
                          % (name, ", ".join(map(str, args)), rax, rax))
                except Exception as exc:
                    print("  [reload] error: %s" % exc)
        except KeyboardInterrupt:
            print("  stopped")

    def cmd_edit(self):
        editor = os.environ.get("EDITOR")
        if not editor:
            print("  set EDITOR to open %s" % self.ir_path)
            return
        subprocess.call([editor, self.ir_path])


def _fmt(op):
    parts = []
    for x in op:
        if isinstance(x, list):
            if x and x[0] == "m":
                parts.append("(:m %s %s %d %d %d)" % (x[1], x[2], x[3], x[4], x[5]))
            elif x and x[0] == "abs":
                parts.append("(:abs 0x%x)" % x[1])
            elif x and x[0] == "const":
                parts.append("(:const 0x%x)" % x[1])
            else:
                parts.append(str(x))
        else:
            parts.append(str(x))
    head = parts[0].lstrip(":") if parts and not parts[0].startswith("0x") else parts[0]
    return "(" + " ".join([head] + parts[1:]) + ")"


def run_shell(binary, ir_path=None):
    sh = Shell(binary, ir_path)
    sh.load()
    print("sintlift app: %s" % binary)
    print("%d functions, IR: %s" % (len(sh.lifted), sh.ir_path))
    print("commands: ls | map | ir <fn> | run <fn> [args] | exe <fn> [args] | "
          "calls <fn> | strings <pat> | hot | edit | quit")
    while True:
        try:
            line = input("sintlift> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not line:
            continue
        cmd, _, rest = line.partition(" ")
        rest = rest.strip()
        try:
            if cmd in ("quit", "exit", "q"):
                return 0
            elif cmd == "ls":
                sh.cmd_ls(rest)
            elif cmd == "map":
                sh.cmd_map()
            elif cmd == "ir":
                sh.cmd_ir(rest)
            elif cmd == "run":
                name, _, argstr = rest.partition(" ")
                args = [int(x, 0) for x in argstr.split()] if argstr.strip() else []
                sh.last = (name, args)
                sh.cmd_run(name, args)
            elif cmd == "exe":
                name, _, argstr = rest.partition(" ")
                args = [int(x, 0) for x in argstr.split()] if argstr.strip() else []
                sh.cmd_exe(name, args)
            elif cmd == "calls":
                sh.cmd_calls(rest)
            elif cmd == "strings":
                sh.cmd_strings(rest)
            elif cmd == "hot":
                sh.cmd_hot()
            elif cmd == "edit":
                sh.cmd_edit()
            else:
                print("  unknown command: %s" % cmd)
        except KeyError as exc:
            print("  %s" % exc)
        except Exception as exc:
            print("  error: %s" % exc)
