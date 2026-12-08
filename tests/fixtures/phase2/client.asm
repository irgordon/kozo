; External Gate 3 inputs only. Nothing from this object is linked into KOZO.
bits 64
default rel
%define PRIV 0x400000010000
%define EXCH 0x400000012000
%define GUARD 0x400000015000

section .text
%ifdef CLIENT_B
    times 64 db 0xcc
%endif
global client_entry, service_site, terminal_site
client_entry:
    mov r12, PRIV
    mov r13, EXCH
%ifdef CLIENT_B
    mov rax, [rel seed]
    cmp qword [rel accumulator], 0
    jne invalid
%else
    mov eax, 0x10203040
%endif
    mov [r12], rax
    mov edi, 1
    call service
    mov [r12+8], rax
%ifdef CLIENT_B
    add [rel accumulator], rax
    mov rax, [rel accumulator]
    add rax, [r12]
    xor rax, 0x0f0f
    add rax, 0x10000
    mov edi, 2
    call service
    add [rel accumulator], rax
    mov rdi, [rel accumulator]
%else
    mov rdi, [r12+8]
%endif
%ifdef CLIENT_FAULT
    mov rdi, GUARD
terminal_site:
    mov rax, [rdi]
%else
    mov eax, 2
terminal_site:
    syscall
%endif
invalid:
    ud2

service:
    mov [r13], rdi
    mov [r13+8], rdi
    mov [r13+16], rax
    mov qword [r13+24], 0
    mov eax, 1
    ; Keep the service return deliberately unaligned in each external image.
    align 8
    nop
service_site:
    syscall
    test rax, rax
    jnz invalid
    cmp qword [r13+128], 0
    jne invalid
    mov rcx, [r13+136]
    cmp rcx, [r13+8]
    jne invalid
    cmp qword [r13+152], 0
    jne invalid
    mov rax, [r13+144]
    ret

%ifdef CLIENT_B
section .rodata
seed: dq 0x20406080
section .data
    dq 0x4242
section .bss
accumulator: resq 1
%endif
