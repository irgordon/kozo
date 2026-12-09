"""Build and inspect the standalone Gate 2 visual ELF. Never link it into KOZO."""
import argparse
import hashlib
from pathlib import Path
import struct
import subprocess
import tempfile
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from harness.fixed_rust_user import read_sections, read_symbols
from harness.phase2_gate3_oracle import BASE, image_spec

SITES = ("present_interior", "present_corner", "reject_right", "reject_bottom", "client_exit")


def inspect(path, sites=SITES):
    blob = path.read_bytes()
    entry, segments, pages = image_spec(blob)
    symbols = {s["name"]:s["value"] for s in read_symbols(read_sections(blob))}
    if entry != BASE or len(pages) != 2 or len(segments) != 2:
        raise ValueError("visual ELF must have one RX and one RW frame")
    if sorted(s.flags for s in segments) != [5,6]:
        raise ValueError("visual ELF segment permissions drifted")
    surface = symbols["surface_page"]
    if surface & 4095 or surface < BASE or surface >= BASE+8*4096:
        raise ValueError("surface must own one image page")
    if not any(s.va <= surface and surface+4096 <= s.va+s.memory_size and s.flags == 6
               for s in segments):
        raise ValueError("surface is not inside an admitted RW segment")
    locations = {name:symbols[name] for name in sites}
    if len(set(locations.values())) != len(locations):
        raise ValueError("duplicate syscall site")
    return dict(sha256=hashlib.sha256(blob).hexdigest(),length=len(blob),entry=entry,
                surface_va=surface,sites=locations,image_frames=2)


def build(out, role=None):
    out.mkdir(parents=True,exist_ok=True)
    dest = out/("surface.elf" if role is None else role+".elf")
    layout = """ENTRY(client_entry)
PHDRS { rx PT_LOAD FLAGS(5); rw PT_LOAD FLAGS(6); }
SECTIONS {
  . = 0x400000000000;
  .text : { *(.text) } :rx
  . = ALIGN(4096);
  .bss (NOLOAD) : { *(.bss) } :rw
}
"""
    with tempfile.TemporaryDirectory() as wd:
        wd = Path(wd)
        (wd/"layout.ld").write_text(layout)
        flags = ["-DSUCCESSOR"] if role == "successor" else []
        src = "surface.asm" if role is None else "interactive.asm"
        subprocess.run(["nasm",*flags,"-f","elf64","-o",wd/"surface.o",
                        ROOT/"tests/fixtures/phase3a"/src],check=True)
        subprocess.run(["lld","-flavor","gnu","-m","elf_x86_64","--build-id=none",
                        "-z","max-page-size=4096","-T",wd/"layout.ld","-o",dest.resolve(),
                        wd/"surface.o"],check=True)
    return inspect(dest,SITES if role is None else ("poll_site","present_site","exit_site"))


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--output",required=True,type=Path)
    print(build(p.parse_args().output))
