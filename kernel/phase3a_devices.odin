package kernel

import x86 "./arch/x86_64"
import "base:intrinsics"

when #config(KOZO_P3A_DEVICES, false) {
	G1_Limit :: u64(4*1024*1024)
	G1_Window :: uintptr(0xffffffff80400000)
	G1_Frame :: struct {
		pa, width, height, pitch, pages: u64,
		red, green, blue: u8,
	}
	#assert(offset_of(G1_Frame, pages) == 32)
	@(export)
	g1_frame: G1_Frame

	// Prefixes from the pinned Limine framebuffer, HHDM and memory-map ABI.
	G1_Display :: struct {
		address, width, height, pitch: u64,
		bpp: u16,
		model, rsize, red, gsize, green, bsize, blue: u8,
	}
	G1_Display_List :: struct { revision, count: u64, entries: [^]^G1_Display }
	G1_Offset :: struct { revision, offset: u64 }
	G1_Region :: struct { base, length, kind: u64 }
	G1_Map :: struct { revision, count: u64, entries: [^]^G1_Region }
	foreign {
		g1_open_window :: proc "c" () -> u64 ---
		g1_close_window :: proc "c" () -> u64 ---
		g1_clean :: proc "c" () -> u64 ---
		g1_legacy :: proc "c" () -> u32 ---
		g1_fence :: proc "c" () ---
	}

	@(export)
	g1_geometry :: proc "c" (list: ^G1_Display_List, hhdm: ^G1_Offset, mmap: ^G1_Map) -> u32 {
		if list == nil || hhdm == nil || mmap == nil || list.count != 1 ||
		   list.entries == nil || list.entries[0] == nil || mmap.entries == nil ||
		   mmap.count == 0 || mmap.count > 1024 { return 1 }
		f := list.entries[0]
		if hhdm.offset == 0 || f.address <= hhdm.offset || f.bpp != 32 || f.model != 1 ||
		   f.rsize != 8 || f.gsize != 8 || f.bsize != 8 { return 1 }
		shifts := [3]u8{f.red, f.green, f.blue}
		for shift in shifts {
			if shift > 24 || shift%8 != 0 { return 1 }
		}
		if f.red == f.green || f.red == f.blue || f.green == f.blue { return 1 }
		if f.width < 64 || f.height < 48 || f.pitch == 0 || f.pitch%4 != 0 ||
		   f.width > f.pitch/4 || f.height > G1_Limit/f.pitch { return 1 }
		pa := f.address-hhdm.offset
		span := (f.pitch*f.height+4095) & ~u64(4095)
		if pa%4096 != 0 || pa > (u64(1)<<52)-span { return 1 }
		covered := false
		for i in 0..<mmap.count {
			r := mmap.entries[i]
			if r == nil || r.length > max(u64)-r.base { return 1 }
			if r.base < pa+span && pa < r.base+r.length {
				if covered || r.kind != 7 || r.base > pa || r.base+r.length < pa+span { return 1 }
				covered = true
			}
		}
		if !covered { return 1 }
		g1_frame = {pa, f.width, f.height, f.pitch, span/4096, f.red, f.green, f.blue}
		return 0
	}

	g1_pixel :: proc "contextless" (x,y: u64) -> ^u32 {
		return (^u32)(G1_Window + uintptr(y*g1_frame.pitch+x*4))
	}
	g1_pack :: proc "contextless" (rgb: u32) -> u32 {
		return ((rgb>>16)&255)<<g1_frame.red | ((rgb>>8)&255)<<g1_frame.green | (rgb&255)<<g1_frame.blue
	}
	g1_paint :: proc "contextless" (x,y,w,h: u64, rgb: u32, writes: ^u64) {
		color := g1_pack(rgb)
		for row in y..<y+h {
			for col in x..<x+w {
				intrinsics.volatile_store(g1_pixel(col,row),color)
				writes^ += 1
			}
		}
	}
	g1_pattern :: proc "contextless" () -> (u64,bool) {
		w,h := g1_frame.width,g1_frame.height
		n: u64
		g1_paint(0,0,w,h,0x102030,&n)
		g1_paint(4,2,16,8,0xe41820,&n)
		g1_paint(28,14,12,16,0x14d82c,&n)
		g1_paint(6,36,28,6,0x1c34f0,&n)
		g1_paint(w-12,h-10,8,8,0xf4c018,&n)
		g1_paint(1,3,1,1,0xff0000,&n)
		g1_paint(5,11,1,1,0x00ff00,&n)
		g1_paint(13,23,1,1,0x0000ff,&n)
		g1_fence()
		ok := intrinsics.volatile_load(g1_pixel(1,3)) == g1_pack(0xff0000) &&
		      intrinsics.volatile_load(g1_pixel(5,11)) == g1_pack(0x00ff00) &&
		      intrinsics.volatile_load(g1_pixel(13,23)) == g1_pack(0x0000ff) &&
		      intrinsics.volatile_load(g1_pixel(w-5,h-3)) == g1_pack(0xf4c018)
		return n,ok
	}

}
when #config(KOZO_P3A_DEVICES,false) || #config(KOZO_P3B_G1,false) {
	g1_put :: proc "contextless" (c: u8) {
		for x86.inb(0x3fd)&0x20 == 0 {}
		x86.outb(0x3f8,c)
	}
	g1_text :: proc "contextless" (s: string) {
		for i in 0..<len(s) { g1_put(s[i]) }
	}
	g1_num :: proc "contextless" (value: u64) {
		digits: [20]u8
		n,i := value,len(digits)
		for {
			i -= 1
			digits[i] = '0'+u8(n%10)
			n /= 10
			if n == 0 { break }
		}
		for j in i..<len(digits) { g1_put(digits[j]) }
	}
	g1_hex :: proc "contextless" (value: u64, digits: int) {
		g1_text("0x")
		table := "0123456789abcdef"
		for i := digits-1; i >= 0; i -= 1 { g1_put(table[(value>>u32(i*4))&15]) }
	}
	g1_field :: proc "contextless" (name: string, value: u64) {
		g1_text(name)
		g1_num(value)
	}

}
when #config(KOZO_P3A_DEVICES,false) {
	g1_drain :: proc "contextless" () -> (n: u64, empty: bool) {
		for n < 64 && x86.inb(0x64)&1 != 0 {
			_ = x86.inb(0x60)
			n += 1
		}
		return n,x86.inb(0x64)&1 == 0
	}
	// Each READY buys a bounded number of device polls, not a clock promise.
	// Never interpret the suffix of an extended Set-1 sequence as A or B.
	g1_press :: proc "contextless" () -> (make, release: u8, ok: bool) {
		skip: int
		for _ in 0..<50_000_000 {
			status := x86.inb(0x64)
			if status&1 == 0 { continue }
			b := x86.inb(0x60)
			if status&0xe0 != 0 { continue }
			if skip != 0 { skip -= 1; continue }
			if b == 0xe0 { skip = 1; continue }
			if b == 0xe1 { skip = 5; continue }
			if make == 0 {
				if b == 0x1e || b == 0x30 { make = b }
			} else if b == (make|0x80) {
				return make,b,x86.inb(0x64)&1 == 0
			}
		}
		return 0,0,false
	}
	g1_key :: proc "contextless" (make: u8) -> string {
		if make == 0x1e { return "A" }
		if make == 0x30 { return "B" }
		return "NONE"
	}
	when #config(KOZO_P3A_SURFACE,false) {
		@(export)
		g2_backdrop :: proc "c" () {
			n: u64
			g1_paint(0,0,g1_frame.width,g1_frame.height,0x102030,&n)
			g1_fence()
		}
		@(export)
		g2_copy_rect :: proc "c" (x,y,w,h: u64) -> u64 {
			for row in y..<y+h {
				for col in x..<x+w {
					rgb := intrinsics.volatile_load((^u32)(uintptr(0xffffffff803fe000)+uintptr(4*(row*32+col))))
					intrinsics.volatile_store(g1_pixel(64+col,48+row),g1_pack(rgb))
				}
			}
			g1_fence()
			return w*h
		}
		@(export)
		g2_clear_rect :: proc "c" () -> u64 {
			n: u64
			g1_paint(64,48,32,32,0x102030,&n)
			g1_fence()
			return n
		}
	}
	@(export)
	g1_devices :: proc "c" () -> u32 {
		if g1_legacy() != 0 || g1_open_window() != 0 { return 1 }
		f := g1_frame
		g1_text("KOZO_P3A_G1_FB status=OK fb_pa=")
		g1_hex(f.pa,16)
		g1_field(" width=",f.width); g1_field(" height=",f.height); g1_field(" pitch=",f.pitch)
		g1_field(" bpp=32 r_shift=",u64(f.red)); g1_field(" g_shift=",u64(f.green))
		g1_field(" b_shift=",u64(f.blue)); g1_field(" fb_pages=",f.pages)
		g1_text(" uc_sup_ok=1 hhdm_ptrs_zero=1 aperture_pte=0x0\n")
		writes,scan := g1_pattern()
		if !scan { _ = g1_close_window(); return 1 }
		g1_field("KOZO_P3A_G1_SCANOUT pattern_writes=",writes)
		g1_text(" readback_ok=1 legacy_user_ok=1 app_root_created=0 grant_state=NONE\n")
		n,empty := g1_drain()
		if !empty { _ = g1_close_window(); return 1 }
		g1_field("KOZO_P3A_G1_INPUT_PRE startup_drained=",n); g1_text(" empty_poll=EMPTY\n")
		keys: [2]u8
		count: u64
		for i in 0..<2 {
			if i == 0 { g1_text("KOZO_P3A_G1_READY step=1 phase=SCANOUT_AND_KEY1\n") }
			else { g1_text("KOZO_P3A_G1_READY step=2 phase=KEY2\n") }
			make,release,ok := g1_press()
			g1_field("KOZO_P3A_G1_EVENT step=",u64(i+1))
			if !ok { g1_text(" make=0x00 break=0x00 key=NONE timed_out=1 post_empty=0\n"); break }
			keys[i] = make
			count += 1
			g1_text(" make="); g1_hex(u64(make),2); g1_text(" break="); g1_hex(u64(release),2)
			g1_text(" key="); g1_text(g1_key(make)); g1_text(" timed_out=0 post_empty=1\n")
		}
		_,final_empty := g1_drain()
		if g1_close_window() != 0 || g1_clean() != 0 || g1_legacy() != 0 { return 1 }
		g1_field("KOZO_P3A_G1_SUMMARY fb_status=OK scanout_ok=1 events=",count)
		g1_text(" key1="); g1_text(g1_key(keys[0])); g1_text(" key2="); g1_text(g1_key(keys[1]))
		g1_field(" final_empty=",u64(final_empty))
		g1_text(" fb_unmapped=1 hhdm_ptrs_zero=1 legacy_user_ok=1 app_root_created=0 grant_state=NONE\n")
		return 0
	}
}
