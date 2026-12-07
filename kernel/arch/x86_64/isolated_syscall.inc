; Only the isolated-syscall fixture links this single-CPU coordinator.
section .user_timer_canary
owner_spin: jmp short owner_spin
%ifdef KOZO_OWNED_SERVICE
service_entry_b:
%ifdef KOZO_SVC_INVALID_OPERAND_NO_COPYOUT
    service_request 65536,0x624b
%else
    service_request 1729,0x624b
%endif
syscall_site_b:
%endif
owner_b_call: syscall
owner_b_ret:
%ifdef KOZO_OWNED_SERVICE
return_rip_b:
%endif
    mov [rsp-128],rax
    mov [rsp-120],rbx
    mov [rsp-112],rcx
    mov [rsp-104],rdx
    mov [rsp-96],rbp
    mov [rsp-88],rsi
    mov [rsp-80],rdi
    mov [rsp-72],r8
    mov [rsp-64],r9
    mov [rsp-56],r10
    mov [rsp-48],r11
    mov [rsp-40],r12
    mov [rsp-32],r13
    mov [rsp-24],r14
    mov [rsp-16],r15
    mov [rsp-136],rsp
    pushfq
    lea rsp,[rsp+8]
%ifdef KOZO_OWNED_SERVICE
    service_consume
%endif
    int KOZO_PRIVILEGE_RETURN_VECTOR
owner_b_done: ud2
%define U(label) (__timer_canary_user_entry + (label - timer_canary_entry))
section .rodata
owner_sites: dq SC_RETURN,U(owner_b_ret)
owner_done_sites: dq __timer_canary_user_completed,U(owner_b_done)
owner_seeds: dq 0xe97,0x246
owner_ok: db 'KOZO_ISOLATED_SYSCALL_CLOSED',10,0
owner_bad_rip: db 'REJECT_WRONG_CTX_RIP',10,0
owner_bad_flags: db 'REJECT_WRONG_CTX_R11',10,0
owner_bad_root: db 'REJECT_WRONG_LIVE_CR3',10,0
owner_bad_ud: db 'REJECT_PREMATURE_MSR_TEARDOWN_UD',10,0
section .bss
alignb 8
owner_ctx: resq 1
owner_counts: resq 2
owner_entries: resq 30
owner_live: resq 2
owner_candidates: resq 8 ; root, RIP, RSP, R11
owner_captures: resq 34
owner_frames: resq 10
owner_tick_frame: resq 5
owner_checks: resq 8 ; entry, pre-return, completion x2; tick A; final A
owner_pending: resq 1
owner_pending_flags: resq 1
owner_ud_fault_verified: resq 1
owner_ud_teardown_verified: resq 1
owner_ud_frame: resq 5
section .text
; r12 = trusted context index; rcx = witness index.
owner_root:
    lea rdi,[rel isolated_roots]
    mov rax,cr3
    test rax,0xfff
    jnz timer_violation
    cmp rax,[rdi+8*r12]
    jne timer_violation
    lea rdi,[rel owner_checks]
    mov [rdi+8*rcx],rax
    ret

owner_entry:
    cld
    mov r12,[rel owner_ctx]
    cmp r12,1
    ja timer_violation
    lea rcx,[r12+2*r12]
    lea rax,[rcx+1]
    cmp [rel sc_phase],rax
    jne timer_violation
    call owner_root
    lea rdi,[rel owner_counts]
    cmp qword [rdi+8*r12],0
    jne timer_violation
    inc qword [rdi+8*r12]
    sc_zero_check
    test r12,r12
    jz .save
    call owner_verify_a_shadow
.save:
    imul rax,r12,120
    lea rdi,[rel owner_entries]
    add rdi,rax
    mov rbp,rdi
    lea rsi,[rel sc_entry]
    mov ecx,15
    rep movsq
    mov rax,[rel sc_live]
    lea rdi,[rel owner_live]
    mov [rdi+8*r12],rax
    test eax,0x47700
    jnz timer_violation
    cmp rax,2
    je .flags_ok
    lea rdi,[rel owner_seeds]
    mov rdx,[rdi+8*r12]
    and rdx,~0x47700
    cmp rax,rdx
    jne timer_violation
