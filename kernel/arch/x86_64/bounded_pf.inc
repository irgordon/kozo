global observe_bounded_page_fault
global bounded_page_fault_is_complete
extern __kozo_authorized_pf_rip

%ifdef BOUNDED_PF_ENABLED
extern boot_stack, boot_stack_top
section .bss
alignb 16
pf_recovery_stage: resd 1
pf_recovery_session: resd 1
pf_cr2_shadow: resq 1
section .text

; Enter only after ADR 0023 proves the return stack, cleanup targets and live identity.
bounded_pf_verify:
    require_supervisor_leaf pf_recovery_stage
    mov r15d, 1                       ; site
    mov rdx, __kozo_authorized_ud2_rip
    test rdx, rdx
    jnz bounded_pf_reject
    mov rax, __kozo_authorized_pf_rip
    test rax, rax
    jz bounded_pf_reject
    mov r15d, 2                       ; SS
    mov rdx, [rsp + 40]
%ifdef KOZO_PF_SS
    xor edx, 3
%endif
    cmp rdx, USER_DATA_SELECTOR
    jne bounded_pf_reject
    mov r15d, 3                       ; PFEC
    cmp qword [rsp], 4
    jne bounded_pf_reject
    mov r15d, 4                       ; saved RFLAGS
    mov rdx, [rsp + 24]
%ifdef KOZO_PF_FLAGS_ZERO
    xor edx, edx
%elifdef KOZO_PF_FLAGS_RF
    mov edx, 0x10000
%elifdef KOZO_PF_FLAGS_IF
    mov edx, 0x202
%elifdef KOZO_PF_FLAGS_ZP
    mov edx, 0x46
%elifdef KOZO_PF_FLAGS_RF_ZP
    mov edx, 0x10046
%endif
    cmp rdx, 2
    je .flags_valid
    cmp rdx, 0x10002
    jne bounded_pf_reject
.flags_valid:
    mov r15d, 5                       ; RIP
%ifdef KOZO_PF_RIP
    inc rax
%endif
    cmp [rsp + 8], rax
    jne bounded_pf_reject
    mov rdx, USER_PROBE_CODE_VA
    sub rax, rdx
    cmp rax, KOZO_PAGE_SIZE - 3
    ja bounded_pf_reject
    require_fixed_entry governed_user_pt, user_probe_code_start, 5, bounded_pf_reject
    mov r15d, 6                       ; registered load
    mov rax, __kozo_authorized_pf_rip
    movzx edx, word [rax]
%ifdef KOZO_PF_BYTES
    xor edx, 1
%endif
    cmp edx, 0x8b48
    jne bounded_pf_reject
    cmp byte [rax + 2], 0
    jne bounded_pf_reject
    mov r15d, 7                       ; CR2 / absent leaf
    mov rax, 0x0000400000004000
    cmp r14, rax
    jne bounded_pf_reject
    test byte [rel governed_user_pt + 4*8], PTE_PRESENT
    jnz bounded_pf_reject
    mov r15d, 8                       ; user RSP
    mov rax, USER_EXCEPTION_EXPECTED_RSP
%ifdef KOZO_PF_RSP
    sub rax, 8
%endif
    cmp qword [rsp + 32], rax
    jne bounded_pf_reject
    mov r15d, 9                       ; fixed session
    cmp dword [rel repeated_user_session_coordinator + REPEATED_USER_SESSION_ACTIVE_ORDINAL_OFFSET], KOZO_FAULT_SESSION
    jne bounded_pf_reject
    cmp qword [rel fixed_user_transaction_phase], FIXED_USER_PHASE_REQUEST_PENDING
    jne bounded_pf_reject
    cmp dword [rel fixed_user_context + FIXED_USER_CONTEXT_TRANSACTION_PHASE_OFFSET], FIXED_USER_PHASE_REQUEST_PENDING
    jne bounded_pf_reject
    cmp dword [rel fixed_user_context + FIXED_USER_CONTEXT_TRANSITION_COUNT_OFFSET], 0
    jne bounded_pf_reject
    cmp qword [rel pf_recovery_stage], 0
    jne bounded_pf_reject
    cmp qword [rel pf_cr2_shadow], 0
    jne bounded_pf_reject
    ; The wrapper reads its saved registers and caller PC from the boot stack.
    ; Check its backing before inspecting the saved wrapper return address.
    require_supervisor_leaf boot_stack, bounded_pf_reject
    require_supervisor_leaf boot_stack + 4096, bounded_pf_reject
    require_supervisor_leaf boot_stack + 8192, bounded_pf_reject
    require_supervisor_leaf boot_stack + 12288, bounded_pf_reject
    require_supervisor_leaf boot_stack_top - 1, bounded_pf_reject
    mov ax, KERNEL_DATA_SELECTOR
    mov ss, ax
    mov ds, ax
    mov es, ax
    call validate_fixed_user_execution_context_active
    test eax, eax
    jnz bounded_pf_reject
    call fixed_user_context_result_is_initial
    test eax, eax
    jnz bounded_pf_reject
    mov r15d, 10                      ; supervisor continuation
    mov r12, [rel saved_odin_return_stack]
    test r12, 7
    jnz bounded_pf_reject
    lea rax, [rel boot_stack]
    cmp r12, rax
    jbe bounded_pf_reject
    lea rax, [rel boot_stack_top - 72]
    cmp r12, rax
    ja bounded_pf_reject
    lea rax, [rel execute_fixed_user_runtime_status_transaction.exception_wrapper_return]
    cmp [r12], rax
    jne bounded_pf_reject

    mov [rel pf_cr2_shadow], r14
    cmp [rel pf_cr2_shadow], r14
    jne bounded_pf_reject
    mov dword [rel pf_recovery_session], KOZO_FAULT_SESSION
    cmp dword [rel pf_recovery_session], KOZO_FAULT_SESSION
    jne bounded_pf_reject
    mov dword [rel pf_recovery_stage], 1
    cmp dword [rel pf_recovery_stage], 1
    jne bounded_pf_reject
    mov qword [rel pf_cr2_shadow], 0
    xor r14d, r14d
    cmp qword [rel pf_cr2_shadow], 0
    jne terminal_readback_failed_halt
    mov edi, FIXED_USER_CONTEXT_FAILURE_INVALID_RETURN_STATE
    call commit_fixed_user_context_failure_result
    test eax, eax
    jnz .commit_failed
    mov ebx, PF_AUTHORIZED_REVOKE
    jmp reject_user_exception.revoke
