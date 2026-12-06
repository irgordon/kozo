# ADR 0030: Fixed fixture-only SYSCALL and SYSRET boundary

## Status

Accepted and fixture-qualified on main at `b324655dc4b1aad890f33ca6f594c7a10ef73d4c`.
See [step 116, `verification.tests_run[183]`](../../tasks/todo.json) for the receipt.
Normal boot and the production user page do not enable this path.

## Evidence and decision

Observation commit `413b79e974a82b257a3efcfd9846364e2f6eeee0`, CI
`47684384686`, fixture ISO SHA-256
`14429fb49d73d1dc7ed2dc63f31d1f20ff10b4cf7555eb139d9d2346ed5e8522`.
On that build, QEMU 8.2.2 and 11.1.2 both reported CR4 0x620, EFER
0xd00 -> 0xd01 -> 0xd00, LSTAR 0xffffffff8020924f and RCX 0x40000000054a.
Addresses are evidence only: the verifier resolves symbols in each ELF.
The four measured words (LSTAR PUSHFQ, R11, user PUSHFQ, int 0x81 frame)
were 0x2, 0xe97, 0xe97, 0xe97. This does not establish why the emulator
returned 0x2: lazy TCG flag materialization is an unpinned hypothesis,
not an architectural requirement. PUSHFQ does not establish live RF.

Save the user RSP before using the supervisor stack. Retain immutable entry
registers separately from candidate return fields. Validate canonicality,
exact return RIP, stack bounds, alignment, exact RSP, IOPL and R11 before
committing the return phase. Restore the thirteen ordinary GPRs from the
entry snapshot, then RCX, R11 and RSP immediately before SYSRET. The
completion gate latches the hardware frame, clears DF, compares the user
capture, verifies the stack margins and scrub, and restores the MSRs.

Four software rejection fixtures test noncanonical RCX, out-of-page RSP,
misaligned in-page RSP and privileged R11. None may execute SYSRET. A
fifth fixture leaves SCE disabled and takes a hardware #UD without entering
LSTAR. It checks the fixed user frame and transfers to ADR 0022's direct
rejection cleanup, never to its authorized recovery path. This is not a
general syscall ABI, an asynchronous stack-safety claim or a production
privilege-boundary qualification.
