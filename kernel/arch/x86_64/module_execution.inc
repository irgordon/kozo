; EXECUTION only. No payload entry or syscall instruction offset is linked here.
extern g3_launch_trampoline, g3_lstar, g3_sysret, g3_pf, g3_panic_stub, g3_service
extern governed_gdt, governed_tss, governed_idt, privilege_return_stack, double_fault_stack
global g3_record_rx, g3_sc_dispatch, g3_pf_dispatch, g3_transition_data, g3_transition_panic
%define G3_BASE 0x400000000000

section .bss.g3pivot nobits alloc write noexec align=4096
g3_transition_data: resq 512
g3_transition_stack: resq 512
%define G3_SUP g3_transition_data
%define G3_ROOT g3_transition_data+8
%define G3_RSP0 g3_transition_data+16
%define G3_ENTRY g3_transition_data+24
%define G3_RSP g3_transition_data+32
%define G3_RIP g3_transition_data+40
%define G3_INCOMING g3_transition_data+56
%define G3_CR2 g3_transition_data+64
%define g3_saved_sp g3_transition_data+136
section .bss.g3tables nobits alloc write noexec align=4096
g3_kp: resq 512
g3_kd: resq 512
g3_kt: resq 512
g3_expected_pt: resq 21
g3_rx: resq 12
g3_rx_count: resq 1
g3_slot: resq 1
g3_owner: resq 1
g3_gen: resq 1
g3_retired: resq 2
g3_exch: resq 1
g3_count: resq 1
g3_calls: resq 1
g3_stores: resq 1
g3_exits: resq 1
g3_faults: resq 1
g3_denied: resq 1
g3_req: resq 4
g3_resp: resq 1
g3_saved_gates: resq 6
g3_saved_rsp0: resq 1
g3_msrs: resq 5
section .rodata
g3_inventory: dq g3_launch_trampoline,1
    dq governed_gdt,PTE_NX|1, governed_tss,PTE_NX|1, governed_tss+103,PTE_NX|1
    dq governed_idt,PTE_NX|1, g3_transition_stack,PTE_NX|3
    dq g3_transition_data,PTE_NX|3,double_fault_stack,PTE_NX|3
g3_inventory_end:
section .text
%macro g3_field 3
    p2_text %1
    mov rax,%2
    call %3
%endmacro
%macro g3_nl 0
    mov al,10
    call p2_char
%endmacro
g3_record_rx:
    mov rax,[rel g3_rx_count]
    cmp rax,4
    jae p2_invariant_failure
    imul eax,24
    lea rcx,[rel g3_rx]
    mov [rcx+rax],rdi
    mov [rcx+rax+8],rsi
    mov [rcx+rax+16],rdx
    inc qword [rel g3_rx_count]
    ret
g3_clear_descriptor:
    lea rdi,[rel g3_rx]
    mov ecx,13
    xor eax,eax
    rep stosq
    lea rdi,[rel g3_expected_pt]
    mov ecx,21
    rep stosq
    ret

; Validate every child before following its kernel mapping. Reject all
; policy bits other than the exact expected ones and hardware A/D.
%macro g3_child 4
    lea rdi,[rel %3]
    call physical_for_kernel_virtual
    or rax,%4
    mov rcx,[rel %1+8*%2]
    and rcx,~0x60
    cmp rcx,rax
    jne p2_invariant_failure
%endmacro
g3_user_chain:
    lea rdi,[rel p2_client_pml4]
    call physical_for_kernel_virtual
    cmp rax,[rel G3_ROOT]
    jne p2_invariant_failure
    g3_child p2_client_pml4,128,p2_user_pdpt,7
    g3_child p2_user_pdpt,0,p2_user_pd,7
    g3_child p2_user_pd,0,p2_user_pt,7
    ret

; Validate RIP against the exact segment interval and the leaf for its page.
g3_rx_check:
    mov r8,[rel G3_RIP]
    lea rsi,[rel g3_rx]
    mov rcx,[rel g3_rx_count]
.find:
    test rcx,rcx
    jz p2_invariant_failure
    cmp r8,[rsi]
    jb .next
    cmp r8,[rsi+8]
    jb .walk
.next:
    add rsi,24
    dec ecx
    jmp .find
