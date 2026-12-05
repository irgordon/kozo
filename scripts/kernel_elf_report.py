#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import re
import struct
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness.fixed_rust_user_evidence import object_record
from harness.fixed_rust_user import ENTRYPOINTS

PT_LOAD = 1
EM_X86_64 = 62
ET_EXEC = 2
ELF_MAGIC = b"\x7fELF"
LOWER_HALF_LIMIT = 0x0000800000000000
LOWER_HALF_PHDR_BLOCKER = "limine_lower_half_phdr"
MEMORY_REGION_START_SYMBOL = "boot_memory_region"
MEMORY_REGION_END_SYMBOL = "boot_memory_region_end"
MEMORY_REGION_ALIGNMENT = 4096
RUNTIME_PROGRESSION_SYMBOLS = (
    "runtime_progression_entry",
    "runtime_bootstrap_context",
    "runtime_progression_state",
    "runtime_serial_write_init_marker",
)
CONTROLLED_RUNTIME_LOOP_SYMBOLS = (
    "controlled_runtime_loop",
    "runtime_loop_state",
    "runtime_serial_write_loop_enter_marker",
    "runtime_serial_write_loop_iter_1_marker",
    "runtime_serial_write_loop_iter_2_marker",
    "runtime_serial_write_loop_iter_3_marker",
    "runtime_serial_write_loop_exit_marker",
)
FIRST_CAPABILITY_SYMBOLS = (
    "execute_first_governed_capability",
    "dispatch_runtime_capability",
    "query_runtime_status",
    "runtime_serial_write_capability_dispatch_marker",
    "runtime_serial_write_status_query_marker",
    "runtime_serial_write_first_capability_marker",
)
CPU_EXTENDED_STATE_SYMBOLS = (
    "initialize_cpu_extended_state",
    "required_cpu_features_available",
    "configure_extended_state_controls",
    "verify_extended_state_controls",
    "initialize_x87_state",
    "initialize_sse_state",
    "run_simd_survival_probe",
    "observed_x87_control_word",
    "observed_mxcsr",
    "simd_probe_result",
    "simd_probe_result_end",
)
RUNTIME_STATE_TRANSITION_SYMBOLS = (
    "runtime_state_transition_cell",
    "initialize_runtime_state_transition_cell",
    "execute_second_governed_capability",
    "dispatch_runtime_capability",
    "dispatch_runtime_state_transition",
    "transition_runtime_state",
    "runtime_state_cell_store",
    "runtime_state_cell_state",
    "runtime_state_cell_reserved",
    "runtime_state_cell_generation",
    "runtime_serial_write_state_update_enter_marker",
    "runtime_serial_write_state_update_ok_marker",
    "runtime_serial_write_second_capability_marker",
)
FIXED_USER_MAPPING_SYMBOLS = (
    "initialize_fixed_user_mapping_tables",
    "validate_fixed_user_mapping_policy",
    "activate_fixed_user_mapping_root",
    "run_fixed_user_mapping_survival_probe",
    "walk_page_mapping",
    "governed_pml4",
    "governed_kernel_pdpt",
    "governed_kernel_pd",
    "governed_kernel_pt",
    "governed_user_pdpt",
    "governed_user_pd",
    "governed_user_pt",
    "governed_page_tables_start",
    "governed_page_tables_end",
    "governed_page_table_root_physical",
    "observed_governed_cr3",
    "user_probe_code_start",
    "user_probe_code_end",
    "user_probe_data_start",
    "user_probe_data_end",
    "user_probe_stack",
    "user_probe_stack_top",
)
PRIVILEGE_TRANSITION_SYMBOLS = (
    "enter_user_with_clear_registers",
    "handle_fixed_user_final_consumption",
    "initialize_privilege_transition",
    "clear_privilege_transition_storage",
    "initialize_governed_tss",
    "initialize_governed_gdt",
    "populate_tss_descriptor",
    "load_governed_tss",
    "initialize_governed_idt",
    "set_idt_gate",
    "validate_privilege_transition_tables",
    "validate_privilege_return_gate",
    "validate_user_probe_entry",
    "enter_bounded_ring3_probe",
    "governed_gdt",
    "governed_gdt_end",
    "governed_tss",
    "governed_tss_end",
    "governed_idt",
    "governed_idt_end",
    "privilege_return_stack",
    "privilege_return_stack_top",
    "double_fault_stack",
    "double_fault_stack_top",
    "user_privilege_probe_start",
    "user_privilege_probe_end",
    "privilege_return_handler",
    "handle_fixed_user_request",
    "handle_fixed_user_response_consumption",
    "validate_ring3_request_frame",
    "validate_ring3_response_frame",
    "privilege_ring0_continuation",
    "privilege_fault_sink",
    "privilege_double_fault_sink",
    "observed_governed_gdtr",
    "observed_governed_idtr",
    "observed_task_register",
    "boot_terminal_halt",
)
FIXED_USER_REQUEST_SYMBOLS = (
    "user_privilege_probe_start",
    "privilege_return_handler",
    "handle_fixed_user_request",
    "handle_fixed_user_response_consumption",
    "validate_ring3_request_frame",
    "validate_fixed_user_buffer_ranges",
    "copy_fixed_user_request_in",
    "validate_fixed_user_request",
    "build_fixed_user_runtime_status_response",
    "validate_fixed_user_response",
    "copy_fixed_user_response_out",
    "validate_fixed_user_response_readback",
    "clear_fixed_user_request_buffers",
    "fixed_user_session_storage_is_zero",
    "fixed_user_buffers_are_zero",
    "privilege_ring0_continuation",
    "runtime_serial_write_user_request_copy_in_marker",
    "runtime_serial_write_user_runtime_status_service_enter_marker",
    "runtime_serial_write_user_runtime_status_service_ok_marker",
    "runtime_serial_write_user_response_copy_out_marker",
    "runtime_serial_write_fixed_user_request_marker",
    "runtime_serial_write_ring3_probe_marker",
    "fixed_user_request_shadow",
    "fixed_user_request_shadow_end",
    "fixed_user_response_shadow",
    "fixed_user_response_shadow_end",
    "fixed_user_response_verify",
    "fixed_user_response_verify_end",
    "fixed_user_request_success_state",
)
FIXED_USER_RUNTIME_STATUS_SYMBOLS = (
    "evaluate_bounded_user_argument",
    "validate_fixed_user_argument_result",
    "runtime_progression_entry",
    "execute_runtime_status_boundaries",
    "collect_runtime_status",
    "validate_runtime_status_snapshot",
    "clear_runtime_status_snapshot",
    "build_internal_runtime_status_response",
    "execute_fixed_user_runtime_status_transaction",
    "enter_bounded_ring3_probe",
    "runtime_status_snapshot",
    "runtime_status_snapshot_fields_are_valid",
    "build_fixed_user_runtime_status_response",
    "fixed_user_response_fields_are_valid",
    "fixed_user_response_digest",
    "runtime_serial_write_user_runtime_status_service_enter_marker",
    "runtime_serial_write_user_runtime_status_service_ok_marker",
    "runtime_serial_write_ring0_return_marker",
)
FIXED_USER_EXECUTION_CONTEXT_SYMBOLS = (
    "execute_fixed_user_runtime_status_transaction",
    "initialize_fixed_user_execution_context",
    "validate_fixed_user_execution_context_ready",
    "activate_fixed_user_execution_context",
    "record_fixed_user_context_transition",
    "validate_fixed_user_context_return",
    "commit_fixed_user_context_result",
    "clear_fixed_user_execution_context",
    "validate_fixed_user_execution_context_cleared",
    "fixed_user_context",
    "fixed_user_context_end",
    "fixed_user_context_result",
    "fixed_user_context_result_end",
)
BOUNDED_REPEATED_USER_SESSION_SYMBOLS = (
    "execute_runtime_status_boundaries",
    "execute_bounded_repeated_user_sessions",
    "execute_first_bounded_user_session",
    "execute_second_bounded_user_session",
    "initialize_repeated_session_coordinator",
    "execute_fixed_user_session",
    "begin_fixed_user_session",
    "fixed_user_session_succeeds",
    "complete_fixed_user_session",
    "prepare_next_fixed_user_session",
    "finalize_repeated_session_coordinator",
    "reset_completed_fixed_user_session",
    "reset_fixed_user_context_for_reuse",
    "execute_fixed_user_runtime_status_transaction",
    "validate_fixed_user_context_success_result",
    "validate_fixed_user_session_cleanup",
    "reset_fixed_user_context_result",
    "reset_fixed_user_execution_context_for_reuse",
    "validate_fixed_user_session_reset_state",
    "validate_fixed_user_session_identity_sequence",
    "invalidate_fixed_user_session_state",
    "execute_first_governed_capability",
    "repeated_user_session_coordinator",
)
FIXED_USER_CONTEXT_OVERLAP_SYMBOLS = (
    "boot_stack",
    "boot_stack_top",
)
FIXED_USER_CONTEXT_PROTECTED_RANGES = (
    ("boot_stack", "boot_stack", "boot_stack_top"),
    ("boot_memory_region", "boot_memory_region", "boot_memory_region_end"),
    ("runtime_capability_state", "runtime_progression_state", "governed_gdt"),
    ("governed_page_tables", "governed_page_tables_start", "governed_page_tables_end"),
    ("governed_gdt", "governed_gdt", "governed_gdt_end"),
    ("governed_tss", "governed_tss", "governed_tss_end"),
    ("governed_idt", "governed_idt", "governed_idt_end"),
    ("privilege_return_stack", "privilege_return_stack", "privilege_return_stack_top"),
    ("double_fault_stack", "double_fault_stack", "double_fault_stack_top"),
    ("fixed_user_request_shadow", "fixed_user_request_shadow", "fixed_user_request_shadow_end"),
    ("fixed_user_response_shadow", "fixed_user_response_shadow", "fixed_user_response_shadow_end"),
    ("fixed_user_response_verify", "fixed_user_response_verify", "fixed_user_response_verify_end"),
    ("fixed_user_consumption_shadow", "fixed_user_consumption_shadow", "fixed_user_consumption_shadow_end"),
    ("fixed_user_transaction_phase", "fixed_user_transaction_phase", "fixed_user_transaction_phase_end"),
    ("post_context_runtime_state", "fixed_user_request_success_state", "user_probe_data_start"),
    ("fixed_user_code", "user_probe_code_start", "user_probe_code_end"),
    ("fixed_user_data", "user_probe_data_start", "user_probe_data_end"),
    ("fixed_user_stack", "user_probe_stack", "user_probe_stack_top"),
)
BOUNDED_USER_RESPONSE_SYMBOLS = (
    "enter_user_with_clear_registers",
    "resume_user_at_fixed_target",
    "service_dependent_query",
    "handle_fixed_user_final_consumption",
    "validate_final_chain",
    "clear_fixed_user_reused_storage",
    "user_response_consumer_start",
    "user_response_consumer_interrupt_return",
    "user_response_consumer_end",
    "privilege_return_handler",
    "handle_fixed_user_request",
    "handle_fixed_user_response_consumption",
    "validate_ring3_response_frame",
    "prepare_user_response_resume",
    "resume_fixed_user_response_consumer",
    "validate_user_visible_response",
    "copy_fixed_user_consumption_record",
    "validate_fixed_user_consumption_record",
    "clear_fixed_user_response_transaction",
    "fixed_user_session_storage_is_zero",
    "fixed_user_response_matches_shadow",
    "fixed_user_transaction_phase",
    "fixed_user_transaction_phase_end",
    "fixed_user_consumption_shadow",
    "fixed_user_consumption_shadow_end",
    "runtime_serial_write_ring3_response_resume_marker",
    "runtime_serial_write_user_response_consumed_marker",
    "runtime_serial_write_fixed_user_response_marker",
    "privilege_ring0_continuation",
)
FIXED_MAPPING_TRANSITION_MNEMONICS = {
    "iretq",
    "syscall",
    "sysret",
    "sysretq",
    "lgdt",
    "lidt",
    "ltr",
    "wrmsr",
}
AVX_MNEMONIC_PREFIXES = (
    "vadd",
    "vsub",
    "vmul",
    "vdiv",
    "vmov",
    "vxor",
    "vpxor",
    "vand",
    "vor",
    "vblend",
    "vbroadcast",
    "vextract",
    "vinsert",
    "vperm",
    "vshuf",
    "vzero",
)
BRANCH_MNEMONIC = re.compile(r"^j[a-z]+$")
INSTRUCTION_LINE = re.compile(
    r"^\s*([0-9a-fA-F]+):\s+(?:(?:[0-9a-fA-F]{2})\s+)+([a-zA-Z][a-zA-Z0-9.]*)\s*(.*)$"
)
HEX_OPERAND = re.compile(r"(?:0x)?([0-9a-fA-F]{6,16})")
RING3_RESPONSE_REQUIRED_SUCCESS_STORES = 8
RUNTIME_STATUS_CONTRACT_PATH = (
    Path(__file__).resolve().parents[1]
    / "contracts"
    / "fixed_user_request_boundary_contract.v1.json"
)

