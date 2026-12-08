; Layer C runtime wiring for ADR 0033 Phase 1 observation.
; Included at the bottom of phase1_client_cr3.inc only when KOZO_PHASE1_LIFECYCLE is defined.

%define P1C_OWNER               0x0000000050314301
%define P1C_WITNESS_VA          0xffffffff803fe008
%define P1C_EXCH_RESP_VA        0xffffffff803fe080
%define P1C_SENTINEL            0xa5a55a5aa5a55a5a

%define P1C_CLIENT_CODE_VA      0x0000400000000000
%define P1C_CLIENT_SVC_RET_RIP  0x0000400000000010
%define P1C_CLIENT_EXIT_RET_RIP 0x0000400000000018
%define P1C_CLIENT_FAULT_RIP    0x000040000000001a
%define P1C_CLIENT_STACK_LO     0x0000400000003000
%define P1C_CLIENT_STACK_RET_HI 0x0000400000003ff8
%define P1C_CLIENT_GUARD_VA     0x0000400000004000

%define P1C_SRC_CLIENT          0
%define P1C_SRC_CONTROL         1
%define P1C_SRC_POST_REVOKE     2

%define P1C_RC_OK               0
%define P1C_RC_REVOKED          1
%define P1C_RC_BAD_OPERAND      2

global p1c_run_lifecycle_asm
global p1c_emit_continuation_asm
global p1c_odin_receipt
extern phase1_odin_service_eval

section .p1c_data nobits alloc noexec write align=4096
alignb 8
p1c_odin_receipt:   resq 6
p1_pa_code:         resq 1
p1_pa_priv:         resq 1
p1_pa_exch:         resq 1
p1_pa_stack:        resq 1
p1_grant_state:     resq 1   ; 0=NONE, 1=ACTIVE, 2=REVOKED
p1_hw_saved:        resq 1
p1_grant_owner:     resq 1
p1_grant_gen:       resq 1
p1_grant_calls:     resq 1
p1_witness_done:    resq 1
p1_odin_calls:      resq 1
p1_copyout_count:   resq 1
p1_req_shadow:      resq 4   ; op, seq, operand, reserved
p1_resp_shadow:     resq 4   ; status, seq, value, reserved
p1_odin_out_val:    resq 1
%ifdef P1C_POST_ODIN_DOWNGRADE
p1_injected_before: resq 1
p1_injected_after:  resq 1
p1_response_before: resq 4
p1_injected:        resq 1
%endif
p1_term_kind:       resq 1   ; 0=EXITED, 1=FAULTED, 2=CONTROL_DONE
p1_term_code:       resq 1
p1_term_vec:        resq 1
p1_term_ec:         resq 1
p1_term_cr2:        resq 1
p1_term_rip:        resq 1
p1_pf_scratch_rcx:  resq 1
p1_pf_scratch_rdx:  resq 1

section .p1c_rodata progbits alloc noexec nowrite align=4096
p1s_launch:     db 'KOZO_P1C_LAUNCH source=',0
p1s_gate:       db 'KOZO_P1C_GATE source=',0
p1s_witness:    db 'KOZO_P1C_WITNESS trigger=',0
p1s_negsent:    db 'KOZO_P1C_NEG_SENTINEL probe=',0
p1s_term:       db 'KOZO_P1C_TERM kind=',0
p1s_teardown:   db 'KOZO_P1C_TEARDOWN grant_state=REVOKED user_leaves_or=',0
p1s_cont:       db 'KOZO_P1C_CONTINUATION fn=complete_phase1_client_lifecycle count=',0

p1s_src_cli:    db 'CPL3_RUST_CLIENT',0
p1s_src_ctl:    db 'SUPERVISOR_GATE_CONTROL',0
p1s_src_rev:    db 'POST_REVOKE_GATE_PROBE',0

p1s_rc_ok:      db 'OK',0
p1s_rc_rev:     db 'REJECT_REVOKED_GRANT',0
p1s_rc_bad:     db 'REJECT_INVALID_OPERAND',0

p1s_tr_call2:   db 'CALL2_SYSCALL',0
p1s_tr_exit:    db 'EXIT_SYSCALL',0
p1s_tr_pf:      db 'PF_FAULT',0

p1s_tk_exit:    db 'EXITED',0
p1s_tk_fault:   db 'FAULTED',0
p1s_tk_ctl:     db 'CONTROL_DONE',0

p1s_n1:         db 'N1',0
p1s_n2:         db 'N2',0

p1s_k_gen1_own: db ' gen=1 owner=',0
p1s_k_seed:     db ' seed=',0
p1s_k_salt:     db ' salt=',0
p1s_k_mode:     db ' mode=',0
p1s_k_cr3:      db ' cr3=',0
p1s_k_priv:     db ' priv_pa=',0

p1s_k_owner:    db ' owner=',0
p1s_k_gen:      db ' gen=',0
p1s_k_op:       db ' op=',0
p1s_k_seq:      db ' seq=',0
p1s_k_operand:  db ' operand=',0
p1s_k_res:      db ' reserved=',0
p1s_k_rc:       db ' rc=',0
p1s_k_resp:     db ' resp=',0
p1s_k_odin:     db ' odin_calls=',0
p1s_k_copy:     db ' copyout=',0

p1s_k_wp_ava:   db ' cr0_wp=1 aperture_va=0xffffffff803fe008 pte=',0
p1s_k_pstate:   db ' priv_state_after_1=',0
p1s_k_unmap:    db ' unmapped_pte=',0

p1s_k_before:   db ' before=',0
p1s_k_after:    db ' after=',0

p1s_k_code:     db ' code=',0
p1s_k_vec:      db ' vector=',0
p1s_k_ec:       db ' ec=',0
p1s_k_cr2:      db ' cr2=',0
p1s_k_rip:      db ' rip=',0
p1s_k_icr3:     db ' incoming_cr3=',0

p1s_k_sqw:      db ' scrub_qwords=',0
p1s_k_sor:      db ' scrub_or=',0
p1s_k_apte:     db ' aperture_pte=',0
p1s_k_shor:     db ' shadow_or=',0
p1s_k_idt:      db ' idt14_restored=',0
p1s_k_msr:      db ' msrs_restored=',0

p1s_k_src:      db ' source=',0
p1s_k_term:     db ' term=',0
p1s_k_sver:     db ' scrub_verified=',0
p1s_k_rprb:     db ' revoked_probe=REJECT_REVOKED_GRANT',0

section .p1c_text progbits alloc exec nowrite align=4096