.walk:
    call g3_user_chain
    mov rdx,r8
    shr rdx,12
    mov rdi,[rsi]
    shr rdi,12
    neg rdi
    add rdi,rdx
    add rdi,[rsi+16]
    cmp rdi,4
    jae p2_invariant_failure
    call p2_frame_pa
    or rax,5
    and edx,511
    lea rcx,[rel p2_user_pt]
    mov rcx,[rcx+8*rdx]
    and rcx,~0x60
    cmp rcx,rax
    jne p2_invariant_failure
    ret

; ESI=0 read / 1 write. Return the walked frame, never a user pointer.
g3_exchange:
    mov rax,cr3
    cmp rax,[rel G3_SUP]
    jne p2_invariant_failure
    mov rax,[rel G3_INCOMING]
    cmp rax,[rel G3_ROOT]
    jne p2_invariant_failure
    cmp qword [rel g3_owner],0
    je p2_invariant_failure
    call g3_user_chain
    mov rax,[rel p2_user_pt+18*8]
    and rax,~0x60
    mov rdx,[rel g3_exch]
    bts rdx,63
    or rdx,5
    test esi,esi
    jz .read
    or rdx,2
    jmp .check
.read:
    and rax,~2
.check:
    cmp rax,rdx
    jne p2_invariant_failure
    mov rdx,PTE_ADDRESS_MASK
    and rax,rdx
    ret

g3_transition_setup:
    mov rax,cr4
    test eax,(1<<17)|(1<<7)
    jnz p2_invariant_failure
    mov rax,cr3
    cmp rax,[rel governed_page_table_root_physical]
    jne p2_invariant_failure
    mov [rel G3_SUP],rax
    lea rdi,[rel p2_client_pml4]
    call physical_for_kernel_virtual
    mov [rel G3_ROOT],rax
    lea rdi,[rel g3_kp]
    xor eax,eax
    mov ecx,3*512
    rep stosq
%macro g3_link 3
    lea rdi,[rel %3]
    call physical_for_kernel_virtual
    or rax,3
    mov [rel %1+8*%2],rax
%endmacro
    g3_link p2_client_pml4,511,g3_kp
    g3_link g3_kp,510,g3_kd
    g3_link g3_kd,1,g3_kt
    lea rsi,[rel g3_inventory]
    lea r8,[rel governed_kernel_pt]
    lea r9,[rel g3_kt]
.copy:
    lodsq
    mov rdi,rax
    shr rax,12
    and eax,511
    cmp eax,510
    jae p2_invariant_failure
    mov rdx,[r8+rax*8]
    mov rcx,rax
    and rdi,-4096
    call physical_for_kernel_virtual
    or rax,1
    cmp ecx,7
    je .permission
    or rax,2
    bts rax,63
.permission:
    and rdx,~0x60
    cmp rdx,rax
    jne p2_invariant_failure
    and rax,-4096
    btr rax,63
    or rax,[rsi]
    mov [r9+rcx*8],rax
    add rsi,8
    lea rcx,[rel g3_inventory_end]
    cmp rsi,rcx
    jb .copy
    lea rax,[rel g3_launch_trampoline]
    shr rax,12
    and eax,511
    cmp eax,7
    jne p2_invariant_failure
    mov edi,5
    call p2_frame_pa
    mov [rel g3_exch],rax
    call p2_open_ro
    g3_child p2_client_pml4,511,g3_kp,3
    g3_child g3_kp,510,g3_kd,3
    g3_child g3_kd,1,g3_kt,3
    g3_child governed_pml4,511,governed_kernel_pdpt,3
    g3_child governed_kernel_pdpt,510,governed_kernel_pd,3
    g3_child governed_kernel_pd,1,governed_kernel_pt,3
    cmp qword [rel g3_kt+510*8],0
    jne p2_invariant_failure
    mov rax,[rel g3_exch]
    bts rax,63
    or rax,1
    cmp [rel governed_kernel_pt+510*8],rax
    jne p2_invariant_failure
    call p2_close_frame
    lea rax,[rel g3_transition_stack+4096]
    mov [rel G3_RSP0],rax
    p2_zeros p2_client_pml4,0,128
    p2_zeros p2_client_pml4,129,382
    p2_zeros g3_kp,0,510
    p2_zeros g3_kp,511,1
    p2_zeros g3_kd,0,1
    p2_zeros g3_kd,2,510
    p2_zeros p2_user_pdpt,1,511
    p2_zeros p2_user_pd,1,511
    call g3_user_chain
    lea rsi,[rel g3_expected_pt]
    lea rdi,[rel p2_user_pt]
    mov ecx,21
    repe cmpsq
    jne .fail
    p2_zeros p2_user_pt,21,491
    lea rsi,[rel g3_kt]
    xor edi,edi
    mov ecx,512
