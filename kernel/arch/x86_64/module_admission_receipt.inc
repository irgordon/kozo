; Emit only after the corresponding measurements have passed. Gate 1's
; p2_text/p2_char/p2_decimal are available without any Phase 1 dependency.
p2_hex64:
    mov r9,rax
    p2_text '0x'
    mov ecx,16
    jmp p2_hex_digits
p2_hex_byte:
    mov r9,rax
    p2_text '0x'
    shl r9,56
    mov ecx,2
    jmp p2_hex_digits
p2_hex_min:
    mov r9,rax
    p2_text '0x'
    mov ecx,16
.skip:
    cmp ecx,1
    je p2_hex_digits
    mov rax,r9
    shr rax,60
    jnz p2_hex_digits
    shl r9,4
    dec ecx
    jmp .skip
p2_hex_digits:
    rol r9,4
    mov eax,r9d
    and eax,15
    cmp al,10
    jb .decimal
    add al,'a'-'0'-10
.decimal:
    add al,'0'
    call p2_char
    loop p2_hex_digits
    ret

; RSI = list of NUL-terminated strings; EAX = validated ordinal.
p2_enum:
    mov r10d,eax
.next:
    test r10d,r10d
    jz .emit
.skip:
    lodsb
    test al,al
    jnz .skip
    dec r10d
    jmp .next
.emit:
    lodsb
    test al,al
    jz .done
    call p2_char
    jmp .emit
.done:
    ret

p2_check_guards:
    lea rdi,[rel p2_leaf_types]
    xor eax,eax
    mov ecx,3
    rep stosq
    lea rdi,[rel p2_leaf_types]
    lea rsi,[rel p2_user_pt]
    xor ecx,ecx
.leaf:
    mov rax,[rsi+8*rcx]
    cmp ecx,8
    jb .image
    cmp ecx,16
    je .next
    cmp ecx,18
    je .next
    cmp ecx,20
    je .next
    jmp .guard
.image:
    bt [rel p2_occupied],rcx
    jnc .guard
    xor edx,edx
    bt rax,63
    jnc .save
    inc edx
    test al,2
    jz .save
    inc edx
.save:
    cmp qword [rdi+8*rdx],0
    jne .next
    mov [rdi+8*rdx],rax
    jmp .next
.guard:
    test rax,rax
    jnz p2_invariant_failure
.next:
    inc ecx
    cmp ecx,512
    jb .leaf
    ret

p2_emit_slot:
    cmp qword [r15],0
    jne .rollback
%ifdef KOZO_P2G3
    jmp g3_reclaim_record
%endif
    p2_text 'KOZO_P2G2_ADMIT slot='
    inc qword [rel p2_admitted]
    jmp .common
.rollback:
%ifdef KOZO_P2G3
    p2_text 'KOZO_P2G3_ROLLBACK slot='
%else
    p2_text 'KOZO_P2G2_ROLLBACK slot='
%endif
    inc qword [rel p2_rejected]
.common:
    mov eax,ebx
    call p2_decimal
    p2_text ' len='
    lea rsi,[rel p2_lengths]
    mov rax,[rsi+rbx*8]
    call p2_decimal
    p2_text ' digest='
    lea rsi,[rel p2_digests]
    mov rax,[rsi+rbx*8]
    call p2_hex64
    cmp qword [r15],0
    jne .error
    imul r13,rbx,SLOT_BYTES
    lea rax,[rel p2_stage]
    add r13,rax
    p2_text ' phdrs='
    movzx eax,word [r13+56]
    call p2_decimal
    p2_text ' image_frames='
    mov rax,[r15+16]
    sub eax,3
    call p2_decimal
    p2_text ' runtime_frames=3 entry='
    mov rax,[r13+24]
    call p2_hex64
    p2_text ' entry_pte='
    mov rax,[rel p2_entry_pte]
    call p2_hex64
    p2_text ' rx_pte='
    mov rax,[rel p2_leaf_types]
    call p2_hex64
    p2_text ' ro_pte='
    mov rax,[rel p2_leaf_types+8]
    call p2_hex64
    p2_text ' rw_pte='
    mov rax,[rel p2_leaf_types+16]
    call p2_hex64
    p2_text ' bss_tail_or='
    mov rax,[rel p2_tail_or]
    call p2_hex_min
    p2_text ' guards_or=0x0'
    jmp .cleanup
