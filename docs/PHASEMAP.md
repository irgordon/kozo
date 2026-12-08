# KOZO Phase Map

## Current milestone

[v1.4.2](releases/v1.4.2.md) is the current published release. It preserves
the v1.4.0 default kernel ELF and 54-marker boot. [ADR 0033](adr/0033-stateful-rust-client-lifetime.md)
accepts a stateful Rust client only behind explicit build selectors: it proves
two dependent service calls, exit/fault cleanup and grant revocation, not an
independently loadable application. Phase 1 remains selector-gated by design
and is not the external-image loader. [ADR 0034](adr/0034-two-images-one-kernel.md)
qualifies that loader under separate Phase 2 selectors; it is not part of
the published v1.4.2 default boot.

[ADR 0032](adr/0032-owned-syscall-service.md) qualifies fixed per-context
request dispatch, response copy-out and consumption in an isolated fixture.
It neither changes normal boot nor supplies a graphical application.

[ADR 0031](adr/0031-isolated-cr3-syscall-ownership.md) checks per-context
SYSRET return-record ownership across isolated roots. [ADR 0030](adr/0030-bounded-syscall-sysret.md)
checks a fixed MSR-governed SYSCALL/SYSRET round trip and pre-return
rejections. Both are post-v1.4.0 fixtures, not normal boot behavior.

The [ADR 0029 fixture](adr/0029-isolated-cr3-context-switch.md) tests two
physical roots and distinct stack backing at an identical user VA. It
does not change production mappings or the normal boot sequence.

ADR 0028 adds a fixture-only A-to-B-to-A timer frame-switch proof on
post-v1.4.0 `main`. It is not part of the published release
or normal 54-marker boot.