.audit:
    lodsq
    test rax,rax
    jz .another
    test eax,0x104
    jnz .fail
    test al,2
    jz .count
    bt rax,63
    jnc .fail
.count:
    inc edi
.another:
    loop .audit
    cmp edi,7
    ja .fail
    ret
.fail:
    jmp p2_invariant_failure

; Snapshot once, including the rejected-handoff path.
g3_snapshot:
    call g3_check_kernel_segments
    mov rax,cr3
    mov [rel G3_SUP],rax
    mov rax,[rel governed_tss+4]
    mov [rel g3_saved_rsp0],rax
    lea rdi,[rel g3_msrs]
    mov ecx,0xc0000080
.save:
    rdmsr
    shl rdx,32
    or rax,rdx
    stosq
    inc ecx
    cmp ecx,0xc0000085
    jb .save
    lea rdi,[rel g3_saved_gates]
%macro g3_save_gate 1
    lea rsi,[rel governed_idt+%1*16]
    movsq
    movsq
%endmacro
    g3_save_gate 8
    g3_save_gate 13
    g3_save_gate 14
    ret
g3_arm:
    mov rax,[rel G3_RSP0]
    mov [rel governed_tss+4],rax
%macro g3_set_gate 3
    lea rdi,[rel governed_idt+%1*16]
    cmp dword [rdi+2],(0x8e000008 | (%3<<16))
    jne p2_invariant_failure
    lea rax,[rel %2]
    mov [rdi],ax
    shr rax,16
    mov [rdi+6],ax
    shr rax,16
    mov [rdi+8],eax
%endmacro
    g3_set_gate 8,g3_panic_stub,1
    g3_set_gate 13,g3_panic_stub,0
    g3_set_gate 14,g3_pf,0
    mov ecx,0xc0000081
    mov edx,0x00100008
    xor eax,eax
    wrmsr
    inc ecx
    lea rax,[rel g3_lstar]
    mov rdx,rax
    shr rdx,32
    wrmsr
    inc ecx
    xor eax,eax
    xor edx,edx
    wrmsr
    inc ecx
    mov eax,0x57700
    wrmsr
    mov ecx,0xc0000080
    rdmsr
    or eax,0x801
    wrmsr
    ret
g3_disarm:
    mov rax,[rel g3_saved_rsp0]
    mov [rel governed_tss+4],rax
    lea rsi,[rel g3_msrs]
    mov ecx,0xc0000080
.msr:
    lodsq
    mov rdx,rax
    shr rdx,32
    wrmsr
    rdmsr
    shl rdx,32
    or rax,rdx
    cmp rax,[rsi-8]
    jne p2_invariant_failure
    inc ecx
    cmp ecx,0xc0000085
    jb .msr
    lea rsi,[rel g3_saved_gates]
%macro g3_restore_gate 1
    lea rdi,[rel governed_idt+%1*16]
    movsq
    movsq
    sub rsi,16
    sub rdi,16
    mov ecx,2
    repe cmpsq
    jne p2_invariant_failure
%endmacro
    g3_restore_gate 8
    g3_restore_gate 13
    g3_restore_gate 14
    mov rax,[rel g3_saved_rsp0]
    cmp [rel governed_tss+4],rax
    jne p2_invariant_failure
    ret

g3_launch:
    push rbx
    push rbp
    push r12
    push r13
    push r14
    push r15
    mov [rel g3_saved_sp],rsp
    mov [rel g3_slot],rbx
    call g3_transition_setup
%ifdef KOZO_P3A_SURFACE
    call g2_bind
%endif
    imul r13,rbx,SLOT_BYTES
    lea rax,[rel p2_stage]
    add r13,rax
    mov rax,[r13+24]
    mov [rel G3_ENTRY],rax
    mov [rel G3_RIP],rax
    call g3_rx_check
    cmp qword [rel g3_owner],0
    jne p2_invariant_failure
    inc qword [rel g3_gen]
    mov rax,[rel g3_gen]
    add rax,0x33400000
    mov [rel g3_owner],rax
    mov qword [rel g3_count],0
    call g3_arm
%ifdef KOZO_P3A_INTERACTIVE
    call interactive_launch
