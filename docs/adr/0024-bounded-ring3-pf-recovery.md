# ADR-0024: Bounded Ring 3 page-fault recovery (fixture only)

## Status

Accepted decision; implementation requires dual-profile qualification. Baseline: v1.2.0, `aea6eb2c22a6fc2b1ea1a410878d9c67ada591fc`.

## Context

ADR 0023 revokes fixed session state before halting on an eligible user page
fault. Its permanent null-read control remains outcome 103. That control
executes XOR after POPFQ; its saved values 0x10046 and 0x46 are not clean
probe forms. ADR 0022 addresses #UD, not #PF.

## Decision

Recovery terminates one fixed session on a single authorized user read
fault and hands failure to validated supervisor control. It does not install
a mapping, retry the instruction, return to CPL3, or enable a production
fault site. A disabled #PF site always retains ADR 0023 terminal behavior.

- Latch CR2 into a supervisor register at entry before software memory
  access. Store a software shadow only after establishing write safety;
  scrub and read back that shadow on safe cleanup. This does not mean
  overwriting architectural CR2.
- Establish supervisor execution, frame location and fixed write-target
  safety before using the frame or clearing state. For this CPL3-to-CPL0
  transition the six qwords at RSP0 minus 48 are: error code, RIP, CS,
  RFLAGS, user RSP, SS.
- Require **CR2 == 0x0000400000004000** and **error code == 0x4**.
  The address is 4 KiB aligned and disjoint from the fixed code, data and
  stack pages. Require an absent target leaf on the governed user hierarchy;
  no interpretation of a protection or write fault as the authorized read.
- Require CS 0x23, SS 0x1b and the exact compiled user RSP. Validate the
  enabled linker-derived fixture RIP and its fixed RX backing before reading
  the instruction bytes. At the fixture anchor the load is exactly
  **48 8b 00** (MOV RAX,[RAX]). No #UD site may be enabled simultaneously.
- Compare the entire saved RFLAGS qword by literal equality: **0x2 or
  0x10002**, only at this bounded #PF fixture. No masking, RF adjustment,
  or additional accepted form. The guest does not detect the emulator.
  The harness separately requires 11.1.2 -> 0x10002 and 8.2.2 -> 0x2;
  the wrong pairing cannot qualify. QMP upstream triples identify profiles;
  package strings are provenance. Ordinary int 0x81 remains exactly 0x2.
- Validate active fixed-session identity, phase, transition count, initial
  one-shot record and trusted kernel continuation. Consume that continuation
  once; do not transfer via a cleared slot. Verify revocation before
  continuing supervisor policy. The faulting Rust program never resumes.

## Evidence

The earlier [null-read observation (run 46926705753)](https://github.com/irgordon/kozo/actions/runs/46926705753)
used commit `fc25d1d268812a41a1856a144460116f2ed0ff81` (parent
`aea6eb2c22a6fc2b1ea1a410878d9c67ada591fc`) to replay the qualified
`user_pf` fixture ISO, SHA-256
`55d9075feec5e689da8051fbc634f51c7d08a2a1a14b8c6aae5f7700cee5e60e`.
XOR zeroed EAX and set ZF and PF immediately before the null read (CR2 = 0).
The six saved qwords were error `0x4`, RIP `0x4000000000d5`, CS `0x23`,
RFLAGS `0x10046` (local 11.1.2) or `0x46` (hosted 8.2.2), RSP
`0x400000002fa0`, and SS `0x1b`. These are historical terminal-control
measurements, not accepted flags for the clean probe at `0x0000400000004000`.

The isolated observation fixture loads RAX with the probe VA, executes
`push 2; popfq`, then immediately executes the registered load. There is no
`nostack` assertion. Both pre-boot gates checked the linked ELF bytes, the
POPFQ and load instruction addresses, and the disabled #UD site.

| QMP version | Package | Saved #PF RFLAGS | Disposition |
| --- | --- | --- | --- |
| Local 11.1.2 | empty | 0x10002 | 103 / CLEANED_VERIFIED |
| Hosted 8.2.2 | Debian 1:8.2.2+ds-0ubuntu1.18 | 0x2 | 103 / CLEANED_VERIFIED |

Shared guest RIP: `0x00004000000000e0`; user RSP: `0x0000400000002fa0`.
These addresses identify this linked fixture, not a public ABI. One CPL3
hardware #PF was observed and no subsequent exception or reset. At the
verified terminal halt, RSP still identified the frame at RSP0 minus 48;
the virtual read agreed with the six physical qwords after translation.
CR2 at halt matched the fault trace. The physical four-level walk from CR3
showed the target leaf absent and the three fixed user leaves present.
The terminal PC and QMP memory readbacks confirmed CLEARED, empty result,
zero reusable storage, and an untouched #UD record. This proves a terminal
observation, not execution of a future CR2 entry latch or recovery path.

[Observation run 46935414860](https://github.com/irgordon/kozo/actions/runs/46935414860).
Both emulators booted fixture ISO SHA-256
`689c407e20164adbacf04b915e42cb27cca5217887f7f295aabd68457c329e93`;
its embedded kernel matched standalone ELF SHA-256
`fb4f7ea4f178b5d8115012f436c4ca3b056186317320b398838ec6766cc86ae9`.
Neither is a release asset.

## Fallback and affected authority

An ineligible #PF remains vector outcome 103. The first failed recovery
predicate and the ADR 0023 cleanup disposition are separate facts. Unsafe
entries must skip writes; failed readback must halt without claiming verified
cleanup. Neither returns to Odin or emits recovery-complete evidence.
A reserved-bit fault vetoes cleanup writes. #DF remains terminal without a
cleanup claim. Session-1 and session-2 qualification would use separate
executions, not two recoveries per boot.

Sections 17 and 21 of INVARIANTS permit this failure-only return. This
supersedes ADR 0023's terminal rule only for the armed, verified fixture.
The 35 existing controls, six terminal negatives and normal markers remain required.
