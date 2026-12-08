; Selector-only Limine rev-0 requests. The parser retains physical geometry,
; never a pointer into the bootstrap address space.
section .limine_requests progbits alloc write align=8
%macro g1_request 3
%1: dq 0xc7b1dd30df4c8b88,0x0a82e883a194f07b,%2,%3,0,0
%endmacro
g1_request g1_framebuffer,0x9d5827dcd881dd75,0xa3148604f6fab11b
g1_request g1_hhdm,0x48dcf1cb8ad2b852,0x63984e959a98244b
g1_request g1_memmap,0x67cf3d9d378a806f,0xe304acdfc50c3c62

section .bss
alignb 4096
g1_pt: resq 1024

section .text
extern g1_geometry,g1_frame
g1_capture:
    push rbp
    mov rbp,rsp
    and rsp,-16
    xor edi,edi
    xor esi,esi
    xor edx,edx
    xchg rdi,[rel g1_framebuffer+40]
    xchg rsi,[rel g1_hhdm+40]
    xchg rdx,[rel g1_memmap+40]
    call g1_geometry
    xor edi,edi
    xor esi,esi
    xor edx,edx
    xor ecx,ecx
    xor r8d,r8d
    xor r9d,r9d
    xor r10d,r10d
    xor r11d,r11d
    leave
    ret

global g1_open_window,g1_close_window,g1_fence,g1_clean,g1_legacy
g1_fence:
    mfence
    ret
g1_legacy:
    jmp validate_fixed_user_mapping_policy
g1_clean:
    mov rax,[rel governed_kernel_pt+510*8]
    or rax,[rel g1_framebuffer+40]
    or rax,[rel g1_hhdm+40]
    or rax,[rel g1_memmap+40]
    ret

; Governed PD[2..3], VA 0xffffffff80400000. Never reuse the client aperture.
g1_open_window:
    mov rax,cr3
    cmp rax,[rel governed_page_table_root_physical]
    jne .bad
    call g1_clean
    test rax,rax
    jnz .bad
    cmp qword [rel governed_kernel_pd+16],0
    jne .bad
    cmp qword [rel governed_kernel_pd+24],0
    jne .bad
    push rbx
    mov eax,1
    cpuid
    pop rbx
    bt edx,16
    jnc .bad
    mov ecx,0x277
    rdmsr
    shr eax,24                      ; 4 KiB PTE PAT=0, PCD=PWT=1: entry 3
    jnz .bad
    mov rcx,[rel g1_frame+32]       ; validated page count
    lea rdi,[rel g1_pt]
    mov rax,[rel g1_frame]
    bts rax,63
    or rax,0x1b
.fill:
    stosq
    add rax,PAGE_SIZE
    loop .fill
    lea rdi,[rel g1_pt]
    call physical_for_kernel_virtual
    or rax,3
    mov [rel governed_kernel_pd+16],rax
    cmp qword [rel g1_frame+32],512
    jbe .verify
    add rax,PAGE_SIZE
    mov [rel governed_kernel_pd+24],rax
.verify:
    mov rax,cr3
    mov cr3,rax
%macro g1_child 3
    lea rdi,[rel %3]
    call physical_for_kernel_virtual
    or rax,3
    mov rdx,[rel %1+8*%2]
    and rdx,~0x20                     ; ignore hardware-accessed only
    cmp rax,rdx
    jne .invalid
%endmacro
    g1_child governed_pml4,511,governed_kernel_pdpt
    g1_child governed_kernel_pdpt,510,governed_kernel_pd
    g1_child governed_kernel_pd,2,g1_pt
    cmp qword [rel g1_frame+32],512
    jbe .one
    g1_child governed_kernel_pd,3,g1_pt+4096
.one:
    xor esi,esi
    lea rdi,[rel g1_pt]
.leaf:
    xor ecx,ecx
    cmp rsi,[rel g1_frame+32]
    jae .compare
    mov rcx,rsi
    shl rcx,12
    add rcx,[rel g1_frame]
    bts rcx,63
    or rcx,0x1b
.compare:
    cmp [rdi+rsi*8],rcx
    jne .invalid
    inc esi
    cmp esi,1024
    jb .leaf
    xor eax,eax
    ret
.invalid:
    call g1_close_window
.bad:
    mov eax,1
    ret

g1_close_window:
    xor eax,eax
    mov [rel governed_kernel_pd+16],rax
    mov [rel governed_kernel_pd+24],rax
    lea rdi,[rel g1_pt]
    mov ecx,1024
    rep stosq
    mov rdx,cr3
    mov cr3,rdx
    lea rdi,[rel g1_pt]
    mov ecx,1024
    repe scasq
    jne .bad
    or rax,[rel governed_kernel_pd+16]
    or rax,[rel governed_kernel_pd+24]
    ret
.bad:
    mov eax,1
    ret
