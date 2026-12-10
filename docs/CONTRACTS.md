# KOZO Contracts

`contracts/bounded_isolated_syscall_service_contract.v0.json` owns ADR 0032's
fixture-only fixed service slots, ownership controls and profile-paired
flags. It does not supersede wire v3 or ADR 0029's non-present data leaf.

`contracts/bounded_isolated_syscall_contract.v0.json` governs ADR 0031's
fixture-only return ownership, full-word root checks and profile-specific
flag receipts. It changes neither normal boot nor the standalone fixtures.

`contracts/bounded_syscall_contract.v0.json` owns ADR 0030's opt-in
fixed SYSCALL round trip, pre-return rejection predicates, and measured
QEMU profile words. It grants no production syscall entry or fault recovery.

`contracts/bounded_isolated_cr3_switch_contract.v0.json` governs ADR 0029's
fixture-only two-root CR3 switch, distinct physical stacks at the same user
virtual address, and full-word CR3 readbacks. Normal boot is unchanged.

`contracts/bounded_context_switch_contract.v0.json` governs ADR 0028's
fixture-only, two-context shared-CR3 timer switch and exact host-profile
saved-frame observations. It does not alter the production timer, fixed user
mapping, or wire-v3 service budgets.

`contracts/bounded_timer_delivery_contract.v0.json` records the ADR 0026
fixture vector, frame geometry, register order, canaries, admission budget,
and exact host-profile flag pairings. It does not supersede wire format 3.
Its v1 successor governs the separately gated production completion after
both wire-3 sessions. Neither the wire budget nor its flags are inherited
by that completion.

Version: 1
Status: Authoritative
Scope: Contract purpose, contract source paths, and contract authority

---

# 1. Purpose

`contracts/bounded_page_fault_contract.v0.json` owns the ADR 0024 fixture
predicate, QMP profiles, one-shot stages and control dispositions. Its
site cannot coexist with the enabled ADR 0022 site. Neither site is enabled
in a production build.

`contracts/bounded_user_exception_recovery_contract.v0.json` owns the bounded
fixture #UD predicate, exact enumerated saved flags and QMP profile,
linker/compiled-stack derivation, 64-byte
record, monotonic stages, rejection taxonomy and classified controls. ADR 0022
and INVARIANTS section 21 govern safe direct rejection clearing versus unsafe
emergency halt. No exception result becomes reusable execution authority.

The post-v1.1.0 fixed Rust user implementation is additionally governed by
`contracts/fixed_rust_user_execution_contract.v0.json` and its strict schema.
ADR 0021 changes user-program ownership only. Historical assembly transport
contracts and their fixture-based negative tests remain intact; current
evidence composes those kernel boundaries with compiled Rust placement,
complete wire validation, bounded stack use and exact return adapters.

This document defines what KOZO means by a contract and which files own system boundary truth.

Contracts make implicit boundaries explicit. A boundary is not governed until it is backed by a checked-in contract and validation.

---

# 2. Authority

This document owns contract purpose and contract authority.

It is subordinate to `docs/GOVERNANCE.md`, `docs/INVARIANTS.md`, and `docs/ARCHITECTURE.md`.

It does not own coding style, compatibility claims, security policy, generated artifact edit policy, or validator implementation details.

---

# 3. Non-Goals

This document does not define new ABI constants.

This document does not define new syscall behavior.

This document does not make generated reports authoritative.

This document does not claim Linux compatibility, userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, file descriptor behavior, or production readiness.

---

# 4. What a Contract Is

A contract is a checked-in source of truth for a system boundary.

A contract must define the surface it owns clearly enough for validators, tests, and generated artifacts to compare implementation state against it.

Contracts may be human-readable, machine-readable, or both.

---

# 5. Rules

System boundary behavior must be contract-backed before it is treated as governed.

Generated bindings are outputs, not source truth.

Generated reports are summaries, not source truth.

Validators enforce contracts but do not create contract truth.

Contract changes require focused validation and generated artifact refresh where applicable.

---

# 6. Contract Source Paths

Current contract paths include:

