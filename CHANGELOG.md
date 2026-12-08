# Changelog

## v1.4.2

* [ADR 0033](docs/adr/0033-stateful-rust-client-lifetime.md) is accepted on
  main as an opt-in capability. A fixed-linked Rust client retains private
  state across two service calls. On exit or a recognized page fault, the
  kernel revokes its grant and clears all three mutable pages before Odin resumes.
* All six qualification cases passed on QEMU 8.2.2 and 11.1.2, including
  a supervisor-driven rejection test that made no service call or response
  write. The default boot does not launch this client; its kernel ELF and
  legacy user page still match the published v1.4.0 binaries.

## v1.4.1

* The initial Phase 1 observation build linked the Rust client and verified
  its code, private state, exchange, and stack mappings without launching
  the client. Lifecycle qualification followed in v1.4.2.

## Application documentation entry points

* Aligned the README and wiki release pointers with published v1.4.0 and
  the phase map. Distinguished today's fixed linked client from the future,
  ADR-gated application lifetime. No runtime or release change.

## Forward application planning

* Distinguish shipped v1.4.0 and post-release fixtures from future native
  clients, independent image launch, native GUI and workload-specific Linux
  ABI evidence. The two tracks converge only on an actual graphical binary.
  This planning change selects no architecture or release and changes no
  runtime, compatibility claim, contract, schema or validator.

## Post-v1.4.0 documentation reconciliation

* Clarified INVARIANTS §17 and SECURITY_MODEL §21: the six wire-v3 frames
  and separate timer completion have different flag and count rules, as
  already authorized by ADRs 0025 and 0027. Aligned the repeated-session,
  boot, validation, download and troubleshooting guides and indexed the four
  post-release fixtures. No new ADR or changes to the runtime, contracts,
  schemas, validators, or published package.

## v1.4.0 - 2026-12-05

**Status:** Runtime baseline: `3df51ec51ec917032e27b9f39c95619a66d1cde6`.

* Normal boot delivers one CPL3 timer interrupt after both wire-v3 sessions.
  The kernel and bootable ISO have whole-file reproducibility checks; the
  archive retains run-specific evidence. See the [v1.4.0 notes](docs/releases/v1.4.0.md)
  for qualification boundaries, tooling changes, and page-fault provenance.

## Post-session production timer

* ADR 0027 runs one timer window after the two wire-v3 sessions finalize.
  A separate completion validates and scrubs the stack capture before the
  kernel resumes its internal capabilities. No release version changes.

## Bounded CPL3 timer delivery

* ADR 0026 defines a fixture-only one-shot xAPIC interrupt returning to a
  fixed CPL3 canary. Production installs a fail-closed supervisor gate but
  does not arm a timer or change the v1.3.0 wire protocol.

## v1.3.0 - 2026-12-03

**Status:** Runtime baseline: `449473a82abad1cc942cd5f3a0b7b933508ef508`.

* Production wire version 3 adds a dependent configuration query to each
  bounded user session. A fixture-only page-fault path can return failure to
  the supervisor after verified cleanup. See [the release notes](docs/releases/v1.3.0.md).

## Bounded dependent service chain

* Each fixed Rust session uses the first service result to select one of two
  read-only Odin configuration values. Wire 3 permits exactly three interrupt
  entries per successful session and clears the retained transaction before reuse.
* The reviewed production-page pin is separate from wire 2. The published
  v1.2.0 release and the fixture-only exception boundary are unchanged.
* Branch qualification at `6fb5eff`: CI `47025514568`, lint `47025539686`,
  portability `47025561294`. Both registered QEMU profiles passed the chain
  and exception controls; the downloaded CI ISO passed independent replay.

## Bounded page-fault recovery

* ADR 0024 adds fixture-only supervisor failure return after verified
  page-fault cleanup. Every other page fault remains terminal under ADR 0023.
  This branch does not change the published v1.2.0 release.
* Branch CI `46946028027` and local QEMU 11.1.2 passed 21 page-fault
  executions and rejected a dual-site link. The 35 original controls, six
  terminal negatives and 52-marker normal boot passed unchanged.

## v1.2.0 - 2026-12-01

**Status:** Release qualification; not tagged or published.

* The fixed Ring 3 Rust program submits a bounded integer to the kernel and
  consumes the checked response. The two-session protocol remains bounded.
* A test fixture verifies return to supervisor control after one authorized
  invalid instruction. Production has no enabled fault RIP or fixture hook.
* Eligible user-mode general-protection and page faults clear fixed session
  state before terminal halt. No page is mapped and no instruction resumes.

## Bounded Ring 3 Exception Recovery - 2026-10-17

**Status:** Implemented and hosted accepted on main. Not released.

* Adopt ADR 0022 and reconcile exact fault-frame flags with hardware RF while
  preserving all int 0x81 checks. Distinguish verified rejection clearing from
  unsafe emergency halt; record the pre-existing generic #PF/#GP cleanup gap.
* Add one fixture-selected Rust UD2 boundary, linker-derived RIP, compiled
  stack input and staged supervisor recovery record. Normal runtime and
  published release version 1.1.0 remain unchanged.
* Preserve the first failed local fixture: a higher-half backing-symbol read
  caused supervisor #PF. Validate physical backing and use the existing fixed
  RX alias instead; no mapping is added or permission weakened.
* Hosted CI `39069425953` rejected QEMU 8.2.2's saved `0x2` fault frame under
  the original `0x10002`-only contract. Preserve that failure and amend ADR
  0022 and contract v0 revision 1 to enumerate both values without masking.
  QMP version and hardware-frame evidence must agree with the registered
  emulator profile; ordinary `int 0x81` frames remain exactly `0x2`.
* Safe rejections now clear and read back both complete user pages and all
  reusable supervisor session storage, including the fixture selector.
  The intentionally unsafe mapping still halts without a cleanup claim.
* Local preflight proves 1,346 Python tests, 67 governed checks, the normal
  52-marker QEMU path, and all 35 declared exception controls on QEMU 11.1.2.
* CI `39076469379`, lint `39076469371`, and portability `39076469433` pass.
  Fresh hosted QEMU 8.2.2 evidence proves all 35 controls, its registered
  saved `0x2` form, and complete safe-rejection cleanup. Downloaded checksums,
  primary outcomes, ELF, and packaged/runtime ISO identity validate. The
  failed runs `39069425953`, `39075279664`, and `39076027584` remain recorded
  as historical qualification evidence.

## First Bounded Rust Userspace Execution - 2026-10-15

**Status:** Implemented and hosted accepted on main. Not in published v1.1.0.

* Compile a separate pinned `no_std` Rust object for the fixed CPL3 page.
* Move request construction and full response consumption into Rust while
  retaining Odin arithmetic, exact frames and two sessions/four returns.
* Validate object closure, linked bytes, bounded stack use, and isolated
  negative QEMU controls without changing the 52-marker success sequence.
* Preserve historical assembly tests and all immutable published releases.
  No product version is advanced.
* Correct the Rust adapter ELF evidence to use bounded addresses rather than
  GNU/LLVM symbol-label selection, retaining exact call-target checks and
  recording the original failed hosted run `38805988627`.
* Correct relative control-fixture ISO paths at the subprocess boundary after
  run `38807624959` passed runtime packaging but rejected every control for a
  missing ISO. Keep all nine controls required and preserve failure evidence.
* CI `38809437466`, lint `38809437455`, and portability `38809437557`
  validate the implementation: 1,326 tests, 67/0 checks, nine guest controls,
  two sessions, four returns and 52 markers. Independently downloaded checksums,
  source/object/ELF evidence, ISO kernel contents and a fresh downloaded-ISO
  boot pass. Windows and macOS remain build-only validation environments.
* Preserve the failed proof snapshot `d84ecb1` in history; regenerate qualified
  proof in `e596e55` after an unchanged full verifier run outside the execution
  sandbox. No runtime rule, timeout, release, tag or hosted asset was changed.

## Bounded User Argument Service - 2026-10-15

**Status:** Implemented and hosted accepted on main; not in published v1.1.0.

* Added ADR 0020 and a versioned fixed argument protocol while preserving
  historical v0 contracts and published v1.1.0 assets.
* Added the Odin 0..65535 increment service, complete 96-byte response,
  independent Ring 3 result check, twelve-qword digest and full cleanup.
* Preserved two sessions, four returns and 52 ordered runtime occurrences.
* Migrated four incompatible Odin inline-assembly primitives into the existing
  NASM bridge with their original hardware operations and typed Odin wrappers.
* Added actual Odin executable mutation tests and isolated QEMU controls.
  No release version is advanced or future capability selected.
* CI `38791570613`, lint `38791570563`, and portability `38791570560`
  accepted implementation proof `c8614e8`. All 1,300 tests and 67 checks
  passed. Downloaded package checksums, ISO/runtime identity, JSON, ELF, and
  a fresh boot of the hosted ISO passed with two sessions and 52 markers.

## v1.1.0 - 2026-08-16

**Status:** Final feature release published and independently verified.

* Selected v1.1.0 instead of v1.0.2 because the accepted changes add runtime
  capability rather than a patch-only correction.
* Added the hosted-accepted Fixed User Execution Context with explicit
  lifecycle, opaque kernel identity, result evidence, and verified cleanup.
* Added exactly two sequential fixed user sessions, distinct identities,
  complete inter-session reset, and four total `int 0x81` returns.
* Increased ordered runtime marker occurrences from 41 to 52 without adding
  marker names; `KOZO_RUNTIME_RETURN_OK` remains final.
* Preserved 67 governed checks, Linux runtime validation, Windows and macOS
  build validation, and cross-host release-input identity.
* Published annotated tag `v1.1.0` at exact hosted-accepted commit
  `a5226635be46c687299028b5244f808da67c0984` as a final, non-draft,
  non-prerelease GitHub release with six assets.
* Verified every downloaded asset against its pre-upload SHA-256, passed the
  downloaded checksum manifest and JSON records, and booted the downloaded ISO
  through 52 ordered markers ending at `KOZO_RUNTIME_RETURN_OK`.

## Bounded repeated user session - 2026-08-15

**Status:** Implemented and hosted accepted on `main`; not published in
v1.0.1.

* Reused the accepted static Fixed User Execution Context for exactly two
  sequential fixed transactions with distinct kernel-owned opaque identities.
* Preserved the two-return per-session budget and added a bounded coordinator
  that requires two completed sessions and four total `int 0x81` returns.
* Added verified result, transaction-buffer, scratch, and user-stack reset
  between sessions and after session 2; stale state, a third session, or a
  fifth return fails closed.
* Preserved the unique marker catalog while repeating the 11-marker transaction
  block, increasing ordered occurrences from 41 to 52 with
  `KOZO_RUNTIME_RETURN_OK` still last.
* Added a contract, schema, duplicate-aware QEMU evidence, ELF reporting,
  focused unregistered validators, and regression tests while retaining 67
  governed checks.
* Hosted CI run `31899981058`, lint run `31899981084`, and portability run
  `31899981072` passed with 1,284 Python tests, 67 checks, QEMU pass, no
  blocker, 52 ordered markers, and all required host build contracts.
* Downloaded hosted evidence validated package checksums, JSON, the kernel ELF
  report, exact QEMU occurrence metadata, matching packaged/runtime ISO hashes,
  and cross-host release-input identity.
* Added no process, scheduler, allocator, public ABI, mapping, interrupt vector,
  release version, tag, or release behavior.

## Fixed user execution context implementation - 2026-08-12

**Status:** Implemented and hosted accepted on `main`; not published in
`v1.0.1`. Version and release authorization remain unchanged.

* Implemented the Fixed User Execution Context around the existing fixed
  Ring 3 transaction.
* Added one 128-byte context and one separate 32-byte non-authoritative result
  in supervisor RW-NX static storage.
* Enforced `UNINITIALIZED -> READY -> ACTIVE -> RETURNED -> CLEARED`, exact
  phase/count coupling for both existing `int 0x81` entries, one result commit,
  fail-closed cleanup, and clear-state readback.
* Added focused source and ELF evidence without registering a new governed
  check or changing the 41-marker taxonomy.
* Hosted CI run `31563696881`, lint run `31563696973`, and portability run
  `31563697127` accepted the implementation with 1,217 Python tests, 102
  focused tests, 67 governed checks, no failures, QEMU pass, blocker none, and
  all 41 markers through `KOZO_RUNTIME_RETURN_OK`.
* No process, scheduler, repeated session, public ABI, marker, or release
  behavior changed.
* The current published release remains immutable `v1.0.1`; no published
  release contains this implementation.

## Fixed user execution context prerequisites - 2026-08-11

**Status:** Governance prerequisites accepted. Runtime implementation, version
change, and release remain unauthorized.

* Adopted ADR 0018 with exclusive Ring 0 ownership of one fixed execution
  context and a non-pointer, non-PID opaque identity.
* Added an exact internal context/result contract and schema with a 128-byte
  mutable context, a separate 32-byte bounded result, fixed bindings, explicit
  lifecycle and cleanup edges, reserved-zero rules, and named failures.
* Derived the transition budget of two from the accepted request and response
  consumption returns and required both transaction phase and count to match.
* Added a direct governance validator and focused tests without registering a
  new runtime check or claiming runtime implementation.
* Preserved 67 governed checks, all 41 markers, ADR 0017 host evidence,
  release version 1.0.1, and immutable published releases.
* Hosted CI run `31475116760`, lint run `31475116763`, and portability run
  `31475116739` accepted the governance boundary on Linux, Windows, and macOS.

## Next capability definition - 2026-08-11

**Status:** Governance and planning after accepted Phase 0; not a product
release and not implementation authorization.

* Selected one Fixed User Execution Context as KOZO's next capability
  boundary.
* Defined one supervisor-only opaque identity and lifecycle around the
  accepted fixed mappings, Ring 3 transaction, and Ring 0 return.
* Deferred repeated sessions, processes, scheduling, dynamic memory, timers,
  loaders, general syscalls, and compatibility expansion.
* Required a context-ownership ADR and contract/evidence updates before any
  separately authorized implementation changes runtime state.
