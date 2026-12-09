extern handle_bounded_timer, timer_window
section .text
bounded_timer_interrupt:
%ifdef KOZO_ISOLATED_SYSCALL
    jmp owner_tick
%endif
    test byte [rsp+8], 3
    jz timer_origin_violation
    cmp qword [rsp+8], USER_CODE_SELECTOR
    jne timer_origin_violation
    push rax
    push rbx
    push rcx
    push rdx
    push rbp
    push rsi
    push rdi
    push r8
    push r9
    push r10
    push r11
    push r12
    push r13
    push r14
    push r15
    cld
    lea rax, [rel privilege_return_stack_top - 160]
    cmp rsp, rax
    jne timer_violation
    test spl, 15
    jnz timer_violation
%ifdef KOZO_TIMER_SWITCH_OBSERVE
    jmp switch_tick
%endif
    mov rdi, rsp
    call handle_bounded_timer
    test eax, eax
    jnz timer_violation
%ifdef KOZO_TIMER_SWITCH_OBSERVE
switch_restore:
%endif
    pop r15
    pop r14
    pop r13
    pop r12
    pop r11
    pop r10
    pop r9
    pop r8
    pop rdi
    pop rsi
    pop rbp
    pop rdx
    pop rcx
    pop rbx
    pop rax
    iretq
timer_origin_violation:
    lea rsi, [rel timer_origin_text]
    jmp timer_diagnostic
timer_violation:
    lea rsi, [rel timer_violation_text]
timer_diagnostic:
    cld
    mov dx, 0x3f8
.next:
    lodsb
    test al, al
    jz timer_terminal_stop
    out dx, al
    jmp .next
timer_terminal_stop:
    cli
    hlt
    jmp timer_terminal_stop

section .rodata
timer_origin_text: db 'KOZO_TIMER_RING0_VIOLATION',10,0
timer_violation_text: db 'KOZO_TIMER_VIOLATION',10,0

section .bss
alignb 8
post_timer_return_stack: resq 1

section .text
global execute_post_session_timer
%ifdef KOZO_PHASE1_LIFECYCLE
extern complete_phase1_client_lifecycle
extern p1c_run_lifecycle_asm, p1c_odin_receipt
%endif
execute_post_session_timer:
    call enter_post_session_timer
.returned:
%ifdef KOZO_P3B_G1
    test eax,eax
    jnz .linux_done
    extern b_report
    jmp b_report
.linux_done:
%endif
%ifdef KOZO_P3A_DEVICES
%ifndef KOZO_P3A_SURFACE
    test eax,eax
    jnz .device_done
    extern g1_devices
    jmp g1_devices
.device_done:
%endif
%endif
%ifdef KOZO_P2G1
    test eax,eax
    jnz .handoff_done
    extern p2_report
    jmp p2_report
.handoff_done:
%endif
%ifdef KOZO_PHASE1_LIFECYCLE
    test eax,eax
    jnz .phase1_done
    lea rdi,[rel p1c_odin_receipt]
    call p1c_run_lifecycle_asm
    test eax,eax
    jnz .phase1_done
    lea rdi,[rel p1c_odin_receipt]
    call complete_phase1_client_lifecycle
.phase1_done:
%endif
    ret
enter_post_session_timer:
    cmp qword [rel timer_window], 0
    jne timer_violation
    cmp qword [rel timer_window+8], 0
    jne timer_violation
    cmp qword [rel timer_window+16], 0
    jne timer_violation
    cmp qword [rel post_timer_return_stack], 0
    jne timer_violation
    push rbx
    push rbp
    push r12
    push r13
    push r14
    push r15
    mov [rel post_timer_return_stack], rsp
    mov rdi, USER_INITIAL_RSP - 136
    mov ecx, 17
    xor eax, eax
    cld
    rep stosq
    mov rdi, USER_INITIAL_RSP - 136
    mov ecx, 17
    repe scasq
    jne timer_violation
