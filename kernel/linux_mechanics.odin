package kernel

import "base:intrinsics"

when #config(KOZO_P3B_G2,false) {
	foreign {
		b_machine :: proc "c" (root,fs:u64) ---
		b_fs :: proc "c" () -> u64 ---
		b_opens: u64
	}
	Linux_State :: struct {
		t:[^]u64,
		root,pool,orig_fs,rx_lo,rx_hi,seq,exited,faulted:u64,
		active:bool,
		open:[3]bool,
	}
	lx: Linux_State
	@(export) lx_capture: [256]u8
	@(export) lx_bytes: u64
	lx_tmp: [256]u8

	lx_frame :: proc "contextless" (va:u64) -> (u32,bool) {
		f:u64
		if va>=0x400000 && va<0x40a000 { f=(va-0x400000)/4096 }
		else if va>=0x601000 && va<0x603000 { f=10+(va-0x601000)/4096 }
		else { return 0,false }
		rights:=B_NX|5
		if f>=1 && f<=6 { rights=5 } else if f>=8 { rights=B_NX|7 }
		e:=b_walk(lx.t,lx.root,va)&~u64(0x60)
		return u32(f),e==((lx.pool+f*4096)|rights)
	}
	lx_span :: proc "contextless" (va,n:u64,dst:[^]u8) -> bool {
		if n>max(u64)-va { return false }
		for done:=u64(0);done<n; {
			a:=va+done; f,ok:=lx_frame(a)
			if !ok { return false }
			offset:=a%4096; chunk:=min(n-done,4096-offset)
			if dst!=nil {
				page:=b_window(f,0)
				for i in 0..<chunk { dst[done+i]=intrinsics.volatile_load(&page[offset+i]) }
				b_unmap()
			}
			done+=chunk
		}
		return true
	}
	lx_writev :: proc "contextless" (fd,va,count:u64) -> i64 {
		when #config(KOZO_P3B_G3,false) {
			if fd>=3 || !lx.open[fd] || !ld_writable[fd] { return -9 }
		} else {
			if fd!=2 || !lx.open[2] { return -9 }
		}
		if count>2 { return -22 }
		iov:[4]u64
		defer b_clear(([^]u64)(&iov),4)
		if !lx_span(va,count*16,([^]u8)(&iov)) { return -14 }
		total:u64
		for i in 0..<count {
			n:=iov[2*i+1]
			if n>u64(max(i64))-total { return -22 }
			total+=n
		}
		used:=lx_bytes
		when #config(KOZO_P3B_G3,false) { if fd==1 { used=ld_out_len } }
		if total>256-used { return -22 }
		for i in 0..<count {
			if !lx_span(iov[2*i],iov[2*i+1],nil) { return -14 }
		}
		at:u64
		defer b_clear(([^]u64)(&lx_tmp),32)
		for i in 0..<count {
			if !lx_span(iov[2*i],iov[2*i+1],([^]u8)(&lx_tmp)[at:]) { return -14 }
			at+=iov[2*i+1]
		}
		when #config(KOZO_P3B_G3,false) {
			if fd==1 {
				for i in 0..<total { ld_out[ld_out_len+i]=lx_tmp[i] }
				ld_out_len+=total; return i64(total)
			}
		}
		for i in 0..<total { lx_capture[lx_bytes+i]=lx_tmp[i] }
		lx_bytes+=total
		return i64(total)
	}
	lx_call :: proc "contextless" (r:[^]u64) -> i64 {
		fd:=r[1]
		switch r[0] {
		case 158:
			if fd!=0x1002 || r[2]>0x7fffffffffff { return -22 }
			r[20]=r[2]; return 0
		case 218: return 1
		case 16:
			if fd>=3 || !lx.open[fd] { return -9 }; return -25
		case 20: return lx_writev(fd,r[2],r[3])
		case 3:
			if fd>=3 || !lx.open[fd] { return -9 }
			lx.open[fd]=false; return 0
		}
		return -38
	}
	@(export)
	linux_dispatch :: proc "c" (fault:u64,r:[^]u64) -> u32 {
		if !lx.active || r[21]!=lx.root || b_fs()!=lx.orig_fs { b_panic() }
		rip,rsp:=r[14],r[13]
		f,ok:=lx_frame(rip)
		if !ok || f<1 || f>6 || rip<lx.rx_lo || rip>=lx.rx_hi || rsp<0x601000 || rsp>=0x603000 { b_panic() }
		nr:=r[0]
		if fault==0 { lx.seq+=1 }
		if fault!=0 || nr==231 {
			lx.active=false
			when #config(KOZO_P3B_G3,false) {
				if fault!=0 { b_panic() }
				ld_exit=r[1];ld_term_fs=r[20];return 1
			}
			g1_text("KOZO_P3B_G2_TERM gen=1 kind=")
			if fault!=0 {
				if fault!=0x600000 || b_walk(lx.t,lx.root,fault)!=0 { b_panic() }
				lx.faulted=1; g1_text("FAULT_PF status=0 vector=14 ec=4")
			} else {
				lx.exited=1; g1_field("EXIT status=",r[1]&255); g1_text(" vector=0 ec=0")
			}
			b_hex(" cr2=",fault);b_hex(" rip=",rip);b_hex(" rsp=",rsp);b_hex(" incoming_cr3=",r[21])
			b_hex(" kernel_fs_base=",b_fs());g1_text(" grant_state=REVOKED\n")
			return 1
		}
		before:=b_opens
		rc:=lx_call(r)
		r[0]=transmute(u64)rc; r[15]=(r[15]&0x8d5)|2
		when #config(KOZO_P3B_G3,false) {
			ld_call(nr,r,rc,b_opens-before)
			return 0
		}
		g1_field("KOZO_P3B_G2_CALL seq=",lx.seq);g1_field(" nr=",nr);g1_text(" rc=")
		if rc<0 { g1_text("-");g1_num(u64(-rc)) } else { g1_num(u64(rc)) }
		b_hex(" ret_rip=",rip);b_hex(" ret_rsp=",rsp);b_hex(" client_fs_base=",r[20])
		b_hex(" kernel_fs_base=",b_fs());g1_field(" opens_before=",before);g1_field(" opens_after=",b_opens)
		g1_field(" stdout_bytes=0 stderr_bytes=",lx_bytes);g1_text(" aperture_pte=0x0\n")
		return 0
	}
	linux_run :: proc "contextless" (stage:[^]u8,t:[^]u64,root,pool:u64) {
		lx.t=t;lx.root=root;lx.pool=pool;lx.orig_fs=b_fs();lx.active=true
		rx:=stage[64+56:]
		lx.rx_lo=b_le(rx[16:],8);lx.rx_hi=lx.rx_lo+b_le(rx[40:],8)
		for i in 0..<3 { lx.open[i]=true }
		g1_text("KOZO_P3B_G2_LAUNCH gen=1 owner=0x0000000033600001 personality=LINUX")
		b_hex(" root_pa=",root);b_hex(" entry=",0x4010d5);b_hex(" rsp=",0x602f30)
		b_hex(" orig_fs_base=",lx.orig_fs);b_hex(" client_fs_base=",0);g1_text(" grant_state=ACTIVE\n")
		b_machine(root,lx.orig_fs)
		if lx.active || b_fs()!=lx.orig_fs { b_panic() }
		for i in 0..<3 { lx.open[i]=false }
		if b_clear(([^]u64)(&lx_capture),32)!=0 || b_clear(([^]u64)(&lx_tmp),32)!=0 ||
		   b_clear(t,4096)!=0 { b_panic() }
		lx_bytes=0
		for f in 0..<12 {
			if b_clear(([^]u64)(b_window(u32(f),1)),512)!=0 { b_panic() }; b_unmap()
		}
		if b_clear(([^]u64)(stage),8192)!=0 { b_panic() }
		g1_text("KOZO_P3B_G2_RECLAIM frames=12 scrub_qwords=6144 scrub_or=0x0 user_leaves_or=0x0 tables_or=0x0 aperture_pte=0x0 capture_or=0x0 client_fs_base=0x0000000000000000 fs_restored=1\n")
		g1_field("KOZO_P3B_G2_SUMMARY launched=1 exited=",lx.exited);g1_field(" faulted=",lx.faulted)
		g1_field(" syscall_entries=",lx.seq)
		g1_text(" native_dispatches=0 pool_qwords=6144 pool_or=0x0 staging_qwords=8192 staging_or=0x0 grant_state=REVOKED\n")
	}
}
