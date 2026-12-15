"""Headless render backend: run lifted GUI code without any operating system.

It answers the same Win32 imports as the portable backend, but instead of
dropping GDI text it records a scene and serialises it to SVG.  That is the
portability proof: one IR, one backend interface, and the application's window
is reproduced on a machine that has no USER32 at all (Linux, CI, containers).
"""

from .win32 import Win32Portable

WIN_W, WIN_H = 520, 240


class Win32Render(Win32Portable):
    def __init__(self, vm=None, out="scene.svg", verbose=False):
        super().__init__(verbose=verbose)
        self.vm = vm
        self.out = out
        self.texts = []          # (x, y, string)
        self.title = "sint-lift"

    def handle(self, fn, hi, vm, args):
        self.vm = vm
        if fn in ("textouta", "textoutw"):
            s = self._read_str(vm, args[3], wide=fn.endswith("w"))
            if s is not None:
                self.texts.append((int(args[1]), int(args[2]), s))
            return 1
        if fn == "shellaboutw":
            app = self._read_str(vm, args[1], wide=True) if len(args) > 1 else "Windows"
            other = self._read_str(vm, args[2], wide=True) if len(args) > 2 else ""
            self.title = app or "Windows"
            self.texts = [(24, 24, app or ""), (24, 52, other or "")]
            return 1
        if fn in ("setwindowtexta", "setwindowtextw") and len(args) > 1:
            s = self._read_str(vm, args[1], wide=fn.endswith("w"))
            if s:
                self.title = s
            return 1
        return super().handle(fn, hi, vm, args)

    def _read_str(self, vm, addr, wide):
        if not addr:
            return None
        out = bytearray()
        step = 2 if wide else 1
        for i in range(0, 8192, step):
            chunk = bytes(vm.mem[vm._off(addr + i):vm._off(addr + i) + step])
            if len(chunk) < step or chunk == b"\x00" * step:
                break
            out += chunk
        return out.decode("utf-16-le" if wide else "latin-1", "replace")

    # ---- serialisation -------------------------------------------------
    def dump(self, path=None):
        path = path or self.out
        esc = lambda t: (t.replace("&", "&amp;").replace("<", "&lt;")
                         .replace(">", "&gt;"))
        lines = [
            '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
            'viewBox="0 0 %d %d">' % (WIN_W, WIN_H + 32, WIN_W, WIN_H + 32),
            '  <rect width="100%" height="100%" fill="#f3f4f6"/>',
            '  <rect x="8" y="8" width="%d" height="%d" rx="6" fill="#ffffff" '
            'stroke="#9ca3af"/>' % (WIN_W - 16, WIN_H + 16),
            '  <rect x="8" y="8" width="%d" height="28" rx="6" fill="#1f2937"/>'
            % (WIN_W - 16),
            '  <text x="18" y="27" font-family="Segoe UI, sans-serif" '
            'font-size="13" fill="#f9fafb">%s</text>' % esc(self.title),
        ]
        seen = set()
        for x, y, text in self.texts:
            if (x, y, text) in seen:
                continue
            seen.add((x, y, text))
            lines.append(
                '  <text x="%d" y="%d" font-family="Consolas, monospace" '
                'font-size="15" fill="#111827">%s</text>'
                % (8 + x, 8 + 28 + y + 14, esc(text)))
        lines.append("</svg>")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines))
        return path