.flags_ok:
%ifdef KOZO_OWNED_SERVICE
    call service_transaction
%endif
    lea rbx,[rel owner_candidates]
    imul rax,r12,32
    add rbx,rax
    mov rax,cr3
    mov [rbx],rax
    mov rax,[rbp+16]
    mov [rbx+8],rax
    mov rax,[rel sc_rsp]
    mov [rbx+16],rax
    mov rax,[rbp+80]
    mov [rbx+24],rax
    test r12,r12
    jz .validate
%ifdef KOZO_OWNER_WRONG_CTX_RETURN_RECORD
    lea rsi,[rel owner_candidates+8]
    lea rdi,[rbx+8]
    mov ecx,3
    rep movsq
%elifdef KOZO_OWNER_WRONG_CTX_R11_SEED
    mov rax,[rel owner_candidates+24]
    mov [rbx+24],rax
%elifdef KOZO_OWNER_WRONG_CTX_LIVE_CR3_AT_SYSRET
    mov rax,[rel isolated_roots]
    call isolated_load
%endif
.validate:
    lea rcx,[1+r12+2*r12]
    mov rax,cr3
    lea rdi,[rel owner_checks]
    mov [rdi+8*rcx],rax
    lea rdi,[rel isolated_roots]
    cmp rax,[rdi+8*r12]
    jne .wrong_root
    cmp [rbx],rax
    jne timer_violation
    mov rax,[rbx+8]
    shl rax,16
    sar rax,16
    cmp rax,[rbx+8]
    jne .wrong_rip
    lea rdi,[rel owner_sites]
    mov rax,[rdi+8*r12]
    cmp [rbx+8],rax
    jne .wrong_rip
    mov rdx,[rbx+16]
    mov rax,USER_INITIAL_RSP-0xff0
    cmp rdx,rax
    jb timer_violation
    add rax,4096
    cmp rdx,rax
    jae timer_violation
    test dl,15
    jnz timer_violation
    mov rax,USER_INITIAL_RSP
    cmp [rbx+16],rax
    jne timer_violation
    test qword [rbx+24],0x3000
    jnz .wrong_flags
    lea rdi,[rel owner_seeds]
    mov rax,[rdi+8*r12]
    cmp [rbx+24],rax
    jne .wrong_flags
%ifndef KOZO_OWNER_ISOLATED_ROUNDTRIP
    test r12,r12
    jnz timer_violation
%endif
    inc qword [rel sc_phase]
    mov rcx,[rbx+8]
    mov r11,[rbx+24]
    mov rax,[rbp+0]
    mov rdx,[rbp+24]
    mov rsi,[rbp+40]
    mov rdi,[rbp+48]
    mov r8,[rbp+56]
    mov r9,[rbp+64]
    mov r10,[rbp+72]
    mov r12,[rbp+88]
    mov r13,[rbp+96]
    mov r14,[rbp+104]
    mov r15,[rbp+112]
    ; Both candidates have already matched this fixed, canonical RSP.
    mov rbx,[rbp+8]
    mov rbp,[rbp+32]
    mov rsp,[rel sc_rsp]
    o64 sysret
.wrong_root:
    lea rsi,[rel owner_bad_root]
    jmp .reject
.wrong_rip:
    lea rsi,[rel owner_bad_rip]
    jmp .reject
.wrong_flags:
    lea rsi,[rel owner_bad_flags]
.reject:
    lea rax,[rel privilege_return_stack_top]
    cmp rsp,rax
    jne timer_violation
    mov rbx,rsi
    call owner_clear_msrs
    mov rsi,rbx
    jmp timer_diagnostic

owner_verify_a_shadow:
    mov rax,USER_INITIAL_RSP
    cmp [rel owner_captures],rax
    jne timer_violation
    cmp qword [rel owner_captures+128],0xe97
    jne timer_violation
    lea rsi,[rel owner_entries]
    lea rdi,[rel owner_captures+8]
    mov ecx,15
    repe cmpsq
    jne timer_violation
    ret

owner_margins:
    xor eax,eax
    mov rdi,USER_INITIAL_RSP-0xff0
    mov ecx,0xf68/8
    repe scasq
    jne timer_violation
    mov rdi,USER_INITIAL_RSP
    mov ecx,2
    repe scasq
    jne timer_violation
    ret

