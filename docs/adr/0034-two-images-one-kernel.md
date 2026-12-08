# ADR 0034: Two program images, one kernel hash

## Status

Proposed. This record defines Phase 2 exit evidence; it does not assert that
KOZO currently loads external applications or alter ADR 0033's accepted
selector-gated scope.

## Context

[ADR 0033](0033-stateful-rust-client-lifetime.md) verifies one fixed-linked
Rust client's state and cleanup. Its code page, entry, service return and
fault instruction are known when the kernel is linked. A second invocation of
that same page does not prove external image admission or general resource
reuse. The [phase map](../PHASEMAP.md#forward-application-phases) requires two
independent program images before either native GUI or Linux ABI work.

## Proposed decision

Supply bounded, read-only user image bytes as boot inputs, with no client
bytes linked into the qualifying kernel ELF. A Limine module is a candidate
transport, not yet a chosen application format or authority source. The same
kernel SHA-256 must boot two distinct payloads in either order and a
malformed payload without recompilation or relinking.

Ring 0 must admit ELF64 x86-64 images only after checking the header, bounded
`PT_LOAD` count and spans, canonical user addresses, nonoverlap, W^X, file
size versus memory size, and an entry inside a permitted executable segment.
An invalid later segment or entry must undo all earlier allocations and
mappings, zero reserved frames, leave no live grant, and permit a valid
subsequent launch. The admitted descriptor, not a compiled-in client RIP,
must govern returns, stack bounds, and the owner's memory and service rights.
Image transport and Rust/Odin lifetime orchestration require a separate
implementation decision before this proposal can become accepted.

One boot must run A with generation 1, revoke and scrub it, then reuse
resources for distinct B with generation 2. While B is active, presenting
A's retired owner and generation to the same live service gate must reject
before Odin dispatch or copy-out. B must still complete. A recognized fault
in A must not prevent B's launch.

## Exit evidence

| Case | Falsifiable result |
|---|---|
| A then B | One kernel hash; distinct admitted image hashes and entry points; A exits, frames clear, stale A grant rejects while B runs, B exits. |
| B then A | Reordering only the external images changes execution order without changing kernel bytes. |
| Malformed then valid | Reject W+X or an out-of-segment entry after partial admission; roll back every frame, mapping and grant; launch the valid image. |
| Post-Odin mapping mutation | Remove or downgrade the exchange PTE between copy-in and copy-out; a fresh client-root walk rejects before any response store. |
| Fault then relaunch | A faults at a registered user site; full teardown precedes B's successful launch in the same boot. |

Retain full guest and host readbacks: exact kernel and image digests, admitted
descriptor, page-table walks, allocation/rollback records, supervisor-gate
dispositions, physical zero readback, and terminal QEMU outcome. The
post-Odin mutation test must first land as a Phase 1 seam regression, not be
inferred from the ADR 0033 positive fixtures.

## Consequences and authority

This would establish only a bounded native two-image launch path. It would
not supply a VFS, process scheduler, Linux ABI, general ELF loader, graphical
surface, input protocol, or production-readiness claim. Acceptance would
require updates to [architecture](../ARCHITECTURE.md),
[invariants](../INVARIANTS.md), [contracts](../CONTRACTS.md),
[security](../SECURITY_MODEL.md), and [validation](../VALIDATION.md) with
the final image format, resource owner, admission limits and rollback rules.