ARCHITECTURES = {
    EM_X86_64: "x86_64",
}

ELF_TYPES = {
    ET_EXEC: "EXEC",
}

REQUIRED_NON_CLAIMS = [
    "QEMU boot",
    "kernel entry execution",
    "serial initialization",
    "hardware trap execution",
    "Linux compatibility",
    "POSIX compatibility",
    "general userspace execution",
    "process model behavior",
    "VFS behavior",
    "scheduler maturity",
    "ELF loading by Limine",
    "file descriptor behavior",
    "production readiness",
]


@dataclass(frozen=True)
class ElfHeader:
    elf_type: int
    machine: int
    entry: int
    program_header_offset: int
    section_header_offset: int
    program_header_entry_size: int
    program_header_count: int
    section_header_count: int


@dataclass(frozen=True)
class ProgramHeader:
    header_type: int
    flags: int
    offset: int
    virtual_address: int
    physical_address: int
    file_size: int
    memory_size: int
    alignment: int


@dataclass(frozen=True)
class DisassemblyInstruction:
    address: int
    mnemonic: str
    operands: str
    original_line: str


@dataclass(frozen=True)
class LoadLayout:
    minimum_load_virtual_address: int | None
    minimum_load_physical_address: int | None
    has_lower_half_load_segment: bool
    all_load_segments_higher_half: bool
    entry_is_lower_half: bool
    entry_address_class: str
    blocker_category: str


def main() -> int:
    kernel_elf, linker_script, report_path = _parse_args(sys.argv)
    report = build_report(kernel_elf, linker_script)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2) + "\n")
    print(f"Kernel ELF report written to {report_path}")
    return 0


def _parse_args(argv: list[str]) -> tuple[Path, Path, Path]:
    if len(argv) != 4:
        raise SystemExit("usage: kernel_elf_report.py <kernel-elf> <linker-script> <report-json>")
    return Path(argv[1]), Path(argv[2]), Path(argv[3])


def build_report(kernel_elf: Path, linker_script: Path) -> dict[str, object]:
    elf_bytes = kernel_elf.read_bytes() if kernel_elf.is_file() else b""
    parse_result = parse_elf(elf_bytes)
    if isinstance(parse_result, str):
        return malformed_report(kernel_elf, linker_script, parse_result)

    header, program_headers = parse_result
    load_segments = [segment for segment in program_headers if segment.header_type == PT_LOAD]
    symbols = symbol_addresses(
        kernel_elf,
        (
            "_start",
            MEMORY_REGION_START_SYMBOL,
            MEMORY_REGION_END_SYMBOL,
            *RUNTIME_PROGRESSION_SYMBOLS,
            *CONTROLLED_RUNTIME_LOOP_SYMBOLS,
            *FIRST_CAPABILITY_SYMBOLS,
            *CPU_EXTENDED_STATE_SYMBOLS,
            *RUNTIME_STATE_TRANSITION_SYMBOLS,
            *FIXED_USER_MAPPING_SYMBOLS,
            *PRIVILEGE_TRANSITION_SYMBOLS,
            *FIXED_USER_REQUEST_SYMBOLS,
            *BOUNDED_USER_RESPONSE_SYMBOLS,
            *FIXED_USER_RUNTIME_STATUS_SYMBOLS,
            *FIXED_USER_EXECUTION_CONTEXT_SYMBOLS,
            *BOUNDED_REPEATED_USER_SESSION_SYMBOLS,
            *FIXED_USER_CONTEXT_OVERLAP_SYMBOLS,
            *ENTRYPOINTS,
        ),
    )
    symbol_address = symbols.get("_start")
    layout = load_layout(header, load_segments)
    issues = detected_issues(header, load_segments, symbol_address, layout)

    return {
        "version": 0,
        "phase": "v0.4.2",
        "evidence_type": "kernel-elf-loadability",
        "generated_by": "scripts/kernel_elf_report.py",
        "kernel_elf": "artifacts/runtime/boot_image/image-root/boot/kozo/kozo-kernel.elf",
        "linker_script": _repo_path(linker_script),
        "architecture": ARCHITECTURES.get(header.machine, f"machine-{header.machine}"),
        "elf_class": "ELF64",
        "endianness": "little",
        "elf_type": ELF_TYPES.get(header.elf_type, f"type-{header.elf_type}"),
        "entry_symbol": "_start",
        "entry_address": _hex(header.entry),
        "entry_symbol_address": _hex(symbol_address) if symbol_address is not None else "",
        "entry_symbol_matches_entry": symbol_address == header.entry,
        "entry_is_lower_half": layout.entry_is_lower_half,
        "entry_address_class": layout.entry_address_class,
        "memory_evidence_region": memory_evidence_region_record(symbols),
        "runtime_progression_symbols": runtime_progression_symbol_record(symbols),
        "controlled_runtime_loop": controlled_runtime_loop_record(kernel_elf, symbols),
        "first_governed_runtime_capability": first_capability_record(kernel_elf, symbols),
        "cpu_extended_state_initialization": cpu_extended_state_record(kernel_elf, symbols),
        "runtime_state_transition_capability": runtime_state_transition_record(kernel_elf, symbols),
        "fixed_user_mapping_foundation": fixed_user_mapping_record(kernel_elf, symbols),
        "bounded_privilege_transition_probe": bounded_privilege_transition_record(kernel_elf, symbols),
        "fixed_user_request_boundary": fixed_user_request_boundary_record(kernel_elf, symbols),
        "bounded_user_response_consumption": bounded_user_response_consumption_record(kernel_elf, symbols),
        "fixed_user_runtime_status_service": fixed_user_runtime_status_service_record(kernel_elf, symbols),
        "bounded_user_argument": bounded_user_argument_record(kernel_elf, symbols),
        "fixed_rust_user_execution": rust_user_execution_record(kernel_elf),
        "bounded_user_exception_recovery": user_exception_record(kernel_elf),
        "fixed_user_execution_context": fixed_user_execution_context_record(
            kernel_elf,
            symbols,
            load_segments,
        ),
        "bounded_repeated_user_session": bounded_repeated_user_session_record(
            kernel_elf,
            symbols,
            load_segments,
        ),
        "program_header_count": header.program_header_count,
        "section_count": header.section_header_count,
        "load_segments": [segment_record(segment) for segment in load_segments],
        "virtual_base": _hex(layout.minimum_load_virtual_address)
        if layout.minimum_load_virtual_address is not None
        else "",
        "physical_load_base": _hex(layout.minimum_load_physical_address)
        if layout.minimum_load_physical_address is not None
        else "",
        "minimum_load_virtual_address": _hex(layout.minimum_load_virtual_address)
        if layout.minimum_load_virtual_address is not None
        else "",
        "minimum_load_physical_address": _hex(layout.minimum_load_physical_address)
        if layout.minimum_load_physical_address is not None
        else "",
        "has_lower_half_load_segment": layout.has_lower_half_load_segment,
        "all_load_segments_higher_half": layout.all_load_segments_higher_half,
        "load_layout_blocker": layout.blocker_category,
        "detected_issues": issues,
        "blocker_category": blocker_category(issues),
        "proves": proves_for(issues),
        "does_not_prove": REQUIRED_NON_CLAIMS,
    }


def parse_elf(elf_bytes: bytes) -> tuple[ElfHeader, list[ProgramHeader]] | str:
    header_issue = elf_header_issue(elf_bytes)
    if header_issue is not None:
        return header_issue

    header = read_elf_header(elf_bytes)
    program_headers = read_program_headers(elf_bytes, header)
    return header, program_headers


def elf_header_issue(elf_bytes: bytes) -> str | None:
    if len(elf_bytes) < 64:
        return "kernel ELF is missing or too small"
    if elf_bytes[:4] != ELF_MAGIC:
        return "kernel file is not an ELF image"
    if elf_bytes[4] != 2:
        return "kernel ELF is not ELF64"
    if elf_bytes[5] != 1:
        return "kernel ELF is not little-endian"
    return None


def read_elf_header(elf_bytes: bytes) -> ElfHeader:
    values = struct.unpack_from("<16sHHIQQQIHHHHHH", elf_bytes, 0)
    return ElfHeader(
        elf_type=values[1],
        machine=values[2],
        entry=values[4],
        program_header_offset=values[5],
        section_header_offset=values[6],
        program_header_entry_size=values[9],
        program_header_count=values[10],
        section_header_count=values[12],
    )


def read_program_headers(elf_bytes: bytes, header: ElfHeader) -> list[ProgramHeader]:
    return [
        read_program_header(elf_bytes, header.program_header_offset + index * header.program_header_entry_size)
        for index in range(header.program_header_count)
        if _has_program_header(elf_bytes, header.program_header_offset + index * header.program_header_entry_size)
    ]


def _has_program_header(elf_bytes: bytes, offset: int) -> bool:
    return offset >= 0 and offset + 56 <= len(elf_bytes)


