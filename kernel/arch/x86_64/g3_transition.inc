; Only this page, transition data, descriptor pages and hardware stacks
; are visible in the application's supervisor half.
global g3_launch_trampoline,g3_lstar,g3_pf,g3_sysret
extern g3_sc_dispatch,g3_pf_dispatch,g3_transition_data
extern g3_transition_panic
global g3_panic_stub
%define T g3_transition_data
g3_launch_trampoline:
    mov rsp,[rel T+16]
    push 0x1b
    mov rax,0x400000014ff0
    push rax
    push 2
    push 0x23
    push qword [rel T+24]
    mov ax,0x1b
    mov ds,ax
    mov es,ax
    xor eax,eax
    mov fs,ax
    mov gs,ax
    mov rax,[rel T+8]
    mov cr3,rax
    xor eax,eax
    xor ebx,ebx
    xor ecx,ecx
    xor edx,edx
    xor esi,esi
    xor edi,edi
    xor ebp,ebp
%assign n 8
%rep 8
    xor r%[n]d,r%[n]d
%assign n n+1
%endrep
    iretq
g3_lstar:
    mov [rel T+32],rsp
    mov [rel T+40],rcx
    mov [rel T+48],r11
    mov [rel T+72],rax
    mov [rel T+80],rdi
%ifdef KOZO_P3A_SURFACE
    mov [rel T+144],rsi
    mov [rel T+152],rdx
    mov [rel T+160],r10
    mov [rel T+168],r8
%endif
    mov [rel T+88],rbx
    mov [rel T+96],rbp
    mov [rel T+104],r12
    mov [rel T+112],r13
    mov [rel T+120],r14
    mov [rel T+128],r15
    mov r10,cr3
    mov [rel T+56],r10
    mov r10,[rel T]
    mov cr3,r10
    mov rsp,[rel T+16]
    mov ax,0x10
    mov ds,ax
    mov es,ax
    xor eax,eax
    mov fs,ax
    mov gs,ax
    mov rax,[rel T+72]
    mov rdi,[rel T+80]
    jmp g3_sc_dispatch
g3_sysret:
    mov ax,0x1b
    mov ds,ax
    mov es,ax
    mov rcx,[rel T+40]
    mov r11,[rel T+48]
    and r11d,0x8d5
    or r11d,2
    mov rax,[rel T+8]
    mov cr3,rax
    mov rbx,[rel T+88]
    mov rbp,[rel T+96]
    mov r12,[rel T+104]
    mov r13,[rel T+112]
    mov r14,[rel T+120]
    mov r15,[rel T+128]
%ifdef KOZO_P3A_SURFACE
    mov rax,[rel T+184]
%else
    xor eax,eax
%endif
    xor edi,edi
    xor esi,esi
    xor edx,edx
    xor r8d,r8d
    xor r9d,r9d
    xor r10d,r10d
    mov rsp,[rel T+32]
    o64 sysret
g3_pf:
    mov rax,cr3
    mov [rel T+56],rax
    mov rax,cr2
    mov [rel T+64],rax
    mov rax,[rel T]
    mov cr3,rax
    mov ax,0x10
    mov ss,ax
    mov ds,ax
    mov es,ax
    xor eax,eax
    mov fs,ax
    mov gs,ax
    jmp g3_pf_dispatch
g3_panic_stub:
    cli
    mov rax,[rel T]
    mov cr3,rax
    mov rsp,[rel T+16]
    jmp g3_transition_panic
    times 4096-($-$$) db 0xcc
