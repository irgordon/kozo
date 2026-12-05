# ADR-0026: Fixture-qualified CPL3 external timer delivery and return

## Status

Accepted design. Runtime qualification is separate from this decision.

## Context

A pending one-shot xAPIC timer provides a controlled external interrupt at
the first CPL3 instruction. Neither synchronous fault measurements nor the
wire-3 software interrupt establish its saved RFLAGS.

## Observation

Fixture commit `dd99b703be4015ca817c905eba0135ee64e49758`, parent
`32d38b642e1f85ed60261155a4bbd442ef83ef86`.
[Hosted run 47455175443](https://github.com/irgordon/kozo/actions/runs/47455175443)
built each fixture ELF twice from separate roots, compared the bytes, and
verified the ELF inside the ISO. The local replay used those downloaded ISO
bytes. Probe A seeds 0x202 and B seeds 0x203; neither seeds RF. Both enter
the same flag-neutral self-jump. The vector 0x20 gate is DPL0, type 0xE,
IST 0. The guest recorded IRR bank 1 = 0x1 before iretq with IF clear;
the pre-arm check required bit 0 clear. Trace evidence shows one hardware
vector 0x20 from CPL3 at the spin RIP in each replay.

| Probe | Hosted ISO SHA-256 | Embedded ELF SHA-256 |
| --- | --- | --- |
| A | `38959b46d19d387a7dd28af851366c6517420a36994103552f1c09b239544c3d` | `f39452373033ba16ccea8c2a03043da68c20c44a5acd5188553b8a73b28dc2bf` |
| B | `2355f69ce33179cda986b542c7415ece9a8cf191e44e088a5677ef041dcc37fc` | `81167a79f172edc0b9e342f1e02c4faec051898d1065404c5913b8dcce9061bb` |

QMP query-version: local 11.1.2, empty package; hosted 8.2.2, package
`Debian 1:8.2.2+ds-0ubuntu1.20`. Hardware-frame qwords below are in
increasing address order at TSS.RSP0 minus 40. The copied frame and live
stack matched via guest-virtual reads and independently translated physical
reads. The last column is the first-instruction PUSHFQ image in Ring 0,
not a reconstruction from the later halted registers.

| Probe | QEMU | RIP | CS | Saved RFLAGS | User RSP | SS | Ring 0 PUSHFQ |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A | 11.1.2 | 0x4000000000eb | 0x23 | 0x10202 | 0x400000002ff0 | 0x1b | 0x2 |
| A | 8.2.2 | 0x4000000000eb | 0x23 | 0x202 | 0x400000002ff0 | 0x1b | 0x2 |
| B | 11.1.2 | 0x4000000000eb | 0x23 | 0x10203 | 0x400000002ff0 | 0x1b | 0x3 |
| B | 8.2.2 | 0x4000000000eb | 0x23 | 0x203 | 0x400000002ff0 | 0x1b | 0x3 |

## Decision

Install a DPL0 vector 32 interrupt gate (IST 0). Normal boot cannot open a
timer window. Only an isolated fixture may map the xAPIC as supervisor RW,
UC (default PAT, PCD/PWT set), NX, and arm a one-shot. Pending IRR[32] with
IF clear must precede the initial iretq. Use all 15 non-RSP canaries and a
synthetic user flags seed. No user instruction must retire before delivery.

The stub rejects a non-user CS and saves 15 qwords ahead of the 40-byte
hardware frame on RSP0. The handler requires exact frame location, selectors,
entry RIP, user RSP, canaries, initial window state and a full flags-word
match (seed, or seed with RF). Mask and stop the timer while ISR[32] is set
and IRR[32] clear; EOI and read back ISR clear before restoring registers and
iretq. Fixture completion has a distinct post-capture RIP and cannot authorize
wire-3 dispatch. Host evidence pairs the timer frame with the measured QMP
profile and checks the resumed user snapshot independently. PUSHFQ masks RF
and VM in its stored image: it does not establish the live value of RF.

## Interpretation of the initial observation

The observed full saved words differ only by RF between these two TCG
profiles; the capture does not mask it. IF was set in all four user frames
and clear at handler entry. B preserved the synthetically seeded CF in the
stacked frame. These observations establish neither hardware-wide RF policy
nor interrupted arithmetic-instruction retirement. The stub halts; it does
not prove GPR restoration, EOI, successful iretq continuation, or scheduling.
The production int 0x81, #UD, and #PF contracts are unchanged.
