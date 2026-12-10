# KOZO Invariants

Version: 1
Status: Authoritative
Scope: Non-negotiable technical truths that must remain valid across architecture, contracts, code, validation, and generated artifacts

---

# 1. Purpose

This document defines what must always remain true in KOZO.

Invariants are not preferences.

An invariant protects a system property that must not be broken by architecture changes, code changes, generated artifacts, validators, or documentation updates.

If an implementation cannot satisfy an invariant, the implementation must change or an explicit governance amendment must be made.

---

# 2. Authority

This document is subordinate to `docs/GOVERNANCE.md` and higher than architecture, contracts, coding style, validation details, generated artifact policy, compatibility policy, and diagrams.

If this document conflicts with `docs/GOVERNANCE.md`, governance wins.

If another document conflicts with this document, this document wins.

---

# 3. Non-Goals

This document does not explain every implementation detail.

This document does not define coding style.

This document does not define generated report format.

This document does not define every syscall.

This document does not define every validator.

This document does not define compatibility promises.

This document only defines what must remain true.

---

# 4. Runtime Authority Invariants

## 4.1 Kernel authority remains in the kernel

Kernel authority must remain inside the Odin kernel.

Userspace services may request kernel action only through explicit kernel interfaces.

Userspace services must not bypass kernel authority through shared mutable state, raw kernel pointers, or undocumented side channels.

---

## 4.2 Harness code is not runtime code

The Python harness is not part of the operating system runtime.

Harness code may validate, generate, summarize, and verify repository state.

Harness code must not be treated as kernel behavior.

Harness success does not prove production readiness.

---

## 4.3 Userspace services are not kernel authority

Rust userspace services may implement system services, runtime probes, or higher-level components.

Rust userspace code does not gain kernel authority by existing in the repository.

Kernel-facing Rust code must communicate through the KOZO ABI contract.

---

## 4.4 Kernel object pointers must not be exposed to userspace

Kernel object pointers must never be exposed as userspace authority.

Userspace must receive opaque identifiers, handles, or capability-like values.

Pointer forgery must not become an authority path.

## 4.5 Fixed user mappings do not weaken kernel authority

Any fixed user mapping must propagate U/S through every traversed level,
enforce W^X, and remain disjoint from supervisor kernel leaves and page-table
storage. Kernel mappings must remain supervisor-only. Activating a governed
root requires pre-activation policy validation and exact masked CR3 readback.
User-accessible mappings do not by themselves prove Ring 3 execution,
isolation, or general userspace.

---

## 4.5 Internal capabilities do not imply isolation

A same-address-space kernel capability may organize internal runtime behavior only within its explicit contract.

Its existence must not be described as a userspace boundary, privilege separation, authentication, sandboxing, process isolation, or hardware syscall enforcement.

---

# 5. Contract Invariants

## 5.1 System boundaries must be contract-backed

Every system boundary must be described by an explicit contract before it is treated as governed.

Examples:

* ABI boundary
* syscall boundary
* syscall table
* syscall class
* syscall catalog
* generated report surface

Undocumented behavior is not governed behavior.

---

## 5.2 The ABI contract owns ABI truth

ABI truth must come from checked-in ABI contracts and their governed manifests.

Generated bindings summarize ABI truth for language use.

Generated bindings must not become the source of ABI truth.

---

## 5.3 Generated bindings must not be edited directly

Generated ABI bindings must not be manually edited.

If a generated binding is wrong, fix the contract or generator.

Manual binding edits create ABI drift.

---

## 5.4 Generated reports are non-authoritative

Generated reports are review surfaces.

They do not own ABI truth, syscall truth, compatibility truth, architecture truth, or validation truth.

Examples:

* `docs/generated/syscall_surface.md`
* `docs/generated/abi_surface.md`
* `docs/generated/governance_index.md`

Generated reports must be validated against their sources.

---

## 5.5 Catalogs summarize, but do not own, behavior

Catalogs provide a compact view of governed surfaces.

A catalog must be checked against authoritative contracts.

A catalog must not override ABI contracts, syscall contracts, class contracts, source code, or validators.

---

# 6. Syscall Invariants

## 6.1 Syscall selectors must use ABI constants

Syscall selectors in source code must use generated ABI constants.

Hardcoded syscall numeric values are forbidden in live syscall paths.

Good:

```odin
case abi.K_SYSCALL_STATUS:
```

Bad:

```odin
case 2:
```

---

## 6.2 Syscall behavior must match declared class

A syscall entry must obey its declared semantic class.

