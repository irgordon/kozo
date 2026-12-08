package kernel

when #config(KOZO_PHASE1_LIFECYCLE, false) {

Phase1_Receipt :: struct #packed {
	source_kind:    u64,
	term_kind:      u64,
	odin_calls:     u64,
	copyout_count:  u64,
	scrub_verified: u64,
	revoked_rc:     u64,
}

foreign {
	p1c_emit_continuation_asm :: proc "c" (receipt: ^Phase1_Receipt, cont_count: u64) ---
}

@(private="file")
phase1_continuation_arrivals: u64 = 0

@(export, link_name="phase1_odin_service_eval")
phase1_odin_service_eval :: proc "c" (
	op: u64,
	seq: u64,
	operand: u64,
	call1_salt: u64,
	out_value: ^u64,
) -> u32 {
	if out_value == nil {
		return 1
	}
	if op == 1 && seq == 1 {
		out_value^ = (operand ~ call1_salt) + 0x0100
		return 0
	}
	if op == 2 && seq == 2 {
		out_value^ = (operand ~ 0x0001_0003) + 0x0200
		return 0
	}
	return 2
}

@(export, link_name="complete_phase1_client_lifecycle")
complete_phase1_client_lifecycle :: proc "c" (receipt: ^Phase1_Receipt) -> u32 {
	if receipt == nil {
		return RUNTIME_CAPABILITY_EXECUTION_FAILURE
	}
	phase1_continuation_arrivals += 1
	if phase1_continuation_arrivals != 1 {
		return RUNTIME_CAPABILITY_EXECUTION_FAILURE
	}
	if receipt.scrub_verified != 1 || receipt.revoked_rc != 1 {
		return RUNTIME_CAPABILITY_EXECUTION_FAILURE
	}
	p1c_emit_continuation_asm(receipt, phase1_continuation_arrivals)
	return RUNTIME_PROGRESSION_OK
}

}