| Contract | Path | Authority |
| --- | --- | --- |
| Canonical ABI header | `contracts/kozo_abi.h` | ABI constants, types, and layout source |
| ABI manifest | `contracts/kozo_abi_manifest.json` | Machine-readable ABI summary checked against ABI truth |
| Syscall boundary contract | `contracts/syscall_boundary_contract.v0.json` | Currently proven syscall call-boundary shape |
| Syscall table contract | `contracts/syscall_table_contract.v0.json` | Currently proven dispatcher table behavior |
| Syscall class contract | `contracts/syscall_class_contract.v0.json` | Semantic syscall class rules |
| Syscall catalog | `contracts/syscall_catalog.v0.json` | Governed syscall summary checked against source contracts |
| Runtime evidence taxonomy | `contracts/runtime_evidence_taxonomy.v0.json` | Governed QEMU smoke marker, outcome, and blocker vocabulary |
| Runtime halt contract | `contracts/runtime_halt_contract.v0.json` | Post-smoke terminal behavior after `KOZO_BOOT_SMOKE_OK` |
| Runtime progression contract | `contracts/runtime_progression_contract.v0.json` | Future halt-to-runtime transition governance |
| Runtime progression entry contract | `contracts/runtime_progression_entry_contract.v0.json` | Internal assembly-to-Odin boundary, bounded initialization, and exact return governance |
| Runtime progression stages contract | `contracts/runtime_progression_stages.v0.json` | Canonical future runtime progression stage model |
| Controlled runtime loop contract | `contracts/controlled_runtime_loop_contract.v0.json` | Bounded Odin loop state, marker, status, evidence, transition, and halt-continuation boundary |
| First governed runtime capability | `contracts/first_governed_runtime_capability.v0.json` | Versioned internal runtime status request, fixed response, dispatch, marker, claim, and halt-continuation boundary |
| Runtime state transition capability | `contracts/runtime_state_transition_capability.v0.json` | Capability ID 2, fixed request/response and state geometry, READY/0 to ACTIVE/1 transition, volatile readback, rollback, marker, claim, and halt boundary |
| Fixed user-mapping foundation | `contracts/fixed_user_mapping_foundation.v0.json` | Fixed four-level page-table geometry, kernel/user permission split, U/S propagation, W^X, CR3 activation, software walk, survival evidence, and non-goals |
| Bounded privilege-transition probe | `contracts/bounded_privilege_transition_probe_contract.v0.json` | Fixed CPL0-to-CPL3 `iretq`, DPL3 interrupt-gate return, descriptor and stack geometry, saved-frame validation, markers, statuses, and claim boundary |
| Fixed user request boundary | `contracts/fixed_user_request_boundary_contract.v0.json` | Exact Ring3 request and Ring0 response geometry, fixed copy-in/service/copy-out sequence, post-copy validation and clearing, marker order, failure status, and claim boundary |
| Stack initialization evidence contract | `contracts/stack_initialization_evidence_contract.v0.json` | Controlled stack proof boundary and marker evidence |
| Memory initialization evidence contract | `contracts/memory_initialization_evidence_contract.v0.json` | Future memory proof boundary and marker reservation |

---

# 7. ABI Header Authority

`contracts/kozo_abi.h` is the authoritative ABI contract.

Generated Rust and Odin bindings are outputs derived from ABI truth. They are not edited directly and do not override the header or governed manifest.

If bindings drift from the ABI contract, fix the contract or generator path and regenerate through the governed workflow.

---

# 8. ABI Manifest Role

`contracts/kozo_abi_manifest.json` is the machine-readable ABI manifest.

It records currently governed ABI constants, generated binding paths, heartbeat payload layout, and heartbeat request/response sentinels.

The manifest reduces duplicated validator constants, but it does not replace the canonical ABI header.

---

# 9. Syscall Contract Roles

`contracts/syscall_boundary_contract.v0.json` describes the currently proven syscall boundary shape.

`contracts/syscall_table_contract.v0.json` describes currently proven dispatcher entries and unknown-syscall behavior.

`contracts/syscall_class_contract.v0.json` describes syscall class semantics such as no-payload status syscalls and payload-mutating status syscalls.

Each syscall behavior must match its declared contract and class.

---

# 10. Catalog Role

`contracts/syscall_catalog.v0.json` summarizes governed syscall entries.

The catalog is a review and coordination surface. It does not own ABI values, table semantics, class semantics, runtime behavior, or compatibility claims.