* Preserved release version 1.0.1, all 41 runtime markers, Phase 0 host
  evidence, and every immutable published release.
* Authorized no implementation, version change, or release.

## v1.1.0 Phase 0 - Cross-host portability matrix - 2026-08-08

**Status:** Repository governance and validation work after v1.0.1; not a new product release. Phase 0 is accepted, and `KOZO-TRIAGE-002` plus `KOZO-TRIAGE-003` are resolved on `main`.

### Phase 0 hosted acceptance

* Portability run `31458972010` passed the Linux, Windows, and macOS pinned
  build contracts and the required aggregate release-input identity gate.
* The three license inputs matched across hosts by path, size, and raw
  SHA-256; each staged copy matched its authoritative committed blob.
* CI run `31458972015` preserved 67 checks, no failures, QEMU pass, blocker
  none, and 41 markers; lint run `31458972013` passed.
* Linux is `VALIDATED_RUNTIME`; Windows and macOS are `VALIDATED_BUILD` with
  runtime `NOT_EXECUTED`.
* No runtime, release version, published tag, or hosted asset changed, and
  v1.1.0 capability work remains separately unauthorized.

### KOZO-TRIAGE-003 correction implementation

* Declared LF checkout policy only for `LICENSE`, `LICENSE-MIT`, and
  `LICENSE-APACHE` without changing their committed blob content.
* Established committed `HEAD` blobs as the host-contract source, rejected
  noncanonical or host-altered worktree bytes, and copied valid inputs without
  release-stage normalization.
* Added source/staged byte and SHA-256 validation plus a required cross-host
  path, size, and SHA-256 comparison job for all three pinned runners.
* Preserved raw hashing, the 49-entry path inventory, generated-asset
  reproducibility boundaries, runtime behavior, release version 1.0.1, and
  every immutable release record.
* Kept Phase 0 and v1.1.0 capability work blocked pending hosted matrix and
  aggregate-gate acceptance.

### Hosted correction result and new blocker

* Passed the required Linux, Windows, and macOS jobs in portability run
  `31291100568`; all hosts passed 34 Odin regressions, 1,117 Python tests, real
  Odin normalization, release inventory, metadata, and per-host checksums.
* Resolved `KOZO-TRIAGE-002` on `main` without skips, OS-specific expected
  values, changed raw QEMU byte semantics, or incomplete failure artifacts.
* Preserved CI run `31291100579` at 67 checks, no failures, QEMU pass, blocker
  none, 41 ordered markers, and final marker `KOZO_RUNTIME_RETURN_OK`; lint run
  `31291100569` also passed.
* Independent artifact comparison found that Windows staged `LICENSE`,
  `LICENSE-APACHE`, and `LICENSE-MIT` with CRLF bytes while Linux and macOS
  staged LF bytes, producing different SHA-256 values.
* Recorded that independently causal release-input defect as
  `KOZO-TRIAGE-003`. Phase 0 remains blocked, Windows is not promoted to
  `VALIDATED_BUILD`, and capability development remains unauthorized.
* Changed no runtime, ABI, contract, schema, marker, product version, or
  immutable release record.

### KOZO-TRIAGE-002 correction candidate

* Added structured repository-relative path serialization so portable
  diagnostics use POSIX separators while filesystem access retains native
  host paths and root escapes remain rejected.
* Kept QEMU log-size fields as raw artifact byte counts and made governed text
  producers emit deterministic UTF-8/LF bytes across LF, CRLF, and CR inputs.
* Captured host, runner, workflow, Python, Odin, Rust, Cargo, Git, shell, and
  contract-stage evidence before failure-prone build-contract work.
* Added focused path, text, raw-byte, SHA-256, and failed-evidence regressions;
  local discovery now passes 1,117 tests without skips or host-specific
  expectations.
* Preserved all pinned runners, Linux runtime depth, Windows Git Bash scope,
  release version 1.0.1, runtime behavior, contracts, schemas, and immutable
  releases.
* The same required hosted matrix passed and resolved this case. Phase 0 is
  nevertheless blocked by the separately recorded `KOZO-TRIAGE-003` finding.

* Added ADR 0017 and a host-portability invariant that treats local macOS as
  one validation environment rather than a reference platform.
* Defined separate build, guest-runtime, and future resource-scaling evidence
  classes with explicit compatibility promotion rules.
* Added a pinned `ubuntu-24.04`, `windows-2025`, and `macos-15` required build
  matrix plus a non-blocking latest-runner observation lane.
* Expanded the KOZO-TRIAGE-001 object-boundary regression to 34 focused cases,
  including exact, `.o`, `.obj`, stale-output, and path-with-spaces behavior.
* Added 39 portability-focused tests in total, moving full discovery from the
  accepted 1,058-test baseline to 1,097 tests without changing runtime code.
* Added a portable host-contract runner for task/schema checks, Python tests,
  real Odin object normalization, release inventory, and SHA-256 validation.
* Kept Linux QEMU runtime verification separate and unchanged; Windows runtime
  remains `NOT_EXECUTED` unless a future governed runtime job proves it.
* Ran the required hosted matrix in Actions run `31270131685`: Linux and macOS
  passed, while Windows failed 57 full-suite checks involving canonical path
  diagnostics and text-evidence byte accounting.
* Recorded the deterministic Windows result as `KOZO-TRIAGE-002` without
  skipping tests, narrowing the contract, or rerunning to obtain a green result.
* Preserved the separate Linux runtime gate in CI run `31270131715` with 67
  checks, no failures, QEMU pass, blocker none, and all 41 ordered markers.
* Changed no kernel, userspace runtime, ABI, contract, schema, release tag,
  hosted asset, or product version. The current published release is v1.0.1.

## v1.0.1 post-release observation - 2026-08-08

**Status:** Documentation-only observation on `main`; not a new product release.

* Revalidated the immutable v1.0.1 tag, notes, six hosted assets, checksums,
  metadata, and downloaded ISO.
* Reviewed all project-visible issues and all Actions runs after publication;
  no qualifying defect report or failed, cancelled, or timed-out run existed.
* Observed accepted `.obj` output from local Odin and successful canonical
  normalization; hosted Linux also passed with its recorded Odin nightly.
* Reproduced QEMU pass, blocker none, all 41 ordered markers, and final marker
  `KOZO_RUNTIME_RETURN_OK` from the hosted ISO.
* Created no new triage case, authorized no v1.0.2 preparation, and did not
  start v1.1.0 development.
* Changed no runtime, kernel, userspace, build tool, ABI, contract, schema,
  marker, tag, hosted note, asset, or product version.

## v1.0.1 - 2026-08-07

**Status:** Published as the immutable final GitHub patch release; hosted assets independently verified.

* Normalized Odin object output at the canonical build boundary when the
  compiler emits either the exact requested path, an appended `.o`, or the
  accepted legacy `.obj` form.
* Removed known stale candidates before compilation and rejected missing,
  ambiguous, non-regular, or symlink output instead of accepting uncertain
  build state.
* Added deterministic fake-compiler coverage for the accepted forms, compiler
  failure, missing and stale output, ambiguity, invalid output, and paths with
  spaces.
* Passed 1,058 Python tests and the governed 67-check, 41-marker QEMU
  verification locally and in hosted CI run `31143730244`; hosted lint run
  `31143730243` also passed.
* Advanced `release/version.txt` to `1.0.1` at the explicitly authorized patch
  release boundary and added scoped release notes and evidence.
* Required local and hosted release-bundle validation before creating the
  annotated tag or final GitHub release.
* Published annotated tag `v1.0.1` at hosted-accepted commit
  `02f1b0113458b988562b7e03362ec9ae716cebd0` after CI run `31223062540`
  and lint run `31223061928` passed.
* Published exactly six approved assets and independently verified their
  hosted sizes, SHA-256 values, metadata, checksum file, and downloaded ISO.
* Resolved `KOZO-TRIAGE-001` in v1.0.1 while retaining v1.0.0 and
  v1.0.0-rc.1 as unchanged immutable records.
* Changed no kernel, userspace runtime, ABI, contract, schema, marker, or
  immutable release record.

## Post-release issue triage - 2026-08-05

**Status:** Documentation-only triage on `main`; not a new product release.

* Reviewed all project-visible GitHub issues and post-publication Actions runs.
* Rechecked repository issue records, live source annotations, and post-tag
  changes without finding a user-filed defect report.
* Downloaded and validated all six immutable v1.0.0 assets and reproduced the
  accepted 41-marker result from the hosted ISO.
* Recorded `KOZO-TRIAGE-001` after current Odin changed suffixless object output
  to `.o`, reproduced the release-bundle failure against tagged v1.0.0 source,
  and classified it `BUILD_TOOLING`, `U2`, and `R3`.
* Authorized bounded v1.0.1 patch preparation for that case only; did not
  implement or publish the patch, and recorded no security-sensitive finding.
* Preserved the v1.0.0 and v1.0.0-rc.1 tags, notes, assets, runtime, ABI,
  contracts, schemas, marker order, and product version.

## Post-publication documentation audit - 2026-07-29

**Status:** Documentation-only alignment on `main`; not a new product release.

* Audited all eight wiki pages against the published v1.0.0 implementation.
* Routed users, maintainers, and engineers to separate entry paths.
* Put the hosted ISO first and documented checksum failure, portable QEMU
  resolution, the 41-marker result, and governed timeout behavior.
* Added safe-change, generated-file, immutable-release, and patch-release rules
  for maintainers.
* Added a top-down runtime sequence, source map, evidence model, and explicit
  architectural limits for engineers.
* Expanded troubleshooting for observed QEMU, Limine, xorriso, linker, Cargo,
  checksum, version, and tool-output behavior.
* Preserved the v1.0.0 and v1.0.0-rc.1 tags, hosted notes, hosted assets,
  runtime, ABI, contracts, schemas, marker order, and product version.

## v1.0.0 - 2026-07-29

**Status:** Published as the immutable final GitHub release; hosted assets independently verified.

* Finalized the accepted governed kernel foundation release scope.
* Preserved the accepted runtime behavior from `v1.0.0-rc.1`.
* Required 67 checks, QEMU pass, blocker none, and 41 ordered markers.
* Added final versioning, release notes, release evidence, licenses, and an
  explicit final bundle path.
* Extended the existing commit-bound packager to accept canonical final
  versions without adding a publication interface.
* Made hosted CI consume `release/version.txt` instead of hardcoding the RC
  version or archive name.
* Added no desktop, shell, scheduler, process model, general syscall layer,
  filesystem, driver stack, networking, compatibility, or production-desktop
  claim.
* Published no Rust crate.
* Retained the RC tag, notes, and assets unchanged.
* Changed no runtime, ABI, request, marker, mapping, capability, or halt
  behavior.
* Published annotated tag `v1.0.0` at accepted commit
  `1586089415a98a11d2024d606ce6301f568b7d6e`.
* Published six approved assets and independently verified their hosted sizes,
  SHA-256 values, metadata, and checksum file.
* Booted the downloaded hosted ISO through all 41 ordered markers.

## v1.0.0-rc.1 - 2026-07-28

**Status:** Published as an immutable GitHub prerelease; post-promotion verification complete.

* Completed the release checklist and confirmed one canonical candidate version.
* Added an explicit binary/evidence file manifest and one commit-bound dry-run release builder.
* Verified the required boot image, kernel ELF, generated evidence, documentation, and package metadata categories.
* Verified the repository MIT and Apache-2.0 legal files and the `core_service` MIT package selection.
* Generated and directly inspected a dry-run release bundle with internal and external SHA-256 checksums.
* Blocked force pushes to `main` and verified the live setting through REST and GraphQL.
* Added no review, required-check, administrator, conversation, deletion, ruleset, or other repository policy.
* Rebuilt and directly inspected the unpublished release-candidate dry-run bundle.
* Moved official checkout and artifact actions to Node 24 releases and authenticated Odin acquisition with the existing workflow token.
* Added scoped release notes and a release-candidate evidence summary.
* Normalized current Odin object output into one combined object for portable hosted linking.
* Ordered commit-bound packaging before the workspace-mutating boot preflight.
* Published the accepted annotated tag and six approved assets as a GitHub
  prerelease without rebuilding the candidate.
* Downloaded the hosted assets, validated every checksum and metadata record,
  and reproduced the complete 41-marker runtime sequence from the hosted ISO.
* Added the current prerelease status page and aligned user, maintainer,
  checklist, evidence, roadmap, and phase documentation.
* Clarified that bundled `published: false` metadata records the pre-promotion
  dry-run state while the GitHub prerelease is now published.
* Found no reproducible final-release blocker; final v1.0.0 still requires
  explicit authorization.
* Changed no runtime, ABI, request, marker, mapping, capability, or halt behavior.
* Did not create the final v1.0.0 release or claim production readiness.

## v0.8.9 - 2026-07-28

**Status:** Accepted by hosted CI with 67 checks, 0 failures, QEMU pass, blocker none, and 41 markers.

* Added a user and maintainer wiki under `docs/wiki`.
* Rewrote the project entry path around purpose, use, expected results, and current limits.
* Separated user, maintainer, and engineering documentation and added a plain-language terminology guide.
* Audited current, historical, duplicated, stale, and missing documentation.
* Validated documented commands and local links.
* Removed unnecessary comments and templated docstrings; no vague TODOs or commented-out code were present.
* Preserved short comments for hardware, ABI, security, fail-closed, compiler, and toolchain rules.
* Changed no runtime, ABI, request, marker, capability, mapping, or halt behavior.
* Did not claim complete release-candidate readiness.

## v0.8.8 - 2026-07-28

**Status:** Accepted by hosted CI with 67 checks, 0 failures, QEMU pass, blocker none, and 41 markers.

* Added `license = "MIT"` to `core_service`, selecting the MIT option provided by the KOZO repository license set.
* Matched the package metadata to the authoritative root `LICENSE-MIT` text and added the minimal repository cargo-deny policy required to allow that exact SPDX value.
* Removed the existing cargo-deny missing-license failure without a crate exception.
* Checked the package file list and retained the existing package identity, source layout, dependencies, and build behavior.
* Changed no runtime, kernel, ABI, syscall, Ring 3, capability, mapping, or halt behavior.
* Did not publish the package and did not claim complete v1.0.0 release readiness.

