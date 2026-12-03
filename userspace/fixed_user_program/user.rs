#![cfg_attr(not(test), no_std)]

#[cfg(all(not(test), not(target_arch = "x86_64")))]
compile_error!("The fixed user program requires the governed x86-64 target");

#[allow(dead_code, non_camel_case_types)]
#[path = "../../bindings/rust/kozo_abi.rs"]
mod abi;

use core::ptr::{read_volatile, write_volatile};

const REQUEST: usize = 0x0000_4000_0000_1000;
const RESPONSE: usize = 0x0000_4000_0000_1080;
const CONSUMPTION: usize = 0x0000_4000_0000_1100;
const ARGUMENT_SCRATCH: usize = 0x0000_4000_0000_1130;
const DEPENDENT_QUERY: usize = REQUEST + 0x180;
const CONFIG_RESPONSE: usize = REQUEST + 0x1c0;
const FINAL_RECORD: usize = REQUEST + 0x200;
const WIRE_VERSION: u64 = 3;
const CONFIG_HEADER: u64 = WIRE_VERSION | (3 << 32);
const REQUEST_ID: u64 = 2;
const REQUEST_BYTES: u64 = 40;
const RESPONSE_BYTES: u64 = 96;
const SEQUENCE: u64 = 1;
const INVALID: u32 = 1;

#[no_mangle]
pub unsafe extern "C" fn kozo_rust_user_request_entry() -> u32 {
    if !at_cpl3() {
        return INVALID;
    }
    #[cfg(kozo_fault_fixture)]
    fault_fixture_request();
    construct_request();
    abi::K_OK
}

#[no_mangle]
pub unsafe extern "C" fn kozo_rust_user_response_entry() -> u32 {
    if !at_cpl3() {
        return INVALID;
    }
    #[cfg(kozo_fault_fixture)]
    fault_fixture_response();
    let response = read_response();
    let argument = read_argument_scratch();
    if !response_is_valid(&response, argument) {
        return INVALID;
    }
    let consumption = consumption_words(&response);
    write_consumption(consumption);
    let query = dependent_query(response[11], consumption[4]);
    for (index, word) in query.iter().enumerate() {
        write_volatile((DEPENDENT_QUERY as *mut u64).add(index), *word);
    }
    abi::K_OK
}

#[inline(always)]
fn dependent_query(result: u64, parent: u64) -> [u64; 5] {
    let selector = result & 1;
    [CONFIG_HEADER, selector, result, parent, CONFIG_HEADER ^ selector ^ result ^ parent]
}

#[inline(always)]
fn final_record(result: u64, parent: u64, response: &[u64; 6]) -> Option<[u64; 6]> {
    let selector = result & 1;
    let value = if selector == 0 { 4096 } else { 2 };
    if response[0] != CONFIG_HEADER || response[1] != (selector << 32) | u64::from(abi::K_OK)
        || response[2] != value || response[3] != parent || response[4] != 0 || response[5] != 0 {
        return None;
    }
    let digest = response.iter().fold(0, |sum, word| sum ^ word);
    Some([CONFIG_HEADER, selector | (1 << 32), result, value, digest, parent ^ selector ^ value])
}

#[no_mangle]
pub unsafe extern "C" fn kozo_rust_user_final_entry() -> u32 {
    if !at_cpl3() {
        return INVALID;
    }
    let first = read_response();
    if !response_is_valid(&first, read_argument_scratch()) {
        return INVALID;
    }
    let mut second = [0; 6];
    for (index, word) in second.iter_mut().enumerate() {
        *word = read_volatile((CONFIG_RESPONSE as *const u64).add(index));
    }
    let Some(record) = final_record(first[11], consumption_words(&first)[4], &second) else {
        return INVALID;
    };
    for (index, word) in record.iter().enumerate() {
        write_volatile((FINAL_RECORD as *mut u64).add(index), *word);
    }
    abi::K_OK
}

#[inline(always)]
unsafe fn construct_request() {
    let words = request_words(read_argument_scratch());
    for index in 0..5 {
        write_volatile((REQUEST as *mut u64).add(index), words[index]);
    }
}

