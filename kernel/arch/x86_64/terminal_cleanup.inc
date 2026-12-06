extern governed_pml4, governed_kernel_pdpt, governed_kernel_pd
extern governed_user_pdpt, governed_user_pd

; R10 is the uniform image VA-to-PA displacement derived from the active CR3.
; Only accessed/dirty bits may vary. In particular, PS or a reserved bit
; cannot turn an apparently writable link into a valid translation.
%macro require_fixed_entry 3-4 terminal_unsafe_halt
    lea rax, [rel %2]
    and rax, -KOZO_PAGE_SIZE
    add rax, r10
    mov rdx, %3
    or rax, rdx
    mov rdx, [rel %1]
    and rdx, ~0x60
    cmp rdx, rax
    jne %4
%endmacro

%macro require_supervisor_leaf 1-2 terminal_unsafe_halt
    lea rax, [rel %1]
    mov rcx, rax
    shr rcx, 12
    and ecx, 511
    and rax, -KOZO_PAGE_SIZE
    add rax, r10
    mov rdx, PTE_NX | PTE_PRESENT | PTE_WRITABLE
    or rax, rdx
    lea rdi, [rel governed_kernel_pt]
    mov rdx, [rdi + rcx * 8]
    and rdx, ~0x60
    cmp rax, rdx
    jne %2
%endmacro

terminal_gp_entry:
    mov ebx, 13
    jmp terminal_check_frame
terminal_pf_entry:
    mov r14, cr2
%ifdef KOZO_TIMER_CR3_UNMAPPED_DATA_PF
    jmp isolated_pf
%endif
    mov ebx, 14
terminal_check_frame:
    cli
    cld
    lea rax, [rel privilege_return_stack_top - 48]
    cmp rsp, rax
    jne terminal_unsafe_halt
    mov r10, cr3
    cmp r10, [rel governed_page_table_root_physical]
    jne terminal_unsafe_halt
    lea rax, [rel governed_pml4]
    sub r10, rax
    require_fixed_entry governed_pml4 + 511*8, governed_kernel_pdpt, 3
    require_fixed_entry governed_kernel_pdpt + 510*8, governed_kernel_pd, 3
    require_fixed_entry governed_kernel_pd + 8, governed_kernel_pt, 3
    require_supervisor_leaf privilege_return_stack
%ifdef BOUNDED_PF_ENABLED
    mov r15d, 11                      ; saved CS
%endif
%ifdef KOZO_PF_CS
    mov eax, [rsp + 16]
    and eax, ~3
    cmp rax, USER_CODE_SELECTOR
%else
    cmp qword [rsp + 16], USER_CODE_SELECTOR
%endif
    jne terminal_unsafe_halt
    cmp ebx, 14
    jne .check_targets
%ifdef BOUNDED_PF_ENABLED
    mov r15d, 12                      ; reserved-bit fault
%endif
%ifdef KOZO_PF_RSVD
    mov rax, [rsp]
    or eax, 8
    test al, 8
%else
    test byte [rsp], 8               ; PFEC.RSVD
%endif
    jnz terminal_unsafe_halt
.check_targets:
    require_fixed_entry governed_pml4 + 128*8, governed_user_pdpt, 7
    require_fixed_entry governed_user_pdpt, governed_user_pd, 7
    require_fixed_entry governed_user_pd, governed_user_pt, 7
    require_fixed_entry governed_user_pt + 8, user_probe_data_start, PTE_NX | 7
    require_fixed_entry governed_user_pt + 16, user_probe_stack, PTE_NX | 7
    require_supervisor_leaf fixed_user_context
    require_supervisor_leaf chain_shadows_start
    require_supervisor_leaf chain_shadows_end - 1
    require_supervisor_leaf repeated_user_session_coordinator
    cmp dword [rel fixed_user_context], FIXED_USER_CONTEXT_FORMAT_VERSION
    jne terminal_unsafe_halt
    cmp dword [rel fixed_user_context + 4], FIXED_USER_CONTEXT_SIZE
    jne terminal_unsafe_halt
    cmp dword [rel fixed_user_context + FIXED_USER_CONTEXT_LIFECYCLE_OFFSET], FIXED_USER_CONTEXT_ACTIVE
    jne terminal_unsafe_halt
    mov ecx, [rel repeated_user_session_coordinator + REPEATED_USER_SESSION_ACTIVE_ORDINAL_OFFSET]
    mov rax, FIXED_USER_CONTEXT_OPAQUE_IDENTITY
    cmp ecx, 1
    je .check_identity
    cmp ecx, 2
    jne terminal_unsafe_halt
    mov rax, FIXED_USER_CONTEXT_SECOND_OPAQUE_IDENTITY
.check_identity:
    cmp [rel fixed_user_context + FIXED_USER_CONTEXT_OPAQUE_IDENTITY_OFFSET], rax
    jne terminal_unsafe_halt
%ifdef BOUNDED_PF_ENABLED
    cmp ebx, 14
    je bounded_pf_verify
%endif
    mov ebx, TERMINAL_REVOKE
    jmp reject_user_exception.revoke

; Distinct halt PCs are observable even when a diagnostic store is unsafe.
%macro terminal_stop 1
%1:
    cli
%%halt:
    hlt
    jmp %%halt
%endmacro
terminal_stop terminal_unsafe_halt
terminal_stop terminal_readback_failed_halt
terminal_stop terminal_cleaned_halt

%include "kernel/arch/x86_64/bounded_pf.inc"

; Called only on the trusted transaction stack. Rejected exceptions use no CALL.
verify_chain_cleanup_targets:
    mov r10, cr3
    cmp r10, [rel governed_page_table_root_physical]
    jne terminal_unsafe_halt
    lea rax, [rel governed_pml4]
    sub r10, rax
    require_fixed_entry governed_pml4 + 511*8, governed_kernel_pdpt, 3
    require_fixed_entry governed_kernel_pdpt + 510*8, governed_kernel_pd, 3
    require_fixed_entry governed_kernel_pd + 8, governed_kernel_pt, 3
    require_fixed_entry governed_pml4 + 128*8, governed_user_pdpt, 7
    require_fixed_entry governed_user_pdpt, governed_user_pd, 7
    require_fixed_entry governed_user_pd, governed_user_pt, 7
    require_fixed_entry governed_user_pt + 8, user_probe_data_start, PTE_NX | 7
    require_fixed_entry governed_user_pt + 16, user_probe_stack, PTE_NX | 7
    require_supervisor_leaf fixed_user_request_shadow
    require_supervisor_leaf chain_shadows_end - 1
    ret