A `no_payload_status` syscall must not use a payload.

A `payload_mutating_status` syscall must use a declared payload layout and mutate only allowed fields.

Class drift is a contract violation.

---

## 6.3 No-payload syscalls must not mutate payload

A no-payload syscall must not mutate payload state.

A no-payload syscall must not require a payload layout.

A no-payload syscall must not depend on heartbeat payload sentinels.

---

## 6.4 Payload-mutating syscalls must declare mutation

A payload-mutating syscall must declare:

* payload layout
* request expectations
* response expectations
* allowed mutation fields
* invalid request behavior
* success return behavior

Mutation outside the declared fields is forbidden.

---

## 6.5 Unknown syscalls must fail deterministically

Unknown or unsupported syscall IDs must produce deterministic failure behavior.

The default path must not accidentally execute a handled branch.

The default path must not mutate payload state unless explicitly governed by a contract.

---

# 7. Memory and Pointer Invariants

## 7.1 Userspace pointers are untrusted

Every userspace pointer is untrusted.

Kernel code must validate pointer expectations before use.

A null pointer may be valid only when the syscall contract explicitly allows it.

---

## 7.2 Pointer expectations must match syscall class

A no-payload syscall must receive the contract-defined no-payload argument.

A payload syscall must receive the contract-defined payload pointer.

Kernel code must not infer pointer meaning outside the contract.

---

## 7.3 Kernel memory ownership must be explicit

Kernel memory ownership must be visible.

Hidden ownership transfer is forbidden.

Hidden allocation in boundary paths is forbidden unless an authoritative document explicitly permits it.

---

# 8. Capability and Security Invariants

## 8.1 Capabilities are opaque to userspace

Capabilities must not expose kernel object identity or kernel memory layout.

Userspace must not be able to forge authority by constructing raw values.

---

## 8.2 Capability validation occurs at the boundary

A syscall boundary must validate authority before privileged operation.

Capability checks must not be deferred past the point where unsafe action has already occurred.

---

## 8.3 Harness file-scope enforcement protects repository integrity

The harness must enforce scoped changes where task state declares allowed files.

A task must not silently modify unrelated files.

Step-scope enforcement prevents accidental governance drift.

---

# 9. Validation Invariants

## 9.1 Verification must fail closed

Verification must fail when required evidence is missing.

Verification must not silently pass because a tool, source file, generated artifact, or proof input is unavailable.

---

## 9.2 Validators must be deterministic

Validators must produce deterministic results for the same repository state.

Validators must not depend on network access.

Validators must not depend on hidden environment state.

Validators must not depend on wall-clock time unless time is passed as explicit input.

---

## 9.3 Registered validators require focused tests

Every registered validator must have a focused test file.

A validator without focused tests must not be registered.

---

## 9.4 Registered validators require marker-level negative coverage

Every registered validator must declare negative coverage markers.

Each marker must map to a behavioral negative test.

A negative-looking test name is not enough.

The test must invoke the validator or approved harness path and assert failure behavior.

---

## 9.5 Validators must name failed contract fields

Validator diagnostics must identify the failed field, rule, or surface.

Generic failure diagnostics are not acceptable for governed proof.

Good:

```json
{
  "reason": "missing_syscall_constant",
  "contract_field": "constants.syscalls.K_SYSCALL_STATUS"
}
```

Bad:

```json
{
  "reason": "invalid"
}
```

---

# 10. Generated Artifact Invariants

## 10.1 Generated artifacts must be reproducible

Generated artifacts must be reproducible from checked-in source truth.

A generated artifact that cannot be reproduced must not be trusted.

---

## 10.2 Generated artifacts must declare or imply their source

Every generated artifact must have a known source of truth.

Examples:

* `artifacts/latest_verify.json` comes from `scripts/verify.sh` and the harness aggregator.
* `docs/generated/syscall_surface.md` comes from syscall contracts and catalog.
* `docs/generated/abi_surface.md` comes from the ABI manifest.

---

## 10.3 Generated report drift must fail validation

If a generated report differs from deterministic renderer output, verification must fail.

Manual edits to generated reports must not pass validation.

---

# 11. Documentation Invariants

## 11.1 Diagrams are descriptive

Diagrams explain structure.

Diagrams do not define authority.

A diagram must not override governance documents, invariants, architecture, contracts, validators, or generated artifacts.

---

## 11.2 Changelog records changes but does not govern

`CHANGELOG.md` records completed changes.

It does not define system authority.

If the changelog conflicts with governance, governance wins.

---

## 11.3 README is introductory

