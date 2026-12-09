section .bss
alignb 8
interactive_opens: resq 1
ikey_events: resq 1
iempty_count: resq 1
ikey_make: resb 1
ikey_skip: resb 1

section .text
; The debugger only stops in the governed root after the aperture closes.
%macro iready 2
    mov rax,cr3
    cmp rax,[rel governed_page_table_root_physical]
    jne p2_invariant_failure
    cmp qword [rel governed_kernel_pt+510*8],0
    jne p2_invariant_failure
    g3_field 'KOZO_P3A_G3_READY stop=',%1,p2_decimal
    p2_text ' phase='
    p2_text %2
    g3_field ' gen=',[rel g3_gen],p2_decimal
    g3_field ' client_fb_writes=',[rel g2_client_writes],p2_decimal
    g3_field ' supervisor_clear_writes=',[rel g2_supervisor_clears],p2_decimal
    p2_text ' aperture_pte=0x0'
    g3_nl
interactive_stop%1:
    nop
%endmacro
interactive_start:
    mov ecx,64
.drain:
    in al,0x64
    test al,1
    jz .empty
    in al,0x60
    loop .drain
    jmp p2_invariant_failure
.empty:
    iready 0,'BASELINE'
    ret
interactive_launch:
    g3_field 'KOZO_P3A_G3_LAUNCH slot=',[rel g3_slot],p2_decimal
    g3_field ' gen=',[rel g3_gen],p2_decimal
    g3_field ' owner=',[rel g3_owner],p2_hex64
    g3_field ' root_pa=',[rel G3_ROOT],p2_hex64
    g3_field ' surface_va=',G3_BASE+PAGE_SIZE,p2_hex64
    g3_field ' surface_pa=',[rel g2_surface_pa],p2_hex64
    g3_nl
    ret

interactive_poll:
    mov rcx,G3_BASE+20*PAGE_SIZE
    mov rax,[rel G3_RSP]
    sub rax,rcx
    cmp rax,0xff8
    ja p2_invariant_failure
    mov ecx,16
.byte:
    in al,0x64
    test al,1
    jz .empty
    mov dl,al
    in al,0x60
    test dl,0xe0
    jnz .next
    cmp byte [rel ikey_skip],0
    je .prefix
    dec byte [rel ikey_skip]
    jmp .next
.prefix:
    cmp al,0xe0
    jne .pause
    mov byte [rel ikey_skip],1
    jmp .next
.pause:
    cmp al,0xe1
    jne .decode
    mov byte [rel ikey_skip],5
    jmp .next
.decode:
    cmp al,0x1e
    je .make
    cmp al,0x30
    je .make
    mov dl,[rel ikey_make]
    test dl,dl
    jz .next
    or dl,0x80
    cmp al,dl
    je interactive_deliver
    jmp .next
.make:
    mov [rel ikey_make],al
.next:
    loop .byte
.empty:
    mov qword [rel g3_transition_data+184],0
    mov r12,[rel ikey_events]
    inc r12
    cmp [rel iempty_count],r12
    jae g2_sc_return
    inc qword [rel iempty_count]
    cmp qword [rel g3_gen],2
    jne .emit
    xor r12d,r12d
.emit:
    g3_field 'KOZO_P3A_G3_EMPTY slot=',[rel g3_slot],p2_decimal
    g3_field ' gen=',[rel g3_gen],p2_decimal
    g3_field ' next_event=',r12,p2_decimal
    p2_text ' result=EMPTY'
    g3_nl
    test r12,r12
    jz interactive_stale
    cmp r12,1
    jne interactive_second
    iready 1,'INIT'
    jmp g2_sc_return
interactive_second:
    iready 2,'EVENT1'
    jmp g2_sc_return
