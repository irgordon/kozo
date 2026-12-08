; Layer A only. This root is constructed and inspected, never dispatched.
%define P1_APERTURE 0xffffffff803fe000
%define P1_SUP (PTE_PRESENT | PTE_WRITABLE)
%define P1_USER (P1_SUP | PTE_USER)

section .phase1_tables nobits alloc noexec write align=4096
__phase1_page_tables_start:
p1_client_pml4: resq 512
p1_user_pdpt:   resq 512
p1_user_pd:     resq 512
p1_user_pt:     resq 512
p1_kern_pdpt:   resq 512
p1_kern_pd:     resq 512
p1_kern_pt:     resq 512
__phase1_page_tables_end:

section .phase1_client_arena nobits alloc noexec write align=4096
__phase1_arena_start: resb 3 * PAGE_SIZE
__phase1_arena_end:

; Keep the pre-pivot instruction and its one input off unrelated kernel pages.
section .bss.p1_pivot nobits alloc noexec write align=4096
%ifdef KOZO_PHASE1_LIFECYCLE
p1_pivot_bss_start:
p1_supervisor_root:     resq 1
p1_client_root:         resq 1
p1_active_window:       resq 1
p1_launch_mode:         resq 1
p1_saved_incoming_cr3:  resq 1
p1_saved_fault_cr2:     resq 1
p1_pf_scratch_rax:      resq 1
p1_saved_user_rsp:      resq 1
p1_saved_user_rcx:      resq 1
p1_saved_user_r11:      resq 1
p1_saved_rax:           resq 1
p1_saved_rdi:           resq 1
p1_saved_user_callee:   resq 6
p1_cont_rsp:            resq 1
p1_cont_callee:         resq 6
p1_saved_sup_rflags:    resq 1
p1_out_receipt_ptr:     resq 1
p1_saved_msrs:          resq 5
p1_saved_idt14:         resq 2
p1_orig_pf_handler:     resq 1
    resb PAGE_SIZE - ($ - p1_pivot_bss_start)
%else
p1_supervisor_root: resb PAGE_SIZE
%endif
section .bss
alignb 8
p1_live_leaf_pair: resq 2
section .text.p1_pivot progbits alloc exec nowrite align=4096
p1_restore_supervisor_root:
    mov rax, [rel p1_supervisor_root]
    mov cr3, rax
    ret
%ifdef KOZO_PHASE1_LIFECYCLE
p1_iretq_launch_trampoline:
    mov rsp, [rel governed_tss + 4]
    push qword 0x1b
    mov rax, 0x0000400000003ff0
    push rax
    push qword 0x002
    push qword 0x23
    mov rax, 0x0000400000000000
    push rax
    mov rax, [rel p1_client_root]
    mov cr3, rax
    mov rdi, [rel p1_launch_mode]
    xor eax, eax
    xor ebx, ebx
    xor ecx, ecx
    xor edx, edx
    xor esi, esi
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

p1_syscall_entry:
    mov [rel p1_saved_user_rsp], rsp
    mov rsp, [rel governed_tss + 4]
    mov [rel p1_saved_user_rcx], rcx
    mov [rel p1_saved_user_r11], r11
    mov [rel p1_saved_rax], rax
    mov [rel p1_saved_rdi], rdi
    mov [rel p1_saved_user_callee + 0*8], rbx
    mov [rel p1_saved_user_callee + 1*8], rbp
    mov [rel p1_saved_user_callee + 2*8], r12
    mov [rel p1_saved_user_callee + 3*8], r13
    mov [rel p1_saved_user_callee + 4*8], r14
    mov [rel p1_saved_user_callee + 5*8], r15
    mov r10, cr3
    mov [rel p1_saved_incoming_cr3], r10
    mov r10, [rel p1_supervisor_root]
    mov cr3, r10
    jmp p1_syscall_dispatch_supervisor