`README.md` introduces the project.

It must not override governance, invariants, architecture, contracts, or validators.

---

# 12. Compatibility Invariants

## 12.1 No broad compatibility claim without evidence

KOZO must not claim broad compatibility without scoped evidence.

Forbidden claims include:

* KOZO is Linux compatible
* KOZO supports Linux applications
* KOZO is POSIX complete
* KOZO supports userspace execution
* KOZO supports a process model
* KOZO supports VFS behavior
* KOZO supports file descriptor behavior

A compatibility claim must name the exact behavior tested.

---

## 12.2 Verification is not production readiness

Passing verification does not make KOZO production ready.

Production readiness requires separate governance, threat analysis, testing, operational policy, and support model.

---

## 12.3 Host portability requires hosted evidence

Local macOS development is one validation environment, not the reference
platform.

Supported build and validation behavior must be proven through governed hosted
validation on every operating system KOZO claims to support. Correctness must
not depend on developer CPU count, memory capacity, storage capacity, Homebrew
paths, macOS filesystem behavior, POSIX-only path assumptions where Windows is
claimed, or one incidental compiler-output convention.

A portability claim cannot move from designed to validated until the
corresponding required GitHub Actions runner passes the governed host contract.
A build result cannot be promoted to guest-runtime validation unless the
separate runtime contract actually executes and passes.

Firm build prerequisites are allowed only when they are explicit, documented,
validated, and governed. An incidental developer-machine assumption is not an
allowed prerequisite.

Future general-userspace releases must define a minimum usable guest profile.
Additional CPU, memory, and storage should increase capacity or performance
without unlocking basic correctness. No specific resource minimum is defined
by this invariant.

---

# 13. Coding and Review Invariants

## 13.1 Code must prefer explicit structure over cleverness

KOZO code must be inspectable.

Cleverness that hides authority, mutation, allocation, or failure behavior is not allowed.

---

## 13.2 Runtime behavior must not be hidden in generated reports

Generated reports may describe runtime behavior.

They must not define it.

Runtime behavior must be defined by contracts and implementation.

---

## 13.3 Tests must prove failure behavior

Tests must prove that invalid states fail.

A success-only test is not sufficient for governed behavior.

---

# 14. Amendment Rules

Changing an invariant is a governance-level event.

An invariant change requires:

* clear rationale
* review of affected governance documents
* review of affected contracts
* review of affected validators
* test updates
* changelog entry
* ADR when architecture, security, compatibility, or contract authority changes

Do not bypass an invariant by adding a lower-authority exception.

---

# 15. Relationship to Other Governance Documents

`GOVERNANCE.md` owns precedence and amendment process.

`ARCHITECTURE.md` explains system structure within these invariants.

`CONTRACTS.md` defines governed boundary sources within these invariants.

`CODING_STYLE.md` defines code construction within these invariants.

`VALIDATION.md` defines proof process within these invariants.

Generated reports, diagrams, changelog entries, and README text must not override these invariants.

---

# 16. Summary

KOZO must remain contract-backed, deterministic, capability-oriented, and validation-governed.

Kernel authority stays in the kernel.

Harness code stays out of runtime authority.

Generated reports stay non-authoritative.

Generated bindings stay generated.

Syscall behavior stays classed, contracted, and validated.

Validators stay covered by behavioral negative tests.

Compatibility claims stay scoped and evidence-backed.

Host portability stays tied to required hosted evidence, and build evidence
stays distinct from guest-runtime evidence.

Boot code must not enter Odin until every governed architecture prerequisite
for the allowed generated instruction class has succeeded. Control-register
updates preserve unrelated bits, hardware success markers follow readback or
behavioral validation, and any prerequisite failure converges on a governed
non-fallthrough terminal path.

Internal runtime capability mutation must remain contract-bounded. Capability
selection is direct, request and response geometry is validated before use,
state mutation is limited to the named boot-owned object, evidence follows
volatile readback and response validation, and failure cannot emit success or
bypass the terminal halt path.

---

# 17. Privilege-Transition Invariants

The bounded privilege probe may enter only the fixed linked CPL3 target with
fixed selectors, a fixed user stack, sanitized RFLAGS, and validated user
mapping permissions. Successful transaction returns may arrive only through
vector `0x81`, switch through the fixed TSS.RSP0 stack, and resume only the
fixed CPL0 continuation. ADR 0022 separately permits failure-only supervisor
return after one precisely authorized fixture CPL3 #UD. It never resumes the
faulting instruction or authorizes a successful transaction return. ADR 0024
permits one failure-only supervisor return for the mutually exclusive, verified
user read-fault fixture, after revocation and CR2-shadow clearance. Neither
exception may return to CPL3.