interactive_deliver:
    cmp qword [rel g3_gen],1
    jne p2_invariant_failure
    inc qword [rel ikey_events]
    movzx r12d,byte [rel ikey_make]
    mov byte [rel ikey_make],0
    mov [rel g3_transition_data+184],r12
    g3_field 'KOZO_P3A_G3_KEY slot=0 gen=1 event=',[rel ikey_events],p2_decimal
    g3_field ' make=',r12,p2_hex_byte
    mov r13,r12
    or r13b,0x80
    g3_field ' break=',r13,p2_hex_byte
    cmp r12b,0x1e
    jne .b
    p2_text ' key=A'
    jmp .end
.b:
    p2_text ' key=B'
.end:
    g3_nl
    jmp g2_sc_return

interactive_presented:
    cmp qword [rel g2_valid_calls],4
    je interactive_successor
    cmp qword [rel g2_valid_calls],3
    je interactive_last_key
    ret
interactive_successor:
    iready 6,'CLIENT2'
    ret
interactive_last_key:
    iready 3,'EVENT2'
    ; Wait for the host's extra key without consuming either byte.
    mov ecx,50000000
.wait:
    in al,0x64
    test al,1
    jnz .queued
    loop .wait
    jmp p2_invariant_failure
.queued:
    ret

interactive_cleared:
    g3_field 'KOZO_P3A_G3_RECLAIM slot=',[rel g3_slot],p2_decimal
    g3_field ' gen=',[rel g3_gen],p2_decimal
    g3_field ' reclaimed_frames=',[r15+32],p2_decimal
    g3_field ' scrub_qwords=',[rel p2_scrub_words],p2_decimal
    p2_text ' ram_surface_scrub_or=0x0 scrub_or=0x0 user_leaves_or=0x0 grant_state=REVOKED'
    g3_nl
    cmp qword [rel g3_gen],2
    je interactive_final_clear
    iready 4,'CLEAR1'
    mov dl,0x1e
    call interactive_drain_byte
    mov dl,0x9e
    call interactive_drain_byte
    in al,0x64
    test al,1
    jnz p2_invariant_failure
    mov word [rel ikey_make],0
    p2_text 'KOZO_P3A_G3_DRAIN retired_gen=1 drained_bytes=2 make=0x1e break=0x9e result=EMPTY'
    g3_nl
    ret
interactive_drain_byte:
    mov ecx,50000000
.wait:
    in al,0x64
    test al,1
    jnz .read
    loop .wait
    jmp p2_invariant_failure
.read:
    test al,0xe0
    jnz p2_invariant_failure
    in al,0x60
    cmp al,dl
    jne p2_invariant_failure
    ret
interactive_final_clear:
    iready 7,'CLEAR2'
    ret
interactive_stale:
    mov r12,[rel interactive_opens]
    mov r13,[rel g2_client_writes]
    mov rdi,[rel g3_retired]
    mov rsi,[rel g3_retired+8]
    call g2_gate
    cmp eax,1
    jne p2_invariant_failure
    cmp r12,[rel interactive_opens]
    jne p2_invariant_failure
    cmp r13,[rel g2_client_writes]
    jne p2_invariant_failure
    g3_field 'KOZO_P3A_G3_STALE_DENY active_gen=2 probe_owner=',[rel g3_retired],p2_hex64
    g3_field ' probe_gen=',[rel g3_retired+8],p2_decimal
    g3_field ' decision=REJECT_REVOKED_GRANT opens_before=',r12,p2_decimal
    g3_field ' opens_after=',[rel interactive_opens],p2_decimal
    g3_field ' writes_before=',r13,p2_decimal
    g3_field ' writes_after=',[rel g2_client_writes],p2_decimal
    p2_text ' active_grant_state=ACTIVE'
    g3_nl
    iready 5,'STALE'
    jmp g2_sc_return
interactive_finish:
    in al,0x64
    test al,1
    jnz p2_invariant_failure
    cmp word [rel ikey_make],0
    jne p2_invariant_failure
    call g1_close_window
    test eax,eax
    jnz p2_invariant_failure
    ret
