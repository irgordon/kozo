# ADR 0033: One stateful Rust client with a bounded lifetime

## Status

Accepted for selector-gated operation only. Unset boot does not launch this
client. Default activation and its production evidence remain separate; no
prior ADR is superseded.

## Qualification receipts

At observation commit `fe4ec28e42fe0583941d2664ab88dd2062d3303d`,
[CI](https://github.com/irgordon/kozo/actions/runs/48099684489) and
[lint](https://github.com/irgordon/kozo/actions/runs/48099698654) passed.
With `KOZO_PHASE1_CONTROL=APERTURE` and an explicit lifecycle case,
the hook runs at the successful assembly return from `execute_post_session_timer`,
after its scrub marker and before Odin's next capability. A disabled hook
inside the Odin progression procedure changed unset ELF bytes. The assembly
hook preserves them. Verified teardown and the retired-grant denial precede
exactly one arrival at `complete_phase1_client_lifecycle`.

Each hosted QEMU 8.2.2 ISO was replayed unchanged on QEMU 11.1.2:

| Case | Observation ISO SHA-256 |
|---|---|
| `seed_a_e1` | `7b1c1319e835bbeaa6a17c4ec3445c8db697be3b50cb4a5a8daaa0618312e234` |
| `seed_b_e1` | `833875fb6c314e133b495725b474897e1d3948440a66edb2a8384adc768e641d` |
| `seed_a_e2` | `37658a383ee9e592b659be435b74112ffc5f34c46460f4ac75aa6570878fc55c` |
| `exit_after_call1` | `e0393bb55331683f633a5f6c80aae202e17772e455f515a26f2c0c6ae60fa637` |
| `fault_after_call1` | `cf81dc4c35e117e2546dbe699c4b239b6ca52fa4af804b2860b7ecb51b47f73d` |
| `neg_allowlist_control` | `8910e6138d37e9e18bd922248bb8c28b54159e9b885b0344a79b4a11ccf606e3` |

All six carried the same 4,096-byte client page:
`e23b702c01d3924703dbabf79de65e6277b3ce4072574450ae177b07cbe0502c`.
The unset build retained the published ELF
`3f4a0a043e1eebd89e8f1f21081b279065d4835cdb42da46c37e603541ffdb97`
and legacy user page
`f0c3405f9a52d6a2cbcc5160d73f29f4d8fcecae3be0022b42441c0aca956b23`,
with 67/67 checks and 54 ordered markers ending in `KOZO_RUNTIME_RETURN_OK`.

## Context

The linked Rust probe already makes dependent requests. [ADR 0032](0032-owned-syscall-service.md) separately proves isolated hardware SYSCALL/SYSRET transactions using assembly callers. Neither demonstrates that one Rust activation owns mutable state across two such calls and relinquishes its authority before Odin continues. Phase 1 requires that proof on a supported boot path, not just in a terminal fixture.

## Decision

Launch one fixed-linked `no_std` Rust client after the existing post-session timer and stack-scrub check, before the final Odin capability operations. Enter Rust once. Its assembly shim handles the architectural RCX/R11 clobbers and preserves the calling convention; Rust constructs requests, decodes responses, updates private state and chooses Request 2. Save a supervisor-owned continuation before launch. Only verified cleanup may return to `complete_phase1_client_lifecycle(outcome)`.

### Client image and backing frames

* Build `userspace/phase1_rust_client/` as a separate `client_user.o` with the pinned bare-metal rustc pipeline, not the core-service FFI bridge. At object admission reject nonempty writable data, BSS, GOT or PLT sections (including suffixed variants), unaccounted allocated sections and unresolved dependencies. At link, account for alignment and padding: client text and rodata together must fit one 4 KiB user RX page, `.user_client_code`. No input section may silently land in kernel data or BSS.
* Keep `fixed_user.o` and the legacy `.user_probe_code` layout separate. Verify the linked legacy page is 4,096 bytes with SHA-256 `f0c3405f9a52d6a2cbcc5160d73f29f4d8fcecae3be0022b42441c0aca956b23`; do not infer invariance from source separation.
* A Rust `#[repr(C)]` state struct at fixed `CLIENT_PRIV_VA`, the exchange page at `CLIENT_EXCH_VA`, and the guarded user stack have pairwise-distinct RW+NX, user, non-global frames. Allocate their backing in a page-aligned, load-reserved linker arena outside every automatically mapped kernel range, not inside supervisor BSS. Include the arena in loaded-image extent and overlap checks.

### Client entry and early-termination ABI

Enter the same linked `.user_client_code` image once in each qualification boot.
At the first CPL3 instruction, RDI carries `launch_mode: u64`; every other
non-RSP GPR is zero. RSP points into the granted user stack. The entry shim
must establish System V function-entry stack alignment before entering Rust.
The mode is not a private-page field or a grant. Seed A/E1, Seed B/E1 and
Seed A/E2 all use mode 0; no run patches the client image or private state
after launch to select a path.

PT[0..3] map code, private state, exchange and stack respectively. Initial
RSP is 0x400000003ff0; the entry shim's call gives Rust RSP=0x400000003fe8.
PT[4] is an upper guard and controlled fault target, not a downward stack
overflow guard: the exchange page immediately below the stack is writable.

| Initial RDI | Required client behavior |
|---|---|
| 0 | Validate Response 1, commit private state, derive Request 2, validate Response 2, then call `sys_client_exit(0)`. |
| 1 | Validate Response 1 and commit private state, then call `sys_client_exit(1)` without Call 2. |
| 2 | Validate Response 1 and commit private state, then perform the authorized guard read without Call 2. |
| Other | Call `sys_client_exit(0x10)` before any service request. |

Only exit code 0 denotes successful two-call completion; 1 denotes an
intentional one-call exit. Codes 0x10 (invalid mode), 0x11 (invalid Call 1
response) and 0x12 (invalid Call 2 response) denote client errors, not
successful qualification. A nonzero status, wrong sequence or nonzero reserved
response word is invalid. The oracle checks the outcome and supervisor call
counters independently; an exit code is not proof that Odin ran.

Reserve `CLIENT_GUARD_VA = 0x0000400000004000` (client user PT[4], P=0).
In mode 2 a labeled assembly instruction reads a qword at that address;
it is followed by `ud2` if the load unexpectedly returns. Only the CPL3
non-present **read** at the ELF-resolved load RIP qualifies:
`Faulted(vector=0x0e, ec=0x4, cr2=CLIENT_GUARD_VA)`, with the committed
Call 1 witness visible before scrub. A fault at the fallback instruction
does not qualify. The witness stores must be observable at the next entry;
the syscall, exit and guard shims must not promise the compiler that they
cannot observe memory.

### Supervisor frame aperture

Reserve kernel PT[510], VA `0xffffffff803fe000`, exclusively as `SUPERVISOR_CLIENT_APERTURE`. Keep PT[511] at `0xffffffff803ff000` for xAPIC. Require `__kernel_loaded_image_end < 0xffffffff803fe000` in both the linker and the ELF validator for every build profile. Prior ends (`0xffffffff80222000` production; `0xffffffff8022c000` ADR 0032 fixture) are observations, not new pins.

Do not share supervisor PML4[511]'s child chain. Give the client its own PDPT, PD and kernel PT for this slice. Map only the supervisor entry/return trampoline, entry stacks, descriptor tables and exception-entry dependencies needed across the root transition, with supervisor permissions. Include any required pre-pivot scratch in this inventory. Never install a client kernel PT[510] leaf. The existing post-session timer and prior fixture root layouts retain their own authority.

During setup, walk the three linker backing VAs in both roots: all must be non-present. Also enumerate present leaves (including any large mappings) that cover the three PFNs: allow only their assigned client user mappings and the currently authorized supervisor aperture mapping. Checking just the three linker VAs cannot exclude an alias elsewhere.

| Stage | Permitted access and required evidence |
|---|---|
| Initialize | Under the verified supervisor CR3 with CR0.WP=1, map one expected PFN at a time, supervisor-only, RW, NX, non-global. Zero each full frame, initialize only the seed input, then verify its exact initial contents. While a leaf is present, walk the same VA in both roots: require the expected PFN and flags in the supervisor root and a zero PT[510] in the client root. |
| Service and witness | On entry pivot to a safe supervisor stack and capture/validate the full incoming client CR3 before switching to the verified supervisor root. Walk the **client** tables for the entire authorized exchange span, check root, permissions and PFN, and transfer through the aperture. Copy-in needs only RO; enable RW for bounded copy-out after successful Odin evaluation and a fresh walk and response-owner check. Map the private page **RO** only for the specified witness. No physical address or owner tag enters a user message. |
| Revoke and scrub | Invalidate the grant and make the client non-runnable; remove its user leaves before scrubbing. Map each mutable frame RW in turn, zero all 4,096 bytes, and OR-reduce 512 volatile qword readbacks per frame. Set `scrub_verified` only after all 1,536 qwords read zero. Removing a PTE alone is not erasure. |
| Continue | Clear the aperture leaf and invalidate its translation after **each** use, before remapping and before any return to user code or Odin. Invalidate on installation as well. Verify no live mapping to a retired mutable frame in either root; account for cached translations before any root reuse. Resume only on the supervisor root with the aperture closed. |

### Fixed layout and operand admission

Each record is 32 bytes: four little-endian `u64` fields in `#[repr(C)]` order. The offsets in the header are relative to the record base.

| Record base (client VA) | +0x00 | +0x08 | +0x10 | +0x18 |
|---|---|---|---|---|
| Request: `CLIENT_EXCH_VA + 0x000` | op | seq | operand | reserved (0) |
| Response: `CLIENT_EXCH_VA + 0x080` | status (0 on success) | echoed seq | value | reserved (0) |
| Private: `CLIENT_PRIV_VA + 0x000` | seed | private_state_after_1 | calls_completed | last_response |

Only the private seed is initialized nonzero before launch. Rust increments `calls_completed` and caches the response value after each successful call. The live service reads only the request slot and writes only the response slot; the private witness is evidence, not dispatch input.

After copy-in and owner validation, admit only the following request tuples in the corresponding transaction phase:

| Operation | seq | reserved | Admitted operand |
|---|---:|---:|---|
| 1 (CALL1_INIT) | 1 | 0 | `0x1020_3040`, `0x2040_6080` |
| 2 (CALL2_COMMIT) | 2 | 0 | `0x2042_6E8C`, `0x4082_CD0C`, `0x2043_6E8A` |

Any other tuple, including a nonzero reserved word, rejects before Odin evaluation with zero copy-out bytes for that request. This allowlist governs only the ADR 0033 observation; ADR 0032's 0..65535 operand domain is unchanged.

### Grant, state and termination

Bind the active grant to supervisor-owned context, generation, root and frame identity. Keep it active across a normal SYSRET; retain the user stack and private state. Zero transient request/response shadows and their sidecars before every SYSRET. Neither the private witness nor a caller-supplied identity is an input to Odin dispatch. Preserve wrong-request-owner rejection before service, wrong-response-owner rejection before any destination store, and invalid-operand rejection with no copy-out.

Call 1 returns before Rust writes `private_state_after_1` at `CLIENT_PRIV_VA + 0x008` under `client_cr3`. Capture it once on the **next** supervisor entry: Call 2, early exit, or the authorized fault. Under `supervisor_cr3`, map `PA_priv` at PT[510] with P=1, RW=0, U/S=0, NX=1, G=0 and CR0.WP=1. Read the qword at `SUPERVISOR_CLIENT_APERTURE + 0x008` (`0xffffffff803fe008`), then immediately clear PT[510] and execute INVLPG for the aperture VA. This is a pre-scrub readback, not an inference from Request 2.

Voluntary exit and the exact controlled CPL3 guard-read fault share teardown. Latch and validate entry provenance first; for the fault require the active grant, client CR3, authorized fault site, vector 14, EC=0x4 and exact guard CR2. Unrelated faults do not acquire a continuation. Retire the generation for the launch, clear active ownership, and probe the same live authorization gate with the retired identity: require `REJECT_REVOKED_GRANT` with no additional Odin calls or copy-out stores. Clear shadows, sidecars and live client pointers; retain only bounded receipt values. Both paths reach the named continuation exactly once with a typed exit or fault outcome. Failed cleanup cannot claim recovery.

## Qualification

Use the same linked client bytes and launcher for the three two-call cases. Salt is supervisor-owned, invisible to the client except through the designated valid field of Response 1; it must not enter startup memory or independently alter Call 2 service semantics. The independent host oracle checks exact Request 1, Response 1, private-state witness, Request 2 and Response 2, not merely inequality.

| Case | Required distinguishing outcome |
|---|---|
| Default: Seed A, E1 | One launch, two service calls and copy-outs, voluntary exit, rejected retired grant, verified scrub, one Odin continuation, then `KOZO_RUNTIME_RETURN_OK`. |
| Seed B, E1 | Only the initial seed differs; both requests, both responses and the private witness differ from default as predicted. |
| Seed A, E2 | Initial client state and Request 1 match default. Changing only the supervisor response input changes Response 1, the private witness, Request 2 and Response 2 to their exact predicted values. A seed-only computation cannot satisfy both runs. |
| Exit after Call 1: Seed A, E1 | Witness the mutation at exit; require the exit outcome, one Odin call and one copy-out even after the denial probe, full scrub and one continuation. |
| Fault after Call 1: Seed A, E1 | Witness the mutation at fault entry; require the authorized fault outcome, the same unchanged counters, full scrub and one continuation. No return to the faulting client. |

### Pre-observation oracle

Use unsigned `u64` arithmetic with addition modulo 2^64. Seed A is `0x1020_3040`; Seed B is `0x2040_6080`. Only Call 1 uses the selected supervisor salt (E1 = `0x0001_0003`; E2 = `0x0002_0005`). Call 2 always uses `CALL2_MASK = 0x0001_0003`, independently of that selection.

```text
Rust: request_1             = seed
Odin: response_1            = (request_1 ^ salt).wrapping_add(0x0100)
Rust: private_state_after_1 = seed.wrapping_add(response_1) ^ 0x0F0F
Rust: request_2             = private_state_after_1.wrapping_add(0x0001_0000)
Odin: response_2            = (request_2 ^ CALL2_MASK).wrapping_add(0x0200)
```

Expected values below are request operands and response values, not whole records. All upper 32 bits are zero. A dash means no second transaction, not a zero-valued transaction.

| Case | request_1 | response_1 | private_state_after_1 | request_2 | response_2 |
|---|---|---|---|---|---|
| A / E1 | 0x1020_3040 | 0x1021_3143 | 0x2041_6E8C | 0x2042_6E8C | 0x2043_708F |
| B / E1 | 0x2040_6080 | 0x2041_6183 | 0x4081_CD0C | 0x4082_CD0C | 0x4083_CF0F |
| A / E2 | 0x1020_3040 | 0x1022_3145 | 0x2042_6E8A | 0x2043_6E8A | 0x2042_7089 |
| A / E1, early exit or fault | 0x1020_3040 | 0x1021_3143 | 0x2041_6E8C | - | - |

These are independently calculated expectations. The selector-gated guest receipts above matched them on both profiles; this does not qualify a supported default launch.

## Consequences and governance

The default production ELF and boot evidence will need new qualification; this proposal changes neither the published v1.4.0 baseline nor release numbering. At acceptance, reconcile [architecture](../ARCHITECTURE.md), [invariants](../INVARIANTS.md), [security](../SECURITY_MODEL.md), [contracts](../CONTRACTS.md) and [validation](../VALIDATION.md) with the exact new launch, fault and continuation authority. Scope the client-object, ELF/paging and lifecycle validators separately from the legacy fixed-probe and ADR 0029/0032 controls.

This decision does not provide an independent loader, a scheduler, concurrent clients, stale-generation protection while a successor grant is active, or cross-reboot generation uniqueness.
