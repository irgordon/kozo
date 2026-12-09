"""GDB at ELF entry: reduce only this disposable child's auxiliary vector."""
import gdb
import struct

inferior = gdb.selected_inferior()
word = lambda p: struct.unpack("<Q", inferior.read_memory(p, 8))[0]
rsp = int(gdb.parse_and_eval("$rsp"))
if int(gdb.parse_and_eval("$pc")) != 0x4010d5 or rsp % 16 or word(rsp) != 2:
    raise gdb.GdbError("not at the measured candidate's initial stack")
p = rsp + 24
if word(p) or word(p + 8):
    raise gdb.GdbError("expected null argv terminator and empty envp")
start = p = p + 16
keep = {3, 4, 5, 6, 9, 23, 25}
entries = []
while word(p) and p - start < 4096:
    t, v = word(p), word(p + 8)
    print("Linux auxv", t, hex(v))
    if t in keep:
        entries.append((t, v))
    if t == 25:
        inferior.read_memory(v, 16)  # Leave kernel-supplied randomness intact.
    p += 16
if word(p) or {t for t, _ in entries} != keep:
    raise gdb.GdbError("unexpected Linux auxv")
payload = b"".join(struct.pack("<QQ", *e) for e in entries + [(0, 0)])
inferior.write_memory(start, payload.ljust(p + 16 - start, b"\x00"))
print("Retained tags", sorted(keep), "and AT_NULL")
