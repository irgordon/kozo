"""Build isolated-root controls or replay a packaged positive image without breakpoints."""
import argparse
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.run_dependent_service_chain import observe_guest, require, qmp_command
from tests.run_timer_delivery import qwords, CANARIES, USER_RSP
from tests.run_user_exception_controls import parse_memory_words
from harness.validators_impl.schema import validate_named_document

CONTRACT = json.loads((ROOT / "contracts/bounded_isolated_cr3_switch_contract.v0.json").read_bytes())
validate_named_document("bounded_isolated_cr3_switch_contract", CONTRACT)
MASK = 0x000ffffffffff000


def examine(case, profile, process, symbols):
    def monitor(cmd):
        return qmp_command(process, "human-monitor-command", {"command-line": cmd})

    def physical(pa, size):
        chunks = []
        for off in range(0, size, 128):
            n = min(size-off, 128)//4
            words = parse_memory_words(monitor(f"xp /{n}wx {pa+off:#x}"))
            require(len(words) == n, "Incomplete physical read")
            chunks.append(struct.pack(f"<{n}I", *words))
        return b"".join(chunks)

    qmp_command(process, "cont")
    deadline = time.monotonic()+12
    while time.monotonic() < deadline:
        regs = monitor("info registers")
        if f"RIP={symbols['timer_terminal_stop']+2:016x}" in regs:
            break
        time.sleep(.02)
    else:
        raise ValueError("Fixture did not reach terminal halt: "+regs)
    qmp_command(process, "stop")
    reg = lambda name: int(re.search(r"\b"+name+r"=([0-9a-fA-F]+)", regs)[1],16)
    read = lambda sym,n: qwords(process,symbols[sym],n)
    roots = read("isolated_roots",2)
    require(all(x and x == x & MASK for x in roots) and roots[0]!=roots[1],"Invalid root pair")
    for root, name in zip(roots, ("governed_pml4", "isolated_pml4")):
        response=monitor(f"gva2gpa {symbols[name]:#x}").strip()
        require(int(response.removeprefix("gpa: "),16)==root,
                "Root witness disagrees with translated supervisor symbol")
    tabs = []
    for idx,root in enumerate(roots):
        pa=root
        for slot in (128,0,0,None):
            table=struct.unpack("<512Q",physical(pa,4096))
            if slot==128:
                require([i for i,e in enumerate(table) if e] == [128,511],"Unexpected root slots")
                if idx==0:
                    supervisor=table[511]
                else:
                    require(table[511]==supervisor and not supervisor&4,"Supervisor subtree differs")
            if slot is not None:
                require(table[slot]&~(MASK|0x60)==7,"Wrong intermediate flags")
                pa=table[slot]&MASK
        tabs.append(table)
    a,b=tabs
    stacks=[t[2]&MASK for t in tabs]
    require(b[0]&~0x60==a[0]&~0x60 and b[0]&~(MASK|0x60)==5,"Code mapping")
    require(a[1]&7==7 and b[1]==a[4]==b[4]==0 and not any(b[3:]),"Unexpected data/probe mapping")
    shared=case=="CR3_SHARED_STACK_PFN"
    glob=case=="CR3_PTE_GLOBAL_OR_LOWBITS"
    require((stacks[0]==stacks[1])==shared and
            all(t[2]&~(MASK|0x60)==(0x8000000000000007 | (0x100 if glob and i else 0))
                for i,t in enumerate(tabs)), "Stack PFN or flags")
    code=CONTRACT["controls"].index(case)
    phase=read("switch_phase",1)[0]
    loads=read("isolated_loads",read("isolated_load_count",1)[0]) if read("isolated_load_count",1)[0] else ()
    expected_loads=(roots[1],roots[0],roots[1],roots[0],roots[1],roots[0])
    count=(6,2,0,0,5)[code]
    require(loads==expected_loads[:count] and reg("CR3")== (roots[1] if code==4 else roots[0]),"Root load sequence")
    require(read("isolated_rejection",1)==(code,) and phase==(4,1,0,0,3)[code],"Wrong disposition")
    result=dict(roots=list(map(hex,roots)),stack_pfns=[hex(p>>12) for p in stacks],
                stack_pas=list(map(hex,stacks)),loads=list(map(hex,loads)),phase=phase,rejection=code,
                image_end=hex(symbols["__kernel_loaded_image_end"]))
    require(symbols["__kernel_loaded_image_end"]<0xffffffff803ff000,"MMIO overlap")
    if code==1:
        require(read("switch_slot_b",21)[20]==roots[0],"Wrong-context root not presented")
    if code==4:
        frame=qwords(process,symbols["privilege_return_stack_top"]-48,6)
        require(reg("CR2")==0x400000001000 and frame[0]==4 and frame[2]==35,"Wrong PF")
        result.update(cr2=hex(reg("CR2")),pf_frame=frame)
    if code:
        return result
    entries=read("isolated_entries",4)
    policies=read("isolated_policy",4)
    require(entries==roots*2 and all(not x&0x220080 for x in (*policies,reg("CR4"))),"Entry roots or CR4")
    comps=read("switch_completions",40)
    result.update(entries=list(map(hex,entries)),cr4=list(map(hex,policies)),contexts={})
    for i,name in enumerate(("a","b")):
        page=physical(stacks[i],4096)
        capture=struct.unpack_from("<17Q",page,0xf68)
        gprs=tuple(x^(0x5555555555555555 if i else 0) for x in CANARIES)
        seed=(0xa97,0x242)[i]
        flags=int(CONTRACT["profiles"][profile][i],16)
        slot=read("switch_slot_"+name,21)
        require(slot[-1]==roots[i],"TCB root mismatch")
        for raw,suffix in ((slot[:20],"entry"),(comps[20*i:20*i+20],"completed")):
            rip=0x400000000000+symbols[f"switch_canary_{name}_{suffix}"]-symbols["user_probe_code_start"]
            require(raw==gprs[::-1]+(rip,35,flags,USER_RSP,27),"Wrong saved frame")
        require(capture==(USER_RSP,)+gprs+(seed,) and not any(page[:0xf68]+page[0xff0:]),"Physical stack mismatch")
        result["contexts"][name]=dict(tick=hex(slot[17]),completion=hex(comps[20*i+17]),
                                      pushfq=hex(capture[-1]),capture=capture,page_sha256=hashlib.sha256(page).hexdigest())
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--profile",required=True,choices=CONTRACT["profiles"])
    p.add_argument("--image",type=Path,help="Replay an existing positive fixture")
    args=p.parse_args()
    for case in (["CR3_SWITCH"] if args.image else CONTRACT["controls"]):
        out=args.output.resolve()/case
        out.mkdir(parents=True,exist_ok=False)
        image=args.image or out/"boot_image"
        if not args.image:
            with (out/"build.log").open("w") as log:
                subprocess.run(["bash","scripts/build_boot_image.sh"],cwd=ROOT,check=True,stdout=log,stderr=subprocess.STDOUT,
                               env=os.environ|{"KOZO_TIMER_CONTROL":case,"KOZO_RUNTIME_OUTPUT":str(out)})
        evidence=observe_guest(image,lambda _,proc,syms:examine(case,args.profile,proc,syms),
                               out/"interrupts.log",use_gdb=False)
        if case=="CR3_SWITCH":
            trace=(out/"interrupts.log").read_text()
            require(re.findall(r"\bv=(20|81)\b.*?\bi=[01] cpl=3\b",trace)==["20","20","81","81"],
                    "Expected two ticks followed by two directed completions")
        v=evidence["qmp"]["qemu"]
        require(".".join(str(v[k]) for k in ("major","minor","micro"))==args.profile,"Wrong QEMU")
        require(("KOZO_SWITCH_OBS_CLOSED" in evidence["serial"])==(case=="CR3_SWITCH"),"Closure marker")
        evidence.update(control=case,iso_sha256=hashlib.sha256((image/"kozo.iso").read_bytes()).hexdigest())
        (out/"capture.json").write_text(json.dumps(evidence,indent=2)+"\n")
        print(case,"PASS",evidence["roots"],evidence["stack_pas"],flush=True)
