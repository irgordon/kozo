"""Boot the same media twice. Only the QMP key order varies."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from harness.phase3a_gate1_oracle import require
from harness.phase3a_gate3_oracle import verify, WRITES, CLEARS
from tests.run_dependent_service_chain import observe_guest,stop_at,debug_packet,qmp_command
from tests.run_phase3a_surface import physical,qwords,check_window
from tests.build_phase3a_surface import build


def inject_until_stop(debug,qmp,target,key):
    require(debug_packet(debug,f"Z1,{target:x},1")=="OK","arm next hardware stop")
    with ThreadPoolExecutor(max_workers=1) as worker:
        stopped=worker.submit(debug_packet,debug,"c")
        deadline=time.monotonic()+5
        while not qmp_command(qmp,"query-status")["running"]:
            require(not stopped.done() and time.monotonic()<deadline,"guest did not resume")
        events=[dict(type="key",data=dict(down=down,key=dict(type="qcode",data=key.lower())))
                for down in (True,False)]
        require(qmp_command(qmp,"input-send-event",dict(events=events))=={},"hardware input")
        require(stopped.result(timeout=20).startswith(("T05","S05")),"unexpected stop")
    require(debug_packet(debug,f"z1,{target:x},1")=="OK","remove hardware stop")
    regs=qmp_command(qmp,"human-monitor-command",{"command-line":"info registers"})
    require(f"RIP={target:016x}" in regs,"wrong post-injection RIP")


def probe_case(out,order):
    def probe(debug,qmp,sym):
        for step in range(8):
            target=sym[f"interactive_stop{step}"]
            if step in (2,3,4):
                inject_until_stop(debug,qmp,target,(order+"A")[step-2])
            else:
                stop_at(debug,qmp,target)
            if step==0:
                pa,_,_,_,pages=qwords(qmp,sym["g1_frame"],5)
                sup=qwords(qmp,sym["governed_page_table_root_physical"],1)[0]
                delta=sup-sym["governed_pml4"]
                arena=sym["__phase2_arena_start"]+delta
            regs=qmp_command(qmp,"human-monitor-command",{"command-line":"info registers"})
            require(int(regs.split("CR3=")[1].split()[0],16)==sup,"wrong checkpoint root")
            check_window(qmp,sym,pa,pages,True)
            for name,n in (("g2_client_writes",WRITES[step]),("g2_supervisor_clears",CLEARS[step])):
                require(qwords(qmp,sym[name],1)==(n,),name)
            if step in (1,2,3,5,6):
                leaf=qwords(qmp,sym["p2_user_pt"]+8,1)[0]
                require(leaf&~0x60==(arena+4096)|(1<<63)|7,"surface frame/permissions")
            if step in (4,7):
                require(physical(qmp,arena,28672)==bytes(28672),"slot-boundary arena residue")
            require(qmp_command(qmp,"screendump",dict(filename=str(out/f"{step}.ppm"),format="ppm"))=={},"capture")
        stop_at(debug,qmp,sym["boot_terminal_halt"])
        check_window(qmp,sym,pa,pages,False)
        require(physical(qmp,arena,28672)==bytes(28672) and qwords(qmp,sym["p2_user_pt"],512)==(0,)*512,"terminal residue")
        return dict(arena=arena,root=sym["p2_client_pml4"]+delta)
    return probe


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--profile",choices=("8.2.2","11.1.2"),required=True)
    p.add_argument("--replay",type=Path)
    args=p.parse_args()
    out=args.output.resolve()
    out.mkdir(parents=True,exist_ok=True)
    if not args.replay:
        for role in ("interactive","successor"): build(out/"modules",role)
        subprocess.run([ROOT/"scripts/build_boot_image.sh"],check=True,env=os.environ|dict(
            KOZO_RUNTIME_OUTPUT=str(out),KOZO_PHASE3A_CONTROL="INTERACTIVE",
            KOZO_PHASE3A_IMAGE=str(out/"modules/interactive.elf"),
            KOZO_PHASE3A_BAD_IMAGE=str(out/"modules/successor.elf")))
    iso=(args.replay or out/"boot_image/kozo.iso").resolve()
    sha=lambda file: hashlib.sha256(file.read_bytes()).hexdigest()
    with tempfile.TemporaryDirectory() as tmp:
        tree=Path(tmp)
        (tree/"kozo.iso").symlink_to(iso)
        elf=tree/"image-root/boot/kozo/kozo-kernel.elf"
        elf.parent.mkdir(parents=True)
        cmd=["xorriso","-osirrox","on","-indev",iso,"-extract","/boot/kozo/kozo-kernel.elf",elf]
        for n in "ab": cmd.extend(["-extract",f"/boot/kozo/{n}.elf",tree/n])
        subprocess.run(cmd,check=True)
        for n,role in zip("ab",("interactive","successor")):
            require((tree/n).read_bytes()==(iso.parent.parent/"modules"/(role+".elf")).read_bytes(),
                    "packaged module differs from external fixture")
        result=dict(profile=args.profile,iso=sha(iso),kernel=sha(elf),modules=[sha(tree/n) for n in "ab"])
        require(len(set(result["modules"]))==2,"distinct client images")
        for order in ("AB","BA"):
            dest=out/order
            dest.mkdir(exist_ok=True)
            snap=observe_guest(tree,probe_case(dest,order),raw_serial=True)
            serial=snap.pop("serial")
            (dest/"serial.log").write_bytes(serial.encode("ascii"))
            version=snap.pop("qmp")["qemu"]
            require(".".join(str(version[k]) for k in ("major","minor","micro"))==args.profile,"profile")
            snap["frames"]=verify(serial,[(dest/f"{i}.ppm").read_bytes() for i in range(8)],
                                  order,snap["root"],snap["arena"]+4096)
            result[order]=snap
        ab,ba=[result[k]["frames"] for k in ("AB","BA")]
        require(ab[2]==ba[3] and ab[3]==ba[2] and len(set(ab))==5,"cross-order identity")
        (out/"receipt.json").write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    main()