.error:
    mov eax,[r15]
    cmp eax,5
    ja .later
    p2_text ' stage=EHDR'
    jmp .reason
.later:
    cmp eax,14
    je .entry
    p2_text ' stage=PHDR'
    jmp .reason
.entry:
    p2_text ' stage=ENTRY'
.reason:
    p2_text ' phdr='
    mov rax,[rel p2_phdr]
    call p2_decimal
    p2_text ' reason='
    mov eax,[r15]
    dec eax
    cmp eax,13
    ja p2_invariant_failure
    lea rsi,[rel p2_reject_names]
    call p2_enum
    p2_text ' acquired_before_fail='
    mov rax,[r15+16]
    call p2_decimal
.cleanup:
    p2_text ' reclaimed_frames='
    mov rax,[r15+32]
    call p2_decimal
    p2_text ' alloc_mask_after='
    mov rax,[rel p2_alloc_mask]
    call p2_hex_byte
    p2_text ' user_leaves_or=0x0 scrub_qwords='
    mov rax,[rel p2_scrub_words]
    call p2_decimal
    p2_text ' scrub_or='
    mov rax,[r15+40]
    call p2_hex_min
    p2_text ' aperture_pte='
    mov rax,[rel governed_kernel_pt+510*8]
    call p2_hex_min
%ifdef KOZO_P2G3
    cmp qword [rel g3_gen],0
    jne .prior
    p2_text ' executed=0 grant_state=NONE gen_minted=0'
    jmp .end
.prior:
    p2_text ' executed=0 grant_state=REVOKED gen_minted=0'
.end:
%else
    p2_text ' executed=0 grant_state=NONE'
%endif
    mov al,10
    jmp p2_char

p2_summary:
    push r12
    mov rax,cr3
    cmp rax,[rel governed_page_table_root_physical]
    jne .fail
    call validate_fixed_user_mapping_policy
    test eax,eax
    jnz .fail
    xor r12d,r12d
.frame:
    mov edi,r12d
    call p2_frame_pa
    call p2_open_ro
    mov rdi,P2_WINDOW
    xor eax,eax
    mov ecx,512
    repe scasq
    jne p2_invariant_failure
    call p2_close_frame
    inc r12d
    cmp r12d,7
    jb .frame
    p2_zeros p2_user_pt,0,512
    mov rax,[rel p2_alloc_mask]
    or rax,[rel governed_kernel_pt+510*8]
    or rax,[rel p2_sources]
    or rax,[rel p2_sources+8]
    or rax,[rel p2_module_request+40]
    jnz .fail
%ifdef KOZO_P2G3
    pop r12
    jmp g3_summary
%endif
    p2_text 'KOZO_P2G2_SUMMARY handoff='
    lea rsi,[rel p2_reasons]
    mov rax,[rel p2_status]
    call p2_enum
    p2_text ' modules='
    mov rax,[rel p2_count]
    call p2_decimal
    p2_text ' admitted='
    mov rax,[rel p2_admitted]
    call p2_decimal
    p2_text ' rolled_back='
    mov rax,[rel p2_rejected]
    call p2_decimal
    p2_text ' cr3_switches=0 legacy_user_ok=1 alloc_mask=0x00 user_leaves_or=0x0 arena_qwords=3584 arena_or=0x0 staging_qwords=8192 staging_or=0x0 aperture_pte=0x0 limine_ptrs_zero=1 grant_state=NONE'
    mov al,10
    call p2_char
    pop r12
    ret
.fail:
    jmp p2_invariant_failure

section .rodata
p2_reject_names:
    db 'REJECT_BAD_MAGIC',0,'REJECT_BAD_IDENT',0,'REJECT_BAD_TYPE',0,'REJECT_BAD_MACHINE',0,'REJECT_BAD_PHDR_TABLE',0
    db 'REJECT_UNSUPPORTED_PHDR',0,'REJECT_BAD_FLAGS',0,'REJECT_BAD_ALIGN',0,'REJECT_BAD_FILE_SPAN',0
    db 'REJECT_FILESZ_GT_MEMSZ',0,'REJECT_BAD_VADDR_SPAN',0,'REJECT_SEGMENT_OVERLAP',0,'REJECT_FRAME_BUDGET',0,'REJECT_BAD_ENTRY',0