def read_program_header(elf_bytes: bytes, offset: int) -> ProgramHeader:
    values = struct.unpack_from("<IIQQQQQQ", elf_bytes, offset)
    return ProgramHeader(
        header_type=values[0],
        flags=values[1],
        offset=values[2],
        virtual_address=values[3],
        physical_address=values[4],
        file_size=values[5],
        memory_size=values[6],
        alignment=values[7],
    )


def entry_symbol_address(kernel_elf: Path, symbol_name: str) -> int | None:
    return symbol_addresses(kernel_elf, (symbol_name,)).get(symbol_name)


def symbol_addresses(kernel_elf: Path, symbol_names: tuple[str, ...]) -> dict[str, int]:
    try:
        result = subprocess.run(["nm", str(kernel_elf)], check=False, capture_output=True, text=True)
    except OSError:
        return {}
    if result.returncode != 0:
        return {}
    return parse_symbol_addresses(result.stdout, set(symbol_names))


def symbol_sizes(kernel_elf: Path, symbol_names: tuple[str, ...]) -> dict[str, int]:
    try:
        result = subprocess.run(["nm", "-S", str(kernel_elf)], check=False, capture_output=True, text=True)
    except OSError:
        return {}
    if result.returncode != 0:
        return {}
    return parse_symbol_sizes(result.stdout, set(symbol_names))


def symbol_sections(kernel_elf: Path, symbol_names: tuple[str, ...]) -> dict[str, str]:
    output = run_text_command(["objdump", "-t", str(kernel_elf)])
    return parse_symbol_sections(output, set(symbol_names))


def parse_symbol_sections(
    objdump_output: str,
    symbol_names: set[str],
) -> dict[str, str]:
    sections: dict[str, str] = {}
    for line in objdump_output.splitlines():
        parts = line.split()
        if not parts or parts[-1] not in symbol_names:
            continue
        section = next((part for part in parts[1:-1] if part.startswith(".")), "")
        if section:
            sections[parts[-1]] = section
    return sections


def parse_symbol_sizes(nm_output: str, symbol_names: set[str]) -> dict[str, int]:
    sizes: dict[str, int] = {}
    for line in nm_output.splitlines():
        parts = line.split()
        if len(parts) < 4 or parts[-1] not in symbol_names:
            continue
        try:
            sizes[parts[-1]] = int(parts[1], 16)
        except ValueError:
            continue
    return sizes


def parse_symbol_addresses(nm_output: str, symbol_names: set[str]) -> dict[str, int]:
    return {
        symbol_name: address
        for symbol_name in symbol_names
        if (address := parse_symbol_address(nm_output, symbol_name)) is not None
    }


def parse_symbol_address(nm_output: str, symbol_name: str) -> int | None:
    for line in nm_output.splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[-1] == symbol_name:
            try:
                return int(parts[0], 16)
            except ValueError:
                return None
    return None


def _fixed_storage_record(
    symbols: dict[str, int],
    sections: dict[str, str],
    load_segments: list[ProgramHeader],
    start_symbol: str,
    end_symbol: str,
    required_size: int,
    required_alignment: int,
) -> dict[str, object]:
    record = _symbol_range_record(
        symbols,
        start_symbol,
        end_symbol,
        required_size,
        required_alignment,
    )
    return record | _fixed_storage_policy_record(
        symbols,
        sections,
        load_segments,
        start_symbol,
    )


def _fixed_storage_policy_record(
    symbols: dict[str, int],
    sections: dict[str, str],
    load_segments: list[ProgramHeader],
    start_symbol: str,
) -> dict[str, object]:
    start = symbols.get(start_symbol)
    segment = _load_segment_for_address(load_segments, start)
    flags = segment_flags(segment.flags) if segment is not None else ""
    return {
        "section": sections.get(start_symbol, ""),
        "load_segment_flags": flags,
        "writable": "w" in flags,
        "non_executable": "x" not in flags if flags else False,
        "higher_half_address": start is not None and start >= LOWER_HALF_LIMIT,
    }


def _sized_storage_record(
    kernel_elf: Path,
    symbols: dict[str, int],
    sections: dict[str, str],
    load_segments: list[ProgramHeader],
    symbol_name: str,
    required_size: int,
    required_alignment: int,
) -> dict[str, object]:
    start = symbols.get(symbol_name)
    size = symbol_sizes(kernel_elf, (symbol_name,)).get(symbol_name, -1)
    return {
        "symbol": symbol_name,
        "start_address": _hex(start) if start is not None else "",
        "end_address": _hex(start + size) if start is not None and size >= 0 else "",
        "size_bytes": size,
        "required_size_bytes": required_size,
        "required_alignment_bytes": required_alignment,
        "start_aligned": start is not None and start % required_alignment == 0,
    } | _fixed_storage_policy_record(symbols, sections, load_segments, symbol_name)


def _load_segment_for_address(
    load_segments: list[ProgramHeader],
    address: int | None,
) -> ProgramHeader | None:
    if address is None:
        return None
    return next(
        (
            segment
            for segment in load_segments
            if segment.virtual_address
            <= address
            < segment.virtual_address + segment.memory_size
        ),
        None,
    )


def _fixed_user_context_ordering_valid(symbols: dict[str, int]) -> bool:
    names = (
        "fixed_user_transaction_phase_end",
        "fixed_user_context",
        "fixed_user_context_end",
        "fixed_user_context_result",
        "fixed_user_context_result_end",
        "fixed_user_request_success_state",
    )
    values = [symbols.get(name) for name in names]
    return all(value is not None for value in values) and values == sorted(values)


def _fixed_user_context_protected_ranges(
    symbols: dict[str, int],
) -> dict[str, tuple[int, int]]:
    ranges: dict[str, tuple[int, int]] = {}
    for name, start_symbol, end_symbol in FIXED_USER_CONTEXT_PROTECTED_RANGES:
        start = symbols.get(start_symbol)
        end = symbols.get(end_symbol)
        if start is not None and end is not None:
            ranges[name] = (start, end)
    return ranges


def _fixed_user_context_overlaps(
    context: dict[str, object],
    result: dict[str, object],
    protected_ranges: dict[str, tuple[int, int]],
) -> list[str]:
    owned_ranges = {
        "context": _record_range(context),
        "result": _record_range(result),
    }
    overlaps: list[str] = []
    if _ranges_overlap(owned_ranges["context"], owned_ranges["result"]):
        overlaps.append("context:result")
    for owned_name, owned_range in owned_ranges.items():
        for protected_name, protected_range in protected_ranges.items():
            if _ranges_overlap(owned_range, protected_range):
                overlaps.append(f"{owned_name}:{protected_name}")
    return sorted(overlaps)


def _protected_range_records(
    protected_ranges: dict[str, tuple[int, int]],
) -> dict[str, dict[str, str]]:
    return {
        name: {"start_address": _hex(start), "end_address": _hex(end)}
        for name, (start, end) in sorted(protected_ranges.items())
    }


def _record_range(record: dict[str, object]) -> tuple[int, int] | None:
    start_text = record.get("start_address")
    end_text = record.get("end_address")
    if not isinstance(start_text, str) or not isinstance(end_text, str):
        return None
    if not start_text or not end_text:
        return None
    return int(start_text, 16), int(end_text, 16)


def _ranges_overlap(
    left: tuple[int, int] | None,
    right: tuple[int, int] | None,
) -> bool:
    if left is None or right is None:
        return False
    return left[0] < right[1] and right[0] < left[1]


def memory_evidence_region_record(symbols: dict[str, int]) -> dict[str, object]:
    start = symbols.get(MEMORY_REGION_START_SYMBOL)
    end = symbols.get(MEMORY_REGION_END_SYMBOL)
    size = end - start if start is not None and end is not None else None
    return {
        "start_symbol": MEMORY_REGION_START_SYMBOL,
        "end_symbol": MEMORY_REGION_END_SYMBOL,
        "start_address": _hex(start) if start is not None else "",
        "end_address": _hex(end) if end is not None else "",
        "size_bytes": size if size is not None and size >= 0 else -1,
        "required_alignment_bytes": MEMORY_REGION_ALIGNMENT,
        "start_aligned": start is not None and start % MEMORY_REGION_ALIGNMENT == 0,
    }


def runtime_progression_symbol_record(symbols: dict[str, int]) -> dict[str, object]:
    return {
        symbol: {
            "present": symbol in symbols,
            "address": _hex(symbols[symbol]) if symbol in symbols else "",
        }
        for symbol in RUNTIME_PROGRESSION_SYMBOLS
    }


def controlled_runtime_loop_record(
    kernel_elf: Path,
    symbols: dict[str, int],
) -> dict[str, object]:
    disassembly = disassemble_symbol(kernel_elf, "controlled_runtime_loop")
    instructions = parse_disassembly_instructions(disassembly)
    back_edges = backward_branch_records(instructions)
    return {
        "symbols": symbol_record(symbols, CONTROLLED_RUNTIME_LOOP_SYMBOLS),
        "disassembly_available": bool(instructions),
        "backward_branch_present": bool(back_edges),
        "backward_branches": back_edges,
        "terminal_comparison_present": any(mnemonic.startswith("cmp") for _, mnemonic, _ in instructions),
    }


def first_capability_record(
    kernel_elf: Path,
    symbols: dict[str, int],
) -> dict[str, object]:
    instructions = parse_disassembly_instructions(
        disassemble_symbol(kernel_elf, "execute_runtime_status_boundaries")
    )
    entry_address = symbols.get("execute_first_governed_capability")
    return {
        "symbols": symbol_record(symbols, FIRST_CAPABILITY_SYMBOLS),
        "progression_call_present": _calls_address(instructions, entry_address),
    }


def cpu_extended_state_record(
    kernel_elf: Path,
    symbols: dict[str, int],
) -> dict[str, object]:
    all_instructions = parse_disassembly_instructions(run_text_command(["objdump", "-d", str(kernel_elf)]))
    instruction_sets = _cpu_instruction_sets(all_instructions, symbols)
    prohibited = prohibited_extended_state_instructions(all_instructions)
    return {
        "symbols": symbol_record(symbols, CPU_EXTENDED_STATE_SYMBOLS),
        "probe_buffer": _cpu_probe_buffer_record(symbols),
        "pre_odin_call_order_valid": _pre_odin_call_order_valid(instruction_sets["_start"], symbols),
        "initialization_call_chain_valid": _initialization_call_chain_valid(
            instruction_sets["initialize_cpu_extended_state"],
            symbols,
        ),
        "cpuid_present": _mnemonic_present(instruction_sets["required_cpu_features_available"], "cpuid"),
        "cr0_access_count": _register_access_count(instruction_sets, "cr0"),
        "cr4_access_count": _register_access_count(instruction_sets, "cr4"),
        "fninit_present": _mnemonic_present(instruction_sets["initialize_x87_state"], "fninit"),
        "fnstcw_present": _mnemonic_present(instruction_sets["initialize_x87_state"], "fnstcw"),
        "ldmxcsr_present": _mnemonic_present(instruction_sets["initialize_sse_state"], "ldmxcsr"),
        "stmxcsr_present": _mnemonic_present(instruction_sets["initialize_sse_state"], "stmxcsr"),
        "simd_probe_instruction_present": _mnemonic_present(
            instruction_sets["run_simd_survival_probe"],
            "pxor",
        ),
        "simd_probe_comparison_count": _mnemonic_count(
            instruction_sets["run_simd_survival_probe"],
            "cmp",
        ),
        "avx_prohibited_instruction_present": bool(prohibited),
        "prohibited_instructions": prohibited,
    }


