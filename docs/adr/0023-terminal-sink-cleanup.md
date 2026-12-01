# ADR-0023: Revoke fixed session state before terminal halt

## Status

Accepted

## Context

Vectors 10 through 14 previously shared one diagnostic sink. Only vectors
13 and 14 gain cleanup entries. Neither is a recovery entry: the error code
is part of the hardware frame, no saved continuation is consumed, and no
interrupted code resumes.

## Decision

The preflight assumes executable supervisor text and readable, kernel-owned
translation metadata established at paging activation. It does not assume
the faulting address, saved stack pointer, or any cleanup target is usable.
With interrupts disabled on the single executing CPU, check the active root,
fixed table links, effective permissions and physical backing before the
first cleanup store. Validate the supervisor return-stack mapping and exact
error-frame location before reading saved CS. Only a user-origin frame and
the matching live fixed session qualify. A reserved-bit page fault vetoes
cleanup even if the target leaves appear writable.

Host outcome 102 or 103 identifies the vector independently of disposition.
A halt after successful readback is CLEANED_VERIFIED; failed preflight is
UNSAFE_SKIPPED; failed readback is READBACK_FAILED and never retries. QMP
checks the terminal instruction address as well as memory: zero bytes alone
do not prove execution of cleanup. The supervisor frame and the separate
64-byte #UD evidence record are not cleanup targets.

The double-fault IST permits terminal execution, not a claim that the
interrupted kernel state is safe. Its sink performs no software stores;
outcome 104 is UNSAFE_SKIPPED. This decision supersedes only ADR 0022's
description of generic #GP/#PF post-state. The #UD predicate, recovery
stages, ordinary interrupt return, and normal marker sequence do not change.
