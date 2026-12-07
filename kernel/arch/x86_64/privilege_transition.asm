bits 64

%include "kernel/arch/x86_64/runtime_layout.inc"

; This file owns the fixed privilege transaction and its supervisor shadows.
; It does not own runtime-status policy; Odin supplies the validated snapshot
; consumed by the fixed response formatter.

global initialize_privilege_transition
global enter_bounded_ring3_probe
global execute_fixed_user_runtime_status_transaction
global governed_gdt
global governed_gdt_end
global governed_tss
global governed_tss_end
global governed_idt
global governed_idt_end
global privilege_return_stack
global privilege_return_stack_top
global double_fault_stack
global double_fault_stack_top
global privilege_probe_state
global fixed_user_request_shadow
global fixed_user_request_shadow_end
global fixed_user_response_shadow
global fixed_user_response_shadow_end
global fixed_user_response_verify
global fixed_user_response_verify_end
global fixed_user_consumption_shadow
global fixed_user_consumption_shadow_end
global fixed_user_transaction_phase
global fixed_user_transaction_phase_end
global fixed_user_context
global fixed_user_context_end
global fixed_user_context_result
global fixed_user_context_result_end
global fixed_user_request_success_state
global saved_odin_return_stack
global user_probe_code_start
global user_probe_code_end
global user_privilege_probe_start
global user_privilege_probe_end
global user_response_consumer_start
global user_response_consumer_interrupt_return
global user_response_consumer_end
global privilege_return_handler
global privilege_ring0_continuation
global handle_fixed_user_request
global handle_fixed_user_response_consumption
global validate_ring3_request_frame
global validate_ring3_response_frame
global prepare_user_response_resume
global resume_fixed_user_response_consumer
global validate_user_visible_response
global fixed_user_response_matches_shadow
global copy_fixed_user_consumption_record
global validate_fixed_user_consumption_record
global clear_fixed_user_response_transaction
global initialize_fixed_user_execution_context
global validate_fixed_user_execution_context_ready
global activate_fixed_user_execution_context
global record_fixed_user_context_transition
global validate_fixed_user_context_return
global commit_fixed_user_context_result
global clear_fixed_user_execution_context
global validate_fixed_user_execution_context_cleared
global validate_fixed_user_context_success_result
global validate_fixed_user_session_cleanup
global reset_fixed_user_context_result
global reset_fixed_user_execution_context_for_reuse
global validate_fixed_user_session_reset_state
global validate_fixed_user_session_identity_sequence
global invalidate_fixed_user_session_state
global fixed_user_context_is_uninitialized
global fixed_user_context_result_is_initial
global observed_governed_gdtr
global observed_governed_idtr
global observed_task_register
global write_user_boundary_failure

extern walk_page_mapping
extern physical_for_kernel_virtual
extern user_probe_data_start
extern user_probe_stack
extern repeated_user_session_coordinator
extern runtime_serial_write_ring3_enter_marker
extern runtime_serial_write_user_request_copy_in_marker
extern runtime_serial_write_user_runtime_status_service_enter_marker
extern runtime_serial_write_user_runtime_status_service_ok_marker
extern runtime_serial_write_user_response_copy_out_marker
extern runtime_serial_write_ring3_response_resume_marker
extern runtime_serial_write_user_response_consumed_marker
extern runtime_serial_write_fixed_user_response_marker
extern runtime_serial_write_fixed_user_request_marker
extern runtime_serial_write_ring3_probe_marker
extern runtime_serial_write_ring0_return_marker
extern runtime_status_snapshot
extern evaluate_bounded_user_argument
extern evaluate_dependent_config_query
extern boot_terminal_halt
extern kozo_rust_user_request_entry
extern kozo_rust_user_response_entry
extern kozo_rust_user_final_entry

%define PAGE_QWORDS (KOZO_PAGE_SIZE / 8)
%define GDT_ENTRY_COUNT 7
%define GDT_SIZE (GDT_ENTRY_COUNT * 8)
%define GDT_LIMIT (GDT_SIZE - 1)
%define TSS_SIZE 104
%define TSS_LIMIT (TSS_SIZE - 1)
%define IDT_ENTRY_COUNT 256
%define IDT_SIZE (IDT_ENTRY_COUNT * 16)
%define IDT_LIMIT (IDT_SIZE - 1)

%define PTE_PRESENT 0x001
%define PTE_WRITABLE 0x002
%define PTE_USER 0x004
%define PTE_NX 0x8000000000000000

%define KERNEL_CODE_DESCRIPTOR 0x00af9b000000ffff
%define KERNEL_DATA_DESCRIPTOR 0x00cf93000000ffff
%define USER_DATA_DESCRIPTOR 0x00cff3000000ffff
%define USER_CODE_DESCRIPTOR 0x00affb000000ffff
%define TSS_AVAILABLE_ACCESS 0x89
%define TSS_BUSY_ACCESS 0x8b

%define INTERRUPT_GATE_DPL0 0x8e
%define INTERRUPT_GATE_DPL3 0xee
%define DOUBLE_FAULT_IST_INDEX 1

%define USER_INITIAL_RSP (USER_PROBE_STACK_TOP_VA - 16)
%define USER_RFLAGS 0x2
%define USER_EXCEPTION_STATUS 0x106
%define USER_PAGE_FAULT_STATUS 0x10e
%define TERMINAL_REVOKE -1
%define PF_AUTHORIZED_REVOKE -2
%define PF_FAILED_REVOKE -3
%ifdef KOZO_FAULT_SESSION
%if KOZO_FAULT_MODE == 37
%define BOUNDED_PF_ENABLED 1
%endif
%endif
%define USER_STACK_SENTINEL 0x4b4f5a4f55534552
%define USER_PROBE_FAILURE_TOKEN 0x4641494c50524956
%define PRIVILEGE_PROBE_SUCCESS_STATE 0x4b4f5a4f52335230
%define FIXED_USER_REQUEST_SUCCESS_STATE 0x4b4f5a4f55524251

%define PRIVILEGE_TRANSITION_SUCCESS 0
%define PRIVILEGE_GDT_INVALID 1
%define PRIVILEGE_TSS_INVALID 2
%define PRIVILEGE_IDT_INVALID 3
%define PRIVILEGE_USER_ENTRY_INVALID 4
%define PRIVILEGE_USER_STACK_INVALID 5
%define PRIVILEGE_RETURN_FRAME_INVALID 6
%define PRIVILEGE_USER_PROBE_FAILED 7
%define PRIVILEGE_RING0_CONTINUATION_FAILED 8
%define FIXED_USER_REQUEST_RANGE_INVALID 9
%define FIXED_USER_REQUEST_COPY_IN_FAILED 10
%define FIXED_USER_REQUEST_INVALID 11
%define FIXED_USER_REQUEST_SERVICE_FAILED 12
%define FIXED_USER_RESPONSE_INVALID 13
%define FIXED_USER_RESPONSE_COPY_OUT_FAILED 14
%define FIXED_USER_RESPONSE_READBACK_FAILED 15
%define FIXED_USER_BUFFER_CLEAR_FAILED 16
%define FIXED_USER_CONTINUATION_INVALID 17
%define USER_RESPONSE_PHASE_INVALID 18
%define USER_RESPONSE_RESUME_FRAME_INVALID 19
%define USER_RESPONSE_SPAN_INVALID 20
%define USER_RESPONSE_CONTENT_INVALID 21
%define USER_RESPONSE_RECORD_COPY_FAILED 22
%define USER_RESPONSE_RECORD_INVALID 23
%define USER_RESPONSE_CLEAR_FAILED 24
%define USER_RESPONSE_CONTINUATION_INVALID 25

%define FIXED_USER_REQUEST_QWORDS (FIXED_USER_REQUEST_SIZE / 8)
%define FIXED_USER_RESPONSE_QWORDS (FIXED_USER_RESPONSE_SIZE / 8)
%define FIXED_USER_CONSUMPTION_RECORD_QWORDS (FIXED_USER_CONSUMPTION_RECORD_SIZE / 8)
%define USER_DATA_EFFECTIVE_FLAGS (PTE_PRESENT | PTE_WRITABLE | PTE_USER)

section .user_probe_code progbits alloc exec nowrite align=4096
align 4096
user_probe_code_start:
user_privilege_probe_start:
    mov rdx, rsp
    mov rax, USER_STACK_SENTINEL
    push rax
    pop rcx
    cmp rcx, rax
    jne user_privilege_probe_failed
    cmp rsp, rdx
    jne user_privilege_probe_failed
    call kozo_rust_user_request_entry
    test eax, eax
    jnz user_privilege_probe_failed
    mov rax, USER_INITIAL_RSP
    cmp rsp, rax
    jne user_privilege_probe_failed
user_rust_request_interrupt:
    mov rsp, USER_INITIAL_RSP
    push qword USER_RFLAGS
    popfq
    int KOZO_PRIVILEGE_RETURN_VECTOR
user_privilege_probe_after_interrupt:
    ud2

user_privilege_probe_failed:
    mov rdi, FIXED_USER_REQUEST_VA
    mov rax, USER_PROBE_FAILURE_TOKEN
    mov [rdi], rax
    jmp user_rust_request_interrupt
user_privilege_probe_end:

user_response_consumer_start:
%ifdef KOZO_CHAIN_LATE_QUERY
    mov rdi, FIXED_USER_FIXTURE_SELECTOR_VA
    mov byte [rdi], 1
    jmp user_privilege_probe_start
%endif
    mov rdx, rsp
    mov rax, USER_STACK_SENTINEL
    push rax
    pop rcx
    cmp rcx, rax
    jne user_rust_response_failed
    cmp rsp, rdx
    jne user_rust_response_failed
    call kozo_rust_user_response_entry
    test eax, eax
    jnz user_rust_response_failed
    mov rax, USER_INITIAL_RSP
    cmp rsp, rax
    jne user_rust_response_failed
user_rust_response_interrupt:
%ifdef KOZO_CHAIN_SELECTOR
    mov rdi, FIXED_USER_QUERY_VA
    xor dword [rdi + 8], 1
    xor qword [rdi + 32], 1
%elifdef KOZO_CHAIN_PARENT
    mov rdi, FIXED_USER_QUERY_VA
    xor qword [rdi + 24], 1
    xor qword [rdi + 32], 1
%elifdef KOZO_CHAIN_GAP
    mov rdi, FIXED_USER_FIXTURE_SELECTOR_VA
    mov byte [rdi + 1], 1
%elifdef KOZO_CHAIN_TAIL
    mov rdi, FIXED_USER_QUERY_VA
    mov byte [rdi + 40], 1
%endif
    mov rsp, USER_INITIAL_RSP
    push qword USER_RFLAGS
    popfq
    int KOZO_PRIVILEGE_RETURN_VECTOR
user_response_consumer_interrupt_return:
    ud2
user_rust_response_failed:
    mov rdi, FIXED_USER_RESPONSE_VA
    mov qword [rdi + 80], USER_RESPONSE_CONTENT_INVALID
    jmp user_rust_response_interrupt
user_response_consumer_end:

global user_final_consumer_start, user_final_consumer_interrupt_return, user_final_consumer_end
user_final_consumer_start:
%ifdef KOZO_CHAIN_LATE_FINAL
    mov rdi, FIXED_USER_FIXTURE_SELECTOR_VA
    mov byte [rdi], 1
    jmp user_privilege_probe_start
%endif
    call kozo_rust_user_final_entry
    test eax, eax
    jnz .failed
    mov rax, USER_INITIAL_RSP
    cmp rsp, rax
    je .return
.failed:
    mov rdi, USER_PROBE_DATA_VA + 0x200
    mov qword [rdi], 0
.return:
    mov rsp, USER_INITIAL_RSP
    push qword USER_RFLAGS
    popfq
    int KOZO_PRIVILEGE_RETURN_VECTOR
user_final_consumer_interrupt_return:
    ud2
user_final_consumer_end:

section .user_timer_canary progbits alloc exec nowrite align=1
global timer_canary_entry, timer_canary_completed
extern __timer_canary_user_entry, __timer_canary_user_completed
timer_canary_entry:
%ifdef KOZO_OWNED_SERVICE
%include "kernel/arch/x86_64/service_user.inc"
service_entry_a:
    service_request 41,0x51ac
syscall_site_a:
%endif
%ifdef KOZO_OBSERVE_SYSCALL
syscall_probe_call_rip:
    syscall
