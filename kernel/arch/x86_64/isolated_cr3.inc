; Fixture-owned pages are mapped by the existing supervisor BSS range.
section .bss
alignb 4096
isolated_pml4: resq 512
isolated_pdpt: resq 512
isolated_pd:   resq 512
isolated_pt:   resq 512
isolated_stack: resq 512
isolated_roots: resq 2
isolated_entries: resq 4
isolated_policy: resq 4
isolated_loads: resq 6
isolated_load_count: resq 1
isolated_rejection: resq 1

section .text
isolated_cr4:
    mov rdx,cr4
    test edx,(1<<7)|(1<<17)|(1<<21)
    jnz timer_violation
    ret

; Input is an already identity-checked physical root. Log the actual readback.
isolated_load:
    test rax,0xfff
    jnz timer_violation
    mov cr3,rax
    mov rdx,cr3
    cmp rax,rdx
    jne timer_violation
    mov rcx,[rel isolated_load_count]
    cmp rcx,6
    jae timer_violation
    lea rsi,[rel isolated_loads]
    mov [rsi+rcx*8],rdx
    inc qword [rel isolated_load_count]
    ret

%macro install_table 2
    lea rdi,[rel %2]
    call physical_for_kernel_virtual
    test rax,0xfff
    jnz timer_violation
    or rax,7
    mov [rel %1],rax
%endmacro
isolated_setup:
    call isolated_cr4
    mov rax,cr3
    cmp rax,[rel governed_page_table_root_physical]
    jne timer_violation
    test rax,0xfff
    jnz timer_violation
    mov [rel isolated_roots],rax
    cld
    lea rdi,[rel isolated_pml4]
    xor eax,eax
    mov ecx,5*512
    rep stosq
    lea rdi,[rel isolated_pml4]
    call physical_for_kernel_virtual
    test rax,0xfff
    jnz timer_violation
    cmp rax,[rel isolated_roots]
    je timer_violation
    mov [rel isolated_roots+8],rax
%ifndef KOZO_ISOLATED_SYSCALL
    mov [rel switch_slot_b+160],rax
%endif
    mov rax,[rel governed_pml4+511*8]
    test al,4
    jnz timer_violation
    mov [rel isolated_pml4+511*8],rax
    install_table isolated_pml4+128*8,isolated_pdpt
    install_table isolated_pdpt,isolated_pd
    install_table isolated_pd,isolated_pt
%ifdef KOZO_OWNED_SERVICE
    install_table isolated_pt+8,isolated_data_b_page
    bts qword [rel isolated_pt+8],63
    mov rax,[rel isolated_pt+8]
    xor rax,[rel governed_user_pt+8]
    mov rdx,0x000ffffffffff000
    test rax,rdx
    jz isolated_bad_pfn
    lea rdi,[rel isolated_data_b_page]
    xor eax,eax
    mov ecx,512
    rep stosq
    mov rdi,SERVICE_VA
    mov ecx,512
    rep stosq
%endif
    mov rax,[rel governed_pml4+128*8]
    or rax,[rel governed_user_pdpt]
    or rax,[rel governed_user_pd]
    or rax,[rel governed_user_pt]
    or rax,[rel governed_user_pt+8]
    or rax,[rel governed_user_pt+16]
    test eax,0x100
    jnz timer_violation
    cmp qword [rel governed_user_pt+32],0
    jne timer_violation
    mov rax,[rel governed_user_pt]
    and rax,-4096
    or rax,5
    mov [rel isolated_pt],rax
    install_table isolated_pt+16,isolated_stack
    bts qword [rel isolated_pt+16],63
%ifdef KOZO_TIMER_CR3_SHARED_STACK_PFN
    mov rax,[rel governed_user_pt+16]
    mov [rel isolated_pt+16],rax
%endif
%ifdef KOZO_TIMER_CR3_PTE_GLOBAL_OR_LOWBITS
    bts qword [rel isolated_pt+16],8
%endif
    mov rax,[rel isolated_pt+16]
    test eax,0x100
    jnz isolated_bad_global
    xor rax,[rel governed_user_pt+16]
    mov rdx,0x000ffffffffff000
    test rax,rdx
    jz isolated_bad_pfn
    mov rax,[rel isolated_roots+8]
    call isolated_load
    mov rdi,USER_INITIAL_RSP-0xff0
    xor eax,eax
    mov ecx,512
    rep stosq
    mov rax,[rel isolated_roots]
    call isolated_load
%ifdef KOZO_TIMER_CR3_CROSS_ROOT
    mov [rel switch_slot_b+160],rax
%endif
    ret

%ifndef KOZO_ISOLATED_SYSCALL
isolated_entry:
    call isolated_cr4
    mov rax,[rel governed_pml4+128*8]
    or rax,[rel governed_user_pdpt]
    or rax,[rel governed_user_pd]
    or rax,[rel governed_user_pt]
    or rax,[rel governed_user_pt+8]
    or rax,[rel governed_user_pt+16]
    or rax,[rel isolated_pml4+128*8]
    or rax,[rel isolated_pdpt]
    or rax,[rel isolated_pd]
    or rax,[rel isolated_pt]
    or rax,[rel isolated_pt+16]
    test eax,0x100
    jnz isolated_bad_global
    mov rcx,[rel switch_phase]
    cmp rcx,3
    ja timer_violation
    lea rsi,[rel isolated_policy]
    mov [rsi+8*rcx],rdx
    mov rax,cr3
    lea rsi,[rel isolated_entries]
    mov [rsi+8*rcx],rax
    mov edi,ecx
    and edi,1
    lea rsi,[rel isolated_roots]
    cmp rax,[rsi+8*rdi]
    jne timer_violation
    cmp rcx,2
    jae .done
    lea rsi,[rel switch_slot_a]
    test edi,edi
    jz .save
    lea rsi,[rel switch_slot_b]
.save:
    mov [rsi+160],rax
.done:
    ret

isolated_select:
    lea rsi,[rel isolated_roots]
    mov rdx,[rsi+rax*8]
    mov rax,[rbp+160]
    cmp rax,rdx
    jne isolated_bad_slot
    call isolated_load
    cmp qword [rel switch_phase],3
    jne .done
    ; B's pending tick occurred before it wrote its capture.
    zero_range 0,0x1000
.done:
    ret

%endif
isolated_bad_slot:
    mov qword [rel isolated_rejection],1
    jmp timer_violation
isolated_bad_pfn:
    mov qword [rel isolated_rejection],2
    jmp timer_violation
isolated_bad_global:
    mov qword [rel isolated_rejection],3
    jmp timer_violation
%ifdef KOZO_TIMER_CR3_UNMAPPED_DATA_PF
isolated_pf:
    mov rax,0x400000001000
    cmp r14,rax
    jne timer_violation
    lea rax,[rel privilege_return_stack_top-48]
    cmp rsp,rax
    jne timer_violation
    mov rax,SWITCH_USER(isolated_bad_read)
    cmp [rsp+8],rax
    jne timer_violation
    cmp qword [rsp],4
    jne timer_violation
    cmp qword [rsp+16],USER_CODE_SELECTOR
    jne timer_violation
    cmp qword [rel switch_phase],3
    jne timer_violation
    mov rax,cr3
    cmp rax,[rel isolated_roots+8]
    jne timer_violation
    mov qword [rel isolated_rejection],4
    jmp timer_violation
%endif
