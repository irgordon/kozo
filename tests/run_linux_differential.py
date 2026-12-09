"""Boot two orders of a single staged Linux ELF and compare to a live native receipt."""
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
from harness.phase3b_gate3_oracle import PIN,require,rows,verify_wire,validate_native,check_clean,check_capture
from tests.run_dependent_service_chain import observe_guest,stop_at,qmp_command
from tests.run_phase3a_surface import physical,qwords


def observation(order,ref,module):
    def probe(debug,qmp,sym):
        stop=lambda k:stop_at(debug,qmp,sym[k] if isinstance(k,str) else k)
        def fs():
            text=qmp_command(qmp,"human-monitor-command",{"command-line":"info registers"})
            return int(re.search(r"\bFS\s*=[0-9a-f]+\s+([0-9a-f]+)",text,re.I)[1],16)
        def captures():
            return dict(stdout=physical(qmp,sym["ld_out"]+delta,256),stderr=physical(qmp,sym["lx_capture"]+delta,256),
                        stdout_len=qwords(qmp,sym["ld_out_len"],1)[0],stderr_len=qwords(qmp,sym["lx_bytes"],1)[0])
        def governed(r):
            require(r["CR3"]==sup and fs()==orig and qwords(qmp,sym["governed_kernel_pt"]+510*8,1)==(0,),
                    "checkpoint root, FS or aperture")
        slots=[];checkpoints=[]
        for i,mode in enumerate(order.split("_")):
            r=stop("b_machine")
            if i==0:
                orig=fs();sup=r["CR3"];delta=sup-sym["governed_pml4"]
                root=sym["b_tables"]+delta;pool=sym["b_pool"]+delta
            governed(r)
            # Linux_State: table pointer and eight u64s, active byte, open[3].
            fd_state=sym["kernel::lx"]+delta+72
            require(physical(qmp,fd_state,4)==bytes([1,1,1,1]),"fresh open fds and active grant")
            require(physical(qmp,sym["ld_writable"]+delta,4)[:3]==bytes([0,mode=="WR",1]),"new slot rights")
            check_capture(captures(),dict(stdout="",stderr=""))
            r=stop(0x4010d5)
            require(r["CS"]==0x23 and r["CR3"]==root and r["RSP"]==0x602f30 and fs()==0,"fresh user entry")
            calls=[];client_fs=0
            for nr,native_rc in ref["modes"][mode]["calls"]:
                r=stop("b_lstar")
                require(r["CR3"]==root and r["RAX"]==nr and fs()==client_fs,"syscall origin")
                a,b,c=(r[k] for k in ("RDI","RSI","RDX"))
                governed(stop("b_governed"));before=qwords(qmp,sym["b_opens"],1)[0]
                if nr!=231:
                    governed(stop("b_ret"))
                    after=qwords(qmp,sym["b_opens"],1)[0]
                    ret=stop(r["RCX"])
                    if nr==158: client_fs=0x4097b8
                    rc=1 if nr==218 else native_rc
                    require(ret["CS"]==0x23 and ret["CR3"]==root and ret["RAX"]==rc%(1<<64) and fs()==client_fs,"live return")
                else:
                    after=before
                calls.append((nr,a,b,c,after-before))
            governed(stop(f"b_checkpoint{1+2*i}"))
            buf=physical(qmp,pool,49152)
            dirty=[j for j in range(12) if any(buf[4096*j:4096*(j+1)])]
            require(set(range(10))|{11} <= set(dirty),"vacuous scrub evidence")
            require(physical(qmp,fd_state,4)==bytes([0,1,0,1]) and
                    qwords(qmp,sym["kernel::ld_gen"],1)==(i+1,),"revocation/generation or fd close")
            captured=captures();check_capture(captured,ref["modes"][mode])
            governed(stop(f"b_checkpoint{2+2*i}"))
            check_clean(physical(qmp,pool,49152),physical(qmp,root,32768),
                        physical(qmp,sym["b_stage"]+delta,65536),module,i==1)
            check_capture(captures(),dict(stdout="",stderr=""))
            require(physical(qmp,fd_state,4)==bytes(4) and physical(qmp,sym["ld_writable"]+delta,4)[:3]==bytes(3)
                    and qwords(qmp,sym["b_scratch"],512)==(0,)*512,"stale fd/FS state")
            slots.append(calls)
            checkpoints.append(dict(mode=mode,dirty_frames=dirty,stdout=captured["stdout"][:captured["stdout_len"]].hex(),
                                    stderr=captured["stderr"][:captured["stderr_len"]].hex(),pool_zero_qwords=6144,
                                    table_zero_qwords=4096,staging="zero" if i else PIN))
        governed(stop("boot_terminal_halt"))
        check_clean(physical(qmp,pool,49152),physical(qmp,root,32768),physical(qmp,sym["b_stage"]+delta,65536),module,True)
        return dict(root=root,pool=pool,orig_fs=orig,slots=slots,checkpoints=checkpoints)
    return probe


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True);p.add_argument("--native",type=Path,required=True)
    p.add_argument("--echo",type=Path);p.add_argument("--replay",type=Path)
    p.add_argument("--profile",required=True,choices=("8.2.2","11.1.2"))
    args=p.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    ref=json.loads(args.native.read_bytes());validate_native(ref)
    if not args.replay:
        require(args.echo and args.echo.name=="echo" and hashlib.sha256(args.echo.read_bytes()).hexdigest()==PIN,"build input")
        subprocess.run([ROOT/"scripts/build_boot_image.sh"],check=True,env=os.environ|dict(
            KOZO_RUNTIME_OUTPUT=str(out),KOZO_PHASE3B_CONTROL="DIFFERENTIAL",KOZO_PHASE3B_IMAGES=str(args.echo.resolve().parent)))
    results={}
    for order in ("WR_RO","RO_WR"):
        iso=((args.replay or out/"boot_image")/f"p3b_{order}.iso").resolve()
        with tempfile.TemporaryDirectory() as tmp:
            tree=Path(tmp);(tree/"kozo.iso").symlink_to(iso)
            elf=tree/"image-root/boot/kozo/kozo-kernel.elf";elf.parent.mkdir(parents=True)
            subprocess.run(["xorriso","-osirrox","on","-indev",iso,"-extract","/boot/kozo/kozo-kernel.elf",elf,
                            "-extract","/boot/kozo/input.elf",tree/"echo"],check=True)
            module=(tree/"echo").read_bytes();require(hashlib.sha256(module).hexdigest()==PIN,"module pin")
            snap=observe_guest(tree,observation(order,ref,module),raw_serial=True)
            v=snap.pop("qmp")["qemu"];require(".".join(str(v[k]) for k in ("major","minor","micro"))==args.profile,"profile")
            serial=snap.pop("serial");(out/f"{order}.log").write_bytes(serial.encode("ascii"))
            verify_wire(serial,rows(order,ref,snap["slots"],snap["root"],snap["orig_fs"]))
            snap.update(kernel=hashlib.sha256(elf.read_bytes()).hexdigest(),iso=hashlib.sha256(iso.read_bytes()).hexdigest())
            results[order]=snap
    a,b=results.values()
    require(a["kernel"]==b["kernel"] and a["iso"]!=b["iso"] and a["slots"]==b["slots"][::-1],"cross-order symmetry")
    (out/"receipt.json").write_text(json.dumps(dict(profile=args.profile,module=PIN,
        native_sha256=hashlib.sha256(args.native.read_bytes()).hexdigest(),orders=results),indent=2)+"\n")


if __name__=="__main__":main()