%ifdef KOZO_TIMER_FIXTURE
timer_fixture_start:
%ifdef KOZO_TIMER_SWITCH_OBSERVE
    cld
    mov rdi, USER_INITIAL_RSP - 0xff0
    xor eax, eax
    mov ecx, 512
    rep stosq
%ifdef KOZO_ISOLATED_ROOTS
    call isolated_setup
%endif
    lea rsi, [rel switch_seed_b]
    lea rdi, [rel switch_slot_b]
    mov ecx, 20
    rep movsq
%endif
%endif
    pushfq
    pop rax
    test eax, 0x200
    jnz timer_violation
%ifdef KOZO_TIMER_CPL0
    int 0x20
    ud2
%endif
    mov ecx, 0x277                   ; IA32_PAT: PCD/PWT selects entry 3
    rdmsr
    shr eax, 24
    test al, al
    jnz timer_violation
    mov al, 0x11
    out 0x20, al
    out 0xa0, al
    mov al, 0x20
    out 0x21, al
    mov al, 0x28
    out 0xa1, al
    mov al, 4
    out 0x21, al
    mov al, 2
    out 0xa1, al
    mov al, 1
    out 0x21, al
    out 0xa1, al
    mov al, 0xff
    out 0x21, al
    out 0xa1, al

    mov ecx, 0x1b
    rdmsr
    test edx, edx
    jnz timer_violation
    and eax, ~0x100                 ; bootstrap processor bit
    cmp eax, 0xfee00800             ; enabled xAPIC, not x2APIC
    jne timer_violation
    cmp qword [rel governed_kernel_pt + 511*8], 0
    jne timer_violation
    mov rax, 0x80000000fee0001b     ; supervisor RW/NX, PCD/PWT
    mov [rel governed_kernel_pt + 511*8], rax
    mov rbx, 0xffffffff803ff000
    invlpg [rbx]
    mov dword [rbx + 0xf0], 0x1ff
    mov dword [rbx + 0x80], 0
    mov dword [rbx + 0x320], 0x10020
    mov dword [rbx + 0x380], 0
    test dword [rbx + 0x210], 1
    jnz timer_violation
    mov rax, __timer_canary_user_entry
%ifdef KOZO_TIMER_SWITCH_OBSERVE
    add rax, switch_canary_a_entry - timer_canary_entry
%endif
    mov [rel timer_window+24], rax
%ifndef KOZO_TIMER_UNARMED
%ifndef KOZO_TIMER_SPOOF
    mov qword [rel timer_window], 1
%endif
%endif
%ifndef KOZO_TIMER_SPOOF
    mov dword [rbx+0x3e0], 3
    mov dword [rbx+0x320], 0x20
    mov dword [rbx+0x380], 0x400
    mov ecx, 1000000
.wait:
    mov eax, [rbx+0x210]
    test eax, 1
    jnz .pending
    pause
    loop .wait
    jmp timer_violation
.pending:
    pushfq
    pop qword [rel timer_window+240]
    test qword [rel timer_window+240], 0x200
    jnz timer_violation
    mov rdx, [rel timer_window+8]
    mov [rel timer_window+248], rdx
    test rdx, rdx
    jne timer_violation
    mov [rel timer_window+32], eax
%endif
%ifdef KOZO_TIMER_EXHAUSTED
    mov qword [rel timer_window+8], 1 ; synthetic exhausted budget
%endif
    mov ax, USER_DATA_SELECTOR
    mov ds, ax
    mov es, ax
    push qword USER_DATA_SELECTOR
    mov rax, USER_INITIAL_RSP
    push rax
    push qword 0xa97
    push qword USER_CODE_SELECTOR
    push qword [rel timer_window+24]
    mov rax, 0x51ac000000000001
    mov rbx, 0x51ac000000000002
    mov rcx, 0x51ac000000000003
    mov rdx, 0x51ac000000000004
    mov rbp, 0x51ac000000000005
    mov rsi, 0x51ac000000000006
    mov rdi, 0x51ac000000000007
    mov r8, 0x51ac000000000008
    mov r9, 0x51ac000000000009
    mov r10, 0x51ac00000000000a
    mov r11, 0x51ac00000000000b
    mov r12, 0x51ac00000000000c
    mov r13, 0x51ac00000000000d
    mov r14, 0x51ac00000000000e
    mov r15, 0x51ac00000000000f
    iretq

