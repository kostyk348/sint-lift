"""Smoke test for the host import bridge: lifted IR calling real CRT/WinAPI."""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sintlift import ir as irmod, vm as vmmod, hostimports  # noqa: E402

IR = """
(:module :arch "x86-64" :abi "win64" :base 0x0 :image_base 0x0 :source "smoke")

(:func use_memcpy :addr 0x1000 :params (:rcx :rdx :r8) :ret :rax :calls ("msvcrt.dll!memcpy")
  (:bb b0
    (:call "msvcrt.dll!memcpy")
    (:jmp b1))
  (:bb b1 (:ret)))

(:func use_strlen :addr 0x1100 :params (:rcx) :ret :rax :calls ("msvcrt.dll!strlen")
  (:bb b0
    (:call "msvcrt.dll!strlen")
    (:jmp b1))
  (:bb b1 (:ret)))

(:func use_malloc :addr 0x1200 :params (:rcx) :ret :rax :calls ("msvcrt.dll!malloc")
  (:bb b0
    (:call "msvcrt.dll!malloc")
    (:jmp b1))
  (:bb b1 (:ret)))
"""


def main():
    mod = irmod.load(IR)
    host = hostimports.HostImports()
    vm = vmmod.VM(mod, host=host)
    vm.mem[0x2000:0x2000 + 6] = b"hello\0"
    vm.set_reg("rcx", 0x3000)   # dst
    vm.set_reg("rdx", 0x2000)   # src
    vm.set_reg("r8", 6)         # n
    vm._run(mod.func("use_memcpy"))
    copied = bytes(vm.mem[0x3000:0x3006])
    print("memcpy -> %r (ret %#x)" % (copied, vm.regs["rax"]))

    vm2 = vmmod.VM(mod, host=host)
    vm2.mem[0x2000:0x2000 + 6] = b"hello\0"
    vm2.set_reg("rcx", 0x2000)
    vm2._run(mod.func("use_strlen"))
    print("strlen -> %d" % vm2.regs["rax"])

    vm3 = vmmod.VM(mod, host=host)
    vm3.set_reg("rcx", 64)
    vm3._run(mod.func("use_malloc"))
    ptr = vm3.regs["rax"]
    print("malloc(64) -> %#x" % ptr)

    ok = copied == b"hello\0" and vm2.regs["rax"] == 5 and ptr >= 0x100000
    print("host import bridge: %s (%s)" % ("OK" if ok else "FAIL", host.summary()))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
