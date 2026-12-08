SECTIONS {
  .user_client_code : {
    *(.user_client_entry)
    *(.text .text.*)
    *(.rodata .rodata.*)
  }
  /DISCARD/ : { *(.comment .eh_frame .note.*) }
}