; --- Low-level non-newline lowercase COM1 formatters ---
p1c_put_byte:
    push rdx
    mov ah, al
    mov dx, 0x3fd
.wait:
    in al, dx
    test al, 0x20
    jz .wait
    mov dx, 0x3f8
    mov al, ah
    out dx, al
    pop rdx
    ret

p1c_put_nl:
    mov al, 10
    jmp p1c_put_byte

p1c_put_cstr:
    push rsi
    push rax
.loop:
    lodsb
    test al, al
    jz .done
    call p1c_put_byte
    jmp .loop
.done:
    pop rax
    pop rsi
    ret

p1c_put_0x:
    mov al, '0'
    call p1c_put_byte
    mov al, 'x'
    jmp p1c_put_byte

p1c_put_nibble:
    and al, 0x0f
    cmp al, 10
    jb .dec
    add al, 'a' - 10
    jmp p1c_put_byte
.dec:
    add al, '0'
    jmp p1c_put_byte

; rdi = u64 -> 0x + 16 lowercase hex digits
p1c_put_hex64:
    push rbx
    push rcx
    mov rbx, rdi
    call p1c_put_0x
    mov ecx, 60
.loop:
    mov rax, rbx
    shr rax, cl
    call p1c_put_nibble
    sub ecx, 4
    jns .loop
    pop rcx
    pop rbx
    ret

; rdi = byte -> 0x + 2 lowercase hex digits
p1c_put_hex_byte:
    push rbx
    mov rbx, rdi
    call p1c_put_0x
    mov rax, rbx
    shr eax, 4
    call p1c_put_nibble
    mov rax, rbx
    call p1c_put_nibble
    pop rbx
    ret

; rdi = u64 -> 0x0 or minimal lowercase hex without leading zeros
p1c_put_hex_min:
    push rbx
    push rcx
    mov rbx, rdi
    call p1c_put_0x
    test rbx, rbx
    jnz .non_zero
    mov al, '0'
    call p1c_put_byte
    jmp .out
.non_zero:
    mov ecx, 60
.skip:
    mov rax, rbx
    shr rax, cl
    and eax, 0x0f
    jnz .emit
    sub ecx, 4
    jg .skip
.emit:
    mov rax, rbx
    shr rax, cl
    call p1c_put_nibble
    sub ecx, 4
    jns .emit
.out:
    pop rcx
    pop rbx
    ret

; rdi = u64 -> base-10 unsigned decimal
p1c_put_dec:
    push rbx
    push rcx
    push rdx
    sub rsp, 32
    mov rax, rdi
    xor ecx, ecx
    mov ebx, 10
    test rax, rax
    jnz .div_loop
    mov al, '0'
    call p1c_put_byte
    jmp .done
.div_loop:
    xor edx, edx
    div rbx
    add dl, '0'
    mov [rsp + rcx], dl
    inc ecx
    test rax, rax
    jnz .div_loop
.print_loop:
    dec ecx
    mov al, [rsp + rcx]
    call p1c_put_byte
    test ecx, ecx
    jnz .print_loop
.done:
    add rsp, 32
    pop rdx
    pop rcx
    pop rbx
    ret

p1c_put_src_name:
    cmp rdi, P1C_SRC_CLIENT
    je .cli
    cmp rdi, P1C_SRC_CONTROL
    je .ctl
    lea rsi, [rel p1s_src_rev]
    jmp p1c_put_cstr
.cli:
    lea rsi, [rel p1s_src_cli]
    jmp p1c_put_cstr
.ctl:
    lea rsi, [rel p1s_src_ctl]
    jmp p1c_put_cstr

p1c_put_term_name:
    cmp rdi, 0
    je .ex
    cmp rdi, 1
    je .fl
    lea rsi, [rel p1s_tk_ctl]
    jmp p1c_put_cstr
.ex:
    lea rsi, [rel p1s_tk_exit]
    jmp p1c_put_cstr
.fl:
    lea rsi, [rel p1s_tk_fault]
    jmp p1c_put_cstr

; void p1c_emit_continuation_asm(receipt: ^Phase1_Receipt [rdi], cont_count: u64 [rsi])
p1c_emit_continuation_asm:
    push rbx
    push r12
    mov rbx, rdi
    mov r12, rsi
    lea rsi, [rel p1s_cont]
    call p1c_put_cstr
    mov rdi, r12
    call p1c_put_dec
    lea rsi, [rel p1s_k_src]
    call p1c_put_cstr
    mov rdi, [rbx + 0]
    call p1c_put_src_name
    lea rsi, [rel p1s_k_term]
    call p1c_put_cstr
    mov rdi, [rbx + 8]
    call p1c_put_term_name
    lea rsi, [rel p1s_k_odin]
    call p1c_put_cstr
    mov rdi, [rbx + 16]
    call p1c_put_dec
    lea rsi, [rel p1s_k_copy]
    call p1c_put_cstr
    mov rdi, [rbx + 24]
    call p1c_put_dec
    lea rsi, [rel p1s_k_sver]
    call p1c_put_cstr
    mov rdi, [rbx + 32]
    call p1c_put_dec
    lea rsi, [rel p1s_k_rprb]
    call p1c_put_cstr
    call p1c_put_nl
    pop r12
    pop rbx
    ret

; --- Zero both 32-byte request/response shadows & Odin out slot ---
p1c_zero_shadows:
    xor eax, eax
    mov [rel p1_req_shadow + 0], rax
    mov [rel p1_req_shadow + 8], rax
    mov [rel p1_req_shadow + 16], rax
    mov [rel p1_req_shadow + 24], rax
    mov [rel p1_resp_shadow + 0], rax
    mov [rel p1_resp_shadow + 8], rax
    mov [rel p1_resp_shadow + 16], rax
    mov [rel p1_resp_shadow + 24], rax
    mov [rel p1_odin_out_val], rax
    ret

; esi=1 requires writable leaf. Return the freshly walked exchange PA
; in RAX, or zero on any root, chain, permission, or owner mismatch.
p1c_walk_exchange:
    mov r11d, esi
    lea rdi, [rel p1_client_pml4]
    call physical_for_kernel_virtual
    cmp rax, [rel p1_client_root]
    jne .reject
%macro p1c_chain_entry 3
    lea rdi, [rel %3]
    call physical_for_kernel_virtual
    or rax, P1_USER
    mov rdx, [rel %1 + %2*8]
    and rdx, ~0x60
    cmp rdx, rax
    jne p1c_walk_exchange.reject
