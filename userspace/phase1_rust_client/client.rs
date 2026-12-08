#![no_std]

use core::arch::asm;

#[repr(C)]
struct Request { op: u64, seq: u64, operand: u64, reserved: u64 }
#[repr(C)]
struct Response { status: u64, seq: u64, value: u64, reserved: u64 }
#[repr(C)]
struct Private { seed: u64, after_one: u64, completed: u64, last: u64 }

const STATE: *mut Private = 0x400000001000usize as _;
const REQUEST: *mut Request = 0x400000002000usize as _;
const RESPONSE: *mut Response = 0x400000002080usize as _;

// Direct transfers keep the client position-independent without importing a GOT.
unsafe fn exit(code: u64) -> ! {
    asm!("jmp p1_client_exit", in("rdi") code, options(noreturn))
}

unsafe fn service(seq: u64, operand: u64) -> u64 {
    (&raw mut (*REQUEST).op).write_volatile(seq);
    (&raw mut (*REQUEST).seq).write_volatile(seq);
    (&raw mut (*REQUEST).operand).write_volatile(operand);
    (&raw mut (*REQUEST).reserved).write_volatile(0);
    (&raw mut (*RESPONSE).status).write_volatile(u64::MAX);
    (&raw mut (*RESPONSE).seq).write_volatile(0);
    (&raw mut (*RESPONSE).value).write_volatile(0);
    (&raw mut (*RESPONSE).reserved).write_volatile(u64::MAX);
    let gate: u64;
    asm!("call p1_client_syscall", clobber_abi("C"), lateout("rax") gate);
    if gate != 0 || (&raw const (*RESPONSE).status).read_volatile() != 0
        || (&raw const (*RESPONSE).seq).read_volatile() != seq
        || (&raw const (*RESPONSE).reserved).read_volatile() != 0 {
        exit(0x10 + seq);
    }
    (&raw const (*RESPONSE).value).read_volatile()
}

#[no_mangle]
pub unsafe extern "C" fn p1_client_main(mode: u64) -> ! {
    if mode > 2 { exit(0x10); }
    let seed = (&raw const (*STATE).seed).read_volatile();
    let first = service(1, seed);
    let state = seed.wrapping_add(first) ^ 0x0f0f;
    (&raw mut (*STATE).after_one).write_volatile(state);
    (&raw mut (*STATE).completed).write_volatile(1);
    (&raw mut (*STATE).last).write_volatile(first);
    if mode == 1 { exit(1); }
    if mode == 2 {
        asm!("jmp p1_client_trigger_guard_fault", in("rdi") 0x400000004000u64, options(noreturn));
    }
    let second = service(2, (&raw const (*STATE).after_one).read_volatile().wrapping_add(0x10000));
    (&raw mut (*STATE).completed).write_volatile(2);
    (&raw mut (*STATE).last).write_volatile(second);
    exit(0)
}
