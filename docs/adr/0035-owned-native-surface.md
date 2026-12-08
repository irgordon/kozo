# ADR 0035: One owned native surface and two keyboard events

## Status

Proposed. The exit claim is **one owned native surface, two hardware-delivered
input events, verified pixels, and clean relaunch** on the two tested QEMU
profiles. None of the gates below is a qualification receipt.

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

## Consequences

Keep the v1.4.2 default ELF and probe-page pins unchanged. This proposes no
compositor, arbitrary device access, scheduler, general input stack or Linux
ABI. No ADR is superseded. Before acceptance, record the native service
contract, ownership and teardown invariants, and dual-profile evidence in
the governing documents. A future Linux profile starts with a measured
unmodified binary, not a preselected loader expansion.
