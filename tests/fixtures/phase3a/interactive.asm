; Two distinct external modules, linked separately. Event index never selects a color.
bits 64
default rel
global client_entry,surface_page,poll_site,present_site,exit_site
section .text
client_entry:
%ifdef SUCCESSOR
    call empty
    mov ebx,0xf0f0f0
    mov ebp,0x381048
    call paint
%else
    mov ebx,0x505050
    mov ebp,0x707070
    call paint
    mov r12d,2
.next:
    call empty
    mov r13d,1000000
.wait:
    call poll
    test eax,eax
    jnz .key
    dec r13d
    jnz .wait
    jmp invalid
.key:
    mov ebx,0xe41820
    mov ebp,0xf4c018
    cmp eax,0x1e
    je .draw
    cmp eax,0x30
    jne invalid
    mov ebx,0x1434f0
    mov ebp,0x14d82c
.draw:
    call paint
    dec r12d
    jnz .next
%endif
    xor edi,edi
    mov eax,2
exit_site:
    syscall
invalid:
    ud2
empty:
    call poll
    test eax,eax
    jnz invalid
    ret
poll:
    mov eax,4
poll_site:
    syscall
    ret
paint:
    lea rdi,[rel surface_page]
    mov esi,32
.row:
    mov eax,ebx
    mov ecx,16
    rep stosd
    mov eax,ebp
    mov ecx,16
    rep stosd
    dec esi
    jnz .row
    xor edi,edi
    xor esi,esi
    mov edx,32
    mov r10d,32
    lea r8,[rel surface_page]
    mov eax,3
present_site:
    syscall
    test eax,eax
    jnz invalid
    ret
section .bss
align 4096
surface_page: resb 4096
