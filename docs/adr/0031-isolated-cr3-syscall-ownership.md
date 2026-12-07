# ADR 0031: Isolated-root syscall return ownership

## Status

Accepted and fixture-qualified on main at `9caf6e7335a3391eaf37f19ccb3d13decc4ec0b6`.
See [step 117, `verification.tests_run[184]`](../../tasks/todo.json) for the receipt.
This fixture is not part of v1.4.0 or normal boot.

## Decision

One coordinator arms the syscall MSRs for two serialized fixed round trips.
The first completion retains A's entry snapshot and 17-word capture. Only
then does it arm a one-shot and wait for IRR while supervisor IF is clear.
A fixed 0xe97 iretq frame opens the switch window at A's spin. The timer
latches the frame, clears DF, disarms, issues EOI, verifies ISR clear and
loads B's root. B completes under that root. Ring 0 restores A directly,
audits A's retained stack, and tears down the MSRs once.

The common RSP is not an identity. Return authority comes from the active
phase, exact live and candidate CR3, and the active context's fixed return
RIP, stack and flags. Bad payloads or an actual wrong live root reject
before B's SYSRET. A premature teardown causes a real B-side #UD. The
coordinator checks B's fault frame and zero LSTAR count before separately
checking its zero stack, restoring A, rechecking A's capture and reading
back the disabled MSRs. ADR 0022's A-root cleanup predicate is unchanged.

## Evidence and limits

Observation revision `7a1abe7105b70957c89bd532542bcf53e67f10ff`,
[CI 47719029396](https://github.com/irgordon/kozo/actions/runs/47719029396),
fixture ISO SHA-256 `e31dc6501bb7fe446bd3c0f68d8b60a25f3670f9032164bd138db2f3660b222c`.
Root A/B (0x0ff2b000/0x0ff23000), stack PA A/B (0x0ff2a000/0x0ff27000)
and image end 0xffffffff8022a000 were measurements, not fixed addresses.
Resolve the linked user sites and LSTAR in every build. For each context
the four profile words are LSTAR PUSHFQ, R11, CPL3 PUSHFQ and completion
frame flags; the fifth of the nine words is the hardware switch frame.
Only that word differed (0xe97/0x10e97 on 8.2.2/11.1.2). The 0x2 LSTAR
PUSHFQ is empirical. Lazy TCG condition codes are an unpinned hypothesis,
not contract authority. PUSHFQ is not a witness of live RF.

This tests fixed saved-state ownership and separate stack backing, not
preemption inside a syscall, arbitrary task isolation, SMP or scheduling.
