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

The opt-in `ADMISSION` build is a non-executing Gate 2 profile. It accepts
little-endian ELF64 x86-64 ET_EXEC with 1..4 program headers, all PT_LOAD,
within the first eight user pages at 0x400000000000. Load permissions must be
R, RX or RW, with no shared page between segments. Four physical frames
bound image size; a further three back runtime pages at PT[16,18,20].
The inactive root is walked, never loaded. Admission and rejection both
return the pool to empty before the next staged module; neither mints a
grant. These are not yet executable applications or general ELF support.

Gate 2 reports one ordered `ADMIT` (21 fields) or `ROLLBACK` (15 fields)
record per staged image, after that slot is reclaimed. Admission PTE words
are captured before clearing the inactive root; the host predicts them from
the independently located arena and allocation order. Rejections report the
stage, program-header index (zero outside PHDR), reason and actual reclamation
counts. A final 15-field `SUMMARY` follows the arena and staging checks,
including on handoff rejection, when there are no slot records. Wire records
are LF-terminated ASCII, not whitespace-normalized console prose.

### Qualification order

Qualify each layer before enabling the next. At the starting commit
(`38704ef5`), [the boot entry](../../boot/limine.conf) names only the
kernel. [The image builder](../../scripts/build_boot_image.sh) copies that
configuration into the ISO. The retained Limine request in
[paging.asm](../../kernel/arch/x86_64/paging.asm) is
`limine_executable_address_request`: its response describes the loaded
kernel, not modules. The kernel image's VA-to-PA offset is not a translation
rule for module buffers.

1. **Module handoff, no launch.** Before adding a request, pin the request
   and response layout for the tested bootloader, count and byte limits,
   and the point at which the guest takes ownership of bounded input bytes.
   Do not assume bootloader pointers remain mapped after switching CR3.
   The handoff selector stages exactly two slots of 1..32768 bytes before
   the pivot. After it, compare per-slot FNV-1a-64 and length with the
   external inputs; FNV is an ordering/content witness, not authentication.
   Require unchanged legacy user leaves, supervisor-only RW+NX staging,
   `module_user_leaf_count=0 grant_state=NONE` and zero readback of all
   8192 staging qwords. This does not require an empty legacy user subtree.
   In an opt-in image, compare ordered module sizes and guest-observed byte
   digests with independently hashed host inputs. Reverse A and B without
   changing the kernel hash; reject missing or out-of-bounds input without
   installing executable user mappings or minting a grant.
2. **Guest ELF64 admission and rollback, no execution.** Derive segment
   descriptors from those bytes in Ring 0. Check file and memory ranges
   with overflow-safe arithmetic and reject overlaps at page granularity.
   Verify the admitted mappings, permissions and zero-filled segment tails.
   Distinguish rejection before allocation from rollback: exercise a
   failure after at least one resource is acquired, then verify zero
   residual grants, mappings, aperture entries and frame contents before
   admitting a valid image.
3. **Launch, revoke and reuse.** Run both module orders and fault-then-relaunch
   through the admitted descriptors. Observe a payload-specific result, not
   just a launch marker. Verify stale-A denial while B's grant is active,
   with unchanged B state and counters, followed by B's successful completion.
   Keep the post-Odin permission downgrade as a separate copy-out regression.

Record the kernel and module hashes separately from ISO hashes: changing
module order can change the ISO without changing the kernel. Across the
final matrix require one qualifying kernel hash. Until separately authorized
promotion, an unset build must preserve the v1.4.2 default ELF and legacy
user-page pins and its 54-marker boot. No layer is qualified by this plan.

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
