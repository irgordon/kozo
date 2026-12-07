# ADR 0032: Owned fixed service transactions across isolated user roots

## Status

Accepted and fixture-qualified on main at `f032c6bd9f0fe86cb3fadc70f01a924ffd440fde`.
See [step 119, `verification.tests_run[186]`](../../tasks/todo.json). Not part of v1.4.0 or normal boot.

## Decision

Only the owned-service fixture gives B a private writable, non-executable
data page at A's data VA. The 32-byte request, response and consumption
witness start at offsets 0, 128 and 256. All other bytes must be zero.
The user headers are numeric little-endian qwords, not ASCII strings.
Owner context, full CR3, expected physical frame and populated bit stay in
supervisor sidecars. A known-table walk verifies the active root, each
child's physical backing, permissions, and the full span before copy-in
and again after the Odin call before copy-out. The service sees a copied
operand and a supervisor result pointer, never a user pointer.

The two fixed callers submit 41 and 1729 before seeding registers. After
SYSRET each captures its registers and flags, then reads the response and
uses flag-neutral arithmetic to write its witness. For response words
(H,X,Y,Z), the witness is (H+Z+0x05010000, X+4Y+0x3201,
8X+Y+0x3202, 0) modulo 2^64. The two operand/result combinations are
distinguishable (the two-by-two determinant is -31). Check the response
header and reserved word independently: the witness is not authentication.

Reject a wrong request shadow before service dispatch; reject a wrong
response shadow after a successful service but before destination writes.
Operand 65536 reaches Odin, which returns status 1 and clears its result.
In all three cases B has only its request, no completion, and no consumption
witness; A's verified data and stack survive. The unchanged ADR 0029
unmapped-data control must still fault under B at 0x400000001000 (EC=4).

## Evidence and limits

Observation revision `9e5ed21f9325ee004940394396040040f03884ce`,
[CI 47771936939](https://github.com/irgordon/kozo/actions/runs/47771936939),
fixture ISO SHA-256 `750212940c44c0112f4aee742b58b5a16c52c4bf91207b976fd32dde74ce94fd`.
The linked end was 0xffffffff8022c000; A/B PML4, data and stack pairs
were 0x0ff2b000/0x0ff21000, 0x0ff29000/0x0ff27000 and
0x0ff2a000/0x0ff25000 respectively. These are observations, not required
load addresses. The two registered profiles differed only in saved RF at
the pending spin-boundary interrupt. The contract records both profiles.
This proves fixed transactions and shadow ownership in a fixture, not
a public syscall ABI, a stateful application, a scheduler, or a GUI.