## v0.8.7 - 2026-07-27

**Status:** Implemented and validated locally; hosted CI acceptance pending.

* Exposed the existing deterministic runtime-status logic through the accepted fixed user boundary after the controlled loop.
* Added one fixed user request ID, one fixed 64-byte runtime-status snapshot, and one fixed 88-byte user response.
* Reused the same status source for the unchanged internal capability response and the user response.
* Reported only proven stage, loop, memory, and seven fixed feature values.
* Validated every response field in Ring 3 and Ring 0, validated the fixed XOR digest, and cleared all transaction and snapshot storage.
* Preserved the accepted request, copy, privilege, response-consumption, internal capability, runtime return, and terminal halt paths.
* Added no general dispatcher, public syscall ABI, arbitrary pointer, persistent userspace, compatibility, or production-readiness claim.
* Fixed portable Ring 3 comparison evidence across GNU and LLVM `objdump` output. The required comparison count and ordering checks remain unchanged.

## v0.8.6 - 2026-07-26

**Status:** Accepted by hosted CI with 65 checks and 0 failures.

* Added one sanitized return to a fixed Ring 3 response consumer and validated every fixed response field in CPL3.
* Added one fixed 48-byte response-consumption record and invoked the accepted `int 0x81` gate a second time.
* Validated the second saved CPL3 frame, revalidated the user-visible response in Ring 0, and copied and validated the consumption record.
* Cleared all response and record buffers, verified zero readback, and reset the kernel-owned transaction phase.
* Preserved paging, CPU state, privilege controls, both runtime capabilities, governed return, and terminal halt.
* Added no persistent Ring 3 runtime, general syscall ABI, arbitrary pointers, scheduling, compatibility, or production-readiness claim.

## v0.8.5 - 2026-07-26

**Status:** Accepted by hosted CI and direct artifact inspection with 63 checks and 0 failures.

* Added one exact 40-byte Ring3 request and 48-byte Ring0 response transaction through the existing fixed `int 0x81` boundary.
* Added complete-span and hardware-frame validation, supervisor-only copy-in and verification shadows, exact field validation, one deterministic fixed service, exact copy-out, readback validation, and verified buffer clearing.
* Added governed copy-in, service, copy-out, and boundary-completion markers while preserving the accepted fixed privilege transition, CPU-state gate, both Odin capabilities, runtime return, and terminal halt.
* Added contract, source, ELF, QEMU, failure-path, aggregation, and validator-coverage checks for the fixed boundary.
* Added no arbitrary pointer or length handling, general copy API, public syscall ABI, persistent userspace, process or isolation behavior, compatibility claim, or production-readiness claim.

## v0.8.4 - 2026-07-26

**Status:** Implemented and locally evidenced; hosted CI pending.

* Added one fixed `iretq` transition from Ring 0 to a contract-owned Ring 3 probe and one governed `int 0x81` return.
* Added fixed GDT, TSS, IDT, lower-privilege stack, privilege-return stack, and double-fault stack geometry with structural and ELF validation.
* Validated CPL 3 through the saved hardware frame, completed one fixed stack/token probe, restored the fixed Ring 0 continuation, and preserved the existing Odin capability suffix.
* Preserved the CPU-state gate, fixed user mappings, both governed runtime capabilities, exact runtime return, and terminal halt path.
* Added no general userspace, process, scheduler, public syscall ABI, isolation, exception-recovery, compatibility, or production-readiness claim.

## v0.8.3 - 2026-07-26

* Established KOZO-owned fixed four-level page tables and preserved required kernel mappings as supervisor-only.
* Added one user read-only executable code page, one user writable non-executable data page, and one user writable non-executable stack page.
* Propagated U/S through every user translation level, enforced W^X, activated and verified the governed CR3 root, and completed bounded mapping survival checks.
* Preserved CPU-state initialization, both governed capabilities, runtime return, and the terminal halt path.
* Added no Ring 3, GDT, TSS, IDT, syscall-MSR, scheduler, process, general-VM, allocator, compatibility, or production-readiness claim.

## v0.8.2 - 2026-07-25

**Status:** Implemented and locally evidenced; hosted CI acceptance pending.

* Added capability ID 2 for one bounded runtime-state transition.
* Added fixed 32-byte request, 48-byte response, and 16-byte boot-owned state structures.
* Validated expected state, requested state, generation, flags, reserved fields, pointer geometry, and non-overlap before mutation.
* Transitioned the boot-owned state from `READY/0` to `ACTIVE/1` and validated the mutation through volatile readback.
* Restored the prior state and generation on readback failure and excluded success markers from failure paths.
* Preserved capability ID 1, CPU-state initialization, the controlled loop, governed return, and terminal halt behavior.
* Added no arbitrary-write, concurrency, userspace, authorization, compatibility, or production-readiness claim.

## v0.8.1 - 2026-07-25

**Status:** Accepted by hosted CI with 55 checks and 0 failures.

* Detected the required FPU, FXSR, SSE, and SSE2 capabilities before Odin entry.
* Configured and read back the governed CR0 and CR4 extended-state controls while preserving unrelated bits.
* Initialized x87 state and MXCSR and validated their expected control values.
* Executed and validated one bounded SSE2 survival probe, then cleared its output and register state.
* Kept `CR4.OSXSAVE` clear and added source and ELF validation that rejects AVX, YMM, ZMM, and `xsetbv` use in the governed pre-Odin path.
* Required CPU-state and SIMD evidence before `KOZO_RUNTIME_PROGRESS_ENTRY`.
* Preserved the controlled runtime loop, first capability, exact return path, and terminal halt loop.
* Added no scheduler, userspace, exception recovery, extended-state context switching, compatibility, or production-readiness claim.

## v0.8.0 - 2026-07-23

**Status:** Accepted by hosted CI.

* Implemented the versioned internal `RUNTIME_STATUS_QUERY` request and fixed-size response in Odin.
* Added explicit request, response, dispatch, handler, stage-mask, ELF-symbol, marker-order, and halt-continuation validation.
* Added one bounded capability dispatcher and one runtime status handler without allocation, registration, discovery, or variable-length input.
* Emitted `KOZO_CAPABILITY_DISPATCH_ENTER`, `KOZO_RUNTIME_STATUS_QUERY_OK`, and `KOZO_FIRST_CAPABILITY_OK` only from the executed Odin path through fixed assembly bridges.
* Diagnosed the first hosted attempt as an unsupported `xorps` instruction generated by aggregate response initialization before capability dispatch.
* Replaced aggregate response initialization with explicit scalar stores, retained strict request/response validation, and hardened overlap checks against end-address overflow.
* Added configurable QEMU discovery through `KOZO_QEMU_BIN`, `PATH`, and a platform package-manager prefix while preserving the governed missing-tool blocker.
* Added `MEMORY_INITIALIZATION_EVIDENCE_INVALID` to every `latest_verify` verification-code enum and regression coverage for aggregate report serialization.
* Hosted CI accepted the corrected complete ordered capability suffix and passing capability evidence.
* Recorded hosted CI acceptance of the v0.7.5 controlled runtime loop and later accepted the corrected first governed capability through hosted CI.
* Preserved the controlled return and assembly halt path.
* Added no userspace, scheduler, allocator, interrupt, ABI, syscall, compatibility, isolation, or production-readiness claim.

## v0.7.5 - 2026-07-23

**Status:** Implemented locally; hosted CI evidence pending.

* Added `contracts/controlled_runtime_loop_contract.v0.json` as the authority for a bounded three-iteration Odin runtime loop.
* Added static volatile loop state, deterministic `1 + 2 + 3 = 6` accumulation, exact failure statuses, and runtime-owned entry, iteration, and exit markers.
* Extended kernel ELF reporting and validation to require linked loop symbols, a retained backward branch, and a terminal comparison.
* Preserved the exact-success assembly continuation and the existing non-fallthrough `cli`/`hlt` loop.
* Marked `CONTROLLED_RUNTIME_LOOP` implemented pending hosted CI evidence; `FIRST_GOVERNED_RUNTIME_CAPABILITY` remains planned.
* Added no scheduler, interrupts, userspace, allocator, process, VFS, file descriptor, compatibility, or production-readiness claim.
* ABI contracts and syscall behavior are unchanged.

## v0.7.45 - 2026-07-15

**Status:** Accepted by hosted CI marker and validator evidence.

### Added

* Added an explicit System V AMD64 assembly-to-Odin boundary after `KOZO_MEMORY_INIT_OK`, with a versioned fixed-width bootstrap context and disabled red-zone code generation.
* Added a bounded Odin runtime-state write/read/restore probe and Odin-owned `KOZO_RUNTIME_INIT_OK` emission through a fixed assembly serial bridge.
* Made the state probe use volatile loads and stores so the linked kernel retains the sentinel write, readback, zero restoration, and restored-value check.
* Added `runtime_progression_evidence` validation for source ordering, context layout, linked symbols, marker evidence, stage status, exact return status, and terminal halt preservation.

### Changed

* Extended the governed marker sequence through `KOZO_RUNTIME_PROGRESS_ENTRY`, `KOZO_RUNTIME_INIT_OK`, and `KOZO_RUNTIME_RETURN_OK`.
* Marked `RUNTIME_PROGRESSION_ENTRY` and `RUNTIME_INITIALIZATION_EVIDENCE` proven after hosted CI run `29459278491` captured the exact nine-marker sequence and passed `runtime_progression_evidence`; `CONTROLLED_RUNTIME_LOOP` remains planned.

### Notes

* v0.7.4 memory evidence is accepted by the CI validator gate; manual artifact inspection was not completed.
* ABI and syscall behavior are unchanged. This change adds no allocator, paging, interrupts, scheduler, userspace, hardware syscall boundary, compatibility, or production-readiness claim.

## v0.7.4 - 2026-07-15

**Status:** Accepted by CI validator gate; manual artifact inspection not completed.

### Added

* Added the static `boot_memory_region` through `boot_memory_region_end` `.bss` region with exact 4096-byte size and alignment.
* Explicitly zeroed the full region, performed the bounded 64-bit sentinel write/read/compare/restore probe, and emitted `KOZO_MEMORY_INIT_OK` only on success.
* Added `memory_initialization_evidence` validation for source and ELF-reported region geometry, zero-fill coverage, probe ordering, marker ordering, halt preservation, and QEMU evidence alignment.

### Changed

* Extended the governed QEMU marker sequence through `KOZO_MEMORY_INIT_OK` and added `memory_marker_not_emitted` as the exact preceding-evidence blocker.
* Marked `MEMORY_INITIALIZATION_EVIDENCE` proven while leaving `RUNTIME_PROGRESSION_ENTRY` planned and preserving the halt loop.

### Notes

* ABI and syscall behavior are unchanged.
* This change does not add physical memory discovery, paging, virtual memory management, an allocator, a heap, Odin runtime initialization, progression entry, interrupts, scheduling, userspace, compatibility, or production readiness.

## v0.7.3 - 2026-07-15

**Status:** Memory evidence contract hardening.

### Changed

* Hardened `contracts/memory_initialization_evidence_contract.v0.json` with an exact future static region, size, alignment, ownership, lifetime, initialization operation, write/read survival probe, and marker placement.
* Extended `memory_initialization_evidence_contract` validation and focused negative coverage for region geometry, initialization completeness, probe bounds and ordering, and pre-halt marker placement.
* Aligned runtime evidence, contract, validation, audit, phase, roadmap, and task-state documentation with the implementation-ready planning boundary.

### Notes

* `KOZO_MEMORY_INIT_OK` remains reserved and un-emitted; memory initialization remains planned rather than proven.
* This change does not alter runtime behavior, boot assembly, ABI contracts, syscall behavior, linker layout, QEMU smoke behavior, stack evidence, or the authoritative halt loop.
* This change does not add physical memory discovery, paging, virtual memory management, allocator or heap behavior, Odin runtime execution, interrupts, scheduler behavior, userspace execution, compatibility claims, or production-readiness claims.

## v0.7.2 - 2026-07-15

**Status:** Runtime progression model reconciliation.

### Changed

* Reordered the authoritative runtime progression model to `BOOT_SMOKE`, `STACK_INITIALIZATION_EVIDENCE`, `MEMORY_INITIALIZATION_EVIDENCE`, `RUNTIME_PROGRESSION_ENTRY`, `RUNTIME_INITIALIZATION_EVIDENCE`, `CONTROLLED_RUNTIME_LOOP`, `FIRST_GOVERNED_RUNTIME_CAPABILITY`, and `USERSPACE_PLANNING`.
* Removed the circular dependency between progression entry, stack evidence, and memory evidence.
* Added deterministic graph-level validation for cycles, prerequisite monotonicity, stage status, forward-only transitions, mandatory-stage skips, known authorities, and single transition ownership.
* Aligned progression contracts, planning documents, audit state, release target numbering, and task identity with the reconciled model.

### Notes

* `STACK_INITIALIZATION_EVIDENCE` remains proven; `MEMORY_INITIALIZATION_EVIDENCE` and `RUNTIME_PROGRESSION_ENTRY` remain planned.
* This change does not alter runtime behavior, ABI contracts, syscall behavior, linker layout, QEMU marker behavior, or the authoritative halt loop.
* This change does not add paging, allocator behavior, Odin runtime execution, interrupts, scheduler behavior, userspace execution, compatibility claims, or production-readiness claims.

## v0.7.1 - 2026-06-26

**Status:** Memory initialization evidence planning.

### Added

* Added `contracts/memory_initialization_evidence_contract.v0.json` and `schemas/memory_initialization_evidence_contract.schema.json` to define future memory proof requirements.
* Added `harness/memory_initialization_evidence_contract.py` and `memory_initialization_evidence_contract` validation with focused negative tests.
* Reserved `KOZO_MEMORY_INIT_OK` as future memory evidence without emitting or claiming it.

### Changed