p1_sysret_return_trampoline:
    mov rbx, [rel p1_saved_user_callee + 0*8]
    mov rbp, [rel p1_saved_user_callee + 1*8]
    mov r12, [rel p1_saved_user_callee + 2*8]
    mov r13, [rel p1_saved_user_callee + 3*8]
    mov r14, [rel p1_saved_user_callee + 4*8]
    mov r15, [rel p1_saved_user_callee + 5*8]
    mov rcx, [rel p1_saved_user_rcx]
    mov r11, 0x002
    xor edx, edx
    xor esi, esi
    xor edi, edi
    xor r8d, r8d
    xor r9d, r9d
    xor r10d, r10d
    mov rax, [rel p1_client_root]
    mov cr3, rax
    xor eax, eax
    mov rsp, [rel p1_saved_user_rsp]
    o64 sysret

p1_pf_entry:
    mov [rel p1_pf_scratch_rax], rax
    mov rax, cr3
    mov [rel p1_saved_incoming_cr3], rax
    mov rax, cr2
    mov [rel p1_saved_fault_cr2], rax
    mov rax, [rel p1_supervisor_root]
    mov cr3, rax
    mov rax, [rel p1_pf_scratch_rax]
    jmp p1_pf_dispatch_supervisor
%endif
    times PAGE_SIZE - ($-$$) db 0xcc

extern governed_gdt, governed_tss, governed_idt
extern privilege_return_stack, double_fault_stack
extern __phase1_client_code_start, p1_client_fault_load_offset
section .rodata
align 8
p1_allowed:
    dq p1_restore_supervisor_root, p1_supervisor_root
    dq governed_gdt, governed_tss, governed_idt
    dq privilege_return_stack, double_fault_stack
p1_allowed_end:
p1_ok: db 'KOZO_PHASE1_APERTURE_OK',10
p1_ok_end:
p1_client_ok: db 'KOZO_PHASE1_CLIENT_LAYOUT_OK',10
p1_client_ok_end:

section .text
; Map input RDI (physical frame base, not a user VA). On rejection do
; not write a leaf. Acquisition and release run serialized with IF clear.
p1_aperture_map_ro:
    mov rax, cr0
    test eax, 0x10000
    jz p1_reject
    mov r8, PTE_PRESENT | PTE_NX
    jmp p1_aperture_map
p1_aperture_map_rw:
    mov r8, P1_SUP | PTE_NX
p1_aperture_map:
    mov rax, cr3
    cmp rax, [rel governed_page_table_root_physical]
    jne p1_reject
    pushfq
    pop rax
    test eax, 0x200
    jnz p1_reject
    cmp qword [rel governed_kernel_pt + 510*8], 0
    jne p1_reject
    mov rsi, rdi
    lea rdi, [rel __phase1_arena_start]
    call physical_for_kernel_virtual
    mov rdx, rsi
    sub rdx, rax
    cmp rdx, 2 * PAGE_SIZE
    ja p1_reject
    test esi, PAGE_SIZE-1
    jnz p1_reject
    or rsi, r8
    mov [rel governed_kernel_pt + 510*8], rsi
    mov rax, P1_APERTURE
    invlpg [rax]
    xor eax, eax
    ret
p1_aperture_unmap:
    mov rax, cr3
    cmp rax, [rel governed_page_table_root_physical]
    jne p1_reject
    mov qword [rel governed_kernel_pt + 510*8], 0
    mov rax, P1_APERTURE
    invlpg [rax]
    xor eax, eax
    ret
p1_reject:
    mov eax, 1
    ret

%macro p1_link 4
    lea rdi, [rel %3]
    call physical_for_kernel_virtual
    or rax, %4
    mov [rel %1 + %2*8], rax
%endmacro

; Walk the known higher-half slice. Validate each parent against the
; expected next table PFN and flags before following its supervisor VA.
; Only hardware Accessed is ignored on non-leaves.
%macro p1_hop 3-4 P1_SUP
    lea rdi, [rel %3]
    call physical_for_kernel_virtual
    or rax, %4
    mov rdx, [rel %1 + %2*8]
    and rdx, ~0x20
    cmp rdx, rax
    jne p1_reject
