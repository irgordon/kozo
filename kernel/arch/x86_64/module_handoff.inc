; Limine revision-0 external modules. No module descriptor survives capture.
%define SLOT_BYTES 32768
section .limine_requests progbits alloc write align=8
align 8
p2_module_request:
    dq 0xc7b1dd30df4c8b88,0x0a82e883a194f07b
    dq 0x3e7e279702be32af,0xca1c4f3bd1280cee,0,0

section .bss.p2_stage nobits alloc write noexec align=4096
p2_stage: resb 2*SLOT_BYTES
p2_count: resq 1
p2_lengths: resq 2
p2_sources: resq 2
p2_status: resq 1

section .text
p2_capture:
    cld
    mov r8,[rel p2_module_request+40]
    mov qword [rel p2_module_request+40],0
    mov eax,1
    test r8,r8
    jz .finish
    mov rcx,[r8+8]
    mov [rel p2_count],rcx
    mov r9,[r8+16]
    test r9,r9
    jz .finish
    inc eax
    cmp rcx,2
    jne .finish
    xor ecx,ecx
    lea r10,[rel p2_sources]
    lea r11,[rel p2_lengths]
.validate:
    mov eax,3
    mov rdx,[r9+rcx*8]
    test rdx,rdx
    jz .finish
    mov rsi,[rdx+8]
    test rsi,rsi
    jz .finish
    mov rdx,[rdx+16]
    inc eax
    test rdx,rdx
    jz .finish
    inc eax
    cmp rdx,SLOT_BYTES
    ja .finish
    mov rdi,rsi
    add rdi,rdx
    jc .finish
    mov [r10+rcx*8],rsi
    mov [r11+rcx*8],rdx
    inc ecx
    cmp ecx,2
    jne .validate
    lea rdi,[rel p2_stage]
    mov rsi,[r10]
    mov rcx,[r11]
    rep movsb
    lea rdi,[rel p2_stage+SLOT_BYTES]
    mov rsi,[r10+8]
    mov rcx,[r11+8]
    rep movsb
    xor eax,eax
.finish:
    mov [rel p2_status],rax
    test eax,eax
    jz .forget
    mov qword [rel p2_lengths],0
    mov qword [rel p2_lengths+8],0
.forget:
    mov qword [rel p2_sources],0
    mov qword [rel p2_sources+8],0
    xor esi,esi
    xor edx,edx
    xor r8d,r8d
    xor r9d,r9d
    xor edi,edi
    ret

; Writes literals from kernel text; helpers never append field separators.
%macro p2_text 1
    lea rsi,[rel %%str]
    mov ecx,%%end-%%str
    call p2_string
    jmp %%end
%%str: db %1
%%end:
%endmacro
p2_string:
    lodsb
    call p2_char
    loop p2_string
    ret
p2_char:
    mov ah,al
    mov dx,0x3fd
.wait:
    in al,dx
    test al,0x20
    jz .wait
    mov dx,0x3f8
    mov al,ah
    out dx,al
    ret
p2_decimal:
    mov r8d,10
    xor ecx,ecx
.divide:
    xor edx,edx
    div r8
    push rdx
    inc ecx
    test rax,rax
    jnz .divide
.emit:
    pop rax
    add al,'0'
    call p2_char
    loop .emit
    ret

global p2_report
p2_report:
    push r12
    cld
    mov rax,cr3
    cmp rax,[rel governed_page_table_root_physical]
    jne .fail
    call validate_fixed_user_mapping_policy
    test eax,eax
    jnz .fail
    ; Limit effective user branches to the one legacy subtree, whose three
    ; expected leaf backings were checked above. Reject extra mappings.
%macro p2_zeros 3
    lea rdi,[rel %1+8*%2]
    mov ecx,%3
    xor eax,eax
    repe scasq
    jne .fail
%endmacro
    p2_zeros governed_pml4,0,128
    p2_zeros governed_pml4,129,382
    test byte [rel governed_pml4+511*8],PTE_USER
    jnz .fail
    p2_zeros governed_user_pdpt,1,511
    p2_zeros governed_user_pd,1,511
    p2_zeros governed_user_pt,3,509
%macro p2_child 3
    lea rdi,[rel %3]
    call physical_for_kernel_virtual
    or rax,PTE_PRESENT | PTE_USER | PTE_WRITABLE
    mov rdx,[rel %1+8*%2]
    and rdx,~0x20                  ; hardware Accessed on an intermediate entry
    cmp rax,rdx
    jne .fail
%endmacro
    p2_child governed_pml4,128,governed_user_pdpt
    p2_child governed_user_pdpt,0,governed_user_pd
    p2_child governed_user_pd,0,governed_user_pt
    lea r12,[rel p2_stage]