* Aligned runtime progression contracts and planning docs so `MEMORY_INITIALIZATION_EVIDENCE` references the memory evidence contract.

### Notes

* This change does not alter runtime behavior, ABI contracts, syscall behavior, linker layout, QEMU smoke behavior, halt behavior, stack evidence behavior, compatibility claims, or production-readiness claims.

## v0.7.0 - 2026-06-21

**Status:** Stack initialization evidence.

### Added

* Implemented a controlled static boot stack in the assembly entry path and set `rsp` before stack evidence emission.
* Emitted `KOZO_STACK_INIT_OK` from runtime code after the existing QEMU serial smoke marker sequence.
* Added `stack_initialization_evidence` validation with focused negative tests.

### Changed

* Extended the governed runtime evidence taxonomy so the complete QEMU smoke sequence now ends with `KOZO_STACK_INIT_OK`.
* Updated runtime progression contracts so `STACK_INITIALIZATION_EVIDENCE` is proven while later memory, runtime, scheduler, userspace, and capability stages remain planned.

### Notes

* This change does not alter ABI contracts, syscall behavior, linker layout, QEMU invocation behavior, or runtime halt behavior.
* This change does not add memory initialization, Odin runtime execution, interrupt handling, scheduler behavior, userspace execution, process model behavior, VFS behavior, device driver behavior, compatibility claims, or production-readiness claims.

## v0.6.7 - 2026-06-21

**Status:** Stack initialization evidence planning.

### Added

* Added `contracts/stack_initialization_evidence_contract.v0.json` and `schemas/stack_initialization_evidence_contract.schema.json` to define future stack proof requirements.
* Added `harness/stack_initialization_evidence_contract.py` and `stack_initialization_evidence_contract` validation with focused negative tests.

### Changed

* Updated runtime progression contracts and planning documents so `STACK_INITIALIZATION_EVIDENCE` references the stack initialization evidence contract as its authority.
* Reserved `KOZO_STACK_INIT_OK` as future evidence only; it is not emitted or claimed.

### Notes

* This change does not alter runtime behavior, boot assembly behavior, halt behavior, ABI contracts, syscall behavior, linker layout, QEMU smoke evidence, or marker semantics.
* This change does not add stack setup, memory initialization, Odin runtime execution, interrupt handling, scheduler behavior, userspace execution, process behavior, VFS behavior, device driver behavior, compatibility claims, or production-readiness claims.

## v0.6.6 - 2026-06-21

**Status:** Runtime progression stages contract.

### Added

* Added `contracts/runtime_progression_stages.v0.json` and `schemas/runtime_progression_stages.schema.json` as the canonical future runtime progression stage model.
* Added `harness/runtime_progression_stages.py` and `runtime_progression_stages` validation with focused negative tests.

### Changed

* Updated planning, runtime evidence, boot, contract, validation, audit, changelog, and task-state records to reference the stage contract as authoritative.

### Notes

* This change does not alter runtime behavior, halt behavior, ABI contracts, syscall behavior, linker layout, QEMU smoke behavior, or runtime progression behavior.
* This change does not add stack initialization, memory initialization, Odin runtime execution, interrupt handling, scheduler behavior, userspace execution, process model behavior, VFS behavior, device driver behavior, compatibility claims, or production-readiness claims.

## v0.6.5 - 2026-06-21

**Status:** Runtime evidence taxonomy centralization.

### Changed

* Added `contracts/runtime_evidence_taxonomy.v0.json` and `schemas/runtime_evidence_taxonomy.schema.json` as the governed QEMU serial smoke marker, outcome, blocker, pass-condition, blocked-condition, and non-goal vocabulary.
* Added `harness/runtime_evidence_taxonomy.py` and `runtime_evidence_taxonomy` validation with focused negative tests.
* Migrated QEMU smoke and boot blocker validators to consume taxonomy helper functions for marker order, expected smoke marker, outcome names, and blocker allowlists.
* Updated governance, validation, runtime evidence, boot blocker, audit, phase, roadmap, changelog, and task-state records.

### Notes

* This preserves marker strings, marker order, and QEMU smoke pass criteria.
* This change does not alter runtime behavior, ABI contracts, syscall behavior, linker layout, QEMU smoke behavior, marker emission, runtime halt behavior, or runtime progression contracts.
* This change does not add compatibility claims or production-readiness claims.

## v0.6.4 - 2026-06-21

**Status:** Code structure remediation.

### Changed

* Added a v0.6.4 structural remediation section to `docs/CODEBASE_AUDIT.md`.
* Removed two tracked zero-byte, unreferenced generator stubs: `harness/schema_gen.py` and `harness/schema_gen_agent_context.py`.
* Recorded oversized-file, shim, stale-code, and deferred cleanup decisions before runtime progression behavior work.

### Notes

* This change is structural cleanup only.
* This change preserves behavior and does not alter runtime behavior, ABI contracts, syscall behavior, linker layout, QEMU smoke behavior, marker semantics, runtime halt behavior, or runtime progression contracts.
* This change does not add compatibility claims or production-readiness claims.

## v0.6.3 - 2026-06-21

**Status:** Runtime progression entry design.

### Added

* Added `contracts/runtime_progression_entry_contract.v0.json` as the governed source for future runtime progression entry marker planning.
* Added a schema-backed `runtime_progression_entry_contract` loader, validator, focused negative tests, and validator coverage metadata.

### Changed

* Updated runtime, release evidence, contract, validation, phase map, and roadmap docs to reserve `KOZO_RUNTIME_PROGRESS_ENTRY` as future work without emitting it or treating it as evidence.

### Notes

* This change does not alter runtime behavior, ABI contracts, syscall behavior, linker layout, QEMU smoke evidence, or marker semantics.
* This change does not remove, replace, bypass, or jump around the governed halt loop.
* This change does not add stack initialization, memory initialization, Odin runtime execution, userspace execution, scheduler behavior, process model behavior, VFS behavior, device driver behavior, Linux compatibility, POSIX compatibility, or production readiness.

## v0.6.2 - 2026-06-21

**Status:** Runtime progression contract planning.

### Added

* Added `contracts/runtime_progression_contract.v0.json` as the governed source for future halt-to-runtime transition planning.
* Added a schema-backed `runtime_progression_contract` loader, validator, focused negative tests, and validator coverage metadata.

### Changed

* Updated runtime, release evidence, contract, validation, phase map, and roadmap docs to state that the v0.6.0 halt loop remains authoritative until runtime progression evidence is separately added and validated.

### Notes

* This change does not alter runtime behavior, ABI contracts, syscall behavior, linker layout, or QEMU smoke evidence.
* This change does not remove, replace, bypass, or jump around the governed halt loop.
* This change does not claim Odin runtime execution, memory manager behavior, interrupt handling, userspace execution, scheduler behavior, process model behavior, VFS behavior, device driver behavior, Linux compatibility, POSIX compatibility, or production readiness.

## v0.6.0 - 2026-06-21

**Status:** Runtime logic baseline.

### Added

* Added `contracts/runtime_halt_contract.v0.json` as the governed source for post-smoke terminal behavior.
* Added a schema-backed `runtime_halt_contract` loader, validator, focused negative tests, and marker-level coverage metadata.

### Changed

* Updated `_start` in `kernel/arch/x86_64/boot.asm` so the assembly path enters a deterministic `cli`/`hlt` loop immediately after emitting `KOZO_BOOT_SMOKE_OK`.
* Updated runtime, contract, validation, release evidence, phase map, and roadmap docs to record the post-smoke terminal behavior boundary.

### Notes

* This change does not alter ABI contracts or syscall behavior.
* This change does not claim hardware trap execution, interrupt handling, scheduler behavior, userspace execution, process model behavior, VFS behavior, file descriptor behavior, Linux compatibility, POSIX compatibility, or production readiness.

## v0.5.4 - 2026-06-21

**Status:** QEMU serial smoke evidence promotion.

### Changed

* Promoted CI-proven QEMU serial smoke evidence after CI run `27894312430` captured the full ordered marker sequence ending in `KOZO_BOOT_SMOKE_OK`.
* Realigned stale boot image skeleton and boot tooling validators so `outcome: pass` with `blocker_category: none` is accepted after QEMU serial smoke evidence passes.
* Updated boot, runtime evidence, release evidence, checklist, required checks, phase map, roadmap, and audit docs to remove obsolete active-blocker wording.

### Notes

* This change does not alter runtime behavior, ABI contracts, syscall behavior, linker layout, or marker semantics.
* This change promotes only narrow QEMU serial smoke evidence.
* This change does not claim hardware trap execution, Linux compatibility, POSIX compatibility, userspace execution, process model behavior, VFS behavior, scheduler maturity, file descriptor behavior, or production readiness.

## v0.5.2 - 2026-06-21

**Status:** CI evidence access hardening.

### Added

* Added `scripts/ci_evidence_summary.sh` as a local evidence reader for verification, QEMU smoke, serial/stderr log tails, and boot blocker summaries.
* Added a full-CI `if: always()` evidence summary step so failed GitHub Actions runs print first-level smoke diagnostics into the visible job log.

### Changed

* Updated release, runtime evidence, required checks, roadmap, phase map, and audit documents to state that authenticated artifact downloads are useful but not required for first-level CI failure triage.
* Preserved CI artifact upload for verification, QEMU smoke, boot blocker, and kernel ELF evidence.

### Notes

* This change does not alter runtime behavior, ABI contracts, syscall behavior, linker layout, QEMU marker semantics, or validator semantics.
* This change does not claim QEMU boot, hardware trap execution, Linux compatibility, POSIX compatibility, userspace execution, process model behavior, VFS behavior, scheduler maturity, file descriptor behavior, or production readiness.

## v0.5.1 - 2026-06-21

**Status:** Governance planning alignment.

### Changed

* Validated the pushed v0.5.0 state before further runtime work: local verification passes, but the latest pushed CI run for `14fb015` failed in `scripts/verify.sh`.
* Aligned `docs/PHASEMAP.md`, `docs/ROADMAP.md`, boot blocker docs, runtime evidence docs, release evidence docs, and audit notes with the current evidence boundary.
* Replaced the stale v0.5.1 ABI/syscall maturity plan with a governance planning alignment phase and made the next runtime phase depend on CI artifact inspection.
* Recorded that QEMU serial smoke evidence is not promoted until CI proves the full ordered marker sequence.

### Notes

* This change does not alter runtime behavior, ABI contracts, syscall behavior, linker layout, QEMU smoke behavior, or validator semantics.
* This change does not claim QEMU boot, hardware trap execution, Linux compatibility, POSIX compatibility, userspace execution, process model behavior, VFS behavior, scheduler maturity, file descriptor behavior, or production readiness.

## v0.5.0 - 2026-06-21

**Status:** Boot smoke marker emission.

### Changed

* Updated `_start` in `kernel/arch/x86_64/boot.asm` to emit `KOZO_BOOT_SMOKE_OK` immediately after `KOZO_EARLY_2_SERIAL_INIT_OK` through the same proven assembly COM1 path.
* Updated QEMU smoke validation so passing evidence requires the full ordered marker sequence: `KOZO_EARLY_0_ENTRY`, `KOZO_EARLY_1_SERIAL_INIT_START`, `KOZO_EARLY_2_SERIAL_INIT_OK`, and `KOZO_BOOT_SMOKE_OK`.
* Updated boot, runtime evidence, release evidence, checklist, required checks, phase map, and roadmap docs for the v0.5.0 marker-emission boundary.

### Notes

* Local verification still records the local tooling blocker when Limine/xorriso ISO tooling is unavailable.
* Passing QEMU serial smoke evidence is not claimed unless CI or local QEMU smoke metadata validates passing evidence and captured serial output contains the full ordered marker sequence.
* The v0.5.0 marker does not prove Odin runtime execution, stack setup, memory initialization, syscall dispatch, hardware trap execution, or broader boot lifecycle behavior.
* This change does not alter ABI contracts or syscall behavior.
* This change does not claim hardware trap execution, Linux compatibility, POSIX compatibility, userspace execution, process model behavior, VFS behavior, scheduler maturity, file descriptor behavior, or production readiness.

## v0.4.96 - 2026-06-20

**Status:** Smoke evidence observability.

### Added

* Added deterministic QEMU smoke summary generation at `artifacts/runtime/qemu_smoke.summary.txt`.
* Added QEMU smoke validation coverage so the summary must match metadata, name the current blocker, name the expected marker, and reference the underlying logs and blocker report.
* Added CI artifact upload coverage for the QEMU smoke summary.

### Changed

* Updated boot, runtime evidence, release evidence, required checks, phase map, and roadmap docs to describe the summary as a non-authoritative reviewer convenience artifact.

### Notes

* This change does not alter runtime behavior.
* This change does not alter ABI contracts or syscall behavior.
* This change does not alter linker layout or QEMU smoke marker semantics.
* This change does not attempt `KOZO_BOOT_SMOKE_OK` emission.
* This change does not claim QEMU boot, hardware trap execution, Linux compatibility, POSIX compatibility, userspace execution, process model behavior, VFS behavior, scheduler maturity, ELF loading, file descriptor behavior, or production readiness.

## v0.4.95 - 2026-06-20

**Status:** Code quality and style audit.

### Added

* Added a v0.4.95 audit section to `docs/CODEBASE_AUDIT.md` covering stale-code, dead-code, brittle-function, god-file, duplicated-logic, and coding-style risks before v0.5.0.
* Recorded the current CI evidence boundary: kernel entry and early serial initialization markers are present, while `KOZO_BOOT_SMOKE_OK` is absent and the exact blocker is `marker_not_emitted`.

### Changed

* Updated `docs/PHASEMAP.md` and `docs/ROADMAP.md` so v0.4.95 is the code quality audit checkpoint and v0.5.0 remains the next runtime phase: Fix Boot Smoke Marker Emission.

### Notes

