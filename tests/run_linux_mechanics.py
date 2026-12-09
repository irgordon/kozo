"""Boot controlled probe images and inspect actual hardware transitions."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from harness.linux_mechanics_oracle import CALLS,FS_BASE,GPRS,RSP,check_return,expected,require,verify
from tests.linux_mechanics_inputs import build_probes,sites
from tests.run_dependent_service_chain import observe_guest,qmp_command,stop_at
from tests.run_phase3a_surface import physical,qwords


def inspect(case,call_sites,term):
    def probe(debug,qmp,sym):
        def stop(va):
            return stop_at(debug,qmp,sym[va] if isinstance(va,str) else va)
        def fs():
            text=qmp_command(qmp,"human-monitor-command",{"command-line":"info registers"})
            return int(re.search(r"\bFS\s*=[0-9a-f]+\s+([0-9a-f]+)",text,re.I)[1],16)
        def aperture():
            require(qwords(qmp,sym["governed_kernel_pt"]+510*8,1)==(0,),"aperture leak")
        initial=stop("b_machine");orig=fs();sup=initial["CR3"]
        delta=sup-sym["governed_pml4"];root=sym["b_tables"]+delta;pool=sym["b_pool"]+delta
        def capture(n):
            actual=physical(qmp,sym["lx_capture"]+delta,256)
            want=(b"ABCDEF" if n else b"").ljust(256,b"\0")
            require(actual==want and physical(qmp,sym["lx_bytes"]+delta,8)==struct.pack("<Q",n),"partial capture")
        def state(va):
            return struct.unpack("<Q",physical(qmp,va,8))[0]
        gate_before={n:qwords(qmp,sym["governed_idt"]+16*n,2) for n in (8,13,14)}
        rsp0=qwords(qmp,sym["governed_tss"]+4,1)
        regs=stop(0x4010d5)
        require(regs["CR3"]==root and regs["CS"]==0x23 and regs["RSP"]==RSP and
                regs["RDX"]==0 and fs()==0,"hardware IRETQ")
        live=0;captured=0;opens=13
        calls=CALLS[1:2] if case=="GUARD" else CALLS
        hardware=[]
        for i,(site,(nr,rc,d)) in enumerate(zip(call_sites,calls)):
            before=stop(site)
            require(before["RAX"]==nr and fs()==live,"probe syscall input")
            if nr==65535:
                require(all(before[k]==0xabc0000000000001+j for j,k in enumerate(GPRS[:-1])),"missing sentinels")
            regs=stop("b_lstar")
            require(regs["CR3"]==root and fs()==live and regs["RCX"]==site+2,"hardware syscall")
            regs=stop("b_governed")
            require(regs["CR3"]==sup and fs()==orig and qwords(qmp,sym["b_opens"],1)==(opens,),"governed entry")
            aperture();capture(captured)
            if nr==158 and rc==0: live=FS_BASE
            if nr==20 and rc>0: captured=rc
            after=stop(site+2);opens+=d
            check_return(before,after,rc,site,root,fs(),live)
            hardware.append(dict(site=site,nr=nr,rc=rc,entry_user_regs={k:before[k] for k in GPRS},
                                 returned_user_regs={k:after[k] for k in GPRS},return_rip=after["RIP"],
                                 return_fs=fs(),restored_kernel_fs=orig,opens_after=opens,stderr_bytes=captured))
            require(state(sym["b_opens"]+delta)==opens,"unexpected aperture access")
            capture(captured)
        stop(term)
        require(fs()==FS_BASE and state(pool+9*4096+0x7b8)==0x6374726c46533021,"FS:0 witness")
        if case=="GUARD":
            r=stop("b_pf")
            require(r["CR2"]==0x600000 and r["CR3"]==root and fs()==FS_BASE,"fault origin")
            require(r["RSP"]==sym["b_stack"]+4096-48,"TSS frame placement")
            frame=qwords(qmp,r["RSP"],6)
            require(frame[:3]==(4,term,0x23) and frame[4:]==(RSP,0x1b),"fault frame")
        else:
            r=stop("b_lstar")
            require(r["RAX"]==231 and r["RDI"]==0x101 and r["CR3"]==root,"exit_group input")
        r=stop("b_governed")
        require(r["CR3"]==sup and fs()==orig,"terminal pivot");aperture();capture(captured)
        r=stop("b_after")
        require(fs()==orig and r["CR3"]==sup and qwords(qmp,sym["b_scratch"],512)==(0,)*512,"transfer cleanup")
        require(all(qwords(qmp,sym["governed_idt"]+16*n,2)==v for n,v in gate_before.items()) and
                qwords(qmp,sym["governed_tss"]+4,1)==rsp0,"IDT/RSP0 restoration")
        r=stop("boot_terminal_halt");aperture();capture(0)
        require(r["CR3"]==sup and fs()==orig,"terminal state")
        for pa,size in ((pool,49152),(root,32768),(sym["b_stage"]+delta,65536)):
            require(physical(qmp,pa,size)==bytes(size),"physical residue")
        return dict(root=root,pool=pool,orig_fs=orig,opens_before_reclaim=opens,returns=hardware)
    return probe


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",required=True,type=Path);p.add_argument("--replay",type=Path)
    p.add_argument("--profile",required=True,choices=("8.2.2","11.1.2"))
    args=p.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    if not args.replay:
        build_probes(out/"modules")
        subprocess.run([ROOT/"scripts/build_boot_image.sh"],check=True,env=os.environ|dict(
            KOZO_RUNTIME_OUTPUT=str(out),KOZO_PHASE3B_CONTROL="MECHANICS",KOZO_PHASE3B_IMAGES=str(out/"modules")))
    results={}
    for case in ("RETURN","GUARD"):
        iso=((args.replay or out/"boot_image")/f"p3b_{case}.iso").resolve()
        with tempfile.TemporaryDirectory() as tmp:
            tree=Path(tmp);(tree/"kozo.iso").symlink_to(iso)
            elf=tree/"image-root/boot/kozo/kozo-kernel.elf";elf.parent.mkdir(parents=True)
            subprocess.run(["xorriso","-osirrox","on","-indev",iso,"-extract","/boot/kozo/kozo-kernel.elf",elf,
                            "-extract","/boot/kozo/input.elf",tree/"probe"],check=True)
            blob=(tree/"probe").read_bytes();calls,term=sites(blob)
            snap=observe_guest(tree,inspect(case,calls,term),raw_serial=True)
            ver=snap.pop("qmp")["qemu"]
            require(".".join(str(ver[k]) for k in ("major","minor","micro"))==args.profile,"profile")
            serial=snap.pop("serial");(out/f"{case}.log").write_bytes(serial.encode("ascii"))
            verify(serial,expected(case,calls,term,snap["root"],snap["orig_fs"]))
            snap.update(kernel=hashlib.sha256(elf.read_bytes()).hexdigest(),iso=hashlib.sha256(iso.read_bytes()).hexdigest(),
                        module=hashlib.sha256(blob).hexdigest());results[case]=snap
    require(results["RETURN"]["kernel"]==results["GUARD"]["kernel"] and
            results["RETURN"]["iso"]!=results["GUARD"]["iso"],"matrix identity")
    (out/"receipt.json").write_text(json.dumps(dict(profile=args.profile,cases=results),indent=2)+"\n")


if __name__=="__main__": main()