.commit_failed:
    xor r12d, r12d
    mov ebx, PF_FAILED_REVOKE
    jmp reject_user_exception.revoke

bounded_pf_reject:
    xor r12d, r12d
    xor r14d, r14d
    mov qword [rel pf_cr2_shadow], 0
    cmp qword [rel pf_cr2_shadow], 0
    jne terminal_readback_failed_halt
    mov ebx, TERMINAL_REVOKE
    jmp reject_user_exception.revoke

bounded_pf_result_after_clear:
    mov edi, FIXED_USER_CONTEXT_FAILURE_INVALID_RETURN_STATE
    call validate_fixed_user_context_failure_result_survives
    test eax, eax
    jnz .failed
    cmp dword [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_TRANSITION_COUNT_OFFSET], 0
    jne .failed
    cmp dword [rel fixed_user_context_result + FIXED_USER_CONTEXT_RESULT_TERMINAL_LIFECYCLE_OFFSET], FIXED_USER_CONTEXT_ACTIVE
    jne .failed
    jmp reject_user_exception.clear_storage
.failed:
    xor r12d, r12d
    mov ebx, PF_FAILED_REVOKE
    jmp reject_user_exception.clear_storage

bounded_pf_finish_revocation:
    cmp dword [rel pf_recovery_stage], 1
    jne terminal_readback_failed_halt
    cmp qword [rel pf_cr2_shadow], 0
    jne terminal_readback_failed_halt
    mov dword [rel pf_recovery_stage], 2
%ifdef KOZO_PF_STAGE
    mov dword [rel pf_recovery_stage], 1
%endif
    cmp dword [rel pf_recovery_stage], 2
    jne terminal_readback_failed_halt
    ; Consume only the checked supervisor slot. The continuation itself is direct.
    lea rsp, [r12 + 8]
    xor r12d, r12d
    mov eax, USER_PAGE_FAULT_STATUS
    jmp execute_fixed_user_runtime_status_transaction.exception_wrapper_return
%endif

observe_bounded_page_fault:
%ifdef BOUNDED_PF_ENABLED
    cmp dword [rel pf_recovery_stage], 2
    jne terminal_readback_failed_halt
    cmp dword [rel pf_recovery_session], KOZO_FAULT_SESSION
    jne terminal_readback_failed_halt
    cmp qword [rel pf_cr2_shadow], 0
    jne terminal_readback_failed_halt
    mov dword [rel repeated_user_session_coordinator + REPEATED_USER_SESSION_ACTIVE_ORDINAL_OFFSET], 0
    cmp dword [rel repeated_user_session_coordinator + REPEATED_USER_SESSION_ACTIVE_ORDINAL_OFFSET], 0
    jne terminal_readback_failed_halt
    mov dword [rel pf_recovery_stage], 3
    cmp dword [rel pf_recovery_stage], 3
    jne terminal_readback_failed_halt
    lea rsi, [rel bounded_pf_message]
    mov ecx, bounded_pf_message_end - bounded_pf_message
    sub rsp, 8
    call write_user_exception_text
    add rsp, 8
    ret
section .rodata
bounded_pf_message: db 'USER_PAGE_FAULT_RECOVERED=0e',13,10
bounded_pf_message_end:
section .text
%else
    jmp boot_terminal_halt
%endif

bounded_page_fault_is_complete:
%ifdef BOUNDED_PF_ENABLED
    cmp dword [rel pf_recovery_stage], 3
    jne user_exception_invalid
    xor eax, eax
    ret
%else
    jmp user_exception_invalid
%endif
