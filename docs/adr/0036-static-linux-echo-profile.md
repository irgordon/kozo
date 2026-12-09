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

## Gate 1 layout and receipts

Gate 1 admits but never executes. Use one external module per boot and the
same observation kernel for all cases. Allocate three separate page-aligned
regions: 16 supervisor RW+NX staging pages (65,536 bytes); 12 client frames
(49,152 bytes, no permanent supervisor alias); and eight supervisor page-table
pages (32,768 bytes). The five lower-side tables include the root itself:
PML4[0] -> PDPT[0] -> PD, with PD[2] -> image PT and PD[3] -> stack PT.
The other three tables form a dedicated PDPT/PD/PT under PML4[511]; they
do not share the governed leaf table. Mirror only the audited transition
leaves, not xAPIC or PT[510]. All other PML4 entries, including 128, are
zero in this root. The native and default roots keep their existing layout.

| Stack PT index | Half-open VA interval | Backing |
| --- | --- | --- |
| 0 | [0x600000,0x601000) | Lower guard, entry exactly zero |
| 1, 2 | [0x601000,0x603000) | Pool frames 10, 11; user RW+NX, G=0 |
| 3 | [0x603000,0x604000) | Upper guard, entry exactly zero |

Allocate image frames 0..9 in LOAD and page order. Other user leaves are
exactly zero. Entry RSP is `0x602f30`. In the 208-byte block there, put
the five prefix qwords at offsets 0..39 and the eight auxv pairs, in the
order above, at 40..167. Put seed bytes 00..0f at 176..191, then
`echo\0hello\0` at 192..202. Use guest VAs for all pointers and zero every
padding byte. The stack page below this block starts zero and is not staging.

**Matrix.** Build once; vary only module bytes. Verify the positive module
hash on the host. Negative fixtures use the same in-guest structural checks,
not an early hash mismatch or a fixture-specific rejection branch.

| Host case | Input change | Required outcome (dirty frames acquired) |
| --- | --- | --- |
| echo | None | Admit ten image and two stack frames (12); inspect, then reclaim |
| oversized | Pad module to 65,537 bytes | HANDOFF / OVERSIZE (0); copy no bytes |
| interp | Replace a NOTE with PT_INTERP | EHDR / INTERP (0); scan for interpreter before allocation |
| overlap | Move LOAD[1] back one page to overlap LOAD[0] | PHDR / OVERLAP (1) |
| wx | Add PF_W to LOAD[1] | PHDR / WX (1) |
| budget | Extend final LOAD memsz by 4096, requiring an eleventh image page | PHDR / IMAGE_BUDGET (10); reject before allocating page eleven |

**Wire contract.** Emit contiguous `KOZO_P3B_G1_` records between
`KOZO_POST_SESSION_TIMER_SCRUBBED` and `KOZO_CAPABILITY_DISPATCH_ENTER`,
then reach `KOZO_RUNTIME_RETURN_OK`. Each row below names a tag followed by
its exact ordered keys. Use single ASCII spaces, key=value, LF, no trailing
space. Addresses/PTEs: 0x plus 16 lowercase hex digits; 12-bit masks:
0x plus three digits; OR results: minimal lowercase hex. Counts and flags
are unsigned decimal without leading zeros. The host supplies expectations.

| Tag | Ordered keys |
| --- | --- |
| HANDOFF | status modules module_bytes staged_bytes limine_ptrs_zero |
| ADMIT | phdrs image_frames stack_frames alloc_mask root_pa pool_pa entry entry_pte rsp guard_lo_pte guard_hi_pte wx_ok transition_ok app_aperture_absent |
| STACK | argc envc aux_pairs stack_bytes argv_ok auxv_ok seed_ok padding_or |
| REJECT | stage reason phdr acquired_before_fail |
| RECLAIM | acquired reclaimed scrub_qwords scrub_or alloc_mask_after user_leaves_or aperture_pte |
| SUMMARY | admitted rejected gens_minted cr3_activations executed pool_qwords pool_or staging_qwords staging_or grant_state |

Success: HANDOFF(OK), ADMIT(9 headers, 10+2 frames, mask 0xfff), STACK
(2,0,8,208,1,1,1,0x0), RECLAIM, SUMMARY. Failure: HANDOFF, REJECT,
RECLAIM, SUMMARY; only oversize reports HANDOFF(OVERSIZE) and staged_bytes=0.
HANDOFF always reports the observed module count/length. REJECT uses the
matrix stage/reason; phdr is the zero-based failing index for PHDR, else 0.
RECLAIM must release exactly the acquired frames and verify 512 qwords per
frame. End with zero allocation mask, both user leaf tables clear, and the
governed aperture unmapped. SUMMARY counts one outcome, no generation,
no application CR3 activation and no execution; grant_state=NONE.