* No safe cleanup was applied in this phase.
* This change does not alter runtime behavior.
* This change does not alter ABI contracts or syscall behavior.
* This change does not alter linker layout or QEMU smoke marker semantics.
* This change does not attempt `KOZO_BOOT_SMOKE_OK` emission.
* This change does not claim QEMU boot, hardware trap execution, Linux compatibility, POSIX compatibility, userspace execution, process model behavior, VFS behavior, scheduler maturity, file descriptor behavior, or production readiness.

## v0.4.9 - 2026-06-20

**Status:** Early serial initialization.

### Changed

* Updated `_start` in `kernel/arch/x86_64/boot.asm` to emit `KOZO_EARLY_1_SERIAL_INIT_START`, perform minimal COM1 initialization in assembly, and emit `KOZO_EARLY_2_SERIAL_INIT_OK` before stack setup or Odin calls.
* Refactored the assembly COM1 setup and marker write sequence behind local NASM macros so `_start` reads as the ordered boot evidence path.
* Updated QEMU smoke blocker classification and focused tests so serial-init-start-only evidence remains `serial_not_initialized`, while `KOZO_EARLY_2_SERIAL_INIT_OK` without `KOZO_BOOT_SMOKE_OK` advances to `marker_not_emitted`.
* Updated boot, runtime evidence, release evidence, phase map, and roadmap docs for the early serial initialization evidence boundary.

### Notes

* The latest inspected v0.4.8 CI artifact captured `KOZO_EARLY_0_ENTRY`, proving kernel entry handoff, but did not capture `KOZO_EARLY_2_SERIAL_INIT_OK`.
* This phase adds assembly-level early serial initialization markers; it does not claim serial initialization until CI QEMU serial output captures `KOZO_EARLY_2_SERIAL_INIT_OK`.
* This change does not claim QEMU boot unless `KOZO_BOOT_SMOKE_OK` appears in captured QEMU serial output.
* This change does not claim hardware trap execution.
* This change does not alter ABI contracts or syscall behavior.
* This change does not claim Linux compatibility, POSIX compatibility, userspace execution, process model behavior, VFS behavior, scheduler maturity, file descriptor behavior, or production readiness.

## v0.4.8 - 2026-06-20

**Status:** Kernel entry handoff.

### Changed

* Updated `_start` in `kernel/arch/x86_64/boot.asm` to emit `KOZO_EARLY_0_ENTRY` directly through COM1 before stack setup, Odin calls, memory initialization, syscall setup, or later serial bootstrap.
* Updated `scripts/qemu_smoke.sh` metadata to record Limine entry-point evidence, expected entry symbol, expected entry marker, entry-marker observation, and entry fault signal.
* Updated `qemu_smoke_evidence` validation and focused tests so `kernel_entry_not_reached` is rejected once `KOZO_EARLY_0_ENTRY` appears and entry-handoff metadata must match captured logs.
* Updated boot, runtime evidence, release evidence, phase map, and roadmap docs for the kernel entry handoff evidence boundary.

### Notes

* The latest inspected v0.4.7 CI artifact showed Limine loading the higher-half ELF and reporting `ELF entry point: 0xffffffff80200000`, but no KOZO marker appeared.
* This phase adds the earliest assembly-level entry marker path; it does not claim kernel entry until CI QEMU serial output captures `KOZO_EARLY_0_ENTRY`.
* This change does not claim serial initialization.
* This change does not claim QEMU boot.
* This change does not claim hardware trap execution.
* This change does not alter ABI contracts or syscall behavior.
* This change does not claim Linux compatibility, POSIX compatibility, userspace execution, process model behavior, VFS behavior, scheduler maturity, general ELF loading, file descriptor behavior, or production readiness.

## v0.4.7 - 2026-06-20

**Status:** Higher-half linker transition.

### Changed

* Updated `linker/kernel.ld` so the kernel ELF uses higher-half virtual addresses while preserving low physical load addresses through explicit `AT(...)` section placement.
* Updated `scripts/kernel_elf_report.py` to record virtual base, physical load base, minimum PT_LOAD physical address, higher-half PT_LOAD summary, and entry address class.
* Updated `kernel_loadability` validation and focused tests so lower-half PT_LOAD layouts remain rejected while clean higher-half ELF loadability evidence may hand off to later QEMU smoke blockers.
* Regenerated `artifacts/runtime/kernel_elf_report.json` so local ELF evidence records `_start` and all PT_LOAD virtual addresses in the higher half.

### Notes

* Local ELF inspection no longer reports `limine_lower_half_phdr`; CI QEMU evidence must still prove whether Limine advances beyond that blocker.
* This change does not claim QEMU boot.
* This change does not claim kernel entry.
* This change does not claim serial initialization.
* This change does not claim hardware trap execution.
* This change does not alter ABI contracts or syscall behavior.
* This change does not claim Linux compatibility, POSIX compatibility, userspace execution, process model behavior, VFS behavior, scheduler maturity, general ELF loading, file descriptor behavior, or production readiness.

## v0.4.6 - 2026-06-20

**Status:** Codebase structural audit.

### Added

* Added `docs/CODEBASE_AUDIT.md` to record stale-code, dead-code, god-file, brittle-function, duplicated-logic, boundary, and boot-path risk findings before the higher-half linker/entry transition.
* Documented the primary structural risks for the next boot phase: duplicated boot blocker taxonomy, release/check wording drift around `limine_lower_half_phdr`, and higher-half entry/linker coupling.

### Changed

* Updated `docs/PHASEMAP.md` and `docs/ROADMAP.md` so v0.4.6 is the structural audit and v0.4.7 is the higher-half linker/entry transition target.

### Notes

* No cleanup was applied in this phase.
* This change does not alter runtime behavior.
* This change does not alter ABI contracts or syscall behavior.
* This change does not alter linker layout.
* This change does not claim QEMU boot, kernel entry, serial initialization, or hardware trap execution.
* This change does not claim Linux compatibility, POSIX compatibility, userspace execution, process model behavior, VFS behavior, scheduler maturity, ELF loading, file descriptor behavior, or production readiness.

## v0.4.5 - 2026-06-20

**Status:** Limine ELF load layout classification.

### Changed

* Updated `scripts/kernel_elf_report.py` to record PT_LOAD virtual addresses, the minimum PT_LOAD virtual address, lower-half PT_LOAD detection, lower-half entry detection, and the load-layout blocker classification.
* Updated `kernel_loadability` validation so Limine-incompatible lower-half PT_LOAD segments are reported as `limine_lower_half_phdr` and aligned with boot blocker state when QEMU reaches the kernel-load path.
* Updated `qemu_smoke_evidence` and `scripts/qemu_smoke.sh` so Limine's `Lower half PHDRs are not allowed` panic maps to `limine_lower_half_phdr` instead of the broader `kernel_not_loaded`.
* Updated boot blocker reporting, focused validator tests, phase map, roadmap, and boot evidence docs for the lower-half PHDR blocker.

### Notes

* The latest inspected pre-v0.4.5 CI artifact reached Limine, opened the configured kernel path, and failed on `PANIC: elf: Lower half PHDRs are not allowed`.
* This phase classifies the ELF load-layout blocker only; it does not migrate the kernel to a higher-half virtual layout.
* This change does not claim QEMU boot.
* This change does not claim kernel entry.
* This change does not claim serial initialization.
* This change does not claim hardware trap execution.
* This change does not claim Linux compatibility, POSIX compatibility, userspace execution, process model behavior, VFS behavior, scheduler maturity, general ELF loading, file descriptor behavior, or production readiness.
* This change does not alter ABI contracts or syscall behavior.

## v0.4.4 - 2026-06-20

**Status:** Limine ISO/kernel load semantics fix.

### Changed

* Updated `boot/limine.conf` to use Limine's explicit boot-resource path syntax: `boot():/boot/kozo/kozo-kernel.elf`.
* Updated `scripts/build_boot_image.sh` to write `artifacts/runtime/boot_image/iso_contents.txt` when an ISO is produced and to record configured/normalized kernel path metadata in `package_metadata.json`.
* Updated `boot_image_packaging` validation to require packaged ISO metadata to prove the normalized configured Limine path is present in ISO contents.
* Added focused negative coverage for bare Limine paths, configured/normalized path mismatch, missing configured kernel path visibility, and diagnostic field naming.
* Updated boot, runtime evidence, release evidence, phase map, and roadmap docs to record the v0.4.4 Limine load-semantics fix.

### Notes

* The latest inspected pre-v0.4.4 CI artifact reached Limine and failed to open `/boot/kozo/kozo-kernel.elf`, so the evidence-backed blocker remains `kernel_not_loaded`.
* This change does not claim QEMU boot.
* This change does not claim kernel entry.
* This change does not claim serial initialization.
* This change does not claim hardware trap execution.
* This change does not claim Linux compatibility, POSIX compatibility, userspace execution, process model behavior, VFS behavior, scheduler maturity, ELF loading, file descriptor behavior, or production readiness.
* This change does not alter ABI contracts or syscall behavior.

## v0.4.3 - 2026-06-20

**Status:** Host dependency portability gate.

### Added

* Added `host_dependency_portability` validation for host-specific path assumptions, pinned Rust toolchain selection, CI/Linux tooling declarations, boot tooling environment-variable support, QEMU fail-closed behavior, and portability documentation.
* Added focused negative coverage for hardcoded `/Users/` paths, hardcoded local user names, hardcoded Apple Rust toolchain paths, missing CI xorriso install, missing CI Limine acquisition, missing CI QEMU install, missing Rust toolchain selection, allowed historical changelog references, and named diagnostics.

### Changed

* Removed local Homebrew-style Limine artifact fallback paths from `scripts/build_boot_image.sh`; boot tooling now uses repository-relative artifacts, command discovery, or explicit `LIMINE_DIR`, `LIMINE_INSTALL`, `LIMINE`, and `XORRISO` environment variables.
* Documented CI/Linux as the authoritative portability proof and local macOS development as a convenience path only.
* Updated required checks, release evidence, boot tooling, compatibility, phase map, and roadmap docs for the host dependency portability gate.

### Notes

* This change does not require Apple Silicon.
* This change does not depend on user-specific absolute paths.
* This change does not change runtime behavior, ABI contracts, or syscall behavior.
* This change does not claim QEMU boot, kernel entry, hardware trap execution, Linux compatibility, POSIX compatibility, general userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, file descriptor behavior, or production readiness.

## v0.4.2 - 2026-06-20

**Status:** Kernel binary loadability diagnosis.

### Added

* Added deterministic kernel ELF loadability evidence at `artifacts/runtime/kernel_elf_report.json`.
* Added `kernel_loadability` validation for ELF architecture, entry point, `_start` alignment, program headers, PT_LOAD segments, blocker alignment, and diagnostic quality.
* Added focused negative coverage for missing reports, invalid reports, missing entry points, missing load segments, wrong architecture, blocker mismatches, and named diagnostics.

### Changed

* Updated `scripts/build_boot_image.sh` to generate kernel ELF loadability evidence after linking the staged kernel ELF.
* Updated ISO generation to include Rock Ridge and Joliet filename metadata so Limine path lookup has lower-case path visibility when ISO tooling is available.
* Updated boot blocker reporting so structural ELF issues narrow `kernel_not_loaded` to exact ELF blockers, while structurally loadable ELF evidence preserves the external kernel-load blocker.
* Updated boot, runtime evidence, release evidence, phase map, and roadmap docs to record the v0.4.2 loadability diagnosis.

### Notes

* The inspected kernel ELF is an x86_64 executable with `_start` matching the ELF entry point and PT_LOAD segments present.
* This change does not claim QEMU boot.
* This change does not claim kernel entry, serial initialization, hardware trap execution, Limine ELF loading, Linux compatibility, POSIX compatibility, general userspace execution, process model behavior, VFS behavior, scheduler behavior, file descriptor behavior, or production readiness.
* This change does not change ABI contracts or syscall behavior.

## v0.4.1 - 2026-06-19

**Status:** Limine kernel load path fix.

### Changed

* Updated `boot/limine.conf` to reference the staged kernel ELF with `/boot/kozo/kozo-kernel.elf` instead of the `boot:///` URI that Limine reached but failed to open in CI.
* Updated QEMU smoke blocker classification so Limine executable-open failures classify as `kernel_not_loaded`, not `kernel_entry_not_reached`.
* Updated QEMU smoke validation and focused tests to reject metadata/log mismatches for Limine kernel-load failures.
* Updated boot, runtime evidence, release evidence, phase map, and roadmap docs to record the v0.4.1 kernel-load fix attempt.

### Notes

* The inspected v0.4.0 CI artifact reached Limine and failed to open the configured kernel path, so the evidence-backed blocker was `kernel_not_loaded`.
* This change does not claim QEMU boot.
* This change does not claim kernel entry, serial initialization, or hardware syscall/trap execution unless the corresponding marker is captured.
* This change does not add Linux compatibility, POSIX compatibility, general userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading beyond the kernel load path, file descriptor behavior, or production readiness claims.
* This change does not change ABI contracts or syscall behavior.

## v0.4.0 - 2026-06-19

**Status:** Kernel entry reachability diagnostics.

### Added

* Added documented Limine serial and verbose bootloader diagnostics in `boot/limine.conf`.
* Added early KOZO serial markers: `KOZO_EARLY_0_ENTRY`, `KOZO_EARLY_1_SERIAL_INIT_START`, `KOZO_EARLY_2_SERIAL_INIT_OK`, and `KOZO_BOOT_SMOKE_OK`.
* Added v0.4.0 QEMU smoke metadata fields for early markers, observed markers, earliest marker, timeout state, serial byte count, and stderr byte count.
* Added focused validator coverage for reachability blockers: `limine_not_reached`, `kernel_not_loaded`, `kernel_entry_not_reached`, `serial_not_initialized`, `marker_not_emitted`, and fallback `qemu_timeout`.

### Changed

* Updated QEMU smoke blocker classification so a run with no Limine or KOZO output narrows from `qemu_timeout` to `limine_not_reached`.
* Updated QEMU smoke validation to require marker/log consistency, byte-count consistency, and blocker taxonomy agreement.
* Updated boot blocker, boot image, and boot tooling validators to accept the v0.4.0 reachability blocker taxonomy.
* Updated boot, runtime evidence, release evidence, release checklist, required checks, phase map, and roadmap docs for kernel entry reachability diagnostics.