Catalog entries must be validated against the authoritative contracts and source proofs.

---

# 11. Runtime Evidence Taxonomy Contract Role

`contracts/runtime_evidence_taxonomy.v0.json` owns the governed vocabulary for QEMU serial smoke markers, marker order, smoke outcomes, blocker categories, pass condition, blocked condition, and taxonomy-level non-goals.

It centralizes marker and blocker names so scripts, validators, tests, documentation, and generated evidence metadata do not define independent taxonomies.

Generated smoke metadata remains evidence. It does not define taxonomy authority.

This contract does not define runtime behavior, ABI values, syscall behavior, linker behavior, marker emission behavior, compatibility claims, or production readiness.

---

# 12. Runtime Halt Contract Role

`contracts/runtime_halt_contract.v0.json` describes the governed terminal behavior after the assembly boot smoke marker path emits `KOZO_BOOT_SMOKE_OK`.

It requires the post-marker path in `kernel/arch/x86_64/boot.asm` to enter a deterministic halt loop without falling through into unrelated bytes.

It does not define ABI values, syscall behavior, interrupt handling, scheduler behavior, userspace execution, hardware trap execution, or production readiness.

---

# 13. Runtime Progression Contract Role

`contracts/runtime_progression_contract.v0.json` describes governance for the bounded transition from evidence-complete assembly boot code into a separately validated runtime progression path and back to the terminal halt path.

It requires stack initialization evidence, memory initialization evidence, and progression path evidence before the halt loop can be removed, replaced, bypassed, or jumped around. It owns halt-preservation governance, not the canonical stage order.

It owns transition governance, not implementation evidence. It does not define ABI values, define syscall behavior, enable interrupt handling, initialize a scheduler, start userspace execution, or claim compatibility or production readiness.

---

# 14. Runtime Progression Entry Contract Role

`contracts/runtime_progression_entry_contract.v0.json` defines the implemented internal assembly-to-Odin progression boundary.

It defines the System V AMD64 C call convention, fixed bootstrap context, Odin-owned initialization marker path, exact return status, and final assembly continuation. It owns the `MEMORY_INITIALIZATION_EVIDENCE` to `RUNTIME_PROGRESSION_ENTRY` and `RUNTIME_PROGRESSION_ENTRY` to `RUNTIME_INITIALIZATION_EVIDENCE` proof boundaries but does not define canonical stage order.

The contract and source structure do not prove executed Odin code by themselves. Final promotion requires passing QEMU serial evidence for `KOZO_RUNTIME_PROGRESS_ENTRY`, Odin-dependent `KOZO_RUNTIME_INIT_OK`, and `KOZO_RUNTIME_RETURN_OK`. The contract does not replace the runtime halt contract, expose a userspace ABI, enable userspace execution, or claim complete Odin runtime readiness, compatibility, or production readiness.

---

# 15. Runtime Progression Stages Contract Role

`contracts/runtime_progression_stages.v0.json` owns the canonical stage model for future runtime progression.

It defines stage order, stage prerequisites, required evidence, required contracts, required validators, allowed next stages, transition ownership, and forbidden shortcuts from `BOOT_SMOKE` through `USERSPACE_PLANNING`. Evidence contracts own only their destination-stage proof boundaries.

Planning documents may describe the stage model, but they do not define it. If planning text conflicts with this contract, this contract wins and the planning document must be corrected.

This contract does not implement runtime progression, replace the halt loop, initialize memory, execute Odin runtime code, enable interrupts, enable userspace execution, or claim compatibility or production readiness.

---

# 16. Stack Initialization Evidence Contract Role

`contracts/stack_initialization_evidence_contract.v0.json` defines what KOZO must prove before claiming controlled boot stack initialization evidence.

It defines `KOZO_STACK_INIT_OK` as the stack evidence marker, records the controlled static boot stack source fields, defines prerequisites, evidence requirements, proof boundaries, assumptions enabled by stack evidence, assumptions that remain invalid, and non-goals.

The marker is emitted by current runtime code after `rsp` is loaded from `boot_stack_top` and a minimal stack-use probe runs. It must still be captured from runtime code through a governed evidence path before generated evidence can claim a passing sequence.

