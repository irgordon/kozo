"""Failure-only proof that post-Odin exchange permissions gate copy-out."""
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
from harness.fixed_rust_user import read_sections
from harness.phase1_rust_client import CLIENT_SHA256
from tests.run_dependent_service_chain import observe_guest, qmp_command, require
from tests.run_timer_delivery import qwords
from tests.run_user_exception_controls import parse_memory_words, terminal_registers_match


def inspect(_, process, symbols):
    def monitor(command):
        return qmp_command(process, "human-monitor-command", {"command-line": command})

    qmp_command(process, "cont")
    deadline = time.monotonic() + 20
    halt = symbols["p1c_abort_clean_stack.halt"]
    while time.monotonic() < deadline:
        registers = monitor("info registers")
        if terminal_registers_match(registers, halt):
            break
        time.sleep(.05)
    else:
        raise ValueError("Expected fail-closed halt: " + registers)
    qmp_command(process, "stop")
    before, after = qwords(process, symbols["p1_injected_before"], 2)
    require(before & 0x8000000000000007 == 0x8000000000000007 and
            after == before & ~2, "PTE mutation was not RW-only")
    require(qwords(process, symbols["p1_injected"], 1) == (1,), "Injection not reached")
    require(qwords(process, symbols["p1_odin_calls"], 1) == (1,) and
            qwords(process, symbols["p1_copyout_count"], 1) == (0,),
            "Odin/copy-out boundary")
    prior = qwords(process, symbols["p1_response_before"], 4)
    pa = qwords(process, symbols["p1_pa_exch"], 1)[0]
    words = parse_memory_words(monitor(f"xp /8wx {pa+0x80:#x}"))
    require(len(words) == 8, "Incomplete physical response read")
    physical = struct.unpack("<4Q", struct.pack("<8I", *words))
    require(physical == prior and prior[0] == 0xffffffffffffffff,
            "Response was written despite downgraded leaf")
    require(qwords(process, symbols["p1_grant_state"], 1) == (2,) and
            qwords(process, symbols["p1_user_pt"], 4) == (0,)*4,
            "Failure did not revoke addressability")
    root = int(re.search(r"\bCR3=([0-9a-fA-F]+)", registers)[1], 16)
    require(root == qwords(process, symbols["p1_supervisor_root"], 1)[0],
            "Halt under wrong root")
    return dict(before=hex(before), after=hex(after), response=list(map(hex, physical)),
                odin_calls=1, copyout_count=0, root=hex(root), disposition="fail_closed_halt")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--profile", required=True, choices=("8.2.2", "11.1.2"))
    parser.add_argument("--replay", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    directory = args.replay or args.output
    if not args.replay:
        env = os.environ | dict(KOZO_PHASE1_CONTROL="APERTURE",
                                KOZO_PHASE1_CASE="post_odin_downgrade",
                                KOZO_RUNTIME_OUTPUT=str(directory))
        subprocess.run([str(ROOT / "scripts/build_boot_image.sh")], env=env,
                       check=True, stdout=subprocess.DEVNULL)
    image = directory / "boot_image/image-root/boot/kozo/kozo-kernel.elf"
    page = next(s["data"] for s in read_sections(image.read_bytes())
                if s["name"] == ".user_client_code")
    require(hashlib.sha256(page).hexdigest() == CLIENT_SHA256, "Client page changed")
    receipt = observe_guest(directory / "boot_image", inspect, use_gdb=False)
    version = receipt["qmp"]["qemu"]
    profile = ".".join(str(version[k]) for k in ("major", "minor", "micro"))
    require(profile == args.profile, "QEMU profile mismatch")
    require("KOZO_RUNTIME_RETURN_OK" not in receipt["serial"], "Unexpected continuation")
    (args.output / "serial.log").write_text(receipt.pop("serial"))
    receipt["iso_sha256"] = hashlib.sha256((directory / "boot_image/kozo.iso").read_bytes()).hexdigest()
    (args.output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print("post_odin_downgrade: PASS")


if __name__ == "__main__":
    main()