%ifdef KOZO_TIMER_FIXTURE
timer_fixture_completion:
%endif
post_session_timer_completion:
    lea rax, [rel privilege_return_stack_top - 40]
    cmp rsp, rax
    jne timer_violation
    cmp qword [rel timer_window], 1
    jne timer_violation
    cmp qword [rel timer_window+8], 1
    jne timer_violation
    cmp qword [rel timer_window+16], 3
    jne timer_violation
    mov rax, __timer_canary_user_completed
    cmp [rsp], rax
    jne timer_violation
    cmp qword [rsp+8], USER_CODE_SELECTOR
    jne timer_violation
    cmp qword [rsp+32], USER_DATA_SELECTOR
    jne timer_violation
    mov rdi, USER_INITIAL_RSP
    cmp [rsp+24], rdi
    jne timer_violation
    cmp [rdi-136], rdi
    jne timer_violation
    cmp qword [rdi-8], 0xa97
    jne timer_violation
    cmp qword [rsp+16], 0xa97
    je .flags_valid
    cmp qword [rsp+16], 0x10a97
    jne timer_violation
.flags_valid:
    sub rdi, 128
    mov rax, 0x51ac000000000001
    mov ecx, 15
.next:
    cmp [rdi], rax
    jne timer_violation
    inc rax
    add rdi, 8
    loop .next
%ifdef KOZO_TIMER_FIXTURE
    mov qword [rel timer_window], 0
    mov qword [rel timer_window+16], 4
    lea rsi, [rel timer_return_text]
    jmp timer_diagnostic
section .rodata
timer_return_text: db 'KOZO_TIMER_CPL3_RETURN_OK',10,0
%else
    mov ax, KERNEL_DATA_SELECTOR
    mov ss, ax
    mov ds, ax
    mov es, ax
    lea rsi, [rel timer_completed_text]
    call timer_write_marker
    mov rdi, USER_INITIAL_RSP - 136
    mov ecx, 17
    xor eax, eax
    cld
    rep stosq
    mov rdi, USER_INITIAL_RSP - 136
    mov ecx, 17
    repe scasq
    jne timer_violation
    mov qword [rel governed_kernel_pt + 511*8], 0
    mov rdi, 0xffffffff803ff000
    invlpg [rdi]
    cmp qword [rel governed_kernel_pt + 511*8], 0
    jne timer_violation
    mov qword [rel timer_window], 0
    mov qword [rel timer_window+16], 4
    mov rbx, [rel post_timer_return_stack]
    test rbx, 7
    jnz timer_violation
    cmp rbx, [rel runtime_bootstrap_context+16]
    jb timer_violation
    mov rax, [rel runtime_bootstrap_context+24]
    sub rax, 56
    cmp rbx, rax
    ja timer_violation
    lea rax, [rel execute_post_session_timer.returned]
    cmp [rbx+48], rax
    jne timer_violation
    mov qword [rel post_timer_return_stack], 0
    lea rsi, [rel timer_scrubbed_text]
    call timer_write_marker
    mov rsp, rbx
    pop r15
    pop r14
    pop r13
    pop r12
    pop rbp
    pop rbx
    xor eax, eax
    ret
timer_write_marker:
    cld
    mov dx, 0x3f8
.next:
    lodsb
    test al, al
    jz .done
    out dx, al
    jmp .next
.done:
    ret
section .rodata
timer_completed_text: db 'KOZO_POST_SESSION_TIMER_COMPLETE',13,10,0
timer_scrubbed_text: db 'KOZO_POST_SESSION_TIMER_SCRUBBED',13,10,0
%endif
