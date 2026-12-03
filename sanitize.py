import sys

ESC = bytes([92]) + b"x00"          # backslash + "x00" -> a safe escape in source

for path in sys.argv[1:]:
    data = open(path, "rb").read()
    n = data.count(b"\x00")
    if n:
        data = data.replace(b"\x00", ESC)
        open(path, "wb").write(data)
    print("%-32s nul bytes: %d -> %d" % (path, n, open(path, "rb").read().count(b"\x00")))