%endmacro
    p1c_chain_entry p1_client_pml4, 128, p1_user_pdpt
    p1c_chain_entry p1_user_pdpt, 0, p1_user_pd
    p1c_chain_entry p1_user_pd, 0, p1_user_pt
    mov rdx, [rel p1_user_pt + 2*8]
    mov rax, PTE_ADDRESS_MASK
    mov rcx, rdx
    and rcx, rax
    test rcx, rcx
    jz .reject
    cmp rcx, [rel p1_pa_exch]
    jne .reject
    mov r8, PTE_ADDRESS_MASK | 0x60 | PTE_WRITABLE
    not r8
    and rdx, r8
    mov rax, PTE_PRESENT | PTE_USER | PTE_NX
    cmp rdx, rax
    jne .reject
    test r11d, r11d
    jz .ok
    test qword [rel p1_user_pt + 2*8], PTE_WRITABLE
    jz .reject
.ok:
    mov rax, rcx
    ret
.reject:
    xor eax, eax
    ret

; --- Read-only witness capture at 0xffffffff803fe008 (rdi = trigger 0..2) ---
; Returns eax = 0 on success, 1 on failure.
p1c_capture_witness:
    push rbx
    push r12
    push r13
    push r14
    mov rbx, rdi
    mov rax, cr0
    test eax, 0x10000
    jz .fail
    mov rdi, [rel p1_pa_priv]
    call p1_aperture_map_ro
    test eax, eax
    jnz .fail
    ; Snapshot installed PTE before dereferencing so hardware PTE.A (0x20) is unset.
    mov r12, [rel governed_kernel_pt + 510*8]
    mov rax, P1C_WITNESS_VA
    mov r13, [rax]
    call p1_aperture_unmap
    test eax, eax
    jnz .fail
    mov r14, [rel governed_kernel_pt + 510*8]
    test r14, r14
    jnz .fail
    mov qword [rel p1_witness_done], 1

    lea rsi, [rel p1s_witness]
    call p1c_put_cstr
    cmp rbx, 0
    je .t0
    cmp rbx, 1
    je .t1
    lea rsi, [rel p1s_tr_pf]
    jmp .t_emit
.t0:
    lea rsi, [rel p1s_tr_call2]
    jmp .t_emit
.t1:
    lea rsi, [rel p1s_tr_exit]
.t_emit:
    call p1c_put_cstr
    lea rsi, [rel p1s_k_wp_ava]
    call p1c_put_cstr
    mov rdi, r12
    call p1c_put_hex64
    lea rsi, [rel p1s_k_pstate]
    call p1c_put_cstr
    mov rdi, r13
    call p1c_put_hex64
    lea rsi, [rel p1s_k_unmap]
    call p1c_put_cstr
    mov rdi, r14
    call p1c_put_hex64
    call p1c_put_nl
    xor eax, eax
    jmp .out
.fail:
    call p1_aperture_unmap
    mov eax, 1
.out:
    pop r14
    pop r13
    pop r12
    pop rbx
    ret

; --- Shared service gate, Odin evaluation, and PA_exch+0x80 copy-out ---
; Inputs: rdi = source_id (0..2), rsi = owner, rdx = gen; request in p1_req_shadow.
; Returns: eax = P1C_RC_OK (0), P1C_RC_REVOKED (1), P1C_RC_BAD_OPERAND (2), or -1 on fatal error.
p1_service_dispatch_and_copyout:
    push rbx
    push r12
    push r13
    push r14
    push r15
    mov r12, rdi   ; source_id
    mov r13, rsi   ; presented owner
    mov r14, rdx   ; presented gen

    xor eax, eax
    mov [rel p1_resp_shadow + 0], rax
    mov [rel p1_resp_shadow + 8], rax
    mov [rel p1_resp_shadow + 16], rax
    mov [rel p1_resp_shadow + 24], rax
    mov [rel p1_odin_out_val], rax
    xor r15d, r15d ; response value for GATE log

    ; 1. Single live capability grant check
    cmp qword [rel p1_grant_state], 1
    jne .revoked
    cmp [rel p1_grant_owner], r13
    jne .revoked
    cmp [rel p1_grant_gen], r14
    jne .revoked

    ; Validate the owned exchange span before admitting the request.
    xor esi, esi
    call p1c_walk_exchange
    test rax, rax
    jz .fatal

    ; 3. Fail-closed ADR 0033 per-call operand allowlist
    cmp qword [rel p1_req_shadow + 24], 0
    jne .bad_operand
    mov rax, [rel p1_grant_calls]
    cmp rax, 0
    je .check_call1
    cmp rax, 1
    je .check_call2
    jmp .bad_operand

.check_call1:
    cmp qword [rel p1_req_shadow + 0], 1
    jne .bad_operand
    cmp qword [rel p1_req_shadow + 8], 1
    jne .bad_operand
    mov rax, [rel p1_req_shadow + 16]
    mov edx, 0x10203040
    cmp rax, rdx
    je .admitted
    mov edx, 0x20406080
    cmp rax, rdx
    je .admitted
    jmp .bad_operand

.check_call2:
    cmp qword [rel p1_req_shadow + 0], 2
    jne .bad_operand
    cmp qword [rel p1_req_shadow + 8], 2
    jne .bad_operand
    mov rax, [rel p1_req_shadow + 16]
    mov edx, 0x20426e8c
    cmp rax, rdx
    je .admitted
    mov edx, 0x4082cd0c
    cmp rax, rdx
    je .admitted
    mov edx, 0x20436e8a
    cmp rax, rdx
    je .admitted
    jmp .bad_operand

.admitted:
    ; 4. Odin service evaluation (SysV C ABI)
    mov rdi, [rel p1_req_shadow + 0]
    mov rsi, [rel p1_req_shadow + 8]
    mov rdx, [rel p1_req_shadow + 16]
    mov rcx, P1C_SALT
    lea r8, [rel p1_odin_out_val]
    call phase1_odin_service_eval
    test eax, eax
    jnz .fatal

    inc qword [rel p1_odin_calls]
%ifdef P1C_POST_ODIN_DOWNGRADE
    cmp qword [rel p1_grant_calls], 0
    jne .fatal
    ; Capture the untouched response bytes, then revoke write permission
    ; at the exact callback seam before the fresh client-root walk.
    mov rdi, [rel p1_pa_exch]
    call p1_aperture_map_ro
    test eax, eax
    jnz .fatal
    mov rdx, P1C_EXCH_RESP_VA
    lea r9, [rel p1_response_before]
%assign p1c_offset 0
%rep 4
    mov rax, [rdx + p1c_offset]
    mov [r9 + p1c_offset], rax
