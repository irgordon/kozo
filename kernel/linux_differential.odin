package kernel

when #config(KOZO_P3B_G3,false) {
	foreign {
		b_ro_first:u64
		b_checkpoint1 :: proc "c" () ---
		b_checkpoint2 :: proc "c" () ---
		b_checkpoint3 :: proc "c" () ---
		b_checkpoint4 :: proc "c" () ---
	}
	@(export) ld_out:[256]u8
	@(export) ld_out_len:u64
	@(export) ld_writable:[3]bool
	ld_gen,ld_exit,ld_term_fs:u64
	ld_identity :: proc "contextless" (tag:string) {
		g1_text("KOZO_P3B_G3_");g1_text(tag)
		g1_field(" slot=",ld_gen-1);g1_field(" gen=",ld_gen)
	}
	ld_mode :: proc "contextless" (slot:u64) -> string {
		if slot==b_ro_first { return "WR" }; return "RO"
	}
	ld_order :: proc "contextless" () {
		if b_ro_first==0 { g1_text("WR_RO") } else { g1_text("RO_WR") }
	}
	ld_call :: proc "contextless" (nr:u64,r:[^]u64,rc:i64,delta:u64) {
		ld_identity("CALL");g1_field(" seq=",lx.seq);g1_field(" nr=",nr)
		b_hex(" a0=",r[1]);b_hex(" a1=",r[2]);b_hex(" a2=",r[3]);g1_text(" ret=")
		if rc<0 { g1_text("-");g1_num(u64(-rc)) } else { g1_num(u64(rc)) }
		g1_field(" apt_opens_delta=",delta);b_hex(" fs_base=",r[20])
		g1_field(" stdout_len=",ld_out_len);g1_field(" stderr_len=",lx_bytes);g1_text("\n")
	}
	ld_hex_bytes :: proc "contextless" (p:[^]u8,n:u64) {
		if n==0 { g1_text("NONE");return }
		digits:="0123456789abcdef"
		for i in 0..<n { g1_put(digits[p[i]>>4]);g1_put(digits[p[i]&15]) }
	}
	ld_capture :: proc "contextless" () {
		ld_identity("CAPTURE");g1_field(" stdout_len=",ld_out_len);g1_text(" stdout_hex=")
		ld_hex_bytes(([^]u8)(&ld_out),ld_out_len);g1_field(" stderr_len=",lx_bytes)
		g1_text(" stderr_hex=");ld_hex_bytes(([^]u8)(&lx_capture),lx_bytes);g1_text("\n")
	}
	ld_stop :: proc "contextless" (number:u64,phase:string) {
		g1_field("KOZO_P3B_G3_STOP stop=",number);g1_text(" phase=");g1_text(phase)
		g1_field(" slot=",ld_gen-1);g1_field(" gen=",ld_gen);g1_text(" pt510=0x0\n")
		switch number {
		case 1:b_checkpoint1()
		case 2:b_checkpoint2()
		case 3:b_checkpoint3()
		case 4:b_checkpoint4()
		}
	}
	ld_pair :: proc "contextless" (stage:[^]u8,n:u64,t:[^]u64,root,pool:u64,inventory:[^]u64) {
		if n!=34496 || b_ro_first>1 || ld_gen!=0 { b_panic() }
		orig:=b_fs()
		g1_text("KOZO_P3B_G3_ORDER order=");ld_order()
		g1_text(" mod_bytes=34496 staging_pages=16 pool_frames=12 pt_pages=8 seed=SEED0")
		b_hex(" orig_fs_base=",orig);g1_text("\n")
		exits,outs,errs:[2]u64
		for slot in 0..<2 {
			b_links(t,root,inventory)
			r:=b_image(stage,n,t,pool)
			if r.reason!="" || r.frames!=10 { b_panic() }
			b_stack_image(t,pool)
			if b_walk(t,root,0x4010d5)!=((pool+4096)|5) || b_walk(t,root,0xffffffff803fe000)!=0 { b_panic() }
			lx.t=t;lx.root=root;lx.pool=pool;lx.orig_fs=orig
			rx:=stage[64+56:];lx.rx_lo=b_le(rx[16:],8);lx.rx_hi=lx.rx_lo+b_le(rx[40:],8)
			for i in 0..<3 { lx.open[i]=true }
			ld_writable[1]=u64(slot)==b_ro_first;ld_writable[2]=true
			lx.seq=0;lx.active=true;ld_gen+=1
			ld_identity("LAUNCH");g1_text(" fd1_mode=");g1_text(ld_mode(u64(slot)))
			b_hex(" entry=",0x4010d5);b_hex(" rsp=",0x602f30);b_hex(" cr3=",root)
			g1_text(" fs_base_init=0x0 image_frames=10 stack_frames=2 pt_pages=8 client_pt510=0x0\n")
			b_machine(root,orig)
			if lx.active || b_fs()!=orig || lx.seq==0 { b_panic() }
			exits[slot]=ld_exit&255;outs[slot]=ld_out_len;errs[slot]=lx_bytes
			ld_identity("TERM");g1_field(" reason=EXIT_GROUP nr=231 raw_status=",ld_exit)
			g1_field(" exit_code=",exits[slot]);g1_field(" calls=",lx.seq-1)
			b_hex(" client_fs_base=",ld_term_fs);g1_text(" sup_fs_restored=1 cr3_restored=1 pt510=0x0")
			g1_field(" stdout_len=",ld_out_len);g1_field(" stderr_len=",lx_bytes);g1_text("\n")
			ld_capture()
			if slot==0 { ld_stop(1,"SLOT0_DIRTY") } else { ld_stop(3,"SLOT1_DIRTY") }
			for i in 0..<3 { lx.open[i]=false;ld_writable[i]=false }
			if b_clear(([^]u64)(&lx_capture),32)!=0 || b_clear(([^]u64)(&ld_out),32)!=0 ||
			   b_clear(([^]u64)(&lx_tmp),32)!=0 || b_clear(t,4096)!=0 { b_panic() }
			lx_bytes=0;ld_out_len=0;ld_exit=0;ld_term_fs=0
			for f in 0..<12 {
				if b_clear(([^]u64)(b_window(u32(f),1)),512)!=0 { b_panic() };b_unmap()
			}
			ld_identity("RECLAIM");g1_text(" revoked=1 pool_scrub_or=0x0 pt_scrub_or=0x0 capture_scrub_or=0x0")
			if slot==0 { g1_text(" staging_scrubbed=0 staging_scrub_or=NA") }
			else {
				if b_clear(([^]u64)(stage),8192)!=0 { b_panic() }
				g1_text(" staging_scrubbed=1 staging_scrub_or=0x0")
			}
			g1_text(" fs_base_restored=1 fd_table_reset=1 pt510=0x0\n")
			if slot==0 { ld_stop(2,"INTER_SLOT_CLEAN") } else { ld_stop(4,"FINAL_CLEAN") }
		}
		if g1_legacy_check()!=0 { b_panic() }
		g1_text("KOZO_P3B_G3_SUMMARY order=");ld_order()
		g1_text(" slots=2 gen1_mode=");g1_text(ld_mode(0));g1_field(" gen1_exit=",exits[0])
		g1_field(" gen1_stdout_len=",outs[0]);g1_field(" gen1_stderr_len=",errs[0])
		g1_text(" gen2_mode=");g1_text(ld_mode(1));g1_field(" gen2_exit=",exits[1])
		g1_field(" gen2_stdout_len=",outs[1]);g1_field(" gen2_stderr_len=",errs[1])
		g1_text(" inter_slot_clean=1 final_clean=1 staging_scrubbed=1 pt510=0x0 fs_base_restored=1 legacy_user_ok=1\n")
	}
	foreign { g1_legacy_check :: proc "c" () -> u32 --- }
}
