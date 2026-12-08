; Gate 2 has no CR3 load, grant, userspace entry or continuation authority.
extern p2_admit_image
global p2_install_page, p2_walk_entry
%define P2_WINDOW 0xffffffff803fe000
section .phase2_arena nobits alloc write noexec align=4096
__phase2_arena_start: resb 7*PAGE_SIZE
__phase2_arena_end:

section .bss.p2_tables nobits alloc write noexec align=4096
p2_client_pml4: resq 512
p2_user_pdpt: resq 512
p2_user_pd: resq 512
p2_user_pt: resq 512
p2_alloc_mask: resq 1
p2_receipts: resq 2*(6+21) ; status, mask, acquired, dirty frames, reclaimed, scrub OR, PTE[0..20]

section .text
p2_invariant_failure:
    cli
.halt:
    hlt
    jmp .halt

; RAX is a physical base, never an address from the ELF file.
p2_open_frame:
    mov r10,cr3
    cmp r10,[rel governed_page_table_root_physical]
    jne p2_invariant_failure
    pushfq
    pop r10
    test r10d,0x200
    jnz p2_invariant_failure
    cmp qword [rel governed_kernel_pt+510*8],0
    jne p2_invariant_failure
    lea r10,[rel __phase2_arena_start]
    sub r10,[rel executable_virtual_base]
    add r10,[rel executable_physical_base]
    mov r11,rax
    sub r11,r10
    cmp r11,6*PAGE_SIZE
    ja p2_invariant_failure
    test eax,PAGE_SIZE-1
    jnz p2_invariant_failure
    mov r10,rax
    or r10,3
    bts r10,63
    mov [rel governed_kernel_pt+510*8],r10
    mov r10,P2_WINDOW
    invlpg [r10]
    ret
p2_close_frame:
    mov qword [rel governed_kernel_pt+510*8],0
    mov r10,P2_WINDOW
    invlpg [r10]
    ret

; Input EDI=pool index. Physical translation does not dereference the arena.
p2_frame_pa:
    shl edi,12
    lea rax,[rel __phase2_arena_start]
    add rdi,rax
    jmp physical_for_kernel_virtual

; SysV frame, leaf, ELF flags, prefix length, file bytes, file length.
p2_install_page:
    cmp rdi,6
    ja p2_invariant_failure
    cmp rsi,20
    ja p2_invariant_failure
    lea r10,[rel p2_user_pt]
    cmp qword [r10+rsi*8],0
    jne p2_invariant_failure
    cmp rcx,PAGE_SIZE
    jae p2_invariant_failure
    mov eax,PAGE_SIZE
    sub rax,rcx
    cmp r9,rax
    ja p2_invariant_failure
    bts [rel p2_alloc_mask],rdi
    jc p2_invariant_failure
    push rbx
    push r12
    push r13
    push r14
    mov r12,rsi
    mov r13,rdx
    mov r14,rcx
    call p2_frame_pa
    mov rbx,rax
    call p2_open_frame
    cld
    mov rdi,P2_WINDOW
    xor eax,eax
    mov ecx,512
    rep stosq
    mov rdi,P2_WINDOW
    add rdi,r14
    mov rsi,r8
    mov rcx,r9
    rep movsb
    ; Check file copy, prefix, and the entire zero tail while still mapped.
    mov rdi,P2_WINDOW
    mov rcx,r14
    cmp eax,eax
    repe scasb
    jne p2_invariant_failure
    mov rsi,r8
    mov rcx,r9
    repe cmpsb
    jne p2_invariant_failure
    mov ecx,PAGE_SIZE
    sub rcx,r14
    sub rcx,r9
    repe scasb
    jne p2_invariant_failure
    call p2_close_frame
    or rbx,5
    cmp r13d,5
    je .install
    bts rbx,63
    cmp r13d,4
    je .install
    cmp r13d,6
    jne p2_invariant_failure
    or rbx,2
.install:
    lea r10,[rel p2_user_pt]
    mov [r10+r12*8],rbx
    pop r14
    pop r13
    pop r12
    pop rbx
    ret