### Notes

* The latest inspected CI artifact launched QEMU but captured no Limine or KOZO serial output, so the diagnostic blocker is `limine_not_reached`.
* This change does not claim QEMU boot.
* This change does not claim kernel entry, serial initialization, or hardware syscall/trap execution unless the corresponding marker is captured.
* This change does not add Linux compatibility, POSIX compatibility, general userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading beyond the kernel load path, file descriptor behavior, or production readiness claims.
* This change does not change ABI contracts or syscall behavior.

## v0.3.9 - 2026-06-19

**Status:** QEMU boot path blocker hardening.

### Added

* Added `artifacts/runtime/qemu_smoke.stderr.log` as QEMU smoke diagnostic evidence.
* Added QEMU smoke metadata fields for QEMU exit code, timeout seconds, and serial log byte count.
* Added focused QEMU smoke coverage for marker-present pass behavior after timeout, missing stderr logs, blocked metadata that already contains the marker, and exact timeout blocker handling.

### Changed

* Updated `scripts/qemu_smoke.sh` to write v0.3.9 metadata and preserve `qemu_timeout` as an exact blocked outcome when the marker is absent.
* Updated `qemu_smoke_evidence` to reject blocked metadata if the serial log contains `KOZO_BOOT_SMOKE_OK`.
* Updated boot blocker and packaging validators so a packaged ISO may legitimately narrow to an exact QEMU blocker such as `qemu_timeout`.
* Updated CI artifact upload, boot docs, release evidence, required checks, phase map, and roadmap for QEMU stderr evidence and timeout blocker handling.

### Notes

* CI has produced `artifacts/runtime/boot_image/kozo.iso`, but QEMU serial smoke remains blocked by `qemu_timeout` until the kernel-emitted marker is captured.
* This change does not claim QEMU boot.
* This change does not claim hardware syscall/trap execution.
* This change does not add Linux compatibility, POSIX compatibility, general userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, file descriptor behavior, or production readiness claims.
* This change does not change ABI contracts or syscall behavior.

## v0.3.8 - 2026-06-19

**Status:** QEMU serial smoke evidence gate.

### Added

* Added deterministic QEMU smoke metadata at `artifacts/runtime/qemu_smoke.metadata.json`.
* Added `qemu_smoke_evidence` validation for passing QEMU serial smoke evidence or exact blocked QEMU smoke metadata.
* Added focused negative coverage for missing metadata, invalid metadata, missing serial logs, missing markers, wrong evidence type, wrong protocol, missing non-goals, unknown blockers, blocker mismatches, release evidence references, and diagnostic quality.
* Added `KOZO_BOOT_SMOKE_OK` as the kernel-emitted boot smoke marker for future QEMU serial validation.

### Changed

* Updated `scripts/qemu_smoke.sh` to write pass or blocked metadata, bound QEMU execution, and validate that serial output contains the kernel marker before any pass outcome.
* Updated boot blocker reporting so QEMU smoke pass or exact blocked metadata drives the generated blocker state.
* Updated full CI to install QEMU, run QEMU smoke evidence, and upload QEMU smoke logs and metadata.
* Updated boot, runtime evidence, release evidence, release checklist, required checks, phase map, and roadmap docs for the QEMU smoke evidence gate.

### Notes

* Local QEMU smoke remains blocked by `missing_iso_generation_tooling` when Limine artifacts or xorriso are unavailable.
* This change does not claim QEMU boot unless `qemu_smoke_evidence` validates passing metadata and serial output containing `KOZO_BOOT_SMOKE_OK`.
* This change does not claim hardware syscall/trap execution.
* This change does not add Linux compatibility, POSIX compatibility, general userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, file descriptor behavior, or production readiness claims.
* This change does not change ABI contracts or syscall behavior.

## v0.3.7 - 2026-06-19

**Status:** CI ISO tooling install.

### Added

* Added GitHub Actions installation of xorriso for the full verification workflow.
* Added GitHub Actions acquisition of pinned Limine v12.3.3 source tooling with SHA256 verification before building Limine in CI.
* Added CI execution of `scripts/build_boot_image.sh` before the verification harness so ISO tooling or image-generation failures surface directly.
* Added CI upload coverage for `artifacts/runtime/boot_image/package_metadata.json` and `artifacts/runtime/boot_image/kozo.iso` when produced.

### Changed

* Updated `scripts/build_boot_image.sh` to honor explicit `LIMINE_DIR`, `LIMINE_INSTALL`, `LIMINE`, and `XORRISO` paths for CI and deterministic local tooling.
* Updated boot tooling, boot image, boot blocker, runtime evidence, required checks, release evidence, phase map, and roadmap docs to record the CI ISO tooling path.

### Notes

* This change does not vendor opaque Limine binaries.
* This change does not claim QEMU boot.
* This change does not claim serial success.
* This change does not claim hardware syscall/trap execution.
* This change does not add Linux compatibility, POSIX compatibility, general userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, file descriptor behavior, or production readiness claims.
* This change does not change ABI contracts or syscall behavior.

## v0.3.6 - 2026-06-19

**Status:** Bootable ISO generation blocked by missing local ISO tooling.

### Added

* Added a Limine/xorriso ISO generation path to `scripts/build_boot_image.sh`.
* Added v0.3.6 package metadata for either successful ISO generation or a blocked missing-tooling result.
* Updated `boot_image_packaging` validation to distinguish a real packaged ISO from an honest blocked ISO-generation attempt.

### Changed

* Narrowed the active boot blocker from `missing_bootable_iso_generation` to `missing_iso_generation_tooling` for this local environment.
* Updated boot, boot image, blocker, runtime evidence, release evidence, phase map, and roadmap docs to record that ISO generation is implemented but cannot complete until Limine artifacts and xorriso are available.

### Notes

* This change does not add a bootable ISO in the current environment.
* This change does not add QEMU boot evidence.
* This change does not add serial success evidence.
* This change does not add hardware syscall/trap execution evidence.
* This change does not add Linux compatibility, POSIX compatibility, general userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, file descriptor behavior, or production readiness claims.
* This change does not change ABI contracts or syscall behavior.

## v0.3.5 - 2026-06-19

**Status:** Limine ISO tooling acquisition.

### Added

* Added `docs/BOOT_TOOLING.md` to define the Limine and xorriso acquisition path, local development path, CI installation path, provenance requirements, tool verification, and future ISO generation path.
* Added `boot_tooling` validation and focused negative coverage for missing Limine documentation, xorriso documentation, local install path, CI install path, provenance, blocker state, and diagnostic quality.

### Changed

* Narrowed the active boot blocker from `missing_limine_iso_tooling` to `missing_bootable_iso_generation`.
* Updated boot, boot image, boot blocker, runtime evidence, release evidence, phase map, and roadmap docs to record the tooling acquisition policy without claiming ISO generation.

### Notes

* This change does not add a bootable ISO.
* This change does not add QEMU boot evidence.
* This change does not add serial success evidence.
* This change does not add hardware syscall/trap execution evidence.
* This change does not add Linux compatibility, POSIX compatibility, general userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, file descriptor behavior, or production readiness claims.
* This change does not change ABI contracts or syscall behavior.

## v0.3.4 - 2026-06-19

**Status:** Bootable ISO packaging blocked by missing Limine ISO tooling.

### Added

* Added boot image package metadata at `artifacts/runtime/boot_image/package_metadata.json`.
* Added `boot_image_packaging` validation for package metadata, blocker alignment, documentation references, non-goals, and diagnostic quality.
* Updated full verification to regenerate boot image packaging metadata through `scripts/build_boot_image.sh`.

### Changed

* Narrowed the active blocker from `missing_bootable_iso_packaging` to `missing_limine_iso_tooling`.
* Updated boot, runtime evidence, release evidence, phase map, and roadmap docs to record that ISO packaging prerequisites are now checked, but no bootable ISO is produced yet.

### Notes

* This change does not add a bootable ISO.
* This change does not add QEMU boot evidence.
* This change does not add serial success evidence.
* This change does not add hardware syscall/trap execution evidence.
* This change does not add Linux compatibility, POSIX compatibility, general userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, file descriptor behavior, or production readiness claims.
* This change does not change ABI contracts or syscall behavior.

## v0.3.3 - 2026-06-19

**Status:** QEMU serial smoke blocked by missing bootable image packaging.

### Added

* Added `scripts/qemu_smoke.sh` as a bounded QEMU smoke command that fails closed when no bootable image exists.
* Added QEMU smoke blocker documentation across boot, runtime evidence, release evidence, release checklist, required checks, phase map, and roadmap documents.

### Changed

* Refined the active boot blocker from `missing_qemu_execution_evidence` to `missing_bootable_iso_packaging`.
* Updated `boot_blocker_report`, `boot_image_skeleton`, and `boot_protocol_decision` validation expectations to require the refined blocker state.

### Notes

* This change does not add QEMU boot evidence.
* This change does not add serial marker evidence.
* This change does not add hardware syscall/trap execution evidence.
* This change does not add Linux compatibility, POSIX compatibility, general userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, file descriptor behavior, or production readiness claims.
* This change does not change ABI contracts or syscall behavior.

## v0.3.2 - 2026-06-19

**Status:** Boot image skeleton.

### Added

* Added `linker/kernel.ld` as the minimal x86_64 kernel linker script with `_start` entry and text, rodata, data, and bss layout.
* Added `boot/limine.conf` as the initial Limine configuration for the future QEMU serial smoke path.
* Added `scripts/build_boot_image.sh` to build and stage the boot image skeleton under `artifacts/runtime/boot_image/`.
* Added `docs/BOOT_IMAGE.md` as the authoritative boot image skeleton document.
* Added `boot_image_skeleton` validation and focused negative coverage for the linker script, Limine config, build script, boot image docs, blocker state, and diagnostic quality.

### Changed

* Reduced the active boot blocker from `missing_boot_protocol_and_image_packaging` to `missing_qemu_execution_evidence`.
* Updated boot, runtime evidence, release evidence, phase map, and roadmap docs for the boot image skeleton.

### Notes

* This change does not add QEMU boot evidence.
* This change does not add hardware syscall/trap execution evidence.
* This change does not add Linux compatibility, POSIX compatibility, general userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, file descriptor behavior, or production readiness claims.
* This change does not change ABI contracts or syscall behavior.

## v0.3.1 - 2026-06-19

**Status:** Boot protocol selection.

### Added

* Added `docs/decisions/0001-boot-protocol.md` as the accepted boot protocol decision record.
* Added `docs/BOOT_PROTOCOL.md` as the authoritative boot protocol plan.
* Added `boot_protocol_decision` as a registered validator for the selected boot protocol, alternatives, non-goals, boot blocker relationship, and next boot phase references.
* Added focused negative coverage for missing decision records, wrong protocol, missing alternatives, missing non-goals, missing active-blocker wording, missing v0.3.2 phase references, and diagnostic quality.

### Changed

* Selected Limine as the initial x86_64 boot protocol for the planned QEMU serial smoke path.
* Updated boot docs, runtime evidence docs, release evidence docs, phase map, and roadmap to keep the boot blocker active while recording the protocol decision.

### Notes

* The `missing_boot_protocol_and_image_packaging` blocker remains active until linker script, loader configuration, image packaging, and QEMU smoke execution exist.
* This change does not add QEMU boot evidence.
* This change does not add hardware syscall/trap execution evidence.
* This change does not add Linux compatibility, POSIX compatibility, general userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, file descriptor behavior, or production readiness claims.
* This change does not change runtime behavior, ABI contracts, or syscall behavior.

## v0.3.0 - 2026-06-19

**Status:** Bootable runtime baseline blocked by missing boot protocol and image packaging.

### Added

* Added `docs/BOOT.md` and `docs/BOOT_BLOCKERS.md` to record the current boot baseline and exact blocker preventing an honest QEMU boot claim.
* Added `scripts/boot_blocker_report.sh` to generate `artifacts/runtime/boot_blocker_report.json`.
* Added `boot_blocker_report` as a registered validator for the v0.3.0 boot blocker report and documentation references.
* Added focused negative coverage for missing, malformed, incomplete, and diagnostically weak boot blocker reports.

### Changed

* Updated full verification, release evidence, release checklist, required checks, phase map, roadmap, and CI artifact upload policy to include the boot blocker report while boot remains blocked.

### Notes

* Boot feasibility result: blocked.
* Exact blocker: `missing_boot_protocol_and_image_packaging`.
* Missing components: linker script, boot protocol, loader configuration, and boot image packaging.
* This change does not add QEMU boot evidence.
* This change does not add hardware syscall/trap execution evidence.
* This change does not add Linux compatibility, POSIX compatibility, general userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, file descriptor behavior, or production readiness claims.
* This change does not change runtime behavior, ABI contracts, or syscall behavior.

## v0.2.4 - 2026-06-19

**Status:** CI/runtime evidence policy alignment.

### Changed

* Aligned full CI, required checks, release checklist, release evidence policy, runtime evidence docs, and runtime evidence review docs around the runtime smoke evidence requirement.
* Updated full CI artifact upload to include `artifacts/runtime/runtime_smoke.log` and `artifacts/runtime/runtime_smoke.metadata.json`.
* Documented that runtime smoke evidence is required in full CI through `scripts/verify.sh`, required for release review, and not required in lint unless lint runs full verification.

### Notes

* Runtime evidence remains scoped as `runtime-adjacent-object-symbol-smoke`.
* This change does not add QEMU boot evidence.
* This change does not add hardware syscall/trap execution evidence.
* This change does not add Linux compatibility, POSIX compatibility, general userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, file descriptor behavior, or production readiness claims.
* This change does not change runtime behavior, ABI contracts, or syscall behavior.

## v0.2.3 - 2026-06-19

**Status:** Runtime evidence review gate.

### Added

