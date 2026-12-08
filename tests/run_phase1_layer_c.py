"""Build and verify all six ADR 0033 lifecycle cases against QMP and serial."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from harness.fixed_rust_user import read_sections, read_symbols
from harness.phase1_layer_c_oracle import CASES, verify_case, verify_cross_boot_suite
from tests.run_dependent_service_chain import observe_guest, qmp_command, require
from tests.run_user_exception_controls import parse_memory_words, terminal_registers_match


def inspect(_, process, symbols):
    def monitor(command):
        return qmp_command(process, "human-monitor-command", {"command-line": command})

    qmp_command(process, "cont")
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        registers = monitor("info registers")
        if terminal_registers_match(registers, symbols["boot_terminal_halt"]):
            break
        time.sleep(.05)
    else:
        raise ValueError("Lifecycle did not return to terminal halt: " + registers)
    qmp_command(process, "stop")
    response = monitor(f"gva2gpa {symbols['governed_pml4']:#x}")
    root = int(response.strip().removeprefix("gpa: "), 16)
    delta = root - symbols["governed_pml4"]
    client_root = symbols["p1_client_pml4"] + delta
    priv = symbols["__phase1_arena_start"] + delta
    leaves = monitor(f"x /8wx {symbols['p1_user_pt']:#x}")
    require(len(parse_memory_words(leaves)) == 8 and
            not any(parse_memory_words(leaves)), "Client leaves survived teardown")
    kernel_slots = []
    for offset in range(0, 4096, 128):
        words = parse_memory_words(monitor(
            f"x /32wx {symbols['p1_kern_pt']+offset:#x}"))
        require(len(words) == 32, "Incomplete client kernel PT readback")
        kernel_slots.extend(struct.unpack("<16Q", struct.pack("<32I", *words)))
    present = {index for index, entry in enumerate(kernel_slots) if entry & 1}
    require(present == {7, 22, 24, 25, 27, 28} and
            not kernel_slots[510] and not kernel_slots[511],
            "Client supervisor allowlist drift")

    def physical_page(address):
        chunks = []
        for offset in range(0, 4096, 128):
            words = parse_memory_words(monitor(f"xp /32wx {address+offset:#x}"))
            require(len(words) == 32, "Incomplete physical scrub readback")
            chunks.append(struct.pack("<32I", *words))
        return b"".join(chunks)

    pages = [physical_page(priv+i*4096) for i in range(3)]
    require(all(page == bytes(4096) for page in pages), "Residual client physical bytes")
    aperture = parse_memory_words(monitor(f"x /2wx {symbols['governed_kernel_pt']+510*8:#x}"))
    require(aperture == [0, 0], "Aperture still mapped")
    return dict(client_root=client_root, priv=priv, supervisor=root,
                kernel_slots=sorted(present),
                scrub_sha256=[hashlib.sha256(page).hexdigest() for page in pages])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--profile", required=True, choices=("8.2.2", "11.1.2"))
    parser.add_argument("--replay", type=Path, help="Directory with one boot_image per case")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    receipts = {}
    digests = {}
    for case in CASES:
        directory = args.replay / case if args.replay else args.output / case
        if not args.replay:
            env = os.environ | dict(KOZO_PHASE1_CONTROL="APERTURE", KOZO_PHASE1_CASE=case,
                                    KOZO_RUNTIME_OUTPUT=str(directory))
            subprocess.run([str(ROOT / "scripts/build_boot_image.sh")], env=env, check=True,
                           stdout=subprocess.DEVNULL)
        image = directory / "boot_image/image-root/boot/kozo/kozo-kernel.elf"
        sections = read_sections(image.read_bytes())
        symbols = {symbol["name"]: symbol["value"] for symbol in read_symbols(sections)}
        page = next(s["data"] for s in sections
                    if s["name"] == ".user_client_code")
        digests[case] = hashlib.sha256(page).hexdigest()
        result = observe_guest(directory / "boot_image", inspect, use_gdb=False)
        lines = result["serial"].splitlines()
        require(lines.count("KOZO_PHASE1_CLIENT_LAYOUT_OK") == 1, "Missing linked layout marker")
        first = lines.index("KOZO_PHASE1_CLIENT_LAYOUT_OK") + 1
        readback = lines[first:first+7]
        expected = [
            f"{result['supervisor']-symbols['governed_pml4']+symbols['__phase1_client_code_start']:016x}",
            f"{result['supervisor']-symbols['governed_pml4']+symbols['__phase1_client_code_start']|5:016x}",
            *(f"{result['priv']+i*4096 | (1<<63) | 7:016x}" for i in range(3)),
            "0000000000000000", "000000000000001a"]
        require(readback == expected, "Pre-launch user page mapping drift")
        version = result["qmp"]["qemu"]
        profile = ".".join(str(version[key]) for key in ("major", "minor", "micro"))
        require(profile == args.profile, "QEMU profile mismatch")
        verify_case(case, result["serial"], result["client_root"], result["priv"],
                    result["supervisor"])
        receipt = {key: value for key, value in result.items() if key != "serial"}
        receipt["iso_sha256"] = hashlib.sha256((directory / "boot_image/kozo.iso").read_bytes()).hexdigest()
        receipt["client_sha256"] = digests[case]
        receipt["serial_log"] = str(args.output / f"{case}.serial.log")
        (args.output / f"{case}.serial.log").write_text(result["serial"])
        receipts[case] = receipt
        print(f"{case}: PASS", flush=True)
    verify_cross_boot_suite(digests)
    (args.output / "receipt.json").write_text(json.dumps(receipts, indent=2) + "\n")


if __name__ == "__main__":
    main()