%assign p1c_offset p1c_offset+8
%endrep
    call p1_aperture_unmap
    test eax, eax
    jnz .fatal
    mov rax, [rel p1_user_pt + 2*8]
    mov [rel p1_injected_before], rax
    and rax, ~PTE_WRITABLE
    mov [rel p1_user_pt + 2*8], rax
    mov [rel p1_injected_after], rax
    mov qword [rel p1_injected], 1
%endif
    ; A mutation after Odin may not redirect or downgrade copy-out.
    mov esi, 1
    call p1c_walk_exchange
    test rax, rax
    jz .fatal
    mov r9, rax
    mov r15, [rel p1_odin_out_val]
    mov qword [rel p1_resp_shadow + 0], 0
    mov rax, [rel p1_req_shadow + 8]
    mov [rel p1_resp_shadow + 8], rax
    mov [rel p1_resp_shadow + 16], r15
    mov qword [rel p1_resp_shadow + 24], 0

    ; 5. Copy out 32-byte response to PA_exch + 0x080 via PT[510] RW
    mov rdi, r9
    call p1_aperture_map_rw
    test eax, eax
    jnz .fatal
    mov rdx, P1C_EXCH_RESP_VA
    mov rax, [rel p1_resp_shadow + 0]
    mov [rdx + 0], rax
    mov rax, [rel p1_resp_shadow + 8]
    mov [rdx + 8], rax
    mov rax, [rel p1_resp_shadow + 16]
    mov [rdx + 16], rax
    mov rax, [rel p1_resp_shadow + 24]
    mov [rdx + 24], rax
    call p1_aperture_unmap
    test eax, eax
    jnz .fatal

    inc qword [rel p1_copyout_count]
    inc qword [rel p1_grant_calls]
    mov ebx, P1C_RC_OK
    jmp .emit_gate

.revoked:
    mov ebx, P1C_RC_REVOKED
    jmp .emit_gate

.bad_operand:
    mov ebx, P1C_RC_BAD_OPERAND

.emit_gate:
    lea rsi, [rel p1s_gate]
    call p1c_put_cstr
    mov rdi, r12
    call p1c_put_src_name
    lea rsi, [rel p1s_k_owner]
    call p1c_put_cstr
    mov rdi, r13
    call p1c_put_hex64
    lea rsi, [rel p1s_k_gen]
    call p1c_put_cstr
    mov rdi, r14
    call p1c_put_dec
    lea rsi, [rel p1s_k_op]
    call p1c_put_cstr
    mov rdi, [rel p1_req_shadow + 0]
    call p1c_put_dec
    lea rsi, [rel p1s_k_seq]
    call p1c_put_cstr
    mov rdi, [rel p1_req_shadow + 8]
    call p1c_put_dec
    lea rsi, [rel p1s_k_operand]
    call p1c_put_cstr
    mov rdi, [rel p1_req_shadow + 16]
    call p1c_put_hex64
    lea rsi, [rel p1s_k_res]
    call p1c_put_cstr
    mov rdi, [rel p1_req_shadow + 24]
    call p1c_put_hex64
    lea rsi, [rel p1s_k_rc]
    call p1c_put_cstr
    cmp ebx, P1C_RC_OK
    je .rc_ok
    cmp ebx, P1C_RC_REVOKED
    je .rc_rev
    lea rsi, [rel p1s_rc_bad]
    jmp .rc_print
.rc_ok:
    lea rsi, [rel p1s_rc_ok]
    jmp .rc_print
.rc_rev:
    lea rsi, [rel p1s_rc_rev]
.rc_print:
    call p1c_put_cstr
    lea rsi, [rel p1s_k_resp]
    call p1c_put_cstr
    mov rdi, r15
    call p1c_put_hex64
    lea rsi, [rel p1s_k_odin]
    call p1c_put_cstr
    mov rdi, [rel p1_odin_calls]
    call p1c_put_dec
    lea rsi, [rel p1s_k_copy]
    call p1c_put_cstr
    mov rdi, [rel p1_copyout_count]
    call p1c_put_dec
    call p1c_put_nl

    call p1c_zero_shadows
    mov eax, ebx
    jmp .done

.fatal:
    call p1_aperture_unmap
    call p1c_zero_shadows
    mov eax, -1
.done:
    pop r15
    pop r14
    pop r13
    pop r12
    pop rbx
    ret

; --- Save / Restore / Verify MSRs (0xC0000080..84) and IDT[14] ---
p1c_save_window_hw:
    mov rax, [rel governed_idt + 14*16 + 0]
    mov [rel p1_saved_idt14 + 0], rax
    mov rdx, [rel governed_idt + 14*16 + 8]
    mov [rel p1_saved_idt14 + 8], rdx

    ; Reconstruct 64-bit fallback #PF handler address from original IDT[14]
    movzx eax, word [rel p1_saved_idt14 + 0]
    movzx ecx, word [rel p1_saved_idt14 + 6]
    shl ecx, 16
    or eax, ecx
    mov ecx, dword [rel p1_saved_idt14 + 8]
    shl rcx, 32
    or rax, rcx
    mov [rel p1_orig_pf_handler], rax

    xor esi, esi
    mov ecx, 0xc0000080
    lea r9, [rel p1_saved_msrs]
.msr_save:
    rdmsr
    shl rdx, 32
    or rax, rdx
    mov [r9 + rsi*8], rax
    inc ecx
    inc esi
    cmp esi, 5
    jb .msr_save
    ret

p1c_program_window_hw:
    ; EFER: set SCE (bit 0)
    mov rax, [rel p1_saved_msrs + 0]
    or rax, 1
    mov rdx, rax
    shr rdx, 32
    mov ecx, 0xc0000080
    wrmsr

    ; STAR = 0x0010000800000000
    xor eax, eax
    mov edx, 0x00100008
    mov ecx, 0xc0000081
    wrmsr

    ; LSTAR = p1_syscall_entry (Slot 7)
    lea rax, [rel p1_syscall_entry]
    mov rdx, rax
    shr rdx, 32
    mov ecx, 0xc0000082
    wrmsr

    ; CSTAR = 0
    xor eax, eax
    xor edx, edx
    mov ecx, 0xc0000083
    wrmsr

    ; FMASK = 0x47700
    mov eax, 0x47700
    xor edx, edx
    mov ecx, 0xc0000084
    wrmsr

    ; Install p1_pf_entry (Slot 7) in governed_idt[14], preserving selector/IST=0/type=0x8e
    lea rax, [rel p1_pf_entry]
    mov rdx, [rel p1_saved_idt14 + 0]
    mov dx, ax
    shr rax, 16
    shl rax, 48
    mov rcx, 0x0000ffffffffffff
    and rdx, rcx
    or rdx, rax
    mov [rel governed_idt + 14*16 + 0], rdx
    lea rax, [rel p1_pf_entry]
    shr rax, 32
    mov dword [rel governed_idt + 14*16 + 8], eax
    mov dword [rel governed_idt + 14*16 + 12], 0
    ret

