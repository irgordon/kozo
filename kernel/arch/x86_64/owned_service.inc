; Each 64-byte shadow is four payload words followed by four supervisor words.
section .bss
alignb 4096
isolated_data_b_page: resq 512
svc_requests: resq 16
svc_responses: resq 16
svc_calls: resq 2
svc_status: resq 2
svc_results: resq 2
svc_b_zero: resq 2
svc_selected_owner: resq 4 ; last selected sidecar, captured before owner checks
section .rodata
svc_bad_request: db 'REJECT_WRONG_REQUEST_OWNER',10,0
svc_bad_response: db 'REJECT_WRONG_RESPONSE_OWNER',10,0
svc_invalid: db 'REJECT_INVALID_OPERAND_NO_COPYOUT',10,0
section .text

; Follow only known table pages. Prove the physical child at each hop
; before dereferencing its supervisor alias. Ignore hardware A/D only.
%macro svc_hop 4
    mov r8,[rel %1+8*%2]
    and r8,~0x60
    lea rdi,[rel %3]
    call physical_for_kernel_virtual
    test rax,0xfff
    jnz timer_violation
    or rax,7
%if %4
    bts rax,63
%endif
    cmp r8,rax
    jne timer_violation
%endmacro

; r12 = phase-checked context, RSI = first VA of exactly four qwords.
; Both endpoints must reside in data leaf 1. Return the verified PA in RDX.
svc_walk:
    mov rax,SERVICE_VA
    sub rsi,rax
    cmp rsi,4096-32
    ja timer_violation
    mov rax,cr3
    lea rdi,[rel isolated_roots]
    cmp rax,[rdi+8*r12]
    jne timer_violation
    test r12,r12
    jnz .b
    lea rdi,[rel governed_pml4]
    call physical_for_kernel_virtual
    mov rdx,cr3
    cmp rax,rdx
    jne timer_violation
    svc_hop governed_pml4,128,governed_user_pdpt,0
    svc_hop governed_user_pdpt,0,governed_user_pd,0
    svc_hop governed_user_pd,0,governed_user_pt,0
    svc_hop governed_user_pt,1,user_probe_data_start,1
    jmp .done
.b:
    lea rdi,[rel isolated_pml4]
    call physical_for_kernel_virtual
    mov rdx,cr3
    cmp rax,rdx
    jne timer_violation
    svc_hop isolated_pml4,128,isolated_pdpt,0
    svc_hop isolated_pdpt,0,isolated_pd,0
    svc_hop isolated_pd,0,isolated_pt,0
    svc_hop isolated_pt,1,isolated_data_b_page,1
.done:
    mov rdx,0x000ffffffffff000
    and rdx,rax
    ret

%macro svc_select 1
    lea rbx,[rel %1]
    imul rax,r12,64
    add rbx,rax
%endmacro
%macro svc_stamp 0
    mov [rbx+32],r12
    mov rax,cr3
    mov [rbx+40],rax
    mov [rbx+48],rdx
    mov qword [rbx+56],1
%endmacro
%macro svc_owner 1
    lea rsi,[rbx+32]
    lea rdi,[rel svc_selected_owner]
    mov ecx,4
    rep movsq
    cmp [rbx+32],r12
    jne %1
    mov rax,cr3
    cmp [rbx+40],rax
    jne %1
    cmp [rbx+48],rdx
    jne %1
    cmp qword [rbx+56],1
    jne %1
%endmacro
svc_check_b_zero:
    lea rdi,[rel isolated_data_b_page]
    xor eax,eax
    mov ecx,512
    repe scasq
    jne timer_violation
    ret

service_transaction:
    push rbp ; preserve entry snapshot pointer and align RSP for Odin
    cmp r12,[rel owner_ctx]
    jne timer_violation
    lea rax,[1+r12*2+r12]
    cmp rax,[rel sc_phase]
    jne timer_violation
    mov rsi,SERVICE_VA
    call svc_walk
    svc_select svc_requests
    cmp qword [rbx+56],0
    jne timer_violation
    test r12,r12
    jnz .copy
    call svc_check_b_zero
    mov qword [rel svc_b_zero],1
