# KOZO Validation

The ADR 0026 control runner (`tests/run_timer_delivery.py`) builds each
fixture ELF twice. It correlates TCG vector traces with QMP reads of the
160-byte saved frame, restored CPL3 registers, post-return capture and
supervisor ISR/IRR/LVT evidence. RETURN must close the one-shot window;
SPOOF must produce #GP(0x102), not a hardware timer entry. UNARMED and
EXHAUSTED exercise the actual hardware interrupt with an invalid window;
CPL0 uses a software invocation in the supervisor to test the origin guard.
Only RETURN may emit the fixture success diagnostic. These checks supplement
the production verifier; they do not add a production boot marker.

ADR 0027 production verification observes the accepted two-session wire path
before separately observing the timer and its completion. Six synchronous
frames must retain flags 0x2. The timer and seventh interrupt have their own
profile-specific frame rules. At supervisor continuation the 136-byte stack
capture, temporary APIC leaf and saved timer stack pointer must all be zero.
The complete and scrubbed markers occur once each, before internal dispatch.

Version: 1
Status: Authoritative
Scope: Harness, validator, verification, evidence, and proof-state rules

---

# 1. Purpose

The ADR 0024 gate runs `tests/run_page_fault_controls.py` separately from
the ADR 0022/0023 inventories. Match one hardware #PF trace with the six
saved qwords (physical and virtual monitor reads), CR2, halt PC, session
prefix, cleanup memory and supervisor stage. For successful recovery require
Odin observation and failure unwind. Synthetic rejection controls alter only
the verifier operand, not a hardware frame or return pointer. A dual-site
link must fail before packaging. Linux hosted and local registered QMP
profiles must pass independently; no aggregate check or success marker is
added.

The bounded exception successor composes source and ELF proof into the existing
Rust execution evidence without adding an aggregate check. Linux fixture
controls correlate the actual hardware frame with the contract's exact
0x2/0x10002 fixture enumeration and QMP upstream version. Registered QEMU
8.2.2 requires 0x2; 11.1.2 requires 0x10002. The required hosted Ubuntu
24.04 version is 8.2.2; missing or drifted version evidence blocks acceptance.
The QEMU int/cpu_reset trace, serial stages, context/result readback and final
recovery record. Real faults and synthetic supervisor mutations are classified
separately. A rejection halt alone is insufficient: safe rejections must prove
direct CLEARED readback, zero readback of both complete user pages and reusable
supervisor session storage, and no trusted failure-result commitment. The production
page must match a pinned rebuild of the starting baseline byte-for-byte.
Windows/macOS remain build-only. Hosted CI `39076469379` and downloaded
evidence accept this bounded fixture without changing the 67-check aggregate.

Fixed Rust user execution composes into the existing 67-check gate. It must
prove the independently compiled pinned object, closed references, linked
entry-byte identity, RX placement, CPL inspection and bounded leaf stack use.
Historical assembly evidence tests retain explicit pre-Rust fixtures; current
Rust checks must not infer field coverage from obsolete assembly counts.
The hosted Linux CI lane must also execute the valid program and eight
isolated negative guest controls, requiring explicit kernel rejection and
suppression of later success. Windows and macOS validate builds only.

This document defines how KOZO verifies repository state.

Validation proves that source files, contracts, generated artifacts, task state, schemas, and evidence agree for the current development state.

---

# 2. Authority

This document owns harness and verification process rules.

It is subordinate to `docs/GOVERNANCE.md`, `docs/INVARIANTS.md`, `docs/ARCHITECTURE.md`, and `docs/CONTRACTS.md`.

It does not own ABI truth, syscall semantics, runtime architecture, coding style, compatibility claims, or generated-file edit policy.

---

# 3. Non-Goals

Validation passing is not production readiness.

The harness is not runtime code.

This document does not define kernel behavior.

This document does not make generated artifacts authoritative.

This document does not claim Linux compatibility.

---

# 4. Verification Entry Point