.stage_page:
    mov rdi,r12
    mov rsi,r12
    mov rdx,PTE_NX | PTE_PRESENT | PTE_WRITABLE
    call mapping_matches
    test eax,eax
    jnz .fail
    mov rdi,r12
    call physical_for_kernel_virtual
    lea rsi,[rel governed_user_pt]
    mov r8,PTE_ADDRESS_MASK
    mov ecx,3
.exclude_user_alias:
    mov rdx,[rsi]
    and rdx,r8
    cmp rdx,rax
    je .fail
    add rsi,8
    loop .exclude_user_alias
    add r12,PAGE_SIZE
    lea rax,[rel p2_stage+2*SLOT_BYTES]
    cmp r12,rax
    jb .stage_page
    mov rax,[rel p2_sources]
    or rax,[rel p2_sources+8]
    or rax,[rel p2_module_request+40]
    jnz .fail
%ifdef KOZO_P2G3
    call g3_snapshot
%endif
%ifndef KOZO_P2G3
    p2_text 'KOZO_P2G1_HANDOFF status='
    mov r10,[rel p2_status]
    lea rsi,[rel p2_reasons]
.reason:
    test r10,r10
    jz .print_reason
.skip:
    lodsb
    test al,al
    jnz .skip
    dec r10d
    jmp .reason
.print_reason:
    lodsb
    test al,al
    jz .fields
    call p2_char
    jmp .print_reason
.fields:
    p2_text ' module_count='
    mov rax,[rel p2_count]
    call p2_decimal
    p2_text ' staged_bytes='
    mov rax,[rel p2_lengths]
    add rax,[rel p2_lengths+8]
    call p2_decimal
    p2_text ' limine_ptrs_zero=1'
    mov al,10
    call p2_char
%endif
    xor r12d,r12d
    cmp qword [rel p2_status],0
    je .slot
    p2_zeros p2_stage,0,8192
    jmp .isolation
.slot:
%ifndef KOZO_P2G3
    p2_text 'KOZO_P2G1_SLOT slot='
    mov rax,r12
    call p2_decimal
    p2_text ' len='
    lea rdi,[rel p2_lengths]
    mov rax,[rdi+r12*8]
    call p2_decimal
    p2_text ' digest=0x'
%endif
    lea rdi,[rel p2_lengths]
    mov rcx,[rdi+r12*8]
    imul rax,r12,SLOT_BYTES
    lea rsi,[rel p2_stage]
    add rsi,rax
    mov r9,0xcbf29ce484222325
    mov r10,0x100000001b3
.hash:
    movzx eax,byte [rsi]
    xor r9,rax
    imul r9,r10
    inc rsi
    loop .hash
%ifdef KOZO_P2G2
    lea rsi,[rel p2_digests]
    mov [rsi+r12*8],r9
%endif
%ifndef KOZO_P2G3
    mov ecx,16
.hex:
    rol r9,4
    mov eax,r9d
    and eax,15
    cmp al,10
    jb .digit
    add al,'a'-'0'-10
.digit:
    add al,'0'
    call p2_char
    loop .hex
    mov al,10
    call p2_char
    inc r12d
%else
    inc r12d
%endif
    cmp r12d,2
    jne .slot
.isolation:
%ifndef KOZO_P2G3
    p2_text 'KOZO_P2G1_ISOLATION legacy_user_ok=1 module_user_leaf_count=0 staging_nx_sup_ok=1 app_root_created=0 grant_state=NONE'
    mov al,10
    call p2_char
%endif
%ifdef KOZO_P2G2
    cmp qword [rel p2_status],0
    jne .stage_scrub
%ifdef KOZO_P3A_SURFACE
    call g2_start
%endif
    call p2_admission_pair
%ifdef KOZO_P3A_SURFACE
    call g2_finish
%endif
.stage_scrub:
%endif
    lea rdi,[rel p2_stage]
    mov rsi,rdi
    mov ecx,8192
    xor eax,eax
    rep stosq
    mov ecx,8192
.readback:
    or rax,[rsi]
    add rsi,8
    loop .readback
    test rax,rax
    jnz .fail
    mov [rel p2_lengths],rax
    mov [rel p2_lengths+8],rax
%ifdef KOZO_P2G2
    call p2_summary
%endif
%ifndef KOZO_P2G3
    p2_text 'KOZO_P2G1_SCRUB staging_qwords=8192 staging_or=0x0 limine_ptrs_zero=1'
    mov al,10
    call p2_char
%endif
    xor eax,eax
    pop r12
    ret
.fail:
    mov eax,1
    pop r12
    ret

section .rodata
p2_reasons: db 'OK',0,'REJECT_NO_RESPONSE',0,'REJECT_BAD_COUNT',0,'REJECT_NULL_DESC',0,'REJECT_EMPTY_MODULE',0,'REJECT_OVERSIZED_MODULE',0
%ifdef KOZO_P2G2
%include "kernel/arch/x86_64/module_admission.inc"
%endif
