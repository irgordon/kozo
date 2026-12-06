"""Read the halted SWITCH_OBSERVE fixture without setting any breakpoints."""
import argparse
import hashlib
import json
import re
import struct
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tests.run_dependent_service_chain import memory, observe_guest, qmp_command, require
from tests.run_timer_delivery import CANARIES, USER_RSP, qwords


def capture(_debug, process, symbols):
    qmp_command(process, "cont")
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        regs = qmp_command(process, "human-monitor-command", {"command-line": "info registers"})
        if f"RIP={symbols['timer_terminal_stop'] + 2:016x}" in regs:
            break
        time.sleep(.02)
    else:
        raise ValueError("Missing fixture terminal halt: " + regs)
    qmp_command(process, "stop")
    read = lambda name, n: qwords(process, symbols[name], n)
    require(read("switch_phase", 1) == (4,), "Fixture rejected before both completions")
    slots = [read("switch_slot_a", 20), read("switch_slot_b", 20)]
    comps = read("switch_completions", 40)
    captures = []
    base = USER_RSP - 0xff0
    page = b"".join(memory(process, base+i, 128) for i in range(0, 4096, 128))
    gaps = [(0, 0x768), (0x7f0, 0xf68), (0xff0, 0x1000)]
    for start, end in gaps:
        require(not any(page[start:end]), "Nonzero guard or sentinel")
    for i, name in enumerate(("a", "b")):
        seed = (0xa97, 0x242)[i]
        rsp = USER_RSP - 0x800*i
        gprs = tuple(x ^ (0x5555555555555555 if i else 0) for x in CANARIES)
        user = lambda label: 0x400000000000 + symbols["switch_canary_"+name+label] - symbols["user_probe_code_start"]
        for frame, label in ((slots[i], "_entry"), (comps[i*20:i*20+20], "_completed")):
            flags = frame[17]
            require(flags & ~0x10000 == seed and frame == gprs[::-1] + (
                user(label), 0x23, flags, rsp, 0x1b), "Raw saved frame mismatch")
        saved = struct.unpack_from("<17Q", page, rsp-base-136)
        require(saved == (rsp,) + gprs + (seed,), "CPL3 capture mismatch")
        captures.append(saved)
    apic = struct.unpack("<16I", memory(process, symbols["switch_apic"], 64))
    for i in (0, 8):
        require(apic[i]&1 and not apic[i+1]&1 and apic[i+2:i+4]==(0x10020,0)
                and not (apic[i+4]|apic[i+5])&1, "Invalid disarm/EOI readbacks")
    first_pending = read("timer_window", 5)[4]
    leaves = read("governed_user_pt", 5)
    require(leaves[2] & 0x8000000000000007 == 0x8000000000000007
            and not (leaves[3] | leaves[4]) & 1, "User stack or non-present probe mapping changed")
    first_flags, first_entries = qwords(process, symbols["timer_window"]+240, 2)
    require(first_pending&1 and not first_entries and apic[6]&1 and
            not (apic[7]|first_flags)&0x200, "Missing pending-before-entry proof")
    values = (slots[0][17], slots[1][17], captures[0][-1], comps[17], captures[1][-1], comps[37])
    return dict(flags=dict(zip(("tick1_a_saved","tick2_b_saved","comp_a_pushfq","comp_a_int81_saved",
                "comp_b_pushfq","comp_b_int81_saved"), (f"0x{x:016x}" for x in values))),
                slots=slots, completions=[comps[:20],comps[20:]], captures=captures,
                zero_ranges=gaps, user_leaves=leaves, first_pending=first_pending, first_flags=first_flags,
                first_entries=first_entries, apic_ticks=[apic[:8], apic[8:]])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("image", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("profile", choices=("8.2.2","11.1.2"))
    args = p.parse_args()
    trace = args.output.with_suffix(".trace")
    data = observe_guest(args.image, capture, trace, use_gdb=False)
    require("KOZO_SWITCH_OBS_CLOSED" in data["serial"], "Missing closure marker")
    events = trace.read_text()
    for vector, software in (("20",0),("81",1)):
        require(len(re.findall(rf"\bv={vector}\b.*?\bi={software} cpl=3\b", events))==2, "Wrong vector count")
    v = data["qmp"]["qemu"]
    require(".".join(str(v[k]) for k in ("major","minor","micro"))==args.profile, "Wrong QMP profile")
    for key, path in (("iso","kozo.iso"),("elf","image-root/boot/kozo/kozo-kernel.elf")):
        data[key+"_sha256"] = hashlib.sha256((args.image/path).read_bytes()).hexdigest()
    args.output.write_text(json.dumps(data, indent=2)+"\n")
    print(json.dumps(data["flags"]))
