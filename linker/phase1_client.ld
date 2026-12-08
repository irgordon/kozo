SECTIONS {
  .user_client_code ALIGN(4096) : AT(ADDR(.user_client_code) - KERNEL_VMA + KERNEL_LMA) {
    __phase1_client_code_start = .;
    KEEP(*phase1_client_bundle.o(.user_client_code))
    __phase1_client_body_end = .;
    . = ALIGN(4096);
    __phase1_client_code_end = .;
  } =0xcccccccc
  p1_client_fault_load_offset = p1_client_fault_load - __phase1_client_code_start;
  ASSERT(SIZEOF(.user_client_code) == 4096, "invalid client page")
}
INSERT BEFORE .user_probe_data;
