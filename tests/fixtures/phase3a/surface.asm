; External native visual client. No symbol from this file enters kozo.elf.
bits 64
default rel
%define EXCH 0x400000012000

section .text
global client_entry, surface_page, present_interior, present_corner
global reject_right, reject_bottom, client_exit
client_entry:
    mov r12,EXCH
    mov r13,surface_page
    mov r14d,0x00a0e050
    mov ecx,1024
    mov rdi,r13
    rep stosd
    mov r14d,0x00f04020
    lea rdi,[r13+4*(4+4*32)]
    mov ecx,12
.interior_row:
    push rcx
    mov ecx,16
    mov eax,r14d
    rep stosd
    add rdi,64
    pop rcx
    loop .interior_row
    mov dword [r13+4*1023],0x0010c0f0

    ; Request: action, surface VA, x, y, w, h. Guest never supplies MMIO VA.
    mov qword [r12+0],1
    mov [r12+8],r13
    mov qword [r12+16],4
    mov qword [r12+24],4
    mov qword [r12+32],16
    mov qword [r12+40],12
    mov eax,3
    mov edi,4
    mov esi,4
    mov edx,16
    mov r10d,12
    mov r8,r13
present_interior:
    syscall
    test eax,eax
    jnz invalid
    mov qword [r12+16],31
    mov qword [r12+24],31
    mov qword [r12+32],1
    mov qword [r12+40],1
    mov eax,3
    mov edi,31
    mov esi,31
    mov edx,1
    mov r10d,1
    mov r8,r13
present_corner:
    syscall
    test eax,eax
    jnz invalid

    ; Contrasting last pixel makes a partial OOB write visible.
    mov dword [r13+4*1023],0x00ffffff
    mov qword [r12+32],2
    mov eax,3
    mov edi,31
    mov esi,31
    mov edx,2
    mov r10d,1
    mov r8,r13
reject_right:
    syscall
    test eax,eax
    jz invalid
    mov qword [r12+32],1
    mov qword [r12+40],2
    mov eax,3
    mov edi,31
    mov esi,31
    mov edx,1
    mov r10d,2
    mov r8,r13
reject_bottom:
    syscall
    test eax,eax
    jz invalid
    xor edi,edi
    mov eax,2
client_exit:
    syscall
invalid:
    ud2

section .bss
align 4096
surface_page: resb 4096
