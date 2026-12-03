; All addresses below are fixed by wire version 3. No user word is an address.
%define CONFIG_HEADER ((3 << 32) | FIXED_USER_REQUEST_VERSION)

%ifdef KOZO_CHAIN_FIXTURE
section .bss
alignb 8
chain_fixture_service_calls: resq 1
section .text
%endif

seed_fixed_user_operand:
    mov eax, [rel repeated_user_session_coordinator + REPEATED_USER_SESSION_ACTIVE_ORDINAL_OFFSET]
    cmp eax, 1
    je .valid
    cmp eax, 2
    jne chain_invalid
.valid:
    add eax, 6
    mov [rel expected_seeded_operand], rax
    mov rdi, FIXED_USER_SEEDED_OPERAND_VA
    mov [rdi], rax
    cmp rax, [rdi]
    jne chain_invalid
    cmp rax, [rel expected_seeded_operand]
    jne chain_invalid
    xor eax, eax
    ret

%macro require_zero_bytes 2
    mov rdi, %1
    mov ecx, %2
    xor eax, eax
    repe scasb
    jne chain_invalid
%endmacro

validate_chain_gaps:
    require_zero_bytes FIXED_USER_REQUEST_VA + FIXED_USER_REQUEST_SIZE, 88
    require_zero_bytes FIXED_USER_RESPONSE_VA + FIXED_USER_RESPONSE_SIZE, 32
%ifdef KOZO_FAULT_SESSION
    require_zero_bytes FIXED_USER_FIXTURE_SELECTOR_VA + 1, 71
%else
    require_zero_bytes FIXED_USER_FIXTURE_SELECTOR_VA, 72
%endif
    mov rsi, FIXED_USER_SEEDED_OPERAND_VA
    mov rax, [rel expected_seeded_operand]
    cmp rax, [rsi]
    jne chain_invalid
    xor eax, eax
    ret

validate_initial_chain_slots:
    require_zero_bytes FIXED_USER_RESPONSE_VA, FIXED_USER_RESPONSE_SIZE
    require_zero_bytes FIXED_USER_CONSUMPTION_RECORD_VA, FIXED_USER_CONSUMPTION_RECORD_SIZE
    require_zero_bytes FIXED_USER_QUERY_VA, 192
    jmp validate_chain_gaps

%macro match_retained_slot 3
    mov rsi, %1
    lea rdi, [rel %2]
    mov ecx, %3
    repe cmpsq
    jne chain_invalid
%endmacro

validate_retained_request:
    match_retained_slot FIXED_USER_REQUEST_VA, fixed_user_request_shadow, FIXED_USER_REQUEST_QWORDS
    jmp validate_chain_gaps

service_dependent_query:
    call validate_retained_request
    test eax, eax
    jnz chain_invalid
    require_zero_bytes FIXED_USER_CONFIG_RESPONSE_VA, 128
    require_zero_bytes FIXED_USER_QUERY_VA + 40, 24
    mov rsi, FIXED_USER_QUERY_VA
    lea rdi, [rel dependent_query_shadow]
    mov ecx, 8
    rep movsq
    match_retained_slot FIXED_USER_QUERY_VA, dependent_query_shadow, 8
    lea rsi, [rel dependent_query_shadow]
    mov rax, CONFIG_HEADER
    cmp rax, [rsi]
    jne chain_invalid
    mov rdx, [rel fixed_user_response_shadow + 88]
    cmp rdx, [rsi + 16]
    jne chain_invalid
    and edx, 1
    cmp rdx, [rsi + 8]              ; includes the reserved high dword
    jne chain_invalid
    mov rcx, [rel fixed_user_consumption_shadow + 32]
    cmp rcx, [rsi + 24]
    jne chain_invalid
    xor rax, rdx
    xor rax, rcx
    xor rax, [rsi + 16]
    cmp rax, [rsi + 32]
    jne chain_invalid

    mov edi, edx
    lea rsi, [rel config_response_shadow + 16]
%ifdef KOZO_CHAIN_FIXTURE
    inc qword [rel chain_fixture_service_calls]
%endif
    call evaluate_dependent_config_query
    test eax, eax
    jnz chain_invalid
    lea rsi, [rel config_response_shadow]
    mov rax, CONFIG_HEADER
    mov [rsi], rax
    mov eax, [rel dependent_query_shadow + 8]
    shl rax, 32                      ; K_OK in low dword
    mov [rsi + 8], rax
    mov rax, [rel fixed_user_consumption_shadow + 32]
    mov [rsi + 24], rax
    mov rdi, FIXED_USER_CONFIG_RESPONSE_VA
    mov ecx, 8
    rep movsq
    match_retained_slot FIXED_USER_CONFIG_RESPONSE_VA, config_response_shadow, 8
    xor eax, eax
    ret

validate_final_chain:
    call validate_retained_request
    test eax, eax
    jnz chain_invalid
    call fixed_user_response_matches_shadow
    test eax, eax
    jnz chain_invalid
    match_retained_slot FIXED_USER_CONSUMPTION_RECORD_VA, fixed_user_consumption_shadow, 6
    match_retained_slot FIXED_USER_QUERY_VA, dependent_query_shadow, 8
    match_retained_slot FIXED_USER_CONFIG_RESPONSE_VA, config_response_shadow, 8
    require_zero_bytes FIXED_USER_FINAL_RECORD_VA + 48, 16
    mov rsi, FIXED_USER_FINAL_RECORD_VA
    lea rdi, [rel final_consumption_shadow]
    mov ecx, 8
    rep movsq
    match_retained_slot FIXED_USER_FINAL_RECORD_VA, final_consumption_shadow, 8
    lea rsi, [rel final_consumption_shadow]
    mov rax, CONFIG_HEADER
    cmp rax, [rsi]
    jne chain_invalid
    mov edx, [rel dependent_query_shadow + 8]
    cmp [rsi + 8], edx
    jne chain_invalid
    cmp dword [rsi + 12], 1
    jne chain_invalid
    mov rax, [rel fixed_user_response_shadow + 88]
    cmp rax, [rsi + 16]
    jne chain_invalid
    lea rdi, [rel config_response_shadow]
    mov rax, [rdi + 16]
    cmp rax, [rsi + 24]
    jne chain_invalid
    xor rdx, rax
    xor rdx, [rel fixed_user_consumption_shadow + 32]
    cmp rdx, [rsi + 40]
    jne chain_invalid
    xor eax, eax
    mov ecx, 6
.digest:
    xor rax, [rdi]
    add rdi, 8
    loop .digest
    cmp rax, [rsi + 32]
    jne chain_invalid
    xor eax, eax
    ret

chain_invalid:
    mov eax, USER_RESPONSE_CONTENT_INVALID
    ret
