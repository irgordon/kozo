bits 64
default rel
section .user_client_entry progbits alloc exec nowrite align=16
extern p1_client_main
global p1_client_entry, p1_client_syscall, p1_client_exit
global p1_client_trigger_guard_fault, p1_client_fault_load
p1_client_entry:
    call p1_client_main
    ud2
p1_client_syscall:
    mov eax, 1
    xor edi, edi
    syscall
    ret
p1_client_exit:
    mov eax, 2
    syscall
    ud2
p1_client_trigger_guard_fault:
p1_client_fault_load:
    mov rax, [rdi]
    ud2