syscall_probe_return_rip:
%ifdef KOZO_OWNED_SERVICE
return_rip_a:
%endif
%endif
%ifdef KOZO_TIMER_SPOOF
    int 0x20
    ud2
%endif
    mov [rsp - 128], rax
    mov [rsp - 120], rbx
    mov [rsp - 112], rcx
    mov [rsp - 104], rdx
    mov [rsp - 96], rbp
    mov [rsp - 88], rsi
    mov [rsp - 80], rdi
    mov [rsp - 72], r8
    mov [rsp - 64], r9
    mov [rsp - 56], r10
    mov [rsp - 48], r11
    mov [rsp - 40], r12
    mov [rsp - 32], r13
    mov [rsp - 24], r14
    mov [rsp - 16], r15
    mov [rsp - 136], rsp
    pushfq
    lea rsp, [rsp + 8]
%ifdef KOZO_OWNED_SERVICE
    service_consume
%endif
    int KOZO_PRIVILEGE_RETURN_VECTOR
timer_canary_completed:
    ud2

section .bss
alignb 16
governed_gdt:
    resb GDT_SIZE
governed_gdt_end:

alignb 16
governed_tss:
    resb TSS_SIZE
governed_tss_end:

alignb 16
governed_gdtr:
    resb 10
observed_governed_gdtr:
    resb 10

alignb 4096
governed_idt:
    resb IDT_SIZE
governed_idt_end:

alignb 16
governed_idtr:
    resb 10
observed_governed_idtr:
    resb 10

alignb 4096
privilege_return_stack:
    resb KOZO_PAGE_SIZE
privilege_return_stack_top:

alignb 4096
double_fault_stack:
    resb KOZO_PAGE_SIZE
double_fault_stack_top:

alignb 8
privilege_probe_state:
    resq 1
alignb 8
fixed_user_request_shadow:
    resb FIXED_USER_REQUEST_SIZE
fixed_user_request_shadow_end:
alignb 8
; Ring 0 writes this validated response, then retains it for revalidation.
fixed_user_response_shadow:
    resb FIXED_USER_RESPONSE_SIZE
fixed_user_response_shadow_end:
alignb 8
fixed_user_response_verify:
    resb FIXED_USER_RESPONSE_SIZE
fixed_user_response_verify_end:
alignb 8
; Ring 0 copies the fixed Ring 3 validation record here before accepting it.
fixed_user_consumption_shadow:
    resb FIXED_USER_CONSUMPTION_RECORD_SIZE
fixed_user_consumption_shadow_end:

alignb 8
chain_shadows_start:
expected_seeded_operand: resq 1
dependent_query_shadow: resq 8
config_response_shadow: resq 8
final_consumption_shadow: resq 8
chain_shadows_end:
alignb 8
; Ring 0 alone writes and reads this two-stage transaction selector.
fixed_user_transaction_phase:
    resd 1
    resd 1
fixed_user_transaction_phase_end:
alignb FIXED_USER_CONTEXT_ALIGNMENT
fixed_user_context:
    resb FIXED_USER_CONTEXT_SIZE
fixed_user_context_end:
alignb FIXED_USER_CONTEXT_RESULT_ALIGNMENT
fixed_user_context_result:
    resb FIXED_USER_CONTEXT_RESULT_SIZE
fixed_user_context_result_end:
alignb 8
fixed_user_request_success_state:
    resq 1
saved_odin_return_stack:
    resq 1
observed_task_register:
    resw 1

section .note.GNU-stack
section .text

initialize_privilege_transition:
    call clear_privilege_transition_storage
    call initialize_governed_tss
    call initialize_governed_gdt
    test eax, eax
    jnz .done
    call load_governed_tss
    test eax, eax
    jnz .done
    call initialize_governed_idt
    test eax, eax
    jnz .done
    call validate_privilege_transition_tables
    test eax, eax
    jnz .done
    call validate_user_probe_entry
.done:
    ret

clear_privilege_transition_storage:
    cld
    lea rdi, [rel governed_gdt]
    xor eax, eax
    mov ecx, GDT_SIZE / 8
    rep stosq
    lea rdi, [rel governed_tss]
    mov ecx, TSS_SIZE / 8
    rep stosq
    lea rdi, [rel governed_idt]
    mov ecx, IDT_SIZE / 8
    rep stosq
    lea rdi, [rel privilege_return_stack]
    mov ecx, PAGE_QWORDS
    rep stosq
    lea rdi, [rel double_fault_stack]
    mov ecx, PAGE_QWORDS
    rep stosq
    mov qword [rel privilege_probe_state], 0
    mov qword [rel saved_odin_return_stack], 0
    mov word [rel observed_task_register], 0
    call initialize_bounded_user_exception_record
    ret

; Populates only RSP0, IST1, and the disabled I/O bitmap offset.
initialize_governed_tss:
    lea rax, [rel privilege_return_stack_top]
    mov [rel governed_tss + 4], rax
    lea rax, [rel double_fault_stack_top]
    mov [rel governed_tss + 36], rax
    mov word [rel governed_tss + 102], TSS_SIZE
    ret

initialize_governed_gdt:
    mov rax, KERNEL_CODE_DESCRIPTOR
    mov [rel governed_gdt + 8], rax
    mov rax, KERNEL_DATA_DESCRIPTOR
    mov [rel governed_gdt + 16], rax
    mov rax, USER_DATA_DESCRIPTOR
    mov [rel governed_gdt + 24], rax
    mov rax, USER_CODE_DESCRIPTOR
    mov [rel governed_gdt + 32], rax
    call populate_tss_descriptor

    mov word [rel governed_gdtr], GDT_LIMIT
    lea rax, [rel governed_gdt]
    mov [rel governed_gdtr + 2], rax
    lgdt [rel governed_gdtr]
    push qword KERNEL_CODE_SELECTOR
    lea rax, [rel .kernel_code_reloaded]
    push rax
    retfq
.kernel_code_reloaded:
    mov ax, KERNEL_DATA_SELECTOR
    mov ss, ax
    mov ds, ax
    mov es, ax
    xor eax, eax
    mov fs, ax
    mov gs, ax
    xor eax, eax
    ret

; Encodes one 64-bit available TSS descriptor at selector 0x28.
populate_tss_descriptor:
    lea rdx, [rel governed_tss]
    mov rax, TSS_LIMIT
    mov rcx, rdx
    and rcx, 0x00ffffff
    shl rcx, 16
    or rax, rcx
    mov rcx, TSS_AVAILABLE_ACCESS
    shl rcx, 40
    or rax, rcx
    mov rcx, rdx
    shr rcx, 24
    and rcx, 0xff
    shl rcx, 56
    or rax, rcx
    mov [rel governed_gdt + 40], rax
    mov rax, rdx
    shr rax, 32
    mov [rel governed_gdt + 48], eax
    mov dword [rel governed_gdt + 52], 0
    ret

load_governed_tss:
    mov ax, TSS_SELECTOR
    ltr ax
    str ax
    mov [rel observed_task_register], ax
    cmp ax, TSS_SELECTOR
    jne .invalid
    xor eax, eax
    ret
.invalid:
    mov eax, PRIVILEGE_TSS_INVALID
    ret

; Populates vector 0x81 and fixed non-recovering fault sinks.
initialize_governed_idt:
    mov edi, 0x20
    lea rsi, [rel bounded_timer_interrupt]
    mov edx, INTERRUPT_GATE_DPL0
    xor ecx, ecx
    call set_idt_gate
    mov edi, KOZO_PRIVILEGE_RETURN_VECTOR
    lea rsi, [rel privilege_return_handler]
    mov edx, INTERRUPT_GATE_DPL3
    xor ecx, ecx
    call set_idt_gate

    mov edi, 6
    lea rsi, [rel bounded_user_exception_handler]
    mov edx, INTERRUPT_GATE_DPL0
    xor ecx, ecx
    call set_idt_gate
    mov edi, 8
    lea rsi, [rel privilege_double_fault_sink]
    mov edx, INTERRUPT_GATE_DPL0
    mov ecx, DOUBLE_FAULT_IST_INDEX
    call set_idt_gate
    mov edi, 10
    lea rsi, [rel privilege_fault_sink]
    mov edx, INTERRUPT_GATE_DPL0
    xor ecx, ecx
    call set_idt_gate
    mov edi, 11
    lea rsi, [rel privilege_fault_sink]
    mov edx, INTERRUPT_GATE_DPL0
    xor ecx, ecx
    call set_idt_gate
    mov edi, 12
    lea rsi, [rel privilege_fault_sink]
    mov edx, INTERRUPT_GATE_DPL0
    xor ecx, ecx
    call set_idt_gate
    mov edi, 13
    lea rsi, [rel terminal_gp_entry]
    mov edx, INTERRUPT_GATE_DPL0
    xor ecx, ecx
    call set_idt_gate
    mov edi, 14
    lea rsi, [rel terminal_pf_entry]
    mov edx, INTERRUPT_GATE_DPL0
    xor ecx, ecx
    call set_idt_gate

    mov word [rel governed_idtr], IDT_LIMIT
    lea rax, [rel governed_idt]
    mov [rel governed_idtr + 2], rax
    lidt [rel governed_idtr]
    xor eax, eax
    ret

; Input: edi=vector, rsi=handler, edx=type/DPL, ecx=IST.
set_idt_gate:
    lea r8, [rel governed_idt]
    shl rdi, 4
    add r8, rdi
    mov word [r8], si
    mov word [r8 + 2], KERNEL_CODE_SELECTOR
    mov byte [r8 + 4], cl
    mov byte [r8 + 5], dl
    mov rax, rsi
    shr rax, 16
    mov word [r8 + 6], ax
    shr rax, 16
    mov dword [r8 + 8], eax
    mov dword [r8 + 12], 0
    ret

validate_privilege_transition_tables:
    sgdt [rel observed_governed_gdtr]
    cmp word [rel observed_governed_gdtr], GDT_LIMIT
    jne .gdt_invalid
    lea rax, [rel governed_gdt]
    cmp [rel observed_governed_gdtr + 2], rax
    jne .gdt_invalid
    mov ax, cs
    cmp ax, KERNEL_CODE_SELECTOR
    jne .gdt_invalid
    mov ax, ss
    cmp ax, KERNEL_DATA_SELECTOR
    jne .gdt_invalid
    mov ax, ds
    cmp ax, KERNEL_DATA_SELECTOR
    jne .gdt_invalid
    mov ax, es
    cmp ax, KERNEL_DATA_SELECTOR
    jne .gdt_invalid
    mov rax, KERNEL_CODE_DESCRIPTOR
    cmp [rel governed_gdt + 8], rax
    jne .gdt_invalid
    mov rax, KERNEL_DATA_DESCRIPTOR
    cmp [rel governed_gdt + 16], rax
    jne .gdt_invalid
    mov rax, USER_DATA_DESCRIPTOR
    cmp [rel governed_gdt + 24], rax
    jne .gdt_invalid
    mov rax, USER_CODE_DESCRIPTOR
    cmp [rel governed_gdt + 32], rax
    jne .gdt_invalid

    str ax
    cmp ax, TSS_SELECTOR
    jne .tss_invalid
    lea rax, [rel privilege_return_stack_top]
    cmp [rel governed_tss + 4], rax
    jne .tss_invalid
    lea rax, [rel double_fault_stack_top]
    cmp [rel governed_tss + 36], rax
    jne .tss_invalid
    cmp word [rel governed_tss + 102], TSS_SIZE
    jne .tss_invalid
    mov al, [rel governed_gdt + 45]
    cmp al, TSS_BUSY_ACCESS
    jne .tss_invalid

    sidt [rel observed_governed_idtr]
    cmp word [rel observed_governed_idtr], IDT_LIMIT
    jne .idt_invalid
    lea rax, [rel governed_idt]
    cmp [rel observed_governed_idtr + 2], rax
    jne .idt_invalid
    call validate_privilege_return_gate
    test eax, eax
    jnz .idt_invalid
    xor eax, eax
    ret
.gdt_invalid:
    mov eax, PRIVILEGE_GDT_INVALID
    ret
.tss_invalid:
    mov eax, PRIVILEGE_TSS_INVALID
    ret
.idt_invalid:
    mov eax, PRIVILEGE_IDT_INVALID
    ret