* Added `docs/RUNTIME_EVIDENCE_REVIEW.md` as the release-review gate for runtime evidence scope, paths, metadata, validators, non-goals, release blockers, and claim examples.
* Added `runtime_evidence_review` as a registered validator for runtime evidence review policy, release references, required non-goals, and metadata alignment.
* Added focused negative coverage for missing review policy fields, missing release gates, metadata non-goal drift, and diagnostic quality.

### Changed

* Updated release evidence, release checklist, required checks, phase map, and roadmap documents to require runtime evidence review before release.

### Notes

* Runtime evidence remains scoped as `runtime-adjacent-object-symbol-smoke`.
* This change does not add QEMU boot evidence.
* This change does not add hardware syscall/trap execution evidence.
* This change does not add Linux compatibility, POSIX compatibility, general userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, file descriptor behavior, or production readiness claims.
* This change does not change runtime behavior, ABI contracts, or syscall behavior.

## v0.2.2 - 2026-06-18

**Status:** Documentation clarity governance.

### Added

* Added `docs/DOCUMENTATION_STANDARD.md` as the authoritative standard for documentation clarity, audience separation, claim discipline, terminology consistency, onboarding structure, and documentation review.

### Changed

* Updated `docs/GOVERNANCE.md` to place the documentation standard in the governance authority order and define its ownership boundary.
* Replaced a duplicated authority-order list in `docs/CODING_STYLE.md` with a pointer to `docs/GOVERNANCE.md`.
* Updated `docs/GENERATED_ARTIFACTS.md` to name the governed generator and validator for `docs/generated/governance_index.md`.

### Notes

* This change does not change runtime behavior.
* This change does not change ABI contracts.
* This change does not change syscall behavior.
* This change does not add Linux compatibility, POSIX completeness, general userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, file descriptor behavior, or production readiness claims.

## v0.2.1 - 2026-06-18

**Status:** Runtime evidence packaging.

### Added

* Added deterministic runtime smoke metadata at `artifacts/runtime/runtime_smoke.metadata.json`.
* Added runtime evidence packaging, review, retention, and invalidation guidance.
* Added validator coverage for runtime metadata integrity and release evidence metadata references.

### Changed

* Updated `scripts/runtime_smoke.sh` to write both runtime smoke log and metadata artifacts.
* Updated `runtime_smoke_evidence` to validate runtime metadata fields, positive claims, non-goals, and release evidence references.
* Updated release evidence, checklist, required checks, phase map, and roadmap documents for runtime evidence packaging.

### Notes

* This change does not add QEMU boot evidence.
* This change does not add hardware trap execution evidence.
* This change does not add Linux compatibility, POSIX completeness, general userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, file descriptor behavior, or production readiness claims.
* This change does not change runtime behavior, ABI contracts, or syscall behavior.

## v0.2.0 - 2026-06-18

**Status:** Runtime execution evidence baseline.

### Added

* Added `scripts/runtime_smoke.sh` as the governed runtime smoke evidence command.
* Added `docs/RUNTIME_EVIDENCE.md` to document the runtime evidence target, command, artifact, validator, limitations, and non-goals.
* Added `runtime_smoke_evidence` as a registered validator for `artifacts/runtime/runtime_smoke.log`.
* Added focused negative coverage for missing, empty, malformed, failed, unreferenced, and diagnostically weak runtime smoke evidence.

### Changed

* Updated `scripts/verify.sh` to generate runtime smoke evidence during full verification.
* Updated release evidence, checklist, required checks, phase map, and roadmap documents to include the runtime smoke evidence path.

### Notes

* The v0.2.0 evidence target is runtime-adjacent object and symbol evidence, not QEMU boot evidence.
* This change does not add Linux compatibility, POSIX completeness, general userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, file descriptor behavior, or production readiness claims.
* This change does not change ABI contracts or syscall behavior.

## v0.0.35 - 2026-06-18

**Status:** Release governance baseline execution.

### Added

* Added `docs/RELEASE_CHECKLIST.md` as the release approval checklist for repository state, verification gates, generated reports, contracts, CI, compatibility, security/governance review, evidence bundle completeness, and release decisions.
* Added `docs/REQUIRED_CHECKS.md` as the required CI/check policy for pull requests and releases.

### Changed

* Refined `docs/RELEASE_EVIDENCE.md` to link release evidence requirements to the checklist and required checks policy.
* Updated `PHASEMAP.md` and `ROADMAP.md` so the v0.1.0 release governance baseline has concrete checklist and required-check deliverables.

### Notes

* This change does not change runtime behavior.
* This change does not change ABI contracts.
* This change does not change syscall behavior.
* This change does not add Linux compatibility, POSIX completeness, general userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, file descriptor behavior, or production readiness claims.

## v0.0.34 - 2026-06-18

**Status:** Release planning baseline.

### Added

* Added `PHASEMAP.md` to define release phase sequencing toward a scoped KOZO v1.0.0.
* Added `ROADMAP.md` to define release direction, goals, non-goals, gates, evidence requirements, and deferred work.
* Added `docs/RELEASE_EVIDENCE.md` to define required release artifacts, generated reports, logs, CI evidence, release checklist, evidence bundle structure, and blocker categories.

### Notes

* This change does not change runtime behavior.
* This change does not change ABI contracts.
* This change does not change syscall behavior.
* This change does not add Linux compatibility, POSIX completeness, general userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, file descriptor behavior, or production readiness claims.

## v0.0.33 - 2026-06-18

**Status:** ABI generator cleanup.

### Changed

* Documented `harness/validators_impl/abi.py` as a stable shim for the registered `abi` validator import path.
* Removed unused ABI generator helper functions that were not part of the binding generation path.

### Notes

* This change does not change ABI constants.
* This change does not change ABI layouts, generated bindings, runtime behavior, syscall behavior, or validator behavior.

## v0.0.32 - 2026-06-18

**Status:** Generated governance index.

### Added

* Added generated governance index for active contracts, schemas, validators, generated reports, latest verification artifact, current version, and current non-goals.
* Added deterministic governance index renderer and `governance_index_report` validator.
* Added focused negative coverage for stale indexes, manual edits, missing validators, missing contracts, missing schemas, missing report references, missing proof artifact references, missing non-goals, and diagnostic quality.

### Notes

* The governance index is generated and non-authoritative.
* The source of truth remains the checked-in contracts, schemas, validators, generated proof artifact, and changelog.
* This change does not add new syscalls, Linux compatibility, userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, file descriptor behavior, ABI changes, runtime behavior changes, or production readiness claims.

## v0.0.31 - 2026-06-18

**Status:** Rust verification selects the pinned toolchain deterministically.

### Changed

* Updated `scripts/verify.sh` to read the Rust channel from `rust-toolchain.toml` and invoke the pinned `cargo` and `rustc` binaries directly.
* Updated CI and lint workflows to install the pinned Rust toolchain from `rust-toolchain.toml`, install `x86_64-unknown-none` for that toolchain, and run Rust checks through the resolved pinned `cargo` binary.
* Preserved fail-closed checks for the pinned Rust version and bare-metal target availability.

### Notes

* This change does not change Rust source behavior.
* This change does not change ABI contracts, generated bindings, runtime behavior, or syscall behavior.
* Verification no longer depends on host `stable` being the desired Rust toolchain.

## v0.0.30 - 2026-06-17

**Status:** Rust toolchain version pinned.

### Changed

* Updated `rust-toolchain.toml` to pin Rust `1.96.0`.
* Updated `scripts/verify.sh` to prefer the pinned local Rust toolchain path and fail if `cargo` or `rustc` do not report version `1.96.0`.

### Notes

* This change does not change runtime behavior.
* This change does not change ABI contracts, syscall contracts, generated bindings, or validator logic.
* This change only makes Rust toolchain selection explicit for verification.

## v0.0.29 - 2026-06-17

**Status:** Governance document authority split.

### Added

* Added a documentation governance authority model covering precedence, conflict resolution, amendment rules, generated report authority, diagram authority, changelog authority, and README authority.
* Added non-negotiable technical invariants for runtime authority, contracts, syscalls, pointers, capability boundaries, validation, generated artifacts, documentation, compatibility, and review.
* Added KOZO coding style guidance for Python harness code, Odin kernel code, Rust userspace code, shell scripts, tests, generated files, diagnostics, and interface safety.
* Added contract, validation, generated artifact, compatibility, security model, and ADR policy governance documents.

### Changed

* Clarified that `docs/ARCHITECTURE.md` owns system structure only.
* Marked `docs/ARCHITECTURE_DIAGRAM.md` as descriptive and non-authoritative.

### Notes

* This change does not change runtime behavior.
* This change does not change ABI contracts, syscall contracts, generated bindings, or validator logic.
* This change does not add Linux compatibility, userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, file descriptor behavior, or production readiness.

## v0.0.28 - 2026-06-02

**Status:** Generated ABI surface report.

### Added

* Added generated ABI surface report for currently governed ABI constants, binding paths, heartbeat payload layout, and request/response sentinels.
* Added deterministic ABI surface report renderer and registered `abi_surface_report` validator.
* Added focused negative coverage for stale reports, manual edits, missing constants, missing binding paths, missing layout fields, missing sentinels, manifest-driven report drift, and diagnostic quality.

### Notes

* The ABI surface report is generated and non-authoritative.
* The source of truth remains the ABI manifest, checked-in ABI files, and validators.
* This change does not change ABI constants, ABI layouts, generated bindings, runtime behavior, syscall behavior, Linux compatibility, userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, or file descriptor behavior.

## v0.0.27 - 2026-06-02

**Status:** Generated syscall surface report.

### Added

* Added generated syscall surface report for currently governed syscalls.
* Added deterministic report renderer and registered `syscall_surface_report` validator.
* Added focused negative coverage for stale reports, manual edits, missing syscalls, missing classes, missing source references, catalog-driven report drift, and diagnostic quality.

### Notes

* The syscall surface report is generated and non-authoritative.
* The source of truth remains the checked-in contracts and validators.
* This change does not add new syscalls, Linux compatibility, userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, file descriptor behavior, or runtime behavior changes.

## v0.0.26 - 2026-06-02

**Status:** Syscall catalog governance.

### Added

* Added syscall catalog v0 for the currently governed syscall surface.
* Added a schema-backed syscall catalog loader and registered `syscall_catalog` validator.
* Cataloged `nop`, `status`, and `debug_heartbeat` with class, payload behavior, return behavior, mutation behavior, branch selector, proof validator, and runtime probe metadata.
* Added focused negative coverage for missing files, invalid JSON, schema violations, missing or unknown syscalls, field drift from table/class/ABI contracts, unknown proof validators, missing class proofs, runtime probe drift, and diagnostic quality.

### Notes

* The catalog summarizes existing governed syscalls and is not the source of truth for ABI constants, table structure, class semantics, or runtime behavior.
* This change does not add new syscalls, Linux compatibility, userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, file descriptor behavior, or runtime behavior changes.

## v0.0.25 - 2026-06-01

**Status:** STATUS is governed as the second no-payload syscall and exercised from Rust through the existing bridge.

### Added

* Added `K_SYSCALL_STATUS` to the canonical ABI header, generated Rust bindings, generated Odin bindings, and ABI manifest.
* Added STATUS as a `no_payload_status` syscall table entry that uses a null payload argument, returns `K_OK`, and declares no payload mutation.
* Added a live Odin `abi.K_SYSCALL_STATUS` dispatcher branch that returns `abi.K_OK` without reading or mutating payload state.
* Added a narrow Rust `status_request` probe that calls the existing `syscall_entry` bridge with `K_SYSCALL_STATUS` and a null payload pointer, then validates the `K_OK` return status.
* Hardened protocol, syscall table, syscall class, and runtime trap validators with focused negative coverage for missing STATUS constants, hardcoded IDs, payload use, payload mutation, missing dispatcher branches, missing Rust probes, and diagnostic quality.

### Notes

* STATUS uses the existing two-argument bridge convention with a null payload pointer.
* This change does not add Linux compatibility, userspace generalization, process model behavior, VFS behavior, scheduler behavior, ELF loading, file descriptor behavior, or runtime subsystem behavior.

## v0.0.24 - 2026-06-01

**Status:** Syscall classes are governed as semantic categories for currently proven dispatcher entries.

### Added

* Added syscall class contract v0 for currently proven syscall classes: `no_payload_status` and `payload_mutating_status`.
* Added a schema-backed syscall class loader and registered `syscall_class_contract` validator.
* Extended syscall table contract v0 so each syscall entry keeps its structural `kind` and declares a semantic `class`.
* Added focused negative coverage for missing class contracts, malformed class semantics, unknown examples, missing or wrong syscall classes, kind/class drift, no-payload request/response metadata, no-payload mutation, payload metadata gaps, unknown mutation fields, and diagnostic quality.

### Notes

* This version classifies only currently proven syscall shapes: NOP as no-payload status and debug heartbeat as payload-mutating status.
* This change does not add new syscalls, userspace generalization, Linux compatibility, process model behavior, VFS behavior, scheduler behavior, ELF loading, file descriptor behavior, or runtime subsystem behavior.

## v0.0.23 - 2026-06-01

**Status:** NOP is exercised from Rust through the existing bridge with a null payload argument.

### Added

* Added a narrow Rust `nop_request` probe that calls `syscall_entry` with `K_SYSCALL_NOP` and a null payload pointer.
* Added NOP return-status validation so the Rust probe requires `K_OK` without creating or mutating a payload.
* Extended syscall boundary contract v0 to record the NOP no-payload argument as `null` and keep NOP mutation behavior empty.
* Hardened `runtime_trap_path` with focused NOP anchors for the generated syscall constant, null payload handoff, status validation, and live entrypoint probe.
* Added focused negative coverage for NOP hardcoded IDs, non-null payloads, payload-layout usage, missing return validation, missing NOP path, missing entrypoint invocation, and boundary-contract drift.

### Notes

* This version proves the existing two-argument bridge can carry a no-payload syscall by using a null payload pointer for `K_SYSCALL_NOP`.
* This change does not generalize userspace syscalls and does not add Linux compatibility, userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, file descriptor behavior, or runtime subsystem behavior beyond the NOP probe.

## v0.0.22 - 2026-05-31

