"""Qualify the fixture-only two-context switch and its four rejection sites."""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.observe_switch import capture
from tests.run_dependent_service_chain import memory, observe_guest, qmp_command, require
from tests.run_timer_delivery import qwords
from harness.validators_impl.schema import validate_named_document

CONTRACT = json.loads((ROOT / "contracts/bounded_context_switch_contract.v0.json").read_text())
validate_named_document("bounded_context_switch_contract_v0", CONTRACT)
CONTROLS = tuple(CONTRACT["controls"])


def rejected(case, _debug, process, symbols):
    qmp_command(process, "cont")
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        regs = qmp_command(process, "human-monitor-command", {"command-line": "info registers"})
        if f"RIP={symbols['timer_terminal_stop'] + 2:016x}" in regs:
            break
        time.sleep(.02)
    else:
        raise ValueError(f"{case}: missing terminal halt: {regs}")
    qmp_command(process, "stop")
    phase = qwords(process, symbols["switch_phase"], 1)[0]
    require(phase == {"SWITCH_BUDGET_EXCEEDED": 1, "SWITCH_INVALID_SLOT": 1,
                      "SWITCH_WRONG_ORDER": 3, "SWITCH_SENTINEL_CORRUPT": 3}[case],
            f"{case}: unexpected phase {phase}")
    active = qwords(process, symbols["privilege_return_stack_top"] - 160, 20)
    a = qwords(process, symbols["switch_slot_a"], 20)
    b = qwords(process, symbols["switch_slot_b"], 20)
    if case == "SWITCH_INVALID_SLOT":
        require(active == a and b[16] != 0x23, "Invalid slot overwrote return frame")
    elif case == "SWITCH_BUDGET_EXCEEDED":
        require(b == qwords(process, symbols["switch_seed_b"], 20)
                and active[16] == 0x23, "Budget guard touched B slot")
    elif case == "SWITCH_WRONG_ORDER":
        require(active[15] != b[15] and active[16] == 0x23, "Wrong-order return frame changed")
    else:
        require(memory(process, 0x4000000028f0, 1 + 3)[:1] == b"\x01",
                "Sentinel corruption was not presented to terminal audit")
    return {"phase": phase, "active_frame": active, "slot_a": a, "slot_b": b}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--profile", choices=("8.2.2", "11.1.2"), required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--control", choices=CONTROLS)
    args = p.parse_args()
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=False)
    for case in (args.control,) if args.control else CONTROLS:
        root = args.output / case
        root.mkdir()
        env = os.environ | {"KOZO_RUNTIME_OUTPUT": str(root), "KOZO_TIMER_CONTROL": case}
        with (root / "build.log").open("w") as log:
            subprocess.run(["bash", "scripts/build_boot_image.sh"], cwd=ROOT, env=env,
                           stdout=log, stderr=subprocess.STDOUT, check=True)
        image = root / "boot_image"
        trace = root / "interrupts.log"
        evidence = observe_guest(image, capture if case == "SWITCH"
                                 else lambda *a: rejected(case, *a), trace, use_gdb=False)
        v = evidence["qmp"]["qemu"]
        require(".".join(str(v[k]) for k in ("major", "minor", "micro")) == args.profile,
                "Unexpected QMP version")
        require(("KOZO_SWITCH_OBS_CLOSED" in evidence["serial"]) == (case == "SWITCH"),
                "Success marker mismatch")
        if case != "SWITCH":
            require("KOZO_TIMER_VIOLATION" in evidence["serial"], "Missing fail-closed marker")
        else:
            expected = CONTRACT["profiles"][args.profile]
            flags = evidence["flags"]
            for name, base in (("tick1_a_saved","saved_a"), ("tick2_b_saved","saved_b"),
                               ("comp_a_int81_saved","saved_a"), ("comp_b_int81_saved","saved_b")):
                require(int(flags[name], 16) == int(expected[base],16), f"Wrong {name} flag word")
            for name, base in (("comp_a_pushfq","pushfq_a"), ("comp_b_pushfq","pushfq_b")):
                require(int(flags[name],16) == int(CONTRACT[base],16), f"Wrong {name} PUSHFQ image")
        evidence["iso_sha256"] = hashlib.sha256((image / "kozo.iso").read_bytes()).hexdigest()
        (root / "capture.json").write_text(json.dumps(evidence, indent=2)+"\n")
        print(case, "PASS", evidence["qmp"], flush=True)


if __name__ == "__main__":
    main()
