# ADR-0025: Bounded dependent Ring 3 service chain

## Status

Proposed, 2026-12-02. Baseline: `1149f2edf050c33b033bb309705f97502e65663f`.
This is a contract proposal, not runtime authorization or evidence of a new release.

## Context

The current kernel already resumes a fixed Rust response consumer once per
session. Its next interrupt can only finish the transaction. A second service
is useful here specifically because its input must come from a checked first
response. Repeating a fixed request or counting more markers would not prove
that dependency.

## Decision proposed

Use wire format 3. Keep two fixed sessions, one static context, no new user
mappings, and one vector. Each successful session must execute exactly the
following chain; failure may end it earlier.

| Prior count | Required live phase | Accepted post-interrupt RIP | Action on success |
| ---: | --- | --- | --- |
| 0 | REQUEST_PENDING (0) | Initial requester return label | Validate the seeded operand and request; compute operand + 1; publish the checked response; resume Consumer 1. |
| 1 | DEPENDENT_QUERY_PENDING (3) | Consumer 1 return label | Validate Step 1 and the dependent query against supervisor shadows **before** calling the second Odin service; publish its checked response; resume Consumer 2. |
| 2 | FINAL_RESPONSE_READY (4) | Consumer 2 return label | Revalidate retained inputs and both responses, verify final consumption, clear transaction storage, then record CONSUMED (2) with count 3. |

Ring 0 dispatches by its own phase, never by a user-supplied code pointer or
register syscall number. Entry requires ACTIVE lifecycle, a valid identity,
the matching prior count and the exact saved frame. A fourth entry fails
regardless of the aggregate count. Only after recording terminal count/phase
may Ring 0 finish the lifecycle, commit one result, verify CLEARED, and
record the outcome. Validate and reset the result before reuse. Six interrupt
entries and four resumes are totals for **two successfully completed sessions**.

Phase 1 is reserved to the historical RESPONSE_READY protocol. CLEARED is
lifecycle 4, not a transaction phase. The 128-byte context retains format 1
and 16-byte alignment. Its cleared bytes retain only version 1, size 128,
and lifecycle 4. Phase zero in an inactive record conveys no authority.
The context's immutable request identifier remains 2; service 3 is selected
by the dependent phase and its wire header, not by rebinding the context.

### Wire and state ownership

Seed the public operand only after initial storage clear/readback. Keep the
expected operand in Ring 0: session 1 uses 7 (result 8, selector 0, value
4096); session 2 uses 8 (result 9, selector 1, value 2). The values disclose
no kernel identity; they do distinguish the two demonstrations. User writes
cannot change the authoritative operand.

The [wire contract](../../contracts/fixed_user_request_boundary_contract.v2.json)
partitions the full data page and names the wire fields, padding and live
windows. Preserve the first request and response, and the intermediate
record's separate format version 1 and record ID 1. Neither its sequence
nor its selected status value is an operand echo. New slots begin at offsets
0x180, 0x1c0 and 0x200. Only the fixture build uses the selector at 0x138.

Rust derives the query selector from the checked first result. Ring 0 copies
the complete query, checks it against retained supervisor data, and rejects
even an in-range selector of the wrong parity. Consumer 2 acknowledges the
second response; Ring 0 verifies each echoed field independently. Each
response digest covers the entire response, with no embedded self-digest.
The chain checksum is the first response digest XOR the selector (as u64)
XOR the config value. XOR is commutative, may be zero, and authenticates
neither a caller nor execution order.

All three entries require fixed-span mapping checks before user-memory
access. Copy input before interpreting it; Odin reads only validated Ring 0
shadows. Keep the Step-1 status snapshot and every-field checks from the
96-byte protocol. Validate the seeded operand and all still-live slots
against the retained shadows at terminal consumption.

### Frames and revocation

All three interrupt frames must be exactly at TSS.RSP0 minus 40 with
CS 0x23, SS 0x1b, RFLAGS 0x2, user RSP 0x0000400000002ff0 and the
phase-specific post-int RIP. Construct each outgoing frame first; zero
all 15 non-RSP GPRs before the initial iretq and both resume iretqs. Verify
them at the first CPL3 instruction, before the adapter changes registers.
Inputs and results travel in fixed slots. No extended-state hygiene claim
follows from a GPR check.

Invalid transactions use the transaction failure wrapper, not an exception
sink. Safety-gated revocation must cover the complete user pages and all
reusable supervisor state, including every new shadow. Validate backing,
permissions and non-overlap before cleanup writes and verify zero readback.
ADR 0022/0024 recovery still requires the original armed site, ACTIVE,
REQUEST_PENDING and prior count zero, in addition to all vector-specific
predicates. Neither later phase is recoverable. A nonmatching #PF keeps
primary outcome 103 and its independent ADR 0023 disposition; #GP remains
102, #DF remains terminal. #UD retains its own rejection taxonomy.

## Consequences and governance

The proposed [context](../../contracts/fixed_user_execution_context_contract.v1.json)
and [session](../../contracts/bounded_repeated_user_session_contract.v1.json)
contracts version the live budget, not the cleared representation. No existing
contract or ADR is superseded **now**. Adoption requires reconciling
[INVARIANTS §§18–19 and 21](../INVARIANTS.md) with retained Step-1 data,
the third entry and second resume; architecture, validation, fault-cleanup
evidence and the v2 runtime validators must agree before claiming v3.
Preserve the historical authorities for their respective protocols.

Contract tests check layouts, cross-contract counts and admissible phase/count
pairs. Future runtime qualification must separately show both real selector
paths, their registered entry points, returned values and cleanup. No new
marker count, public ABI, scheduler, asynchronous interrupt or release is
defined by this proposal.