* **Prior published release:** [v1.4.0](https://github.com/irgordon/kozo/releases/tag/v1.4.0)
  was published 2026-12-05 from `a44d663d` and packages the runtime at
  `3df51ec`. See the [v1.4.0 notes](releases/v1.4.0.md).
  [v1.3.0](releases/v1.3.0.md) was published 2026-12-04 from `ede190f`.
* **Normal production boot on post-v1.3.0 main:** Wire v3 executes two Ring 3
  sessions with three `int 0x81` entries each (six wire frames at `0x2`).
  [ADR 0027](adr/0027-post-session-production-timer.md) then delivers vector
  `0x20` once in CPL3. A seventh `int 0x81` completes the timer window
  separately from wire v3. The 54 ordered boot markers end at
  `KOZO_RUNTIME_RETURN_OK`.
* **After v1.3.0:** `main` accepted whole-ELF determinism under the tested
  toolchain at `eea0dad`. [ADR 0026](adr/0026-bounded-cpl3-timer-delivery.md)
  landed at `b9cbab8`: fixtures on QEMU 8.2.2 and 11.1.2 prove vector
  `0x20` delivery from CPL3, timer disarm, EOI and return to CPL3. The
  timer remains inactive during both wire-v3 sessions.

## Forward application phases

This table governs planning order and exit evidence, not runtime authority.
Only Phase 0 is achieved in the default boot. Phase 1 has a qualified
selector-gated mechanism but not a supported default launch or external image.
Phases 3A and 3B follow Phase 2 independently;
neither substitutes for the other.

| Phase | Workload and exit gate |
| --- | --- |
| 0. Foundation (achieved) | Shipped v1.4.0: two wire-v3 sessions, six synchronous entries, one separate timer completion and 54 markers. Post-release fixtures 0028–0032 add context selection, isolated stacks, syscall return, return ownership and owned service data; none runs as an application in the release. |
| 1. Supported native client | A compiled `no_std` Rust CPL3 client retains state across at least two service interactions. Normal exit and a separate fault case each revoke handles, mappings and other granted resources with verified cleanup. |
| 2. Independently launchable images (selector-qualified) | ADR 0034: launch two external bounded-profile native ELF64 images in either order under one kernel hash. Roll back a partial load without minting a generation. A qualifying guard fault ends only the active image; a retired grant is denied while its successor runs. |
| 3A. Native interactive GUI | Present an owned surface and verify displayed pixels from the host. Reject an out-of-bounds update with no displayed change. Deliver emulated hardware input to the intended client, observe the corresponding changed frame, and handle a second event without reboot. Surface submission and input-delivery protocols require an ADR. |
| 3B. First Linux userspace ABI profile | Name and hash an unmodified static x86-64 Linux ELF. Run the same bytes on KOZO and reference Linux; compare output, exit and selected error cases. Publish the unsupported surface under the [compatibility ladder](COMPATIBILITY.md#future-linux-userspace-profile). Supervisor personality entry, bounded translation, or hybrid service dispatch is an open ADR decision. |
| 4. Graphical workload convergence | Once both tracks pass, load the selected application, present verified output, deliver input, observe changed pixels, then exit and relaunch cleanly. A Linux GUI application claim requires the **unmodified Linux-target binary**. Choice of binary, toolkit and display protocol requires an ADR; a native port does not qualify. |

## Historical milestones

Bounded Ring 3 Exception Recovery was implemented and hosted accepted through
CI `39076469379`, lint `39076469371`, and portability `39076469433`.
Downloaded QEMU 8.2.2 controls and checksums validated that milestone.
Its wire-v2 baseline used two Rust sessions and four interrupt entries.
The immutable v1.1.0 release predates this work.
The QEMU saved-frame compatibility amendment passes local 11.1.2 and hosted
8.2.2 evidence; neither result changes the immutable release.

Version: 1
Status: Planning
Scope: Application workload phases and the historical release sequence through the kernel foundation

Post-v1.1.0 capability: First Bounded Rust Userspace Execution is implemented
and hosted accepted on main. CI `38809437466`, lint `38809437455`, and
portability `38809437557` pass, including downloaded artifact validation.
At that milestone v1.1.0 was the published release; the phase did not
authorize a release or subsequent capability.

---

# 1. Purpose

The forward table sequences independently testable application workloads. The original phase sequence below records the historical path from the governed prototype to v1.0.0.

It exists to make release planning explicit, reviewable, and evidence-driven.

---

# 2. Authority

`docs/PHASEMAP.md` owns release phase sequencing.

It does not override:

* `docs/GOVERNANCE.md`
* `docs/INVARIANTS.md`
* `docs/ARCHITECTURE.md`
* `docs/CONTRACTS.md`
* `docs/COMPATIBILITY.md`
* checked-in contracts
* schemas
* validators

If this document conflicts with an authoritative governance document, the authoritative document wins.

---

# 3. Non-Goals

This document does not claim production readiness.

This document does not claim Linux compatibility.

This document does not claim POSIX completeness.

This document does not claim general userspace execution.

This document does not claim process model, VFS, scheduler, ELF loading, or file descriptor behavior.

This document does not define ABI truth, syscall truth, or runtime behavior.

---

# 4. Release Gates

Every release phase must preserve these gates unless a later governance amendment makes a narrower gate explicit:

* `scripts/verify.sh` passes.
* Python unit discovery passes.
* Odin check/build passes through verification.
* Pinned Rust cargo check passes.
* Generated reports are current.
* `artifacts/latest_verify.json` is valid JSON and reports `pass`.
* Branch protection checks are green for release branches.
* Compatibility claims are scoped and accurate.
* Release evidence is present for the phase being released.

---

# 5. Evidence Required

Release review must include:

* `artifacts/latest_verify.json`
* `artifacts/logs/*.log`
* `docs/generated/syscall_surface.md`
* `docs/generated/abi_surface.md`
* `docs/generated/governance_index.md`
* checked-in contracts
* checked-in schemas
* `CHANGELOG.md`
* `docs/PHASEMAP.md`
* `docs/ROADMAP.md`
* CI run URLs or statuses when available
* release notes
* known non-goals list

Detailed evidence rules are owned by `docs/RELEASE_EVIDENCE.md`.

---

# 6. Historical Planning State

## Evidence at Those Milestones

The recorded evidence established:

* The accepted v0.8.9 baseline passes 67 checks with 0 failures, QEMU outcome
  pass, blocker none, and all 41 ordered runtime markers.
* v0.8.0 is accepted by hosted CI with the complete capability marker suffix and passing capability evidence.
* The kernel ELF uses higher-half PT_LOAD virtual addresses.
* Local kernel ELF loadability reports no lower-half PHDR blocker.
* The repository source defines the ordered evidence path through `KOZO_RUNTIME_PROGRESS_ENTRY`, Odin-dependent `KOZO_RUNTIME_INIT_OK`, and `KOZO_RUNTIME_RETURN_OK` after the existing boot, stack, and memory markers.
* CI run `27894312430` captured the full ordered marker sequence in QEMU serial output.
* QEMU smoke metadata from that run reports `outcome: pass` and `blocker_category: none`.
* QEMU serial smoke evidence is proven for the narrow smoke path.
* The post-smoke path in `kernel/arch/x86_64/boot.asm` is governed by `contracts/runtime_halt_contract.v0.json`.
* After `KOZO_MEMORY_INIT_OK`, the assembly path initializes CPU state, validates the fixed user mappings, enters the bounded Odin runtime path, and returns to a deterministic terminal `cli`/`hlt` loop with structural fallthrough forbidden.
* `contracts/runtime_progression_contract.v0.json` governs future halt-to-runtime transition prerequisites and forbids deleting, replacing, bypassing, or jumping around the halt loop without separate progression evidence.
* `contracts/runtime_progression_entry_contract.v0.json` governs the implemented internal assembly-to-Odin boundary, fixed bootstrap context, bounded state probe, exact return status, and terminal continuation.
* `contracts/runtime_evidence_taxonomy.v0.json` governs QEMU serial smoke marker order, smoke outcomes, blocker categories, pass condition, blocked condition, and taxonomy non-goals.
* `contracts/runtime_progression_stages.v0.json` is the sole authority for the acyclic runtime progression order, allowed transitions, and transition ownership from `BOOT_SMOKE` through `USERSPACE_PLANNING`.
* `contracts/stack_initialization_evidence_contract.v0.json` governs controlled stack initialization evidence, and `stack_initialization_evidence` validates the source and marker evidence boundary.
* `contracts/memory_initialization_evidence_contract.v0.json` governs the implemented static-region proof boundary with fixed geometry, explicit zero-fill semantics, a bounded survival probe, and pre-halt marker placement.
* `memory_initialization_evidence` validates the runtime source path and correlates passing QEMU metadata/log evidence or an allowed local tooling blocker.
* v0.7.4 memory evidence is accepted by the CI validator gate; manual artifact inspection was not completed.
* v0.7.45 is accepted by hosted CI run `29459278491`; `RUNTIME_PROGRESSION_ENTRY` and `RUNTIME_INITIALIZATION_EVIDENCE` are proven.
* Hosted CI run `30057826315` accepted v0.7.5 with verification at 51 checks and 0 failures, passing `controlled_runtime_loop_evidence`, and the complete ordered controlled-loop marker sequence. Lint run `30057826311` also passed.
* `CONTROLLED_RUNTIME_LOOP` and `FIRST_GOVERNED_RUNTIME_CAPABILITY` are proven; `USERSPACE_PLANNING` remains planned.
* v0.8.1 is accepted by hosted CI with FPU, FXSR, SSE, and SSE2 detection, CR0/CR4 readback, x87/MXCSR initialization, bounded SSE2 evidence, and the preserved runtime suffix.
* v0.8.2 is accepted by hosted CI with capability ID 2, one boot-owned READY/0-to-ACTIVE/1 volatile state transition, fixed response validation, governed return, and the terminal halt continuation.
* v0.8.3 is accepted by hosted CI with one KOZO-owned four-level page-table hierarchy, supervisor-only kernel leaves, fixed user RX/RW-NX pages, effective U/S propagation, W^X, exact CR3 readback, bounded survival, and the unchanged 28-marker runtime path.
* The accepted v0.8.3 verification harness passes 59 checks with 0 failures.
* v0.8.4 is accepted by hosted CI run `30217859139` with one fixed CPL0-to-CPL3 `iretq` transition, one fixed CPL3 stack/token probe, one DPL3 `int 0x81` return through TSS.RSP0, saved-frame validation, the fixed CPL0 continuation, and the unchanged Odin capability and halt suffix.
* v0.8.5 is accepted by hosted CI and direct artifact inspection with one exact Ring3 request, complete-span defense, supervisor-only copy-in, deterministic Ring0 service, exact response copy-out/readback, and 63 checks with 0 failures.
* v0.8.6 is accepted by hosted CI with one sanitized response-consumer resume, full CPL3 response validation, one fixed 48-byte record, a second `int 0x81`, Ring0 response revalidation, exact record acceptance, verified clearing, and all 40 runtime markers.
* v0.8.7 is accepted by hosted CI with post-loop collection of one shared
  runtime-status snapshot, one fixed 88-byte Ring3 response, complete
  Ring3/Ring0 field validation, unchanged internal capability ID 1 semantics,
  and all 41 runtime markers.
* v0.8.8 is accepted with exact MIT package metadata, passing cargo-deny
  license and full policy checks, inspected package contents, and unchanged
  runtime evidence.
* v0.8.9 is accepted by hosted CI runs `30398906417` and `30398906359` with
  67 checks, 0 failures, QEMU pass, blocker none, and all 41 markers.
* v1.0.0 is published at accepted commit
  `1586089415a98a11d2024d606ce6301f568b7d6e` with an immutable annotated tag,
  six independently verified hosted assets, and unchanged 41-marker runtime
  evidence.
* The post-publication documentation audit aligns the user, maintainer, and
  engineering paths on `main` without changing the tagged release.
* Post-release issue triage reviewed project-visible issues, all Actions runs
  after publication, repository issue records, and the immutable hosted
  baseline. No user-filed report was present. Hosted acceptance and an
  immutable-tag rerun reproduced `KOZO-TRIAGE-001`, where current Odin emits a
  suffixless request as `.o` and the object helper does not normalize it.
  Current `main` contains the bounded normalization correction and focused
  regression coverage. Local and hosted verification pass, including the
  formerly failing release-bundle stage. v1.0.1 is published from the exact
  accepted commit with six independently verified assets.
* v1.0.1 post-release observation reviewed all project-visible issues and all
  post-publication Actions, revalidated the immutable six-asset release,
  reproduced all 41 runtime markers from the hosted ISO, and observed only
  accepted Odin object forms. No qualifying defect was reproduced.

## Blocker Status at the Historical Baseline

No active runtime blocker is recorded for the accepted v0.8.9 baseline.
Force pushes to `main` are blocked by the narrowly authorized classic
protection rule. No review, required-check, administrator, conversation,
deletion, ruleset, or other repository policy is required by this phase.
The immutable `v1.0.0-rc.1` annotated tag and GitHub prerelease are published.
Post-promotion checks reproduced the accepted hosted hashes, QEMU result, 41
markers, and user path. No reproducible final-release blocker was found.
Final `v1.1.0` was published as a non-draft, non-prerelease GitHub release. Its
tag, notes, and six assets are immutable. The v1.0.1, v1.0.0, and RC records
remain unchanged.

The v1.0.1 post-release observation is complete with zero reproduced defects.
v1.0.2 is not authorized. v1.1.0 Phase 0 adopted ADR 0017 and the portability
invariant. Required portability run `31291100568` passed all three pinned jobs
and resolves `KOZO-TRIAGE-002`; separate CI run `31291100579` preserves the
Linux runtime gate. Artifact comparison then reproduced
`KOZO-TRIAGE-003`: Windows staged tracked license text with different bytes
and hashes from Linux and macOS. Portability run `31458972010` then proved the
bounded committed-blob/LF checkout correction and required aggregate identity
gate across all three pinned hosts. CI run `31458972015` preserved Linux
runtime evidence. Phase 0 is accepted; product capability work remains
separately unauthorized.

Historical runtime blockers such as `kernel_not_loaded`, `limine_lower_half_phdr`, `kernel_entry_not_reached`, `serial_not_initialized`, and `marker_not_emitted` are retained only as resolved historical evidence states unless a future CI artifact reintroduces one.

## Historical Next Phase: v1.1.0–v1.2.0 Progression

The Bounded User Argument Service is implemented and hosted accepted:
one u64 in 0..65535, Odin increment, a versioned 96-byte response, and complete
result consumption in both fixed sessions. ADR 0020 accompanies the narrow
invariant amendment. CI `38791570613`, lint `38791570563`, and portability
`38791570560` passed at proof commit `c8614e8`; the downloaded ISO passed
independent verification. ADR 0019 remains reserved; no third session or
release is selected. Published v1.1.0 predates this implementation.

The `v1.0.0-rc.1`, `v1.0.0`, post-publication documentation, v1.0.1 patch, and
v1.0.1 observation phases are complete. `KOZO-TRIAGE-002` and
`KOZO-TRIAGE-003` are resolved on `main`, and v1.1.0 Phase 0 is accepted.
The Fixed User Execution Context definition, governance prerequisites,
implementation, and hosted acceptance are complete. CI run `31563696881`, lint
run `31563696973`, and portability run `31563697127` accepted the bounded
runtime implementation while preserving 67 governed checks and all 41 markers.
Immutable `v1.1.0` contains the context implementation; immutable `v1.0.1`
does not. The Bounded Repeated User Session is implemented and hosted accepted with
two fixed sessions and 52 marker occurrences. CI run `31899981058`, lint run
`31899981084`, and portability run `31899981072` passed, including independent
downloaded-artifact validation. These feature additions authorize the v1.1.0
release boundary and intentionally skip v1.0.2. Fresh hosted qualification,
packaging, final publication, and downloaded-artifact verification passed;
all tags and hosted assets are immutable.

---

# 7. Historical Release Phase Table

| Phase | Name | Purpose | Required Deliverables | Exit Criteria |
| --- | --- | --- | --- | --- |
| `v0.1.0` | Release governance baseline | Define v1.0.0 scope, release evidence requirements, required CI checks, release checklist, README claim cleanup, and generated report review inputs. | `docs/PHASEMAP.md`, `docs/ROADMAP.md`, `docs/RELEASE_EVIDENCE.md`, `docs/RELEASE_CHECKLIST.md`, `docs/REQUIRED_CHECKS.md`, README claim cleanup if needed. | Release checklist and required checks policy are merged, non-goals are preserved, verification passes, generated governance surfaces are refreshed as needed. |
| `v0.2.0` | Runtime execution evidence | Add runtime evidence beyond source-shape proof using the narrowest honest smoke target available. | `docs/RUNTIME_EVIDENCE.md`, runtime smoke command, runtime evidence artifact, validator for runtime evidence, release evidence logs. | Runtime smoke evidence is reproducible, governed, included in release evidence, and clearly states whether it is boot execution or runtime-adjacent object evidence. |
| `v0.2.1` | Runtime evidence packaging | Make runtime evidence reviewable, named, retained, and packageable for release review. | Runtime smoke metadata, runtime evidence packaging instructions, retention policy, release checklist updates. | Runtime smoke log and metadata have a documented live path, release bundle path, validator coverage, and retention guidance. |
| `v0.2.3` | Runtime evidence review gate | Require release reviewers to inspect runtime evidence claims, limits, metadata, release references, and overclaim blockers. | `docs/RUNTIME_EVIDENCE_REVIEW.md`, `runtime_evidence_review` validator, release checklist/evidence/check policy updates. | Runtime evidence review blocks missing, stale, misunderstood, or overclaimed runtime evidence without adding QEMU boot or hardware trap claims. |
| `v0.2.4` | CI/runtime evidence policy alignment | Align full CI, lint, required checks, release checklist, and release evidence policy for runtime smoke evidence. | CI runtime smoke artifact upload, required-check wording, release checklist/evidence policy updates. | Full CI requires runtime smoke through `scripts/verify.sh`, lint stays static unless it runs full verification, release review requires runtime smoke evidence, and no QEMU boot or hardware trap claim is added. |
| `v0.3.0` | Bootable runtime baseline | Attempt a minimal QEMU boot baseline or record the exact blocker preventing an honest boot claim. | `docs/BOOT.md`, `docs/BOOT_BLOCKERS.md`, `artifacts/runtime/boot_blocker_report.json`, `boot_blocker_report` validator. | Boot remains blocked by `missing_boot_protocol_and_image_packaging`; the next fix must add a governed boot protocol, linker script, loader configuration, and boot image packaging before QEMU boot can be claimed. |
| `v0.3.1` | Boot Protocol Selection | Select the initial x86_64 boot protocol and define the minimum implementation plan for resolving the boot blocker. | `docs/decisions/0001-boot-protocol.md`, `docs/BOOT_PROTOCOL.md`, `boot_protocol_decision` validator. | Limine is selected for the initial x86_64 QEMU serial smoke path, and the blocker remains active until linker script, loader configuration, image packaging, and QEMU smoke execution exist. |
| `v0.3.2` | Boot Image Skeleton | Add the minimum Limine image skeleton without claiming boot success until serial output is captured. | `linker/kernel.ld`, `boot/limine.conf`, `scripts/build_boot_image.sh`, `docs/BOOT_IMAGE.md`, `boot_image_skeleton` validator. | A boot image skeleton exists, `missing_boot_protocol_and_image_packaging` is reduced to `missing_qemu_execution_evidence`, and any QEMU claim remains blocked until serial evidence is captured and validated. |
| `v0.3.3` | QEMU serial smoke evidence | Attempt bounded QEMU serial output from the kernel entry path and record the exact blocker if serial evidence cannot honestly be captured. | `scripts/qemu_smoke.sh`, `artifacts/runtime/qemu_smoke.log`, updated boot blocker report. | QEMU serial evidence remains blocked by `missing_bootable_iso_packaging`; the next fix must produce a bootable Limine ISO or disk image before a QEMU boot claim can be made. |
| `v0.3.4` | Bootable image packaging | Attempt bootable Limine ISO packaging and record deterministic package metadata. | `artifacts/runtime/boot_image/package_metadata.json`, `boot_image_packaging` validator, updated blocker state. | Bootable ISO packaging remains blocked by `missing_limine_iso_tooling`; no QEMU boot, serial, compatibility, userspace, or production-readiness claim is added. |
| `v0.3.5` | Limine ISO Tooling Acquisition | Define Limine and xorriso acquisition, provenance, local install, and CI install policy without vendoring opaque binaries. | `docs/BOOT_TOOLING.md`, `boot_tooling` validator, updated blocker state. | Tooling acquisition requirements are documented and validated; blocker narrows to `missing_bootable_iso_generation` without claiming a bootable ISO. |
| `v0.3.6` | Bootable ISO Generation | Implement the ISO generation command using the documented Limine and xorriso tooling path. | Deterministic image packaging command, package metadata, updated blocker state. | ISO generation is implemented but blocked locally by `missing_iso_generation_tooling`; no QEMU boot, serial, compatibility, userspace, or production-readiness claim is added. |
| `v0.3.7` | CI ISO Tooling Install | Install xorriso and pinned Limine source tooling in full CI, run the boot image build path, and upload package metadata plus the ISO when produced. | CI workflow ISO tooling install, `scripts/build_boot_image.sh` env hooks, boot tooling documentation updates. | Full CI attempts ISO generation with reproducible tooling without claiming QEMU boot, serial success, hardware trap execution, compatibility, userspace, subsystem, or production readiness. |
| `v0.3.8` | QEMU Serial Smoke Evidence | Run the generated boot image under QEMU and validate serial evidence if ISO generation is available. | `scripts/qemu_smoke.sh`, `artifacts/runtime/qemu_smoke.log`, `artifacts/runtime/qemu_smoke.metadata.json`, `qemu_smoke_evidence` validator, CI QEMU smoke artifact upload. | QEMU serial smoke records passing marker evidence or an exact blocker without hardware trap, compatibility, userspace, subsystem, or production-readiness claims. |
| `v0.3.9` | Fix QEMU Boot Path | Record the CI-observed QEMU timeout path as an exact blocker and harden QEMU smoke metadata/log validation. | `scripts/qemu_smoke.sh`, `artifacts/runtime/qemu_smoke.stderr.log`, `boot_blocker_report`, `boot_image_packaging`, `qemu_smoke_evidence`, CI QEMU smoke artifact upload. | QEMU smoke accepts a passing kernel-emitted marker or an exact timeout blocker, without claiming QEMU boot until `KOZO_BOOT_SMOKE_OK` appears in captured serial output. |
| `v0.3.10` | Security boundary foundation | Convert security model from policy-only to minimal implementation-backed checks. | Pointer/null boundary enforcement evidence, capability/handle placeholder policy or initial implementation, fault containment expectations, negative tests for unsafe boundary cases. | Security boundary claims are backed by implementation evidence and negative tests. |
| `v0.4.0` | Kernel Entry Reachability | Instrument QEMU, Limine, and KOZO early serial markers to narrow the QEMU timeout blocker. | Documented Limine serial/verbose config, early KOZO markers, v0.4.0 QEMU metadata, reachability blocker taxonomy, QEMU smoke validator coverage. | QEMU smoke records a passing marker or one exact reachability blocker without claiming QEMU boot until `KOZO_BOOT_SMOKE_OK` appears in captured serial output. |
| `v0.4.1` | Fix Limine Kernel Load | Fix the Limine kernel path or ISO layout so Limine can load the staged KOZO kernel ELF without claiming QEMU boot until the marker is captured. | Limine config path fix, QEMU smoke kernel-load blocker classification, focused qemu smoke tests, boot/runtime/release evidence docs. | Limine open failures classify as `kernel_not_loaded`, the configured kernel path matches the ISO layout, and QEMU boot remains unclaimed until `KOZO_BOOT_SMOKE_OK` appears in captured serial output. |
| `v0.4.2` | Fix Kernel Binary Loadability | Inspect the staged kernel ELF and narrow `kernel_not_loaded` without claiming QEMU boot or kernel entry. | `scripts/kernel_elf_report.py`, `artifacts/runtime/kernel_elf_report.json`, `kernel_loadability` validator, ISO filename metadata adjustment, boot/runtime/release evidence docs. | Kernel ELF structure is validated for x86_64 executable format, entry point, `_start` alignment, and PT_LOAD segments; any remaining kernel load failure stays evidence-backed and no QEMU boot claim is added. |
| `v0.4.3` | Host Dependency Portability Gate | Prevent local host paths, Apple-specific assumptions, and undeclared tooling from entering build, verification, ISO, ELF, or QEMU evidence paths. | `host_dependency_portability` validator, focused portability tests, CI/Linux tooling policy docs, boot tooling docs, required checks and release evidence updates. | CI/Linux remains the authoritative portability proof, local macOS stays convenience-only, scripts avoid user-specific absolute paths, and no QEMU boot or compatibility claim is added. |
| `v0.4.4` | Fix Limine ISO/kernel load semantics | Use explicit Limine boot-resource path semantics and validate that the configured kernel path is visible in packaged ISO contents. | `boot/limine.conf`, package metadata path fields, ISO contents report, boot image packaging validator/tests, boot/runtime/release evidence docs. | Limine path visibility is mechanically checked, `kernel_not_loaded` remains active until CI serial evidence proves otherwise, and no QEMU boot claim is added. |
| `v0.4.5` | Limine ELF Load Layout | Classify the CI-observed Limine lower-half PHDR rejection and keep the next boot fix focused on ELF load layout. | Kernel ELF load-layout metadata, `limine_lower_half_phdr` blocker taxonomy, kernel loadability and QEMU smoke validator coverage, boot/runtime/release evidence docs. | Limine path visibility is no longer the active CI blocker; the current blocker is lower-half PT_LOAD layout, with no QEMU boot, kernel entry, or serial initialization claim added. |
| `v0.4.6` | Codebase Structural Audit | Audit stale code, dead code, god files, brittle functions, duplicated logic, boundary violations, and higher-half transition risks before changing linker/runtime layout. | `docs/CODEBASE_AUDIT.md`, structural scan commands, compile/unit/toolchain validation, updated boot-transition findings. | Structural risks are documented without runtime behavior, ABI, syscall, linker, QEMU boot, kernel entry, serial initialization, compatibility, or production-readiness claims. |
| `v0.4.7` | Higher-Half Linker and Entry Transition | Move the kernel ELF PT_LOAD virtual addresses to the higher half while preserving low physical load addresses for the staged Limine kernel image. | Focused linker script changes, regenerated kernel ELF report with VMA/LMA fields, kernel loadability validator coverage, QEMU smoke blocker evidence. | Local ELF evidence no longer reports `limine_lower_half_phdr`; CI QEMU evidence must still determine whether Limine advances to entry/handoff evidence, and no QEMU boot claim is added. |
| `v0.4.8` | Kernel Entry Handoff | Emit the first entry marker from `_start` before stack setup or Odin code so CI QEMU evidence can distinguish entry handoff from later serial initialization. | Assembly-level entry marker, QEMU smoke entry metadata, qemu smoke validator coverage, boot/runtime/release evidence docs. | Kernel entry remains unclaimed until `KOZO_EARLY_0_ENTRY` appears in captured QEMU serial output, and no QEMU boot claim is added. |
| `v0.4.9` | Early Serial Initialization | Emit serial initialization start and OK markers from `_start` before stack setup or Odin code so CI QEMU evidence can distinguish serial initialization from final marker emission. | Assembly-level serial initialization markers, QEMU smoke blocker classification, qemu smoke validator tests, boot/runtime/release evidence docs. | Serial initialization remains unclaimed until `KOZO_EARLY_2_SERIAL_INIT_OK` appears in captured QEMU serial output, and no QEMU boot claim is added. |
| `v0.4.95` | Code Quality and Style Audit | Audit stale code, dead code, brittle functions, god files, duplicated logic, and coding-style drift before fixing final boot smoke marker emission. | `docs/CODEBASE_AUDIT.md`, structural scan commands, compile/unit/toolchain validation, updated v0.5.0 risk notes. | Structural risks are documented without runtime behavior, ABI, syscall, linker, QEMU marker semantic, compatibility, or production-readiness changes. |
| `v0.4.96` | Smoke Evidence Observability | Add a deterministic QEMU smoke summary artifact so CI artifacts expose the current smoke outcome and blocker without manual log correlation. | `artifacts/runtime/qemu_smoke.summary.txt`, QEMU smoke validator coverage, CI upload updates, runtime/release evidence docs. | The summary is non-authoritative and derived from metadata/log evidence; no runtime behavior, marker semantics, compatibility, or production-readiness claim is changed. |
| `v0.5.0` | Boot Smoke Marker Emission | Emit `KOZO_BOOT_SMOKE_OK` after the proven assembly serial initialization marker and require QEMU smoke validation to observe the full ordered marker sequence before pass evidence can support a QEMU smoke claim. | Assembly-level final marker, ordered marker validation, focused QEMU smoke tests, boot/runtime/release evidence docs. | QEMU boot remains unclaimed unless QEMU smoke validation captures `KOZO_EARLY_0_ENTRY`, `KOZO_EARLY_1_SERIAL_INIT_START`, `KOZO_EARLY_2_SERIAL_INIT_OK`, and `KOZO_BOOT_SMOKE_OK` in order. |
| `v0.5.1` | Governance Planning Alignment | Reconcile phase map, roadmap, audit, release evidence, boot blockers, and task state with the actual v0.5.0 local and CI outcomes. | Updated planning/evidence docs, changelog entry, task state update, regenerated governance index. | Local verification remains green, latest pushed CI failure is recorded without promoting QEMU serial smoke evidence, stale ABI/syscall-maturity next-step wording is removed, and the next runtime phase is evidence-driven. |
| `v0.5.2` | CI Evidence Access Hardening | Surface verification, QEMU smoke, serial/stderr, and boot blocker summaries directly in full CI logs so first-level diagnosis does not depend on authenticated artifact download. | `scripts/ci_evidence_summary.sh`, CI `if: always()` summary step, release/evidence/check policy docs, changelog and task state updates. | Failed CI runs print enough smoke evidence to classify the active blocker without `gh` or artifact download, while uploaded artifacts remain enabled and authoritative metadata/logs remain unchanged. |
| `v0.5.3` | CI Smoke Evidence Triage | Inspect the failed v0.5.0/v0.5.2 CI evidence now visible in logs and repair the exact verification or QEMU smoke evidence blocker. | CI evidence diagnosis, updated smoke evidence docs if needed, focused fix only if the CI failure is mechanically identified. | Either CI passes with full ordered QEMU serial smoke evidence, or a narrower evidence-backed runtime blocker is recorded without overclaiming. |
| `v0.5.4` | QEMU Serial Smoke Evidence Promotion | Promote the CI-proven QEMU serial smoke evidence and realign stale validators/docs that still require old boot blockers. | Boot validator realignment, runtime/release/boot docs, audit status update, changelog and task state update. | QEMU serial smoke evidence is proven only as a narrow marker-sequence smoke claim; stale blocker assumptions are removed without runtime, ABI, syscall, compatibility, or production-readiness changes. |
| `v0.6.0` | Runtime Logic Baseline | Govern the immediate post-smoke terminal behavior so the kernel does not fall through after `KOZO_BOOT_SMOKE_OK`. | `contracts/runtime_halt_contract.v0.json`, runtime halt schema/loader/validator/tests, post-smoke assembly halt loop, runtime/release/contract docs. | The final smoke marker is followed by a deterministic terminal halt loop with no structural fallthrough, without ABI/syscall changes or hardware trap, interrupt, scheduler, userspace, compatibility, or production-readiness claims. |
| `v0.6.2` | Runtime Progression Contract Planning | Define governance for any future transition beyond the current boot-smoke halt path without changing runtime behavior. | `contracts/runtime_progression_contract.v0.json`, runtime progression schema/loader/validator/tests, runtime/release/contract docs. | The halt loop remains authoritative until stack initialization evidence, memory initialization evidence, and progression-path evidence are added and validated; no runtime progression, ABI/syscall, compatibility, or production-readiness claim is added. |
| `v0.6.3` | Runtime Progression Entry Design | Reserve the first future runtime progression marker and define readiness requirements without changing runtime behavior. | `contracts/runtime_progression_entry_contract.v0.json`, runtime progression entry schema/loader/validator/tests, runtime/release/contract docs. | `KOZO_RUNTIME_PROGRESS_ENTRY` is documented as reserved and not emitted; the halt loop remains authoritative until stack, memory, and progression-path evidence exists. |
| `v0.6.4` | Code Structure Remediation | Reduce structural debt mechanically before runtime progression behavior work. | `docs/CODEBASE_AUDIT.md` v0.6.4 section, removal of proven-unused zero-byte generator stubs, updated planning/changelog/task state. | No source file exceeds 1200 LOC, dead-code cleanup is proven by reference scans and validation, deferred cleanup is documented, and no runtime, ABI, syscall, linker, marker, compatibility, or production-readiness behavior changes. |
| `v0.6.5` | Runtime Evidence Taxonomy Centralization | Centralize QEMU serial smoke marker and blocker vocabulary before more runtime evidence changes. | `contracts/runtime_evidence_taxonomy.v0.json`, runtime evidence taxonomy schema/loader/validator/tests, migrated QEMU smoke and boot blocker validators, updated evidence/contract/audit docs. | Marker strings, marker order, QEMU smoke pass criteria, runtime behavior, ABI, syscall, linker, halt, and progression contracts remain unchanged while validators consume the governed taxonomy. |
| `v0.6.6` | Runtime Progression Stages Contract | Centralize future runtime progression stage definitions before stack, memory, runtime, or capability evidence work. | `contracts/runtime_progression_stages.v0.json`, runtime progression stages schema/loader/validator/tests, planning/evidence/contract docs. | Stage ordering, prerequisites, evidence, ownership, allowed transitions, forbidden shortcuts, and non-goals are governed without changing runtime behavior, halt behavior, ABI, syscall behavior, QEMU smoke, compatibility, or production-readiness claims. |
| `v0.6.7` | Stack Initialization Evidence Planning | Define the future evidence boundary for stack initialization before runtime progression implementation. | `contracts/stack_initialization_evidence_contract.v0.json`, stack initialization evidence schema/loader/validator/tests, progression contract alignment, planning/evidence/contract docs. | `KOZO_STACK_INIT_OK` is reserved but not emitted, stack setup remains unimplemented, and no runtime behavior, ABI, syscall, linker, QEMU smoke, compatibility, or production-readiness claim changes. |
| `v0.7.0` | Stack Initialization Evidence | Implement the controlled boot stack proof and extend the governed marker sequence to `KOZO_STACK_INIT_OK`. | Static boot stack setup in `_start`, `stack_initialization_evidence`, runtime evidence taxonomy update, progression contract alignment, runtime/release/contract docs. | Controlled stack establishment and marker emission are proven without memory initialization, Odin runtime execution, halt replacement, userspace, compatibility, or production-readiness claims. |
| `v0.7.1` | Memory Initialization Evidence Planning | Define the future evidence boundary for controlled memory initialization before any memory setup implementation. | `contracts/memory_initialization_evidence_contract.v0.json`, memory initialization evidence schema/loader/validator/tests, progression contract alignment, planning/evidence/contract docs. | `KOZO_MEMORY_INIT_OK` is reserved but not emitted, memory initialization remains unimplemented, and no runtime behavior, ABI, syscall, linker, QEMU smoke, compatibility, or production-readiness claim changes. |
| `v0.7.2` | Runtime Progression Model Reconciliation | Remove the stack/entry dependency cycle and enforce an acyclic, monotonic, authority-backed progression graph without changing runtime behavior. | Reconciled progression contracts, graph-level stage validation, focused negative tests, aligned planning/audit/task state. | `STACK_INITIALIZATION_EVIDENCE` is proven, `MEMORY_INITIALIZATION_EVIDENCE` and `RUNTIME_PROGRESSION_ENTRY` remain planned, every prerequisite points backward, and every transition has one owner. |
| `v0.7.3` | Memory Evidence Contract Hardening | Strengthen the planned memory evidence boundary before implementation work begins. | Hardened memory evidence contract, implementability requirements, focused validator tests, planning alignment. | Memory evidence remains planning-only, `KOZO_MEMORY_INIT_OK` remains unclaimed, and implementation is not scheduled until the proof boundary is mechanically complete. |
| `v0.7.4` | Memory Initialization Evidence | Implement the hardened minimal controlled-memory proof without expanding into memory management. | Static controlled region, full-region zero fill, bounded sentinel probe, runtime marker emission, governed memory evidence validator. | `KOZO_MEMORY_INIT_OK` is captured after the contract-defined proof and before the unchanged halt loop; no paging, allocator, virtual-memory, Odin-runtime, userspace, compatibility, or production claim is added. |
| `v0.7.45` | Runtime Progression Entry and Minimal Runtime Initialization | Add a bounded internal assembly-to-Odin call after memory evidence and return to the authoritative halt path. | Calling-convention contract, fixed bootstrap context, bounded Odin state probe, fixed serial bridge, progression evidence validator, ordered CI markers. | CI captures `KOZO_RUNTIME_PROGRESS_ENTRY`, Odin-dependent `KOZO_RUNTIME_INIT_OK`, and `KOZO_RUNTIME_RETURN_OK`; exact status zero returns to the terminal halt path without allocator, scheduler, userspace, interrupt, compatibility, or production claims. |
| `v0.7.5` | Controlled Runtime Loop | Add a contract-backed, bounded three-iteration Odin loop between runtime initialization and the exact return-to-halt continuation. | Controlled loop contract/schema/validators, static volatile state, fixed loop markers, ELF backward-edge evidence, QEMU classification, docs and tests. | Hosted CI captures loop entry, iterations 1-3, loop exit, and runtime return in order; validators pass; the halt loop remains authoritative; no scheduler, userspace, allocator, interrupt, compatibility, or production claim is added. |
| `v0.8.0` | First Governed Runtime Capability | Execute one versioned internal runtime status query after the accepted controlled loop. | Fixed request/response types, explicit dispatcher and handler, contract/schema/validators, fixed capability markers, ELF evidence, docs, and tests. | Hosted CI captures capability dispatch, status-query success, first-capability success, and runtime return in order; capability validators pass; the halt loop remains authoritative; no userspace, isolation, scheduler, allocator, interrupt, compatibility, or production claim is added. |
| `v0.8.1` | CPU Extended-State Initialization | Establish and validate the boot CPU x87/SSE execution state before Odin entry. | CPUID feature checks, CR0/CR4 read-modify-write and readback, x87/MXCSR initialization, bounded SIMD probe, contract/schema/validators, ELF and QEMU evidence. | Hosted CI captures the three CPU-state markers before runtime progression; CPU-state, progression, controlled-loop, capability, halt, and schema validators pass; AVX/XSAVE remains prohibited and no broader runtime claim is added. |
| `v0.8.2` | Governed Runtime State Transition Capability | Execute a second fixed internal capability that mutates one boot-owned state cell through the existing direct dispatcher. | Fixed request/response/state geometry, READY/0-to-ACTIVE/1 volatile mutation and readback, rollback, fixed markers, focused ELF and QEMU evidence, contracts, validators, docs, and tests. | Hosted CI captures update entry, update success, second-capability success, governed return, and halt in order; both state-transition validators pass; capability ID 1 is unchanged; no arbitrary write, userspace, concurrency, authorization, compatibility, or production claim is added. |
| `v0.8.3` | Fixed User-Mapping Foundation | Replace inherited supervisor-only paging with one fixed KOZO-owned hierarchy suitable for a later bounded privilege probe. | Seven fixed table pages; supervisor-only kernel leaves; user RX code and RW-NX data/stack pages; software walk; CR3 readback; survival markers; contracts, validators, ELF/QEMU evidence, docs, and tests. | Hosted CI captures all five mapping markers before runtime entry; mapping contract/evidence validators pass; effective U/S and W^X validate; the capability suffix and halt remain; no Ring 3 or general-VM claim is added. |
| `v0.8.4` | Bounded Privilege-Transition Probe | Execute one fixed CPL0-to-CPL3 probe and one governed CPL0 return using the accepted fixed mappings. | Fixed GDT/TSS/IDT, user/return/fault stacks, fixed `iretq` target, fixed DPL3 `int 0x81` gate, saved-frame/token validation, contracts, validators, ELF/QEMU evidence, docs, and tests. | Hosted CI captures all five privilege markers between mapping survival and Odin entry; both privilege validators pass; the existing capability suffix and halt remain; no general userspace, process, syscall, isolation, compatibility, or production claim is added. |
| `v0.8.5` | Fixed User Request Boundary | Execute one exact request/response transaction through the accepted fixed CPL3 probe and interrupt return. | Fixed 40-byte request and 48-byte response spans, supervisor shadows, exact copy/service/readback/clear logic, contracts, validators, ELF/QEMU evidence, docs, and tests. | Hosted CI captures all four boundary markers between Ring3 entry and Ring3 probe success; request/response and privilege validators pass; no generic copy, public syscall, persistent userspace, process, isolation, compatibility, or production claim is added. |
| `v0.8.6` | Bounded User Response Consumption | Return one validated fixed response to the fixed CPL3 continuation for bounded consumption before final Ring0 convergence. | Runtime implementation, exact continuation and response-consumption evidence, contract updates, validators, ELF/QEMU evidence, docs, and tests. | Hosted CI proves one fixed Ring3 response-consumption step and preserved Ring0 return/halt without generalizing the request boundary. |
| `v0.8.7` | Runtime-Ordered User Status Service | Invoke the accepted fixed user transaction after the controlled loop and expose the existing deterministic status source through one fixed response. | Shared 64-byte snapshot, fixed request ID 2, fixed 88-byte response, complete Ring3/Ring0 validation, contracts, validators, ELF/QEMU evidence, docs, and tests. | Hosted CI captures all 41 markers in order; both status-service validators pass; internal capability ID 1 remains unchanged; no general dispatcher, public ABI, persistent userspace, compatibility, or production claim is added. |
| `v0.8.8` | Core Service MIT License Metadata | Record the repository's MIT license choice in the Rust package and remove the cargo-deny metadata blocker. | Exact Cargo SPDX metadata, minimal cargo-deny policy, package-content inspection, release records, and refreshed proof. | Cargo reports MIT, cargo-deny passes without exceptions, package identity and contents remain stable, and runtime verification is unchanged. |
| `v0.8.9` | Documentation and Adoption Readiness | Give users, maintainers, and engineers a clear entry path and remove stale or redundant explanatory text. | User/maintainer wiki, rewritten README, documentation audit, terminology guide, tested commands and links, comment audit, and refreshed proof. | Readers can move from purpose to operation to maintenance to engineering detail; commands and links validate; runtime evidence remains unchanged. |
| `v1.0.0-rc.1` | Published release candidate | Freeze release scope and gates, publish the accepted immutable candidate, and verify the distributed artifacts and documented user path. | Release evidence bundle, annotated tag, GitHub prerelease, six approved hosted assets, post-promotion status page, hosted ISO/ELF/JSON checks, and live force-push readback. | The hosted bundle matches the accepted hashes, QEMU reproduces all 41 markers, documentation reflects the prerelease, and no in-place release mutation occurs. |
| `v1.0.0` | Final kernel-foundation release | Publish only the proven, scoped KOZO kernel foundation. | Final release evidence bundle, final changelog and notes, passing local and hosted gates, annotated tag, six verified assets, explicit non-goals. | v1.0.0 claims only evidence-backed behavior, preserves the accepted runtime and RC record, and keeps all compatibility and production-desktop non-goals. |
| `v1.0.1` | Cross-host Odin object normalization patch | Publish the accepted build-tooling correction without changing runtime behavior. | Canonical object-output normalization, focused regressions, scoped release notes and evidence, exact commit-bound bundle, annotated tag, six verified assets. | Local and hosted gates pass at the tagged commit; hosted assets match the approved bundle; KOZO-TRIAGE-001 is resolved; v1.0.0 and v1.0.0-rc.1 remain immutable. |
| `v1.0.1 observation` | Post-release observation and issue triage | Revalidate release integrity, review project-visible defects and workflows, observe Odin output behavior, and decide whether another patch is justified. | Observation report, immutable asset and ISO checks, issue and Actions inventory, cross-host Odin evidence, task-state closure. | No qualifying defect is reproduced; v1.0.2 remains unauthorized; v1.1.0 remains unstarted; published release records remain immutable. |
| `v1.1.0 Phase 0` | GitHub Actions Cross-Host Portability Matrix | Govern host portability separately from guest runtime and resource scaling before capability work starts. | ADR 0017, portability invariant, pinned Linux/Windows/macOS build matrix, Linux runtime gate, focused object normalization regression, host evidence artifacts, compatibility and release-evidence policy. | Required Linux, Windows, and macOS build contracts pass; Linux runtime remains 67/0 with QEMU pass and 41 markers; unsupported runtime cells remain explicit; no product version or runtime behavior changes. |
| `post-Phase-0 definition` | Fixed User Execution Context | Select and bound one kernel-owned identity and lifecycle for the accepted fixed Ring 3 transaction. | `docs/FIXED_USER_EXECUTION_CONTEXT.md`, candidate comparison, capability boundary, invariants, failure/resource/portability/testing models, prerequisite and authorization decisions. | At definition completion, one capability was defined; Phase 0 remained accepted; runtime, contracts, schemas, markers, and version remained unchanged; implementation was not yet authorized. |
| `post-Phase-0 prerequisites` | Fixed User Execution Context Governance | Define exact ownership, lifecycle, result, cleanup, transition-budget, progression, and evidence authority. | ADR 0018, internal context/result contract and schema, direct governance validator, focused tests, aligned authority documents and task state. | At prerequisite acceptance, hosted gates preserved 67 checks and 41 markers; implementation was authorized later, while version and release remain unauthorized. |
| `post-Phase-0 implementation` | Fixed User Execution Context Implementation | Wrap the accepted fixed Ring 3 transaction with one supervisor-owned lifecycle and bounded result. | Static context/result storage, direct lifecycle and transition accounting, ELF report evidence, focused unregistered validator/tests, local and hosted gates. | Exactly one context reaches verified `CLEARED`; 67 governed checks, 41 markers, ABI, release version, and Phase 0 evidence levels remain unchanged. |
| `post-context implementation` | Bounded Repeated User Session | Execute exactly two independent fixed sessions through the accepted static context. | Two explicit calls, fresh identities, result and storage reset, 32-byte coordinator, duplicate-aware marker evidence, focused contract/evidence tests. | Two sessions and four returns complete; 52 ordered occurrences end at `KOZO_RUNTIME_RETURN_OK`; later capabilities run only after final cleanup; hosted gates pass. |
| `v1.1.0` | Fixed-context and repeated-session feature release | Publish the accepted post-v1.0.1 runtime capabilities as one final feature release. | Version authority, release notes and evidence, exact-commit hosted gates, annotated tag, six validated assets, downloaded ISO proof. | 67 checks pass; Linux QEMU reaches 52 markers; all required host build gates pass; hosted downloads match; prior releases remain immutable. |

---

# 8. v1.0.0 Constraints

`v1.0.0` must remain scoped to proven behavior.

It must not claim:

* Linux compatibility unless separately implemented and proven
* POSIX completeness
* general userspace execution
* process model behavior
* VFS behavior
* scheduler maturity
* ELF loading
* file descriptor behavior
* production readiness beyond the scoped release definition

---

# 9. Release Checklist

Before release:

* Confirm phase exit criteria are satisfied.
* Complete `docs/RELEASE_CHECKLIST.md`.
* Confirm `docs/REQUIRED_CHECKS.md` required checks pass.
* Confirm release gates pass.
* Confirm generated reports are current.
* Confirm release evidence bundle is present.
* Confirm changelog and release notes describe only evidence-backed behavior.
* Confirm compatibility non-goals are present.
* Confirm no generated artifact was manually edited.
* Confirm branch protection checks are green.
