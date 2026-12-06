; Only assembled for SWITCH_OBSERVE. Frame order is r15..rax, then IRETQ.
section .user_timer_canary
%macro switch_canary 1
switch_canary_%1_entry:
%ifdef KOZO_TIMER_CR3_UNMAPPED_DATA_PF
%ifidni %1,b
    mov rax, 0x400000001000
isolated_bad_read:
    mov al,[rax]
    ud2
%endif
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
    int KOZO_PRIVILEGE_RETURN_VECTOR
switch_canary_%1_completed:
    ud2
%endmacro
switch_canary a
switch_canary b
%define SWITCH_USER(label) (__timer_canary_user_entry + (label - timer_canary_entry))
%macro switch_seed 4
%assign i 15
%rep 15
    dq (0x51ac000000000000 + i) ^ %1
%assign i i-1
%endrep
    dq SWITCH_USER(%2), USER_CODE_SELECTOR, %3, %4, USER_DATA_SELECTOR
%endmacro
section .rodata
align 8
switch_seed_a: switch_seed 0, switch_canary_a_entry, 0xa97, USER_INITIAL_RSP
%ifdef KOZO_ISOLATED_ROOTS
switch_seed_b: switch_seed 0x5555555555555555, switch_canary_b_entry, 0x242, USER_INITIAL_RSP
%else
switch_seed_b: switch_seed 0x5555555555555555, switch_canary_b_entry, 0x242, USER_INITIAL_RSP-0x800
%endif
switch_ok: db 'KOZO_SWITCH_OBS_CLOSED',10,0
section .bss
alignb 16
switch_slot_a: resq 20
%ifdef KOZO_ISOLATED_ROOTS
    resq 1
%endif
switch_slot_b: resq 20
%ifdef KOZO_ISOLATED_ROOTS
    resq 1
%endif
switch_completions: resq 40
switch_phase: resq 1
switch_apic: resd 16

section .text
; Compare every word against the immutable context template. RIP may be
; either its entry or its completion, chosen by supervisor phase alone.
; Ignore only RF for observation; never alter the raw stored frame.
%macro validate_switch_frame 3
    mov rsi, %1
    lea rdi, [rel %2]
    mov ecx, 15
    repe cmpsq
    jne timer_violation
    mov rax, SWITCH_USER(%3)
    cmp [rsi], rax
    jne timer_violation
    cmp qword [rsi+8], USER_CODE_SELECTOR
    jne timer_violation
    mov rax, [rsi+16]
    and rax, ~0x10000
    cmp rax, [rdi+16]
    jne timer_violation
    mov rax, [rsi+24]
    cmp rax, [rdi+24]
    jne timer_violation
    cmp qword [rsi+32], USER_DATA_SELECTOR
    jne timer_violation
%endmacro
%macro save_switch_frame 1
    mov rsi, rsp
    lea rdi, [rel %1]
    mov ecx, 20
    rep movsq
%endmacro
%macro select_switch_frame 3
    lea rbp, [rel %1]
    validate_switch_frame rbp, %2, %3
%ifdef KOZO_ISOLATED_ROOTS
    mov eax, 0
%ifidni %1,switch_slot_b
    inc eax
%endif
    call isolated_select
%endif
    mov rsi, rbp
    mov rdi, rsp
    mov ecx, 20
    rep movsq
    jmp switch_restore
%endmacro

switch_tick:
%ifdef KOZO_ISOLATED_ROOTS
    call isolated_entry
%endif
    mov rbx, 0xffffffff803ff000
    mov r8, [rel switch_phase]
%ifdef KOZO_TIMER_SWITCH_BUDGET_EXCEEDED
    ; Tick 2 must reject before the saved slots or return frame are written.
    cmp r8, 1
    jne .budget_checked
    mov r8, 2
.budget_checked:
%endif
    cmp r8, 1
    ja timer_violation
    lea r9, [rel switch_apic]
    shl r8, 5
    add r9, r8
    ; Per tick: ISR, IRR, masked LVT, stopped count, ISR after EOI,
    ; IRR after EOI, pending after rearm (tick 1), flags while pending.
    mov eax, [rbx+0x110]
    mov [r9], eax
    test al, 1
    jz timer_violation
    mov eax, [rbx+0x210]
    mov [r9+4], eax
    test al, 1
    jnz timer_violation
    mov dword [rbx+0x320], 0x10020
    mov dword [rbx+0x380], 0
    mov eax, [rbx+0x320]
    mov [r9+8], eax
    cmp eax, 0x10020
    jne timer_violation
    mov eax, [rbx+0x380]
    mov [r9+12], eax
    test eax, eax
    jnz timer_violation
    mov dword [rbx+0xb0], 0
    mov eax, [rbx+0x110]
    mov [r9+16], eax
    test al, 1
    jnz timer_violation
    mov eax, [rbx+0x210]
    mov [r9+20], eax
    test al, 1
    jnz timer_violation
    test r8,r8
    jnz .second
    validate_switch_frame rsp, switch_seed_a, switch_canary_a_entry
    save_switch_frame switch_slot_a
    mov qword [rel switch_phase], 1
