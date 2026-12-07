; Numeric LE integer mnemonics, not ASCII byte strings in memory.
%define SERVICE_VA 0x400000001000
%define REQ_HEADER 0x000200014b5a3332
%define RESP_HEADER 0x0000000152533332
%define WIT_HEADER 0x0000000157543332
%macro service_request 2
    mov rax,SERVICE_VA
    mov rdx,REQ_HEADER
    mov [rax],rdx
    mov qword [rax+8],%1
    mov qword [rax+16],0
    mov qword [rax+24],0
    mov rax,(%2 << 48) + 1
    mov rbx,(%2 << 48) + 2
    mov rcx,(%2 << 48) + 3
    mov rdx,(%2 << 48) + 4
    mov rbp,(%2 << 48) + 5
    mov rsi,(%2 << 48) + 6
    mov rdi,(%2 << 48) + 7
    mov r8,(%2 << 48) + 8
    mov r9,(%2 << 48) + 9
    mov r10,(%2 << 48) + 10
    mov r11,(%2 << 48) + 11
    mov r12,(%2 << 48) + 12
    mov r13,(%2 << 48) + 13
    mov r14,(%2 << 48) + 14
    mov r15,(%2 << 48) + 15
%endmacro
%macro service_consume 0
    mov r12,SERVICE_VA
    mov rax,[r12+0x80]
    mov rdx,[r12+0x88]
    mov rsi,[r12+0x90]
    mov r9,[r12+0x98]
    lea r8,[rax+r9+0x05010000]
    lea r10,[rdx+rsi*4+0x3201]
    lea r11,[rsi+rdx*8+0x3202]
    mov [r12+0x100],r8
    mov [r12+0x108],r10
    mov [r12+0x110],r11
    mov qword [r12+0x118],0
%endmacro