validate_privilege_return_gate:
    lea r8, [rel governed_idt + KOZO_PRIVILEGE_RETURN_VECTOR * 16]
    cmp word [r8 + 2], KERNEL_CODE_SELECTOR
    jne .invalid
    cmp byte [r8 + 4], 0
    jne .invalid
    cmp byte [r8 + 5], INTERRUPT_GATE_DPL3
    jne .invalid
    movzx rax, word [r8]
    movzx rdx, word [r8 + 6]
    shl rdx, 16
    or rax, rdx
    mov edx, [r8 + 8]
    shl rdx, 32
    or rax, rdx
    lea rdx, [rel privilege_return_handler]
    cmp rax, rdx
    jne .invalid
    xor eax, eax
    ret
.invalid:
    mov eax, 1
    ret

; Reuses the governed page walker for every entry and stack boundary.
validate_user_probe_entry:
    mov rdi, USER_PROBE_CODE_VA
    mov rsi, PTE_PRESENT | PTE_USER
    call require_mapping_flags
    test eax, eax
    jnz .entry_invalid
    mov rdi, USER_PROBE_DATA_VA
    mov rsi, PTE_PRESENT | PTE_WRITABLE | PTE_USER
    mov rax, PTE_NX
    or rsi, rax
    call require_mapping_flags
    test eax, eax
    jnz .entry_invalid
    mov rdi, USER_PROBE_STACK_VA
    mov rsi, PTE_PRESENT | PTE_WRITABLE | PTE_USER
    mov rax, PTE_NX
    or rsi, rax
    call require_mapping_flags
    test eax, eax
    jnz .stack_invalid

    lea rdi, [rel privilege_return_stack]
    call require_supervisor_rw_nx
    test eax, eax
    jnz .stack_invalid
    lea rdi, [rel double_fault_stack]
    call require_supervisor_rw_nx
    test eax, eax
    jnz .stack_invalid
    lea rdi, [rel governed_gdt]
    call require_supervisor_rw_nx
    test eax, eax
    jnz .entry_invalid
    lea rdi, [rel governed_tss]
    call require_supervisor_rw_nx
    test eax, eax
    jnz .entry_invalid
    lea rdi, [rel governed_idt]
    call require_supervisor_rw_nx
    test eax, eax
    jnz .entry_invalid
    lea rdi, [rel fixed_user_context]
    call require_supervisor_rw_nx
    test eax, eax
    jnz .entry_invalid
    lea rdi, [rel fixed_user_context_result]
    call require_supervisor_rw_nx
    test eax, eax
    jnz .entry_invalid
    lea rdi, [rel bounded_user_exception_record]
    call require_supervisor_rw_nx
    test eax, eax
    jnz .entry_invalid

    lea rdi, [rel user_probe_code_start]
    call walk_page_mapping
    or rax, rdx
    jnz .entry_invalid
    mov rdi, USER_PROBE_DATA_VA
    cmp qword [rdi], 0
    jne .entry_invalid
    mov rax, USER_INITIAL_RSP
    test rax, 0xf
    jnz .stack_invalid
    mov rdx, USER_PROBE_STACK_VA
    cmp rax, rdx
    jbe .stack_invalid
    mov rdx, USER_PROBE_STACK_TOP_VA
    cmp rax, rdx
    jae .stack_invalid
    xor eax, eax
    ret
.entry_invalid:
    mov eax, PRIVILEGE_USER_ENTRY_INVALID
    ret
.stack_invalid:
    mov eax, PRIVILEGE_USER_STACK_INVALID
    ret

require_supervisor_rw_nx:
    mov rsi, PTE_PRESENT | PTE_WRITABLE
    mov rax, PTE_NX
    or rsi, rax
    jmp require_mapping_flags

; Input: rdi=virtual address, rsi=exact effective flags.
require_mapping_flags:
    push rsi
    call walk_page_mapping
    pop rcx
    test rax, rax
    jz .invalid
    cmp rdx, rcx
    jne .invalid
    xor eax, eax
    ret
.invalid:
    mov eax, 1
    ret

; Preserve SysV stack alignment and return the architecture status in eax.
execute_fixed_user_runtime_status_transaction:
    push rbx
    push rbp
    push r12
    push r13
    push r14
    push r15
    sub rsp, 8
    call initialize_fixed_user_execution_context
    test eax, eax
    jnz .pre_ready_failure
    call validate_fixed_user_execution_context_ready
    test eax, eax
    jnz .live_context_failure
    call activate_fixed_user_execution_context
    test eax, eax
    jnz .live_context_failure
    call enter_bounded_ring3_probe
.exception_wrapper_return:
%ifdef BOUNDED_PF_ENABLED
    cmp eax, USER_PAGE_FAULT_STATUS
    je .done
%endif
    cmp eax, USER_EXCEPTION_STATUS
    jne .ordinary_return
    call finish_authorized_user_exception
    jmp .done
.ordinary_return:
    test eax, eax
    jz .done
    call finish_fixed_user_context_transaction_failure
.done:
    add rsp, 8
    pop r15
    pop r14
    pop r13
    pop r12
    pop rbp
    pop rbx
    ret
.pre_ready_failure:
    call finish_fixed_user_context_pre_ready_failure
    jmp .done
.live_context_failure:
    call finish_fixed_user_context_live_failure
    jmp .done

finish_fixed_user_context_pre_ready_failure:
    push rax
    mov edi, eax
    call commit_fixed_user_context_failure_result
    test eax, eax
    jnz .use_commit_failure
    pop rax
    jmp fixed_user_context_status_from_failure
.use_commit_failure:
    add rsp, 8
    jmp fixed_user_context_status_from_failure

finish_fixed_user_context_live_failure:
    push rax
    mov edi, eax
    call fail_and_clear_fixed_user_execution_context
    test eax, eax
    jnz .use_cleanup_failure
    pop rax
    jmp fixed_user_context_status_from_failure
.use_cleanup_failure:
    add rsp, 8
    jmp fixed_user_context_status_from_failure

finish_fixed_user_context_transaction_failure:
    push rax
    cmp eax, FIXED_USER_CONTEXT_STATUS_BASE
    jbe .use_invalid_return_failure
    sub eax, FIXED_USER_CONTEXT_STATUS_BASE
    mov edi, eax
    jmp .clear_transaction_failure
.use_invalid_return_failure:
    mov edi, FIXED_USER_CONTEXT_FAILURE_INVALID_RETURN_STATE
.clear_transaction_failure:
    call fail_and_clear_fixed_user_execution_context
    test eax, eax
    jnz .use_cleanup_failure
    pop rax
    ret
.use_cleanup_failure:
    add rsp, 8
    jmp fixed_user_context_status_from_failure

; Save the Odin stack so the fixed Ring3 transaction has one return target.
enter_bounded_ring3_probe:
    cmp qword [rel saved_odin_return_stack], 0
    jne .stale_return_stack
    mov [rel saved_odin_return_stack], rsp
    mov qword [rel privilege_probe_state], 0
    mov qword [rel fixed_user_request_success_state], 0
    call validate_privilege_transition_tables
    test eax, eax
    jnz .done
    call validate_user_probe_entry
    test eax, eax
    jnz .done
    call runtime_status_snapshot_fields_are_valid
    test eax, eax
    jnz .done
    call validate_fixed_user_buffer_ranges
    test eax, eax
    jnz .done
    call clear_fixed_user_request_buffers
    test eax, eax
    jnz .done
    cmp qword [rel fixed_user_transaction_phase], FIXED_USER_PHASE_REQUEST_PENDING
    jne .phase_invalid
    call seed_fixed_user_operand
    test eax, eax
    jnz .done
%ifdef KOZO_FAULT_SESSION
    call select_user_exception_fixture
    test eax, eax
    jnz .done
%endif
    call runtime_serial_write_ring3_enter_marker
%ifdef KOZO_OBSERVE_SYSCALL
    jmp syscall_observe_start
%endif
%ifdef KOZO_TIMER_FIXTURE
    jmp timer_fixture_start
%endif
    mov ax, USER_DATA_SELECTOR
    mov ds, ax
    mov es, ax
    push qword USER_DATA_SELECTOR
    mov rax, USER_INITIAL_RSP
    push rax
    push qword USER_RFLAGS
    push qword USER_CODE_SELECTOR
    mov rax, USER_PROBE_CODE_VA
    push rax
    jmp enter_user_with_clear_registers
.phase_invalid:
    mov eax, USER_RESPONSE_PHASE_INVALID
    jmp .done
.stale_return_stack:
    mov eax, PRIVILEGE_RING0_CONTINUATION_FAILED
.done:
    ret

privilege_return_handler:
%ifdef KOZO_OBSERVE_SYSCALL
    jmp syscall_observe_done
%endif
%ifdef KOZO_TIMER_SWITCH_OBSERVE
    jmp switch_completion_entry
%endif
%ifdef KOZO_TIMER_FIXTURE
    jmp timer_fixture_completion
%else
    cmp qword [rel timer_window+16], 3
    je post_session_timer_completion
    cmp qword [rel timer_window], 0
    jne timer_violation
%endif
    cld
    mov ax, KERNEL_DATA_SELECTOR
    mov ss, ax
    mov ds, ax
    mov es, ax
    mov fs, ax
    mov gs, ax
    mov r15, rsp
    call record_fixed_user_context_transition
    test eax, eax
    jz .dispatch_phase
    call fixed_user_context_status_from_failure
    jmp privilege_return_failure
.dispatch_phase:
    cmp dword [rel fixed_user_transaction_phase], FIXED_USER_PHASE_REQUEST_PENDING
    je handle_fixed_user_request
    cmp dword [rel fixed_user_transaction_phase], FIXED_USER_PHASE_DEPENDENT_QUERY_PENDING
    je handle_fixed_user_response_consumption
    cmp dword [rel fixed_user_transaction_phase], FIXED_USER_PHASE_FINAL_RESPONSE_READY
    je handle_fixed_user_final_consumption
    mov eax, USER_RESPONSE_PHASE_INVALID
    jmp privilege_return_failure

handle_fixed_user_request:
    call validate_ring3_request_frame
    test eax, eax
    jnz privilege_return_failure
    call validate_fixed_user_buffer_ranges
    test eax, eax
    jnz privilege_return_failure
    call validate_initial_chain_slots
    test eax, eax
    jnz privilege_return_failure
    call copy_fixed_user_request_in
    test eax, eax
    jnz privilege_return_failure
    call validate_fixed_user_request
    test eax, eax
    jnz privilege_return_failure
    call runtime_serial_write_user_request_copy_in_marker
    call runtime_serial_write_user_runtime_status_service_enter_marker

    call build_fixed_user_runtime_status_response
    test eax, eax
    jnz privilege_return_failure
    call validate_fixed_user_response
    test eax, eax
    jnz privilege_return_failure
    call copy_fixed_user_response_out
    test eax, eax
    jnz privilege_return_failure
    call validate_fixed_user_response_readback
    test eax, eax
    jnz privilege_return_failure
    call runtime_serial_write_user_runtime_status_service_ok_marker
    call runtime_serial_write_user_response_copy_out_marker

    call prepare_user_response_resume
    test eax, eax
    jnz privilege_return_failure
    call runtime_serial_write_ring3_response_resume_marker
    jmp resume_fixed_user_response_consumer

handle_fixed_user_response_consumption:
    call validate_ring3_response_frame
    test eax, eax
    jnz privilege_return_failure
    call validate_fixed_user_buffer_ranges
    test eax, eax
    jnz privilege_return_failure
    call validate_user_visible_response
    test eax, eax
    jnz privilege_return_failure
    call copy_fixed_user_consumption_record
    test eax, eax
    jnz privilege_return_failure
    call validate_fixed_user_consumption_record
    test eax, eax
    jnz privilege_return_failure
    call service_dependent_query
    test eax, eax
    jnz privilege_return_failure
    mov dword [rel fixed_user_transaction_phase], FIXED_USER_PHASE_FINAL_RESPONSE_READY
    mov dword [rel fixed_user_context + FIXED_USER_CONTEXT_TRANSACTION_PHASE_OFFSET], FIXED_USER_PHASE_FINAL_RESPONSE_READY
    call validate_fixed_user_context_phase_and_count
    test eax, eax
    jnz privilege_context_phase_failure
    mov rax, USER_PROBE_CODE_VA + (user_final_consumer_start - user_probe_code_start)
    jmp resume_user_at_fixed_target

