"""Check the reserved supervisor aperture ceiling on every linked kernel."""

import hashlib
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.kernel_elf_report import PT_LOAD, read_elf_header, read_program_headers
from harness.fixed_rust_user import read_sections, read_symbols


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check(image, observation):
    sections = read_sections(image)
    symbols = {s["name"]: s["value"] for s in read_symbols(sections)}
    end = symbols["__kernel_loaded_image_end"]
    require(end < 0xffffffff803fe000, "image overlaps supervisor aperture")
    if "__phase2_arena_start" in symbols:
        pool = symbols["__phase2_arena_start"]
        require(pool % 4096 == 0 and pool >= symbols["governed_page_tables_end"] and
                symbols["__phase2_arena_end"] == end == pool + 7*4096, "Phase 2 arena bounds")
        check_reservation(read_program_headers(image, read_elf_header(image)), pool, end)
    if not observation:
        require(not any(s["name"] == ".user_client_code" for s in sections)
                and "p1_client_entry" not in symbols, "unexpected Phase 1 client")
    regions = (("__phase1_page_tables", ".phase1_tables", 7),
               ("__phase1_arena", ".phase1_client_arena", 3))
    previous = symbols["governed_page_tables_end"]
    for prefix, name, pages in regions:
        matches = [s for s in sections if s["name"] == name and s["size"]]
        bounds = [prefix + suffix for suffix in ("_start", "_end")]
        if not observation:
            require(not matches and not any(b in symbols for b in bounds),
                    "unexpected Phase 1 storage")
            continue
        start, stop = (symbols[b] for b in bounds)
        require(len(matches) == 1, f"missing or duplicate {name}")
        s = matches[0]
        require(start == previous and start % 4096 == 0 and stop-start == pages*4096
                and (s["address"], s["size"], s["type"], s["flags"]) ==
                (start, stop-start, 8, 3), f"invalid {name} geometry or permissions")
        previous = stop
    if observation:
        require(previous == end, "arena is not the final loaded region")
        base = symbols["governed_page_tables_start"]
        segments = read_program_headers(image, read_elf_header(image))
        check_reservation(segments, base, end)
        page = next(s for s in sections if s["name"] == ".user_probe_code")
        check_legacy_page(page)


def check_reservation(segments, base, end):
    require(any(p.header_type == PT_LOAD and p.flags == 6 and
                p.virtual_address <= base and end <= p.virtual_address + p.memory_size
                for p in segments), "RW PT_LOAD does not reserve tables and arena")


def check_legacy_page(page):
    require(page["size"] == 4096 and hashlib.sha256(page["data"]).hexdigest() ==
            "f0c3405f9a52d6a2cbcc5160d73f29f4d8fcecae3be0022b42441c0aca956b23",
            "legacy user probe page drift")


if __name__ == "__main__":
    check(Path(sys.argv[1]).read_bytes(), sys.argv[2] == "APERTURE")