owner_completion:
    cmp rsp,rax
    jne timer_violation
    mov r12,[rel owner_ctx]
    cmp r12,1
    ja timer_violation
    lea rcx,[2+r12+2*r12]
    cmp [rel sc_phase],rcx
    jne timer_violation
    call owner_root
    lea rdi,[rel owner_done_sites]
    mov rax,[rdi+8*r12]
    cmp [rsp],rax
    jne timer_violation
    cmp qword [rsp+8],USER_CODE_SELECTOR
    jne timer_violation
    cmp qword [rsp+32],USER_DATA_SELECTOR
    jne timer_violation
    mov rax,USER_INITIAL_RSP
    cmp [rsp+24],rax
    jne timer_violation
    lea rdi,[rel owner_seeds]
    mov rax,[rsp+16]
    and rax,~0x10000
    cmp rax,[rdi+8*r12]
    jne timer_violation
    imul rax,r12,40
    lea rdi,[rel owner_frames]
    add rdi,rax
    mov rsi,rsp
    mov ecx,5
    rep movsq
    imul rax,r12,136
    lea rdi,[rel owner_captures]
    add rdi,rax
    mov rbp,rdi
    mov rsi,USER_INITIAL_RSP-136
    mov ecx,17
    rep movsq
    mov rax,USER_INITIAL_RSP
    cmp [rbp],rax
    jne timer_violation
    lea rdi,[rel owner_seeds]
    mov rax,[rdi+8*r12]
    cmp [rbp+128],rax
    jne timer_violation
    imul rax,r12,120
    lea rsi,[rel owner_entries]
    add rsi,rax
    lea rdi,[rbp+8]
    mov ecx,15
    repe cmpsq
    jne timer_violation
    call owner_margins
%ifdef KOZO_OWNED_SERVICE
    call service_audit
%endif
    test r12,r12
    jnz owner_finish
%ifdef KOZO_OWNER_PREMATURE_MSR_TEARDOWN_UD
    call owner_clear_msrs
%endif
    mov qword [rel sc_phase],3
    mov rbx,0xffffffff803ff000
    test dword [rbx+0x210],1
    jnz timer_violation
    mov dword [rbx+0x3e0],3
    mov dword [rbx+0x320],0x20
    mov dword [rbx+0x380],0x400
    mov ecx,1000000
.poll:
    mov eax,[rbx+0x210]
    test al,1
    jnz .pending
    pause
    loop .poll
    jmp timer_violation
.pending:
    mov [rel owner_pending],rax
    pushfq
    pop qword [rel owner_pending_flags]
    test qword [rel owner_pending_flags],0x200
    jnz timer_violation
    mov rax,U(owner_spin)
    mov [rsp],rax
    mov qword [rsp+16],0xe97
    ; Do not expose supervisor scratch at the CPL3 boundary.
    xor rax,rax
    xor rbx,rbx
    xor rcx,rcx
    xor rdx,rdx
    xor rbp,rbp
    xor rsi,rsi
    xor rdi,rdi
    xor r8,r8
    xor r9,r9
    xor r10,r10
    xor r11,r11
    xor r12,r12
    xor r13,r13
    xor r14,r14
    xor r15,r15
    iretq

owner_tick:
    lea rax,[rel privilege_return_stack_top-40]
    cmp rsp,rax
    jne timer_violation
%assign i 0
%rep 5
    mov rax,[rsp+8*i]
    mov [rel owner_tick_frame+8*i],rax
%assign i i+1
%endrep
    cld
    cmp qword [rel sc_phase],3
    jne timer_violation
    xor r12d,r12d
    mov ecx,6
    call owner_root
    mov rax,U(owner_spin)
    cmp [rsp],rax
    jne timer_violation
    cmp qword [rsp+8],USER_CODE_SELECTOR
    jne timer_violation
    cmp qword [rsp+32],USER_DATA_SELECTOR
    jne timer_violation
    mov rax,USER_INITIAL_RSP
    cmp [rsp+24],rax
    jne timer_violation
    mov rax,[rsp+16]
    and rax,~0x10000
    cmp rax,0xe97
    jne timer_violation
    mov rbx,0xffffffff803ff000
    test dword [rbx+0x110],1
    jz timer_violation
    test dword [rbx+0x210],1
    jnz timer_violation
    mov dword [rbx+0x320],0x10020
    mov dword [rbx+0x380],0
    cmp dword [rbx+0x320],0x10020
    jne timer_violation
    cmp dword [rbx+0x380],0
    jne timer_violation
    mov dword [rbx+0xb0],0
    test dword [rbx+0x110],1
    jnz timer_violation
    mov rax,[rel isolated_roots+8]
    call isolated_load
    mov qword [rel owner_ctx],1
    mov qword [rel sc_phase],4