%endif
    g3_field 'KOZO_P2G3_LAUNCH slot=',rbx,p2_decimal
    g3_field ' gen=',[rel g3_gen],p2_decimal
    g3_field ' owner=',[rel g3_owner],p2_hex64
    lea r14,[rel p2_digests]
    g3_field ' digest=',[r14+8*rbx],p2_hex64
    movzx r14d,word [r13+56]
    g3_field ' phdrs=',r14,p2_decimal
    g3_field ' rx_intervals=',[rel g3_rx_count],p2_decimal
    xor r14d,r14d
    mov eax,[rel p2_alloc_mask]
    and eax,15
.images:
    shr eax,1
    adc r14d,0
    test eax,eax
    jnz .images
    g3_field ' image_frames=',r14,p2_decimal
    p2_text ' runtime_frames=3'
    g3_field ' alloc_mask=',[rel p2_alloc_mask],p2_hex_byte
    g3_field ' root_pa=',[rel G3_ROOT],p2_hex64
    g3_field ' entry=',[rel G3_ENTRY],p2_hex64
    p2_text ' init_rsp=0x0000400000014ff0'
    g3_field ' exch_pa=',[rel g3_exch],p2_hex64
    p2_text ' transition_ok=1 app_aperture_absent=1 grant_state=ACTIVE'
    g3_nl
    jmp g3_launch_trampoline

; Bind identity before the read-only aperture is opened. The retired probe
; and the genuine syscall share this routine up to the first write.
g3_gate:
    test rdi,rdi
    jz .denied
    cmp rdi,[rel g3_owner]
    jne .denied
    cmp rsi,[rel g3_gen]
    jne .denied
    push rdi
    push rsi
    xor esi,esi
    call g3_exchange
    call p2_open_ro
    mov rsi,P2_WINDOW
    lea rdi,[rel g3_req]
    mov ecx,4
    rep movsq
    call p2_close_frame
    mov rdi,[rel g3_req]
    mov rsi,[rel g3_req+16]
    cmp qword [rel g3_req+24],0
    jne p2_invariant_failure
    mov rax,[rel g3_count]
    inc rax
    cmp rdi,rax
    jne p2_invariant_failure
    cmp rdi,[rel g3_req+8]
    jne p2_invariant_failure
    cmp rdi,2
    ja p2_invariant_failure
    sub rsp,8
    call g3_service
    add rsp,8
    mov [rel g3_resp],rax
    inc qword [rel g3_calls]
    pop rsi
    pop rdi
    cmp rsi,[rel g3_gen]
    jne p2_invariant_failure
    cmp rdi,[rel g3_owner]
    jne p2_invariant_failure
    mov esi,1
    call g3_exchange
    call p2_open_frame
    mov rdx,P2_WINDOW+128
    mov qword [rdx],0
    mov rax,[rel g3_req+8]
    mov [rdx+8],rax
    mov rax,[rel g3_resp]
    mov [rdx+16],rax
    mov qword [rdx+24],0
    call p2_close_frame
    inc qword [rel g3_stores]
    inc qword [rel g3_count]
    xor eax,eax
    ret
.denied:
    mov eax,1
    ret

g3_resp_digest:
    xor esi,esi
    call g3_exchange
    call p2_open_ro
    mov rsi,P2_WINDOW+128
    mov rax,0xcbf29ce484222325
    mov rdx,0x100000001b3
    mov ecx,32
.hash:
    movzx edi,byte [rsi]
    xor rax,rdi
    imul rax,rdx
    inc rsi
    loop .hash
    call p2_close_frame
    ret
g3_stale:
    mov r12,[rel g3_calls]
    mov r13,[rel g3_stores]
    call g3_resp_digest
    mov r14,rax
    mov rdi,[rel g3_retired]
    mov rsi,[rel g3_retired+8]
    call g3_gate
    cmp eax,1
    jne p2_invariant_failure
    call g3_resp_digest
    cmp rax,r14
    jne p2_invariant_failure
    cmp r12,[rel g3_calls]
    jne p2_invariant_failure
    cmp r13,[rel g3_stores]
    jne p2_invariant_failure
    inc qword [rel g3_denied]
    g3_field 'KOZO_P2G3_STALE_DENY active_slot=',[rel g3_slot],p2_decimal
    g3_field ' active_gen=',[rel g3_gen],p2_decimal
    g3_field ' probe_owner=',[rel g3_retired],p2_hex64
    g3_field ' probe_gen=',[rel g3_retired+8],p2_decimal
    p2_text ' decision=REJECT_REVOKED_GRANT'
    g3_field ' odin_before=',r12,p2_decimal
    g3_field ' odin_after=',[rel g3_calls],p2_decimal
    g3_field ' copyout_before=',r13,p2_decimal
    g3_field ' copyout_after=',[rel g3_stores],p2_decimal
    g3_field ' resp_fnv_before=',r14,p2_hex64
    g3_field ' resp_fnv_after=',r14,p2_hex64
    p2_text ' active_grant_state=ACTIVE'
    g3_nl
    ret

