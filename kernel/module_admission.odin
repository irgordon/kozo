package kernel

// Gate 2 inspects a bounded native ELF subset; it never invokes an entry.
when #config(KOZO_P2G2, false) {
	G2_BASE :: u64(0x400000000000)
	G2_PAGE :: u64(4096)
	G2_LIMIT :: G2_BASE + 8*G2_PAGE
	G2_Status :: enum u32 {
		Admit, Magic, Ident, Type, Machine, Table, Unsupported, Flags, Align,
		File_Span, File_Too_Large, VA_Span, Overlap, Budget, Entry,
	}
	when #config(KOZO_P2G3,false) {
		foreign {
			g3_record_rx :: proc "c" (lo, hi, frame: u64) ---
		}
		@(export)
		g3_service :: proc "c" (op, operand: u64) -> u64 {
			if op==1 { return (operand ~ 0x10003)+0x100 }
			return (operand ~ 0x10003)+0x200
		}
	}
	foreign {
		p2_install_page :: proc "c" (frame, leaf, flags, skip: u64, src: rawptr, n: u64) ---
		p2_walk_entry :: proc "c" (entry, expected_frame: u64) -> u64 ---
	}

	// Decode little-endian integers without requiring aligned module bytes.
	g2_le :: proc "contextless" (p: [^]u8, width: int) -> u64 {
		x: u64
		for i in 0..<width { x |= u64(p[i]) << u32(8*i) }
		return x
	}

	@(export)
	p2_admit_image :: proc "c" (p: [^]u8, length: u64, phdr: ^u64) -> G2_Status {
		phdr^ = 0
		if length < 4 || g2_le(p,4) != 0x464c457f { return .Magic }
		if length < 64 || length > 32768 || p[4] != 2 || p[5] != 1 ||
		   p[6] != 1 || g2_le(p[20:],4) != 1 { return .Ident }
		if g2_le(p[16:],2) != 2 { return .Type }
		if g2_le(p[18:],2) != 62 { return .Machine }
		if g2_le(p[52:],2) != 64 || g2_le(p[54:],2) != 56 { return .Table }
		entry := g2_le(p[24:], 8)
		off := g2_le(p[32:], 8)
		count := g2_le(p[56:], 2)
		if count == 0 || count > 4 || off < 64 || off > length ||
		   count*56 > length-off { return .Table }
		occupied, frames: u64
		entry_in_text := false
		entry_frame: u64
		for i in 0..<count {
			h := p[off+i*56:]
			phdr^ = i
			if g2_le(h,4) != 1 { return .Unsupported }
			flags := g2_le(h[4:],4)
			if flags != 4 && flags != 5 && flags != 6 { return .Flags }
			file := g2_le(h[8:],8)
			va := g2_le(h[16:],8)
			filesz := g2_le(h[32:],8)
			memsz := g2_le(h[40:],8)
			a := g2_le(h[48:],8)
			if a > 1 && ((a & (a-1)) != 0 || va%a != file%a) { return .Align }
			if file > length || filesz > length-file { return .File_Span }
			if filesz > memsz { return .File_Too_Large }
			if va < G2_BASE || va >= G2_LIMIT || memsz == 0 || memsz > G2_LIMIT-va { return .VA_Span }
			end := va+memsz
			when #config(KOZO_P2G3,false) {
				if flags==5 { g3_record_rx(va,end,frames) }
			}
			if flags == 5 && va <= entry && entry < end { entry_in_text = true }
			for page := va & ~(G2_PAGE-1); page < end; page += G2_PAGE {
				leaf := (page-G2_BASE)/G2_PAGE
				bit := u64(1) << leaf
				if occupied & bit != 0 { return .Overlap }
				if frames == 4 { return .Budget }
				begin := max(page,va)
				file_end := min(page+G2_PAGE, va+filesz)
				n: u64
				src: rawptr
				if file_end > begin {
					n = file_end-begin
					src = rawptr(p[file+(begin-va):])
				}
				p2_install_page(frames, leaf, flags, begin-page, src, n)
				if flags == 5 && page <= entry && entry < page+G2_PAGE { entry_frame = frames }
				frames += 1
				occupied |= bit
			}
		}
		phdr^ = 0
		for i in 0..<3 { p2_install_page(u64(4+i),u64(16+i*2),6,0,nil,0) }
		if p2_walk_entry(entry, entry_frame) == 0 || !entry_in_text { return .Entry }
		return .Admit
	}
}