%ifdef KOZO_OWNED_SERVICE
    mov rax,U(service_entry_b)
%else
    mov rax,U(owner_b_call)
%endif
    mov [rsp],rax
    mov qword [rsp+16],0x246
    mov rax,0x624b000000000001
    mov rbx,0x624b000000000002
    mov rcx,0x624b000000000003
    mov rdx,0x624b000000000004
    mov rbp,0x624b000000000005
    mov rsi,0x624b000000000006
    mov rdi,0x624b000000000007
    mov r8,0x624b000000000008
    mov r9,0x624b000000000009
    mov r10,0x624b00000000000a
    mov r11,0x624b00000000000b
    mov r12,0x624b00000000000c
    mov r13,0x624b00000000000d
    mov r14,0x624b00000000000e
    mov r15,0x624b00000000000f
    iretq

owner_finish:
    mov rax,[rel isolated_roots]
    call isolated_load
    xor r12d,r12d
    mov ecx,7
    call owner_root
    call owner_verify_a_shadow
    mov rsi,USER_INITIAL_RSP-136
    lea rdi,[rel owner_captures]
    mov ecx,17
    repe cmpsq
    jne timer_violation
    call owner_margins
%ifdef KOZO_OWNED_SERVICE
    call service_audit
%endif
    call owner_clear_msrs
    mov qword [rel sc_phase],6
    lea rsi,[rel owner_ok]
    jmp timer_diagnostic
owner_clear_msrs:
    sc_program 0xc0000080,[rel sc_baseline],sc_closed
    sc_program 0xc0000081,0,sc_closed+8
    sc_program 0xc0000082,0,sc_closed+16
    sc_program 0xc0000083,0,sc_closed+24
    sc_program 0xc0000084,0,sc_closed+32
    ret
%ifdef KOZO_OWNER_PREMATURE_MSR_TEARDOWN_UD
owner_ud:
    cld
    lea rax,[rel privilege_return_stack_top-40]
    cmp rsp,rax
    jne timer_violation
    mov rsi,rsp
    lea rdi,[rel owner_ud_frame]
    mov ecx,5
    rep movsq
    cmp qword [rel owner_ctx],1
    jne timer_violation
    cmp qword [rel sc_phase],4
    jne timer_violation
    cmp qword [rel owner_counts+8],0
    jne timer_violation
    mov rax,cr3
    cmp rax,[rel isolated_roots+8]
    jne timer_violation
    mov rax,U(owner_b_call)
    cmp [rsp],rax
    jne timer_violation
    cmp qword [rsp+8],USER_CODE_SELECTOR
    jne timer_violation
    mov rax,USER_INITIAL_RSP
    cmp [rsp+24],rax
    jne timer_violation
    cmp qword [rsp+32],USER_DATA_SELECTOR
    jne timer_violation
    sc_read 0xc0000080
    test eax,1
    jnz timer_violation
    mov qword [rel owner_ud_fault_verified],1
    sc_zero_check
    mov rax,[rel isolated_roots]
    call isolated_load
    call owner_verify_a_shadow
    mov rsi,USER_INITIAL_RSP-136
    lea rdi,[rel owner_captures]
    mov ecx,17
    repe cmpsq
    jne timer_violation
    call owner_margins
    sc_read 0xc0000080
    cmp rax,[rel sc_baseline]
    jne timer_violation
%assign msr 0xc0000081
%rep 4
    sc_read msr
    test rax,rax
    jnz timer_violation
%assign msr msr+1
%endrep
    mov qword [rel owner_ud_teardown_verified],1
    lea rsi,[rel owner_bad_ud]
    jmp timer_diagnostic
%endif
