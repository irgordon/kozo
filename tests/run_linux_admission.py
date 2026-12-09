"""Inspect the inactive root and every payload frame before and after reclaim."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from harness.linux_admission_oracle import FAIL,NX,PAGE,records,require,verify_memory,verify_serial
from tests.linux_admission_inputs import CASES,modules,write_inputs
from tests.run_dependent_service_chain import observe_guest,qmp_command,stop_at
from tests.run_phase3a_surface import physical,qwords


def probe_case(case,blob):
    def probe(debug,qmp,sym):
        regs=stop_at(debug,qmp,sym["b_stop"])
        sup=qwords(qmp,sym["governed_page_table_root_physical"],1)[0]
        require(regs["CR3"]==sup,"active root")
        delta=sup-sym["governed_pml4"]
        root,pool,stage=[sym[k]+delta for k in ("b_tables","b_pool","b_stage")]
        regions=sorted(((root,32768),(pool,49152),(stage,65536)))
        require(all(base%PAGE==0 for base,_ in regions) and
                all(a+n<=b for (a,n),(b,_) in zip(regions,regions[1:])),"physical storage overlap")
        pool_slot=(sym["b_pool"]>>12)&511
        require(qwords(qmp,sym["governed_kernel_pt"]+8*pool_slot,12)==(0,)*12,
                "permanent governed mapping of payload pool")
        require(qwords(qmp,sym["b_request"]+40,1)==(0,),"retained Limine response pointer")
        ok=case=="echo"
        n=12 if ok else FAIL[case][3]
        expected=[0]*4096
        for page,slot,child,flags in ((0,0,1,7),(1,0,2,7),(2,2,3,7),(2,3,4,7),
                                      (0,511,5,3),(5,510,6,3),(6,1,7,3)):
            expected[page*512+slot]=(root+PAGE*child)|flags
        for name,flags in (("b_transition",1),("governed_gdt",NX|1),("governed_tss",NX|1),
                           ("governed_idt",NX|1),("b_stack",NX|3),("b_scratch",NX|3),
                           ("double_fault_stack",NX|3)):
            addresses=[sym[name]]+([sym[name]+103] if name=="governed_tss" else [])
            for va in addresses:
                expected[7*512+(va>>12&511)]=((va&~4095)+delta)|flags
        for frame in range(n):
            i=3*512+frame if frame<10 else 4*512+frame-9
            flags=5 if 1<=frame<=6 else NX|5 if frame in (0,7) else NX|7
            expected[i]=(pool+frame*PAGE)|flags
        require(physical(qmp,root,32768)==struct.pack("<4096Q",*expected),"exact inactive root hierarchy")
        aperture=qwords(qmp,sym["governed_kernel_pt"]+510*8,1)[0]
        require(aperture==((pool+11*PAGE)|NX|1 if ok else 0),"live governed aperture")
        staged=blob if case!="oversized" else b""
        require(physical(qmp,stage,65536)==staged.ljust(65536,b"\0"),"staging contents")
        dirty=verify_memory(blob,n,physical(qmp,pool,49152))
        regs=stop_at(debug,qmp,sym["boot_terminal_halt"])
        require(regs["CR3"]==sup and qwords(qmp,sym["governed_kernel_pt"]+510*8,1)==(0,),"terminal root")
        for address,length in ((pool,49152),(stage,65536),(root,32768)):
            require(physical(qmp,address,length)==bytes(length),"terminal physical residue")
        return dict(root=root,pool=pool,stage=stage,acquired=n,dirty_image_frames=dirty)
    return probe


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--reference",required=True,type=Path)
    p.add_argument("--profile",required=True,choices=("8.2.2","11.1.2"))
    p.add_argument("--replay",type=Path)
    args=p.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    cases=modules(args.reference.read_bytes())
    if not args.replay:
        write_inputs(args.reference,out/"modules")
        subprocess.run([ROOT/"scripts/build_boot_image.sh"],check=True,env=os.environ|dict(
            KOZO_PHASE3B_CONTROL="ADMISSION",KOZO_RUNTIME_OUTPUT=str(out),KOZO_PHASE3B_IMAGES=str(out/"modules")))
    results={}
    for case in CASES:
        iso=((args.replay or out/"boot_image")/f"p3b_{case}.iso").resolve()
        with tempfile.TemporaryDirectory() as tmp:
            tree=Path(tmp);(tree/"kozo.iso").symlink_to(iso)
            elf=tree/"image-root/boot/kozo/kozo-kernel.elf";elf.parent.mkdir(parents=True)
            subprocess.run(["xorriso","-osirrox","on","-indev",iso,"-extract","/boot/kozo/kozo-kernel.elf",elf,
                            "-extract","/boot/kozo/input.elf",tree/"module"],check=True)
            blob=cases[case];require((tree/"module").read_bytes()==blob,"packaged module")
            result=observe_guest(tree,probe_case(case,blob),raw_serial=True)
            version=result.pop("qmp")["qemu"]
            require(".".join(str(version[k]) for k in ("major","minor","micro"))==args.profile,"QEMU")
            serial=result.pop("serial");(out/f"{case}.log").write_bytes(serial.encode("ascii"))
            verify_serial(serial,records(case,len(blob),result["root"],result["pool"]))
            result.update(kernel=hashlib.sha256(elf.read_bytes()).hexdigest(),iso=hashlib.sha256(iso.read_bytes()).hexdigest())
            results[case]=result
    require(len({v["kernel"] for v in results.values()})==1 and len({v["iso"] for v in results.values()})==6,"matrix identity")
    (out/"receipt.json").write_text(json.dumps(dict(profile=args.profile,cases=results),indent=2)+"\n")


if __name__=="__main__": main()
