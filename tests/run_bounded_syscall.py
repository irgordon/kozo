"""Exercise and verify the fixed syscall controls without debugger breakpoints."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tests.observe_syscall import capture, observe_guest, require

from harness.validators_impl.schema import validate_named_document

CONTRACT = json.loads((ROOT/"contracts/bounded_syscall_contract.v0.json").read_bytes())
validate_named_document("bounded_syscall_contract", CONTRACT)
MODES = CONTRACT["controls"]
MARKERS = ["KOZO_SYSCALL_OBS_CLOSED"] + ["KOZO_SYSCALL_REJECT_"+s for s in
           ("NONCANONICAL_RCX","RSP_BOUNDS","RSP_ALIGN","R11_IOPL","SCE_DISABLED_UD")]


def check_path(index, serial, trace):
    require([x for x in serial.splitlines() if x in MARKERS]==[MARKERS[index]],"Wrong disposition")
    require(len(re.findall(r"\bv=81\b.*?\bi=1 cpl=3\b",trace))==int(index==0),"Unexpected int81 count")
    require(len(re.findall(r"\bv=06\b.*?\bi=0 cpl=3\b",trace))==int(index==5),"Unexpected #UD count")
    require(not re.search(r"\bv=0[de]\b",trace),"Unexpected GP/PF")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--profile",required=True,choices=("8.2.2","11.1.2"))
    p.add_argument("--negatives",action="store_true")
    p.add_argument("--image",type=Path)
    args=p.parse_args()
    for index,mode in enumerate(MODES):
        if (args.negatives and not index) or (args.image and index):
            continue
        out=args.output.resolve()/mode
        out.mkdir(parents=True,exist_ok=False)
        image=args.image or out/"boot_image"
        if not args.image:
            with (out/"build.log").open("w") as log:
                subprocess.run(["bash","scripts/build_boot_image.sh"],cwd=ROOT,check=True,stdout=log,stderr=subprocess.STDOUT,
                               env=os.environ|{"KOZO_SYSCALL_CONTROL":mode,"KOZO_RUNTIME_OUTPUT":str(out)})
        trace=out/"interrupts.log"
        elf=image/"image-root/boot/kozo/kozo-kernel.elf"
        from harness.fixed_rust_user import read_sections,read_symbols
        sections=read_sections(elf.read_bytes())
        sym={s["name"]:s["value"] for s in read_symbols(sections)}
        resolved={k:sym[n] for k,n in CONTRACT["symbols"].items()}
        # Validate the linked terminal prologue: five scalar frame latches,
        # then CLD before comparisons, calls or string instructions.
        code=next(s for s in sections if s["name"]==".text")
        start=sym["syscall_observe_done"]-code["address"]
        prologue=code["data"][start:start+60]
        prefix=b""
        for i in range(5):
            load=bytes.fromhex("488b0424") if not i else bytes.fromhex("488b4424")+bytes([8*i])
            require(prologue[len(prefix):].startswith(load+bytes.fromhex("488905")),"Frame latch order")
            prefix+=prologue[len(prefix):len(prefix)+len(load)+7]
        require(prologue[len(prefix):].startswith(b"\xfc"),"Missing terminal CLD")
        data=observe_guest(image,lambda *a:capture(*a,out/"dump.json",index),trace,use_gdb=False)
        v=data["qmp"]["qemu"]
        require(".".join(str(v[k]) for k in ("major","minor","micro"))==args.profile,"Wrong QEMU")
        check_path(index,data["serial"],trace.read_text())
        if not index:
            require(data["flags"]==CONTRACT["profiles"][args.profile],"Profile flag words")
            require(int(data["cr4"],16)&0x220080==0 and int(data["armed"]["LSTAR"],16)==resolved["lstar"],"CR4 or LSTAR")
        data.update(mode=mode,iso_sha256=hashlib.sha256((image/"kozo.iso").read_bytes()).hexdigest())
        (out/"capture.json").write_text(json.dumps(data,indent=2)+"\n")
        print(mode,"PASS",flush=True)
