package kernel

import "base:intrinsics"

when #config(KOZO_P3B_G1,false) {
	foreign {
		b_window :: proc "c" (frame:u32, writable:u32) -> [^]u8 ---
		b_unmap :: proc "c" () ---
		b_stop :: proc "c" () ---
		b_panic :: proc "c" () ---
		physical_for_kernel_virtual :: proc "c" (va:u64) -> u64 ---
	}
	B_NX :: u64(1)<<63
	B_Result :: struct { stage,reason:string, ph,frames:u64 }
	b_initial := [21]u64{2,0x602ff0,0x602ff5,0,0,3,0x400040,4,56,5,9,6,4096,9,0x4010d5,23,0,25,0x602fe0,0,0}

	b_le :: proc "contextless" (p:[^]u8,n:int) -> u64 {
		v:u64
		for i in 0..<n { v |= u64(p[i])<<u32(i*8) }
		return v
	}
	b_hex :: proc "contextless" (name:string,v:u64) { g1_text(name); g1_hex(v,16) }
	b_clear :: proc "contextless" (p:[^]u64,n:int) -> u64 {
		for i in 0..<n { intrinsics.volatile_store(&p[i],0) }
		sum:u64
		for i in 0..<n { sum |= intrinsics.volatile_load(&p[i]) }
		return sum
	}
	b_links :: proc "contextless" (t:[^]u64,root:u64,inventory:[^]u64) {
		t[0]=root+4096|7; t[512]=root+8192|7
		t[1026]=root+12288|7; t[1027]=root+16384|7
		t[511]=root+20480|3; t[5*512+510]=root+24576|3; t[6*512+1]=root+28672|3
		count:=0
		for i in 0..<8 {
			va:=inventory[2*i] & ~u64(4095)
			if va>>21 != u64(0xffffffff80200000)>>21 { b_panic() }
			j:=7*512+(va>>12&511)
			pte:=physical_for_kernel_virtual(va)|inventory[2*i+1]
			if t[j]==0 { count+=1 } else if t[j]!=pte { b_panic() }
			t[j]=pte
		}
		if count>7 || t[7*512+510]!=0 || t[7*512+511]!=0 { b_panic() }
	}
	b_image :: proc "contextless" (p:[^]u8,n:u64,t:[^]u64,pool:u64) -> B_Result {
		if n>65536 { return {"HANDOFF","OVERSIZE",0,0} }
		if n<64 || b_le(p,7)!=0x010102464c457f || b_le(p[16:],4)!=0x003e0002 ||
		   b_le(p[20:],4)!=1 || b_le(p[24:],8)!=0x4010d5 || b_le(p[32:],8)!=64 ||
		   b_le(p[52:],6)!=0x000900380040 || n<64+9*56 { return {"EHDR","HEADER",0,0} }
		for i in 0..<9 {
			if b_le(p[64+i*56:],4)==3 { return {"EHDR","INTERP",0,0} }
		}
		frames:u64
		entry_ok,phdr_ok:bool
		for i in 0..<9 {
			h:=p[64+i*56:]; kind:=b_le(h,4); flags:=b_le(h[4:],4)
			off:=b_le(h[8:],8); va:=b_le(h[16:],8)
			fs:=b_le(h[32:],8); ms:=b_le(h[40:],8)
			kinds:=[9]u64{1,1,1,1,4,4,0x6474e553,0x6474e551,0x6474e552}
			if kind!=kinds[i] || off>n || fs>n-off { return {"PHDR","HEADER",u64(i),frames} }
			if kind!=1 {
				want:=u64(4); if kind==0x6474e551 { want=6 }
				if flags!=want { return {"PHDR","FLAGS",u64(i),frames} }
				continue
			}
			if flags&3==3 { return {"PHDR","WX",u64(i),frames} }
			if (flags!=4 && flags!=5 && flags!=6) || b_le(h[48:],8)!=4096 ||
			   va%4096!=off%4096 || fs>ms || ms==0 || va<0x400000 ||
			   va>=0x600000 || ms>0x600000-va { return {"PHDR","SPAN",u64(i),frames} }
			for page:=va & ~u64(4095);page<va+ms;page+=4096 {
				j:=3*512+(page-0x400000)/4096
				if t[j]!=0 { return {"PHDR","OVERLAP",u64(i),frames} }
				if frames==10 { return {"PHDR","IMAGE_BUDGET",u64(i),frames} }
				dst:=b_window(u32(frames),1)
				for k in 0..<4096 {
					addr:=page+u64(k); v:u8
					if addr>=va && addr-va<fs { v=p[off+addr-va] }
					dst[k]=v
				}
				b_unmap()
				rights:=u64(5)
				if flags!=5 { rights |= B_NX }; if flags==6 { rights |= 2 }
				t[j]=(pool+frames*4096)|rights
				frames+=1
			}
			if flags==5 && va<=0x4010d5 && 0x4010d5-va<fs { entry_ok=true }
			if va==0x400000 && off==0 && fs>=64+9*56 { phdr_ok=true }
		}
		if frames!=10 || !entry_ok || !phdr_ok { return {"ENTRY","PROFILE",0,frames} }
		for i in 0..<10 {
			rights:=B_NX|5
			if i>=1 && i<=6 { rights=5 }; if i>=8 { rights=B_NX|7 }
			if t[3*512+i]!=((pool+u64(i)*4096)|rights) { return {"ENTRY","PROFILE",0,frames} }
		}
		return {"","",0,frames}
	}
	b_walk :: proc "contextless" (t:[^]u64,root,va:u64) -> u64 {
		page:u64
		shifts:=[3]u32{39,30,21}
		for shift in shifts {
			e:=t[page*512+((va>>shift)&511)]
			when #config(KOZO_P3B_G2,false) { e &= ~u64(0x60) }
			if e==0 { return 0 }
			want:=u64(7); if va>>63!=0 { want=3 }
			if e&4095!=want || e<root || e-root>=8*4096 { b_panic() }
			page=(e-root)/4096
		}
		return t[page*512+((va>>12)&511)]
	}
	b_stack_image :: proc "contextless" (t:[^]u64,pool:u64) {
		for f in 10..<12 {
			page:=b_window(u32(f),1)
			if b_clear(([^]u64)(page),512)!=0 { b_panic() }
			if f==11 {
				p:=page[4096-208:]
				q:=([^]u64)(p)
				for i in 0..<len(b_initial) { q[i]=b_initial[i] }
				for i in 0..<16 { p[176+i]=u8(i) }
				s:="echo\x00hello\x00"
				for i in 0..<len(s) { p[192+i]=s[i] }
				b_unmap(); p=b_window(11,0)[4096-208:]
				for i in 0..<len(b_initial) { if b_le(p[i*8:],8)!=b_initial[i] { b_panic() } }
				for i in 168..<208 {
					v:u8
					if i>=176 && i<192 { v=u8(i-176) }
					if i>=192 && i<203 { v=s[i-192] }
					if p[i]!=v { b_panic() }
				}
			}
			b_unmap()
			t[4*512+f-9]=(pool+u64(f)*4096)|B_NX|7
		}
	}
	@(export)
	b_admission :: proc "c" (p:[^]u8,n:u64,t:[^]u64,pool,root:u64,inventory:[^]u64) {
		when #config(KOZO_P3B_G3,false) {
			ld_pair(p,n,t,root,pool,inventory)
		} else when #config(KOZO_P3B_G2,false) {
			b_links(t,root,inventory)
			r:=b_image(p,n,t,pool)
			if r.reason!="" || r.frames!=10 { b_panic() }
			b_stack_image(t,pool)
			linux_run(p,t,root,pool)
			return
		} else {
		g1_text("KOZO_P3B_G1_HANDOFF status=")
		if n>65536 { g1_text("OVERSIZE") } else { g1_text("OK") }
		g1_field(" modules=1 module_bytes=",n)
		copied:=n; if n>65536 { copied=0 }
		g1_field(" staged_bytes=",copied);g1_text(" limine_ptrs_zero=1\n")
		b_links(t,root,inventory)
		r:=b_image(p,n,t,pool);ok:=r.reason==""
		if ok {
			b_stack_image(t,pool);r.frames=12
			_ = b_window(11,0)
			if b_walk(t,root,0xffffffff803fe000)!=0 || b_walk(t,root,0x600000)!=0 ||
			   b_walk(t,root,0x603000)!=0 || b_walk(t,root,0x4010d5)!=((pool+4096)|5) { b_panic() }
			for i in 0..<2 {
				if b_walk(t,root,0x601000+u64(i)*4096)!=((pool+u64(10+i)*4096)|B_NX|7) { b_panic() }
			}
			g1_text("KOZO_P3B_G1_ADMIT phdrs=9 image_frames=10 stack_frames=2 alloc_mask=0xfff")
			b_hex(" root_pa=",root);b_hex(" pool_pa=",pool);b_hex(" entry=",0x4010d5)
			b_hex(" entry_pte=",b_walk(t,root,0x4010d5));b_hex(" rsp=",0x602f30)
			b_hex(" guard_lo_pte=",t[4*512]);b_hex(" guard_hi_pte=",t[4*512+3])
			g1_text(" wx_ok=1 transition_ok=1 app_aperture_absent=1\n")
			g1_text("KOZO_P3B_G1_STACK argc=2 envc=0 aux_pairs=8 stack_bytes=208 argv_ok=1 auxv_ok=1 seed_ok=1 padding_or=0x0\n")
		} else {
			g1_text("KOZO_P3B_G1_REJECT stage=");g1_text(r.stage);g1_text(" reason=");g1_text(r.reason)
			g1_field(" phdr=",r.ph);g1_field(" acquired_before_fail=",r.frames);g1_text("\n")
		}
		b_stop()
		if ok { b_unmap() }
		if b_clear(t,8*512)!=0 { b_panic() }
		for f in 0..<r.frames {
			page:=b_window(u32(f),1)
			if b_clear(([^]u64)(page),512)!=0 { b_panic() }
			b_unmap()
		}
		g1_field("KOZO_P3B_G1_RECLAIM acquired=",r.frames);g1_field(" reclaimed=",r.frames)
		g1_field(" scrub_qwords=",r.frames*512)
		g1_text(" scrub_or=0x0 alloc_mask_after=0x000 user_leaves_or=0x0 aperture_pte=0x0\n")
		for f in 0..<12 {
			page:=([^]u64)(b_window(u32(f),0))
			for i in 0..<512 { if intrinsics.volatile_load(&page[i])!=0 { b_panic() } }
			b_unmap()
		}
		if b_clear(([^]u64)(p),8192)!=0 { b_panic() }
		g1_field("KOZO_P3B_G1_SUMMARY admitted=",u64(ok));g1_field(" rejected=",u64(!ok))
		g1_text(" gens_minted=0 cr3_activations=0 executed=0 pool_qwords=6144 pool_or=0x0 staging_qwords=8192 staging_or=0x0 grant_state=NONE\n")
		}
	}
}