#[inline(always)]
fn request_words(argument: u64) -> [u64; 5] {
    [WIRE_VERSION | (REQUEST_ID << 32), REQUEST_BYTES | (RESPONSE_BYTES << 32),
     SEQUENCE, argument, 0]
}

#[inline(always)]
unsafe fn read_response() -> [u64; 12] {
    let mut words = [0; 12];
    for index in 0..12 {
        words[index] = read_volatile((RESPONSE as *const u64).add(index));
    }
    words
}

#[inline(always)]
unsafe fn read_argument_scratch() -> u64 {
    read_volatile(ARGUMENT_SCRATCH as *const u64)
}

#[inline(always)]
fn response_is_valid(words: &[u64; 12], argument: u64) -> bool {
    if argument > 65535 {
        return false;
    }
    words[0] == WIRE_VERSION | (REQUEST_ID << 32)
        && words[1] == (RESPONSE_BYTES << 32) | u64::from(abi::K_OK)
        && words[2] == SEQUENCE
        && words[3] == 5
        && words[4] == 63
        && words[5] == 4096
        && words[6] == 3
        && words[7] == 3
        && words[8] == 6
        && words[9] == 127
        && words[10] == 0
        && words[11] == argument + 1
}

#[inline(always)]
fn consumption_words(response: &[u64; 12]) -> [u64; 6] {
    let digest = response.iter().fold(0, |digest, word| digest ^ word);
    [1 | (1 << 32), 48, response[2], response[4], digest, 0]
}

#[inline(always)]
unsafe fn write_consumption(words: [u64; 6]) {
    for index in 0..6 {
        write_volatile((CONSUMPTION as *mut u64).add(index), words[index]);
    }
}

#[inline(always)]
#[cfg(target_arch = "x86_64")]
unsafe fn at_cpl3() -> bool {
    let selector: u16;
    core::arch::asm!("mov {selector:x}, cs", selector = out(reg) selector,
                     options(nomem, nostack, preserves_flags));
    selector & 3 == 3
}

#[cfg(kozo_fault_fixture)]
#[inline(always)]
unsafe fn fault_fixture_request() {
    let selector = read_volatile((ARGUMENT_SCRATCH + 8) as *const u8);
    if selector == 1 {
        kozo_rust_user_fault_probe();
    }
}

#[cfg(kozo_fault_fixture)]
#[inline(always)]
unsafe fn fault_fixture_response() {
    let selector = read_volatile((ARGUMENT_SCRATCH + 8) as *const u8);
    if selector == 2 {
        kozo_rust_user_fault_probe();
    }
}

#[cfg(kozo_fault_fixture)]
#[inline(never)]
unsafe extern "C" fn kozo_rust_user_fault_probe() -> ! {
    #[cfg(kozo_fault_bad_rsp)]
    core::arch::asm!("push 0");
    core::arch::asm!(
        ".if {control} == 33", "push 0x12", ".else", "push 2", ".endif", "popfq",
        ".if {control} != 0 && {control} != 7 && {control} != 33", "jmp 3f", ".endif",
        ".global kozo_rust_user_fault_site",
        ".set kozo_rust_user_fault_site, 2f",
        "2:",
        ".if {control} == 7", ".byte 0x0f, 0xb9, 0xc0",
        ".else", "ud2", ".endif",
        "3:",
        ".if {control} == 19", "int 6",
        ".elseif {control} == 20", "xor eax, eax", "mov rax, [rax]",
        ".elseif {control} == 37", "movabs rax, {address}", "push {flags}", "popfq",
        ".global pf_authorized_probe_rip", ".set pf_authorized_probe_rip, 4f",
        "4:", ".if {fetch}", "jmp rax", ".elseif {write_probe}", "mov byte ptr [rax], 0",
        ".else", "mov rax, qword ptr [rax]", ".endif", "ud2",
        ".else", "ud2", ".endif",
        control = const FAULT_CONTROL_INSTRUCTION,
        address = const if cfg!(pf_case = "PRESENT") { 0x0000_4000_0000_0fffu64 }
                        else if cfg!(pf_case = "CR2") { 0x0000_4000_0000_4008u64 }
                        else { 0x0000_4000_0000_4000u64 },
        flags = const if cfg!(pf_case = "FLAGS_AF") { 0x12 } else { 2 },
        fetch = const cfg!(pf_case = "FETCH") as u8,
        write_probe = const (cfg!(pf_case = "WRITE") || cfg!(pf_case = "PRESENT")) as u8,
        options(noreturn)
    );
}

