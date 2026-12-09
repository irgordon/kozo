# ADR 0036: One static Linux x86-64 echo workload

## Status

Proposed. The Linux reference is measured; none of the three KOZO gates below
is qualified. This proposal does not change the default boot or the native ABI.

## Reference decision

Use the unmodified sbase 0.1 `echo` ELF, **34,496 bytes**, SHA-256
`7494fc2896b3c2718414d92bf93ce755e80b7536c7cae07494c663919098cd65`.
Rebuild with the pinned inputs and flags in [the measurement script](../../scripts/measure_linux_echo.sh);
verify the full hash before executing on Linux or packaging the same bytes as a module.
There is no KOZO-specific startup code, relink, or binary patch.
[Hosted run 48234770568](https://github.com/irgordon/kozo/actions/runs/48234770568)
at `9c24ff9` executed on Ubuntu 24.04 x86-64 (kernel 7.0.0-1018-aws);
the local Linux reference was Alpine 6.12.115. These are unsigned measurements.
Prefer this workload over the smaller prebuilt elftrunc: its success case
does not require opening, seeking or creating files.

## Image and initial stack

Keep module staging separate from mapped memory: cap the Phase 3B input at
64 KiB (16 pages), not 16 image frames. The pinned static ET_EXEC has nine
program headers, four PT_LOADs, no PT_INTERP or PT_TLS, and RW GNU_STACK.
Copy file bytes at their actual segment offsets and zero uncovered page bytes.
The disjoint, page-rounded user ranges are:

| Virtual span (half-open) | Rights | Frames |
| --- | --- | ---: |
| `[0x400000,0x401000)` | R, NX | 1 |
| `[0x401000,0x407000)` | RX | 6 |
| `[0x407000,0x408000)` | R, NX | 1 |
| `[0x408000,0x40a000)` | RW, NX | 2 |

The last segment starts at `0x408fb0`, not its page boundary. Use PML4[0],
PDPT[0], PD[2] for the image; do not replace ADR 0034's native PML4[128] path.
Allocate ten image frames **plus two contiguous virtual RW+NX stack pages**.
Leave one non-present guard page on each side. The pool therefore needs 12
client frames (48 KiB), excluding staging and page tables; neither guard
consumes a frame. Gate 1 must walk both stack leaves and both absent guards,
then verify zero across all 6,144 client-pool qwords after reclamation. Enforce W^X
and G=0. PML4[511] contains only the audited supervisor transition subtree
(at most seven leaves), never the governed PT[510] aperture.

IRETQ enters `0x4010d5` with IF=0, RDX=0 and 16-byte-aligned RSP at argc=2,
followed by pointers to in-stack NUL-terminated strings `echo` and `hello`,
a null argv terminator, a null envp terminator and tag/value pairs:
`AT_PHDR=0x400040`, `AT_PHENT=56`, `AT_PHNUM=9`, `AT_PAGESZ=4096`,
`AT_ENTRY=0x4010d5`, `AT_SECURE=0`, `AT_RANDOM` pointing to 16 readable
stack bytes, and `AT_NULL=0`. This vector was **sufficient**, not proven
minimal. Do not compare random bytes or stack addresses across boots. The
local two-seed control below supports using a fixed seed for this fixture
only; hosted run 48234770568 retained Linux's random bytes. Neither test
establishes that canary initialization is the only use of those bytes.

**Stack sizing evidence.** On Alpine x86-64 Linux 6.12.115 under QEMU 11.1.2,
the pinned ELF ran with the reduced auxv, empty envp, both argv[0] spellings,
and seeds 00..0f and ff..f0. All eight runs matched the expected output and
exit status. A tracer sampled RSP at each user instruction boundary and filled
16 KiB below entry RSP with 0xa5 before execution. The last column reports
the lowest byte differing from that sentinel immediately before exit_group;
it cannot detect a same-value store or a subsequently restored byte.

| fd 1 | Deepest syscall-stop RSP | Deepest instruction-stop RSP | Deepest observed write |
| --- | ---: | ---: | ---: |
| Writable | 424 B | 464 B | 456 B |
| Read-only (EBADF) | 1,088 B | 1,240 B | 1,240 B |

For KOZO's compact startup layout, reserve 208 bytes at the stack top:
40 for argc/pointers/terminators, 128 for auxv, 16 for AT_RANDOM, and
11 or 14 for both NUL-terminated strings, rounding up to 16-byte alignment.
Set entry RSP to stack_top minus 208. The larger measured depth then leaves
6,744 bytes below the observed low point. One page would fit these samples;
8 KiB is a bounded design margin, not a measured minimum or a bound on
other workloads. The Ring 0 exception and IRETQ frames do not use this budget.

## Personality and lifetime

Select the personality at admission, not by guessing from syscall numbers.
Leave `contracts/syscall_catalog.v0.json` unchanged. Unlike native SYSRETQ,
preserve **all** user GPRs including RSP except RAX (result), RCX and R11
(architectural SYSCALL clobbers). Validate the return RIP and stack against
the active descriptor. Save the original supervisor IA32_FS_BASE; start each
client with FS base zero. Restore the supervisor value on every syscall or
fault entry before kernel TLS use, install the client value last on return,
and clear the saved client value and verify supervisor restoration on teardown.

| Linux number | Bounded behavior |
| --- | --- |
| 158, arch_prctl | ARCH_SET_FS (0x1002) saves a lower canonical user base at most 0x00007fffffffffff and returns 0. Reject invalid bases; other subcodes return -EINVAL. The measured base was 0x4097b8 despite no PT_TLS. |
| 218, set_tid_address | Return profile TID 1. Do not retain or later write through the pointer. No threads or futex semantics. |
| 16, ioctl | Open fd 0, 1 or 2 returns -ENOTTY; invalid or closed fd returns -EBADF. The measured request was TIOCGWINSZ. |
| 20, writev | Check open/write rights first (-EBADF). Validate count, lengths and checked sums (-EINVAL). Walk both the iovec array and every nonempty user slice page by page via the bounded supervisor aperture (-EFAULT on invalid memory). Validate capture capacity and all spans before appending any bytes to per-incarnation stdout/stderr. |
| 3, close | Mark the open descriptor closed; return 0, or -EBADF if invalid or already closed. |
| 231, exit_group | Does not return. Record status & 0xff, revoke authority, restore CR3/MSRs, scrub frames and descriptor state, then unwind. |

Return -ENOSYS (-38) for every other number. These are workload-scoped
rules, not general Linux implementations of the six calls.

With fd 1 writable, the observed post-execve order was 158, 218, 16, 20,
3, 231: FS installation succeeded, the tty probe returned -ENOTTY, and
writev returned 6. With fd 1 open read-only, writev returned -9 and the
diagnostic added five successful writev calls on fd 2 before close and
exit_group. It added no syscall number. Keep fd 2 writable, stdin on
/dev/null and extra fds closed in both reference runs. Capture capacities
must also accommodate the longer /e/echo diagnostic.

## Qualification gates

1. **Admission only.** Walk all ten image leaves and guarded stack, inspect the entry stack, and force a malformed or overlapping segment after acquisition. Verify rollback with zero generations minted, no mappings and QMP zero readback of the entire pool.
2. **Mechanics.** Test preserved registers, FS base on entry/return/fault/teardown, unsupported calls and guard-fault termination. An unmapped iovec or late invalid slice must produce -EFAULT and no output; a read-only fd must reject before reading the iovec.
3. **Differential.** Use the same kernel and pinned module for success then failure and the reverse order. Reset fd rights and capture buffers on each launch. Run native Ubuntu in the same CI job, then replay the hosted KOZO ISO on QEMU 8.2.2 and 11.1.2. Compare exact stdout, stderr, exit and ordered post-execve syscalls/results. Normalize only the positive native TID to profile TID 1; treat exit_group as non-returning. Success writes `hello\n`, no stderr, exit 0. Read-only fd 1 gives -EBADF, empty stdout, `echo: ferror <stdout>: Bad file descriptor\n` on fd 2 and exit 1. Repeat with argv[0]=`/e/echo` to test the changed diagnostic prefix. Require terminal physical zero readback and the unchanged v1.4.2 default ELF and probe-page pins.

This supersedes no ADR and claims no general Linux ABI, POSIX, VFS or GUI
support. [Compatibility policy](../COMPATIBILITY.md#future-linux-userspace-profile)
governs any later claim.