**Status:** NOP is governed as the first no-payload syscall table entry.

### Added

* Promoted `K_SYSCALL_NOP` from an allowed dispatcher branch into a first-class `no_payload` syscall entry in syscall table contract v0.
* Added schema and loader support for distinct payload and no-payload syscall table entries without leaking unchecked optional payload fields into validators.
* Hardened `syscall_table_contract` and `syscall_table_conformance` so NOP must use `abi.K_SYSCALL_NOP`, return `K_OK`, avoid payload mutation, and avoid heartbeat payload layout or sentinels.
* Added focused negative coverage for missing NOP manifest/binding/header constants, payload-layout references on no-payload entries, missing/wrong NOP return status, missing or hardcoded NOP dispatcher branches, NOP payload mutation, NOP heartbeat layout usage, and NOP diagnostics.

### Notes

* This version governs the existing NOP dispatcher branch as a no-payload syscall contract; it does not add a payload layout, request/response sentinels, or a new runtime behavior path.
* This change does not add Linux compatibility, userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, file descriptor behavior, or runtime expansion beyond NOP governance.

## v0.0.21 - 2026-05-31

- Added `syscall_table_conformance` as a source-level validator for the live Odin dispatcher implementation.
- Extended syscall table contract v0 with explicit `allowed_nonpayload_branches` so the existing `abi.K_SYSCALL_NOP` branch is allowed without broadening the payload syscall table.
- Added focused negative coverage for dispatcher source drift, signature drift, hardcoded selectors, wrong branch bodies, uncontracted branches, payload layout drift, unknown/default behavior drift, and diagnostic quality.
- Documented syscall table conformance as a source proof against syscall table contract v0 only; it does not add new syscalls, Linux compatibility, userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, or runtime behavior changes.

## v0.0.20 - 2026-05-31

- Added syscall table contract v0 for the currently proven heartbeat/debug dispatcher behavior.
- Added a schema-backed syscall table loader and `syscall_table_contract` validator.
- Added focused negative coverage for dispatcher metadata, ABI references, branch selector mapping, unknown/default syscall behavior, no-mutation guarantees, and diagnostic quality.
- Documented syscall table contract v0 as a current heartbeat/debug dispatcher proof only; it does not add new syscalls, Linux compatibility, userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, or runtime behavior changes.

## v0.0.19 - 2026-05-31

- Added `syscall_boundary_conformance` as a contract-driven validator for the currently proven x86_64 heartbeat/debug syscall implementation.
- Added focused negative coverage for assembly entry drift, dispatcher/register drift, Rust extern/request/return-validation drift, Odin dispatcher/branch/invalid-return/mutation drift, proof ownership drift, and diagnostic quality.
- Documented syscall boundary conformance as a source proof against syscall boundary contract v0 only; it does not add new syscalls, Linux compatibility, userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, or runtime behavior changes.

## v0.0.18 - 2026-05-31

- Added syscall boundary contract v0 for the currently proven x86_64 heartbeat/debug syscall path.
- Added a schema-backed syscall boundary loader and `syscall_boundary_contract` validator.
- Added focused negative coverage for boundary contract failures, including register drift, missing ABI manifest references, sentinel mismatches, invalid payload retention, unknown mutable fields, and unknown proof validator references.
- Documented syscall boundary contract v0 as a current heartbeat/debug proof artifact only; it does not add new syscalls, Linux compatibility, userspace execution, process model behavior, VFS behavior, scheduler behavior, ELF loading, or runtime behavior changes.

## v0.0.17 - 2026-05-31

- Added ABI manifest v0 as the machine-readable contract for currently proven syscall constants, status constants, heartbeat payload layout, generated binding paths, and heartbeat request/response sentinels.
- Added an `abi_manifest` validator with schema-backed manifest loading and focused negative coverage for missing files, invalid JSON, schema violations, missing binding paths, constant drift, layout drift, and diagnostic quality.
- Rewired `protocol_contract_alignment` and `layout_parity` to read proven ABI values from the manifest instead of duplicating local validator constants.
- Documented ABI manifest v0 as a current proof artifact only; it does not declare a stable public ABI, Linux compatibility, additional syscalls, or runtime behavior changes.

## v0.0.16 - 2026-05-31

- Hardened `layout_parity` so it mechanically proves ABI data layout agreement across the canonical C header, generated Rust bindings, and generated Odin bindings.
- Added explicit immutable layout contracts and parsed language layouts for heartbeat payload field order, widths, offsets, struct size, alignment, and single-definition expectations.
- Added focused negative coverage for missing fields, manifest drift, wrong field order, width drift, offset drift, struct size drift, stale duplicate structs, and diagnostic quality.

## v0.0.15 - 2026-05-31

- Hardened `protocol_contract_alignment` so it proves canonical syscall protocol agreement across the ABI header, generated Rust bindings, generated Odin bindings, and live Rust/Odin heartbeat paths.
- Added checks for ABI-manifest-backed syscall constants, generated binding agreement, live ABI-prefixed constant usage, and rejection of local hardcoded syscall IDs.
- Added focused negative coverage for missing constants, mismatches, hardcoded IDs, stale/dead constants, and diagnostic quality.

## v0.0.14 - 2026-05-31

- Hardened verification artifact handling so generated verification state is refreshed without leaving transient kernel build artifacts or unsafe partial writes.
- Cleaned `scripts/verify.sh` transient outputs and refreshed proof state after script hardening.
- Preserved generated proof-state updates as separate verification commits from source changes.

## v0.0.13 - 2026-05-31

- Extended `validator_coverage` with marker-depth governance so each validator declares required negative coverage markers that must map to behavioral negative tests.
- Added `KOZO_NEGATIVE_COVERAGE` metadata to focused validator tests.
- Added regression coverage for missing metadata, missing required markers, unknown markers, missing mapped functions, and mapped tests without validator behavior.

## v0.0.12 - 2026-05-31

- Added `validator_coverage` governance so every registered validator must declare a focused test file with behavioral negative-path coverage.
- Added AST-based coverage checks that reject placeholder negative tests unless they invoke the validator or approved harness/helper path, assert failure behavior, and tie the negative test body to the configured validator token.
- Added focused negative tests for previously uncovered validators and regression coverage for missing files, missing mappings, missing validator invocation, missing failure assertions, and token-only false passes.

## v0.0.11 - 2026-05-31

- Hardened `execution_proof` as the high-level observable heartbeat execution proof by validating the live Odin `DEBUG_HEARTBEAT` branch and stable serial observation strings.
- Added focused `execution_proof` tests for missing nil guards, missing heartbeat branch, dead mutation snippets, out-of-order mutations, missing `status_bits` mutation, and missing serial observations.
- Regenerated proof state so `latest_verify.json` records the hardened execution proof details.

## v0.0.10 - 2026-05-31

- Hardened `runtime_trap_path` so the harness validates the live Rust `heartbeat_request` path and bridge helper instead of accepting unrelated extern bridge snippets.
- Added focused `runtime_trap_path` tests for missing live anchors, wrong request sentinels, out-of-order request construction, dead extern calls, and missing heartbeat request diagnostics.
- Regenerated proof state so `latest_verify.json` records the hardened runtime trap path details.

## v0.0.9 - 2026-05-30

- Hardened `bridge_alignment` so the harness validates the ordered live `syscall_entry` block instead of accepting bridge snippets that merely appear somewhere in `syscall.asm`.
- Added named immutable bridge contracts for the assembly symbols, Odin dispatcher signature, ordered register moves, stack alignment, dispatcher handoff, restore path, and return instruction.
- Added focused negative tests for dead snippets outside `syscall_entry`, out-of-order anchors, missing dispatcher handoff, missing Odin dispatcher signature, and missing entry block diagnostics.
- Regenerated proof state so `latest_verify.json` records the hardened bridge alignment details.

## v0.0.8 - 2026-05-30

- Replaced Rust-side debug assertions with explicit post-call return-path validation so the caller checks `abi::K_OK`, `payload.sequence == 0xCAFEFEEE`, `payload.timestamp == 0xDEADBEEF`, and `payload.status_bits == abi::K_OK` after `syscall_entry` returns.
- Added a heavy failure helper on the Rust side so return-path contract violations fail closed instead of relying on debug-only assertions.
- Added `return_path_proof` validation so the harness fails if Rust stops inspecting the returned payload, checks the wrong constants, removes sequence/timestamp/status-bits checks, reintroduces a local stub, or if Odin stops writing the full response through the payload pointer.
- Added focused negative tests so the proof fails when the Rust status-bits check or Odin status-bits success write is removed, including cases where `status_bits` appears only in unrelated text.
- Regenerated the verification artifact so `latest_verify.json` records `return_path_proof: pass` as part of the current proof surface.

## v0.0.7 - 2026-03-19

- Replaced the Rust heartbeat local stub with an extern `syscall_entry` bridge call so the implemented request path becomes `Rust -> syscall_entry (asm) -> syscall_dispatch (Odin)`.
- Updated `kernel/arch/x86_64/syscall.asm` to accept the normal function-call ABI, map ingress values into the bridge registers, preserve `rbx`, and then forward the request into the unchanged Odin dispatcher contract.
- Added `runtime_trap_path` validation so the harness fails closed if a local stub reappears, the extern bridge call is missing, or the syscall bridge symbol/mapping drifts.
- Updated repository status, task metadata, and verification artifacts to describe the boundary as an exercised assembly bridge rather than a simulated stub path.

## v0.0.6 - 2026-03-19

- Fixed `scripts/verify.sh` so an empty changed-file set no longer aborts the run under `set -euo pipefail`, and updated the script to emit the generated verification artifact JSON directly.
- Added fresh verification evidence generation for `odin check`, `odin build`, `cargo check`, and host object inspection so `artifacts/latest_verify.json` is reproducible from the current tree.
- Replaced the broken default serial port inline assembly path with a build-safe stub and gated architecture-specific kernel behavior so `odin build kernel` and `odin build kernel -build-mode:obj -out:artifacts/kernel.o` succeed on the host.
- Marked the Rust heartbeat path as explicit `STUB MODE`, documented that the syscall boundary is still simulated, and renamed `protocol_alignment` to `protocol_contract_alignment` so the harness reports the current system truthfully.
- Hardened protocol validation to reject unlabeled local syscall stubs and strengthened execution-foundation proof by checking freestanding amd64 bridge symbols and NASM-assembled trap objects.

## v0.0.5 - 2026-03-15

- Added source-level execution proof validation for the heartbeat syscall path across Odin, Rust, and the verification harness.
- Implemented the ordered Odin arbiter sequence with nil guard, magic-value guard, stable ingress/egress trace strings, ordered pointer mutation, and ABI-backed return values.
- Updated the Rust core service to initialize the normative magic payload, branch explicitly on `abi::K_OK`, assert postconditions, and enter a heavy failure path on error.
- Extended the verify artifact format to carry granular `sub_results` for `execution_proof`, making field-level proof status visible in `latest_verify.json`.
- Verified the negative proof by changing the Rust-side magic value and confirming `execution_proof` fails before restoring the correct contract.

## v0.0.4 - 2026-03-14

- Added the x86_64 boot foundation bridge with `_start`, a 16KB aligned bootstrap stack, and exported Odin `kernel_entry` / `syscall_dispatch` entry symbols.
- Added ADR-0016 to document the assembly-to-Odin entry flow, trap ingress registers, preservation rules, and stack alignment expectations.
- Added execution foundation validation so the harness proves the presence of the required boot and syscall bridge symbols even when full object-symbol inspection is environment-dependent.
- Added semantic trap-path validation so the harness proves the normative `rax -> rdi` and `rbx -> rsi` register bridge into the exported Odin dispatcher signature.
- Verified the negative proof for trap drift by swapping the ingress register moves and confirming `bridge_alignment` fails before restoring the correct mapping.
- Regenerated `latest_verify.json` and `agent_context.json` from the passing boot/trap verification flow.

## v0.0.3 - 2026-03-13

- Added ABI-backed protocol alignment between the Odin kernel dispatcher and the Rust core service heartbeat request path.
- Added semantic harness validation for protocol alignment so missing syscall cases or missing Rust syscall usage fail closed.
- Extended the ABI with `k_heartbeat_payload_t` and projected the struct deterministically into Odin and Rust bindings.
- Added full layout parity validation for the heartbeat payload, covering size, alignment, and field offsets across the generated projections.
- Updated the kernel heartbeat path to populate and log the structured payload, and updated the Rust service to initialize and pass the same typed payload.
- Verified the current state with `python3 scripts/gen_abi.py`, `odin check kernel/`, `cargo check --manifest-path userspace/core_service/Cargo.toml --target x86_64-unknown-none`, `./scripts/verify.sh`, and `./scripts/agent_context.sh`.

## v0.0.2 - 2026-03-12

- Completed the harness bootstrap and aligned the verify/control-plane loop with active task packets.
- Added the first Odin kernel heartbeat slice in `kernel/main.odin`, `kernel/arch/x86_64/serial.odin`, and `kernel/arch/x86_64/arch.odin`.
- Established KOZO ABI V1 in `contracts/kozo_abi.h` with deterministic generated bindings for Odin and Rust.
- Added `scripts/gen_abi.py` and checked in generated projections under `bindings/odin/` and `bindings/rust/`.
- Integrated the generated ABI into the Odin kernel heartbeat path and a `no_std` Rust service scaffold at `userspace/core_service/`.
- Added ABI sync validation so `verify.sh` fails closed if checked-in bindings drift from the normative header.
- Verified the current state with `odin check kernel/`, `cargo check --manifest-path userspace/core_service/Cargo.toml --target x86_64-unknown-none`, `./scripts/verify.sh`, and `./scripts/agent_context.sh`.

## v0.0.1 - 2026-03-11

- Bootstrap the minimum KOZO harness and control-plane loop.
- Add canonical registry-ordered validators and schema-backed artifacts.
- Add `verify.sh` and `agent_context.sh` to generate the first working verification outputs.
- Harden `aggregator.py` and `summarize.py` so verification runs in canonical order and agent context resolves the next required commands.