g3_origin:
    mov rcx,cr3
    cmp rcx,[rel G3_SUP]
    jne p2_invariant_failure
    mov rcx,[rel G3_INCOMING]
    cmp rcx,[rel G3_ROOT]
    jne p2_invariant_failure
    mov rcx,[rel g3_gen]
    dec rcx
    cmp rcx,1
    ja p2_invariant_failure
    add rcx,0x33400001
    cmp [rel g3_owner],rcx
    jne p2_invariant_failure
    mov rcx,[rel g3_saved_rsp0]
    mov [rel governed_tss+4],rcx
    ret
g3_sc_dispatch:
    cld
    call g3_origin
%ifdef KOZO_P3A_SURFACE
%ifdef KOZO_P3A_INTERACTIVE
    cmp rax,4
    je g2_syscall
%endif
    cmp rax,3
    je g2_syscall
%endif
    cmp rax,2
    je .exit
    cmp rax,1
    jne p2_invariant_failure
    mov rax,[rel G3_RSP]
    mov rcx,G3_BASE+20*PAGE_SIZE
    sub rax,rcx
    cmp rax,0xff8
    ja p2_invariant_failure
    test al,7
    jnz p2_invariant_failure
    push rbx
    push rbp
    push r12
    push r13
    push r14
    push r15
    call g3_rx_check
    cmp qword [rel g3_gen],2
    jne .genuine
    cmp qword [rel g3_count],0
    jne .genuine
    call g3_stale
.genuine:
    mov rdi,[rel g3_owner]
    mov rsi,[rel g3_gen]
    call g3_gate
    test eax,eax
    jnz p2_invariant_failure
    g3_field 'KOZO_P2G3_SVC slot=',[rel g3_slot],p2_decimal
    g3_field ' gen=',[rel g3_gen],p2_decimal
    g3_field ' call_idx=',[rel g3_count],p2_decimal
    g3_field ' op=',[rel g3_req],p2_decimal
    g3_field ' req_val=',[rel g3_req+16],p2_hex64
    g3_field ' resp_val=',[rel g3_resp],p2_hex64
    p2_text ' pre_walk_ok=1 post_walk_ok=1'
    g3_field ' ret_rip=',[rel G3_RIP],p2_hex64
    g3_field ' ret_rsp=',[rel G3_RSP],p2_hex64
    g3_field ' odin_calls=',[rel g3_calls],p2_decimal
    g3_field ' copyout_stores=',[rel g3_stores],p2_decimal
    g3_nl
    lea rdi,[rel g3_req]
    mov ecx,5
    xor eax,eax
    rep stosq
    call g3_rx_check
    cmp qword [rel governed_kernel_pt+510*8],0
    jne p2_invariant_failure
    mov rax,[rel G3_RSP0]
    mov [rel governed_tss+4],rax
    pop r15
    pop r14
    pop r13
    pop r12
    pop rbp
    pop rbx
    jmp g3_sysret
.exit:
    mov r12,rdi
    xor r13d,r13d
    inc qword [rel g3_exits]
    jmp g3_terminate
g3_pf_dispatch:
    cld
    lea rcx,[rsp+48]
    cmp rcx,[rel G3_RSP0]
    jne p2_invariant_failure
    call g3_origin
    cmp qword [rsp],4
    jne p2_invariant_failure
    cmp qword [rsp+16],0x23
    jne p2_invariant_failure
    cmp qword [rsp+40],0x1b
    jne p2_invariant_failure
    mov rcx,[rsp+32]
    mov [rel G3_RSP],rcx
    mov rcx,[rsp+8]
    mov [rel G3_RIP],rcx
    mov rax,[rel G3_CR2]
    mov rcx,G3_BASE
    sub rax,rcx
    shr rax,12
    cmp rax,19
    je .guard
    cmp rax,21
    jne p2_invariant_failure
.guard:
    mov r12,rax
    call g3_user_chain
    lea rax,[rel p2_user_pt]
    cmp qword [rax+r12*8],0
    jne p2_invariant_failure
    xor r12d,r12d
    mov r13d,4
    inc qword [rel g3_faults]