def runtime_state_transition_record(
    kernel_elf: Path,
    symbols: dict[str, int],
) -> dict[str, object]:
    instruction_sets = {
        symbol: parse_disassembly_instructions(disassemble_symbol(kernel_elf, symbol))
        for symbol in RUNTIME_STATE_TRANSITION_SYMBOLS
        if symbol in symbols
    }
    progression = parse_disassembly_instructions(
        disassemble_symbol(kernel_elf, "runtime_progression_entry")
    )
    dispatcher = instruction_sets.get("dispatch_runtime_capability", [])
    handler = instruction_sets.get("transition_runtime_state", [])
    accessors = _state_accessor_instructions(instruction_sets)
    sizes = symbol_sizes(kernel_elf, ("runtime_state_transition_cell",))
    return {
        "symbols": symbol_record(symbols, RUNTIME_STATE_TRANSITION_SYMBOLS),
        "progression_call_present": _calls_address(
            progression,
            symbols.get("execute_second_governed_capability"),
        ),
        "dispatcher_route_present": _calls_address(
            dispatcher,
            symbols.get("dispatch_runtime_state_transition"),
        ),
        "handler_comparison_count": _mnemonic_count(handler, "cmp"),
        "volatile_memory_access_count": _memory_move_count(accessors),
        "state_cell_address": _hex(symbols["runtime_state_transition_cell"])
        if "runtime_state_transition_cell" in symbols
        else "",
        "state_cell_size_bytes": sizes.get("runtime_state_transition_cell", -1),
        "state_cell_required_size_bytes": 16,
        "state_cell_required_alignment_bytes": 8,
        "state_cell_aligned": (
            "runtime_state_transition_cell" in symbols
            and symbols["runtime_state_transition_cell"] % 8 == 0
        ),
    }


def fixed_user_mapping_record(
    kernel_elf: Path,
    symbols: dict[str, int],
) -> dict[str, object]:
    paging_instructions = [
        instruction
        for symbol in FIXED_USER_MAPPING_SYMBOLS[:5]
        for instruction in parse_disassembly_instructions(disassemble_symbol(kernel_elf, symbol))
    ]
    return {
        "symbols": symbol_record(symbols, FIXED_USER_MAPPING_SYMBOLS),
        "page_table_storage": _symbol_range_record(
            symbols,
            "governed_page_tables_start",
            "governed_page_tables_end",
            7 * 4096,
            4096,
        ),
        "user_regions": {
            "code": _symbol_range_record(
                symbols,
                "user_probe_code_start",
                "user_probe_code_end",
                4096,
                4096,
            ),
            "data": _symbol_range_record(
                symbols,
                "user_probe_data_start",
                "user_probe_data_end",
                4096,
                4096,
            ),
            "stack": _symbol_range_record(
                symbols,
                "user_probe_stack",
                "user_probe_stack_top",
                4096,
                4096,
            ),
        },
        "pre_odin_call_order_valid": _fixed_mapping_call_order_valid(kernel_elf, symbols),
        "cr3_read_present": any("cr3" in operands for _, _, operands in paging_instructions),
        "cr3_write_present": any(
            mnemonic.startswith("mov")
            and operands.replace(" ", "").startswith("%rax,%cr3")
            for _, mnemonic, operands in paging_instructions
        ),
        "software_walk_present": "walk_page_mapping" in symbols,
        "paging_module_transition_instructions": sorted(
            {
                mnemonic
                for _, mnemonic, _ in paging_instructions
                if mnemonic in FIXED_MAPPING_TRANSITION_MNEMONICS
            }
        ),
    }


def bounded_privilege_transition_record(
    kernel_elf: Path,
    symbols: dict[str, int],
) -> dict[str, object]:
    instruction_sets = {
        symbol: parse_disassembly_instructions(disassemble_symbol(kernel_elf, symbol))
        for symbol in PRIVILEGE_TRANSITION_SYMBOLS
        if symbol in symbols
    }
    return {
        "symbols": symbol_record(symbols, PRIVILEGE_TRANSITION_SYMBOLS),
        "gdt": _symbol_range_record(symbols, "governed_gdt", "governed_gdt_end", 56, 16),
        "tss": _symbol_range_record(symbols, "governed_tss", "governed_tss_end", 104, 16),
        "idt": _symbol_range_record(symbols, "governed_idt", "governed_idt_end", 4096, 4096),
        "return_stack": _symbol_range_record(
            symbols, "privilege_return_stack", "privilege_return_stack_top", 4096, 4096
        ),
        "double_fault_stack": _symbol_range_record(
            symbols, "double_fault_stack", "double_fault_stack_top", 4096, 4096
        ),
        "user_probe": _symbol_range_record(
            symbols,
            "user_privilege_probe_start",
            "user_privilege_probe_end",
            _symbol_delta(symbols, "user_privilege_probe_start", "user_privilege_probe_end"),
            1,
        ),
        "pre_odin_call_order_valid": _privilege_call_order_valid(kernel_elf, symbols),
        "lgdt_present": _instruction_present(instruction_sets, "lgdt"),
        "sgdt_present": _instruction_present(instruction_sets, "sgdt"),
        "ltr_present": _instruction_present(instruction_sets, "ltr"),
        "str_present": _instruction_present(instruction_sets, "str"),
        "lidt_present": _instruction_present(instruction_sets, "lidt"),
        "sidt_present": _instruction_present(instruction_sets, "sidt"),
        "iretq_present": _instruction_present(instruction_sets, "iretq"),
        "int_0x81_present": _int_vector_present(
            _instructions_for_symbol(
                parse_disassembly_instructions(run_text_command(['objdump', '-d', str(kernel_elf)])),
                'user_privilege_probe_start', symbols),
            0x81,
        ),
        "handler_continuation_jump_present": _jumps_address(
            instruction_sets.get("handle_fixed_user_final_consumption", []),
            symbols.get("privilege_ring0_continuation"),
        ),
        "fault_halt_paths_present": _fault_halt_paths_present(instruction_sets, symbols),
        "prohibited_instructions": _privilege_prohibited_instructions(instruction_sets),
    }


def user_exception_record(kernel_elf):
    from harness.user_exception_evidence import image_record
    return image_record(kernel_elf)


def rust_user_execution_record(kernel_elf):
    instruction_sets = {name: parse_disassembly_instructions(disassemble_symbol(kernel_elf, name))
                        for name in ENTRYPOINTS}
    symbols = symbol_addresses(kernel_elf, (*ENTRYPOINTS, 'user_privilege_probe_start',
                               'user_privilege_probe_end', 'user_response_consumer_start',
                               'user_response_consumer_end', 'user_final_consumer_start', 'user_final_consumer_end'))
    calls = rust_adapter_call_record(run_text_command(['objdump', '-d', str(kernel_elf)]), symbols)
    return object_record(Path(__file__).resolve().parents[1], kernel_elf, instruction_sets) | {'adapter_calls': calls}


def rust_adapter_call_record(disassembly, symbols):
    adapters = (('user_privilege_probe_start', 'user_privilege_probe_end', ENTRYPOINTS[0]),
                ('user_response_consumer_start', 'user_response_consumer_end', ENTRYPOINTS[1]),
                ('user_final_consumer_start', 'user_final_consumer_end', ENTRYPOINTS[2]))
    calls = {}
    for start, end, entry in adapters:
        bounded = extract_function_disassembly(disassembly, symbols.get(start), symbols.get(end))
        instructions = [(item.address, item.mnemonic, item.operands) for item in bounded]
        calls[start] = _calls_address(instructions, symbols.get(entry))
    return calls


def fixed_user_request_boundary_record(
    kernel_elf: Path,
    symbols: dict[str, int],
) -> dict[str, object]:
    instruction_sets = {
        symbol: parse_disassembly_instructions(disassemble_symbol(kernel_elf, symbol))
        for symbol in (
            "user_privilege_probe_start",
            "handle_fixed_user_request",
            "handle_fixed_user_response_consumption",
            "copy_fixed_user_request_in",
            "validate_fixed_user_request",
            "build_fixed_user_runtime_status_response",
            "validate_fixed_user_response",
            "copy_fixed_user_response_out",
            "validate_fixed_user_response_readback",
            "clear_fixed_user_request_buffers",
            "clear_fixed_user_reused_storage",
            "clear_fixed_user_response_transaction",
            "handle_fixed_user_final_consumption",
        )
        if symbol in symbols
    }
    handler = instruction_sets.get("handle_fixed_user_request", [])
    response_handler = instruction_sets.get("handle_fixed_user_final_consumption", [])
    ring3_probe = _instructions_for_symbol(
        parse_disassembly_instructions(run_text_command(['objdump', '-d', str(kernel_elf)])),
        'user_privilege_probe_start', symbols)
    return {
        "symbols": symbol_record(symbols, FIXED_USER_REQUEST_SYMBOLS),
        "request_shadow": _symbol_range_record(
            symbols,
            "fixed_user_request_shadow",
            "fixed_user_request_shadow_end",
            40,
            8,
        ),
        "response_shadow": _symbol_range_record(
            symbols,
            "fixed_user_response_shadow",
            "fixed_user_response_shadow_end",
            96,
            8,
        ),
        "response_verify": _symbol_range_record(
            symbols,
            "fixed_user_response_verify",
            "fixed_user_response_verify_end",
            96,
            8,
        ),
        "ring3_request_store_count": _memory_store_count(ring3_probe),
        "ring3_return_interrupt_present": _int_vector_present(ring3_probe, 0x81),
        "handler_call_order_valid": _ordered_call_targets_present(
            handler,
            tuple(
                symbols.get(name)
                for name in (
                    "validate_ring3_request_frame",
                    "validate_fixed_user_buffer_ranges",
                    "copy_fixed_user_request_in",
                    "validate_fixed_user_request",
                    "runtime_serial_write_user_request_copy_in_marker",
                    "runtime_serial_write_user_runtime_status_service_enter_marker",
                    "build_fixed_user_runtime_status_response",
                    "validate_fixed_user_response",
                    "copy_fixed_user_response_out",
                    "validate_fixed_user_response_readback",
                    "runtime_serial_write_user_runtime_status_service_ok_marker",
                    "runtime_serial_write_user_response_copy_out_marker",
                    "prepare_user_response_resume",
                    "runtime_serial_write_ring3_response_resume_marker",
                )
            ),
        ),
        "copy_in_memory_move_count": _memory_move_count(
            instruction_sets.get("copy_fixed_user_request_in", [])
        ),
        "copy_out_memory_move_count": _memory_move_count(
            instruction_sets.get("copy_fixed_user_response_out", [])
        ),
        "readback_memory_move_count": _memory_move_count(
            instruction_sets.get("validate_fixed_user_response_readback", [])
        ),
        "clear_memory_move_count": _memory_move_count(
            instruction_sets.get("clear_fixed_user_request_buffers", [])
        ),
        "clear_stosq_count": _rep_stosq_count(
            instruction_sets.get("clear_fixed_user_reused_storage", [])
        ),
        "post_clear_zero_validation_present": _jumps_address(
            instruction_sets.get("clear_fixed_user_request_buffers", []),
            symbols.get("clear_fixed_user_response_transaction"),
        ) and _calls_address(instruction_sets.get("clear_fixed_user_response_transaction", []),
                             symbols.get("clear_fixed_user_reused_storage")) and _jumps_address(
            instruction_sets.get("clear_fixed_user_response_transaction", []),
            symbols.get("fixed_user_session_storage_is_zero"),
        ),
        "fixed_continuation_jump_present": _jumps_address(
            response_handler,
            symbols.get("privilege_ring0_continuation"),
        ),
        "prohibited_boundary_instructions": _fixed_user_request_prohibited_instructions(
            instruction_sets
        ),
    }