`scripts/verify.sh` is the full verification entry point.

It runs the governed validation pipeline, refreshes proof evidence, and writes `artifacts/latest_verify.json`.

Focused tests should run before full verification when source or validator behavior changes.

---

# 5. Rules

The harness is not runtime.

Verification passing is not production readiness.

Validators must be deterministic.

Validators must fail closed.

Missing proof input must fail unless explicitly governed.

Generated proof state must be refreshed only after focused source checks pass.

---

# 6. Latest Verification Artifact

`artifacts/latest_verify.json` is generated proof state.

It records the most recent full verification result.

It is authoritative only as generated evidence for the current tree after `scripts/verify.sh` reproduces it.

It does not override source files, contracts, validators, or governance documents.

---

# 7. Validator Registry

`harness/registry.py` owns canonical validator names, subsystems, status labels, artifact version, and validator order.

`harness/validators.py` must register validators in canonical order.

Registry order is part of the proof surface. A validator must not be inserted casually or outside the governed order.

---

# 8. Validator Registration Requirements

A registered validator must have:

* canonical name
* canonical subsystem
* deterministic behavior
* focused test file
* behavioral negative-path coverage
* marker-level negative coverage metadata
* diagnostics that identify failed fields or surfaces

Missing proof input must fail unless a higher-authority document explicitly governs a scoped exception.

---

# 9. Coverage Governance

Validator coverage governance requires every registered validator to have focused tests.

Coverage-depth governance requires declared negative markers to map to concrete test functions.

A valid negative test must invoke the validator or approved harness path, provide bad input or bad source state, assert failure behavior, and check diagnostic quality where practical.

Negative-looking function names are not enough.

---

# 10. Generated Report Drift Validation

Generated reports must match deterministic renderer output.

If a generated report is stale, manually edited, or missing required source-derived content, validation must fail.

Current generated report validators include:

* `syscall_surface_report`
* `abi_surface_report`

Current runtime evidence and runtime contract validators include:

* `runtime_smoke_evidence`
* `qemu_smoke_evidence`
* `runtime_evidence_taxonomy`
* `runtime_halt_contract`
* `runtime_progression_contract`
* `runtime_progression_entry_contract`
* `runtime_progression_stages`
* `stack_initialization_evidence_contract`
* `stack_initialization_evidence`
* `memory_initialization_evidence_contract`
* `memory_initialization_evidence`
* `runtime_progression_evidence`
* `controlled_runtime_loop_contract`
* `controlled_runtime_loop_evidence`
* `first_governed_runtime_capability`
* `first_governed_runtime_capability_evidence`
* `runtime_state_transition_capability`
* `runtime_state_transition_capability_evidence`
* `fixed_user_mapping_foundation`
* `fixed_user_mapping_foundation_evidence`
* `bounded_privilege_transition_probe_contract`
* `bounded_privilege_transition_probe_evidence`
* `fixed_user_request_boundary_contract`
* `fixed_user_request_boundary_evidence`

`runtime_progression_stages` performs graph-level validation. It rejects direct and indirect cycles, duplicate identifiers and names, unknown references, forward prerequisites, proven stages with unproven mandatory prerequisites, backward or skipped transitions, unknown contract or validator authorities, and transitions with missing or multiple owners. The traversal is deterministic and contract order remains authoritative.

`memory_initialization_evidence_contract` validates the implemented memory proof specification. `memory_initialization_evidence` separately validates assembly region geometry, exact full-region zero fill, bounded 64-bit probe and restoration order, marker placement, terminal halt structure, and passing QEMU metadata/log alignment or an allowed local tooling blocker.

`runtime_progression_entry_contract` validates the internal calling convention, fixed bootstrap context, bounded Odin operation, marker ownership, exact return boundary, and preserved halt authority. `runtime_progression_evidence` separately validates source ordering, linked symbols, stage status, QEMU metadata/log agreement, and the terminal halt continuation. Only passing QEMU evidence can promote the implemented runtime stages to proven.