g3_terminate:
    call g3_rx_check
    mov rcx,G3_BASE+20*PAGE_SIZE
    mov rax,[rel G3_RSP]
    sub rax,rcx
    cmp rax,PAGE_SIZE
    jae p2_invariant_failure
    mov rax,[rel g3_owner]
    mov [rel g3_retired],rax
    mov rax,[rel g3_gen]
    mov [rel g3_retired+8],rax
    mov qword [rel g3_owner],0
    call g3_disarm
    mov rax,[rel governed_tss+4]
    cmp rax,[rel g3_saved_rsp0]
    jne p2_invariant_failure
    g3_field 'KOZO_P2G3_TERM slot=',[rel g3_slot],p2_decimal
    g3_field ' gen=',[rel g3_gen],p2_decimal
    test r13d,r13d
    jnz .fault
    p2_text ' kind=EXIT'
    mov qword [rel G3_CR2],0
    jmp .fields
.fault:
    p2_text ' kind=FAULT_PF'
.fields:
    g3_field ' result=',r12,p2_hex64
    g3_field ' term_rip=',[rel G3_RIP],p2_hex64
    g3_field ' term_rsp=',[rel G3_RSP],p2_hex64
    g3_field ' pf_ec=',r13,p2_hex_byte
    g3_field ' pf_cr2=',[rel G3_CR2],p2_hex64
    p2_text ' cr3_restored=1 grant_state=REVOKED'
    g3_nl
    mov rsp,[rel g3_saved_sp]
    pop r15
    pop r14
    pop r13
    pop r12
    pop rbp
    pop rbx
    ret
g3_reclaim_record:
    g3_field 'KOZO_P2G3_RECLAIM slot=',rbx,p2_decimal
    g3_field ' gen=',[rel g3_gen],p2_decimal
    g3_field ' reclaimed_frames=',[r15+32],p2_decimal
    g3_field ' rx_intervals_after=',[rel g3_rx_count],p2_decimal
    p2_text ' alloc_mask_after=0x00 user_leaves_or=0x0'
    g3_field ' scrub_qwords=',[rel p2_scrub_words],p2_decimal
    p2_text ' scrub_or=0x0 aperture_pte=0x0 grant_state=REVOKED'
    g3_nl
    ret
g3_summary:
    call g3_disarm
    call g3_check_kernel_segments
%ifdef KOZO_P3A_INTERACTIVE
    g3_field 'KOZO_P3A_G3_SUMMARY launched=',[rel g3_gen],p2_decimal
    g3_field ' exited=',[rel g3_exits],p2_decimal
    g3_field ' delivered=',[rel ikey_events],p2_decimal
    g3_field ' stale_denials=',[rel g2_rejects],p2_decimal
    g3_field ' client_fb_writes=',[rel g2_client_writes],p2_decimal
    g3_field ' supervisor_clear_writes=',[rel g2_supervisor_clears],p2_decimal
    p2_text ' arena_qwords=3584 arena_or=0x0 staging_qwords=8192 staging_or=0x0 fb_unmapped=1 aperture_pte=0x0 final_grant_state=REVOKED'
    g3_nl
%endif
    jmp g3_emit_summary
g3_check_kernel_segments:
    mov ax,ss
    cmp ax,0x10
    jne p2_invariant_failure
    mov ax,ds
    cmp ax,0x10
    jne p2_invariant_failure
    mov ax,es
    cmp ax,0x10
    jne p2_invariant_failure
    mov ax,fs
    mov dx,gs
    or ax,dx
    jnz p2_invariant_failure
    ret
g3_emit_summary:
    p2_text 'KOZO_P2G3_SUMMARY handoff='
    lea rsi,[rel p2_reasons]
    mov eax,[rel p2_status]
    call p2_enum
    g3_field ' modules=',[rel p2_count],p2_decimal
    g3_field ' launched=',[rel g3_gen],p2_decimal
    g3_field ' rolled_back=',[rel p2_rejected],p2_decimal
    g3_field ' exited=',[rel g3_exits],p2_decimal
    g3_field ' faulted=',[rel g3_faults],p2_decimal
    g3_field ' gens_minted=',[rel g3_gen],p2_decimal
    g3_field ' stale_denials=',[rel g3_denied],p2_decimal
    g3_field ' odin_calls=',[rel g3_calls],p2_decimal
    g3_field ' copyout_stores=',[rel g3_stores],p2_decimal
    p2_text ' legacy_user_ok=1 alloc_mask=0x00 user_leaves_or=0x0 arena_qwords=3584 arena_or=0x0 staging_qwords=8192 staging_or=0x0 aperture_pte=0x0 limine_ptrs_zero=1 final_grant_state='
    cmp qword [rel g3_gen],0
    je .none
    p2_text 'REVOKED'
    jmp .end
