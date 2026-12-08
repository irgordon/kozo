"""Qualify headless scanout and guest port I/O on one Gate 1 ISO."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from harness.fixed_rust_user import read_sections, read_symbols
from harness.phase3a_gate1_oracle import PREFIX, require, verify_gate1_boot
from tests.run_timer_delivery import qwords
from tests.run_user_exception_controls import qmp_command


def check_window(qmp, sym, fb_pa, pages, active):
    def translate(va):
        return qmp_command(qmp, "human-monitor-command", {"command-line": f"gva2gpa {va:#x}"}).strip()

    pt = sym["g1_pt"]
    delta = int(translate(pt).removeprefix("gpa: "), 16)-pt
    directory = qwords(qmp, sym["governed_kernel_pd"]+16, 2)
    for i, entry in enumerate(directory):
        expected = ((pt+delta+i*4096)|3) if active and pages > i*512 else 0
        require(entry & ~0x20 == expected if expected else entry == 0, "device directory mismatch")
    for start in range(0,1024,64):
        for i,entry in enumerate(qwords(qmp,pt+8*start,64),start):
            expected = ((fb_pa+i*4096)|(1<<63)|0x1b) if active and i < pages else 0
            require(entry & ~0x60 == expected if expected else entry == 0, f"device leaf {i} mismatch")
    require(qwords(qmp,sym["governed_kernel_pt"]+510*8,1) == (0,), "arena aperture present")
    for name in ("g1_hhdm","g1_framebuffer","g1_memmap"):
        require(qwords(qmp,sym[name]+40,1) == (0,), f"{name} response pointer retained")


def boot(iso, qemu, profile, out, sym, keys):
    out.mkdir()
    ppm = out/"scanout.ppm"
    serial = bytearray()
    with tempfile.TemporaryDirectory(prefix="kozo-g1-",dir="/tmp") as tmp:
        endpoints = [str(Path(tmp)/s) for s in ("serial","qmp")]
        args = [qemu,"-S","-machine","q35,accel=tcg","-cpu","qemu64","-m","256M",
                "-display","none","-vga","none","-device","VGA,id=g1vga,vgamem_mb=16",
                "-monitor","none","-no-shutdown","-no-reboot","-cdrom",iso]
        for option,path in zip(("-serial","-qmp"),endpoints):
            args.extend([option,f"unix:{path},server=on,wait=off"])
        with subprocess.Popen(args) as proc, socket.socket(socket.AF_UNIX) as uart, socket.socket(socket.AF_UNIX) as mon:
            try:
                for sock,path in zip((uart,mon),endpoints):
                    deadline = time.monotonic()+10
                    while True:
                        try:
                            sock.connect(path)
                            break
                        except (FileNotFoundError, ConnectionRefusedError):
                            require(proc.poll() is None and time.monotonic()<deadline,"socket startup failed")
                            time.sleep(.01)
                    sock.settimeout(20)
                with mon.makefile("rw",encoding="ascii") as stream:
                    qmp = SimpleNamespace(stdin=stream,stdout=stream)
                    version = json.loads(stream.readline())["QMP"]["version"]["qemu"]
                    require(".".join(str(version[k]) for k in ("major","minor","micro"))==profile,"wrong QEMU")

                    def command(name, args=None):
                        require(qmp_command(qmp,name,args)=={}, f"{name}: unexpected reply")

                    def wait_line(line):
                        deadline = time.monotonic()+25
                        while line.encode() not in bytes(serial).replace(b"\r\n",b"\n").split(b"\n")[:-1]:
                            uart.settimeout(max(.01,deadline-time.monotonic()))
                            chunk = uart.recv(65536)
                            require(chunk and time.monotonic()<deadline,"guest failed to reach "+line)
                            serial.extend(chunk)

                    command("qmp_capabilities")
                    command("cont")
                    wait_line(PREFIX+"READY step=1 phase=SCANOUT_AND_KEY1")
                    command("stop")
                    # Read BAR after PCI enumeration, not its reset value.
                    pci = qmp_command(qmp,"query-pci")
                    device, = [dev for bus in pci for dev in bus["devices"] if dev["qdev_id"]=="g1vga"]
                    bar, = [r for r in device["regions"] if r["bar"]==0]
                    command("screendump",{"format":"ppm","filename":str(ppm)})
                    frame = qwords(qmp,sym["g1_frame"],5)
                    pa,_,_,_,pages = frame
                    require(0 < pages <= 1024 and bar["address"] <= pa and
                            pa+pages*4096 <= bar["address"]+bar["size"], "framebuffer outside VGA BAR")
                    check_window(qmp,sym,pa,pages,True)
                    command("cont")
                    for i,key in enumerate(keys):
                        if i:
                            wait_line(PREFIX+"READY step=2 phase=KEY2")
                        command("input-send-event",{"events":[{"type":"key","data":{
                            "down":down,"key":{"type":"qcode","data":key.lower()}}} for down in (True,False)]})
                    wait_line("KOZO_RUNTIME_RETURN_OK")
                    check_window(qmp,sym,pa,pages,False)
                    command("quit")
            finally:
                (out/"serial.log").write_bytes(serial)
                if proc.poll() is None:
                    proc.terminate()
    result = verify_gate1_boot(serial.decode("ascii"),ppm.read_bytes(),keys)
    require(int(result["fb_pa"],16)==pa,"reported framebuffer PFN differs from live mapping")
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output",type=Path,required=True)
    ap.add_argument("--profile",choices=("8.2.2","11.1.2"),required=True)
    ap.add_argument("--replay",type=Path,help="Use this existing ISO without rebuilding")
    args = ap.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True,exist_ok=True)
    iso = args.replay or out/"boot_image/kozo.iso"
    if not args.replay:
        subprocess.run([ROOT/"scripts/build_boot_image.sh"],check=True,env=os.environ |
                       dict(KOZO_PHASE3A_CONTROL="DEVICES",KOZO_RUNTIME_OUTPUT=str(out)))
    with tempfile.TemporaryDirectory() as tmp:
        elf = Path(tmp)/"image.elf"
        subprocess.run(["xorriso","-osirrox","on","-indev",iso,"-extract","/boot/kozo/kozo-kernel.elf",elf],check=True)
        image = elf.read_bytes()
    symbols = {s["name"]:s["value"] for s in read_symbols(read_sections(image))}
    require(not {"p2_client_pml4","g3_launch_trampoline"} & symbols.keys(),"application machinery present")
    result = dict(profile=args.profile,kernel=hashlib.sha256(image).hexdigest(),iso=hashlib.sha256(iso.read_bytes()).hexdigest())
    for case,keys in (("positive",("A","B")),("timeout",())):
        result[case] = boot(iso,os.getenv("KOZO_QEMU_BIN","qemu-system-x86_64"),args.profile,out/case,symbols,keys)
    (out/"receipt.json").write_text(json.dumps(result,indent=2)+"\n")


if __name__ == "__main__":
    main()