`controlled_runtime_loop_contract` validates the three-iteration state model, deterministic accumulator, marker order, exact statuses, transition ownership, and terminal continuation. `controlled_runtime_loop_evidence` separately validates volatile source operations, failure-before-success ordering, fixed marker bridges, linked symbols, retained ELF backward branch, terminal comparison, stage status, QEMU metadata/log agreement, and the unchanged halt path. Hosted QEMU evidence is required before `CONTROLLED_RUNTIME_LOOP` becomes proven.

`first_governed_runtime_capability` validates capability identity, fixed request and response geometry, stage-mask meaning, status values, marker boundaries, transition ownership, claim limits, and halt continuation. `first_governed_runtime_capability_evidence` separately validates top-down source ordering, request and response defense, explicit dispatch, response population and validation, success-marker exclusion from failure paths, fixed bridges, linked symbols and call edge, stage state, and QEMU metadata/log agreement. Hosted QEMU evidence is required before `FIRST_GOVERNED_RUNTIME_CAPABILITY` becomes proven.

`runtime_state_transition_capability` validates capability ID 2, fixed request,
response, and state geometry, the sole READY/0-to-ACTIVE/1 transition, status
stability, volatile-readback and rollback policy, marker ownership, claims, and
halt authority. `runtime_state_transition_capability_evidence` separately
validates explicit state initialization, overflow-safe request geometry,
direct dispatcher routing, volatile mutation/readback, response validation,
fixed bridges, focused ELF symbols and call edges, full QEMU marker order, and
the existing return-to-halt continuation. Hosted QEMU evidence is required for
phase acceptance.

`fixed_user_mapping_foundation` validates the authoritative fixed paging
geometry and permission policy. `fixed_user_mapping_foundation_evidence`
separately validates source ordering, table clearing, upper-level U/S, NX and
W^X, CR3 readback, fixed software walking, survival probes, ELF symbols and
geometry, absence of privilege-transition instructions, and full QEMU marker
agreement.

---

# 11. Evidence and Logs

Evidence files must resolve on disk when declared.

Current evidence outputs include:

* `artifacts/logs/odin-check.log`
* `artifacts/logs/odin-build.log`
* `artifacts/logs/cargo-check.log`
* `artifacts/logs/nm-kernel.log`

Missing evidence must fail closed unless explicitly governed.

---

# 12. Artifact Refresh Rules

Generated proof state changes must be reviewed separately from source changes when practical.

Normal flow:

1. Apply source, document, contract, or validator changes.
2. Run focused checks.
3. Commit source changes.
4. Run `scripts/verify.sh`.
5. Inspect generated artifact diffs.
6. Commit generated proof-state refresh separately if changed.

---

# 13. Fail-Closed Behavior

Validators must fail closed.

They must not pass because:

* a file is missing
* a tool did not run
* source text could not be loaded
* a generated report was absent
* a proof input was unavailable
* a diagnostic could not be produced

---

# 14. Determinism

Validators must be deterministic for the same repository state.

Validators must not depend on network access, hidden environment state, random ordering, or wall-clock time unless that value is explicit input.

---

# 15. Relationship to Other Governance Documents

`CONTRACTS.md` owns contract authority.

`GENERATED_ARTIFACTS.md` owns generated-file edit policy.

`CODING_STYLE.md` owns validator code shape.

`INVARIANTS.md` owns validation invariants.

`GOVERNANCE.md` owns conflict resolution.

---

# 16. CPU Extended-State Validation

`cpu_extended_state_initialization_contract` validates the authoritative
feature, control-register, x87, MXCSR, SIMD, marker, failure, and non-goal
policy. `cpu_extended_state_initialization_evidence` then validates source
ordering, ELF symbols and instructions, bounded probe geometry, AVX
prohibition, QEMU marker evidence, and halt convergence.

Source strings or generated reports alone cannot promote the runtime claim.
Hosted QEMU and verification evidence are required for phase acceptance.

---

