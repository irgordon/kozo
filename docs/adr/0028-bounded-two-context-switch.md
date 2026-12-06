# ADR 0028: Fixture-only two-context CPL3 timer switching

## Status

Accepted and fixture-qualified on main at `1fb8dc4d`; see [step 114, `verification.tests_run[181]`](../../tasks/todo.json). The published v1.4.0 runtime and normal
54-marker boot remain unchanged. Baseline: `32d76eca025a4dadedf22f2856b43c8ff3c693ef`.

## Context and observation

ADR 0027 returns one timer interrupt to the same CPL3 context. The
observation branch `4234ab0263c04aa28db7b720e0f710e7fb62b8f3`
(hosted CI `47586861441`) booted fixture ISO SHA-256
`1f932637d7488260782fd20cd18df41a70e4bcb09a53ce5c040f7eceda72d639`
on QEMU 8.2.2 and 11.1.2. Both delivered two hardware ticks and completed
two software returns without an execution breakpoint. The six RFLAGS
measurements are the profile and PUSHFQ values in
`contracts/bounded_context_switch_contract.v0.json`.

## Decision

An opt-in `KOZO_TIMER_CONTROL=SWITCH` fixture uses a shared CR3 and two
non-overlapping capture slices inside the existing RW/NX user stack page.
The page at `0x400000004000` remains non-present for ADR 0024. Both
contexts have distinct entry RIPs, stack pointers, 15 pairwise-distinct
GPRs each, and complementary arithmetic flags. On tick 1, save A's
160-byte frame to supervisor storage, disarm and acknowledge, observe a
fresh pending one-shot under supervisor IF=0, then copy the validated B
frame onto the known 160-byte return-stack slot and iretq. Tick 2 saves B,
disarms permanently, acknowledges, and restores A through the same slot.
Completion A uses a fixture-only 15-GPR int 0x81 prologue before directed
resume of B. Completion B verifies both captures and the three zero
regions, then halts.

Guest admission compares full flags except the empirically profile-variant
RF bit; the host verifier requires exact profile-specific full words.
PUSHFQ captures prove arithmetic flags and IF, not live RF. Four fixture
negatives cover the exhausted budget, invalid supervisor slot, wrong
completion phase, and sentinel corruption. None is a production fault
site or an extension of wire version 3.

## Limits and affected authority

This proves supervisor saved-frame selection and two bounded interrupt
deliveries, not isolation between untrusted address spaces, separate CR3
roots, forward user computation before pending delivery, or a scheduler.
The authoritative fixture predicates live in
`contracts/bounded_context_switch_contract.v0.json` and its schema.
ADR 0024's probe, ADR 0027's production timer, and the release artifacts
remain unchanged.