def bounded_user_argument_record(kernel_elf, symbols):
    instructions = parse_disassembly_instructions(
        disassemble_symbol(kernel_elf, 'build_fixed_user_runtime_status_response')
    )
    return {
        'service_present': 'evaluate_bounded_user_argument' in symbols,
        'builder_calls_service': _calls_address(instructions, symbols.get('evaluate_bounded_user_argument')),
        'result_validator_present': 'validate_fixed_user_argument_result' in symbols,
    }


def fixed_user_runtime_status_service_record(
    kernel_elf: Path,
    symbols: dict[str, int],
) -> dict[str, object]:
    instruction_sets = {
        symbol: parse_disassembly_instructions(disassemble_symbol(kernel_elf, symbol))
        for symbol in FIXED_USER_RUNTIME_STATUS_SYMBOLS
        if symbol in symbols
    }
    snapshot_sizes = symbol_sizes(kernel_elf, ("runtime_status_snapshot",))
    runtime_entry = instruction_sets.get("runtime_progression_entry", [])
    boundaries = instruction_sets.get("execute_runtime_status_boundaries", [])
    bridge = instruction_sets.get("execute_fixed_user_runtime_status_transaction", [])
    request_handler = parse_disassembly_instructions(
        disassemble_symbol(kernel_elf, "handle_fixed_user_request")
    )
    consumer_evidence = build_ring3_response_consumer_evidence(
        run_text_command(["objdump", "-d", str(kernel_elf)]),
        symbols,
    )
    return {
        "symbols": symbol_record(symbols, FIXED_USER_RUNTIME_STATUS_SYMBOLS),
        "snapshot": {
            "present": "runtime_status_snapshot" in symbols,
            "address": _hex(symbols["runtime_status_snapshot"])
            if "runtime_status_snapshot" in symbols
            else "",
            "size_bytes": snapshot_sizes.get("runtime_status_snapshot", -1),
            "required_size_bytes": 64,
            "required_alignment_bytes": 8,
            "aligned": (
                "runtime_status_snapshot" in symbols
                and symbols["runtime_status_snapshot"] % 8 == 0
            ),
        },
        "runtime_entry_calls_status_boundaries": _calls_address(
            runtime_entry,
            symbols.get("execute_runtime_status_boundaries"),
        ),
        "status_boundary_call_order_valid": _ordered_call_targets_present(
            boundaries,
            tuple(
                symbols.get(name)
                for name in (
                    "collect_runtime_status",
                    "execute_bounded_repeated_user_sessions",
                    "execute_first_governed_capability",
                    "clear_runtime_status_snapshot",
                )
            ),
        ),
        "bridge_calls_fixed_ring3_entry": _calls_address(
            bridge,
            symbols.get("enter_bounded_ring3_probe"),
        ),
        "request_handler_service_order_valid": _ordered_call_targets_present(
            request_handler,
            tuple(
                symbols.get(name)
                for name in (
                    "runtime_serial_write_user_request_copy_in_marker",
                    "runtime_serial_write_user_runtime_status_service_enter_marker",
                    "build_fixed_user_runtime_status_response",
                    "validate_fixed_user_response",
                    "copy_fixed_user_response_out",
                    "validate_fixed_user_response_readback",
                    "runtime_serial_write_user_runtime_status_service_ok_marker",
                )
            ),
        ),
        "boot_calls_transaction": any(
            _calls_address(
                parse_disassembly_instructions(disassemble_symbol(kernel_elf, "_start")),
                symbols.get(name),
            )
            for name in (
                "execute_fixed_user_runtime_status_transaction",
                "enter_bounded_ring3_probe",
            )
        ),
        "response_builder_store_count": _memory_store_count(
            instruction_sets.get("build_fixed_user_runtime_status_response", [])
        ),
        **consumer_evidence,
        "digest_xor_count": _mnemonic_count(
            instruction_sets.get("fixed_user_response_digest", []),
            "xor",
        ),
    }


def fixed_user_execution_context_record(
    kernel_elf: Path,
    symbols: dict[str, int],
    load_segments: list[ProgramHeader],
) -> dict[str, object]:
    sections = symbol_sections(kernel_elf, FIXED_USER_EXECUTION_CONTEXT_SYMBOLS)
    context = _fixed_user_context_storage_record(symbols, sections, load_segments)
    result = _fixed_user_context_result_storage_record(symbols, sections, load_segments)
    protected_ranges = _fixed_user_context_protected_ranges(symbols)
    overlaps = _fixed_user_context_overlaps(context, result, protected_ranges)
    return {
        "symbols": symbol_record(symbols, FIXED_USER_EXECUTION_CONTEXT_SYMBOLS),
        "context": context,
        "result": result,
        "ordering_valid": _fixed_user_context_ordering_valid(symbols),
        "protected_ranges": _protected_range_records(protected_ranges),
        "overlaps": overlaps,
        "no_overlap": not overlaps,
    }


def bounded_repeated_user_session_record(
    kernel_elf: Path,
    symbols: dict[str, int],
    load_segments: list[ProgramHeader],
) -> dict[str, object]:
    sections = symbol_sections(kernel_elf, BOUNDED_REPEATED_USER_SESSION_SYMBOLS)
    coordinator = _sized_storage_record(
        kernel_elf,
        symbols,
        sections,
        load_segments,
        "repeated_user_session_coordinator",
        32,
        8,
    )
    all_instructions = parse_disassembly_instructions(
        run_text_command(["objdump", "-d", str(kernel_elf)])
    )
    instructions = _repeated_session_instruction_sets(all_instructions, symbols)
    return {
        "symbols": symbol_record(symbols, BOUNDED_REPEATED_USER_SESSION_SYMBOLS),
        "coordinator": coordinator,
        "coordinator_overlap_count": _repeated_session_overlap_count(coordinator, symbols),
        "session_call_count": sum(
            _call_target_count(
                instructions.get(name, []),
                symbols.get("execute_fixed_user_session"),
            )
            for name in (
                "execute_first_bounded_user_session",
                "execute_second_bounded_user_session",
            )
        ),
        "total_session_call_count": _call_target_count(
            all_instructions,
            symbols.get("execute_fixed_user_session"),
        ),
        "session_helper_call_order_valid": _ordered_call_targets_present(
            instructions.get("execute_fixed_user_session", []),
            tuple(
                symbols.get(name)
                for name in (
                    "begin_fixed_user_session",
                    "fixed_user_session_succeeds",
                    "complete_fixed_user_session",
                )
            ),
        ) and _ordered_call_targets_present(
            instructions.get("fixed_user_session_succeeds", []),
            tuple(
                symbols.get(name)
                for name in (
                    "execute_fixed_user_runtime_status_transaction",
                    "validate_fixed_user_context_success_result",
                )
            ),
        ),
        "between_session_reset_order_valid": _repeated_session_reset_order_valid(
            "prepare_next_fixed_user_session",
            instructions,
            symbols,
        ),
        "terminal_reset_order_valid": _repeated_session_reset_order_valid(
            "finalize_repeated_session_coordinator",
            instructions,
            symbols,
        ),
        "later_capability_gate_valid": _ordered_call_targets_present(
            instructions.get("execute_runtime_status_boundaries", []),
            (
                symbols.get("execute_bounded_repeated_user_sessions"),
                symbols.get("execute_first_governed_capability"),
            ),
        ),
        "coordinator_backward_branches": backward_branch_records(
            instructions.get("execute_bounded_repeated_user_sessions", [])
        ),
    }


def _repeated_session_instruction_sets(all_instructions, symbols):
    return {
        name: _instructions_for_symbol(all_instructions, name, symbols)
        for name in BOUNDED_REPEATED_USER_SESSION_SYMBOLS
        if name in symbols
    }


def _repeated_session_reset_order_valid(entry_name, instructions, symbols) -> bool:
    entry_calls_reset = _calls_address(
        instructions.get(entry_name, []),
        symbols.get("reset_completed_fixed_user_session"),
    )
    reset_order_valid = _ordered_call_targets_present(
        instructions.get("reset_completed_fixed_user_session", []),
        tuple(
            symbols.get(name)
            for name in (
                "validate_fixed_user_session_cleanup",
                "reset_fixed_user_context_result",
                "reset_fixed_user_context_for_reuse",
            )
        ),
    )
    context_reset_order_valid = _ordered_call_targets_present(
        instructions.get("reset_fixed_user_context_for_reuse", []),
        tuple(
            symbols.get(name)
            for name in (
                "reset_fixed_user_execution_context_for_reuse",
                "validate_fixed_user_session_reset_state",
            )
        ),
    )
    return entry_calls_reset and reset_order_valid and context_reset_order_valid


def _repeated_session_overlap_count(coordinator, symbols) -> int:
    coordinator_range = _record_range(coordinator)
    protected_ranges = (
        (symbols.get("fixed_user_context"), symbols.get("fixed_user_context_end")),
        (symbols.get("fixed_user_context_result"), symbols.get("fixed_user_context_result_end")),
        (symbols.get("user_probe_data_start"), symbols.get("user_probe_data_end")),
        (symbols.get("user_probe_stack"), symbols.get("user_probe_stack_top")),
    )
    return sum(_ranges_overlap(coordinator_range, candidate) for candidate in protected_ranges)


def _fixed_user_context_storage_record(symbols, sections, load_segments):
    return _fixed_storage_record(
        symbols,
        sections,
        load_segments,
        "fixed_user_context",
        "fixed_user_context_end",
        128,
        16,
    )


def _fixed_user_context_result_storage_record(symbols, sections, load_segments):
    return _fixed_storage_record(
        symbols,
        sections,
        load_segments,
        "fixed_user_context_result",
        "fixed_user_context_result_end",
        32,
        8,
    )