handle_fixed_user_final_consumption:
    mov rax, USER_PROBE_CODE_VA + (user_final_consumer_interrupt_return - user_probe_code_start)
    mov rdx, USER_INITIAL_RSP
    call validate_fixed_ring3_frame
    test eax, eax
    jnz privilege_return_failure
    call validate_fixed_user_buffer_ranges
    test eax, eax
    jnz privilege_return_failure
    call validate_final_chain
    test eax, eax
    jnz privilege_return_failure
    call runtime_serial_write_user_response_consumed_marker
    call clear_fixed_user_response_transaction
    test eax, eax
    jnz privilege_return_failure
    mov dword [rel fixed_user_transaction_phase], FIXED_USER_PHASE_CONSUMED
    cmp dword [rel fixed_user_transaction_phase], FIXED_USER_PHASE_CONSUMED
    jne privilege_response_phase_failure
    cmp dword [rel fixed_user_transaction_phase + 4], 0
    jne privilege_response_phase_failure
    call set_fixed_user_context_consumed_phase
    test eax, eax
    jnz privilege_context_phase_failure
%ifdef KOZO_CHAIN_FOURTH
    mov rax, USER_PROBE_CODE_VA + (user_rust_request_interrupt - user_probe_code_start)
    jmp resume_user_at_fixed_target
%endif
    call runtime_serial_write_fixed_user_response_marker
    mov rax, FIXED_USER_REQUEST_SUCCESS_STATE
    mov [rel fixed_user_request_success_state], rax
    call runtime_serial_write_fixed_user_request_marker
    mov rax, PRIVILEGE_PROBE_SUCCESS_STATE
    mov [rel privilege_probe_state], rax
    call runtime_serial_write_ring3_probe_marker
    mov rsp, [rel saved_odin_return_stack]
    jmp privilege_ring0_continuation

privilege_context_phase_failure:
    call fixed_user_context_status_from_failure
    jmp privilege_return_failure

privilege_response_phase_failure:
    mov eax, USER_RESPONSE_PHASE_INVALID
    jmp privilege_return_failure

validate_ring3_request_frame:
    mov rax, USER_PROBE_CODE_VA + (user_privilege_probe_after_interrupt - user_probe_code_start)
    mov rdx, USER_INITIAL_RSP
    jmp validate_fixed_ring3_frame

validate_ring3_response_frame:
    mov rax, USER_PROBE_CODE_VA + (user_response_consumer_interrupt_return - user_probe_code_start)
    mov rdx, USER_INITIAL_RSP

; Input: rax=expected RIP, rdx=expected RSP. Validates the TSS.RSP0 frame.
validate_fixed_ring3_frame:
    mov r10, rax
    mov r11, rdx
    mov ax, cs
    test ax, 3
    jnz .invalid
    lea rax, [rel privilege_return_stack]
    cmp r15, rax
    jb .invalid
    lea rax, [rel privilege_return_stack_top]
    sub rax, 40
    cmp r15, rax
    jne .invalid
    cmp qword [r15 + 8], USER_CODE_SELECTOR
    jne .invalid
    mov rax, [r15 + 8]
    and eax, 3
    cmp eax, 3
    jne .invalid
    cmp qword [r15 + 32], USER_DATA_SELECTOR
    jne .invalid
    mov rax, [r15 + 32]
    and eax, 3
    cmp eax, 3
    jne .invalid
    cmp [r15], r10
    jne .invalid
    cmp [r15 + 24], r11
    jne .invalid
    cmp qword [r15 + 16], USER_RFLAGS
    jne .invalid
    xor eax, eax
    ret
.invalid:
    cmp dword [rel fixed_user_transaction_phase], FIXED_USER_PHASE_REQUEST_PENDING
    jne .response_invalid
    mov eax, PRIVILEGE_RETURN_FRAME_INVALID
    ret
.response_invalid:
    mov eax, USER_RESPONSE_RESUME_FRAME_INVALID
    ret

validate_fixed_user_buffer_ranges:
    mov rdi, USER_PROBE_DATA_VA
    mov esi, KOZO_PAGE_SIZE
    call validate_fixed_user_span
    test eax, eax
    jnz .invalid
    mov rdi, FIXED_USER_REQUEST_VA
    mov rsi, FIXED_USER_REQUEST_SIZE
    call validate_fixed_user_span
    test eax, eax
    jnz .invalid
    mov rdi, FIXED_USER_RESPONSE_VA
    mov rsi, FIXED_USER_RESPONSE_SIZE
    call validate_fixed_user_span
    test eax, eax
    jnz .invalid
    mov rdi, FIXED_USER_CONSUMPTION_RECORD_VA
    mov rsi, FIXED_USER_CONSUMPTION_RECORD_SIZE
    call validate_fixed_user_span
    test eax, eax
    jnz .invalid
    mov rax, FIXED_USER_REQUEST_VA
    add rax, FIXED_USER_REQUEST_SIZE
    jc .invalid
    mov rcx, FIXED_USER_RESPONSE_VA
    cmp rax, rcx
    ja .invalid
    mov rax, FIXED_USER_RESPONSE_VA
    add rax, FIXED_USER_RESPONSE_SIZE
    jc .invalid
    mov rcx, FIXED_USER_CONSUMPTION_RECORD_VA
    cmp rax, rcx
    ja .invalid
    xor eax, eax
    ret
.invalid:
    cmp dword [rel fixed_user_transaction_phase], FIXED_USER_PHASE_REQUEST_PENDING
    jne .response_invalid
    mov eax, FIXED_USER_REQUEST_RANGE_INVALID
    ret
.response_invalid:
    mov eax, USER_RESPONSE_SPAN_INVALID
    ret

; Validates one complete fixed span, including effective permissions and backing.
validate_fixed_user_span:
    push rbx
    push r12
    push r13
    mov rbx, rdi
    mov r12, rsi
    test r12, r12
    jz .invalid
    mov rax, rbx
    shl rax, 16
    sar rax, 16
    cmp rax, rbx
    jne .invalid
    mov rax, rbx
    add rax, r12
    jc .invalid
    mov r13, rax
    dec rax
    mov rcx, rax
    shl rax, 16
    sar rax, 16
    cmp rax, rcx
    jne .invalid
    mov rcx, USER_PROBE_DATA_VA
    cmp rbx, rcx
    jb .invalid
    mov rax, USER_PROBE_DATA_VA + KOZO_PAGE_SIZE
    cmp r13, rax
    ja .invalid

    mov rdi, rbx
    call walk_page_mapping
    mov rcx, PTE_NX
    or rcx, USER_DATA_EFFECTIVE_FLAGS
    cmp rdx, rcx
    jne .invalid
    mov r13, rax
    lea rdi, [rel user_probe_data_start]
    call physical_for_kernel_virtual
    cmp r13, rax
    jne .invalid

    lea rdi, [rbx + r12 - 1]
    call walk_page_mapping
    mov rcx, PTE_NX
    or rcx, USER_DATA_EFFECTIVE_FLAGS
    cmp rdx, rcx
    jne .invalid
    cmp rax, r13
    jne .invalid
    xor eax, eax
    jmp .done
.invalid:
    mov eax, 1
.done:
    pop r13
    pop r12
    pop rbx
    ret

; Copies exactly five qwords from the fixed user request to supervisor storage.
copy_fixed_user_request_in:
    mov rsi, FIXED_USER_REQUEST_VA
    lea rdi, [rel fixed_user_request_shadow]
    mov rax, [rsi]
    mov [rdi], rax
    mov rax, [rsi + 8]
    mov [rdi + 8], rax
    mov rax, [rsi + 16]
    mov [rdi + 16], rax
    mov rax, [rsi + 24]
    mov [rdi + 24], rax
    mov rax, [rsi + 32]
    mov [rdi + 32], rax
    mov ecx, FIXED_USER_REQUEST_QWORDS
.verify:
    mov rax, [rsi]
    cmp [rdi], rax
    jne .failed
    add rsi, 8
    add rdi, 8
    loop .verify
    xor eax, eax
    ret
.failed:
    mov eax, FIXED_USER_REQUEST_COPY_IN_FAILED
    ret

; Validates every request field only after the complete shadow copy exists.
validate_fixed_user_request:
    cmp dword [rel fixed_user_request_shadow], FIXED_USER_REQUEST_VERSION
    jne .invalid
    cmp dword [rel fixed_user_request_shadow + 4], FIXED_USER_REQUEST_ID
    jne .invalid
    cmp dword [rel fixed_user_request_shadow + 8], FIXED_USER_REQUEST_SIZE
    jne .invalid
    cmp dword [rel fixed_user_request_shadow + 12], FIXED_USER_RESPONSE_SIZE
    jne .invalid
    cmp qword [rel fixed_user_request_shadow + 16], FIXED_USER_REQUEST_SEQUENCE
    jne .invalid
    cmp qword [rel fixed_user_request_shadow + 24], FIXED_USER_ARGUMENT_MAX
    ja .invalid
    mov rax, [rel expected_seeded_operand]
    cmp [rel fixed_user_request_shadow + 24], rax
    jne .invalid
    cmp dword [rel fixed_user_request_shadow + 32], FIXED_USER_REQUEST_FLAGS
    jne .invalid
    cmp dword [rel fixed_user_request_shadow + 36], 0
    jne .invalid
    xor eax, eax
    ret
.invalid:
    mov eax, FIXED_USER_REQUEST_INVALID
    ret

runtime_status_snapshot_fields_are_valid:
    cmp dword [rel runtime_status_snapshot], RUNTIME_STATUS_STAGE
    jne .invalid
    cmp dword [rel runtime_status_snapshot + 4], 0
    jne .invalid
    cmp qword [rel runtime_status_snapshot + 8], RUNTIME_STATUS_PROVEN_STAGE_MASK
    jne .invalid
    cmp qword [rel runtime_status_snapshot + 16], RUNTIME_STATUS_BOOT_MEMORY_SIZE
    jne .invalid
    cmp qword [rel runtime_status_snapshot + 24], RUNTIME_STATUS_LOOP_LIMIT
    jne .invalid
    cmp qword [rel runtime_status_snapshot + 32], RUNTIME_STATUS_LOOP_FINAL_COUNT
    jne .invalid
    cmp qword [rel runtime_status_snapshot + 40], RUNTIME_STATUS_LOOP_FINAL_ACCUMULATOR
    jne .invalid
    cmp qword [rel runtime_status_snapshot + 48], RUNTIME_STATUS_FEATURE_MASK
    jne .invalid
    cmp qword [rel runtime_status_snapshot + 56], 0
    jne .invalid
    xor eax, eax
    ret
.invalid:
    mov eax, FIXED_USER_REQUEST_SERVICE_FAILED
    ret

build_fixed_user_runtime_status_response:
    call runtime_status_snapshot_fields_are_valid
    test eax, eax
    jnz .failed
    cld
    lea rdi, [rel fixed_user_response_shadow]
    xor eax, eax
    mov ecx, FIXED_USER_RESPONSE_QWORDS
    rep stosq
    mov dword [rel fixed_user_response_shadow], FIXED_USER_REQUEST_VERSION
    mov dword [rel fixed_user_response_shadow + 4], FIXED_USER_REQUEST_ID
    mov dword [rel fixed_user_response_shadow + 8], PRIVILEGE_TRANSITION_SUCCESS
    mov dword [rel fixed_user_response_shadow + 12], FIXED_USER_RESPONSE_SIZE
    mov rax, [rel fixed_user_request_shadow + 16]
    mov [rel fixed_user_response_shadow + 16], rax
    mov rax, [rel runtime_status_snapshot]
    mov [rel fixed_user_response_shadow + 24], rax
    mov rax, [rel runtime_status_snapshot + 8]
    mov [rel fixed_user_response_shadow + 32], rax
    mov rax, [rel runtime_status_snapshot + 16]
    mov [rel fixed_user_response_shadow + 40], rax
    mov rax, [rel runtime_status_snapshot + 24]
    mov [rel fixed_user_response_shadow + 48], rax
    mov rax, [rel runtime_status_snapshot + 32]
    mov [rel fixed_user_response_shadow + 56], rax
    mov rax, [rel runtime_status_snapshot + 40]
    mov [rel fixed_user_response_shadow + 64], rax
    mov rax, [rel runtime_status_snapshot + 48]
    mov [rel fixed_user_response_shadow + 72], rax
    mov rax, [rel runtime_status_snapshot + 56]
    mov [rel fixed_user_response_shadow + 80], rax
    mov rdi, [rel fixed_user_request_shadow + 24]
    lea rsi, [rel fixed_user_response_shadow + 88]
    call evaluate_bounded_user_argument
    test eax, eax
    jnz .failed
    xor eax, eax
    ret
