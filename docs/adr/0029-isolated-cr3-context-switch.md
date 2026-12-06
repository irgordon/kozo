# ADR 0029: Isolated stack backing in the two-context fixture

## Status

Accepted and fixture-qualified on main at `b54d878c9a3fb4c3c6086b6f3480a36c3d60ab3b`.
See [step 115, `verification.tests_run[182]`](../../tasks/todo.json) for the receipt.
This fixture is not part of v1.4.0 or normal boot.

## Decision

ADR 0028 selected saved frames under one CR3. This fixture instead binds
each 160-byte frame to one specific physical root in a 168-byte slot.
Both contexts use RSP `0x400000002ff0`. B shares A's supervisor PML4
entry 511 and RX user code, but not its stack page or wire data mapping.
The fixture allocates five static, aligned pages below the reserved xAPIC
leaf. Neither root maps the ADR 0024 non-present probe.

The setup clears both active stack mappings. Each tick and completion
checks CR4 (PGE, PCIDE and SMAP clear), non-global user translations and
the live outgoing root. Only after validating the incoming frame and its
context-specific root does the supervisor load CR3, read it back and copy
the frame onto the shared supervisor return stack. No stack pivot occurs.
A's completion validates its capture and zero margins; B's view must still
be entirely zero before directed resume. B completes at the identical VA;
restoring A must reveal its original capture, not B's.

## Evidence and limits

`tests/run_isolated_cr3_switch.py` walks both four-level trees using QMP
physical memory reads, then checks the entire physical stack pages.
The negative controls present the wrong valid root, alias the stack PFNs,
set the global stack bit, and perform a real B-side user read from absent
VA `0x400000001000`. The last control halts on a fixture-only diagnostic
after latching CR2 and checking the six-qword fault frame and active B
root. It is not a new production recovery path.

The contract is `contracts/bounded_isolated_cr3_switch_contract.v0.json`.
This proves the specified user mapping differences on the two registered
profiles, not general task isolation, hostile-code containment, dynamic
allocation, a scheduler, or isolation of the shared supervisor mappings.