def bounded_user_response_consumption_record(
    kernel_elf: Path,
    symbols: dict[str, int],
) -> dict[str, object]:
    all_instructions = parse_disassembly_instructions(
        run_text_command(["objdump", "-d", str(kernel_elf)])
    )
    instruction_sets = {
        symbol: _instructions_for_symbol(all_instructions, symbol, symbols)
        for symbol in BOUNDED_USER_RESPONSE_SYMBOLS
        if symbol in symbols
    }
    consumer = instruction_sets.get("user_response_consumer_start", [])
    first_handler = instruction_sets.get("handle_fixed_user_request", [])
    second_handler = instruction_sets.get("handle_fixed_user_response_consumption", [])
    resume = instruction_sets.get("enter_user_with_clear_registers", [])
    final_handler = instruction_sets.get("handle_fixed_user_final_consumption", [])
    record_copy = instruction_sets.get("copy_fixed_user_consumption_record", [])
    clearing = instruction_sets.get("clear_fixed_user_response_transaction", [])
    return {
        "symbols": symbol_record(symbols, BOUNDED_USER_RESPONSE_SYMBOLS),
        "transaction_phase": _symbol_range_record(
            symbols,
            "fixed_user_transaction_phase",
            "fixed_user_transaction_phase_end",
            8,
            8,
        ),
        "consumption_shadow": _symbol_range_record(
            symbols,
            "fixed_user_consumption_shadow",
            "fixed_user_consumption_shadow_end",
            48,
            8,
        ),
        "consumer_inside_user_page": _symbol_range_contains(
            symbols,
            "user_probe_code_start",
            "user_probe_code_end",
            "user_response_consumer_start",
            "user_response_consumer_end",
        ),
        "consumer_response_compare_count": _comparison_count(consumer),
        "consumer_record_store_count": _memory_store_count(consumer),
        "consumer_second_interrupt_present": _int_vector_present(consumer, 0x81),
        "resume_iretq_present": _mnemonic_present(resume, "iretq"),
        "total_iretq_count": _mnemonic_count(all_instructions, "iretq"),
        "initial_interrupt_present": _int_vector_present(
            _instructions_for_symbol(all_instructions, "user_privilege_probe_start", symbols),
            0x81,
        ),
        "first_handler_resume_call_order_valid": _ordered_call_targets_present(
            first_handler,
            tuple(
                symbols.get(name)
                for name in (
                    "prepare_user_response_resume",
                    "runtime_serial_write_ring3_response_resume_marker",
                )
            ),
        ),
        "second_handler_call_order_valid": _ordered_call_targets_present(
            second_handler,
            tuple(
                symbols.get(name)
                for name in (
                    "validate_ring3_response_frame",
                    "validate_user_visible_response",
                    "copy_fixed_user_consumption_record",
                    "validate_fixed_user_consumption_record",
                    "service_dependent_query",
                )
            ),
        ),
        "final_handler_call_order_valid": _ordered_call_targets_present(
            final_handler,
            tuple(
                symbols.get(name)
                for name in (
                    "validate_final_chain",
                    "runtime_serial_write_user_response_consumed_marker",
                    "clear_fixed_user_response_transaction",
                    "runtime_serial_write_fixed_user_response_marker",
                    "runtime_serial_write_fixed_user_request_marker",
                    "runtime_serial_write_ring3_probe_marker",
                )
            ),
        ),
        "record_copy_memory_move_count": _memory_move_count(record_copy),
        "response_revalidation_compare_count": _comparison_count(
            instruction_sets.get("fixed_user_response_matches_shadow", [])
        ),
        "response_clear_stosq_count": _rep_stosq_count(instruction_sets.get("clear_fixed_user_reused_storage", [])),
        "response_clear_zero_validation_present": _jumps_address(
            clearing,
            symbols.get("fixed_user_session_storage_is_zero"),
        ),
        "fixed_continuation_jump_present": _jumps_address(
            final_handler,
            symbols.get("privilege_ring0_continuation"),
        ),
        "prohibited_instructions": _fixed_user_request_prohibited_instructions(
            instruction_sets
        ),
    }
def _symbol_delta(symbols: dict[str, int], start_name: str, end_name: str) -> int:
    start = symbols.get(start_name)
    end = symbols.get(end_name)
    return end - start if start is not None and end is not None else -1


def _symbol_range_contains(
    symbols: dict[str, int],
    outer_start_name: str,
    outer_end_name: str,
    inner_start_name: str,
    inner_end_name: str,
) -> bool:
    values = tuple(
        symbols.get(name)
        for name in (
            outer_start_name,
            outer_end_name,
            inner_start_name,
            inner_end_name,
        )
    )
    if any(value is None for value in values):
        return False
    outer_start, outer_end, inner_start, inner_end = values
    return outer_start <= inner_start < inner_end <= outer_end


def _comparison_count(instructions) -> int:
    return sum(
        mnemonic.startswith("cmp") or mnemonic.startswith("test")
        for _, mnemonic, _ in instructions
    )


def _privilege_call_order_valid(kernel_elf: Path, symbols: dict[str, int]) -> bool:
    all_instructions = parse_disassembly_instructions(
        run_text_command(["objdump", "-d", str(kernel_elf)])
    )
    instructions = _instructions_for_symbol(all_instructions, "_start", symbols)
    required = (
        symbols.get("initialize_privilege_transition"),
        symbols.get("runtime_progression_entry"),
    )
    return _ordered_call_targets_present(instructions, required)


def _instruction_present(instruction_sets, mnemonic: str) -> bool:
    return any(
        candidate.startswith(mnemonic)
        for instructions in instruction_sets.values()
        for _, candidate, _ in instructions
    )


def _int_vector_present(instructions, vector: int) -> bool:
    return any(
        mnemonic == "int" and f"0x{vector:x}" in operands.lower()
        for _, mnemonic, operands in instructions
    )


def _jumps_address(instructions, target_address: int | None) -> bool:
    if target_address is None:
        return False
    return any(
        mnemonic.startswith("jmp") and instruction_target(operands) == target_address
        for _, mnemonic, operands in instructions
    )


def _fault_halt_paths_present(instruction_sets, symbols: dict[str, int]) -> bool:
    target = symbols.get("boot_terminal_halt")
    return all(
        _jumps_address(instruction_sets.get(name, []), target)
        for name in ("privilege_fault_sink", "privilege_double_fault_sink")
    )


def _privilege_prohibited_instructions(instruction_sets) -> list[str]:
    prohibited = {"syscall", "sysret", "sysretq", "swapgs", "sti", "wrmsr"}
    return sorted(
        {
            mnemonic
            for instructions in instruction_sets.values()
            for _, mnemonic, _ in instructions
            if mnemonic in prohibited
        }
    )


def _symbol_range_record(
    symbols: dict[str, int],
    start_symbol: str,
    end_symbol: str,
    required_size: int,
    required_alignment: int,
) -> dict[str, object]:
    start = symbols.get(start_symbol)
    end = symbols.get(end_symbol)
    size = end - start if start is not None and end is not None else -1
    return {
        "start_symbol": start_symbol,
        "end_symbol": end_symbol,
        "start_address": _hex(start) if start is not None else "",
        "end_address": _hex(end) if end is not None else "",
        "size_bytes": size,
        "required_size_bytes": required_size,
        "required_alignment_bytes": required_alignment,
        "start_aligned": start is not None and start % required_alignment == 0,
    }


def _fixed_mapping_call_order_valid(
    kernel_elf: Path,
    symbols: dict[str, int],
) -> bool:
    all_instructions = parse_disassembly_instructions(
        run_text_command(["objdump", "-d", str(kernel_elf)])
    )
    instructions = _instructions_for_symbol(all_instructions, "_start", symbols)
    targets = [
        instruction_target(operands)
        for _, mnemonic, operands in instructions
        if mnemonic.startswith("call")
    ]
    required = (
        symbols.get("initialize_fixed_user_mapping_tables"),
        symbols.get("validate_fixed_user_mapping_policy"),
        symbols.get("activate_fixed_user_mapping_root"),
        symbols.get("run_fixed_user_mapping_survival_probe"),
        symbols.get("runtime_progression_entry"),
    )
    if any(target is None for target in required):
        return False
    position = -1
    for target in required:
        try:
            position = targets.index(target, position + 1)
        except ValueError:
            return False
    return True


def _state_accessor_instructions(instruction_sets):
    names = (
        "runtime_state_cell_store",
        "runtime_state_cell_state",
        "runtime_state_cell_reserved",
        "runtime_state_cell_generation",
    )
    return [
        instruction
        for name in names
        for instruction in instruction_sets.get(name, [])
    ]


def _memory_move_count(instructions) -> int:
    return sum(
        mnemonic.startswith("mov") and ("(" in operands or "[" in operands)
        for _, mnemonic, operands in instructions
    )


def _memory_store_count(instructions) -> int:
    return sum(
        mnemonic.startswith("mov")
        and "," in operands
        and ("(" in operands.rsplit(",", 1)[-1] or "[" in operands.rsplit(",", 1)[-1])
        for _, mnemonic, operands in instructions
    )


def _rep_stosq_count(instructions) -> int:
    return sum(
        mnemonic == "rep" and _is_qword_stos(operands)
        for _, mnemonic, operands in instructions
    )


def _is_qword_stos(operands: str) -> bool:
    normalized = operands.lstrip()
    if normalized.startswith("stosq"):
        return True
    return (
        normalized.startswith("stos ")
        and "%rax" in normalized
        and "%rdi" in normalized
    )


def _fixed_user_request_prohibited_instructions(instruction_sets) -> list[str]:
    prohibited = {"syscall", "sysret", "sysretq", "swapgs", "sti", "wrmsr"}
    return sorted(
        {
            mnemonic
            for instructions in instruction_sets.values()
            for _, mnemonic, _ in instructions
            if mnemonic in prohibited
        }
    )


def _cpu_instruction_sets(all_instructions, symbol_addresses) -> dict[str, list[tuple[int, str, str]]]:
    symbol_names = ("_start", *CPU_EXTENDED_STATE_SYMBOLS[:7])
    return {
        symbol: _instructions_for_symbol(all_instructions, symbol, symbol_addresses)
        for symbol in symbol_names
        if symbol in symbol_addresses
    }


def _instructions_for_symbol(all_instructions, symbol: str, symbol_addresses):
    start = symbol_addresses[symbol]
    later = [address for address in symbol_addresses.values() if address > start]
    end = min(later) if later else None
    return [
        instruction
        for instruction in all_instructions
        if instruction[0] >= start and (end is None or instruction[0] < end)
    ]


def _cpu_probe_buffer_record(symbols: dict[str, int]) -> dict[str, object]:
    start = symbols.get("simd_probe_result")
    end = symbols.get("simd_probe_result_end")
    size = end - start if start is not None and end is not None else -1
    return {
        "start_address": _hex(start) if start is not None else "",
        "end_address": _hex(end) if end is not None else "",
        "size_bytes": size,
        "required_alignment_bytes": 16,
        "start_aligned": start is not None and start % 16 == 0,
    }