At a host-armed pre-reclaim stop independently walk the inactive root,
compare every image byte (including zero fill) and all startup bytes with
the host ELF/layout; prove app PT[510] absent while the governed aperture
is live. For post-acquisition failures observe the allocated frames and
copied data before cleanup. At halt inspect all 6,144 pool qwords and all
8,192 staging qwords for zero in every case, including early rejection.
Static page-table pages are not reclaimed payload. Require hosted 8.2.2
and unchanged-ISO local 11.1.2 replay plus preserved unset default pins.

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

## Gate 2 probe contract

Gate 2 qualifies mechanics, not Linux application compatibility. Build one
selector-only kernel and two external static probe ELFs (RETURN and GUARD).
Keep Gate 1's admission limits, stack and negative controls. Fit the probes
to its admitted image geometry; never embed their digests or instruction
offsets in dispatcher policy. Package one probe per ISO. Both profiles replay
both hosted ISOs unchanged. Neither probe is the pinned Gate 3 echo workload.

Start each boot with an active Linux grant, gen=1, fd 0 and 1 open read-only,
fd 2 open writable, both output captures empty. IRETQ uses the admitted entry
and an aligned startup RSP, IF=0, FS base=0. Set a probe-owned FS word in an
admitted RW page. The valid SET_FS call must let user code store and reload a
known nonzero value via FS:0; invalid calls must leave the installed base
unchanged. Restore the saved supervisor FS base on entry *before* any
FS-relative access or Odin code. Treat the actual incoming CR3 and hardware
frame as evidence; never trust caller-provided identity or a saved user RSP
as a kernel stack. Before SYSRETQ check return RIP against the admitted RX
interval and its current executable PFN, validate user stack bounds, and
restore the client FS base without leaking the supervisor base.

**Probe matrix.** Each listed returning call gets exactly one CALL record in
order. RAX is a signed result. Preserve RSP and all other GPRs except RCX
and R11. The unsupported call supplies distinct nonzero register sentinels;
for other calls use their actual argument values. Check RDI, RSI, RDX, R10,
R8, R9, RBX, RBP and R12..R15 individually. RCX must target the instruction
after SYSCALL; test controlled return flags separately from GPR equality.

| Case | Ordered operations and expected results |
| --- | --- |
| RETURN: identity/TLS | Unknown nr 0xffff -> -38, then 158/SET_FS(valid) -> 0 and FS:0 witness. Repeat 158 with unsupported subcode, higher-half base, and noncanonical base -> -22 each. 218 -> positive profile TID 1, no retained clear-tid pointer. |
| RETURN: descriptors | 16/TIOCGWINSZ on open fd 1 -> -25. 20 on read-only fd 1 with an unmapped vector -> -9, no aperture access. |
| RETURN: validation | On writable fd 2, issue separate 20 calls with negative iovcnt, negative-sized length, and signed-total overflow -> -22 each. Then unmapped vector -> -14; mapped vector with a valid first slice and unmapped second slice -> -14. No rejected call appends bytes. |
| RETURN: success/close | On fd 2, a valid two-entry iovec straddles a mapped page boundary; a nonempty payload also crosses a mapped boundary. Return the combined length and append exactly the two slices in order. Close fd 2 -> 0; repeat close, ioctl and writev on fd 2 -> -9 each. Finally 231(0x101) -> EXIT, status 1, no return. |
| GUARD | 158/SET_FS(valid) -> 0, then the FS:0 witness. Read the non-present lower stack guard at 0x600000 from admitted RX code. Expect FAULT_PF (vector 14, EC=4), no return and no captured output. |

Use 0x4097b8 for the valid FS base, 0xffff800000000000 and
0x0000800000000000 for the two invalid bases (four-level paging).
For the admitted writev, place the iovec at 0x601ff8 and its first
four-byte slice at 0x408ffe. Supply ASCII ABCD then EF: expect rc=6,
empty stdout and exactly ABCDEF on stderr. No earlier call captures data.
RETURN has 18 returning CALLs and 19 syscall entries; GUARD has one of each.
Neither TERM path may record a successful return from the terminal operation.