.failed:
    mov eax, FIXED_USER_REQUEST_SERVICE_FAILED
    ret

validate_fixed_user_response:
    lea rdi, [rel fixed_user_response_shadow]
    call fixed_user_response_fields_are_valid
    test eax, eax
    jnz .invalid
    call validate_fixed_user_argument_result
    test eax, eax
    jnz .invalid
    xor eax, eax
    ret
.invalid:
    mov eax, FIXED_USER_RESPONSE_INVALID
    ret

validate_fixed_user_argument_result:
    mov rax, [rel fixed_user_response_shadow + 88]
    sub rax, FIXED_USER_ARGUMENT_INCREMENT
    cmp rax, [rel fixed_user_request_shadow + 24]
    jne .invalid
    xor eax, eax
    ret
.invalid:
    mov eax, FIXED_USER_RESPONSE_INVALID
    ret

fixed_user_response_fields_are_valid:
    cmp dword [rdi], FIXED_USER_REQUEST_VERSION
    jne .invalid
    cmp dword [rdi + 4], FIXED_USER_REQUEST_ID
    jne .invalid
    cmp dword [rdi + 8], PRIVILEGE_TRANSITION_SUCCESS
    jne .invalid
    cmp dword [rdi + 12], FIXED_USER_RESPONSE_SIZE
    jne .invalid
    cmp qword [rdi + 16], FIXED_USER_REQUEST_SEQUENCE
    jne .invalid
    cmp dword [rdi + 24], RUNTIME_STATUS_STAGE
    jne .invalid
    cmp dword [rdi + 28], 0
    jne .invalid
    cmp qword [rdi + 32], RUNTIME_STATUS_PROVEN_STAGE_MASK
    jne .invalid
    cmp qword [rdi + 40], RUNTIME_STATUS_BOOT_MEMORY_SIZE
    jne .invalid
    cmp qword [rdi + 48], RUNTIME_STATUS_LOOP_LIMIT
    jne .invalid
    cmp qword [rdi + 56], RUNTIME_STATUS_LOOP_FINAL_COUNT
    jne .invalid
    cmp qword [rdi + 64], RUNTIME_STATUS_LOOP_FINAL_ACCUMULATOR
    jne .invalid
    cmp qword [rdi + 72], RUNTIME_STATUS_FEATURE_MASK
    jne .invalid
    cmp qword [rdi + 80], 0
    jne .invalid
    cmp qword [rdi + 88], FIXED_USER_ARGUMENT_INCREMENT
    jb .invalid
    cmp qword [rdi + 88], (FIXED_USER_ARGUMENT_MAX + FIXED_USER_ARGUMENT_INCREMENT)
    ja .invalid
    xor eax, eax
    ret
.invalid:
    mov eax, 1
    ret

; Copies exactly twelve qwords to the fixed response span and verifies each store.
copy_fixed_user_response_out:
    lea rsi, [rel fixed_user_response_shadow]
    mov rdi, FIXED_USER_RESPONSE_VA
    mov rax, [rsi]
    mov [rdi], rax
    mov rax, [rsi + 8]
    mov [rdi + 8], rax
    mov rax, [rsi + 16]
    mov [rdi + 16], rax
    mov rax, [rsi + 24]
    mov [rdi + 24], rax
    mov rax, [rsi + 32]
    mov [rdi + 32], rax
    mov rax, [rsi + 40]
    mov [rdi + 40], rax
    mov rax, [rsi + 48]
    mov [rdi + 48], rax
    mov rax, [rsi + 56]
    mov [rdi + 56], rax
    mov rax, [rsi + 64]
    mov [rdi + 64], rax
    mov rax, [rsi + 72]
    mov [rdi + 72], rax
    mov rax, [rsi + 80]
    mov [rdi + 80], rax
    mov rax, [rsi + 88]
    mov [rdi + 88], rax
    mov ecx, FIXED_USER_RESPONSE_QWORDS
.verify:
    mov rax, [rsi]
    cmp [rdi], rax
    jne .failed
    add rsi, 8
    add rdi, 8
    loop .verify
    xor eax, eax
    ret
.failed:
    mov eax, FIXED_USER_RESPONSE_COPY_OUT_FAILED
    ret

; Copies the user-visible response back before validating fields and identity.
validate_fixed_user_response_readback:
    mov rsi, FIXED_USER_RESPONSE_VA
    lea rdi, [rel fixed_user_response_verify]
    mov rax, [rsi]
    mov [rdi], rax
    mov rax, [rsi + 8]
    mov [rdi + 8], rax
    mov rax, [rsi + 16]
    mov [rdi + 16], rax
    mov rax, [rsi + 24]
    mov [rdi + 24], rax
    mov rax, [rsi + 32]
    mov [rdi + 32], rax
    mov rax, [rsi + 40]
    mov [rdi + 40], rax
    mov rax, [rsi + 48]
    mov [rdi + 48], rax
    mov rax, [rsi + 56]
    mov [rdi + 56], rax
    mov rax, [rsi + 64]
    mov [rdi + 64], rax
    mov rax, [rsi + 72]
    mov [rdi + 72], rax
    mov rax, [rsi + 80]
    mov [rdi + 80], rax
    mov rax, [rsi + 88]
    mov [rdi + 88], rax
    lea rsi, [rel fixed_user_response_shadow]
    mov ecx, FIXED_USER_RESPONSE_QWORDS
.compare:
    mov rax, [rsi]
    cmp [rdi], rax
    jne .failed
    add rsi, 8
    add rdi, 8
    loop .compare
    lea rdi, [rel fixed_user_response_verify]
    call fixed_user_response_fields_are_valid
    test eax, eax
    jnz .failed
    xor eax, eax
    ret
.failed:
    mov eax, FIXED_USER_RESPONSE_READBACK_FAILED
    ret

prepare_user_response_resume:
    call fixed_user_response_matches_shadow
    test eax, eax
    jnz .done
    mov dword [rel fixed_user_transaction_phase], FIXED_USER_PHASE_DEPENDENT_QUERY_PENDING
    call set_fixed_user_context_response_phase
.done:
    ret

fixed_user_response_matches_shadow:
    mov rsi, FIXED_USER_RESPONSE_VA
    lea rdi, [rel fixed_user_response_shadow]
    mov ecx, FIXED_USER_RESPONSE_QWORDS
.compare:
    mov rax, [rsi]
    cmp [rdi], rax
    jne .failed
    add rsi, 8
    add rdi, 8
    loop .compare
    mov rdi, FIXED_USER_RESPONSE_VA
    call fixed_user_response_fields_are_valid
    ret
.failed:
    mov eax, 1
    ret

; Constructs a fresh fixed frame rather than reusing values saved from Ring3.
resume_fixed_user_response_consumer:
    mov rax, USER_PROBE_CODE_VA + (user_response_consumer_start - user_probe_code_start)
resume_user_at_fixed_target:
    mov dx, USER_DATA_SELECTOR
    mov ds, dx
    mov es, dx
    lea rsp, [rel privilege_return_stack_top]
    push qword USER_DATA_SELECTOR
    mov rdx, USER_INITIAL_RSP
    push rdx
    push qword USER_RFLAGS
    push qword USER_CODE_SELECTOR
    push rax
enter_user_with_clear_registers:
    xor eax, eax
    xor ebx, ebx
    xor ecx, ecx
    xor edx, edx
    xor esi, esi
    xor edi, edi
    xor ebp, ebp
    xor r8d, r8d
    xor r9d, r9d
    xor r10d, r10d
    xor r11d, r11d
    xor r12d, r12d
    xor r13d, r13d
    xor r14d, r14d
    xor r15d, r15d
    iretq
    ud2

validate_user_visible_response:
    call validate_fixed_user_response_readback
    test eax, eax
    jnz .failed
    xor eax, eax
    ret
.failed:
    mov eax, USER_RESPONSE_CONTENT_INVALID
    ret

; Copies exactly six qwords from the fixed record into supervisor storage.
copy_fixed_user_consumption_record:
    mov rsi, FIXED_USER_CONSUMPTION_RECORD_VA
    lea rdi, [rel fixed_user_consumption_shadow]
    mov rax, [rsi]
    mov [rdi], rax
    mov rax, [rsi + 8]
    mov [rdi + 8], rax
    mov rax, [rsi + 16]
    mov [rdi + 16], rax
    mov rax, [rsi + 24]
    mov [rdi + 24], rax
    mov rax, [rsi + 32]
    mov [rdi + 32], rax
    mov rax, [rsi + 40]
    mov [rdi + 40], rax
    mov ecx, FIXED_USER_CONSUMPTION_RECORD_QWORDS
.verify:
    mov rax, [rsi]
    cmp [rdi], rax
    jne .failed
    add rsi, 8
    add rdi, 8
    loop .verify
    xor eax, eax
    ret
.failed:
    mov eax, USER_RESPONSE_RECORD_COPY_FAILED
    ret

validate_fixed_user_consumption_record:
    cmp dword [rel fixed_user_consumption_shadow], FIXED_USER_CONSUMPTION_RECORD_VERSION
    jne .invalid
    cmp dword [rel fixed_user_consumption_shadow + 4], FIXED_USER_CONSUMPTION_RECORD_ID
    jne .invalid
    cmp dword [rel fixed_user_consumption_shadow + 8], FIXED_USER_CONSUMPTION_RECORD_SIZE
    jne .invalid
    cmp dword [rel fixed_user_consumption_shadow + 12], 0
    jne .invalid
    mov rax, [rel fixed_user_response_shadow + 16]
    cmp [rel fixed_user_consumption_shadow + 16], rax
    jne .invalid
    mov rax, [rel fixed_user_response_shadow + 32]
    cmp [rel fixed_user_consumption_shadow + 24], rax
    jne .invalid
    lea rdi, [rel fixed_user_response_shadow]
    call fixed_user_response_digest
    cmp [rel fixed_user_consumption_shadow + 32], rax
    jne .invalid
    cmp qword [rel fixed_user_consumption_shadow + 40], 0
    jne .invalid
    xor eax, eax
    ret
.invalid:
    mov eax, USER_RESPONSE_RECORD_INVALID
    ret

; Returns the XOR digest of all twelve fixed response qwords.
fixed_user_response_digest:
    mov rax, [rdi]
    xor rax, [rdi + 8]
    xor rax, [rdi + 16]
    xor rax, [rdi + 24]
    xor rax, [rdi + 32]
    xor rax, [rdi + 40]
    xor rax, [rdi + 48]
    xor rax, [rdi + 56]
    xor rax, [rdi + 64]
    xor rax, [rdi + 72]
    xor rax, [rdi + 80]
    xor rax, [rdi + 88]
    ret

clear_fixed_user_response_transaction:
    call clear_fixed_user_reused_storage
    jmp fixed_user_session_storage_is_zero

clear_fixed_user_request_buffers:
    mov qword [rel fixed_user_transaction_phase], FIXED_USER_PHASE_REQUEST_PENDING
    mov qword [rel fixed_user_request_success_state], 0
    jmp clear_fixed_user_response_transaction

clear_fixed_user_reused_storage:
    cld
    xor eax, eax
    mov rdi, USER_PROBE_DATA_VA
    mov ecx, PAGE_QWORDS
    rep stosq
    mov rdi, USER_PROBE_STACK_VA
    mov ecx, PAGE_QWORDS
    rep stosq
    lea rdi, [rel fixed_user_request_shadow]
    mov ecx, (chain_shadows_end - fixed_user_request_shadow) / 8
    rep stosq
    ret

fixed_user_session_storage_is_zero:
    mov rdi, USER_PROBE_STACK_VA
    mov ecx, PAGE_QWORDS
    call fixed_qword_span_is_zero
    test eax, eax
    jnz .done
    call fixed_user_buffers_are_zero
.done:
    ret

fixed_user_buffers_are_zero:
    mov rdi, USER_PROBE_DATA_VA
    mov ecx, PAGE_QWORDS
    call fixed_qword_span_is_zero
    test eax, eax
    jnz .done
    lea rdi, [rel fixed_user_request_shadow]
    mov ecx, (chain_shadows_end - fixed_user_request_shadow) / 8
    jmp fixed_qword_span_is_zero
.done:
    ret

fixed_qword_span_is_zero:
.next:
    cmp qword [rdi], 0
    jne .not_zero
    add rdi, 8
    loop .next
    xor eax, eax
    ret
.not_zero:
    mov eax, 1
    ret

