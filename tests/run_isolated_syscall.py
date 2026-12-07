"""Qualify fixed isolated syscall owners; retain each QMP dump before validation."""
import argparse
import hashlib
import json
import os
import subprocess
import re
import struct
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tests.run_dependent_service_chain import observe_guest, qmp_command, require
from tests.run_timer_delivery import qwords, USER_RSP
from tests.run_user_exception_controls import parse_memory_words

MASK = 0x000ffffffffff000
ROOT = Path(__file__).resolve().parents[1]
from harness.validators_impl.schema import validate_named_document
CONTRACT=json.loads((ROOT/"contracts/bounded_isolated_syscall_contract.v0.json").read_bytes())
validate_named_document("bounded_isolated_syscall",CONTRACT)


def capture(_, proc, sym, *, service=False):
    monitor = lambda cmd: qmp_command(proc, "human-monitor-command", {"command-line":cmd})
    qmp_command(proc, "cont")
    deadline = time.monotonic()+12
    while time.monotonic()<deadline:
        regs = monitor("info registers")
        if f"RIP={sym['timer_terminal_stop']+2:016x}" in regs:
            break
        time.sleep(.02)
    qmp_command(proc,"stop")
    sizes = dict(sc_phase=1,sc_cr4=1,sc_baseline=1,sc_armed=5,sc_closed=5,owner_ctx=1,
                 owner_counts=2,owner_entries=30,owner_captures=34,owner_live=2,owner_checks=8,
                 owner_candidates=8,owner_frames=10,owner_tick_frame=5,owner_pending=1,
                 owner_pending_flags=1,isolated_roots=2,isolated_load_count=1,isolated_loads=6,
                 owner_ud_fault_verified=1,owner_ud_teardown_verified=1,owner_ud_frame=5)
    if service:
        sizes.update(svc_requests=16,svc_responses=16,svc_calls=2,svc_status=2,svc_results=2,svc_b_zero=2,
                     svc_selected_owner=4)
    d={k:qwords(proc,sym[k],n) for k,n in sizes.items()}
    def physical(pa,n):
        raw=b""
        for i in range(0,n,128):
            words=parse_memory_words(monitor(f"xp /{min(n-i,128)//4}wx {pa+i:#x}"))
            raw+=struct.pack(f"<{len(words)}I",*words)
        return raw
    walks=[]
    for root in d["isolated_roots"]:
        pages=[]
        pa=root
        for idx in (128,0,0,2):
            raw=physical(pa,4096)
            if len(raw)!=4096: break
            entries=struct.unpack("<512Q",raw)
            pages.append({i:hex(e) for i,e in enumerate(entries) if e})
            pa=entries[idx]&MASK
            if not pa: break
        walks.append(dict(root=hex(root),tables=pages,stack_pa=hex(pa),stack=physical(pa,4096).hex() if pa else ""))
        if service and len(pages)==4:
            data_pa=int(pages[-1].get(1,"0"),16)&MASK
            walks[-1].update(data_pa=hex(data_pa),data=physical(data_pa,4096).hex() if data_pa else "")
    user=lambda k:0x400000000000+sym[k]-sym["user_probe_code_start"]
    sites=[[user(CONTRACT["contexts"][ctx][k]) for k in ("call","ret","completion")] for ctx in ("a","b")]
    return dict(raw=d,walks=walks,regs=regs,sites=sites,spin=user(CONTRACT["spin"]),
                supervisor_rsp=sym["privilege_return_stack_top"],halt=sym["timer_terminal_stop"]+2,
                lstar=sym[CONTRACT["lstar"]],image_end=sym["__kernel_loaded_image_end"])


def check_path(serial,trace,mode):
    markers=CONTRACT["markers"]
    expected=[("81",1),("20",0)]+([("81",1)] if mode==0 else [("06",0)] if mode==4 else [])
    require([line for line in serial.splitlines() if line in markers]==[markers[mode]],"Wrong disposition")
    require([(v,int(i)) for v,i in re.findall(r"\bv=(\w\w)\b.*?\bi=([01]) cpl=3\b",trace)]==expected,"Wrong CPL3 vector sequence")


