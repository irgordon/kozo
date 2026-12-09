"""Five debugger-paused screendumps and terminal physical sweep of one ISO."""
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
from harness.phase3a_gate1_oracle import require
from harness.phase3a_gate1_oracle import verify_frames,verify_serial
from tests.build_phase3a_surface import build,inspect
from tests.run_phase2_admission import payload as bad_payload
from tests.run_dependent_service_chain import observe_guest,qmp_command,stop_at
from tests.run_user_exception_controls import parse_memory_words
from tests.run_timer_delivery import qwords
from tests.run_phase3a_devices import check_window


def physical(qmp,pa,size):
    data=bytearray()
    for off in range(0,size,128):
        n=min(128,size-off)//4
        words=parse_memory_words(qmp_command(qmp,"human-monitor-command",
            {"command-line":f"xp /{n}wx {pa+off:#x}"}))
        require(len(words)==n,"incomplete physical read")
        data.extend(struct.pack(f"<{n}I",*words))
    return bytes(data)


def observation(out):
    def probe(debug,qmp,sym):
        ppms=[]
        counters=[]
        for step in range(5):
            regs=stop_at(debug,qmp,sym[f"g2_stop{step}"])
            if step == 0:
                frame=qwords(qmp,sym["g1_frame"],5)
                pa,pages=frame[0],frame[4]
            require(regs["CR3"]==qwords(qmp,sym["governed_page_table_root_physical"],1)[0],
                    "checkpoint outside governed CR3")
            require(qwords(qmp,sym["governed_kernel_pt"]+510*8,1)==(0,),"aperture at checkpoint")
            check_window(qmp,sym,pa,pages,True)
            path=out/f"frame{step}.ppm"
            require(qmp_command(qmp,"screendump",{"filename":str(path),"format":"ppm"})=={},"screendump")
            ppms.append(path.read_bytes())
            names=("g2_client_writes","g2_supervisor_clears","g2_rejects")
            a,b,c=(qwords(qmp,sym[k],1)[0] for k in names)
            counters.append(dict(client=a,clear=b,reject=c))
        stop_at(debug,qmp,sym["boot_terminal_halt"])
        check_window(qmp,sym,pa,pages,False)
        delta=int(qmp_command(qmp,"human-monitor-command",{
            "command-line":f"gva2gpa {sym['governed_pml4']:#x}"}).strip().removeprefix("gpa: "),16)-sym["governed_pml4"]
        arena=sym["__phase2_arena_start"]+delta
        buf=physical(qmp,arena,28672)
        surface=physical(qmp,arena+4096,4096)
        require(qwords(qmp,sym["p2_user_pt"],512)==(0,)*512,"client leaf retained")
        return dict(ppms=ppms,counters=counters,arena=buf,surface=surface,arena_pa=arena,fb_pa=pa)
    return probe


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",required=True,type=Path)
    parser.add_argument("--profile",required=True,choices=("8.2.2","11.1.2"))
    parser.add_argument("--replay",type=Path)
    args=parser.parse_args()
    out=args.output.resolve()
    out.mkdir(parents=True,exist_ok=True)
    modules=out/"modules"
    if args.replay:
        modules=args.replay.parent.parent/"modules"
        spec=inspect(modules/"surface.elf")
        iso=args.replay.resolve()
    else:
        spec=build(modules)
        (modules/"bad_entry_rw.elf").write_bytes(bad_payload("rb_bad_entry_rw"))
        env=os.environ | dict(KOZO_RUNTIME_OUTPUT=str(out),KOZO_PHASE3A_CONTROL="SURFACE",
                              KOZO_PHASE3A_IMAGE=str(modules/"surface.elf"),
                              KOZO_PHASE3A_BAD_IMAGE=str(modules/"bad_entry_rw.elf"))
        subprocess.run([ROOT/"scripts/build_boot_image.sh"],env=env,check=True)
        iso=out/"boot_image/kozo.iso"
    with tempfile.TemporaryDirectory() as tmp:
        image=Path(tmp)
        (image/"kozo.iso").symlink_to(iso)
        elf=image/"image-root/boot/kozo/kozo-kernel.elf"
        elf.parent.mkdir(parents=True)
        subprocess.run(["xorriso","-osirrox","on","-indev",iso,"-extract",
                        "/boot/kozo/kozo-kernel.elf",elf,"-extract",
                        "/boot/kozo/a.elf",image/"a.elf"],check=True)
        require((image/"a.elf").read_bytes()==(modules/"surface.elf").read_bytes(),"module bytes drift")
        snap=observe_guest(image,observation(out),raw_serial=True)
        version=snap["qmp"]["qemu"]
        require(".".join(str(version[k]) for k in ("major","minor","micro"))==args.profile,"QEMU version")
        serial=snap.pop("serial")
        (out/"serial.log").write_bytes(serial.encode("ascii"))
        verify_serial(serial)
        verdict=verify_frames(snap.pop("ppms"),snap.pop("counters"),snap.pop("surface"),snap.pop("arena"))
        verdict.update(profile=args.profile,iso=hashlib.sha256(iso.read_bytes()).hexdigest(),
                       kernel=hashlib.sha256(elf.read_bytes()).hexdigest(),surface_module=spec["sha256"],
                       arena_pa=snap["arena_pa"],surface_pa=snap["arena_pa"]+4096,
                       fb_pa=snap["fb_pa"])
        (out/"receipt.json").write_text(json.dumps(verdict,indent=2)+"\n")


if __name__=="__main__":
    main()