[ADR 0027](adr/0027-post-session-production-timer.md) promotes the separate
maskable external interrupt window first qualified by ADR 0026. Only after
both wire sessions finalize may production arm that window. A single hardware vector
0x20 may return only to the interrupted fixed CPL3 canary after verified
disarm and EOI. The dedicated timer completion site grants no transaction or
fault-recovery authority. Each of the six synchronous wire-v3 `int 0x81`
frames saves RFLAGS exactly `0x2`. The seventh `int 0x81` completes the
post-session timer window: `contracts/bounded_timer_delivery_contract.v1.json`
requires saved RFLAGS `0xa97` on QEMU 8.2.2 and `0x10a97` on 11.1.2. IF=0 excludes maskable interrupts, not NMIs or synchronous faults.

Ring 3 success requires direct privilege evidence from the hardware-saved
frame plus the fixed stack/token probe. Descriptor, stack, entry, frame, token,
or continuation failure must suppress every later success marker and converge
on the terminal halt path. This invariant does not promote the probe into
general userspace, a syscall interface, process isolation, or general
interrupt handling.

---

# 18. Fixed User Request Invariants

Historically, v0.8.5 constructed only the fixed version-1 request at
`0x0000400000001000`. Ring0 must validate the saved CPL3 frame and each complete
fixed span before shared-page access, copy exactly 40 request bytes into
supervisor storage, validate every field, execute only the named deterministic
service, and copied exactly 48 response bytes to `0x0000400000001080`.
The accepted v0.8.7 status protocol expanded that response to 88 bytes.

The wire-2 bounded argument protocol uses fixed request ID 2,
exactly 40 request bytes at the same address, and one u64 argument at offset
24 in the inclusive range 0 through 65535. Its response is exactly 96 bytes
at the same fixed address, retains reserved-zero offset 80, and appends one
u64 result at offset 88. Ring 0 validates complete spans, copies into a
supervisor shadow, validates all copied fields before service, and verifies
complete response copy-out by readback. All buffers require full clearing
and zero readback. Arbitrary pointers, lengths, addresses, dispatch identifiers,
and user-selected operations remain forbidden. This is an internal fixed
transaction protocol, not a public syscall ABI.

Success requires response readback, every-field validation, clearing of both
shared spans and all supervisor shadows, zero readback, and the fixed Ring0
continuation. No failure may emit later success evidence. Arbitrary pointers,
lengths, request identifiers, general copy helpers, a public syscall ABI,
persistent userspace, and process isolation remain unauthorized. Return to
the fixed Ring 3 response consumer is governed solely by section 19.

# 19. Bounded User Response Invariants

For historical wire format 2 the supervisor-owned phase follows exactly
`REQUEST_PENDING -> RESPONSE_READY -> CONSUMED -> REQUEST_PENDING`.
The response-consumer RIP and RSP are fixed and its resume RFLAGS are
sanitized. Ring 3 validates all response fields and writes only the fixed
48-byte record. Historical responses contained six qwords (v0.8.5) and eleven
qwords (v0.8.7). The successor contains twelve response qwords: all twelve
participate in copy-out readback, Ring 3 validation, the response digest, and
Ring 0 revalidation. The record remains six qwords, all copied and validated.
Every remaining transaction span is cleared before success. Each of the two
fixed sessions retains exactly two int 0x81 returns; no additional entry or
interrupt vector is authorized.

For wire format 3, [ADR 0025](adr/0025-bounded-dependent-service-chain.md)
authorizes exactly three interrupt entries per successful session. The only
live (phase, prior count) pairs are (0,0), (3,1), and (4,2), in that order.
Phase 1 is not a wire-3 dispatch value. CONSUMED (2) at count 3 is terminal.
Both fresh resumes and the initial entry clear all 15 non-stack GPRs.
Validate the complete first response and its consumption record against
supervisor-owned shadows before the dependent query; retain and revalidate
both transactions until final consumption. A fourth entry, arbitrary pointer,
variable length, persistent user loop, or success after a failed boundary is
forbidden. A checksum never establishes authority.

# 20. Runtime-Ordered User Status Invariants

The controlled loop must complete before `runtime_status_snapshot` is
collected. The fixed Ring 3 transaction and internal capability ID 1 must read
the same validated snapshot. Request validation precedes snapshot use,
response validation precedes copy-out, and Ring 0 revalidation follows Ring 3
consumption.

