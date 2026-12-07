; Single CPU, fixed call and return sites. No user-selected target or service.
section .bss
alignb 8
sc_phase: resq 1
sc_cr4: resq 1
sc_baseline: resq 1
sc_armed: resq 5
sc_closed: resq 5
sc_rsp: resq 1
sc_live: resq 1
sc_entry: resq 15
sc_cand_rcx: resq 1
sc_cand_rsp: resq 1
sc_cand_r11: resq 1
sc_witness: resq 1
sc_capture: resq 15
sc_pushfq: resq 1
sc_frame: resq 5
sc_rejection: resq 1
sc_ud_frame: resq 5

section .rodata
sc_ok: db 'KOZO_SYSCALL_OBS_CLOSED',10,0
sc_bad_rcx: db 'KOZO_SYSCALL_REJECT_NONCANONICAL_RCX',10,0
sc_bad_rsp: db 'KOZO_SYSCALL_REJECT_RSP_BOUNDS',10,0
sc_bad_align: db 'KOZO_SYSCALL_REJECT_RSP_ALIGN',10,0
sc_bad_r11: db 'KOZO_SYSCALL_REJECT_R11_IOPL',10,0
sc_bad_ud: db 'KOZO_SYSCALL_REJECT_SCE_DISABLED_UD',10,0
section .text
%define SC_RETURN (__timer_canary_user_entry + syscall_probe_return_rip - timer_canary_entry)
%macro sc_read 1
    mov ecx,%1
    rdmsr
    shl rdx,32
    or rax,rdx
%endmacro
; Write, read back, and retain the complete word.
%macro sc_program 3
    mov rax,%2
    mov rdi,rax
    mov rdx,rax
    shr rdx,32
    mov ecx,%1
    wrmsr
    sc_read %1
    cmp rax,rdi
    jne timer_violation
    mov [rel %3],rax
%endmacro
%macro sc_zero_check 0
    mov rdi,USER_INITIAL_RSP-0xff0
    mov ecx,512
    xor eax,eax
    repe scasq
    jne timer_violation
%endmacro
syscall_observe_start:
    cld
    pushfq
    pop rax
    test eax,0x200
    jnz timer_violation
    mov rax,cr4
    mov [rel sc_cr4],rax
    test eax,0x220080
    jnz timer_violation
    mov al,0xff
    out 0x21,al
    out 0xa1,al
    ; No timer setup/arming in this fixture; require the reset-masked LVT.
    sc_read 0x1b
    and rax,~0x100
    mov edx,0xfee00800
    cmp rax,rdx
    jne timer_violation
    sc_read 0x277
    shr eax,24
    test al,al
    jnz timer_violation
    cmp qword [rel governed_kernel_pt+511*8],0
    jne timer_violation
    mov rax,0x80000000fee0001b
    mov [rel governed_kernel_pt+511*8],rax
    mov rbx,0xffffffff803ff000
    invlpg [rbx]
    test dword [rbx+0x320],0x10000
    jz timer_violation
%ifdef KOZO_ISOLATED_SYSCALL
    mov dword [rbx+0xf0],0x1ff
    mov dword [rbx+0x80],0
    mov dword [rbx+0x320],0x10020
    mov dword [rbx+0x380],0
    call isolated_setup
%else
    mov qword [rel governed_kernel_pt+511*8],0
    invlpg [rbx]
%endif
    cmp qword [rel governed_user_pt+32],0
    jne timer_violation
    mov rdi,USER_INITIAL_RSP-0xff0
    mov ecx,512
    xor eax,eax
    rep stosq
    sc_zero_check
    sc_read 0xc0000080
    mov [rel sc_baseline],rax
    and eax,0xd01
    cmp eax,0xd00
    jne timer_violation
    sc_program 0xc0000081,0x0010000800000000,sc_armed+8
    lea rsi,[rel syscall_observe_lstar]
    sc_program 0xc0000082,rsi,sc_armed+16
    sc_program 0xc0000083,0,sc_armed+24
    sc_program 0xc0000084,0x47700,sc_armed+32
    mov rsi,[rel sc_baseline]
    or rsi,1
%ifdef KOZO_SC_SCE_DISABLED_UD
    ; The CPU, not LSTAR, must dispatch the disabled-SCE #UD.
    sc_read 0xc0000080
    mov [rel sc_armed],rax
%else
    sc_program 0xc0000080,rsi,sc_armed
%endif
    mov qword [rel sc_phase],1
    push qword USER_DATA_SELECTOR
    mov rax,USER_INITIAL_RSP
    push rax
    push qword 0xe97
    push qword USER_CODE_SELECTOR
    mov rax,__timer_canary_user_entry
    push rax
    mov rax,0x51ac000000000001
    mov rbx,0x51ac000000000002
    mov rcx,0x51ac000000000003
    mov rdx,0x51ac000000000004
    mov rbp,0x51ac000000000005
    mov rsi,0x51ac000000000006
    mov rdi,0x51ac000000000007
    mov r8,0x51ac000000000008
    mov r9,0x51ac000000000009
    mov r10,0x51ac00000000000a
    mov r11,0x51ac00000000000b
    mov r12,0x51ac00000000000c
    mov r13,0x51ac00000000000d
    mov r14,0x51ac00000000000e
    mov r15,0x51ac00000000000f
    iretq