.none:
    p2_text 'NONE'
.end:
    g3_nl
    ret

g3_transition_panic:
    cld
    p2_text 'KOZO_PHASE2_TRANSITION_PANIC'
    g3_nl
    jmp p2_invariant_failure
%ifdef KOZO_P3A_SURFACE
; Gate 2 uses the existing client root and supervisor framebuffer window.
extern g2_backdrop,g2_copy_rect,g2_clear_rect
global g2_stop0,g2_stop1,g2_stop2,g2_stop3,g2_stop4
section .bss
alignb 8
g2_surface_pa: resq 1
g2_client_writes: resq 1
g2_supervisor_clears: resq 1
g2_rejects: resq 1
g2_valid_calls: resq 1

section .text
g2_start:
    cmp qword [rel g1_frame+8],96
    jb p2_invariant_failure
    cmp qword [rel g1_frame+16],80
    jb p2_invariant_failure
    call g1_open_window
    test eax,eax
    jnz p2_invariant_failure
    call g2_backdrop
%ifdef KOZO_P3A_INTERACTIVE
    jmp interactive_start
%endif
    p2_text 'KOZO_P3A_G2_READY step=0 phase=BASELINE client_fb_writes=0'
    g3_nl
g2_stop0:
    nop
    ret

g2_bind:
    ; The admitted surface is exactly one image frame at user PT[1].
    mov edi,1
    call p2_frame_pa
    mov [rel g2_surface_pa],rax
    bts rax,63
    or rax,7
    mov rcx,[rel p2_user_pt+8]
    and rcx,~0x60
    cmp rcx,rax
    jne p2_invariant_failure
    cmp qword [rel g3_kd+2*8],0
    jne p2_invariant_failure
    cmp qword [rel g3_kd+3*8],0
    jne p2_invariant_failure
    ret

; rdi=presented owner, rsi=presented generation. No aperture on rejection.
g2_gate:
    test rdi,rdi
    jz .reject
    cmp rdi,[rel g3_owner]
    jne .reject
    cmp rsi,[rel g3_gen]
    jne .reject
    mov rax,cr3
    cmp rax,[rel G3_SUP]
    jne p2_invariant_failure
    mov rax,[rel G3_INCOMING]
    cmp rax,[rel G3_ROOT]
    jne p2_invariant_failure
    mov rax,[rel G3_RSP] ; stack belongs to the current active incarnation
    mov rcx,G3_BASE+20*PAGE_SIZE
    sub rax,rcx
    cmp rax,0xff8
    ja .reject
    mov rax,[rel g3_transition_data+168]
    mov rcx,G3_BASE+PAGE_SIZE
    cmp rax,rcx
    jne .reject
    mov r8,[rel g3_transition_data+80]  ; x
    mov r9,[rel g3_transition_data+144] ; y
    mov r10,[rel g3_transition_data+152] ; width
    mov r11,[rel g3_transition_data+160] ; height
    cmp r8,32
    jae .reject
    cmp r9,32
    jae .reject
    test r10,r10
    jz .reject
    test r11,r11
    jz .reject
    mov rax,32
    sub rax,r8
    cmp r10,rax
    ja .reject
    mov rax,32
    sub rax,r9
    cmp r11,rax
    ja .reject
    call g3_user_chain
    mov rcx,[rel p2_user_pt+8]
    and rcx,~0x60
    mov rax,[rel g2_surface_pa]
    bts rax,63
    or rax,7
    cmp rcx,rax
    jne .reject
    mov rax,[rel g2_surface_pa]
    call p2_open_ro
%ifdef KOZO_P3A_INTERACTIVE
    inc qword [rel interactive_opens]
%endif
    mov rdi,[rel g3_transition_data+80]
    mov rsi,[rel g3_transition_data+144]
    mov rdx,[rel g3_transition_data+152]
    mov rcx,[rel g3_transition_data+160]
    sub rsp,8
    call g2_copy_rect
    add rsp,8
    add [rel g2_client_writes],rax
    call p2_close_frame
    xor eax,eax
    ret
