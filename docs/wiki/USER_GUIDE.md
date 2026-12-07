# User Guide

KOZO v1.4.0 runs a fixed governed runtime demonstration with exactly two
sequential user sessions. Using KOZO means booting its ISO in QEMU and
observing serial evidence. It does not accept keyboard commands and does not
provide a shell or graphical interface.

## Current Release

[KOZO v1.4.0](https://github.com/irgordon/kozo/releases/tag/v1.4.0) was
published from `a44d663d` and packages the runtime at `3df51ec`. See the
[release notes](../releases/v1.4.0.md) and [download instructions](GETTING_STARTED.md).
Historical v1.1.0 (`a5226635`) used wire v2 and ended after 52 markers.

## What Happens When KOZO Starts

Limine loads KOZO in a virtual x86-64 computer. The kernel prepares a controlled
stack and memory region, initializes required CPU state, and activates fixed
page tables.

It then prepares one fixed kernel-to-user path. Odin runs a three-iteration
loop. KOZO executes the fixed user transaction twice through one static
context. Each session receives a fresh kernel-owned identity, uses the first service
result to request a fixed configuration value, validates both responses, and
clears and verifies its transaction state. After both sessions finish, one
timer interrupt returns to the same user context. KOZO checks the stack
scrub, completes two internal kernel operations, and halts.

## What the Runtime Proves

The accepted path proves that:

- the kernel reached its assembly entry;
- controlled stack, memory, CPU, and paging initialization succeeded;
- fixed descriptor and interrupt tables supported two bounded user sessions;
- each session consumed two dependent service responses;
- the first session left no authority or transaction state for the second;
- Odin completed a bounded loop and two governed kernel operations;
- all successful paths converged on the final halt loop.

This is a narrow demonstration. It does not prove a general application or
process environment.

## What the Output Means

The serial lines beginning with `KOZO_` are ordered evidence that each accepted
runtime stage completed. They are progress markers, not commands or an
interactive user interface.

The sequence groups into startup, memory and CPU setup, paging, user-mode
entry, fixed request handling, internal capabilities, runtime return, and halt.
The authoritative marker order is owned by the runtime evidence taxonomy
contract; the plain-language purpose is explained in
[Runtime Evidence](../RUNTIME_EVIDENCE.md).

## How to Recognize Success

A successful summary reports:

```text
Outcome: pass
Blocker: none
Expected Marker: KOZO_RUNTIME_RETURN_OK
```

The metadata must count 54 ordered markers. The final serial marker must be:

```text
KOZO_RUNTIME_RETURN_OK
```

Do not treat an empty log, missing marker, or out-of-order sequence as success.

## Why QEMU Eventually Times Out

After the final marker, KOZO disables interrupts and repeatedly halts. There is
no shutdown service yet, so the bounded smoke script eventually terminates
QEMU. Exit status `124` can therefore accompany a successful run.

The timeout is successful only when the script first reports `Outcome: pass`,
no blocker, and the complete sequence through `KOZO_RUNTIME_RETURN_OK`.

## What the Fixed User Program Does

The current user-mode code is linked into the kernel image at a fixed address.
It is not loaded from a file and cannot be replaced by a caller.

In each session, the program confirms that it is running in user mode, submits
a fixed request through `int 0x81`, then uses the returned result to select
one of two public configuration values. A third wire entry acknowledges
that response. The two sessions make six wire entries; the separate timer
completion is the seventh `int 0x81` entry of the boot.

## What the First Service Returns

The response contains only bounded facts already known by the kernel:

- the current proven startup stage;
- the proven-stage mask;
- the controlled boot-memory size;
- the fixed loop limit, final count, and final accumulator;
- a mask of the fixed runtime features proven by the current path;
- the incremented operand used in the dependent query.

The response contains no kernel pointer, physical address, variable length, or
caller-selected field.

## What Users Can Experiment With Safely

- Re-run the hosted ISO and compare the marker sequence.
- Inspect `qemu_smoke.summary.txt` and the generated metadata.
- Inspect the released kernel ELF with the documented read-only tools.
- Build a local copy and compare its governed evidence with the release.
- Change a local source checkout only after reading the maintainer workflow.

Do not modify the published tag or hosted assets. A local experiment is not the
published release and must not be described as such.

## Current Limits

KOZO does not provide a desktop, window manager, settings application,
interactive terminal, shell, scheduler, persistent processes, general preemptive scheduling,
general-purpose userspace, general system-call interface, filesystem, drivers,
networking, dynamic virtual memory, executable loader, Linux or POSIX
compatibility, hostile user-code containment, stable public ABI, or production
readiness.

## Where to Go Next

- [Getting Started](GETTING_STARTED.md) for commands.
- [Troubleshooting](TROUBLESHOOTING.md) for failed runs.
- [Why KOZO](WHY_KOZO.md) for project value and scope.
- [Engineering Overview](ENGINEERING_OVERVIEW.md) for implementation.
- [Maintainer Guide](MAINTAINER_GUIDE.md) before changing the repository.
