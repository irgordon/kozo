package kernel

import "base:intrinsics"

Timer_Frame :: struct {
	registers: [15]u64, // Last pushed register first.
	rip, cs, flags, rsp, ss: u64,
}
#assert(size_of(Timer_Frame) == 160)

Timer_Window :: struct {
	armed, entries, stage, expected_rip, pending: u64,
	isr_before, irr_inside, masked_lvt, stopped_count, isr_after: u64,
	frame: Timer_Frame,
	pre_entry_flags, pre_entry_count: u64,
}
#assert(offset_of(Timer_Window, frame) == 80)
#assert(offset_of(Timer_Window, pre_entry_flags) == 240)
#assert(offset_of(Timer_Frame, rip) == 120)
@(export)
timer_window: Timer_Window

timer_mmio :: proc "contextless" (offset: uintptr) -> ^u32 {
	return (^u32)(uintptr(0xffffffff803ff000) + offset)
}

@(export)
handle_bounded_timer :: proc "c" (frame: ^Timer_Frame) -> u32 {
	if timer_window.armed != 1 || timer_window.entries != 0 || timer_window.stage != 0 {
		return 1
	}
	if frame.cs != 0x23 || frame.ss != 0x1b || frame.rsp != 0x400000002ff0 ||
	   frame.rip != timer_window.expected_rip || (frame.flags != 0xa97 && frame.flags != 0x10a97) {
		return 2
	}
	for reg, index in frame.registers {
		if reg != 0x51ac000000000001 + u64(14-index) {
			return 3
		}
	}
	timer_window.frame = frame^
	intrinsics.volatile_store(&timer_window.entries, 1)
	intrinsics.volatile_store(&timer_window.stage, 1)
	intrinsics.volatile_store(timer_mmio(0x320), 0x10020)
	intrinsics.volatile_store(timer_mmio(0x380), 0)
	timer_window.masked_lvt = u64(intrinsics.volatile_load(timer_mmio(0x320)))
	timer_window.stopped_count = u64(intrinsics.volatile_load(timer_mmio(0x380)))
	if timer_window.masked_lvt != 0x10020 || timer_window.stopped_count != 0 {
		return 5
	}
	timer_window.isr_before = u64(intrinsics.volatile_load(timer_mmio(0x110)))
	timer_window.irr_inside = u64(intrinsics.volatile_load(timer_mmio(0x210)))
	if timer_window.isr_before & 1 == 0 || timer_window.irr_inside & 1 != 0 {
		return 4
	}
	intrinsics.volatile_store(&timer_window.stage, 2)
	intrinsics.volatile_store(timer_mmio(0xb0), 0)
	timer_window.isr_after = u64(intrinsics.volatile_load(timer_mmio(0x110)))
	if timer_window.isr_after & 1 != 0 {
		return 6
	}
	intrinsics.volatile_store(&timer_window.stage, 3)
	return 0
}