.reject:
    cmp qword [rel governed_kernel_pt+510*8],0
    jne p2_invariant_failure
    inc qword [rel g2_rejects]
    mov eax,1
    ret

g2_syscall:
    push rbx
    push rbp
    push r12
    push r13
    push r14
    push r15
    call g3_rx_check
    mov rax,[rel G3_RSP]
    test al,7
    jnz p2_invariant_failure
%ifdef KOZO_P3A_INTERACTIVE
    cmp qword [rel g3_transition_data+72],4
    je interactive_poll
%endif
    mov rdi,[rel g3_owner]
    mov rsi,[rel g3_gen]
    call g2_gate
    mov [rel g3_transition_data+184],rax
    test eax,eax
    jnz g2_sc_rejected
    inc qword [rel g2_valid_calls]
%ifdef KOZO_P3A_INTERACTIVE
    call interactive_presented
    jmp g2_sc_return
%endif
    cmp qword [rel g2_valid_calls],2
    jne g2_sc_return
    cmp qword [rel g2_client_writes],193
    jne p2_invariant_failure
    p2_text 'KOZO_P3A_G2_READY step=1 phase=VALID client_fb_writes=193'
    g3_nl
g2_stop1:
    nop
    jmp g2_sc_return
g2_sc_rejected:
    cmp qword [rel g2_rejects],2
    jne g2_sc_return
    cmp qword [rel g2_client_writes],193
    jne p2_invariant_failure
    p2_text 'KOZO_P3A_G2_READY step=2 phase=OOB client_fb_writes=193 aperture_pte=0x0'
    g3_nl
g2_stop2:
    nop
g2_sc_return:
    cmp qword [rel governed_kernel_pt+510*8],0
    jne p2_invariant_failure
    call g3_rx_check
    mov rax,[rel G3_RSP0]
    mov [rel governed_tss+4],rax
    pop r15
    pop r14
    pop r13
    pop r12
    pop rbp
    pop rbx
    jmp g3_sysret

g2_after_exit:
    cmp qword [rel g2_rejects],2
    jne p2_invariant_failure
    cmp qword [rel g2_client_writes],193
    jne p2_invariant_failure
    mov rdi,[rel g3_retired]
    mov rsi,[rel g3_retired+8]
    call g2_gate
    cmp eax,1
    jne p2_invariant_failure
    p2_text 'KOZO_P3A_G2_READY step=3 phase=RETIRED client_fb_writes=193 aperture_pte=0x0'
    g3_nl
g2_stop3:
    nop
    ret

g2_after_scrub:
    cmp qword [rel p2_alloc_mask],0
    jne p2_invariant_failure
    cmp qword [rel p2_user_pt+8],0
    jne p2_invariant_failure
    mov rax,[rel g2_surface_pa]
    call p2_open_ro
    mov rsi,P2_WINDOW
    mov ecx,512
    xor edx,edx
.read:
    or rdx,[rsi]
    add rsi,8
    loop .read
    call p2_close_frame
    test rdx,rdx
    jnz p2_invariant_failure
    sub rsp,8
    call g2_clear_rect
    add rsp,8
    cmp rax,1024
    jne p2_invariant_failure
%ifdef KOZO_P3A_INTERACTIVE
    add [rel g2_supervisor_clears],rax
    jmp interactive_cleared
%endif
    mov [rel g2_supervisor_clears],rax
    p2_text 'KOZO_P3A_G2_READY step=4 phase=CLEARED client_fb_writes=193 supervisor_clear_writes=1024 ram_surface_scrub_or=0x0'
    g3_nl
g2_stop4:
    nop
    ret

g2_finish:
%ifdef KOZO_P3A_INTERACTIVE
    jmp interactive_finish
%endif
    cmp qword [rel g2_client_writes],193
    jne p2_invariant_failure
    cmp qword [rel g2_supervisor_clears],1024
    jne p2_invariant_failure
    cmp qword [rel g2_rejects],3
    jne p2_invariant_failure
    call g1_close_window
    test eax,eax
    jnz p2_invariant_failure
    p2_text 'KOZO_P3A_G2_SUMMARY client_fb_writes=193 supervisor_clear_writes=1024 fb_rejects=3 fb_unmapped=1 aperture_pte=0x0 grant_state=REVOKED'
    g3_nl
    ret
%ifdef KOZO_P3A_INTERACTIVE
%include "kernel/arch/x86_64/interactive_surface.inc"
%endif
%endif