def validate(data,trace,profile,mode,*,service=False):
    d=data["raw"]
    a,b=d["isolated_roots"]
    checks=(a,a,a,0 if mode==4 else b,(a if mode==3 else 0 if mode==4 else b),0 if mode else b,a,0 if mode else a)
    require(a!=b and not (a|b)&0xfff and d["owner_checks"]==checks,"Root binding")
    loads=(b,a,b) if mode in (1,2) else (b,a,b,a)
    require(d["isolated_load_count"]==(len(loads),) and d["isolated_loads"][:len(loads)]==loads,"Root readbacks")
    reg=lambda name:int(re.search(r"\b"+name+r"=([0-9a-fA-F]+)",data["regs"])[1],16)
    require(reg("CR3")==loads[-1] and reg("RIP")==data["halt"],"Halt root/PC")
    require(d["owner_counts"]==(1,int(mode!=4)) and d["sc_phase"]==((4 if mode else 6),)
            and d["owner_ctx"]==(1,), "Lifecycle")
    if mode in (1,2,3):
        require(reg("RSP")==data["supervisor_rsp"] and not reg("RFL")&0x200,"Unsafe rejection stack/IF")
    require(d["owner_ud_fault_verified"]==d["owner_ud_teardown_verified"]==(int(mode==4),),"UD witnesses")
    if mode==4:
        frame=d["owner_ud_frame"]
        require(frame==(data["sites"][1][0],35,frame[2],USER_RSP,27),"Wrong disabled-SCE frame")
    require(d["owner_pending"][0]&1 and not d["owner_pending_flags"][0]&0x200,"Pending window")
    require(data["image_end"]<0xffffffff803ff000 and not d["sc_cr4"][0]&0x220080,"MMIO or CR4 policy")
    baseline=d["sc_baseline"][0]
    require(baseline&0xd01==0xd00 and d["sc_armed"]==(baseline|1,0x0010000800000000,data["lstar"],0,0x47700)
            and d["sc_closed"]==(baseline,0,0,0,0),"MSRs")
    wa,wb=data["walks"]
    require(wa["stack_pa"]!=wb["stack_pa"] and data["sites"][0][1]!=data["sites"][1][1],"Context alias")
    for i,(w,seed,base,root) in enumerate(zip(data["walks"],(0xe97,0x246),(0x51ac,0x624b),(a,b))):
        tables=w["tables"]
        require(len(tables)==4 and set(tables[0])=={128,511} and tables[0][511]==wa["tables"][0][511]
                and set(tables[1])==set(tables[2])=={0},"Unexpected hierarchy")
        leaf=tables[3]
        require(set(leaf)==({0,1,2} if i==0 or service else {0,2}) and int(leaf[2],16)&~(MASK|0x60)==0x8000000000000007
                and int(leaf[0],16)&~0x60==int(wa["tables"][3][0],16)&~0x60,"User mappings")
        call,ret,done=data["sites"][i]
        entry=d["owner_entries"][15*i:15*i+15]
        cap=d["owner_captures"][17*i:17*i+17]
        frame=d["owner_frames"][5*i:5*i+5]
        if mode and i:
            require(not any(cap+frame) and bytes.fromhex(w["stack"])==bytes(4096),"B returned after rejection")
        if mode==4 and i:
            require(not any(entry+d["owner_candidates"][4:]),"B entered LSTAR")
            continue
        require(call+2==ret and entry[2]==ret and entry[10]==seed and
                all(x==(base<<48)+j+1 for j,x in enumerate(entry) if j not in (2,10)),"LSTAR entry")
        require(d["owner_candidates"][4*i:4*i+4]==(root,data["sites"][0][1] if i and mode==1 else ret,USER_RSP,
                0xe97 if i and mode in (1,2) else seed),"Candidate ownership")
        require(d["owner_live"][i]==2,"Profile LSTAR flags")
        if mode and i:
            continue
        require(cap==(USER_RSP,)+entry+(seed,) and frame==(done,35,frame[2],USER_RSP,27)
                and frame[2]&~0x10000==seed and not d["owner_live"][i]&0x47700,"Completion")
        require(bytes.fromhex(w["stack"])==bytes(0xf68)+struct.pack("<17Q",*cap)+bytes(16),"Physical capture")
    tick=d["owner_tick_frame"]
    require(tick==(data["spin"],35,tick[2],USER_RSP,27) and tick[2]&~0x10000==0xe97,"Spin frame")
    pins=CONTRACT["profile_flags"][profile]
    if not service:
        require([int(x,16) for x in data["flags"][:5]]==pins[:5],"A/spin profile flags")
    if not mode and not service:
        require([int(x,16) for x in data["flags"][5:]]==pins[5:],"B profile flags")
    check_path(data["serial"],trace,mode)
    require(".".join(str(data["qmp"]["qemu"][k]) for k in ("major","minor","micro"))==profile,"Profile")


def qualify(image,out,profile,mode):
    trace=out/"guest.trace"
    data=observe_guest(image,capture,trace,use_gdb=False)
    for key,path in (("iso","kozo.iso"),("elf","image-root/boot/kozo/kozo-kernel.elf")):
        data[key+"_sha256"]=hashlib.sha256((image/path).read_bytes()).hexdigest()
    d=data["raw"]
    data["flags"]=[f"0x{x:016x}" for x in (d["owner_live"][0],d["owner_entries"][10],d["owner_captures"][16],
                   d["owner_frames"][2],d["owner_tick_frame"][2],d["owner_live"][1],d["owner_entries"][25],
                   d["owner_captures"][33],d["owner_frames"][7])]
    payload=json.dumps(data,indent=2)
    (out/"capture.json").write_text(payload+"\n")
    validate(data,trace.read_text(),profile,mode)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--image",type=Path,help="Replay a hosted positive image")
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--profile",choices=CONTRACT["profile_flags"],required=True)
    args=p.parse_args()
    for mode,name in enumerate(CONTRACT["controls"]):
        if mode and args.image: break
        out=args.output.resolve()/name
        out.mkdir(parents=True,exist_ok=False)
        image=args.image or out/"boot_image"
        if not args.image:
            with (out/"build.log").open("w") as log:
                subprocess.run(["bash","scripts/build_boot_image.sh"],cwd=ROOT,check=True,stdout=log,stderr=subprocess.STDOUT,
                               env=os.environ|{"KOZO_SYSCALL_CONTROL":name,"KOZO_RUNTIME_OUTPUT":str(out)})
        qualify(image,out,args.profile,mode)
        print(name,"PASS",flush=True)