%endmacro
p1_walk_chains:
    p1_hop governed_pml4,511,governed_kernel_pdpt
    p1_hop governed_kernel_pdpt,510,governed_kernel_pd
    p1_hop governed_kernel_pd,1,governed_kernel_pt
    p1_hop p1_client_pml4,511,p1_kern_pdpt
    p1_hop p1_kern_pdpt,510,p1_kern_pd
    p1_hop p1_kern_pd,1,p1_kern_pt
    xor eax, eax
    ret

p1_aperture_selftest:
    mov rax, cr3
    cmp rax, [rel governed_page_table_root_physical]
    jne p1_reject
    test eax, PAGE_SIZE-1
    jnz p1_reject
    mov [rel p1_supervisor_root], rax
    mov rax, cr0
    bts rax, 16
    mov cr0, rax
    cld
    lea rdi, [rel __phase1_page_tables_start]
    xor eax, eax
    mov ecx, 7*512
    rep stosq
    p1_link p1_client_pml4,128,p1_user_pdpt,P1_USER
    p1_link p1_user_pdpt,0,p1_user_pd,P1_USER
    p1_link p1_user_pd,0,p1_user_pt,P1_USER
    p1_link p1_client_pml4,511,p1_kern_pdpt,P1_SUP
    p1_link p1_kern_pdpt,510,p1_kern_pd,P1_SUP
    p1_link p1_kern_pd,1,p1_kern_pt,P1_SUP
    p1_link p1_user_pt,0,__phase1_client_code_start,5
    lea rdi, [rel __phase1_arena_start]
    call physical_for_kernel_virtual
    bts rax, 63
    or rax, P1_USER
    lea rsi, [rel p1_user_pt]
    mov ecx, 1
.install_user:
    mov [rsi+rcx*8], rax
    add rax, PAGE_SIZE
    inc ecx
    cmp ecx, 4
    jb .install_user
    p1_hop p1_client_pml4,128,p1_user_pdpt,P1_USER
    p1_hop p1_user_pdpt,0,p1_user_pd,P1_USER
    p1_hop p1_user_pd,0,p1_user_pt,P1_USER
    xor eax, eax
%macro p1_require_zero 3
    lea rdi, [rel %1 + 8*%2]
    mov ecx, %3
    repe scasq
    jne p1_reject
%endmacro
    p1_require_zero p1_client_pml4,0,128
    p1_require_zero p1_client_pml4,129,382
    p1_require_zero p1_user_pdpt,1,511
    p1_require_zero p1_user_pd,1,511

    ; For every PT index derive membership from the inventory, not from
    ; the populated client PT. GDT and TSS can occupy the same page.
    lea r8, [rel governed_kernel_pt]
    lea r9, [rel p1_kern_pt]
    xor ecx, ecx
.leaf:
    lea rsi, [rel p1_allowed]
    lea rdi, [rel p1_allowed_end]
.member:
    lodsq
    shr rax, 12
    and eax, 511
    cmp eax, ecx
    je .copy
    cmp rsi, rdi
    jb .member
    cmp qword [r9 + rcx*8], 0
    jne p1_reject
    jmp .next
.copy:
    cmp ecx, 28
    ja p1_reject
    mov eax, (1<<7)|(1<<22)|(1<<24)|(1<<25)|(1<<27)|(1<<28)
    bt eax, ecx
    jnc p1_reject
    mov rax, [r8 + rcx*8]
    mov edx, eax
    and edx, PTE_PRESENT | PTE_USER | 0x100
    cmp edx, PTE_PRESENT
    jne p1_reject
    mov [r9 + rcx*8], rax
.next:
    inc ecx
    cmp ecx, 512
    jb .leaf

    call p1_walk_chains
    test eax, eax
    jnz p1_reject
    lea rax, [rel __phase1_arena_start]
    shr rax, 12
    and eax, 511
    mov ecx, 3
.arena:
    mov rdx, [r8 + rax*8]
    or rdx, [r9 + rax*8]
    test dl, PTE_PRESENT
    jnz p1_reject
    inc eax
    loop .arena
    lea rdi, [rel __phase1_arena_start]
    call physical_for_kernel_virtual
    mov r10, rax
    ; Neither root may retain a second alias at an unrelated leaf VA.
    lea rsi, [rel governed_user_pt]
    lea rdi, [rel p1_user_pt]
    push rdi
    lea rdi, [rel __phase1_client_code_start]
    mov rax, rdi
    shr rax, 12
    and eax, 511
    test byte [r8+rax*8], PTE_PRESENT
    jnz p1_reject
    call physical_for_kernel_virtual
    mov r11, rax
    pop rdi
    xor ecx, ecx