privilege_return_failure:
    mov rsp, [rel saved_odin_return_stack]
    test rsp, rsp
    jz boot_terminal_halt
    push rax
    call verify_chain_cleanup_targets
    call clear_fixed_user_response_transaction
    test eax, eax
    jnz terminal_readback_failed_halt
    mov eax, [rsp]
    mov edi, eax
    call write_user_boundary_failure
    pop rax
    mov qword [rel saved_odin_return_stack], 0
    ret

; Fixed continuation validates restored CPL0 state and returns through the Odin bridge.
privilege_ring0_continuation:
    mov ax, cs
    test ax, 3
    jnz .failed
    mov ax, ss
    cmp ax, KERNEL_DATA_SELECTOR
    jne .failed
    cmp rsp, [rel saved_odin_return_stack]
    jne .failed
    mov rax, PRIVILEGE_PROBE_SUCCESS_STATE
    cmp [rel privilege_probe_state], rax
    jne .failed
    mov rax, FIXED_USER_REQUEST_SUCCESS_STATE
    cmp [rel fixed_user_request_success_state], rax
    jne .boundary_failed
    cmp dword [rel fixed_user_transaction_phase], FIXED_USER_PHASE_CONSUMED
    jne .boundary_failed
    cmp dword [rel fixed_user_transaction_phase + 4], 0
    jne .boundary_failed
    call fixed_user_buffers_are_zero
    test eax, eax
    jnz .boundary_failed
    call complete_fixed_user_execution_context
    test eax, eax
    jnz .boundary_failed
    mov qword [rel fixed_user_transaction_phase], FIXED_USER_PHASE_REQUEST_PENDING
    cmp qword [rel fixed_user_transaction_phase], FIXED_USER_PHASE_REQUEST_PENDING
    jne .boundary_failed
    mov qword [rel privilege_probe_state], 0
    mov qword [rel fixed_user_request_success_state], 0
    mov qword [rel saved_odin_return_stack], 0
    call runtime_serial_write_ring0_return_marker
    xor eax, eax
    ret
.boundary_failed:
    mov qword [rel fixed_user_transaction_phase], FIXED_USER_PHASE_REQUEST_PENDING
    mov qword [rel privilege_probe_state], 0
    mov qword [rel fixed_user_request_success_state], 0
    mov qword [rel saved_odin_return_stack], 0
    mov eax, FIXED_USER_CONTINUATION_INVALID
    ret
.failed:
    mov qword [rel fixed_user_transaction_phase], FIXED_USER_PHASE_REQUEST_PENDING
    mov qword [rel privilege_probe_state], 0
    mov qword [rel fixed_user_request_success_state], 0
    mov qword [rel saved_odin_return_stack], 0
    mov eax, PRIVILEGE_RING0_CONTINUATION_FAILED
    ret

; Initializes one fixed authority record after resetting its bounded result.
initialize_fixed_user_execution_context:
    call reset_fixed_user_context_result
    test eax, eax
    jnz .result_reset_failed
    call fixed_user_context_is_uninitialized
    test eax, eax
    jnz .lifecycle_invalid
    call populate_fixed_user_execution_context
    test eax, eax
    jnz .done
    xor eax, eax
    ret
.result_reset_failed:
    mov eax, FIXED_USER_CONTEXT_FAILURE_RESULT_COMMIT_FAILED
    ret
.lifecycle_invalid:
    mov eax, FIXED_USER_CONTEXT_FAILURE_INVALID_LIFECYCLE
.done:
    ret

; Validates the complete READY representation before any Ring3 entry.
validate_fixed_user_execution_context_ready:
    call validate_fixed_user_context_format_and_identity
    test eax, eax
    jnz .done
    cmp dword [rel fixed_user_context + FIXED_USER_CONTEXT_LIFECYCLE_OFFSET], FIXED_USER_CONTEXT_READY
    jne .lifecycle_invalid
    call validate_fixed_user_context_bindings
    test eax, eax
    jnz .done
    call validate_fixed_user_context_reserved_state
    test eax, eax
    jnz .done
    call validate_fixed_user_context_phase_and_count
.done:
    ret
.lifecycle_invalid:
    mov eax, FIXED_USER_CONTEXT_FAILURE_INVALID_LIFECYCLE
    ret

activate_fixed_user_execution_context:
    call validate_fixed_user_execution_context_ready
    test eax, eax
    jnz .done
    mov dword [rel fixed_user_context + FIXED_USER_CONTEXT_LIFECYCLE_OFFSET], FIXED_USER_CONTEXT_ACTIVE
    cmp dword [rel fixed_user_context + FIXED_USER_CONTEXT_LIFECYCLE_OFFSET], FIXED_USER_CONTEXT_ACTIVE
    jne .lifecycle_invalid
    xor eax, eax
.done:
    ret
.lifecycle_invalid:
    mov eax, FIXED_USER_CONTEXT_FAILURE_INVALID_LIFECYCLE
    ret

; Accounts one existing int 0x81 entry only when phase and count agree.
record_fixed_user_context_transition:
    call validate_fixed_user_execution_context_active
    test eax, eax
    jnz .done
    call fixed_user_context_transition_count_is_authorized
    test eax, eax
    jnz .done
    call fixed_user_context_transition_phase_is_authorized
    test eax, eax
    jnz .done
    call increment_fixed_user_context_transition_count
.done:
    ret

fixed_user_context_transition_count_is_authorized:
    mov eax, [rel fixed_user_context + FIXED_USER_CONTEXT_TRANSITION_COUNT_OFFSET]
    cmp eax, [rel fixed_user_context + FIXED_USER_CONTEXT_TRANSITION_BUDGET_OFFSET]
    jae .budget_exceeded
    cmp eax, 2
    ja .count_invalid
    xor eax, eax
    ret
.budget_exceeded:
    mov eax, FIXED_USER_CONTEXT_FAILURE_TRANSITION_BUDGET_EXCEEDED
    ret
.count_invalid:
    mov eax, FIXED_USER_CONTEXT_FAILURE_INVALID_TRANSITION_COUNT
    ret

fixed_user_context_transition_phase_is_authorized:
    jmp validate_fixed_user_context_phase_and_count

increment_fixed_user_context_transition_count:
    mov eax, [rel fixed_user_context + FIXED_USER_CONTEXT_TRANSITION_COUNT_OFFSET]
    inc dword [rel fixed_user_context + FIXED_USER_CONTEXT_TRANSITION_COUNT_OFFSET]
    mov edx, [rel fixed_user_context + FIXED_USER_CONTEXT_TRANSITION_COUNT_OFFSET]
    lea ecx, [eax + 1]
    cmp edx, ecx
    jne .count_invalid
    xor eax, eax
    ret
.count_invalid:
    mov eax, FIXED_USER_CONTEXT_FAILURE_INVALID_TRANSITION_COUNT
    ret

; Moves ACTIVE to RETURNED only after both returns and CONSUMED agree.
validate_fixed_user_context_return:
    call validate_fixed_user_execution_context_active
    test eax, eax
    jnz .invalid_return
    cmp dword [rel fixed_user_context + FIXED_USER_CONTEXT_TRANSITION_COUNT_OFFSET], FIXED_USER_CONTEXT_TRANSITION_BUDGET
    jne .invalid_return
    cmp dword [rel fixed_user_context + FIXED_USER_CONTEXT_TRANSACTION_PHASE_OFFSET], FIXED_USER_PHASE_CONSUMED
    jne .invalid_return
    cmp dword [rel fixed_user_transaction_phase], FIXED_USER_PHASE_CONSUMED
    jne .invalid_return
    mov dword [rel fixed_user_context + FIXED_USER_CONTEXT_LIFECYCLE_OFFSET], FIXED_USER_CONTEXT_RETURNED
    cmp dword [rel fixed_user_context + FIXED_USER_CONTEXT_LIFECYCLE_OFFSET], FIXED_USER_CONTEXT_RETURNED
    jne .invalid_return
    xor eax, eax
    ret
.invalid_return:
    mov eax, FIXED_USER_CONTEXT_FAILURE_INVALID_RETURN_STATE
    ret

; Commits the one non-authoritative success result while authority is RETURNED.
commit_fixed_user_context_result:
    call fixed_user_context_result_is_initial
    test eax, eax
    jnz .commit_failed
    cmp dword [rel fixed_user_context + FIXED_USER_CONTEXT_LIFECYCLE_OFFSET], FIXED_USER_CONTEXT_RETURNED
    jne .commit_failed
    mov dword [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_FORMAT_VERSION_OFFSET], FIXED_USER_CONTEXT_RESULT_FORMAT_VERSION
    mov dword [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_STRUCTURE_SIZE_OFFSET], FIXED_USER_CONTEXT_RESULT_SIZE
    mov dword [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_OUTCOME_OFFSET], FIXED_USER_CONTEXT_RESULT_SUCCESS
    mov dword [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_FAILURE_CODE_OFFSET], FIXED_USER_CONTEXT_FAILURE_NONE
    mov eax, [rel fixed_user_context + FIXED_USER_CONTEXT_TRANSITION_COUNT_OFFSET]
    mov [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_TRANSITION_COUNT_OFFSET], eax
    mov dword [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_TERMINAL_LIFECYCLE_OFFSET], FIXED_USER_CONTEXT_RETURNED
    mov qword [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_RESERVED_0_OFFSET], 0
    call validate_fixed_user_context_success_result
    ret
.commit_failed:
    mov eax, FIXED_USER_CONTEXT_FAILURE_RESULT_COMMIT_FAILED
    ret

; Removes every authority field while retaining only structural clear evidence.
clear_fixed_user_execution_context:
    cld
    lea rdi, [rel fixed_user_context]
    xor eax, eax
    mov ecx, FIXED_USER_CONTEXT_SIZE / 8
    rep stosq
    mov dword [rel fixed_user_context + FIXED_USER_CONTEXT_FORMAT_VERSION_OFFSET], FIXED_USER_CONTEXT_FORMAT_VERSION
    mov dword [rel fixed_user_context + FIXED_USER_CONTEXT_STRUCTURE_SIZE_OFFSET], FIXED_USER_CONTEXT_SIZE
    mov dword [rel fixed_user_context + FIXED_USER_CONTEXT_LIFECYCLE_OFFSET], FIXED_USER_CONTEXT_CLEARED
    ret

validate_fixed_user_execution_context_cleared:
    mov eax, (FIXED_USER_CONTEXT_SIZE << 16)
    shl rax, 16
    or rax, FIXED_USER_CONTEXT_FORMAT_VERSION
    cmp qword [rel fixed_user_context], rax
    jne .cleanup_failed
    cmp qword [rel fixed_user_context + FIXED_USER_CONTEXT_OPAQUE_IDENTITY_OFFSET], 0
    jne .cleanup_failed
    cmp qword [rel fixed_user_context + FIXED_USER_CONTEXT_LIFECYCLE_OFFSET], FIXED_USER_CONTEXT_CLEARED
    jne .cleanup_failed
    lea rdi, [rel fixed_user_context + FIXED_USER_CONTEXT_USER_CODE_START_OFFSET]
    mov ecx, (FIXED_USER_CONTEXT_SIZE - FIXED_USER_CONTEXT_USER_CODE_START_OFFSET) / 8
    call fixed_qword_span_is_zero
    test eax, eax
    jnz .cleanup_failed
    xor eax, eax
    ret
.cleanup_failed:
    mov eax, FIXED_USER_CONTEXT_FAILURE_CLEANUP_FAILED
    ret

complete_fixed_user_execution_context:
    call validate_fixed_user_context_return
    test eax, eax
    jnz complete_fixed_user_context_live_failure
    call commit_fixed_user_context_result
    test eax, eax
    jnz complete_fixed_user_context_uncommitted_failure
    call clear_fixed_user_execution_context
    call validate_fixed_user_execution_context_cleared
    test eax, eax
    jnz complete_fixed_user_context_done
    call validate_fixed_user_context_success_result
complete_fixed_user_context_done:
    ret

complete_fixed_user_context_live_failure:
    push rax
    mov edi, eax
    call fail_and_clear_fixed_user_execution_context
    test eax, eax
    jnz complete_fixed_user_context_discard_failure
    pop rax
    ret

complete_fixed_user_context_uncommitted_failure:
    push rax
    call clear_fixed_user_execution_context
    call validate_fixed_user_execution_context_cleared
    test eax, eax
    jnz complete_fixed_user_context_discard_failure
    pop rax
    ret

complete_fixed_user_context_discard_failure:
    add rsp, 8
    ret

