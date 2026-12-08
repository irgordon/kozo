# ADR 0034: Two program images, one kernel hash

## Status

Accepted (2026-12-08). Phase 2 qualifies the selector-gated admission,
isolation and sequential reuse of two external native ELF64 images within
the profile below. Either order runs under one kernel hash. The published
v1.4.2 default boot and ADR 0033's scope are unchanged.

## Context

[ADR 0033](0033-stateful-rust-client-lifetime.md) verifies one fixed-linked
Rust client's state and cleanup. Its code page, entry, service return and
fault instruction are known when the kernel is linked. A second invocation of
that same page does not prove external image admission or general resource
reuse. The [phase map](../PHASEMAP.md#forward-application-phases) requires two
independent program images before either native GUI or Linux ABI work.

## Decision

Supply bounded, read-only user image bytes as boot inputs, with no client
fixture bytes linked into the qualifying kernel ELF. Limine modules deliver
the images; the bootloader does not grant execution authority. The same
kernel SHA-256 must boot two distinct payloads in either order and a
malformed payload without recompilation or relinking.

Ring 0 must admit ELF64 x86-64 images only after checking the header, bounded
`PT_LOAD` count and spans, canonical user addresses, nonoverlap, W^X, file
size versus memory size, and an entry inside a permitted executable segment.
An invalid later segment or entry must undo all earlier allocations and
mappings, zero reserved frames, leave no live grant, and permit a valid
subsequent launch. The admitted descriptor, not a compiled-in client RIP,
must govern returns, stack bounds, and the owner's memory and service rights.
The Ring 0 loader owns admission and frame lifetime. Only an admitted,
active incarnation may reach the Odin service through its exchange page.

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
grant. Gate 2 does not execute an image; Gate 3 tests execution separately.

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
user-page pins and its 54-marker boot. The receipts below qualify each gate separately.

| Case | Falsifiable result |
|---|---|
| A then B | One kernel hash; distinct admitted image hashes and entry points; A exits, frames clear, stale A grant rejects while B runs, B exits. |
| B then A | Reordering only the external images changes execution order without changing kernel bytes. |
| Malformed then valid | Reject W+X or an out-of-segment entry after partial admission; roll back every frame, mapping and grant; launch the valid image. |
| Post-Odin mapping mutation | Remove or downgrade the exchange PTE between copy-in and copy-out; a fresh client-root walk rejects before any response store. |
| Fault then relaunch | A terminates on a descriptor-scoped CPL3 guard-read fault; full teardown precedes B's successful launch in the same boot. |

### Gate 3 authority

The target is two distinct external **native** images in the bounded Gate 2
profile. Admit before minting a generation. A failed admission creates no
owner and consumes no generation. Launch by IRETQ to the admitted entry
with RSP=0x400000014ff0. First verify a dedicated supervisor-only transition
mapping and prove the aperture VA absent in the application root while the
supervisor root has PT[510] populated.

Retain each exact half-open RX segment interval and its expected page frames.
Do not replace disjoint intervals with a single min/max range. For service
return require canonical RCX inside one interval and a fresh walk to its
expected user RX PFN. RCX has no eight-byte alignment requirement. RSP must
be eight-byte aligned in [0x400000014000, 0x400000014ff8] so a complete
return-address read fits. At PT[18], walk the full exchange span before
copy-in and again after Odin, before the first response store. Bind both
walks to the same active (owner, generation, root, exchange frame); check
effective P/U/NX and write permission for copy-out.

A guard fault authorizes **termination only**, never resumption or instruction
recovery. Validate the active identity and incoming root, the actual CPL3
hardware frame (CS=0x23, SS=0x1b, EC=0x04), and canonical RIP in an admitted
RX interval with a fresh matching RX PFN walk. CR2 must fall in a designated
non-present guard, PT[19] or PT[21] (0x400000013000 or 0x400000015000 plus
an offset below 4096). Any other fault is outside this continuation.
The guest does not register a payload fault RIP. The host independently
checks the exact load site and target from the A_fault artifact. Restore
the governed root, revoke the grant and reclaim the incarnation without
returning to the faulting instruction.

### Gate 3 evidence

Use one kernel hash for A/B, B/A, A_fault/B and bad-ELF/B. A and B must
differ in module bytes, entry, segment layout, return site, service behavior
and exit result. Successful admissions allocate frames in program-header
and then virtual-page order. Reuse physical frames, not permission labels:
pool[0] can be RX for A and RO for B. Verify the actual live mapping against
that prediction; an allocation mask alone is not a PFN observation.

Emit only contiguous, LF-terminated `KOZO_P2G3_*` records between the
post-timer scrub and the first capability dispatch. Use Gate 2 encodings.
In wire order, the record fields are:

| Record | Fields |
|---|---|
| ROLLBACK | Gate 2 rollback fields followed by gen_minted=0; grant_state is NONE before any launch or REVOKED after an earlier termination. |
| LAUNCH | slot gen owner digest phdrs rx_intervals image_frames runtime_frames alloc_mask root_pa entry init_rsp exch_pa transition_ok app_aperture_absent grant_state |
| STALE_DENY | active_slot active_gen probe_owner probe_gen decision odin_before odin_after copyout_before copyout_after resp_fnv_before resp_fnv_after active_grant_state |
| SVC | slot gen call_idx op req_val resp_val pre_walk_ok post_walk_ok ret_rip ret_rsp odin_calls copyout_stores |
| TERM | slot gen kind result term_rip term_rsp pf_ec pf_cr2 cr3_restored grant_state |
| RECLAIM | slot gen reclaimed_frames rx_intervals_after alloc_mask_after user_leaves_or scrub_qwords scrub_or aperture_pte grant_state |
| SUMMARY | handoff modules launched rolled_back exited faulted gens_minted stale_denials odin_calls copyout_stores legacy_user_ok alloc_mask user_leaves_or arena_qwords arena_or staging_qwords staging_or aperture_pte limine_ptrs_zero final_grant_state |

For each launch require LAUNCH, genuine SVC record(s), TERM, then RECLAIM,
before the next LAUNCH. Only generation 2 inserts STALE_DENY immediately
before its first genuine SVC. Probe through the live pre-write gate with
generation 1's retired identity. Both cumulative counters and the physical
response slice must stay unchanged; generation 2 must remain ACTIVE and
then complete its own service. On bad-ELF/B, ROLLBACK precedes B's generation
1 LAUNCH, with no STALE_DENY. SUMMARY follows all slots. Compare all 3584
arena qwords independently by QMP and verify all 8192 staging qwords clear.
The `EXECUTION` observation selector uses an isolated supervisor transition
subtree, with a single RX trampoline page at kernel PT[7]. The GDT, IDT and
TSS are supervisor RO+NX in the application root; transition scratch and
stacks are supervisor RW+NX. PT[510] and the xAPIC leaf remain absent.
The launch and return paths keep IF clear (this masks ordinary IRQs, not
NMIs or synchronous faults), require PCIDE and PGE clear, and sanitize
SYSRET flags to the saved arithmetic bits plus architectural bit 1.
Only a recognized guard read can terminate an incarnation via the fault
continuation. Unexpected GP/DF during the window takes a fail-closed path.
The observation checks restoration of RSP0, syscall MSRs, the temporary IDT
gates and Ring 0 selectors. These gates do not establish general interrupt
handling, preemptible applications, or containment of arbitrary native code.

Retain full guest and host readbacks: exact kernel and image digests, admitted
descriptor, page-table walks, allocation/rollback records, supervisor-gate
dispositions, physical zero readback, and terminal QEMU outcome. The
post-Odin mutation test remains a separate Phase 1 regression, not a Gate 3 ISO.

## Qualification receipts

Each gate used one kernel across its own ISO matrix. Hosted QEMU 8.2.2
ran the images; local QEMU 11.1.2 replayed the hosted images.

| Gate and commit | Observation kernel SHA-256 | Hosted CI / lint / portability |
| --- | --- | --- |
| Handoff, `2551d58` | `be5e6517649c79c6bb90536a89ed648a864929338d978577d35f91a3ef8fa926` | [CI](https://github.com/irgordon/kozo/actions/runs/48153234412) / [lint](https://github.com/irgordon/kozo/actions/runs/48153247182) / [portability](https://github.com/irgordon/kozo/actions/runs/48153260790) |
| Admission, `ef58f36` | `9c2e042fa063c7571fbc7a44fb55c68576a7f6827d9424cbd66cc72eb499d804` | [CI](https://github.com/irgordon/kozo/actions/runs/48161327997) / [lint](https://github.com/irgordon/kozo/actions/runs/48161345817) / [portability](https://github.com/irgordon/kozo/actions/runs/48161360571) |
| Execution, `5945d0a` | `8541525a50dfadd6d6a5da5fb66b3e736a37b535d7932ddd4c736aa7c4ef190d` | [CI](https://github.com/irgordon/kozo/actions/runs/48174717661) / [lint](https://github.com/irgordon/kozo/actions/runs/48174740951) / [portability](https://github.com/irgordon/kozo/actions/runs/48174765764) |

1. Handoff preserved A/B and B/A order. Missing input, wrong count, an
   empty second module and an oversized second module staged no bytes.
   A null module descriptor was not exercised by a live Limine boot.
2. Five admission ISOs covered success, rejection and rollback without
   executing an image. QMP read back all 3,584 arena qwords as zero at
   `0x0ff2a000`, including after a bad entry and a mid-load frame shortage.
3. Five execution ISOs covered A/B, B/A, fault then B, rollback then B
   and missing handoff. Pool frame 0 changed from RX to RO+NX across reuse.
   Generation 1 was denied while generation 2 stayed active. The application
   root excluded PT[510] while the supervisor aperture was live. QMP read
   back all 3,584 arena qwords as zero at `0x0ff1f000`.

## Consequences and authority

This decision does not provide general VFS or storage loading, dynamic linking,
arbitrary ELF support, a process scheduler, a Linux ABI or a GUI. It does not
change the published default kernel (`3f4a0a04…`) or probe page (`f0c3405f…`).
[Architecture](../ARCHITECTURE.md) identifies the loader and resource owner;
[invariants](../INVARIANTS.md), [contracts](../CONTRACTS.md),
[security](../SECURITY_MODEL.md) and [validation](../VALIDATION.md) define
the admission limits, cleanup rules, trust boundary and required evidence.