; Outputs: r12d = idt14_restored (0/1), r13d = msrs_restored (0/1)
p1c_restore_verify_window_hw:
    mov rax, [rel p1_saved_idt14 + 0]
    mov [rel governed_idt + 14*16 + 0], rax
    mov rdx, [rel p1_saved_idt14 + 8]
    mov [rel governed_idt + 14*16 + 8], rdx

    mov r12d, 1
    cmp rax, [rel governed_idt + 14*16 + 0]
    jne .idt_bad
    cmp rdx, [rel governed_idt + 14*16 + 8]
    je .msrs
.idt_bad:
    xor r12d, r12d

.msrs:
    mov r13d, 1
    xor esi, esi
    mov ecx, 0xc0000080
    lea r9, [rel p1_saved_msrs]
.msr_loop:
    mov rax, [r9 + rsi*8]
    mov rdx, rax
    shr rdx, 32
    wrmsr
    rdmsr
    shl rdx, 32
    or rax, rdx
    cmp rax, [r9 + rsi*8]
    je .msr_next
    xor r13d, r13d
.msr_next:
    inc ecx
    inc esi
    cmp esi, 5
    jb .msr_loop
    ret

; --- Main entry called from Odin: u32 p1c_run_lifecycle_asm(out_receipt: ^Phase1_Receipt) ---
p1c_run_lifecycle_asm:
    test rdi, rdi
    jz .early_fail
    mov qword [rel p1_hw_saved], 0
    mov [rel p1_out_receipt_ptr], rdi
    mov [rel p1_cont_callee + 0*8], rbx
    mov [rel p1_cont_callee + 1*8], rbp
    mov [rel p1_cont_callee + 2*8], r12
    mov [rel p1_cont_callee + 3*8], r13
    mov [rel p1_cont_callee + 4*8], r14
    mov [rel p1_cont_callee + 5*8], r15
    pushfq
    pop rax
    mov [rel p1_saved_sup_rflags], rax
    cli
    mov [rel p1_cont_rsp], rsp

    ; Resolve physical frame bases
    lea rdi, [rel __phase1_client_code_start]
    call physical_for_kernel_virtual
    mov [rel p1_pa_code], rax

    lea rdi, [rel __phase1_arena_start]
    call physical_for_kernel_virtual
    mov [rel p1_pa_priv], rax
    add rax, PAGE_SIZE
    mov [rel p1_pa_exch], rax
    add rax, PAGE_SIZE
    mov [rel p1_pa_stack], rax

    lea rdi, [rel p1_client_pml4]
    call physical_for_kernel_virtual
    mov [rel p1_client_root], rax

    mov rax, [rel governed_page_table_root_physical]
    mov [rel p1_supervisor_root], rax

    ; Ensure p1_user_pt[0..4] holds exact client leaves and guard PT[4]=0
    mov rax, [rel p1_pa_code]
    or rax, PTE_PRESENT | PTE_USER
    mov [rel p1_user_pt + 0*8], rax
    mov rax, [rel p1_pa_priv]
    or rax, P1_USER
    bts rax, 63
    mov [rel p1_user_pt + 1*8], rax
    mov rax, [rel p1_pa_exch]
    or rax, P1_USER
    bts rax, 63
    mov [rel p1_user_pt + 2*8], rax
    mov rax, [rel p1_pa_stack]
    or rax, P1_USER
    bts rax, 63
    mov [rel p1_user_pt + 3*8], rax
    mov qword [rel p1_user_pt + 4*8], 0

    ; Zero PA_priv, PA_exch, PA_stack via serialized PT[510] RW
    cld
    xor ebx, ebx
    lea r9, [rel p1_pa_priv]
.zero_arena:
    mov rdi, [r9 + rbx*8]
    call p1_aperture_map_rw
    test eax, eax
    jnz p1c_abort_from_window
    mov rdi, P1_APERTURE
    mov ecx, 512
    xor eax, eax
    rep stosq
    call p1_aperture_unmap
    test eax, eax
    jnz p1c_abort_from_window
    inc ebx
    cmp ebx, 3
    jb .zero_arena

    ; Pre-populate PA_priv.seed via PT[510] RW, then unmap before launch
    mov rdi, [rel p1_pa_priv]
    call p1_aperture_map_rw
    test eax, eax
    jnz p1c_abort_from_window
    mov rdx, P1_APERTURE
    mov eax, P1C_SEED
    mov [rdx], rax
    call p1_aperture_unmap
    test eax, eax
    jnz p1c_abort_from_window

    ; Initialize grant and lifecycle counters
    mov qword [rel p1_grant_state], 1
    mov rax, P1C_OWNER
    mov [rel p1_grant_owner], rax
    mov qword [rel p1_grant_gen], 1
    mov qword [rel p1_grant_calls], 0
    mov qword [rel p1_witness_done], 0
    mov qword [rel p1_odin_calls], 0
    mov qword [rel p1_copyout_count], 0
    mov qword [rel p1_launch_mode], P1C_MODE
    mov qword [rel p1_active_window], 0
    call p1c_zero_shadows

    ; Save MSRs & IDT[14], verify original IDT[14] is IST=0 and DPL0 interrupt gate (0x8e)
    call p1c_save_window_hw
    mov qword [rel p1_hw_saved], 1
    mov al, byte [rel p1_saved_idt14 + 4]
    and al, 7
    jnz p1c_abort_from_window
    cmp byte [rel p1_saved_idt14 + 5], 0x8e
    jne p1c_abort_from_window
    call p1c_program_window_hw

    ; Emit KOZO_P1C_LAUNCH
    lea rsi, [rel p1s_launch]
    call p1c_put_cstr
    mov rdi, P1C_NEG
    call p1c_put_src_name
    lea rsi, [rel p1s_k_gen1_own]
    call p1c_put_cstr
    mov rdi, P1C_OWNER
    call p1c_put_hex64
    lea rsi, [rel p1s_k_seed]
    call p1c_put_cstr
    mov edi, P1C_SEED
    call p1c_put_hex64
    lea rsi, [rel p1s_k_salt]
    call p1c_put_cstr
    mov edi, P1C_SALT
    call p1c_put_hex64
    lea rsi, [rel p1s_k_mode]
    call p1c_put_cstr
    mov edi, P1C_MODE
    call p1c_put_dec
    lea rsi, [rel p1s_k_cr3]
    call p1c_put_cstr
    mov rdi, [rel p1_client_root]
    call p1c_put_hex64
    lea rsi, [rel p1s_k_priv]
    call p1c_put_cstr
    mov rdi, [rel p1_pa_priv]
    call p1c_put_hex64
    call p1c_put_nl