This contract does not allocate memory dynamically, execute Odin runtime code, replace the halt loop, enable interrupts, add userspace execution, prove general stack readiness, or claim compatibility or production readiness.

---

# 17. Memory Initialization Evidence Contract Role

`contracts/memory_initialization_evidence_contract.v0.json` defines what KOZO must prove before claiming controlled memory initialization evidence.

It defines `KOZO_MEMORY_INIT_OK` and the exact implemented proof boundary: a 4096-byte, 4096-byte-aligned static `.bss` region owned by the x86_64 boot memory evidence path; full-region zero fill; a bounded 64-bit sentinel write/read/compare/restore probe; and marker emission only after initialization and probe success and before the halt loop.

The contract owns the destination-stage proof boundary. `contracts/runtime_progression_stages.v0.json` remains the sole authority for stage order and transitions. The schema and validators make the implemented source boundary and captured marker evidence mechanically checkable.

The marker is emitted by current assembly only after the governed zero fill and probe succeed. This contract does not prove physical memory discovery, paging, virtual memory management, allocator behavior, heap allocation, Odin runtime execution, halt replacement, interrupts, scheduler behavior, userspace execution, compatibility, or production readiness.

---

# 18. Generated Reports

Generated reports are summaries.

Examples:

* `docs/generated/syscall_surface.md`
* `docs/generated/abi_surface.md`
* `docs/generated/governance_index.md`

Generated reports do not own contract truth. If a generated report conflicts with a contract, the contract wins and the report must be regenerated.

---

# 18. Validators as Proof Mechanisms

Validators prove that checked-in source, contracts, generated artifacts, and task state agree.

Validators do not create contract truth. They enforce it.

When a validator finds missing source, missing evidence, stale generated reports, or contract drift, it must fail closed.

---

# 19. Contract Change Requirements

A contract change requires:

* a clear statement of the changed boundary
* focused tests for positive and negative paths
* validator updates when proof behavior changes
* generated artifact refresh when generated outputs depend on the contract
* changelog update
* ADR when architecture, ABI model, syscall boundary semantics, security assumptions, or document authority changes

---

# 19. Relationship to Other Governance Documents

`GOVERNANCE.md` owns document precedence.

`INVARIANTS.md` owns non-negotiable truths.

`ARCHITECTURE.md` owns system structure.

`VALIDATION.md` owns harness rules.

`GENERATED_ARTIFACTS.md` owns generated-file edit policy.

`ADR_POLICY.md` owns decision-record requirements.

---

# 20. Controlled Runtime Loop Contract Role

`contracts/controlled_runtime_loop_contract.v0.json` owns the `RUNTIME_INITIALIZATION_EVIDENCE` to `CONTROLLED_RUNTIME_LOOP` proof boundary. It fixes the loop at three iterations, defines the static volatile state layout and final values, governs loop markers and internal statuses, requires linked ELF symbols plus a retained binary backward edge, and preserves the runtime halt contract after exact success.

The contract does not authorize a scheduler, interrupts, allocation, userspace, process, VFS, file descriptor, compatibility, or production behavior.

---

# 21. First Governed Runtime Capability Role

`contracts/first_governed_runtime_capability.v0.json` owns the `CONTROLLED_RUNTIME_LOOP` to `FIRST_GOVERNED_RUNTIME_CAPABILITY` proof boundary. It defines capability ID 1 (`RUNTIME_STATUS_QUERY`), request version 1 with a 16-byte/4-byte-aligned layout, response version 1 with a 64-byte/8-byte-aligned layout, exact status values, validation requirements, marker ownership, and terminal continuation.

The response reports the last accepted baseline, stage 5 with mask `0x3f`, plus the governed 4096-byte memory-region size and executed loop values 3, 3, and 6. It does not report the capability stage as already proven. The contract creates no public ABI, userspace access, privilege separation, hardware syscall entry, scheduler, process, allocation, compatibility, or production claim.

---

# 22. CPU Extended-State Initialization Contract Role

`contracts/cpu_extended_state_initialization_contract.v0.json` owns the
boot-CPU x87/SSE prerequisite immediately before Odin entry. It defines the
required CPUID bits, CR0/CR4 policy, x87 control word, MXCSR value, bounded SIMD
probe, marker order, failure statuses, halt continuation, and AVX prohibition.