fail_and_clear_fixed_user_execution_context:
    push rdi
    call commit_fixed_user_context_failure_result
    push rax
    call clear_fixed_user_execution_context
    call validate_fixed_user_execution_context_cleared
    test eax, eax
    jnz .cleanup_failed
    pop rax
    test eax, eax
    jnz .done
    mov edi, [rsp]
    call validate_fixed_user_context_failure_result_survives
    test eax, eax
    jnz .done
    add rsp, 8
    xor eax, eax
    ret
.done:
    add rsp, 8
    ret
.cleanup_failed:
    add rsp, 16
    mov eax, FIXED_USER_CONTEXT_FAILURE_CLEANUP_FAILED
    ret

commit_fixed_user_context_failure_result:
    push rdi
    call fixed_user_context_result_is_initial
    test eax, eax
    jnz .commit_failed
    pop rdi
    mov dword [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_FORMAT_VERSION_OFFSET], FIXED_USER_CONTEXT_RESULT_FORMAT_VERSION
    mov dword [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_STRUCTURE_SIZE_OFFSET], FIXED_USER_CONTEXT_RESULT_SIZE
    mov dword [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_OUTCOME_OFFSET], FIXED_USER_CONTEXT_RESULT_FAILURE
    mov [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_FAILURE_CODE_OFFSET], edi
    mov eax, [rel fixed_user_context + FIXED_USER_CONTEXT_TRANSITION_COUNT_OFFSET]
    mov [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_TRANSITION_COUNT_OFFSET], eax
    mov eax, [rel fixed_user_context + FIXED_USER_CONTEXT_LIFECYCLE_OFFSET]
    mov [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_TERMINAL_LIFECYCLE_OFFSET], eax
    mov qword [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_RESERVED_0_OFFSET], 0
    call validate_fixed_user_context_failure_result
    ret
.commit_failed:
    add rsp, 8
    mov eax, FIXED_USER_CONTEXT_FAILURE_RESULT_COMMIT_FAILED
    ret

validate_fixed_user_context_failure_result:
    call validate_fixed_user_context_failure_result_survives
    test eax, eax
    jnz .done
    mov eax, [rel fixed_user_context + FIXED_USER_CONTEXT_TRANSITION_COUNT_OFFSET]
    cmp [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_TRANSITION_COUNT_OFFSET], eax
    jne .invalid
    mov eax, [rel fixed_user_context + FIXED_USER_CONTEXT_LIFECYCLE_OFFSET]
    cmp [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_TERMINAL_LIFECYCLE_OFFSET], eax
    jne .invalid
    xor eax, eax
.done:
    ret
.invalid:
    mov eax, FIXED_USER_CONTEXT_FAILURE_RESULT_COMMIT_FAILED
    ret

validate_fixed_user_context_failure_result_survives:
    cmp edi, FIXED_USER_CONTEXT_FAILURE_INVALID_CONTEXT_FORMAT
    jb .invalid
    cmp edi, FIXED_USER_CONTEXT_FAILURE_CLEANUP_FAILED
    ja .invalid
    cmp dword [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_FORMAT_VERSION_OFFSET], FIXED_USER_CONTEXT_RESULT_FORMAT_VERSION
    jne .invalid
    cmp dword [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_STRUCTURE_SIZE_OFFSET], FIXED_USER_CONTEXT_RESULT_SIZE
    jne .invalid
    cmp dword [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_OUTCOME_OFFSET], FIXED_USER_CONTEXT_RESULT_FAILURE
    jne .invalid
    cmp [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_FAILURE_CODE_OFFSET], edi
    jne .invalid
    cmp qword [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_RESERVED_0_OFFSET], 0
    jne .invalid
    xor eax, eax
    ret
.invalid:
    mov eax, FIXED_USER_CONTEXT_FAILURE_RESULT_COMMIT_FAILED
    ret

set_fixed_user_context_response_phase:
    mov dword [rel fixed_user_context + FIXED_USER_CONTEXT_TRANSACTION_PHASE_OFFSET], FIXED_USER_PHASE_DEPENDENT_QUERY_PENDING
    jmp validate_fixed_user_context_phase_and_count

set_fixed_user_context_consumed_phase:
    mov dword [rel fixed_user_context + FIXED_USER_CONTEXT_TRANSACTION_PHASE_OFFSET], FIXED_USER_PHASE_CONSUMED
    jmp validate_fixed_user_context_phase_and_count

validate_fixed_user_execution_context_active:
    call validate_fixed_user_context_format_and_identity
    test eax, eax
    jnz .done
    cmp dword [rel fixed_user_context + FIXED_USER_CONTEXT_LIFECYCLE_OFFSET], FIXED_USER_CONTEXT_ACTIVE
    jne .lifecycle_invalid
    call validate_fixed_user_context_bindings
    test eax, eax
    jnz .done
    call validate_fixed_user_context_reserved_state
    test eax, eax
    jnz .done
    call validate_fixed_user_context_phase_and_count
.done:
    ret
.lifecycle_invalid:
    mov eax, FIXED_USER_CONTEXT_FAILURE_INVALID_LIFECYCLE
    ret

validate_fixed_user_context_format_and_identity:
    cmp dword [rel fixed_user_context + FIXED_USER_CONTEXT_FORMAT_VERSION_OFFSET], FIXED_USER_CONTEXT_FORMAT_VERSION
    jne .format_invalid
    cmp dword [rel fixed_user_context + FIXED_USER_CONTEXT_STRUCTURE_SIZE_OFFSET], FIXED_USER_CONTEXT_SIZE
    jne .format_invalid
    call expected_fixed_user_context_identity
    test rax, rax
    jz .identity_invalid
    cmp [rel fixed_user_context + FIXED_USER_CONTEXT_OPAQUE_IDENTITY_OFFSET], rax
    jne .identity_invalid
    xor eax, eax
    ret
.format_invalid:
    mov eax, FIXED_USER_CONTEXT_FAILURE_INVALID_CONTEXT_FORMAT
    ret
.identity_invalid:
    mov eax, FIXED_USER_CONTEXT_FAILURE_INVALID_IDENTITY
    ret

validate_fixed_user_context_bindings:
    call validate_fixed_user_context_code_and_data_bindings
    test eax, eax
    jnz .done
    call validate_fixed_user_context_stack_bindings
    test eax, eax
    jnz .done
    call validate_fixed_user_context_entry_bindings
    test eax, eax
    jnz .done
    call validate_fixed_user_context_transaction_bindings
.done:
    ret

validate_fixed_user_context_code_and_data_bindings:
    mov rax, USER_PROBE_CODE_VA
    cmp [rel fixed_user_context + FIXED_USER_CONTEXT_USER_CODE_START_OFFSET], rax
    jne .invalid
    cmp qword [rel fixed_user_context + FIXED_USER_CONTEXT_USER_CODE_SIZE_OFFSET], KOZO_PAGE_SIZE
    jne .invalid
    mov rax, USER_PROBE_DATA_VA
    cmp [rel fixed_user_context + FIXED_USER_CONTEXT_USER_DATA_START_OFFSET], rax
    jne .invalid
    cmp qword [rel fixed_user_context + FIXED_USER_CONTEXT_USER_DATA_SIZE_OFFSET], KOZO_PAGE_SIZE
    jne .invalid
    xor eax, eax
    ret
.invalid:
    mov eax, FIXED_USER_CONTEXT_FAILURE_INVALID_BINDING
    ret

validate_fixed_user_context_stack_bindings:
    mov rax, USER_PROBE_STACK_VA
    cmp [rel fixed_user_context + FIXED_USER_CONTEXT_USER_STACK_START_OFFSET], rax
    jne .invalid
    cmp qword [rel fixed_user_context + FIXED_USER_CONTEXT_USER_STACK_SIZE_OFFSET], KOZO_PAGE_SIZE
    jne .invalid
    mov rax, USER_PROBE_STACK_TOP_VA
    cmp [rel fixed_user_context + FIXED_USER_CONTEXT_USER_STACK_TOP_OFFSET], rax
    jne .invalid
    xor eax, eax
    ret
.invalid:
    mov eax, FIXED_USER_CONTEXT_FAILURE_INVALID_BINDING
    ret

validate_fixed_user_context_entry_bindings:
    mov rax, USER_PROBE_CODE_VA
    cmp [rel fixed_user_context + FIXED_USER_CONTEXT_ENTRY_RIP_OFFSET], rax
    jne .invalid
    mov rax, USER_INITIAL_RSP
    cmp [rel fixed_user_context + FIXED_USER_CONTEXT_INITIAL_RSP_OFFSET], rax
    jne .invalid
    cmp dword [rel fixed_user_context + FIXED_USER_CONTEXT_USER_CODE_SELECTOR_OFFSET], USER_CODE_SELECTOR
    jne .invalid
    cmp dword [rel fixed_user_context + FIXED_USER_CONTEXT_USER_DATA_SELECTOR_OFFSET], USER_DATA_SELECTOR
    jne .invalid
    xor eax, eax
    ret
.invalid:
    mov eax, FIXED_USER_CONTEXT_FAILURE_INVALID_BINDING
    ret

validate_fixed_user_context_transaction_bindings:
    cmp dword [rel fixed_user_context + FIXED_USER_CONTEXT_RETURN_VECTOR_OFFSET], KOZO_PRIVILEGE_RETURN_VECTOR
    jne .invalid
    cmp dword [rel fixed_user_context + FIXED_USER_CONTEXT_TRANSITION_BUDGET_OFFSET], FIXED_USER_CONTEXT_TRANSITION_BUDGET
    jne .invalid
    cmp dword [rel fixed_user_context + FIXED_USER_CONTEXT_REQUEST_IDENTIFIER_OFFSET], FIXED_USER_REQUEST_ID
    jne .invalid
    xor eax, eax
    ret
.invalid:
    mov eax, FIXED_USER_CONTEXT_FAILURE_INVALID_BINDING
    ret

validate_fixed_user_context_reserved_state:
    cmp dword [rel fixed_user_context + FIXED_USER_CONTEXT_RESERVED_0_OFFSET], 0
    jne .invalid
    cmp dword [rel fixed_user_context + FIXED_USER_CONTEXT_RESERVED_1_OFFSET], 0
    jne .invalid
    xor eax, eax
    ret
.invalid:
    mov eax, FIXED_USER_CONTEXT_FAILURE_INVALID_RESERVED_STATE
    ret

validate_fixed_user_context_phase_and_count:
    mov eax, [rel fixed_user_context + FIXED_USER_CONTEXT_TRANSACTION_PHASE_OFFSET]
    cmp eax, [rel fixed_user_transaction_phase]
    jne fixed_user_context_association_invalid
    cmp dword [rel fixed_user_transaction_phase + 4], 0
    jne fixed_user_context_association_invalid
    mov edx, [rel fixed_user_context + FIXED_USER_CONTEXT_TRANSITION_COUNT_OFFSET]
    test edx, edx
    jz validate_fixed_user_context_request_phase
    cmp edx, 1
    je validate_fixed_user_context_response_phase
    cmp edx, 2
    je validate_fixed_user_context_final_phase
    cmp edx, FIXED_USER_CONTEXT_TRANSITION_BUDGET
    jne fixed_user_context_count_invalid
    jmp validate_fixed_user_context_consumed_phase

validate_fixed_user_context_request_phase:
    cmp eax, FIXED_USER_PHASE_REQUEST_PENDING
    jne fixed_user_context_association_invalid
    xor eax, eax
    ret

validate_fixed_user_context_final_phase:
    cmp eax, FIXED_USER_PHASE_FINAL_RESPONSE_READY
    jne fixed_user_context_association_invalid
    xor eax, eax
    ret

validate_fixed_user_context_response_phase:
    cmp eax, FIXED_USER_PHASE_DEPENDENT_QUERY_PENDING
    jne fixed_user_context_association_invalid
    xor eax, eax
    ret

validate_fixed_user_context_consumed_phase:
    cmp eax, FIXED_USER_PHASE_CONSUMED
    jne fixed_user_context_association_invalid
    xor eax, eax
    ret

fixed_user_context_count_invalid:
    mov eax, FIXED_USER_CONTEXT_FAILURE_INVALID_TRANSITION_COUNT
    ret

fixed_user_context_association_invalid:
    mov eax, FIXED_USER_CONTEXT_FAILURE_INVALID_TRANSACTION_ASSOCIATION
    ret