%if P1C_NEG == 1
    ; Case 6: Supervisor negative allowlist control through shared dispatch-to-copyout path
    mov eax, 0xdeadbeef
    xor edx, edx
    lea rbx, [rel p1s_n1]
    call p1c_run_neg_probe
    test eax, eax
    jnz p1c_abort_from_window

    mov eax, 0x10203040
    mov edx, 1
    lea rbx, [rel p1s_n2]
    call p1c_run_neg_probe
    test eax, eax
    jnz p1c_abort_from_window

    mov qword [rel p1_term_kind], 2
    mov qword [rel p1_term_code], 0
    mov qword [rel p1_term_vec], 0
    mov qword [rel p1_term_ec], 0
    mov qword [rel p1_term_cr2], 0
    mov qword [rel p1_term_rip], 0
    mov rax, [rel p1_supervisor_root]
    mov [rel p1_saved_incoming_cr3], rax
    jmp p1_unified_teardown
%else
    mov qword [rel p1_active_window], 1
    jmp p1_iretq_launch_trampoline
%endif

.early_fail:
    mov eax, 1
    ret

; Helper for Case 6 negative probes: rax=operand, rdx=reserved, rbx=probe label C-string
p1c_run_neg_probe:
    push r12
    push r13
    push r14
    push r15
    mov r14, rax
    mov r15, rdx

    ; Pre-fill PA_exch + 0x80 with sentinel
    mov rdi, [rel p1_pa_exch]
    call p1_aperture_map_rw
    test eax, eax
    jnz .probe_fail
    mov rdx, P1C_EXCH_RESP_VA
    mov rax, P1C_SENTINEL
    mov [rdx], rax
    call p1_aperture_unmap
    test eax, eax
    jnz .probe_fail

    ; Read back sentinel before live gate call
    mov rdi, [rel p1_pa_exch]
    call p1_aperture_map_ro
    test eax, eax
    jnz .probe_fail
    mov rdx, P1C_EXCH_RESP_VA
    mov r12, [rdx]
    call p1_aperture_unmap
    test eax, eax
    jnz .probe_fail

    ; Populate request shadow and run shared dispatch-to-copyout path
    mov qword [rel p1_req_shadow + 0], 1
    mov qword [rel p1_req_shadow + 8], 1
    mov [rel p1_req_shadow + 16], r14
    mov [rel p1_req_shadow + 24], r15
    mov edi, P1C_SRC_CONTROL
    mov rsi, P1C_OWNER
    mov edx, 1
    call p1_service_dispatch_and_copyout
    cmp eax, P1C_RC_BAD_OPERAND
    jne .probe_fail

    ; Read back sentinel after rejection
    mov rdi, [rel p1_pa_exch]
    call p1_aperture_map_ro
    test eax, eax
    jnz .probe_fail
    mov rdx, P1C_EXCH_RESP_VA
    mov r13, [rdx]
    call p1_aperture_unmap
    test eax, eax
    jnz .probe_fail

    mov rax, P1C_SENTINEL
    cmp r12, rax
    jne .probe_fail
    cmp r13, rax
    jne .probe_fail

    lea rsi, [rel p1s_negsent]
    call p1c_put_cstr
    mov rsi, rbx
    call p1c_put_cstr
    lea rsi, [rel p1s_k_before]
    call p1c_put_cstr
    mov rdi, r12
    call p1c_put_hex64
    lea rsi, [rel p1s_k_after]
    call p1c_put_cstr
    mov rdi, r13
    call p1c_put_hex64
    call p1c_put_nl
    xor eax, eax
    jmp .probe_out
.probe_fail:
    call p1_aperture_unmap
    mov eax, 1
.probe_out:
    pop r15
    pop r14
    pop r13
    pop r12
    ret

; --- Live SYSCALL supervisor handler (entered after Slot 7 CR3 pivot) ---
p1_syscall_dispatch_supervisor:
    cmp qword [rel p1_active_window], 1
    jne p1c_abort_from_window
    mov rax, [rel p1_saved_incoming_cr3]
    cmp rax, [rel p1_client_root]
    jne p1c_abort_from_window

    mov rax, [rel p1_saved_rax]
    cmp rax, 2
    je .handle_exit
    cmp rax, 1
    jne p1c_abort_from_window

    ; Validate exact service return RIP (0x400000000010) and ret-safe RSP [0x3000..0x3ff8]
    mov rax, [rel p1_saved_user_rcx]
    mov rdx, P1C_CLIENT_SVC_RET_RIP
    cmp rax, rdx
    jne p1c_abort_from_window

    mov rax, [rel p1_saved_user_rsp]
    mov rdx, P1C_CLIENT_STACK_LO
    cmp rax, rdx
    jb p1c_abort_from_window
    mov rdx, P1C_CLIENT_STACK_RET_HI
    cmp rax, rdx
    ja p1c_abort_from_window

    ; On Call 2 entry, capture RO witness at 0xffffffff803fe008 first
    cmp qword [rel p1_grant_calls], 1
    jne .copyin_req
    cmp qword [rel p1_launch_mode], 0
    jne p1c_abort_from_window
    cmp qword [rel p1_witness_done], 0
    jne p1c_abort_from_window
    xor edi, edi   ; CALL2_SYSCALL
    call p1c_capture_witness
    test eax, eax
    jnz p1c_abort_from_window

