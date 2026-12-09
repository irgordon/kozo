section .limine_requests progbits alloc write align=8
b_request: dq 0xc7b1dd30df4c8b88,0x0a82e883a194f07b,0x3e7e279702be32af,0xca1c4f3bd1280cee,0,0
section .bss
alignb 4096
b_stage: resb 65536
b_tables: resq 8*512
b_stack: resb 4096
b_scratch: resb 4096
b_length: resq 1
%ifdef KOZO_P3B_G3
global b_ro_first
b_ro_first: resq 1
%endif
section .phase3b_arena nobits alloc write noexec align=4096
b_pool: resb 12*4096
section .text
b_capture:
    xor edx,edx
    xchg rdx,[rel b_request+40]
    test rdx,rdx
    jz .bad
    cmp qword [rdx+8],1
    jne .bad
    mov rdx,[rdx+16]
    test rdx,rdx
    jz .bad
    mov rdx,[rdx]
    test rdx,rdx
    jz .bad
    mov rcx,[rdx+16]
%ifdef KOZO_P3B_G3
    mov rsi,[rdx+32]
    test rsi,rsi
    jz .bad
    cmp dword [rsi],'WR_R'
    jne .reverse
    cmp word [rsi+4],'O'
    jne .bad
    jmp .order_ok
.reverse:
    cmp dword [rsi],'RO_W'
    jne .bad
    cmp word [rsi+4],'R'
    jne .bad
    mov qword [rel b_ro_first],1
.order_ok:
%endif
    mov [rel b_length],rcx
    mov rsi,[rdx+8]
    test rsi,rsi
    jz .bad
    test rcx,rcx
    jz .bad
    cmp rcx,65536
    ja .out
    mov rax,rsi
    add rax,rcx
    jc .bad
    lea rdi,[rel b_stage]
    cld
    rep movsb
.out:
    xor eax,eax
    xor esi,esi
    xor edx,edx
    ret
.bad:
    mov eax,1
    ret

global b_report,b_window,b_unmap,b_stop,b_panic
extern b_admission,governed_gdt,governed_tss,governed_idt,double_fault_stack
b_report:
    push rbp
    mov rbp,rsp
    and rsp,-16
    mov rax,cr0
    push rax
    sub rsp,8
    bts rax,16
    mov cr0,rax
    lea rdi,[rel b_tables]
    call physical_for_kernel_virtual
    mov r8,rax
    lea rdi,[rel b_pool]
    call physical_for_kernel_virtual
    mov rcx,rax
    lea rdi,[rel b_stage]
    mov rsi,[rel b_length]
    lea rdx,[rel b_tables]
    cmp qword [rel b_request+40],0
    jne b_panic
    lea r9,[rel b_inventory]
    call b_admission
    add rsp,8
    pop rax
    mov cr0,rax
    xor eax,eax
    leave
    ret
b_window:
%ifdef KOZO_P3B_G2
    inc qword [rel b_opens]
%endif
    cmp edi,12
    jae b_panic
    mov rax,cr3
    cmp rax,[rel governed_page_table_root_physical]
    jne b_panic
    pushfq
    pop rax
    test eax,0x200
    jnz b_panic
    cmp qword [rel governed_kernel_pt+510*8],0
    jne b_panic
    shl edi,12
    lea rax,[rel b_pool]
    add rdi,rax
    call physical_for_kernel_virtual
    or rax,1
    test esi,esi
    jz .install
    or rax,2
.install:
    bts rax,63
    mov [rel governed_kernel_pt+510*8],rax
    mov rax,0xffffffff803fe000
    invlpg [rax]
    ret
b_unmap:
    mov qword [rel governed_kernel_pt+510*8],0
    mov rax,0xffffffff803fe000
    invlpg [rax]
    ret
b_stop:
    ret
%ifdef KOZO_P3B_G3
global g1_legacy_check
g1_legacy_check: jmp validate_fixed_user_mapping_policy
%assign i 1
%rep 4
global b_checkpoint%[i]
b_checkpoint%[i]: ret
%assign i i+1
%endrep
%endif
b_panic:
    cli
    hlt
    jmp b_panic
section .text.b_transition progbits alloc exec nowrite align=4096
b_transition:
%ifdef KOZO_P3B_G2
%include "kernel/arch/x86_64/linux_transition.inc"
%else
    ud2 ; reserved RX page, not a launch or syscall entry
    times 4096-($-$$) db 0xcc
%endif
section .rodata
b_inventory: dq b_transition,1,governed_gdt,PTE_NX|1,governed_idt,PTE_NX|1
    dq governed_tss,PTE_NX|1,governed_tss+103,PTE_NX|1
    dq b_stack,PTE_NX|3,b_scratch,PTE_NX|3,double_fault_stack,PTE_NX|3
section .text