%ifdef KOZO_TIMER_SWITCH_INVALID_SLOT
    mov qword [rel switch_slot_b+128], KERNEL_CODE_SELECTOR
%endif
    mov dword [rbx+0x320], 0x20
    mov dword [rbx+0x380], 0x400
    mov ecx, 1000000
.poll:
    mov eax,[rbx+0x210]
    test al,1
    jnz .pending
    pause
    loop .poll
    jmp timer_violation
.pending:
    mov [r9+24],eax
    pushfq
    pop rax
    mov [r9+28],eax
    test eax,0x200
    jnz timer_violation
    select_switch_frame switch_slot_b, switch_seed_b, switch_canary_b_entry
.second:
    validate_switch_frame rsp, switch_seed_b, switch_canary_b_entry
    save_switch_frame switch_slot_b
%ifdef KOZO_TIMER_SWITCH_WRONG_ORDER
    mov qword [rel switch_phase], 3
%else
    mov qword [rel switch_phase], 2
%endif
    select_switch_frame switch_slot_a, switch_seed_a, switch_canary_a_entry

%macro validate_capture 1
    lea rsi,[rel %1]
    mov rdi,[rsi+144]
    cmp [rdi-136],rdi
    jne timer_violation
    mov rax,[rsi+136]
    cmp [rdi-8],rax
    jne timer_violation
    mov ecx,15
%%next:
    mov rax,[rsi]
    cmp [rdi-16],rax
    jne timer_violation
    sub rdi,8
    add rsi,8
    loop %%next
%endmacro
%macro zero_range 2
    mov rdi, USER_INITIAL_RSP-0xff0+%1
    mov ecx,(%2-%1)/8
    xor eax,eax
    repe scasq
    jne timer_violation
%endmacro
switch_completion_entry:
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
    lea rax,[rel privilege_return_stack_top-160]
    cmp rax,rsp
    jne timer_violation
    mov rbx,0xffffffff803ff000
%ifdef KOZO_ISOLATED_ROOTS
    call isolated_entry
%endif
    cmp qword [rel switch_phase],2
    jb timer_violation
    cmp dword [rbx+0x320],0x10020
    jne timer_violation
    test dword [rbx+0x210],1
    jnz timer_violation
    cmp qword [rel switch_phase],2
    jne .finish
    validate_switch_frame rsp, switch_seed_a, switch_canary_a_completed
    save_switch_frame switch_completions
    validate_capture switch_seed_a
%ifdef KOZO_ISOLATED_ROOTS
    zero_range 0,0xf68
    zero_range 0xff0,0x1000
%endif
    mov qword [rel switch_phase],3
    select_switch_frame switch_slot_b, switch_seed_b, switch_canary_b_entry
.finish:
    cmp qword [rel switch_phase],3
    jne timer_violation
    validate_switch_frame rsp, switch_seed_b, switch_canary_b_completed
    save_switch_frame switch_completions+160
    validate_capture switch_seed_b
%ifdef KOZO_ISOLATED_ROOTS
    zero_range 0,0xf68
    zero_range 0xff0,0x1000
    mov rax,[rel isolated_roots]
    call isolated_load
    zero_range 0,0xf68
%endif
    validate_capture switch_seed_a
%ifdef KOZO_TIMER_SWITCH_SENTINEL_CORRUPT
    mov rdi, USER_INITIAL_RSP-0x700
    mov byte [rdi], 1
%endif
%ifndef KOZO_ISOLATED_ROOTS
    zero_range 0,0x768
    zero_range 0x7f0,0xf68
%endif
    zero_range 0xff0,0x1000
    mov qword [rel switch_phase],4
    mov qword [rel timer_window],0
    lea rsi,[rel switch_ok]
    jmp timer_diagnostic
%ifdef KOZO_ISOLATED_ROOTS
%include "kernel/arch/x86_64/isolated_cr3.inc"
%endif