def _pre_odin_call_order_valid(instructions, symbols: dict[str, int]) -> bool:
    targets = (
        symbols.get("initialize_cpu_extended_state"),
        symbols.get("run_simd_survival_probe"),
        symbols.get("runtime_progression_entry"),
    )
    return _ordered_call_targets_present(instructions, targets)


def _initialization_call_chain_valid(instructions, symbols: dict[str, int]) -> bool:
    targets = tuple(symbols.get(name) for name in CPU_EXTENDED_STATE_SYMBOLS[1:6])
    return _ordered_call_targets_present(instructions, targets)


def _ordered_call_targets_present(instructions, targets: tuple[int | None, ...]) -> bool:
    if any(target is None for target in targets):
        return False
    calls = [
        instruction_target(operands)
        for _, mnemonic, operands in instructions
        if mnemonic.startswith("call")
    ]
    position = -1
    for target in targets:
        try:
            position = calls.index(target, position + 1)
        except ValueError:
            return False
    return True


def _register_access_count(instruction_sets, register: str) -> int:
    return sum(
        register in operands.lower()
        for instructions in instruction_sets.values()
        for _, mnemonic, operands in instructions
        if mnemonic.startswith("mov")
    )


def _mnemonic_present(instructions, mnemonic: str) -> bool:
    return _mnemonic_count(instructions, mnemonic) > 0


def _mnemonic_count(instructions, mnemonic: str) -> int:
    return sum(candidate.startswith(mnemonic) for _, candidate, _ in instructions)


def prohibited_extended_state_instructions(
    instructions: list[tuple[int, str, str]],
) -> list[dict[str, str]]:
    return [
        {"address": _hex(address), "mnemonic": mnemonic, "operands": operands.strip()}
        for address, mnemonic, operands in instructions
        if _is_prohibited_extended_state_instruction(mnemonic, operands)
    ]


def _is_prohibited_extended_state_instruction(mnemonic: str, operands: str) -> bool:
    lowered_operands = operands.lower()
    if mnemonic == "xsetbv":
        return True
    if re.search(r"\b(?:ymm|zmm)[0-9]+\b", lowered_operands):
        return True
    return mnemonic.startswith(AVX_MNEMONIC_PREFIXES)


def _calls_address(
    instructions: list[tuple[int, str, str]],
    target_address: int | None,
) -> bool:
    if target_address is None:
        return False
    return any(
        mnemonic.startswith("call") and instruction_target(operands) == target_address
        for _, mnemonic, operands in instructions
    )


def _call_target_count(
    instructions: list[tuple[int, str, str]],
    target_address: int | None,
) -> int:
    if target_address is None:
        return 0
    return sum(
        mnemonic.startswith("call") and instruction_target(operands) == target_address
        for _, mnemonic, operands in instructions
    )


def symbol_record(
    symbols: dict[str, int],
    names: tuple[str, ...],
) -> dict[str, object]:
    return {
        symbol: {
            "present": symbol in symbols,
            "address": _hex(symbols[symbol]) if symbol in symbols else "",
        }
        for symbol in names
    }


def disassemble_symbol(kernel_elf: Path, symbol: str) -> str:
    commands = (
        ["objdump", f"--disassemble-symbols={symbol}", str(kernel_elf)],
        ["objdump", f"--disassemble={symbol}", str(kernel_elf)],
    )
    for command in commands:
        output = run_text_command(command)
        if output:
            return output
    return ""


def run_text_command(command: list[str]) -> str:
    try:
        result = subprocess.run(command, check=False, capture_output=True, text=True)
    except OSError:
        return ""
    return result.stdout if result.returncode == 0 else ""


def parse_disassembly_instructions(text: str) -> list[tuple[int, str, str]]:
    return [
        (instruction.address, instruction.mnemonic, instruction.operands)
        for instruction in parse_disassembly_instruction_lines(text)
    ]


def build_ring3_response_consumer_evidence(
    disassembly: str,
    symbols: dict[str, int],
    expected_offsets: tuple[int, ...] | None = None,
) -> dict[str, object]:
    start = symbols.get("user_response_consumer_start")
    end = symbols.get("user_response_consumer_end")
    instructions = extract_function_disassembly(disassembly, start, end)
    governed_offsets = expected_offsets or runtime_status_response_offsets()
    analysis = _analyze_ring3_response_consumer(instructions, governed_offsets)
    return _format_ring3_response_consumer_evidence(
        start is not None and end is not None,
        instructions,
        governed_offsets,
        analysis,
    )


def parse_disassembly_instruction_lines(text: str) -> list[DisassemblyInstruction]:
    """Parse GNU or LLVM instructions without relying on symbol labels."""
    instructions: list[DisassemblyInstruction] = []
    for line in text.splitlines():
        match = INSTRUCTION_LINE.match(line)
        if match is not None:
            instructions.append(
                DisassemblyInstruction(
                    int(match.group(1), 16),
                    match.group(2).lower(),
                    match.group(3),
                    line,
                )
            )
    return instructions


def extract_function_disassembly(
    disassembly: str,
    start_address: int | None,
    end_address: int | None,
) -> list[DisassemblyInstruction]:
    if start_address is None or end_address is None or end_address <= start_address:
        return []
    instructions = parse_disassembly_instruction_lines(disassembly)
    bounded = [
        instruction
        for instruction in instructions
        if start_address <= instruction.address < end_address
    ]
    return sorted(bounded, key=lambda instruction: instruction.address)


def normalize_instruction_mnemonic(mnemonic: str) -> str:
    """Normalize equivalent GNU and LLVM comparison spellings."""
    normalized = mnemonic.lower()
    if normalized in {"cmp", "cmpb", "cmpw", "cmpl", "cmpq"}:
        return "cmp"
    return normalized


def normalize_instruction_operands(operands: str) -> str:
    """Remove cosmetic GNU and LLVM operand syntax differences."""
    without_comment = operands.split("#", 1)[0].lower()
    without_prefixes = without_comment.replace("%", "").replace("$", "")
    return re.sub(r"\s+", "", without_prefixes)


def find_ring3_response_comparisons(
    instructions: list[DisassemblyInstruction],
    expected_offsets: tuple[int, ...],
) -> dict[str, object]:
    comparison_indices: list[int] = []
    comparison_lines: list[str] = []
    observed_offsets: set[int] = set()
    for index, instruction in enumerate(instructions):
        if normalize_instruction_mnemonic(instruction.mnemonic) != "cmp":
            continue
        comparison_indices.append(index)
        comparison_lines.append(instruction.original_line)
        offset = _memory_offset_for_register(instruction.operands, "rdi")
        if offset in expected_offsets:
            observed_offsets.add(offset)
    return {
        "count": len(comparison_indices),
        "indices": tuple(comparison_indices),
        "lines": tuple(comparison_lines),
        "observed_offsets": tuple(sorted(observed_offsets)),
    }


def find_consumption_record_success_stores(
    instructions: list[DisassemblyInstruction],
) -> tuple[int, ...]:
    return tuple(
        index
        for index, instruction in enumerate(instructions)
        if normalize_instruction_mnemonic(instruction.mnemonic).startswith("mov")
        and _memory_destination_uses_register(instruction.operands, "rsi")
    )


def find_second_fixed_user_interrupt(
    instructions: list[DisassemblyInstruction],
) -> tuple[int, ...]:
    return tuple(
        index
        for index, instruction in enumerate(instructions)
        if normalize_instruction_mnemonic(instruction.mnemonic) == "int"
        and normalize_instruction_operands(instruction.operands) in {"0x81", "81", "81h"}
    )


def validate_response_consumer_order(
    instructions: list[DisassemblyInstruction],
    comparison_indices: tuple[int, ...],
    success_store_indices: tuple[int, ...],
    interrupt_indices: tuple[int, ...],
) -> dict[str, bool]:
    comparisons_before_stores = bool(comparison_indices and success_store_indices)
    if comparisons_before_stores:
        comparisons_before_stores = max(comparison_indices) < min(success_store_indices)
    stores_before_interrupt = bool(success_store_indices and len(interrupt_indices) == 1)
    if stores_before_interrupt:
        stores_before_interrupt = max(success_store_indices) < interrupt_indices[0]
    guard_after_interrupt = _guard_follows_interrupt(instructions, interrupt_indices)
    return {
        "comparisons_before_success_store": comparisons_before_stores,
        "success_store_before_interrupt": stores_before_interrupt,
        "fail_closed_guard_after_interrupt": guard_after_interrupt,
        "order_valid": (
            comparisons_before_stores
            and stores_before_interrupt
            and guard_after_interrupt
        ),
    }


def _analyze_ring3_response_consumer(
    instructions: list[DisassemblyInstruction],
    governed_offsets: tuple[int, ...],
) -> dict[str, object]:
    comparisons = find_ring3_response_comparisons(instructions, governed_offsets)
    success_stores = find_consumption_record_success_stores(instructions)
    interrupts = find_second_fixed_user_interrupt(instructions)
    ordering = validate_response_consumer_order(
        instructions,
        comparisons["indices"],
        success_stores,
        interrupts,
    )
    observed_offsets = comparisons["observed_offsets"]
    return {
        "comparisons": comparisons,
        "success_stores": success_stores,
        "interrupts": interrupts,
        "ordering": ordering,
        "observed_offsets": observed_offsets,
        "missing_offsets": tuple(
            offset for offset in governed_offsets if offset not in observed_offsets
        ),
    }


def _format_ring3_response_consumer_evidence(
    symbol_found: bool,
    instructions: list[DisassemblyInstruction],
    governed_offsets: tuple[int, ...],
    analysis: dict[str, object],
) -> dict[str, object]:
    comparisons = analysis["comparisons"]
    success_stores = analysis["success_stores"]
    interrupts = analysis["interrupts"]
    ordering = analysis["ordering"]
    missing_offsets = analysis["missing_offsets"]
    return {
        "ring3_response_consumer_symbol_found": symbol_found,
        "ring3_response_consumer_instruction_count": len(instructions),
        "ring3_response_compare_count": comparisons["count"],
        "ring3_response_expected_offsets": [
            _offset_hex(value) for value in governed_offsets
        ],
        "ring3_response_observed_offsets": [
            _offset_hex(value) for value in analysis["observed_offsets"]
        ],
        "ring3_response_missing_offsets": [_offset_hex(value) for value in missing_offsets],
        "ring3_response_success_store_count": len(success_stores),
        "ring3_response_second_interrupt_present": len(interrupts) == 1,
        "ring3_response_comparisons_before_success_store": ordering[
            "comparisons_before_success_store"
        ],
        "ring3_response_success_store_before_interrupt": ordering[
            "success_store_before_interrupt"
        ],
        "ring3_response_fail_closed_guard_present": ordering[
            "fail_closed_guard_after_interrupt"
        ],
        "ring3_response_order_valid": (
            symbol_found
            and bool(instructions)
            and comparisons["count"] >= len(governed_offsets)
            and bool(governed_offsets)
            and not missing_offsets
            and len(success_stores) >= RING3_RESPONSE_REQUIRED_SUCCESS_STORES
            and ordering["order_valid"]
        ),
    }


