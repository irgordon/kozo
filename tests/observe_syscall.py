"""Observe the fixed SYSRET round trip after halt, without execution breakpoints."""
import argparse
import hashlib
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tests.run_dependent_service_chain import memory, observe_guest, qmp_command, require
from tests.run_timer_delivery import CANARIES, USER_RSP, qwords


def capture(_debug, process, symbols, dump, reject=0):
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
    sizes = dict(sc_phase=1, sc_rejection=1, sc_live=1, sc_entry=15, sc_capture=15,
                 sc_witness=1, sc_pushfq=1, sc_rsp=1, sc_cand_rcx=1, sc_cand_rsp=1,
                 sc_cand_r11=1, sc_frame=5, sc_ud_frame=5, sc_cr4=1, sc_baseline=1,
                 sc_armed=5, sc_closed=5)
    raw = {k: qwords(process,symbols[k],n) for k,n in sizes.items()}
    stack = b"".join(memory(process,USER_RSP-0xff0+i,128) for i in range(0,4096,128))
    dump.write_text(json.dumps(dict(raw=raw,stack_hex=stack.hex(),registers=regs),indent=2)+"\n")
    names = "rax rbx rcx rdx rbp rsi rdi r8 r9 r10 r11 r12 r13 r14 r15".split()
    mismatch = [(i,n,hex(x),hex(y)) for i,(n,x,y) in enumerate(zip(names,raw["sc_entry"],raw["sc_capture"])) if x!=y]
    if reject:
        require(raw["sc_phase"]==(4,) and raw["sc_rejection"]==(reject,) and not any(stack), "Rejection or scrub mismatch")
        require(raw["sc_closed"]==(raw["sc_baseline"][0],0,0,0,0) and not any(raw["sc_frame"]), "Unsafe continuation or teardown")
        require(not int(re.search(r"\bRFL=([0-9a-fA-F]+)",regs)[1],16)&0x200, "Supervisor IF")
        if reject==5:
            user_call=0x400000000000+symbols["syscall_probe_call_rip"]-symbols["user_probe_code_start"]
            frame=raw["sc_ud_frame"]
            require(frame==(user_call,35,frame[2],USER_RSP,27) and not any(raw["sc_entry"])
                    and raw["sc_armed"][0]&1==0, "Unexpected #UD frame or LSTAR entry")
        else:
            require(int(re.search(r"\bRSP=([0-9a-fA-F]+)",regs)[1],16)==symbols["privilege_return_stack_top"], "Wrong rejection stack")
            entry=list(CANARIES)
            entry[2]=0x400000000000+symbols["syscall_probe_return_rip"]-symbols["user_probe_code_start"]
            entry[10]=0xe97
            require(tuple(entry)==raw["sc_entry"] and raw["sc_rsp"]==(USER_RSP,), "Entry mutated")
        return {"raw":raw}
    read = lambda name, n: raw[name]
    phase = read("sc_phase", 1)[0]
    live = read("sc_live", 1)[0]
    before = read("sc_entry", 15)
    baseline = read("sc_baseline", 1)[0]
    armed, closed = read("sc_armed", 5), read("sc_closed", 5)
    require(phase == 3 and raw["sc_rejection"]==(0,), f"Rejected: phase={phase}, mismatches={mismatch}")
    require(baseline & 0xd01 == 0xd00 and armed == (baseline|1, 0x0010000800000000,
            symbols["syscall_observe_lstar"], 0, 0x47700) and closed == (baseline,0,0,0,0), "MSR lifecycle")
    user = lambda sym: 0x400000000000 + symbols[sym] - symbols["user_probe_code_start"]
    ret = user("syscall_probe_return_rip")
    require(ret == user("syscall_probe_call_rip")+2 and before[2] == ret, "SYSCALL return RIP")
    require(live == 2 and before[10] == 0xe97, "Entry flags")
    require(all(before[i] == CANARIES[i] for i in range(15) if i not in (2,10)), "SYSCALL GPRs")
    saved, frame = raw["sc_witness"]+raw["sc_capture"]+raw["sc_pushfq"], raw["sc_frame"]
    require(not mismatch, f"GPR mismatch: {mismatch}")
    require(read("sc_rsp",1) == (USER_RSP,) and saved == (USER_RSP,)+before+(0xe97,), "SYSRET capture")
    require(frame == (user("timer_canary_completed"),0x23,frame[2],USER_RSP,0x1b)
            and frame[2] == 0xe97, "Completion frame")
    require(not any(stack), "Stack scrub")
    msrs = ("EFER","STAR","LSTAR","CSTAR","FMASK")
    return dict(cr4=hex(read("sc_cr4",1)[0]), baseline_efer=hex(baseline),
                armed=dict(zip(msrs,map(hex,armed))), closed=dict(zip(msrs,map(hex,closed))),
                flags=list(map(hex,(live,before[10],saved[-1],frame[2]))), rcx=hex(ret),
                lstar_gprs=before, capture=saved, completion_frame=frame)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("image", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("profile", choices=("8.2.2","11.1.2"))
    args = p.parse_args()
    trace = args.output.with_suffix(".trace")
    data = observe_guest(args.image,lambda *a:capture(*a,args.output.with_suffix(".dump.json")),trace,use_gdb=False)
    v = data["qmp"]["qemu"]
    require(".".join(str(v[k]) for k in ("major","minor","micro")) == args.profile, "Wrong QMP profile")
    require("KOZO_SYSCALL_OBS_CLOSED" in data["serial"] and
            len(re.findall(r"\bv=81\b.*?\bi=1 cpl=3\b",trace.read_text())) == 1, "Completion evidence")
    for key,path in (("iso","kozo.iso"),("elf","image-root/boot/kozo/kozo-kernel.elf")):
        data[key+"_sha256"] = hashlib.sha256((args.image/path).read_bytes()).hexdigest()
    args.output.write_text(json.dumps(data,indent=2)+"\n")
    print(data["flags"], data["armed"], data["closed"])