# 17. Bounded Privilege-Transition Validation

`bounded_privilege_transition_probe_contract` validates contract/schema
geometry, fixed selectors, entry and return mechanisms, marker order, failure
statuses, claim boundary, and non-goals.

`bounded_privilege_transition_probe_evidence` validates source sequencing,
fixed mapping prerequisites, descriptor and stack ownership, linked symbols,
`iretq` and `int 0x81` paths, saved-frame/token checks, fixed continuation,
fault-to-halt convergence, QEMU metadata/log agreement, the unchanged Odin
capability suffix, and terminal halt preservation.

Marker strings alone are insufficient. Final acceptance requires hosted QEMU
evidence that the full ordered sequence executed.

---

# 18. Fixed User Request Boundary Validation

`fixed_user_request_boundary_contract` validates the exact 40-byte request,
48-byte response, fixed user spans, supervisor shadows, deterministic service,
copy sequence, clearing, marker order, statuses, and non-goals.

`fixed_user_request_boundary_evidence` separately validates Ring3 request
construction, frame and complete-span defense, exact copy-in/service/copy-out
and readback order, buffer zeroing, linked geometry, QEMU agreement, fixed
continuation, and failure exclusion.

Marker strings alone are insufficient. Final acceptance requires hosted QEMU
evidence that the complete boundary sequence executed while the accepted
privilege, capability, runtime-return, and halt validators remained green.

# 19. Bounded User Response Consumption Validation

The contract validator owns exact phase values, response and record geometry,
resume-frame policy, response checks, second-frame checks, record copy and
validation, clearing, phase reset, markers, statuses, and claim boundaries.

The evidence validator separately checks assembly order, linker assertions,
ELF symbols and operations, two transition and entry sites, QEMU metadata/log
agreement, exact marker multiplicity, failure exclusions, and terminal halt
convergence. Every diagnostic includes `reason` and `contract_field`.

# 20. Fixed User Runtime Status Validation

`fixed_user_runtime_status_service_contract` validates request ID `2`, request
and response geometry, snapshot fields, seven feature bits, service order,
digest policy, cleanup, markers, failures, claim boundary, and non-goals.

`fixed_user_runtime_status_service_evidence` validates one shared Odin
collector, the unchanged internal response, post-loop transaction order,
complete assembly formatting and validation, linked snapshot/shadow geometry,
Ring 3 comparisons, Ring 0 revalidation, XOR digest, cleanup, 41-marker
metadata/log agreement, failure exclusion, and halt preservation. Every
failure reports `reason` and `contract_field`.

The v0.8.7 CI correction makes Ring 3 ELF comparison extraction portable
across GNU and LLVM `objdump`. The generator bounds the consumer by ELF symbol
addresses, normalizes known equivalent comparison mnemonics, and reports
contract-offset coverage plus comparison, success-store, second-interrupt,
and `ud2` ordering. The validator still requires the complete comparison
threshold and rejects missing offsets, early stores, early or missing
`int 0x81`, and a missing fail-closed guard.

# 21. Release Bundle Validation

From a clean commit, run:

```bash
SOURCE_DATE_EPOCH="$(git log -1 --format=%ct HEAD)" scripts/build_release_candidate.sh \
  --version "$(cat release/version.txt)" \
  --output /tmp/kozo-release
```

The command verifies an archived copy of `HEAD`, requires 67 passing checks,
QEMU outcome `pass`, blocker `none`, and 54 markers, then validates the explicit
file manifest, metadata, legal files, checksums, archive listing, clean
extraction, and prohibited-file policy.

The ISO builder uses an explicit nonnegative integer `SOURCE_DATE_EPOCH`,
or the commit timestamp in a Git checkout. Callers that export source
without Git metadata must pass the epoch, as above. CI compares complete
installed ISOs from the release workspace and checkout before QEMU boot.
ELF and ISO byte identity is scoped to identical inputs and toolchain
versions, not different xorriso or Limine versions. CI reuses the static EFI
CD image from the digest-pinned Limine binary archive. Do not regenerate the
FAT image when comparing builds. The release archive is intentionally
run-specific: its manifest includes the original verification
record and tool logs, not normalized substitutes.