syscall_observe_lstar:
syscall_lstar_entry:
    mov [rel sc_rsp],rsp
    lea rsp,[rel privilege_return_stack_top]
    pushfq
    pop qword [rel sc_live]
    mov [rel sc_entry+0],rax
    mov [rel sc_entry+8],rbx
    mov [rel sc_entry+16],rcx
    mov [rel sc_entry+24],rdx
    mov [rel sc_entry+32],rbp
    mov [rel sc_entry+40],rsi
    mov [rel sc_entry+48],rdi
    mov [rel sc_entry+56],r8
    mov [rel sc_entry+64],r9
    mov [rel sc_entry+72],r10
    mov [rel sc_entry+80],r11
    mov [rel sc_entry+88],r12
    mov [rel sc_entry+96],r13
    mov [rel sc_entry+104],r14
    mov [rel sc_entry+112],r15
%ifdef KOZO_ISOLATED_SYSCALL
    jmp owner_entry
%endif
    cmp qword [rel sc_live],2
    je .entry_flags
    cmp qword [rel sc_live],0x897
    jne timer_violation
.entry_flags:
    test qword [rel sc_live],0x47700
    jne timer_violation
    cmp qword [rel sc_phase],1
    jne timer_violation
    sc_zero_check
    lea rdi,[rel sc_entry]
    mov rax,0x51ac000000000001
    xor ecx,ecx
.check_seed:
    cmp ecx,2
    je .skip
    cmp ecx,10
    je .skip
    cmp [rdi+rcx*8],rax
    jne timer_violation
.skip:
    inc rax
    inc ecx
    cmp ecx,15
    jb .check_seed
    mov rax,[rel sc_entry+16]
    mov [rel sc_cand_rcx],rax
    mov rax,[rel sc_rsp]
    mov [rel sc_cand_rsp],rax
    mov rax,[rel sc_entry+80]
    mov [rel sc_cand_r11],rax
%ifdef KOZO_SC_NONCANONICAL_RCX
    mov rax,0x0000800000000000
    mov [rel sc_cand_rcx],rax
%endif
%ifdef KOZO_SC_RSP_OUT_OF_BOUNDS
    mov rax,0x400000004000
    mov [rel sc_cand_rsp],rax
%endif
%ifdef KOZO_SC_RSP_MISALIGNED
    mov rax,0x400000002ff8
    mov [rel sc_cand_rsp],rax
%endif
%ifdef KOZO_SC_UNSAFE_R11_IOPL
    mov qword [rel sc_cand_r11],0x3e97
%endif
    mov rcx,[rel sc_cand_rcx]
    mov rax,rcx
    shl rax,16
    sar rax,16
    cmp rax,rcx
    jne sc_reject_rcx
    mov rax,SC_RETURN
    cmp rcx,rax
    jne sc_reject_rcx
    cmp rcx,[rel sc_entry+16]
    jne sc_reject_rcx
    mov rax,[rel sc_cand_rsp]
    mov rdx,0x400000002000
    cmp rax,rdx
    jb sc_reject_rsp
    mov rdx,0x400000003000
    cmp rax,rdx
    jae sc_reject_rsp
    test al,15
    jnz sc_reject_align
    mov rdx,USER_INITIAL_RSP
    cmp rax,rdx
    jne sc_reject_rsp
    cmp rax,[rel sc_rsp]
    jne sc_reject_rsp
    mov r11,[rel sc_cand_r11]
    test r11,0x3000
    jnz sc_reject_r11
    cmp r11,0xe97
    jne sc_reject_r11
    cmp r11,[rel sc_entry+80]
    jne sc_reject_r11
    mov qword [rel sc_phase],2
    mov rax,[rel sc_entry+0]
    mov rbx,[rel sc_entry+8]
    mov rdx,[rel sc_entry+24]
    mov rbp,[rel sc_entry+32]
    mov rsi,[rel sc_entry+40]
    mov rdi,[rel sc_entry+48]
    mov r8,[rel sc_entry+56]
    mov r9,[rel sc_entry+64]
    mov r10,[rel sc_entry+72]
    mov r12,[rel sc_entry+88]
    mov r13,[rel sc_entry+96]
    mov r14,[rel sc_entry+104]
    mov r15,[rel sc_entry+112]
    mov rcx,[rel sc_cand_rcx]
    mov r11,[rel sc_cand_r11]
    mov rsp,[rel sc_cand_rsp]
    o64 sysret