populate_fixed_user_execution_context:
    call populate_fixed_user_context_header
    test eax, eax
    jnz .done
    call populate_fixed_user_context_code_and_data
    call populate_fixed_user_context_stack
    call populate_fixed_user_context_entry_and_transaction
    mov dword [rel fixed_user_context + FIXED_USER_CONTEXT_LIFECYCLE_OFFSET], FIXED_USER_CONTEXT_READY
    xor eax, eax
.done:
    ret

populate_fixed_user_context_header:
    mov dword [rel fixed_user_context + FIXED_USER_CONTEXT_FORMAT_VERSION_OFFSET], FIXED_USER_CONTEXT_FORMAT_VERSION
    mov dword [rel fixed_user_context + FIXED_USER_CONTEXT_STRUCTURE_SIZE_OFFSET], FIXED_USER_CONTEXT_SIZE
    call expected_fixed_user_context_identity
    test rax, rax
    jz .identity_invalid
    mov [rel fixed_user_context + FIXED_USER_CONTEXT_OPAQUE_IDENTITY_OFFSET], rax
    mov qword [rel fixed_user_context + FIXED_USER_CONTEXT_LIFECYCLE_OFFSET], FIXED_USER_CONTEXT_UNINITIALIZED
    xor eax, eax
    ret
.identity_invalid:
    mov eax, FIXED_USER_CONTEXT_FAILURE_INVALID_IDENTITY
    ret

expected_fixed_user_context_identity:
    cmp dword [rel repeated_user_session_coordinator + REPEATED_USER_SESSION_ACTIVE_ORDINAL_OFFSET], REPEATED_USER_SESSION_FIRST_ORDINAL
    je .first
    cmp dword [rel repeated_user_session_coordinator + REPEATED_USER_SESSION_ACTIVE_ORDINAL_OFFSET], REPEATED_USER_SESSION_SECOND_ORDINAL
    je .second
    xor eax, eax
    ret
.first:
    mov rax, FIXED_USER_CONTEXT_OPAQUE_IDENTITY
    ret
.second:
    mov rax, FIXED_USER_CONTEXT_SECOND_OPAQUE_IDENTITY
    ret

validate_fixed_user_session_identity_sequence:
    mov rax, FIXED_USER_CONTEXT_OPAQUE_IDENTITY
    test rax, rax
    jz .invalid
    mov rdx, FIXED_USER_CONTEXT_SECOND_OPAQUE_IDENTITY
    test rdx, rdx
    jz .invalid
    cmp rax, rdx
    je .invalid
    call fixed_user_identity_is_non_pointer
    test eax, eax
    jnz .invalid
    mov rax, FIXED_USER_CONTEXT_SECOND_OPAQUE_IDENTITY
    call fixed_user_identity_is_non_pointer
    ret
.invalid:
    mov eax, FIXED_USER_CONTEXT_FAILURE_INVALID_IDENTITY
    ret

fixed_user_identity_is_non_pointer:
    mov rdx, rax
    shl rdx, 16
    sar rdx, 16
    cmp rdx, rax
    je .invalid
    xor eax, eax
    ret
.invalid:
    mov eax, FIXED_USER_CONTEXT_FAILURE_INVALID_IDENTITY
    ret

populate_fixed_user_context_code_and_data:
    mov rax, USER_PROBE_CODE_VA
    mov [rel fixed_user_context + FIXED_USER_CONTEXT_USER_CODE_START_OFFSET], rax
    mov qword [rel fixed_user_context + FIXED_USER_CONTEXT_USER_CODE_SIZE_OFFSET], KOZO_PAGE_SIZE
    mov rax, USER_PROBE_DATA_VA
    mov [rel fixed_user_context + FIXED_USER_CONTEXT_USER_DATA_START_OFFSET], rax
    mov qword [rel fixed_user_context + FIXED_USER_CONTEXT_USER_DATA_SIZE_OFFSET], KOZO_PAGE_SIZE
    ret

populate_fixed_user_context_stack:
    mov rax, USER_PROBE_STACK_VA
    mov [rel fixed_user_context + FIXED_USER_CONTEXT_USER_STACK_START_OFFSET], rax
    mov qword [rel fixed_user_context + FIXED_USER_CONTEXT_USER_STACK_SIZE_OFFSET], KOZO_PAGE_SIZE
    mov rax, USER_PROBE_STACK_TOP_VA
    mov [rel fixed_user_context + FIXED_USER_CONTEXT_USER_STACK_TOP_OFFSET], rax
    ret

populate_fixed_user_context_entry_and_transaction:
    mov rax, USER_PROBE_CODE_VA
    mov [rel fixed_user_context + FIXED_USER_CONTEXT_ENTRY_RIP_OFFSET], rax
    mov rax, USER_INITIAL_RSP
    mov [rel fixed_user_context + FIXED_USER_CONTEXT_INITIAL_RSP_OFFSET], rax
    mov dword [rel fixed_user_context + FIXED_USER_CONTEXT_USER_CODE_SELECTOR_OFFSET], USER_CODE_SELECTOR
    mov dword [rel fixed_user_context + FIXED_USER_CONTEXT_USER_DATA_SELECTOR_OFFSET], USER_DATA_SELECTOR
    mov dword [rel fixed_user_context + FIXED_USER_CONTEXT_RETURN_VECTOR_OFFSET], KOZO_PRIVILEGE_RETURN_VECTOR
    mov dword [rel fixed_user_context + FIXED_USER_CONTEXT_TRANSITION_BUDGET_OFFSET], FIXED_USER_CONTEXT_TRANSITION_BUDGET
    mov dword [rel fixed_user_context + FIXED_USER_CONTEXT_TRANSITION_COUNT_OFFSET], 0
    mov dword [rel fixed_user_context + FIXED_USER_CONTEXT_TRANSACTION_PHASE_OFFSET], FIXED_USER_PHASE_REQUEST_PENDING
    mov dword [rel fixed_user_context + FIXED_USER_CONTEXT_REQUEST_IDENTIFIER_OFFSET], FIXED_USER_REQUEST_ID
    mov dword [rel fixed_user_context + FIXED_USER_CONTEXT_RESERVED_1_OFFSET], 0
    ret

reset_fixed_user_context_result:
    cld
    lea rdi, [rel fixed_user_context_result]
    xor eax, eax
    mov ecx, FIXED_USER_CONTEXT_RESULT_SIZE / 8
    rep stosq
    jmp fixed_user_context_result_is_initial

validate_fixed_user_session_cleanup:
    call validate_fixed_user_execution_context_cleared
    test eax, eax
    jnz .done
    call validate_fixed_user_context_success_result
    test eax, eax
    jnz .done
    call fixed_user_session_storage_is_zero
    test eax, eax
    jnz .storage_invalid
    cmp qword [rel fixed_user_transaction_phase], FIXED_USER_PHASE_REQUEST_PENDING
    jne .storage_invalid
    cmp qword [rel privilege_probe_state], 0
    jne .storage_invalid
    cmp qword [rel fixed_user_request_success_state], 0
    jne .storage_invalid
    cmp qword [rel saved_odin_return_stack], 0
    jne .storage_invalid
    xor eax, eax
.done:
    ret
.storage_invalid:
    mov eax, FIXED_USER_CONTEXT_FAILURE_CLEANUP_FAILED
    ret

reset_fixed_user_execution_context_for_reuse:
    call validate_fixed_user_execution_context_cleared
    test eax, eax
    jnz .done
    cld
    lea rdi, [rel fixed_user_context]
    xor eax, eax
    mov ecx, FIXED_USER_CONTEXT_SIZE / 8
    rep stosq
    call fixed_user_context_is_uninitialized
.done:
    ret

validate_fixed_user_session_reset_state:
    call fixed_user_context_is_uninitialized
    test eax, eax
    jnz .invalid
    call fixed_user_context_result_is_initial
    test eax, eax
    jnz .invalid
    call fixed_user_session_storage_is_zero
    test eax, eax
    jnz .invalid
    cmp qword [rel fixed_user_transaction_phase], FIXED_USER_PHASE_REQUEST_PENDING
    jne .invalid
    cmp qword [rel saved_odin_return_stack], 0
    jne .invalid
    xor eax, eax
    ret
.invalid:
    mov eax, FIXED_USER_CONTEXT_FAILURE_CLEANUP_FAILED
    ret

invalidate_fixed_user_session_state:
    call clear_fixed_user_request_buffers
    cld
    lea rdi, [rel fixed_user_context]
    xor eax, eax
    mov ecx, FIXED_USER_CONTEXT_SIZE / 8
    rep stosq
    call reset_fixed_user_context_result
    mov qword [rel privilege_probe_state], 0
    mov qword [rel fixed_user_request_success_state], 0
    mov qword [rel saved_odin_return_stack], 0
    jmp validate_fixed_user_session_reset_state

fixed_user_context_is_uninitialized:
    lea rdi, [rel fixed_user_context]
    mov ecx, FIXED_USER_CONTEXT_SIZE / 8
    jmp fixed_qword_span_is_zero

fixed_user_context_result_is_initial:
    lea rdi, [rel fixed_user_context_result]
    mov ecx, FIXED_USER_CONTEXT_RESULT_SIZE / 8
    jmp fixed_qword_span_is_zero

validate_fixed_user_context_success_result:
    cmp dword [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_FORMAT_VERSION_OFFSET], FIXED_USER_CONTEXT_RESULT_FORMAT_VERSION
    jne .invalid
    cmp dword [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_STRUCTURE_SIZE_OFFSET], FIXED_USER_CONTEXT_RESULT_SIZE
    jne .invalid
    cmp dword [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_OUTCOME_OFFSET], FIXED_USER_CONTEXT_RESULT_SUCCESS
    jne .invalid
    cmp dword [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_FAILURE_CODE_OFFSET], FIXED_USER_CONTEXT_FAILURE_NONE
    jne .invalid
    cmp dword [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_TRANSITION_COUNT_OFFSET], FIXED_USER_CONTEXT_TRANSITION_BUDGET
    jne .invalid
    cmp dword [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_TERMINAL_LIFECYCLE_OFFSET], FIXED_USER_CONTEXT_RETURNED
    jne .invalid
    cmp qword [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_RESERVED_0_OFFSET], 0
    jne .invalid
    xor eax, eax
    ret
.invalid:
    mov eax, FIXED_USER_CONTEXT_FAILURE_RESULT_COMMIT_FAILED
    ret

fixed_user_context_status_from_failure:
    add eax, FIXED_USER_CONTEXT_STATUS_BASE
    ret

write_user_boundary_failure:
    push rax
    push rbx
    push rcx
    push rdx
    push rsi
    mov ebx, edi
    mov dx, 0x3f8
    lea rsi, [rel user_boundary_failure_text]
    mov ecx, user_boundary_failure_text_end - user_boundary_failure_text
.prefix:
    lodsb
    out dx, al
    loop .prefix
    lea rsi, [rel user_boundary_hex_digits]
    mov ecx, 8
.hex:
    rol ebx, 4
    mov eax, ebx
    and eax, 15
    mov al, [rsi + rax]
    out dx, al
    loop .hex
    mov al, 13
    out dx, al
    mov al, 10
    out dx, al
    pop rsi
    pop rdx
    pop rcx
    pop rbx
    pop rax
    ret

section .rodata
user_boundary_failure_text: db 'USER_BOUNDARY_FAILURE='
user_boundary_failure_text_end:
user_boundary_hex_digits: db '0123456789abcdef'
section .text

privilege_fault_sink:
    mov edi, 0xff
    call write_user_boundary_failure
    cli
    jmp boot_terminal_halt

privilege_double_fault_sink:
    cli
    jmp boot_terminal_halt

%include "kernel/arch/x86_64/exception_recovery.inc"
%include "kernel/arch/x86_64/dependent_service_chain.inc"
%include "kernel/arch/x86_64/terminal_cleanup.inc"
%include "kernel/arch/x86_64/bounded_timer.inc"
%ifdef KOZO_OBSERVE_SYSCALL
%include "kernel/arch/x86_64/syscall_observe.inc"
%ifdef KOZO_ISOLATED_SYSCALL
%include "kernel/arch/x86_64/isolated_cr3.inc"
%include "kernel/arch/x86_64/isolated_syscall.inc"
%ifdef KOZO_OWNED_SERVICE
%include "kernel/arch/x86_64/owned_service.inc"
%endif
%endif
%endif
%ifdef KOZO_TIMER_SWITCH_OBSERVE
%include "kernel/arch/x86_64/switch_observe.inc"
%endif