Validate the external outputs independently:

```bash
cd /tmp/kozo-release
shasum -a 256 -c SHA256SUMS
python3 -m json.tool release_metadata.json
tar -tf kozo-v1.4.0.tar.xz
```

Use `sha256sum -c` on hosts that do not provide `shasum`.

The same script accepts canonical `X.Y.Z-rc.N` candidate versions and canonical
`X.Y.Z` final versions. It has no publication interface and always records
`published: false` because publication occurs only after bundle acceptance.

---

# 22. Host Portability Validation

The bounded argument successor is validated within the existing registered
fixed-user status evidence check, preserving 67 aggregate checks. Historical
v0 contract tests remain intact. `tests.test_bounded_user_argument` validates
the successor schema, bridge, result validation, digest and cleanup mutations,
and compiles the actual Odin service into isolated host executables for
0, 1, 7, 65535, 65536 and UINT64_MAX. Constant-result and missing-range-guard
mutations must compile and then fail their executable assertions.
`tests/run_user_argument_controls.py --output <new-directory>` runs isolated
QEMU fixtures for alternate operands and corrupted protocol paths. Production
sources are never modified by these controls. The wire-2 baseline comprised
two sessions, four returns, and 52 ordered marker occurrences.

For wire 3 the marker sequence is unchanged, so it cannot prove the new
service. On a successful boot, `scripts/verify.sh` additionally runs
`tests/run_dependent_service_chain.py`: TCG execution breakpoints stop
before each CPL3 adapter and at each interrupt entry; QMP reads registers,
frames, wire slots, zeroed shadows, and the final coordinator. CI tests
rejected queries, a fourth interrupt, and both exception vectors in both
resumed phases. The two wire-version production pages have separate pins.

Hosted acceptance: CI `38791570613`, lint `38791570563`, portability
`38791570560`, proof commit `c8614e8`. All 1,300 Python tests passed on each
required host. Local isolated QEMU controls accepted operands 0 and 65535,
rejected 65536, result corruption, incomplete digest and incomplete cleanup,
and proved that a post-copy user-memory mutation cannot change the copied
operand. The downloaded CI ISO matched the runtime-lane ISO and booted through
both sessions. These are development artifacts; v1.1.0 remains immutable.

Host portability and guest runtime are separate validation contracts.

## 22.1 Build Contract

A development host may be `VALIDATED_BUILD` only after its required hosted job
passes the governed build/tooling contract. The contract covers, where
applicable:

* repository checkout and environment identification;
* required executable discovery and version reporting;
* task, schema, and JSON validation;
* the full Python test suite;
* all focused `KOZO-TRIAGE-001` object-output regressions;
* one real Odin object build through the canonical normalization helper;
* paths with spaces, stale-output rejection, and accepted exact, `.o`, and
  `.obj` forms;
* Odin and Rust build checks;
* release-helper syntax, release inventory, license, metadata, and
  prohibited-path policy;
* portable SHA-256 generation and validation; and
* shell and tool compatibility declared for that host.

The required runner generations are `ubuntu-24.04`, `windows-2025`, and
`macos-15`. Required cells use `fail-fast: false`. The Windows build contract
uses the Git Bash environment supplied by the hosted runner for KOZO's existing
Bash helpers; it does not claim native PowerShell or `cmd.exe` compatibility.

Each required host stages the portable release allowlist into a path containing
spaces, checks the exact staged inventory, writes and parses host-build
metadata, rejects prohibited paths, and validates SHA-256 checksums. Sources
under `artifacts/` are runtime-generated and therefore remain part of the
separate Linux runtime/release gate. The final `.tar.xz`, ISO, and kernel ELF
are not constructed by Windows or macOS Phase 0 build jobs; their host artifact
records `final_archive_contract: NOT_EXECUTED` rather than implying success.