.copy:
    mov rsi,SERVICE_VA
    mov rdi,rbx
    mov ecx,4
    rep movsq
    svc_stamp
%ifdef KOZO_SVC_WRONG_OWNER_COPYIN
    test r12,r12
    jz .request_selected
    lea rbx,[rel svc_requests]
.request_selected:
%endif
    svc_owner .bad_request
    mov rax,REQ_HEADER
    cmp [rbx],rax
    jne timer_violation
    mov rax,[rbx+16]
    or rax,[rbx+24]
    jnz timer_violation
    lea rsi,[rel svc_results]
    lea rsi,[rsi+r12*8]
    mov rdi,[rbx+8]
    lea rax,[rel svc_calls]
    inc qword [rax+r12*8]
    test spl,15
    jnz timer_violation
    pushfq
    pop rax
    test eax,0x600
    jnz timer_violation
    call evaluate_bounded_user_argument
    cmp r12,[rel owner_ctx]
    jne timer_violation
    lea rdx,[1+r12*2+r12]
    cmp rdx,[rel sc_phase]
    jne timer_violation
    lea rdi,[rel svc_status]
    mov [rdi+r12*8],eax
    test eax,eax
    jnz .invalid
    mov rsi,SERVICE_VA+0x80
    call svc_walk
    mov r8,[rbx+8] ; SysV preserves RBX (selected request)
    mov eax,41
    test r12,r12
    jz .operand
    mov eax,1729
.operand:
    cmp rax,r8
    jne timer_violation
    inc rax
    lea rdi,[rel svc_results]
    cmp [rdi+r12*8],rax
    jne timer_violation
    svc_select svc_responses
    mov rax,RESP_HEADER
    mov [rbx],rax
    mov [rbx+8],r8
    lea rax,[rel svc_results]
    mov rax,[rax+r12*8]
    mov [rbx+16],rax
    mov qword [rbx+24],0
    svc_stamp
%ifdef KOZO_SVC_WRONG_OWNER_COPYOUT
    test r12,r12
    jz .response_selected
    lea rbx,[rel svc_responses]
.response_selected:
%endif
    svc_owner .bad_response
    mov rsi,rbx
    mov rdi,SERVICE_VA+0x80
    mov ecx,4
    rep movsq
    mov rsi,rbx
    mov rdi,SERVICE_VA+0x80
    mov ecx,4
    repe cmpsq
    jne timer_violation
    pop rbp
    ret
.bad_request:
    lea rsi,[rel svc_bad_request]
    jmp .reject
.bad_response:
    lea rsi,[rel svc_bad_response]
    jmp .reject
.invalid:
    lea rsi,[rel svc_invalid]
.reject:
    mov rbx,rsi
    call owner_clear_msrs
    mov rsi,rbx
    jmp timer_diagnostic

service_audit:
    mov rsi,SERVICE_VA+0x100
    call svc_walk
    mov rdi,SERVICE_VA
    svc_select svc_requests
    mov rsi,rbx
    mov ecx,4
    repe cmpsq
    jne timer_violation
    xor eax,eax
    mov ecx,12
    repe scasq
    jne timer_violation
    svc_select svc_responses
    mov rax,RESP_HEADER
    cmp [rdi],rax
    jne timer_violation
    cmp qword [rdi+24],0
    jne timer_violation
    mov rsi,rbx
    mov ecx,4
    repe cmpsq
    jne timer_violation
    xor eax,eax
    mov ecx,12
    repe scasq
    jne timer_violation
    mov rax,WIT_HEADER
    scasq
    jne timer_violation
    mov rdx,[rbx+8]
    mov rsi,[rbx+16]
    lea rax,[rdx+rsi*4+0x3201]
    scasq
    jne timer_violation
    lea rax,[rsi+rdx*8+0x3202]
    scasq
    jne timer_violation
    xor eax,eax
    mov ecx,477 ; reserved witness word and remaining 3808-byte margin
    repe scasq
    jne timer_violation
    cmp qword [rel sc_phase],2
    jne .done
    call svc_check_b_zero
    mov qword [rel svc_b_zero+8],1
.done:
    ret