def _memory_offset_for_register(operands: str, register: str) -> int | None:
    normalized = normalize_instruction_operands(operands)
    att_match = re.search(
        rf"(?:(0x[0-9a-f]+|[0-9]+))?\({re.escape(register)}\)",
        normalized,
    )
    if att_match is not None:
        return int(att_match.group(1), 0) if att_match.group(1) else 0
    intel_match = re.search(
        rf"\[{re.escape(register)}(?:\+(0x[0-9a-f]+|[0-9]+))?\]",
        normalized,
    )
    if intel_match is not None:
        return int(intel_match.group(1), 0) if intel_match.group(1) else 0
    return None


def _memory_destination_uses_register(operands: str, register: str) -> bool:
    normalized = normalize_instruction_operands(operands)
    parts = normalized.split(",")
    if len(parts) < 2:
        return False
    destination = parts[0] if "[" in normalized else parts[-1]
    return f"[{register}" in destination or f"({register})" in destination


def _guard_follows_interrupt(
    instructions: list[DisassemblyInstruction],
    interrupt_indices: tuple[int, ...],
) -> bool:
    if len(interrupt_indices) != 1:
        return False
    return any(
        index > interrupt_indices[0]
        and normalize_instruction_mnemonic(instruction.mnemonic) == "ud2"
        for index, instruction in enumerate(instructions)
    )


def _offset_hex(value: int) -> str:
    return f"0x{value:02x}"


def runtime_status_response_offsets(
    contract_path: Path = RUNTIME_STATUS_CONTRACT_PATH,
) -> tuple[int, ...]:
    try:
        contract = json.loads(contract_path.read_text())
        fields = contract["response"]["fields"]
        offsets = tuple(field["offset"] for field in fields)
    except (OSError, json.JSONDecodeError, KeyError, TypeError):
        return ()
    if not offsets or any(not isinstance(offset, int) or offset < 0 for offset in offsets):
        return ()
    return offsets


def backward_branch_records(
    instructions: list[tuple[int, str, str]],
) -> list[dict[str, str]]:
    records = []
    for address, mnemonic, operands in instructions:
        target = branch_target(mnemonic, operands)
        if target is not None and target < address:
            records.append({"instruction_address": _hex(address), "target_address": _hex(target)})
    return records


def branch_target(mnemonic: str, operands: str) -> int | None:
    if BRANCH_MNEMONIC.fullmatch(mnemonic) is None:
        return None
    return instruction_target(operands)


def instruction_target(operands: str) -> int | None:
    match = HEX_OPERAND.search(operands)
    return int(match.group(1), 16) if match is not None else None


def load_layout(header: ElfHeader, load_segments: list[ProgramHeader]) -> LoadLayout:
    minimum_vaddr = minimum_load_virtual_address(load_segments)
    minimum_paddr = minimum_load_physical_address(load_segments)
    has_lower_load = any(is_lower_half(segment.virtual_address) for segment in load_segments)
    all_higher_load = bool(load_segments) and not has_lower_load
    entry_is_lower = is_lower_half(header.entry)
    blocker = LOWER_HALF_PHDR_BLOCKER if has_lower_load else "none"
    return LoadLayout(
        minimum_load_virtual_address=minimum_vaddr,
        minimum_load_physical_address=minimum_paddr,
        has_lower_half_load_segment=has_lower_load,
        all_load_segments_higher_half=all_higher_load,
        entry_is_lower_half=entry_is_lower,
        entry_address_class=address_class(header.entry),
        blocker_category=blocker,
    )


def minimum_load_virtual_address(load_segments: list[ProgramHeader]) -> int | None:
    if not load_segments:
        return None
    return min(segment.virtual_address for segment in load_segments)


def minimum_load_physical_address(load_segments: list[ProgramHeader]) -> int | None:
    if not load_segments:
        return None
    return min(segment.physical_address for segment in load_segments)


def address_class(address: int) -> str:
    if address == 0:
        return "zero"
    if is_lower_half(address):
        return "lower-half"
    return "higher-half"


def is_lower_half(address: int) -> bool:
    return 0 < address < LOWER_HALF_LIMIT


def detected_issues(
    header: ElfHeader,
    load_segments: list[ProgramHeader],
    symbol_address: int | None,
    layout: LoadLayout,
) -> list[str]:
    issues: list[str] = []
    if header.elf_type != ET_EXEC:
        issues.append("linker_output_invalid")
    if header.machine != EM_X86_64:
        issues.append("wrong_architecture")
    if header.entry == 0:
        issues.append("invalid_kernel_entry")
    if not load_segments:
        issues.append("missing_load_segments")
    if symbol_address is None or symbol_address != header.entry:
        issues.append("invalid_kernel_entry")
    if layout.has_lower_half_load_segment:
        issues.append(LOWER_HALF_PHDR_BLOCKER)
    return sorted(set(issues))


def blocker_category(issues: list[str]) -> str:
    if LOWER_HALF_PHDR_BLOCKER in issues:
        return LOWER_HALF_PHDR_BLOCKER
    if "missing_load_segments" in issues:
        return "missing_load_segments"
    if "invalid_kernel_entry" in issues:
        return "invalid_kernel_entry"
    if "wrong_architecture" in issues:
        return "invalid_kernel_elf"
    if "linker_output_invalid" in issues:
        return "linker_output_invalid"
    return "none"


def proves_for(issues: list[str]) -> list[str]:
    if issues:
        return ["kernel ELF loadability was inspected"]
    return [
        "kernel ELF is an x86_64 executable",
        "kernel ELF has an entry point matching _start",
        "kernel ELF has PT_LOAD segments",
        "kernel ELF load layout was inspected for Limine lower-half PHDR rejection",
    ]


def malformed_report(kernel_elf: Path, linker_script: Path, issue: str) -> dict[str, object]:
    return {
        "version": 0,
        "phase": "v0.4.2",
        "evidence_type": "kernel-elf-loadability",
        "generated_by": "scripts/kernel_elf_report.py",
        "kernel_elf": "artifacts/runtime/boot_image/image-root/boot/kozo/kozo-kernel.elf",
        "linker_script": _repo_path(linker_script),
        "architecture": "",
        "elf_class": "",
        "endianness": "",
        "elf_type": "",
        "entry_symbol": "_start",
        "entry_address": "",
        "entry_symbol_address": "",
        "entry_symbol_matches_entry": False,
        "entry_is_lower_half": False,
        "entry_address_class": "zero",
        "memory_evidence_region": memory_evidence_region_record({}),
        "runtime_progression_symbols": runtime_progression_symbol_record({}),
        "controlled_runtime_loop": controlled_runtime_loop_record(kernel_elf, {}),
        "first_governed_runtime_capability": first_capability_record(kernel_elf, {}),
        "cpu_extended_state_initialization": cpu_extended_state_record(kernel_elf, {}),
        "runtime_state_transition_capability": runtime_state_transition_record(kernel_elf, {}),
        "fixed_user_mapping_foundation": fixed_user_mapping_record(kernel_elf, {}),
        "bounded_privilege_transition_probe": bounded_privilege_transition_record(kernel_elf, {}),
        "fixed_user_request_boundary": fixed_user_request_boundary_record(kernel_elf, {}),
        "bounded_user_response_consumption": bounded_user_response_consumption_record(kernel_elf, {}),
        "fixed_user_runtime_status_service": fixed_user_runtime_status_service_record(kernel_elf, {}),
        "program_header_count": 0,
        "section_count": 0,
        "load_segments": [],
        "virtual_base": "",
        "physical_load_base": "",
        "minimum_load_virtual_address": "",
        "minimum_load_physical_address": "",
        "has_lower_half_load_segment": False,
        "all_load_segments_higher_half": False,
        "load_layout_blocker": "invalid_kernel_elf",
        "detected_issues": ["invalid_kernel_elf"],
        "blocker_category": "invalid_kernel_elf",
        "proves": ["kernel ELF loadability was inspected"],
        "does_not_prove": REQUIRED_NON_CLAIMS,
        "detail": issue,
    }


def segment_record(segment: ProgramHeader) -> dict[str, object]:
    return {
        "type": "PT_LOAD",
        "flags": segment_flags(segment.flags),
        "offset": _hex(segment.offset),
        "virtual_address": _hex(segment.virtual_address),
        "physical_address": _hex(segment.physical_address),
        "file_size": _hex(segment.file_size),
        "memory_size": _hex(segment.memory_size),
        "alignment": _hex(segment.alignment),
    }


def segment_flags(flags: int) -> str:
    return "".join(
        (
            "r" if flags & 4 else "-",
            "w" if flags & 2 else "-",
            "x" if flags & 1 else "-",
        )
    )


def _hex(value: int) -> str:
    return f"0x{value:x}"


def _repo_path(path: Path) -> str:
    return str(path).removeprefix(str(Path.cwd()) + "/")


def verify_kernel_determinism(first: Path, second: Path) -> None:
    from harness.fixed_rust_user import read_sections, read_symbols
    from harness.user_exception_evidence import image_record, production_image_issue

    root = Path(__file__).resolve().parents[1]
    if first.samefile(second):
        raise ValueError("expected two independent build outputs")
    reference = first.read_bytes()
    candidate = second.read_bytes()
    if reference != candidate:
        raise ValueError("whole kernel ELF differs: " + " != ".join(
            hashlib.sha256(blob).hexdigest() for blob in (reference, candidate)))
    for token in (b"/" + b"Users/", b"/home/", b"/tmp/", b"/private/var/", b"/_work/",
                  b"/runner/", b"/var/tmp/", b"kozo-release-candidate.", bytes(root)):
        if token in candidate:
            raise ValueError(f"build path in production ELF: {token!r}")
    pin = json.loads((root / "contracts/fixed_user_request_boundary_contract.v2.json").read_bytes())["production_user_page"]
    sections = read_sections(candidate)
    symbols = {s["name"] for s in read_symbols(sections)}
    if not {"bounded_timer_interrupt", "handle_bounded_timer", "timer_window"} <= symbols:
        raise ValueError("production ELF lacks closed timer boundary")
    pages = [s["data"] for s in sections if s["name"] == pin["section"]]
    if len(pages) != 1 or len(pages[0]) != pin["size_bytes"] or hashlib.sha256(pages[0]).hexdigest() != pin["sha256"]:
        raise ValueError("production user page differs from its reviewed pin")
    issue = production_image_issue(image_record(second))
    if issue:
        raise ValueError(issue)
    print("Identical production kernel ELFs: SHA-256", hashlib.sha256(candidate).hexdigest())


if __name__ == "__main__":
    if sys.argv[1:2] == ["--compare"]:
        if len(sys.argv) != 4:
            raise SystemExit("usage: kernel_elf_report.py --compare RELEASE_ELF CHECKOUT_ELF")
        verify_kernel_determinism(Path(sys.argv[2]), Path(sys.argv[3]))
        raise SystemExit(0)
    raise SystemExit(main())