The committed `HEAD` blobs are authoritative for governed release inputs. The
release packager materializes them with `git archive`; the portability contract
requires the checked-out `LICENSE`, `LICENSE-MIT`, and `LICENSE-APACHE` bytes to
match those blobs before staging. `.gitattributes` requires LF checkout bytes
for only those three legal inputs. Staging copies them unchanged, then compares
source and staged size, bytes, and SHA-256. It does not repair line endings.

After all required host jobs finish, a required aggregation job compares the
three governed records by repository-relative path, size, and SHA-256. Linux,
Windows, and macOS must agree before any host result can satisfy the complete
release-input portability gate. This is not a claim that generated archives,
ISO images, ELF files, or timestamped evidence are reproducible across hosts.

Required jobs produce a compact host-portability JSON artifact containing the
host, runner image, architecture, commit, tool versions, object-output form,
test counts, build result, and explicit runtime result. The artifact is
generated evidence, not compatibility authority.

Repository paths in portable diagnostics are derived from structured paths,
validated against the repository root, and serialized with POSIX separators.
Native paths remain in use for host filesystem access. Non-path diagnostic
content is not rewritten.

QEMU `serial_log_bytes` and `stderr_log_bytes` are raw file-byte counts. QEMU
captures serial and stderr as raw artifacts, while KOZO-generated textual
metadata, summaries, and deterministic test evidence use UTF-8 with LF line
endings. Binary artifacts and SHA-256 inputs remain byte-exact and are never
newline-normalized.

The host artifact is initialized before the full contract runs. It records
host, shell, workflow, run identity, Python, Odin, Rust, Cargo, Git, and the
current contract stage. A later failure replaces `PENDING` with `FAIL` while
retaining that environment evidence; `if: always()` uploads the artifact but
does not alter the required job result.

## 22.2 Runtime Contract

A successful build contract does not imply QEMU validation, ISO boot, or guest
runtime validation. A host may be `VALIDATED_RUNTIME` only when its separately
declared runtime job executes and passes.

Linux full verification remains the required guest-runtime authority and must
retain 67 checks with zero failures, QEMU outcome `pass`, blocker `none`, 54
ordered markers, and final marker `KOZO_RUNTIME_RETURN_OK`. Windows runtime is
`NOT_EXECUTED` until a governed Windows runtime job exists and passes. macOS
runtime is reported only from an actual governed runtime job.

The initial Phase 0 baseline used 41 markers; the v1.1.0 repeated-session
release used 52. Neither count is the current acceptance gate.

## 22.3 Observation Contract

Latest-runner or current-toolchain observation jobs are informational and
non-blocking. Their failures remain visible but do not change required
compatibility unless governance promotes that environment. A deterministic
required-cell failure must be preserved and triaged; it must not be skipped or
repeated until green.

---

# 23. Fixed User Execution Context Governance Validation

`fixed_user_execution_context_contract` is a direct governance validator for
ADR 0018 and
`contracts/fixed_user_execution_context_contract.v0.json`. It validates exact
context and result geometry, exclusive Ring 0 authority, opaque identity
rules, the legal lifecycle and failure-cleanup graph, clear-state readback,
fixed-source bindings, named failures, bounded result lifetime, two-transition
derivation, phase/count coupling, planned progression, marker preservation, and
ADR 0017 host requirements.

Focused fixtures cover malformed and missing contracts, unknown fields,
identity and reserved-state violations, illegal transitions, incomplete
cleanup, retained result authority, stale-result reuse, binding drift, phase
and count mismatch, a third transition, early continuation, evidence
overclaim, and weakened host coverage. The validator checks governance only;
it does not fabricate runtime symbols or evidence.

The focused runtime validator is `fixed_user_execution_context_evidence`. It
proves source and ELF placement, exact storage geometry and RW-NX policy,
lifecycle transitions, count/phase coupling, one result commit, cleanup
readback, failure exclusions, and Linux QEMU survival. It is exercised directly
and remains unregistered in `scripts/verify.sh`, preserving 67 governed checks.