#[cfg(all(kozo_fault_fixture, kozo_fault_bad_rip))]
const FAULT_CONTROL_INSTRUCTION: usize = 6;
#[cfg(all(kozo_fault_fixture, kozo_fault_int6))]
const FAULT_CONTROL_INSTRUCTION: usize = 19;
#[cfg(all(kozo_fault_fixture, kozo_fault_pf))]
const FAULT_CONTROL_INSTRUCTION: usize = 20;
#[cfg(all(kozo_fault_fixture, kozo_fault_bad_bytes))]
const FAULT_CONTROL_INSTRUCTION: usize = 7;
#[cfg(all(kozo_fault_fixture, kozo_fault_rflags_bit4))]
const FAULT_CONTROL_INSTRUCTION: usize = 33;
#[cfg(all(kozo_fault_fixture, kozo_fault_clean_pf))]
const FAULT_CONTROL_INSTRUCTION: usize = 37;
#[cfg(all(kozo_fault_fixture, not(any(kozo_fault_bad_rip, kozo_fault_int6, kozo_fault_pf, kozo_fault_bad_bytes, kozo_fault_rflags_bit4, kozo_fault_clean_pf))))]
const FAULT_CONTROL_INSTRUCTION: usize = 0;

// Native non-x86 tests exercise pure wire policy, never guest privilege evidence.
#[cfg(all(test, not(target_arch = "x86_64")))]
unsafe fn at_cpl3() -> bool {
    false
}

#[cfg(not(test))]
#[panic_handler]
fn panic(_info: &core::panic::PanicInfo) -> ! {
    unsafe { core::arch::asm!("ud2", options(noreturn)) }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn response(argument: u64) -> [u64; 12] {
        [3 | (2 << 32), 96 << 32, 1, 5, 63, 4096, 3, 3, 6, 127, 0, argument + 1]
    }

    #[test]
    fn request_has_exact_wire_fields() {
        assert_eq!(request_words(7), [3 | (2 << 32), 40 | (96 << 32), 1, 7, 0]);
    }

    #[test]
    fn every_response_qword_is_required() {
        for argument in [0, 7, 65535] {
            let valid = response(argument);
            assert!(response_is_valid(&valid, argument));
            for index in 0..12 {
                let mut corrupted = valid;
                corrupted[index] ^= 1;
                assert!(!response_is_valid(&corrupted, argument));
            }
        }
        assert!(!response_is_valid(&response(7), 65536));
        assert!(!response_is_valid(&response(7), u64::MAX));
    }

    #[test]
    fn digest_covers_result_and_record_is_six_qwords() {
        let valid = response(7);
        let mut corrupted = valid;
        corrupted[11] ^= 1;
        assert_ne!(consumption_words(&valid)[4], consumption_words(&corrupted)[4]);
        let record = consumption_words(&valid);
        assert_eq!(core::mem::size_of_val(&record), 48);
        assert_eq!([record[0], record[1], record[2], record[3], record[5]],
                   [1 | (1 << 32), 48, 1, 63, 0]);
    }

    #[test]
    fn both_dependent_queries_bind_every_config_response_word() {
        for (result, selector, value) in [(8, 0, 4096), (9, 1, 2)] {
            let parent = consumption_words(&response(result - 1))[4];
            let query = dependent_query(result, parent);
            assert_eq!(query, [CONFIG_HEADER, selector, result, parent,
                               CONFIG_HEADER ^ selector ^ result ^ parent]);
            let valid = [CONFIG_HEADER, selector << 32, value, parent, 0, 0];
            assert_eq!(final_record(result, parent, &valid), Some([CONFIG_HEADER, selector | 1 << 32,
                       result, value, CONFIG_HEADER ^ (selector << 32) ^ value ^ parent,
                       parent ^ selector ^ value]));
            for index in 0..6 {
                let mut invalid = valid;
                invalid[index] ^= 1;
                assert!(final_record(result, parent, &invalid).is_none());
            }
        }
    }
}