The historical 88-byte response has fixed identity and geometry, reports no planned stage
as proven, sets only seven documented feature bits, and keeps every reserved
field zero. All transaction buffers and the snapshot must be cleared before
later runtime success. Failure suppresses later markers and converges on halt.

Its versioned 96-byte successor preserves all status fields and seven feature
bits, keeps reserved fields zero, and appends a u64 result at offset 88. The
actual Odin service validates the copied argument before computing argument
plus one. It consumes only supervisor-owned copied data, never live user
memory. Response validation precedes copy-out, complete revalidation follows
Ring 3 consumption, and all new storage is cleared before later success.

# 21. Fixed User Execution Context Governance Invariants

Future implementation may create exactly one fixed, statically allocated,
supervisor RW-NX execution context. Ring 0 alone creates its nonzero opaque
identity, validates fixed bindings, changes lifecycle state, counts exactly
the wire protocol's budget (two returns in v2, three in v3), commits one
result, and clears authority. The
identity is neither a pointer nor a PID, and user mode cannot select or mutate
it.

The only successful lifecycle is `UNINITIALIZED -> READY -> ACTIVE ->
RETURNED -> CLEARED`. Ordinary failures from any live state must converge on
verified `CLEARED`; failure before `READY` must establish no authority.
Rejected exceptions with usable supervisor execution and fixed mappings
must directly clear authority, both fixed user pages, and reusable supervisor
session storage, then verify `CLEARED` and zero readback before terminal halt,
without using a saved user address or Odin continuation, committing a trusted
lifecycle result, or reporting recovery. A specifically demonstrated unsafe
supervisor condition permits emergency halt without unsafe memory operations;
it must not claim `CLEARED` or successful recovery. Under [ADR 0023](adr/0023-terminal-sink-cleanup.md),
only a verified live user #GP/#PF may revoke session state. Failed preflight
and failed readback have distinct terminal dispositions; #DF always skips
cleanup. Only the authorized [ADR 0024](adr/0024-bounded-ring3-pf-recovery.md)
fixture may hand failure to Odin after verified revocation. Production and
every rejected #PF remain terminal under ADR 0023. The emergency exception is not a default
rejection policy. The clear representation
retains only context format version `1`, structure size `128`, and lifecycle
`CLEARED`; identity, bindings, transition state, and reserved fields must read
back as zero before normal continuation.

The separate 32-byte lifecycle result is non-authoritative. It may preserve a
terminal outcome, named failure, observed count, and terminal lifecycle only
for bounded validation and continuation. It contains no identity, pointer,
selector, mapping, or reusable handle and must be reset before any future
initialization.

These are governance prerequisites, not implemented runtime claims. They do
not authorize markers, a new interrupt or syscall, repeated sessions,
processes, scheduling, dynamic memory, a public ABI, or hostile-code
containment. Runtime implementation requires separate authorization.

## Phase 2 external image lifetime

In the [ADR 0034](adr/0034-two-images-one-kernel.md) observation, no admitted
page is both writable and executable. Mint a generation only after checking
the loaded image and entry. If admission fails after acquiring frames, roll
back the entire slot: clear its user leaves, scrub and verify the acquired
frames, and consume no generation.

The application root must not expose PT[510], even while the governed copy
aperture is present. Its entries are non-global (G=0); PCID is disabled.
Switch back to the governed root before reclaiming frames. Revoke the
incarnation and verify its frames are zero before reuse, even if the same
frame changes from executable to read-only and non-executable. A qualifying
CPL3 guard fault terminates only the active incarnation. Never resume the
faulting instruction.

## Surface lifetime

The selector-gated surface occupies one aligned RW+NX `.bss` image page,
not an extra arena frame. Device memory must be absent from the client root.
Check the active incarnation, whole rectangle and expected user PFN before
opening the RAM aperture. Reject the entire request on any violation.
Count client pixel stores separately from supervisor clear stores. Before
reuse, revoke authority, scrub and verify RAM, restore the entire owned
display box to the backdrop, and drain the keyboard and reset decoder state.
Remove the supervisor device mappings before returning to governed boot.

## Linux echo incarnation

In the ADR 0036 selector, generation advances only after admission. Each
launch starts with FS base zero, fresh descriptor rights and empty captures.
Switch to the supervisor FS base on kernel entry. Preserve user GPRs other
than RAX, RCX and R11 across a returning Linux syscall. Revoke before reuse;
verify all 12 client frames, eight table pages and capture buffers zero at
both clean stops. Clear the 16 staging pages after the final slot only.
