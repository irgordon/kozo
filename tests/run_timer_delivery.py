"""Qualify the isolated xAPIC window using live QMP readbacks and interrupt traces."""
import argparse
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.run_dependent_service_chain import memory, observe_guest, require, stop_at
from harness.validators_impl.schema import validate_named_document

CONTRACT = json.loads((ROOT / "contracts/bounded_timer_delivery_contract.v0.json").read_bytes())
validate_named_document("bounded_timer_delivery_contract", CONTRACT)
REGS = CONTRACT["register_push_order"]
CANARIES = tuple(int(CONTRACT["first_canary"], 16) + i for i in range(15))
SEED = int(CONTRACT["seed"], 16)
USER_RSP = 0x400000002ff0


def qwords(process, address, count):
    return struct.unpack(f"<{count}Q", memory(process, address, count * 8))


def capture(case, debug, process, symbols):
    at = lambda label: stop_at(debug, process, symbols[label])
    user = lambda label: 0x400000000000 + symbols[label] - symbols["user_probe_code_start"]
    state = lambda: qwords(process, symbols["timer_window"], 10)
    stack = symbols["privilege_return_stack_top"]
    if case == "SPOOF":
        regs = at("terminal_gp_entry")
        gate = memory(process, symbols["governed_idt"] + 32 * 16, 16)
        target = int.from_bytes(gate[:2],"little") | int.from_bytes(gate[6:12],"little") << 16
        require(gate[4:6] == bytes((0,0x8e)) and target == symbols["bounded_timer_interrupt"],
                "Invalid timer IDT target, IST, DPL or gate type")
        frame = qwords(process, stack - 48, 6)
        require(regs["RSP"] == stack-48 and frame == (0x102, user("timer_canary_entry"), 0x23,
                frame[3], USER_RSP, 0x1b), f"Unexpected #GP frame: {frame!r}")
        at("terminal_cleaned_halt")
        require(state()[1:3] == (0, 0), "Spoof entered timer policy")
        return dict(gp_frame=frame)
    entry = at("bounded_timer_interrupt")
    require(entry["CS"] & 3 == 0 and entry["RFL"] & 0x200 == 0, "Gate IF/CPL")
    if case == "CPL0":
        require(qwords(process, entry["RSP"]+8, 1)[0] & 3 == 0, "Missing supervisor origin")
        at("timer_origin_violation")
        require(state()[1:3] == (0, 0), "Unexpected accounting")
        at("timer_terminal_stop")
        return dict(origin="CPL0")
    require(entry["RSP"] == stack-40, "Bad TSS.RSP0 frame location")
    before = state()
    pending_flags, pending_count = qwords(process,symbols["timer_window"]+240,2)
    require(not pending_flags & 0x200 and pending_count==0,"Pending interrupt preempted supervisor")
    pte = qwords(process,symbols["governed_kernel_pt"]+511*8,1)[0]
    require(pte & ~0x60 == 0x80000000fee0001b,"APIC leaf backing or permissions")
    require(before[4] & 1 and before[1] == int(case=="EXHAUSTED"), "Missing pending/budget witness")
    frame = qwords(process, stack-40, 5)
    require(frame == (user("timer_canary_entry"), 0x23, frame[2], USER_RSP, 0x1b), "Bad user frame")
    regs = at("handle_bounded_timer")
    require(regs["RDI"] == stack-160 and regs["RDI"] % 16 == 0, "Wrong aligned handler argument")
    require(qwords(process, regs["RDI"], 20) == tuple(reversed(CANARIES))+frame, "Incorrect push order")
    if case not in ("RETURN", "POST_SESSION"):
        require(before[0] == int(case=="EXHAUSTED"), "Incorrect negative control setup")
        at("timer_violation")
        require(state()==before, "Rejected handler changed window")
        at("timer_terminal_stop")
        return dict(timer_frame=frame, before=before)
    resumed = stop_at(debug, process, user("timer_canary_entry"))
    require(resumed["CS"]==0x23 and resumed["RSP"]==USER_RSP and
            tuple(resumed[k.upper()] for k in REGS)==CANARIES, "GPR or RSP restoration failed")
    completed = at("privilege_return_handler")
    require(completed["RSP"]==stack-40, "Completion frame location")
    completion = qwords(process,stack-40,5)
    require(completion==(user("timer_canary_completed"),0x23,completion[2],USER_RSP,0x1b), "Completion identity")
    post = qwords(process,USER_RSP-136,17)
    require(post==(USER_RSP,)+CANARIES+(SEED,), "Post-return capture mismatch")
    witness=state()
    require(witness[:4]==(1,1,3,user("timer_canary_entry")) and witness[5]&1 and not witness[6]&1 and
            witness[7:9]==(0x10020,0) and not witness[9]&1, "Disarm/EOI witness mismatch")
    require(qwords(process,symbols["timer_window"]+80,20)==tuple(reversed(CANARIES))+frame,"Odin snapshot mismatch")
    if case == "POST_SESSION":
        at("execute_post_session_timer.returned")
        require(not any(memory(process, USER_RSP-136, 136)), "Post-session stack capture still live")
        require(qwords(process,symbols["governed_kernel_pt"]+511*8,1)==(0,), "APIC window remains mapped")
        require(qwords(process,symbols["post_timer_return_stack"],1)==(0,), "Continuation remains live")
    else:
        at("timer_terminal_stop")
    require(state()[:3]==(0,1,4),"Completion not consumed")
    return dict(timer_frame=frame,completion_frame=completion,post_capture=post,controller=witness,
                pending_supervisor_flags=pending_flags,pending_entries=pending_count,apic_pte=hex(pte))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--profile",choices=CONTRACT["profiles"],required=True)
    p.add_argument("--control",choices=CONTRACT["controls"])
    args=p.parse_args()
    out=args.output.resolve()
    out.mkdir(exist_ok=False,parents=True)
    for case in ([args.control] if args.control else CONTRACT["controls"]):
        d=out/case
        d.mkdir()
        env=os.environ | {"KOZO_TIMER_CONTROL":case,"KOZO_RUNTIME_OUTPUT":str(d)}
        with (d/"build.log").open("w") as log:
            subprocess.run(["bash","scripts/build_boot_image.sh"],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
            second = env | {"KOZO_RUNTIME_OUTPUT": str(d/"second")}
            subprocess.run(["bash","scripts/build_boot_image.sh"],cwd=ROOT,env=second,stdout=log,stderr=subprocess.STDOUT,check=True)
        elf = Path("boot_image/image-root/boot/kozo/kozo-kernel.elf")
        content = (d/elf).read_bytes()
        require(content == (d/"second"/elf).read_bytes(), f"{case}: whole-ELF drift")
        require(not any(token in content for token in (bytes(ROOT), b"/Users/", b"/home/", b"/tmp/", b"/_work/")),
                f"{case}: build path in fixture ELF")
        data=observe_guest(d/"boot_image",lambda *a:capture(case,*a),d/"interrupts.log")
        data.update(control=case,elf_sha256=hashlib.sha256(content).hexdigest(),
                    iso_sha256=hashlib.sha256((d/"boot_image/kozo.iso").read_bytes()).hexdigest())
        (d/"capture.json").write_text(json.dumps(data,indent=2)+"\n")
        version=data["qmp"]["qemu"]
        require(".".join(str(version[k]) for k in ("major","minor","micro"))==args.profile,"Wrong QMP triple")
        profile=CONTRACT["profiles"][args.profile]
        if "timer_frame" in data:
            require(data["timer_frame"][2]==int(profile["timer_flags"],16),"Wrong profile-specific timer flags")
        events=(d/"interrupts.log").read_text()
        hardware=len(re.findall(r"\bv=20\b.*?\bi=0 cpl=3\b",events))
        require(hardware==int(case in ("RETURN","EXHAUSTED","UNARMED")),"Unexpected external deliveries")
        if case=="RETURN":
            require(data["completion_frame"][2]==int(profile["completion_flags"],16),"Wrong software completion flags")
        if case=="SPOOF":
            require(re.search(r"\bv=0d e=0102 i=0 cpl=3\b",events),"Missing software INT protection fault")
        if case in ("UNARMED","EXHAUSTED","CPL0"):
            diagnostic = "KOZO_TIMER_RING0_VIOLATION" if case=="CPL0" else "KOZO_TIMER_VIOLATION"
            require(diagnostic in data["serial"], "Missing timer rejection diagnostic")
        require(("KOZO_TIMER_CPL3_RETURN_OK" in data["serial"])==(case=="RETURN"),"Success diagnostic mismatch")
        print(case,"PASS",data["qmp"],flush=True)


if __name__=="__main__":
    main()
