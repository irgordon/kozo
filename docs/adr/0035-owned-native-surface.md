# ADR 0035: One owned native surface and two keyboard events

## Status

Accepted. The selector-qualified exit claim is **one owned native surface, two hardware-delivered
input events, verified pixels, and clean relaunch** on the two tested QEMU
profiles. The published v1.4.2 default boot is unchanged.

## Context

[ADR 0034](0034-two-images-one-kernel.md) runs two external native images in
sequence. Reclaiming their RAM does not erase pixels on a display or remove
queued keyboard bytes. [Phase 3A](../PHASEMAP.md#forward-application-phases)
requires an application to respond to actual emulated input. Neither guest
serial messages nor a host write into a guest event queue proves delivery.

## Decision

Keep this path behind an observation selector. Use one 32 x 32 surface of
four-byte pixels in a page-aligned RW, non-executable `.bss` page of the
client image. It counts toward the four image frames. Do not grow the
32 KiB module slots or seven-frame arena or share the private, exchange or
stack pages at PT[16,18,20]. The client never maps device memory.

**Display handoff.** Before the CR3 switch, obtain one framebuffer through
Limine's framebuffer request and get the bootstrap HHDM offset through a
selector-only request. Reject missing responses, address subtraction
underflow, unsupported pixel formats or invalid geometry. Require 32 bpp
with nonoverlapping supported RGB masks; check width, height, pitch and all
byte-span arithmetic without overflow. Cap the mapping at 4 MiB and require
it to contain the complete owned rectangle. Validate the physical range as
framebuffer memory. Reject a range that would expose unrelated bytes through
page rounding. Clear retained response pointers, bootstrap VA and HHDM offset;
do not modify bootloader-owned descriptors or install a permanent direct map.

Map the scanout pages in a dedicated governed-root range, supervisor RW+NX
and non-global, outside the arena-only PT[510] aperture. For 4 KiB leaves
with PAT=0 and PWT=PCD=1, check that PAT entry 3 selects UC; do not rewrite
the PAT MSR. Reject an unsupported cache setup or alias. Verify absence of
the device frames from the application root, not just absence of one VA.

**Presentation authority.** Bind one grant to the active owner, generation,
root, aligned surface VA, expected image PFN and supervisor-chosen display
rectangle. On each present, validate the grant and freshly walk the surface
VA to its admitted user RW+NX frame. The caller supplies surface coordinates,
not device addresses. Require nonzero dimensions and full containment in
both source and destination (for example, check `w <= 32 - x` only after
checking `x < 32`). Odin validates the whole request before the first device
store. Never clip a partially valid request. Count rejected calls separately
from actual client pixel stores; do not count supervisor clears as presents.

**Input.** Use bounded synchronous `POLL_EVENT` for the active owner. QMP
injects into the emulated keyboard; Ring 0 reads i8042 status at 0x64 and
data at 0x60 only when output is available. Establish translated Set 1 on
the tested controller. Deliver A/B make bytes (0x1e/0x30) once per press;
consume their breaks (0x9e/0xb0) and discard auxiliary, extended and
non-key sequences without treating a suffix as a fresh make. Return EMPTY
when no eligible event is ready. Bound drain work; exhaustion is not proof
of an empty controller. Drain at startup and slot boundaries, record
`input_drained_bytes`, and reset decoder state. The host releases keys and
quiesces injection during teardown. This is polling, not an IRQ wakeup.

## Qualification in order

1. **Devices only.** No visual client. On q35/TCG with headless display,
   draw an asymmetric multi-row RGB pattern. Compare decoded PPM pixels at
   independently predicted coordinates. Observe EMPTY, inject A then B on
   separate guest-ready handshakes, and check makes, releases and final drain.
   Require Ubuntu QEMU 8.2.2 and local QEMU 11.1.2 replay of the same ISO
   before adopting the device configuration or enabling presentation.
2. **Authority.** Present an interior subrectangle and one pixel at (31,31).
   Check neighboring pixels. Cross the edge by one pixel with contrasting
   source data, then probe a retired handle. Each rejection increments
   `fb_rejects`, has zero `fb_writes` delta and leaves the screendump unchanged.
3. **Causality and reuse.** Boot identical kernel and client bytes with A/B
   and B/A. Capture Frame 0 and each presented frame before the next injection.
   Require distinct A and B rasters matching host expectations; A must match A
   across event positions, and B must match B. After revocation, independently
   verify QMP physical zero readback of the retired RAM page
   (`ram_surface_scrub_or=0x0`) and an Odin clear of the entire owned display
   rectangle to a fixed backdrop distinct from every client color. Capture
   that backdrop and unchanged surrounding pixels **before successor launch**
   (`fb_teardown_clear_ok=1`). Require input EMPTY and stale-handle denial,
   then observe the second client present in the same boot.

## Gate 3 qualification contract

Boot **one ISO** twice per
QEMU profile. Only the host injection order changes. The kernel must not
receive an order flag. Both modules have one RX page and one full RW surface
page. They use the same display box and reclaimed physical pool, but distinct
owners and generations. Gate 2's input-free rejection controls still stand.

Use eight full-screen captures: baseline, INIT, key 1, key 2, clear 1,
stale denial, CLIENT2, clear 2. The backdrop is RGB 102030. Every present
writes all 1,024 pixels of the box at (64,48); no pixel outside it changes.
For each image, use the following two RGB colors (left 16 columns / right
16 columns): INIT 505050/707070, A e41820/f4c018, B 1434f0/14d82c,
CLIENT2 f0f0f0/381048. Neither event number nor slot number is an input
to the interactive client's color selection. The host predicts every RGB byte.

**Wire format.** Each row below is one `KOZO_P3A_G3_<tag>` line followed
by the listed fields as ordered, single-space-separated `key=value` tokens
and LF. No extra keys, records, leading zeros on decimal numbers, or trailing
spaces. Addresses and owners use `0x` plus 16 lowercase hex digits; raw key
bytes use two hex digits after `0x`; zero OR results and aperture PTEs use
`0x0`. Other numbers are unsigned decimal. The oracle matches the exact
Gate 3 subsequence inside the post-timer/pre-capability window, rejects
out-of-window Gate 3 records, and requires the subsequent runtime return.
Existing ADR 0034 lifecycle records are not Gate 3 records.

| Tag | Fields in wire order |
| --- | --- |
| LAUNCH | slot gen owner root_pa surface_va surface_pa |
| EMPTY | slot gen next_event result |
| KEY | slot gen event make break key |
| READY | stop phase gen client_fb_writes supervisor_clear_writes aperture_pte |
| RECLAIM | slot gen reclaimed_frames scrub_qwords ram_surface_scrub_or scrub_or user_leaves_or grant_state |
| DRAIN | retired_gen drained_bytes make break result |
| STALE_DENY | active_gen probe_owner probe_gen decision opens_before opens_after writes_before writes_after active_grant_state |
| SUMMARY | launched exited delivered stale_denials client_fb_writes supervisor_clear_writes arena_qwords arena_or staging_qwords staging_or fb_unmapped aperture_pte final_grant_state |

**Exact order.** Slot numbers are 0 and 1; only successful admission mints
gen 1 and 2. Each READY is followed by a selector-only hardware debugger stop
in the governed root with PT[510] zero. The host arms the next stop *before*
resuming. READY does not by itself stop execution.

| Stop / phase | Records since previous READY, in order | READY gen / client writes / supervisor clears |
| --- | --- | --- |
| 0 BASELINE | none | 0 / 0 / 0 |
| 1 INIT | LAUNCH(0,1), EMPTY(0,1,next_event=1) | 1 / 1024 / 0 |
| 2 EVENT1 | KEY(0,1,event=1), EMPTY(0,1,next_event=2) | 1 / 2048 / 0 |
| 3 EVENT2 | KEY(0,1,event=2) | 1 / 3072 / 0 |
| 4 CLEAR1 | RECLAIM(0,1) | 1 / 3072 / 1024 |
| 5 STALE | DRAIN(retired_gen=1), LAUNCH(1,2), EMPTY(1,2,next_event=0), STALE_DENY | 2 / 3072 / 1024 |
| 6 CLIENT2 | none | 2 / 4096 / 1024 |
| 7 CLEAR2 | RECLAIM(1,2) | 2 / 4096 / 2048 |

EMPTY is a genuine client POLL_EVENT returning EMPTY, not a supervisor
observation. Each call does bounded work and preserves partial decoder state;
empty retries while waiting emit no additional wire records. KEY reports
actual A (1e/9e) or B (30/b0) make and matching break. After stops 1 and 2,
resume and inject one QMP press/release pair. No injection precedes that
step's EMPTY. Require AB[2] == BA[3], AB[3] == BA[2], and all four image
rasters distinct. Equality alone is insufficient: compare to predicted pixels.

After stop 3 resume and inject an extra A press/release in both boots. Slot 0
must never poll again. A bounded observation handshake waits for controller
output-full without consuming it. After revocation, RAM scrub and display
clear, drain the actual queued 1e/9e pair, count two bytes, reset the decoder
and confirm EMPTY before slot 1 admission. An absent or incomplete pair,
timeout, or exhausted drain fails qualification; host timing is not evidence.
At stop 4 QMP must already see zero in the surface PFN and all seven frames.

RECLAIM requires 5 reclaimed frames, 2560 scrub qwords, all ORs zero and
REVOKED. Compare both launched surface PFNs to the independently located
pool[1]. STALE_DENY must present the recorded retired owner/gen to the real
gate, return REJECT_REVOKED_GRANT and leave gen 2 ACTIVE. Sample actual
surface-aperture open and client store counters before/after: both unchanged.
SUMMARY follows stop 7 and device unmapping: 2 launches/exits, 2 delivered
events, 1 stale denial, 4096 client writes, 2048 clear stores, 3584 arena
and 8192 staging qwords with zero ORs, fb_unmapped=1, zero aperture and
REVOKED. At halt independently check the physical pool, user leaves and both
empty device page tables. Compare ISO/kernel/module hashes and every paused
PPM across the two emulator profiles; preserve the unset v1.4.2 pins.

## Qualification receipts

Each ISO below was built by hosted CI, booted on QEMU 8.2.2 and replayed
unchanged on QEMU 11.1.2. The three selectors are separate observations.

| Gate | Commit | Hosted ISO SHA-256 | CI / lint / portability |
| --- | --- | --- | --- |
| Devices | `6562ddd` | `0e37371687d69470e08db7bfde18ee72e4ad0ebf0f4fda487328434415f8cfc5` | 48191834311 / 48191843742 / 48191856762 |
| Surface | `b0df0b6` | `d1665125a1f637a68234d50225f49370cda58ae2e3721670d366eb21bbe5a90e` | 48207418599 / 48207429515 / 48207438719 |
| Interactive | `e012724` | `d336defb9ac7c63e035cb1b01a1975bccd9cc023e288ac36ae770bb51966c063` | [48211913224](https://github.com/irgordon/kozo/actions/runs/48211913224) / [48211922331](https://github.com/irgordon/kozo/actions/runs/48211922331) / [48211932114](https://github.com/irgordon/kozo/actions/runs/48211932114) |

All 16 Gate 3 captures matched the host's full-screen predictions and the
other emulator's captures. The drain consumed 1e/9e before gen 2 polled
EMPTY. The stale probe left surface-aperture opens at 3 and client writes
at 3,072. Gen 2's presentation brought client writes to 4,096; supervisor
clears totaled 2,048. QMP found the arena zero at both clear stops and at
halt. The framebuffer page tables were empty at halt, not at the first clear.

## Consequences

Keep the v1.4.2 default ELF and probe-page pins unchanged. This decision
does not provide direct CPL3 MMIO, a permanent HHDM, a compositor, IRQ-driven
input wakeup, a general GUI stack or a Linux ABI. No ADR is superseded.
A future Linux profile starts with a measured
unmodified binary, not a preselected loader expansion.