For writev, check fd rights and signed count before any aperture open.
Use bounded limits (2 iovecs, 256 capture bytes per stream suffice for
this profile); reject out-of-profile sizes with -EINVAL. Check descriptor
array arithmetic, snapshot its entries, validate lengths/checked total and
remaining capacity, then validate every nonempty payload span. Walk all
covered pages under the same live grant and root. Stage copied bytes before
committing output; a late failure must preserve the previous length *and*
bytes. Close PT[510] on every path. Gate 2 adds no native syscall numbers.

**Wire schema.** Prefix every row with KOZO_P3B_G2_ and the tag below.
Use ordered key=value fields, single spaces, LF and no trailing whitespace.
Counters and flags are unsigned decimal; rc is signed decimal (no plus or
leading zeros). Addresses and FS bases use 0x plus 16 lowercase hex digits;
zero ORs/PTEs use 0x0. Only these records may occupy the post-timer scrub /
pre-capability window; require the later KOZO_RUNTIME_RETURN_OK marker.

| Tag | Ordered keys |
| --- | --- |
| LAUNCH | gen owner personality root_pa entry rsp orig_fs_base client_fs_base grant_state |
| CALL | seq nr rc ret_rip ret_rsp client_fs_base kernel_fs_base opens_before opens_after stdout_bytes stderr_bytes aperture_pte |
| TERM | gen kind status vector ec cr2 rip rsp incoming_cr3 kernel_fs_base grant_state |
| RECLAIM | frames scrub_qwords scrub_or user_leaves_or tables_or aperture_pte capture_or client_fs_base fs_restored |
| SUMMARY | launched exited faulted syscall_entries native_dispatches pool_qwords pool_or staging_qwords staging_or grant_state |

Require LAUNCH(LINUX, ACTIVE), the ordered CALLs above, TERM(REVOKED),
RECLAIM, SUMMARY. Count exit_group as an entry but not a returning CALL.
On EXIT use the validated post-syscall RIP and zero fault fields. On FAULT_PF
use status 0 and the original CPL3 frame RIP/RSP; require CS=0x23, SS=0x1b,
active owner/gen/root, in-stack RSP and a fresh RX walk. Never resume that
instruction. Require zero native dispatches, capture/shadow residue and
saved client FS base, exact supervisor FS/MSR/vector/root restoration,
12 reclaimed frames, 6144 pool and 8192 staging qwords verified zero.

**Independent observations.** Derive syscall sites, faulting load and
witness VA from the external binaries. Arm hardware stops at launch, syscall
entry, governed dispatch, each actual user return, fault entry and teardown.
Compare live register snapshots, FS bases, FS word, page-table walks and
capture contents to host predictions, not guest success flags. Sample actual
aperture-open counters around failures; check them unchanged for fd and
invalid-count refusals. Inspect capture bytes before scrubbing; at halt
read back the entire pool, staging, eight table pages and aperture. Require
negative oracle tests for register corruption, wrong FS base, partial copy,
resumed fault, leaked frames and reordered records in both Python modes.

## Qualification gates

1. **Admission only.** Walk all ten image leaves and guarded stack, inspect the entry stack, and force a malformed or overlapping segment after acquisition. Verify rollback with zero generations minted, no mappings and QMP zero readback of the entire pool.
2. **Mechanics.** Test preserved registers, FS base on entry/return/fault/teardown, unsupported calls and guard-fault termination. An unmapped iovec or late invalid slice must produce -EFAULT and no output; a read-only fd must reject before reading the iovec.
3. **Differential.** Use the same kernel and pinned module for success then failure and the reverse order. Reset fd rights and capture buffers on each launch. Run native Ubuntu in the same CI job, then replay the hosted KOZO ISO on QEMU 8.2.2 and 11.1.2. Compare exact stdout, stderr, exit and ordered post-execve syscalls/results. Normalize only the positive native TID to profile TID 1; treat exit_group as non-returning. Success writes `hello\n`, no stderr, exit 0. Read-only fd 1 gives -EBADF, empty stdout, `echo: ferror <stdout>: Bad file descriptor\n` on fd 2 and exit 1. Repeat with argv[0]=`/e/echo` to test the changed diagnostic prefix. Require terminal physical zero readback and the unchanged v1.4.2 default ELF and probe-page pins.

This supersedes no ADR and claims no general Linux ABI, POSIX, VFS or GUI
support. [Compatibility policy](../COMPATIBILITY.md#future-linux-userspace-profile)
governs any later claim.
