; Gate 2 only. No stack access at LSTAR until both FS base and CR3 are safe.
%define S b_scratch
%define SUP S+128
%define APP S+136
%define SP S+144
%define ORIGFS S+152
%define USERFS S+160
%define INCOMING S+168
%macro setfs 1
    mov rax,%1
    mov rdx,rax
    shr rdx,32
    mov ecx,0xc0000100
    wrmsr
%endmacro
b_iret:
    lea rsp,[rel b_stack+4096]
    push 0x1b
    push 0x602f30
    push 2
    push 0x23
    push 0x4010d5
    mov ax,0x1b
    mov ds,ax
    mov es,ax
    setfs 0
    mov rax,[rel APP]
    mov cr3,rax
%macro zero 1
    xor %1,%1
%endmacro
    zero eax
    zero ebx
    zero ecx
    zero edx
    zero edi
    zero esi
    zero ebp
%assign i 8
%rep 8
    zero r%[i]d
%assign i i+1
%endrep
    iretq
%macro userregs 1
%if %1
    mov [rel S+0],rax
    mov [rel S+8],rdi
    mov [rel S+16],rsi
    mov [rel S+24],rdx
    mov [rel S+32],r10
    mov [rel S+40],r8
    mov [rel S+48],r9
    mov [rel S+56],rbx
    mov [rel S+64],rbp
    mov [rel S+72],r12
    mov [rel S+80],r13
    mov [rel S+88],r14
    mov [rel S+96],r15
    mov [rel S+104],rsp
    mov [rel S+112],rcx
    mov [rel S+120],r11
%else
    mov rax,[rel S+0]
    mov rdi,[rel S+8]
    mov rsi,[rel S+16]
    mov rdx,[rel S+24]
    mov r10,[rel S+32]
    mov r8,[rel S+40]
    mov r9,[rel S+48]
    mov rbx,[rel S+56]
    mov rbp,[rel S+64]
    mov r12,[rel S+72]
    mov r13,[rel S+80]
    mov r14,[rel S+88]
    mov r15,[rel S+96]
    mov rsp,[rel S+104]
    mov rcx,[rel S+112]
    mov r11,[rel S+120]
%endif
%endmacro
b_lstar:
    userregs 1
    mov rax,cr3
    mov [rel INCOMING],rax
    setfs [rel ORIGFS]
    mov rax,[rel SUP]
    mov cr3,rax
    mov rsp,[rel SP]
    mov ax,0x10
    mov ds,ax
    mov es,ax
    xor edi,edi
    jmp b_dispatch
b_ret:
    mov ax,0x1b
    mov ds,ax
    mov es,ax
    setfs [rel USERFS]
    mov rax,[rel APP]
    mov cr3,rax
    userregs 0
    o64 sysret
b_pf:
    mov rax,cr3
    mov [rel INCOMING],rax
    setfs [rel ORIGFS]
    mov rax,[rel SUP]
    mov cr3,rax
    mov ax,0x10
    mov ss,ax
    mov ds,ax
    mov es,ax
    lea rax,[rel b_stack+4096-48]
    cmp rsp,rax
    jne b_panic
    cmp qword [rsp+16],0x23
    jne b_panic
    cmp qword [rsp+40],0x1b
    jne b_panic
    cmp qword [rsp],4
    jne b_panic
    mov rax,[rsp+8]
    mov [rel S+112],rax
    mov rax,[rsp+32]
    mov [rel S+104],rax
    mov rdi,cr2
    cmp rdi,0x600000
    jne b_panic
    mov rsp,[rel SP]
    jmp b_dispatch
b_sink:
    setfs [rel ORIGFS]
    mov rax,[rel SUP]
    mov cr3,rax
    jmp b_panic
    times 4096-($-$$) db 0xcc

section .bss
alignb 8
global b_opens
b_opens: resq 1
b_msrs: resq 5
b_idt: resq 6
b_rsp0: resq 1
section .text
extern linux_dispatch
global b_machine,b_fs,b_after,b_governed
b_fs:
    mov ecx,0xc0000100
    rdmsr
    shl rdx,32
    or rax,rdx
    ret
b_machine:
    mov rax,cr4
    test eax,(1<<17)|(1<<7)
    jnz b_panic
    cmp qword [rel governed_kernel_pt+510*8],0
    jne b_panic
    push rbx
    push rbp
    push r12
    push r13
    push r14
    push r15
    sub rsp,8
    mov [rel SP],rsp
    mov [rel APP],rdi
    mov [rel ORIGFS],rsi
    mov rax,cr3
    mov [rel SUP],rax
    mov rax,[rel governed_tss+4]
    mov [rel b_rsp0],rax
    lea rax,[rel b_stack+4096]
    mov [rel governed_tss+4],rax
    lea rdi,[rel b_msrs]
    mov ecx,0xc0000080
.save:
    rdmsr
    shl rdx,32
    or rax,rdx
    stosq
    inc ecx
    cmp ecx,0xc0000085
    jb .save
%macro gate 3
    lea rsi,[rel governed_idt+16*%1]
%if %1==8
    cmp dword [rsi+2],0x8e010008
%else
    cmp dword [rsi+2],0x8e000008
%endif
    jne b_panic
    lea rdi,[rel b_idt+16*%2]
    movsq
    movsq
    lea rax,[rel %3]
    mov [rsi-16],ax
    shr rax,16
    mov [rsi-10],ax
    shr rax,16
    mov [rsi-8],eax
%endmacro
    gate 8,0,b_sink
    gate 13,1,b_sink
    gate 14,2,b_pf
    mov ecx,0xc0000080
    rdmsr
    or eax,1
    wrmsr
    inc ecx
    xor eax,eax
    mov edx,0x00100008
    wrmsr
    inc ecx
    lea rax,[rel b_lstar]
    mov rdx,rax
    shr rdx,32
    wrmsr
    mov ecx,0xc0000084
    mov eax,0x57700
    xor edx,edx
    wrmsr
    jmp b_iret
b_dispatch:
    cld
    mov rax,[rel INCOMING]
    cmp rax,[rel APP]
    jne b_panic
    mov rax,cr3
    cmp rax,[rel SUP]
    jne b_panic
b_governed:
    lea rsi,[rel S]
    call linux_dispatch
    cmp qword [rel governed_kernel_pt+510*8],0
    jne b_panic
    test eax,eax
    jz b_ret
    lea rsi,[rel b_msrs]
    mov ecx,0xc0000080
.restore:
    lodsq
    mov rdx,rax
    shr rdx,32
    wrmsr
    rdmsr
    shl rdx,32
    or rax,rdx
    cmp rax,[rsi-8]
    jne b_panic
    inc ecx
    cmp ecx,0xc0000085
    jb .restore
%macro ungate 2
    lea rsi,[rel b_idt+16*%2]
    lea rdi,[rel governed_idt+16*%1]
    movsq
    movsq
    sub rsi,16
    sub rdi,16
    mov ecx,2
    repe cmpsq
    jne b_panic
%endmacro
    ungate 14,2
    ungate 13,1
    ungate 8,0
    mov rax,[rel b_rsp0]
    mov [rel governed_tss+4],rax
    cmp rax,[rel governed_tss+4]
    jne b_panic
    lea rdi,[rel S]
    xor eax,eax
    mov ecx,512
    rep stosq
    lea rdi,[rel b_stack]
    mov ecx,512
    rep stosq
b_after:
    add rsp,8
    pop r15
    pop r14
    pop r13
    pop r12
    pop rbp
    pop rbx
    ret