.aliases:
%macro p1_exclude_arena 1
    mov rdx, [%1 + rcx*8]
    test dl, PTE_PRESENT
    jz %%next
    mov rax, PTE_ADDRESS_MASK
    and rdx, rax
    sub rdx, r10
    cmp rdx, 3 * PAGE_SIZE
    jb p1_reject
%%next:
%endmacro
    p1_exclude_arena r8
    p1_exclude_arena r9
    p1_exclude_arena rsi
    ; Only the client user PT may map these four frames.
%macro p1_exclude_code 1
    mov rax, [%1+rcx*8]
    test al, 1
    jz %%absent
    mov rdx, PTE_ADDRESS_MASK
    and rax, rdx
    cmp rax, r11
    je p1_reject
%%absent:
%endmacro
    p1_exclude_code r8
    p1_exclude_code r9
    p1_exclude_code rsi
    lea rax, [r11+5]
    test ecx, ecx
    jz .user_check
    xor eax, eax
    cmp ecx, 3
    ja .user_check
    mov rax, rcx
    dec rax
    shl rax, 12
    add rax, r10
    or rax, P1_USER
    bts rax, 63
.user_check:
    cmp [rdi+rcx*8], rax
    jne p1_reject
    inc ecx
    cmp ecx, 512
    jb .aliases
    mov rdi, r10
    call p1_aperture_map_ro
    test eax, eax
    jnz p1_reject
    call p1_walk_chains
    test eax, eax
    jnz .release_failed
    mov rdx, PTE_PRESENT | PTE_NX
    or rdx, r10
    cmp [rel governed_kernel_pt + 510*8], rdx
    jne .release_failed
    cmp qword [rel p1_kern_pt + 510*8], 0
    jne .release_failed
    mov rax, [rel governed_kernel_pt + 510*8]
    mov [rel p1_live_leaf_pair], rax
    mov rax, [rel p1_kern_pt + 510*8]
    mov [rel p1_live_leaf_pair+8], rax
    call p1_aperture_unmap
    test eax, eax
    jnz p1_reject
    cmp qword [rel governed_kernel_pt + 510*8], 0
    jne p1_reject
    lea rsi, [rel p1_ok]
    mov ecx, p1_ok_end-p1_ok
    call .print
    lea rsi, [rel p1_client_ok]
    mov ecx, p1_client_ok_end-p1_client_ok
    call .print
    ; Seven serial qwords: code PA, user PT[0..4], fault-load offset.
    mov rdi, r11
    call .hex
    lea rsi, [rel p1_user_pt]
    mov ecx, 5
.dump:
    lodsq
    mov rdi, rax
    call .hex
    loop .dump
    mov edi, p1_client_fault_load_offset
    call .hex
    xor eax, eax
    ret
.hex:
    mov r8d, 16
.digit:
    rol rdi, 4
    mov eax, edi
    and eax, 15
    cmp al, 10
    jb .decimal
    add al, 'a'-'0'-10
.decimal:
    add al, '0'
    call .byte
    dec r8d
    jnz .digit
    mov al, 10
.byte:
    mov ah, al
    mov dx, 0x3fd
.ready:
    in al, dx
    test al, 0x20
    jz .ready
    mov dx, 0x3f8
    mov al, ah
    out dx, al
    ret
.print:
.serial:
    mov dx, 0x3fd
    in al, dx
    test al, 0x20
    jz .serial
    lodsb
    mov dx, 0x3f8
    out dx, al
    loop .serial
    ret
.release_failed:
    call p1_aperture_unmap
    jmp p1_reject
%ifdef KOZO_PHASE1_LIFECYCLE
%include "kernel/arch/x86_64/p1c_supervisor.inc"
%endif
