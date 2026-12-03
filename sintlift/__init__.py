"""sintlift - lift x86-64 disassembly into editable S-expression IR.

Modules
    sexpr   IR reader/printer (the text is the artifact)
    x86     objdump text -> typed instructions, register/flag helpers
    lift    basic blocks, CFG, x86 -> IR lowering, param recovery
    ir      IR text -> executable structures (used by VM and C emitter)
    vm      IR interpreter with x86-64 semantics
    cemit   IR -> C (compiles with gcc, exports a dispatch API)
    hot     rebuild/reload loop (IR edit -> C -> DLL -> live swap)
    binmap  sections/symbols/imports/strings/callgraph map
    cli     command line
"""

__version__ = "0.1.0"