syscall_observe_done:
    mov rax,[rsp]
    mov [rel sc_frame],rax
    mov rax,[rsp+8]
    mov [rel sc_frame+8],rax
    mov rax,[rsp+16]
    mov [rel sc_frame+16],rax
    mov rax,[rsp+24]
    mov [rel sc_frame+24],rax
    mov rax,[rsp+32]
    mov [rel sc_frame+32],rax
    cld
    lea rax,[rel privilege_return_stack_top-40]
%ifdef KOZO_ISOLATED_SYSCALL
    jmp owner_completion
%endif
    cmp rsp,rax
    jne timer_violation
    cmp qword [rel sc_phase],2
    jne timer_violation
    mov rax,__timer_canary_user_completed
    cmp [rsp],rax
    jne timer_violation
    cmp qword [rsp+8],USER_CODE_SELECTOR
    jne timer_violation
    mov rax,USER_INITIAL_RSP
    cmp [rsp+24],rax
    jne timer_violation
    cmp qword [rsp+32],USER_DATA_SELECTOR
    jne timer_violation
    cmp qword [rel sc_frame+16],0xe97
    je .flags
    cmp qword [rel sc_frame+16],0x10e97
    jne timer_violation
.flags:
    mov rsi,USER_INITIAL_RSP-136
    lea rdi,[rel sc_witness]
    mov ecx,17
    rep movsq
    lea rsi,[rel sc_entry]
    lea rdi,[rel sc_capture]
    mov ecx,15
    repe cmpsq
    jne timer_violation
    cmp qword [rel sc_pushfq],0xe97
    jne timer_violation
    mov rax,USER_INITIAL_RSP
    cmp [rel sc_witness],rax
    jne timer_violation
    mov rdi,USER_INITIAL_RSP-0xff0
    xor eax,eax
    mov ecx,(0xff0-136)/8
    repe scasq
    jne timer_violation
    mov rdi,USER_INITIAL_RSP
    mov ecx,2
    repe scasq
    jne timer_violation
    mov rdi,USER_INITIAL_RSP-0xff0
    mov ecx,512
    rep stosq
    sc_zero_check
    sc_program 0xc0000080,[rel sc_baseline],sc_closed
    sc_program 0xc0000081,0,sc_closed+8
    sc_program 0xc0000082,0,sc_closed+16
    sc_program 0xc0000083,0,sc_closed+24
    sc_program 0xc0000084,0,sc_closed+32
    mov qword [rel sc_phase],3
    lea rsi,[rel sc_ok]
    jmp timer_diagnostic

sc_reject_rcx:
    mov qword [rel sc_rejection],1
    lea rsi,[rel sc_bad_rcx]
    jmp sc_reject
sc_reject_rsp:
    mov qword [rel sc_rejection],2
    lea rsi,[rel sc_bad_rsp]
    jmp sc_reject
sc_reject_align:
    mov qword [rel sc_rejection],3
    lea rsi,[rel sc_bad_align]
    jmp sc_reject
sc_reject_r11:
    mov qword [rel sc_rejection],4
    lea rsi,[rel sc_bad_r11]
sc_reject:
    mov rbx,rsi
    lea rax,[rel privilege_return_stack_top]
    cmp rsp,rax
    jne timer_violation
    cld
    mov rdi,USER_INITIAL_RSP-0xff0
    xor eax,eax
    mov ecx,512
    rep stosq
    sc_zero_check
    sc_program 0xc0000080,[rel sc_baseline],sc_closed
    sc_program 0xc0000081,0,sc_closed+8
    sc_program 0xc0000082,0,sc_closed+16
    sc_program 0xc0000083,0,sc_closed+24
    sc_program 0xc0000084,0,sc_closed+32
    mov qword [rel sc_phase],4
    mov rsi,rbx
    jmp timer_diagnostic
%ifdef KOZO_SC_SCE_DISABLED_UD
syscall_ud_entry:
    mov r15,rsp
    lea rax,[rel privilege_return_stack_top-40]
    cmp r15,rax
    jne timer_violation
    sub rsp,8
    cld
    mov rax,SC_RETURN
    sub rax,2
    cmp [r15],rax
    jne timer_violation
    cmp qword [r15+8],USER_CODE_SELECTOR
    jne timer_violation
    cmp qword [r15+32],USER_DATA_SELECTOR
    jne timer_violation
    sc_read 0xc0000080
    cmp rax,[rel sc_baseline]
    jne timer_violation
    mov rsi,r15
    lea rdi,[rel sc_ud_frame]
    mov ecx,5
    rep movsq
    mov qword [rel sc_rejection],5
    sc_program 0xc0000081,0,sc_closed+8
    sc_program 0xc0000082,0,sc_closed+16
    sc_program 0xc0000083,0,sc_closed+24
    sc_program 0xc0000084,0,sc_closed+32
    sc_program 0xc0000080,[rel sc_baseline],sc_closed
    mov ebx,0
    jmp reject_user_exception
%endif