The contract does not authorize AVX/XSAVE, XCR0 changes, per-task state
ownership, context switching, exception recovery, userspace, compatibility, or
production claims. Generated ELF and QEMU reports are evidence, not contract
authority.

---

# 23. Runtime State Transition Capability

`contracts/runtime_state_transition_capability.v0.json` owns capability ID 2
and its one bounded boot-owned state mutation. It defines the versioned
32-byte request, versioned 48-byte response, 16-byte state cell, exact
READY/0-to-ACTIVE/1 transition, status values, volatile readback, rollback,
marker ownership, and terminal halt convergence.

The contract does not create a general capability registry, arbitrary memory
write, userspace ABI, authentication or authorization boundary, concurrent or
atomic state machine, persistent state, compatibility claim, or production
claim. `docs/RUNTIME_CAPABILITIES.md` describes the capability surface without
overriding contract authority.

---

# 24. Bounded Privilege-Transition Probe

`contracts/bounded_privilege_transition_probe_contract.v0.json` owns the exact
v0.8.4 architecture boundary: fixed selectors, GDT/TSS/IDT and stack geometry,
the fixed user target, sanitized `iretq` frame, DPL3 `int 0x81` return gate,
saved-frame and token validation, fixed CPL0 continuation, status values,
marker order, halt convergence, and non-goals.

The contract permits one fixed boot-time CPL3 probe only. It does not create a
public ABI, general IDT or GDT manager, process model, scheduler, arbitrary
user-code entry, `syscall`/`sysret` path, exception recovery, isolation claim,
compatibility claim, or production claim. Generated ELF and QEMU reports are
evidence and do not own this policy.

---

# 25. Fixed User Request Boundary

`contracts/fixed_user_request_boundary_contract.v0.json` owns the exact
v0.8.5 transaction inside the existing bounded privilege probe. It defines the
40-byte versioned request, 48-byte response, fixed shared addresses,
supervisor-only shadow geometry, complete-span validation, deterministic
service, exact copy sizes, readback, clearing, marker ownership, failure
statuses, halt convergence, and claim boundary.

The contract accepts no dynamic identifier, pointer, length, target, or
continuation. It creates no public syscall ABI, general copy framework,
persistent Ring3 runtime, process or scheduler behavior, isolation,
compatibility, or production claim. `docs/USER_REQUEST_BOUNDARY.md` is
descriptive and generated reports remain evidence only.

# 26. Bounded User Response Consumption

`contracts/bounded_user_response_consumption_contract.v0.json` is authoritative
for the v0.8.6 kernel-owned phase values, fixed response-consumer entry and
stack, response and 48-byte record geometry, second-frame policy, response
revalidation, exact record copy, cleanup, phase reset, markers, statuses, halt
convergence, and non-goals. It extends but does not override the accepted fixed
request contract.

# 27. Fixed User Runtime Status Service

`contracts/fixed_user_runtime_status_service_contract.v0.json` owns the
v0.8.7 request ID, 64-byte snapshot, 88-byte user response, seven feature
bits, post-loop service order, marker ownership, complete Ring 3 and Ring 0
validation, XOR digest, cleanup, failure statuses, claim boundary, and
non-goals.

The runtime progression contracts own stage order. The accepted request and
response-consumption contracts own their fixed transport. This contract owns
only the status service placed inside that transport; documentation and
generated reports do not redefine it.

ADR 0020 preserves this v0 contract as the immutable historical v1.1.0
protocol. `contracts/fixed_user_request_boundary_contract.v1.json` owns its
bounded argument successor: contract version 1, wire version 2, request ID 2,
40-byte request, 96-byte response, appended u64 at offset 88, and twelve-qword
digest. It inherits status meanings and fixed transport policy while replacing
only zero payload, wire version, response length, result validation, and
corresponding copy/cleanup lengths. The 48-byte consumption record and context
geometry are unchanged. Historical v0 validators remain enabled; current
runtime evidence additionally enforces the successor contract and real Odin
service. The published v1.1.0 assets remain immutable.

# 28. Fixed User Execution Context Governance