p2_walk_entry:
    mov r9,rsi
    mov rsi,rdi
    mov rax,0x400000000000
    sub rsi,rax
    cmp rsi,16*PAGE_SIZE
    jae .no
    shr rsi,12
    p2_child p2_client_pml4,128,p2_user_pdpt
    p2_child p2_user_pdpt,0,p2_user_pd
    p2_child p2_user_pd,0,p2_user_pt
    lea rcx,[rel p2_user_pt]
    mov rdx,[rcx+rsi*8]
    mov rdi,r9
    call p2_frame_pa
    or rax,5
    cmp rdx,rax
    sete al
    movzx eax,al
    ret
.fail:
.no:
    xor eax,eax
    ret

p2_admission_pair:
    push rbx
    push r12
    push r13
    push r14
    push r15
    cld
    lea rdi,[rel p2_client_pml4]
    xor eax,eax
    mov ecx,4*512
    rep stosq
%macro p2_link 3
    lea rdi,[rel %3]
    call physical_for_kernel_virtual
    or rax,7
    mov [rel %1+8*%2],rax
%endmacro
    p2_link p2_client_pml4,128,p2_user_pdpt
    p2_link p2_user_pdpt,0,p2_user_pd
    p2_link p2_user_pd,0,p2_user_pt
    xor ebx,ebx
    lea r15,[rel p2_receipts]
.image:
    cmp qword [rel p2_alloc_mask],0
    jne p2_invariant_failure
    imul edi,ebx,SLOT_BYTES
    lea rax,[rel p2_stage]
    add rdi,rax
    lea rdx,[rel p2_lengths]
    mov rsi,[rdx+rbx*8]
    call p2_admit_image
    mov [r15],rax
    lea rsi,[rel p2_user_pt]
    lea rdi,[r15+48]
    mov ecx,21
    rep movsq
    mov r14,[rel p2_alloc_mask]
    mov [r15+8],r14
    cmp qword [r15],0
    jne .reclaim
    p2_text 'KOZO_P2G2_ADMIT slot='
    mov eax,ebx
    call p2_decimal
    p2_text ' entry_walk=RX file_copy_ok=1 zero_tail_ok=1 executed=0 grant_state=NONE'
    mov al,10
    call p2_char
.reclaim:
    lea rdi,[rel p2_user_pt]
    xor eax,eax
    mov ecx,512
    rep stosq
    xor r12d,r12d
.frame:
    bt r14,r12
    jnc .next
    inc qword [r15+16]
    mov edi,r12d
    call p2_frame_pa
    call p2_open_frame
    mov rsi,P2_WINDOW
    mov rdi,rsi
    mov ecx,512
    xor eax,eax
.dirty:
    or rax,[rsi]
    add rsi,8
    loop .dirty
    test rax,rax
    jz .clear
    inc qword [r15+24]
.clear:
    xor eax,eax
    mov ecx,512
    rep stosq
    mov rsi,P2_WINDOW
    mov ecx,512
.verify:
    or rax,[rsi]
    add rsi,8
    loop .verify
    or [r15+40],rax
    jnz p2_invariant_failure
    call p2_close_frame
    btr [rel p2_alloc_mask],r12
    inc qword [r15+32]
.next:
    inc r12d
    cmp r12d,7
    jb .frame
    cmp qword [rel p2_alloc_mask],0
    jne p2_invariant_failure
    cmp qword [rel governed_kernel_pt+510*8],0
    jne p2_invariant_failure
    p2_zeros p2_user_pt,0,512
    cmp qword [r15],0
    jne .rollback
    p2_text 'KOZO_P2G2_RECLAIM slot='
    jmp .fields
.rollback:
    p2_text 'KOZO_P2G2_ROLLBACK slot='
.fields:
    mov eax,ebx
    call p2_decimal
    p2_text ' status='
    mov rax,[r15]
    call p2_decimal
    p2_text ' acquired='
    mov rax,[r15+16]
    call p2_decimal
    p2_text ' reclaimed='
    mov rax,[r15+32]
    call p2_decimal
    p2_text ' dirty_frames='
    mov rax,[r15+24]
    call p2_decimal
    p2_text ' live_frames_after=0 user_leaves_or=0x0 scrub_or=0x0 executed=0 grant_state=NONE'
    mov al,10
    call p2_char
    add r15,27*8
    inc ebx
    cmp ebx,2
    jb .image
    pop r15
    pop r14
    pop r13
    pop r12
    pop rbx
    ret
.fail:
    jmp p2_invariant_failure
