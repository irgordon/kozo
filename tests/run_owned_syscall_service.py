"""Qualify fixed request dispatch and response delivery with physical-page readbacks."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import struct
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tests.run_isolated_syscall import capture, observe_guest, validate, require, MASK
from harness.validators_impl.schema import validate_named_document

ROOT=Path(__file__).resolve().parents[1]
SPEC=json.loads((ROOT/"contracts/bounded_isolated_syscall_service_contract.v0.json").read_bytes())
validate_named_document("bounded_isolated_syscall_service", SPEC)


def check_disposition(i,serial,trace,calls,status,results):
    require([s for s in serial.splitlines() if s in SPEC["markers"]]==[SPEC["markers"][i]],"Wrong disposition")
    require(re.findall(r"\bv=(\w\w)\b.*?\bi=[01] cpl=3\b",trace)==(["81","20"] if i else ["81","20","81"]),"Vector sequence")
    require(calls==(1,int(i!=1)) and status==(0,int(i==3)) and results==(42,1730 if i in (0,2) else 0),"Odin receipts")


def check_page(raw,slots):
    expected=bytearray(4096)
    for offset,words in slots:
        struct.pack_into("<4Q",expected,offset,*words)
    require(raw==expected,"Physical data page differs")


def inspect(image,out,profile,mode):
    trace=out.with_suffix(".trace")
    data=observe_guest(image,lambda *args:capture(*args,service=True),trace,use_gdb=False)
    d=data["raw"]
    data["flags"]=[hex(x) for x in (d["owner_live"][0],d["owner_entries"][10],d["owner_captures"][16],
                   d["owner_frames"][2],d["owner_tick_frame"][2],d["owner_live"][1],d["owner_entries"][25],
                   d["owner_captures"][33],d["owner_frames"][7])]
    for key,path in (("iso","kozo.iso"),("elf","image-root/boot/kozo/kozo-kernel.elf")):
        data[key+"_sha256"]=hashlib.sha256((image/path).read_bytes()).hexdigest()
    out.write_text(json.dumps(data,indent=2)+"\n")
    events=trace.read_text()
    check_disposition(mode,data["serial"],events,d["svc_calls"],d["svc_status"],d["svc_results"])
    pins=SPEC["profiles"][profile]
    require([int(f,16) for f in data["flags"][:7]]==pins[:7],"A, switch or B entry flags")
    if not mode:
        validate(data,events,profile,0,service=True)
        require([int(f,16) for f in data["flags"]]==pins,"Full profile flag pairing")
    else:
        a,b=d["isolated_roots"]
        require(a!=b and not (a|b)&0xfff and d["isolated_loads"][:3]==(b,a,b)
                and d["isolated_load_count"]==(3,) and d["owner_checks"]==(a,a,a,b,0,0,a,0),"B entry root")
        require(int(re.search(r"\bCR3=([0-9a-fA-F]+)",data["regs"])[1],16)==b and
                d["owner_counts"]==(1,1) and d["owner_ctx"]==(1,) and d["sc_phase"]==(4,),"Rejection phase")
        require(not any(d["owner_frames"][5:]+d["owner_captures"][17:]) and
                bytes.fromhex(data["walks"][1]["stack"])==bytes(4096),"B continued")
        cap=d["owner_captures"][:17]
        require(cap==(0x400000002ff0,)+d["owner_entries"][:15]+(0xe97,) and
                bytes.fromhex(data["walks"][0]["stack"])==bytes(0xf68)+struct.pack("<17Q",*cap)+bytes(16),"A stack changed")
        require(d["sc_closed"]==(d["sc_baseline"][0],0,0,0,0),"MSR teardown")
    require(".".join(str(data["qmp"]["qemu"][k]) for k in ("major","minor","micro"))==profile,"Profile")
    require(d["svc_b_zero"]==(1,1),"B data baseline")
    require(len({w[key] for w in data["walks"] for key in ("stack_pa","data_pa")})==4,"Aliased data/stack")
    for i,(x,w) in enumerate(zip((41,65536 if mode==3 else 1729),data["walks"])):
        y=x+1
        req=(0x000200014b5a3332,x,0,0)
        resp=(0x0000000152533332,x,y,0)
        witness=(0x0000000157543332,x+4*y+0x3201,8*x+y+0x3202,0)
        slots=((0,req),) if i and mode else ((0,req),(128,resp),(256,witness))
        check_page(bytes.fromhex(w["data"]),slots)
        pa=int(w["data_pa"],16)
        for table,idx in zip(w["tables"],(128,0,0,1)):
            e=int(table[idx],16)
            require(e&~(MASK|0x60)==(0x8000000000000007 if idx==1 else 7),"Effective data permissions")
        side=(i,d["isolated_roots"][i],pa,1)
        expected_response=(0,)*8 if i and mode in (1,3) else resp+side
        require(d["svc_requests"][8*i:8*i+8]==req+side and
                d["svc_responses"][8*i:8*i+8]==expected_response,"Supervisor provenance mismatch")
    selected=int(mode not in (1,2))
    require(d["svc_selected_owner"]==(selected,d["isolated_roots"][selected],
            int(data["walks"][selected]["data_pa"],16),1),"Wrong sidecar presented")
    print(profile,SPEC["controls"][mode],"PASS",flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--image",type=Path,help="Replay an existing positive fixture")
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--profile",choices=SPEC["profiles"],required=True)
    args=p.parse_args()
    for mode,name in enumerate(SPEC["controls"]):
        if mode and args.image: break
        out=args.output.resolve()/name
        out.mkdir(parents=True,exist_ok=False)
        image=args.image or out/"boot_image"
        if not args.image:
            with (out/"build.log").open("w") as log:
                subprocess.run(["bash","scripts/build_boot_image.sh"],cwd=ROOT,check=True,stdout=log,stderr=subprocess.STDOUT,
                               env=os.environ|{"KOZO_SYSCALL_CONTROL":name,"KOZO_RUNTIME_OUTPUT":str(out)})
        inspect(image,out/"capture.json",args.profile,mode)