# 24. Bounded Repeated User Session Validation

`bounded_repeated_user_session_contract` directly validates the exact two-call
composition, distinct identities, per-session budget, total count, coordinator
geometry, reset order, failure policy, occurrence-aware marker contract, and
non-goals. `bounded_repeated_user_session_evidence` correlates the Odin and
assembly source path with ELF placement and duplicate-preserving QEMU evidence.
Both remain unregistered.

QEMU evidence retains the ordered 52-entry occurrence list and per-name counts.
It rejects missing, interleaved, deduplicated, or third transaction blocks and
classifies whether failure occurred before, during, or between the two
sessions. Linux runtime acceptance still requires 67 checks, zero failures,
QEMU pass, blocker none, two completed sessions, and
`KOZO_RUNTIME_RETURN_OK` last.

## Phase 2 selector qualification

The [ADR 0034 receipts](adr/0034-two-images-one-kernel.md#qualification-receipts)
are separate from the 67 default checks. Each gate uses one observation
kernel across its own ISO set. Build and run on hosted QEMU 8.2.2, then
replay those same ISOs on QEMU 11.1.2; do not substitute a local rebuild.

| Selector | Runner (under `tests/`) | Required evidence |
| --- | --- | --- |
| `HANDOFF` | `run_phase2_handoff.py` | A/B and B/A swap module lengths and hashes. Missing, wrong-count, empty and oversized inputs stage no bytes. |
| `ADMISSION` | `run_phase2_admission.py` | Five ISOs test admission without execution, partial-load rollback, frame reuse and missing handoff. QMP must read zero across all seven frames. |
| `EXECUTION` | `run_phase2_execution.py` | Five ISOs: A/B, B/A, fault then B, rollback then B, missing handoff. Check the live mappings and generation order, then read all 3,584 physical arena qwords at halt through QMP. |

Run the oracle tests under both `python3 -m unittest` and
`python3 -O -m unittest`. Independently verify the unset hosted default
ELF SHA-256 (`3f4a0a043e1eebd89e8f1f21081b279065d4835cdb42da46c37e603541ffdb97`)
and its 4,096-byte `.user_probe_code` (`f0c3405f9a52d6a2cbcc5160d73f29f4d8fcecae3be0022b42441c0aca956b23`).

## Phase 3A selector qualification

Run `tests/run_phase3a_devices.py`, `tests/run_phase3a_surface.py` and
`tests/run_phase3a_interactive.py` for the three [ADR 0035 gates](adr/0035-owned-native-surface.md#qualification-receipts).
Replay each hosted QEMU 8.2.2 ISO unchanged on QEMU 11.1.2. Gate 1 checks
full-screen RGB values, keyboard delivery and timeout cleanup. Gate 2 checks
five paused rasters, rejected requests, separate write counters and physical
RAM readback. Gate 3 boots one ISO in both key orders per profile. Compare
all eight captures per boot against independent pixel predictions; verify
the two-byte drain, successor EMPTY, live stale denial and the 3,584-qword
arena sweep. At the clear stops check the backdrop and zero RAM; at halt
also check both device page tables are empty. Require unchanged unset pins
and the normal 54-marker boot independently of the observation receipts.

## Pinned Linux echo qualification

The [ADR 0036 receipts](adr/0036-static-linux-echo-profile.md#qualification-receipts)
separate admission and rollback, controlled syscall/fault probes, and the
unmodified echo differential. Run the exact ELF natively on hosted Ubuntu
in the same job as the two KOZO slot orders. Compare output bytes, exit
status and ordered post-execve results; normalize only the positive native
TID. Replay both hosted ISOs unchanged on QEMU 11.1.2 against that job's
native receipt. Inspect dirty captures before reclaim and physical zeroes
afterward. Verify the unset v1.4.2 ELF and probe-page pins separately.