.copyin_req:
    cmp qword [rel p1_grant_state], 1
    jne p1c_abort_from_window
    cmp qword [rel p1_grant_owner], P1C_OWNER
    jne p1c_abort_from_window
    cmp qword [rel p1_grant_gen], 1
    jne p1c_abort_from_window
    xor esi, esi
    call p1c_walk_exchange
    test rax, rax
    jz p1c_abort_from_window
    mov rdi, rax
    call p1_aperture_map_ro
    test eax, eax
    jnz p1c_abort_from_window
    mov rdx, P1_APERTURE
    mov rax, [rdx + 0]
    mov [rel p1_req_shadow + 0], rax
    mov rax, [rdx + 8]
    mov [rel p1_req_shadow + 8], rax
    mov rax, [rdx + 16]
    mov [rel p1_req_shadow + 16], rax
    mov rax, [rdx + 24]
    mov [rel p1_req_shadow + 24], rax
    call p1_aperture_unmap
    test eax, eax
    jnz p1c_abort_from_window

    mov edi, P1C_SRC_CLIENT
    mov rsi, P1C_OWNER
    mov edx, 1
    call p1_service_dispatch_and_copyout
    cmp eax, P1C_RC_OK
    jne p1c_abort_from_window
    jmp p1_sysret_return_trampoline

.handle_exit:
    mov rax, [rel p1_saved_user_rcx]
    mov rdx, P1C_CLIENT_EXIT_RET_RIP
    cmp rax, rdx
    jne p1c_abort_from_window

    mov rax, [rel p1_saved_user_rsp]
    mov rdx, P1C_CLIENT_STACK_LO
    cmp rax, rdx
    jb p1c_abort_from_window
    mov rdx, P1C_CLIENT_GUARD_VA
    cmp rax, rdx
    jae p1c_abort_from_window

    ; Require intentional exit code matching launch_mode & completed calls
    cmp qword [rel p1_launch_mode], 0
    jne .check_mode1_exit
    cmp qword [rel p1_grant_calls], 2
    jne p1c_abort_from_window
    cmp qword [rel p1_saved_rdi], 0
    jne p1c_abort_from_window
    jmp .record_exit

.check_mode1_exit:
    cmp qword [rel p1_launch_mode], 1
    jne p1c_abort_from_window
    cmp qword [rel p1_grant_calls], 1
    jne p1c_abort_from_window
    cmp qword [rel p1_saved_rdi], 1
    jne p1c_abort_from_window
    cmp qword [rel p1_witness_done], 0
    jne p1c_abort_from_window
    mov edi, 1   ; EXIT_SYSCALL
    call p1c_capture_witness
    test eax, eax
    jnz p1c_abort_from_window

.record_exit:
    mov qword [rel p1_term_kind], 0
    mov rax, [rel p1_saved_rdi]
    mov [rel p1_term_code], rax
    mov qword [rel p1_term_vec], 0
    mov qword [rel p1_term_ec], 0
    mov qword [rel p1_term_cr2], 0
    mov rax, [rel p1_saved_user_rcx]
    mov [rel p1_term_rip], rax
    jmp p1_unified_teardown

; --- Strict in-guest #PF recognizer (fails closed to original IDT[14] handler) ---
p1_pf_dispatch_supervisor:
    mov [rel p1_pf_scratch_rax], rax
    mov [rel p1_pf_scratch_rcx], rcx
    mov [rel p1_pf_scratch_rdx], rdx

    cmp qword [rel p1_active_window], 1
    jne .pf_fallback
    mov rax, [rel p1_saved_incoming_cr3]
    cmp rax, [rel p1_client_root]
    jne .pf_fallback

    ; Verify exact 6-qword CPL3 fault frame placement on TSS.RSP0
    mov rax, [rel governed_tss + 4]
    sub rax, 48
    cmp rsp, rax
    jne .pf_fallback

    cmp qword [rsp + 16], 0x23
    jne .pf_fallback
    cmp qword [rsp + 40], 0x1b
    jne .pf_fallback

    mov rax, [rsp + 32]
    mov rdx, P1C_CLIENT_STACK_LO
    cmp rax, rdx
    jb .pf_fallback
    mov rdx, P1C_CLIENT_GUARD_VA
    cmp rax, rdx
    jae .pf_fallback

    cmp qword [rel p1_launch_mode], 2
    jne .pf_fallback
    cmp qword [rel p1_grant_calls], 1
    jne .pf_fallback
    cmp qword [rel p1_witness_done], 0
    jne .pf_fallback

    cmp qword [rsp + 0], 0x4
    jne .pf_fallback
    mov rdx, P1C_CLIENT_FAULT_RIP
    cmp [rsp + 8], rdx
    jne .pf_fallback
    mov rdx, P1C_CLIENT_GUARD_VA
    cmp [rel p1_saved_fault_cr2], rdx
    jne .pf_fallback

    ; Qualified controlled client read fault: capture frame fields, switch to supervisor stack
    mov rax, [rsp + 0]
    mov [rel p1_term_ec], rax
    mov rax, [rsp + 8]
    mov [rel p1_term_rip], rax
    mov rax, [rel p1_saved_fault_cr2]
    mov [rel p1_term_cr2], rax
    mov qword [rel p1_term_kind], 1
    mov qword [rel p1_term_code], 0
    mov qword [rel p1_term_vec], 0x0e

    mov rsp, [rel p1_cont_rsp]
    mov edi, 2   ; PF_FAULT
    call p1c_capture_witness
    test eax, eax
    jnz p1c_abort_from_window
    jmp p1_unified_teardown

.pf_fallback:
    mov qword [rel p1_active_window], 0
    push r12
    push r13
    push rsi
    call p1c_restore_verify_window_hw
    pop rsi
    pop r13
    pop r12
    mov rax, [rel p1_pf_scratch_rax]
    mov rcx, [rel p1_pf_scratch_rcx]
    mov rdx, [rel p1_pf_scratch_rdx]
    jmp [rel p1_orig_pf_handler]

; --- Unified teardown for voluntary exit, qualified #PF, and negative gate control ---
p1_unified_teardown:
    mov qword [rel p1_active_window], 0
    mov rsp, [rel p1_cont_rsp]

    ; 1. Emit KOZO_P1C_TERM
    lea rsi, [rel p1s_term]
    call p1c_put_cstr
    mov rdi, [rel p1_term_kind]
    call p1c_put_term_name
    lea rsi, [rel p1s_k_code]
    call p1c_put_cstr
    mov rdi, [rel p1_term_code]
    call p1c_put_hex_min
    lea rsi, [rel p1s_k_vec]
    call p1c_put_cstr
    mov rdi, [rel p1_term_vec]
    call p1c_put_hex_byte
    lea rsi, [rel p1s_k_ec]
    call p1c_put_cstr
    mov rdi, [rel p1_term_ec]
    call p1c_put_hex_min
    lea rsi, [rel p1s_k_cr2]
    call p1c_put_cstr
    mov rdi, [rel p1_term_cr2]
    call p1c_put_hex64
    lea rsi, [rel p1s_k_rip]
    call p1c_put_cstr
    mov rdi, [rel p1_term_rip]
    call p1c_put_hex64
    lea rsi, [rel p1s_k_icr3]
    call p1c_put_cstr
    mov rdi, [rel p1_saved_incoming_cr3]
    call p1c_put_hex64
    call p1c_put_nl

    ; 2. Restore and verify IDT[14] (r12d) and 5 MSRs (r13d)
    call p1c_restore_verify_window_hw

    ; 3. Revoke grant and clear client user leaves
    mov qword [rel p1_grant_state], 2
    mov qword [rel p1_grant_owner], 0
    xor eax, eax
    mov [rel p1_user_pt + 0*8], rax
    mov [rel p1_user_pt + 1*8], rax
    mov [rel p1_user_pt + 2*8], rax
    mov [rel p1_user_pt + 3*8], rax

    xor r14d, r14d
    xor ecx, ecx
    lea r9, [rel p1_user_pt]