`contracts/fixed_user_execution_context_contract.v0.json` owns the internal
future context and result policy adopted by ADR 0018. It fixes one 128-byte,
16-byte-aligned supervisor context and one separate 32-byte, 8-byte-aligned
non-authoritative result. It defines field authority, fixed bindings, exact
lifecycle and cleanup edges, clear-state readback, named failure codes, result
lifetime, the transaction-derived budget of two, phase/count coupling, and
planned progression placement.

The context contract references the accepted mapping, privilege, request,
response-consumption, status-service, and progression contracts rather than
replacing their authority. It is an internal kernel contract, not a public
userspace ABI. Its schema and direct governance validator prove definition
consistency. The separately authorized runtime implementation is accepted on
`main`; immutable v1.0.1 predates it.

# 29. Bounded Repeated User Session

`contracts/bounded_repeated_user_session_contract.v0.json` composes exactly two
complete fixed-context lifecycles without changing the base context contract.
It owns the two contract-fixed identities, required session count, four total
returns, between-session reset order, optional 32-byte coordinator geometry,
duplicate marker occurrence rules, named failures, later-continuation gate,
and explicit non-goals.

The contract accepts no user input and creates no public ABI. Its direct
contract and evidence validators are focused and unregistered, preserving the
67-check aggregate while the runtime taxonomy retains one unique marker
catalog and a 52-entry occurrence sequence.

For [ADR 0025](adr/0025-bounded-dependent-service-chain.md), the wire-3
authorities are `fixed_user_request_boundary_contract.v2.json` (fields,
lifetimes and reviewed production page), `fixed_user_execution_context_contract.v1.json`
(three legal phase/count pairs), and `bounded_repeated_user_session_contract.v1.json`
(two sessions, six total entries). Their predecessors retain authority for
historical wire formats, not for the current transition budget.

## Selector-gated native image contract

[ADR 0034](adr/0034-two-images-one-kernel.md) admits little-endian ELF64
`ET_EXEC`, `EM_X86_64`, with one to four program headers, all `PT_LOAD`.
Within the first eight user pages at `0x400000000000`, segments may use at
most four physical frames in total. Each segment owns whole pages with R,
RX or RW permissions. File bytes must fit the memory span; the remaining
bytes are zero. Entry must lie inside an admitted RX segment.

The runtime window spans `0x400000010000..0x400000015fff`: PT[16], PT[18]
and PT[20] hold private data, exchange data and stack. PT[17], PT[19] and
PT[21] are unmapped. IRETQ starts at the admitted entry with RSP
`0x0000400000014ff0`, RFLAGS 2 and all non-stack general registers zero.
For SYSRETQ, RCX must be canonical and inside an exact admitted RX interval;
a fresh walk must resolve to its expected user RX frame. Instructions vary
in length: RCX need not be aligned. RSP must be eight-byte aligned in
`0x400000014000..0x400000014ff8`, inclusive.

Walk PT[18] before request copy-in and again after Odin, before the first
response store. Both walks must match the active owner, generation, root
and exchange frame; the second also requires write permission. The
`KOZO_P2G1_*`, `KOZO_P2G2_*` and `KOZO_P2G3_*` observation records cover
handoff, admission/rollback and live execution respectively. They are not
a public application ABI.

## Selector-gated surface and input

[ADR 0035](adr/0035-owned-native-surface.md) binds one 32 x 32 surface to an
owner, generation, root, image VA, backing frame and assigned display box.
A present requires a nonempty rectangle entirely inside both source and
destination and a fresh walk to the expected user RW+NX page. No clipping
or partial copy is permitted. A rejected request opens no surface aperture
and performs no device store. POLL_EVENT is bounded and nonblocking: EMPTY
means no complete eligible key event; delivery requires a normalized make
and matching break. These observation operations are not a public GUI ABI.

## Bounded Linux echo profile

[ADR 0036](adr/0036-static-linux-echo-profile.md) specifies the admitted
ELF hash, entry stack, sufficient auxv and limits for Linux numbers 158,
218, 16, 20, 3 and 231. Other numbers return -ENOSYS in this personality.
The three descriptor slots are per incarnation; read-only fd 1 is open,
not closed. Refuse its writev with -EBADF before reading any user iovec.
A successful writev appends validated bytes in order to a bounded supervisor
capture, not to a file. No Linux number is added to the native catalog.
