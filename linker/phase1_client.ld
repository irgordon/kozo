SECTIONS {
  .p1c_text ALIGN(4096) : AT(ADDR(.p1c_text) - KERNEL_VMA + KERNEL_LMA) {
    __p1c_text_start = .;
    *(.p1c_text)
    __p1c_text_end = .;
  }
  .p1c_rodata ALIGN(4096) : AT(ADDR(.p1c_rodata) - KERNEL_VMA + KERNEL_LMA) {
    __p1c_rodata_start = .;
    *(.p1c_rodata)
    __p1c_rodata_end = .;
  }
  .p1c_data (NOLOAD) : {
    __p1c_data_start = .;
    *(.p1c_data)
    __p1c_data_end = .;
  }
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
