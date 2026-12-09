; Flat RX segment for the external Gate 2 probe ELF. Site addresses are
; recovered by the host from the exported flat-binary trailer, not guest logs.
bits 64
org 0x401000
times 0xd5 db 0xcc
%assign count 0
%macro invoke 2
    mov eax,%1
    %assign count count+1
site%[count]:
    syscall
    cmp rax,%2
    jne invalid
%endmacro
%define FSWORD 0x4097b8
%ifndef GUARD
%assign value 1
%macro sentinel 1
    mov %1,0xabc0000000000000+value
    %assign value value+1
%endmacro
    sentinel rdi
    sentinel rsi
    sentinel rdx
    sentinel r10
    sentinel r8
    sentinel r9
    sentinel rbx
    sentinel rbp
    sentinel r12
    sentinel r13
    sentinel r14
    sentinel r15
    invoke 65535,-38
%endif
    mov edi,0x1002
    mov esi,FSWORD
    invoke 158,0
    mov rax,0x6374726c46533021
    mov [fs:0],rax
    cmp [fs:0],rax
    jne invalid
%ifdef GUARD
terminal:
    mov rax,[abs 0x600000]
%else
    xor edi,edi
    invoke 158,-22
    mov edi,0x1002
    mov rsi,0xffff800000000000
    invoke 158,-22
    mov rsi,0x800000000000
    invoke 158,-22
    mov edi,0x4098f0
    invoke 218,1
    mov edi,1
    mov esi,0x5413
    invoke 16,-25
    mov esi,0x600000
    mov edx,1
    invoke 20,-9
    mov edi,2
    mov rdx,-1
    invoke 20,-22
    mov esi,0x601ff8
    mov qword [rsi],0x408ffe
    mov qword [rsi+8],-1
    mov edx,1
    invoke 20,-22
    mov rax,0x7fffffffffffffff
    mov [rsi+8],rax
    mov qword [rsi+16],0x409700
    mov qword [rsi+24],1
    mov edx,2
    invoke 20,-22
    mov esi,0x600000
    invoke 20,-14
    mov esi,0x601ff8
    mov qword [rsi+8],4
    mov qword [rsi+16],0x600000
    mov qword [rsi+24],2
    mov dword [abs 0x408ffe],0x44434241
    invoke 20,-14
    mov qword [rsi+16],0x409700
    mov word [abs 0x409700],0x4645
    invoke 20,6
    invoke 3,0
    invoke 3,-9
    invoke 16,-9
    invoke 20,-9
    mov edi,0x101
    mov eax,231
terminal:
    syscall
%endif
invalid:
    ud2
    db 'B2SITES:'
    dq count,terminal
%assign n 1
%rep count
    dq site%[n]
%assign n n+1
%endrep