.scan_user_pt:
    or r14, [r9 + rcx*8]
    inc ecx
    cmp ecx, 512
    jb .scan_user_pt

    ; 4. Serialized 3-frame physical erasure + 1,536-qword read-back verification
    cld
    xor r15d, r15d   ; scrub_or
    xor ebx, ebx     ; scrub_qwords
    xor ebp, ebp     ; frame index 0..2
    lea r9, [rel p1_pa_priv]
.scrub_frame:
    mov rdi, [r9 + rbp*8]
    call p1_aperture_map_rw
    test eax, eax
    jnz p1c_abort_from_window
    mov rdi, P1_APERTURE
    mov ecx, 512
    xor eax, eax
    rep stosq

    mov rdx, P1_APERTURE
    mov ecx, 512
.verify_qword:
    mov rax, [rdx]
    or r15, rax
    add rdx, 8
    inc rbx
    dec ecx
    jnz .verify_qword

    call p1_aperture_unmap
    test eax, eax
    jnz p1c_abort_from_window
    inc ebp
    cmp ebp, 3
    jb .scrub_frame

    mov rbp, [rel governed_kernel_pt + 510*8]   ; aperture_pte after final unmap

    ; 5. Zero shadows and compute shadow_or across all 8 qwords
    call p1c_zero_shadows
    xor r8d, r8d
    xor ecx, ecx
    lea r9, [rel p1_req_shadow]
    lea r10, [rel p1_resp_shadow]
.check_shadows:
    or r8, [r9 + rcx*8]
    or r8, [r10 + rcx*8]
    inc ecx
    cmp ecx, 4
    jb .check_shadows

    ; 6. Emit KOZO_P1C_TEARDOWN
    push r8
    lea rsi, [rel p1s_teardown]
    call p1c_put_cstr
    mov rdi, r14
    call p1c_put_hex_min
    lea rsi, [rel p1s_k_sqw]
    call p1c_put_cstr
    mov rdi, rbx
    call p1c_put_dec
    lea rsi, [rel p1s_k_sor]
    call p1c_put_cstr
    mov rdi, r15
    call p1c_put_hex_min
    lea rsi, [rel p1s_k_apte]
    call p1c_put_cstr
    mov rdi, rbp
    call p1c_put_hex_min
    lea rsi, [rel p1s_k_shor]
    call p1c_put_cstr
    pop r8
    push r8
    mov rdi, r8
    call p1c_put_hex_min
    lea rsi, [rel p1s_k_idt]
    call p1c_put_cstr
    mov edi, r12d
    call p1c_put_dec
    lea rsi, [rel p1s_k_msr]
    call p1c_put_cstr
    mov edi, r13d
    call p1c_put_dec
    call p1c_put_nl
    pop r8

    ; Fail closed if any teardown invariant failed
    test r14, r14
    jnz p1c_abort_clean_stack
    cmp rbx, 1536
    jne p1c_abort_clean_stack
    test r15, r15
    jnz p1c_abort_clean_stack
    test rbp, rbp
    jnz p1c_abort_clean_stack
    test r8, r8
    jnz p1c_abort_clean_stack
    cmp r12d, 1
    jne p1c_abort_clean_stack
    cmp r13d, 1
    jne p1c_abort_clean_stack

    ; 7. Post-revocation live-gate probe using retired (owner, gen=1)
    mov qword [rel p1_req_shadow + 0], 2
    mov qword [rel p1_req_shadow + 8], 2
    mov eax, 0x20426e8c
    mov [rel p1_req_shadow + 16], rax
    mov qword [rel p1_req_shadow + 24], 0
    mov edi, P1C_SRC_POST_REVOKE
    mov rsi, P1C_OWNER
    mov edx, 1
    call p1_service_dispatch_and_copyout
    cmp eax, P1C_RC_REVOKED
    jne p1c_abort_clean_stack

    ; 8. Populate Odin receipt and return 0 to execute_phase1_client_lifecycle
    mov rdx, [rel p1_out_receipt_ptr]
    mov qword [rdx + 0], P1C_NEG
    mov rax, [rel p1_term_kind]
    mov [rdx + 8], rax
    mov rax, [rel p1_odin_calls]
    mov [rdx + 16], rax
    mov rax, [rel p1_copyout_count]
    mov [rdx + 24], rax
    mov qword [rdx + 32], 1
    mov qword [rdx + 40], 1

    push qword [rel p1_saved_sup_rflags]
    popfq
    mov rbx, [rel p1_cont_callee + 0*8]
    mov rbp, [rel p1_cont_callee + 1*8]
    mov r12, [rel p1_cont_callee + 2*8]
    mov r13, [rel p1_cont_callee + 3*8]
    mov r14, [rel p1_cont_callee + 4*8]
    mov r15, [rel p1_cont_callee + 5*8]
    xor eax, eax
    ret

; --- Fail-closed emergency cleanup ---
p1c_abort_from_window:
    mov qword [rel p1_active_window], 0
    mov rsp, [rel p1_cont_rsp]
    call p1_aperture_unmap
    cmp qword [rel p1_hw_saved], 1
    jne .skip_restore
    call p1c_restore_verify_window_hw
.skip_restore:
    mov qword [rel p1_grant_state], 2
    mov qword [rel p1_grant_owner], 0
    xor eax, eax
    mov [rel p1_user_pt + 0*8], rax
    mov [rel p1_user_pt + 1*8], rax
    mov [rel p1_user_pt + 2*8], rax
    mov [rel p1_user_pt + 3*8], rax
    call p1c_zero_shadows
p1c_abort_clean_stack:
    cli
.halt:
    hlt
    jmp .halt
