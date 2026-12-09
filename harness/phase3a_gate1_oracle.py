"""Independent PPM and serial checks for the Phase 3A device observation."""
import hashlib
import re

PREFIX = "KOZO_P3A_G1_"
LIMIT = 4 * 1024 * 1024
KEYS = {"A": ("0x1e", "0x9e"), "B": ("0x30", "0xb0")}


class OracleError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise OracleError(message)


def parse_ppm_p6(data):
    # Skip comments only between header tokens, never inside pixel bytes.
    pos = 0
    tokens = []
    for _ in range(4):
        gap = re.compile(rb"(?:[ \r\n\t]+|#[^\n]*\n)*").match(data, pos)
        tok = re.compile(rb"[^ \t\r\n#]+").match(data, gap.end())
        require(tok is not None, "truncated PPM header")
        tokens.append(tok.group())
        pos = tok.end()
    require(tokens[0] == b"P6" and tokens[3] == b"255", "expected P6 RGB8")
    require(all(re.fullmatch(rb"[1-9][0-9]{0,6}", t) for t in tokens[1:3]), "bad PPM dimensions")
    w, h = map(int, tokens[1:3])
    require(w >= 64 and h >= 48 and w*h*4 <= LIMIT, "PPM outside framebuffer budget")
    require(data[pos:pos+1] in (b" ", b"\t", b"\n", b"\r"), "missing PPM separator")
    pixels = data[pos+1:]
    require(len(pixels) == w*h*3, "incorrect PPM raster size")
    return w, h, pixels


def expected_ppm_rgb(w, h):
    require(w >= 64 and h >= 48 and w*h*4 <= LIMIT, "invalid framebuffer dimensions")
    raster = bytearray(bytes.fromhex("102030") * (w*h))
    for x, y, width, height, color in (
        (4, 2, 16, 8, "e41820"), (28, 14, 12, 16, "14d82c"),
        (6, 36, 28, 6, "1c34f0"), (w-12, h-10, 8, 8, "f4c018"),
        (1, 3, 1, 1, "ff0000"), (5, 11, 1, 1, "00ff00"), (13, 23, 1, 1, "0000ff"),
    ):
        row = bytes.fromhex(color) * width
        for yy in range(y, y+height):
            start = 3*(yy*w+x)
            raster[start:start+len(row)] = row
    return bytes(raster)


def verify_scanout_ppm(data, expected_width, expected_height):
    w, h, pixels = parse_ppm_p6(data)
    require((w,h) == (expected_width,expected_height), "PPM and framebuffer dimensions differ")
    predicted = expected_ppm_rgb(w,h)
    if pixels != predicted:
        idx = next(i for i,(a,b) in enumerate(zip(pixels,predicted)) if a != b)//3
        raise OracleError(f"scanout mismatch at ({idx%w}, {idx//w})")
    return hashlib.sha256(pixels).hexdigest()


def _window(serial):
    # Legacy boot markers are CRLF. Only the new records have an LF-only contract.
    lines = serial.split("\n")
    names = [line.removesuffix("\r") for line in lines]
    bounds = ("KOZO_POST_SESSION_TIMER_SCRUBBED","KOZO_CAPABILITY_DISPATCH_ENTER","KOZO_RUNTIME_RETURN_OK")
    require(all(names.count(b) == 1 for b in bounds), "missing or duplicate boot boundary")
    start,end,done = map(names.index,bounds)
    rows = lines[start+1:end]
    require(start < end < done and rows and rows == [l for l in lines if PREFIX in l],
            "non-contiguous or out-of-window device records")
    return rows


def _match(row, tag, fields):
    match = re.fullmatch(PREFIX+tag+" "+fields, row, re.ASCII)
    require(match is not None, f"invalid {tag}: {row!r}")
    return match.groups()


def verify_gate1_boot(serial, ppm_bytes, expected_keys=("A","B")):
    # A shorter host input sequence denotes a deliberate no-input timeout.
    require(len(expected_keys) <= 2 and all(k in KEYS for k in expected_keys), "bad host key sequence")
    rows = _window(serial)
    steps = min(2,len(expected_keys)+1)
    require(len(rows) == 4+2*steps, "wrong device record count")
    dec = r"(0|[1-9][0-9]{0,7})"
    fields = (r"status=OK fb_pa=(0x[0-9a-f]{16}) width=@ height=@ pitch=@ bpp=32 "
              r"r_shift=@ g_shift=@ b_shift=@ fb_pages=@ uc_sup_ok=1 hhdm_ptrs_zero=1 aperture_pte=0x0")
    pa,*nums = _match(rows[0], "FB", fields.replace("@",dec))
    w,h,pitch,r,g,b,pages = map(int,nums)
    require(0 < int(pa,16) <= (1<<52)-pages*4096 and int(pa,16)%4096 == 0, "bad device PA")
    require(pitch >= w*4 and pitch%4 == 0 and 0 < pages == (pitch*h+4095)//4096 <= 1024, "bad pitch/span")
    require(len({r,g,b}) == 3 and {r,g,b} <= {0,8,16,24}, "bad channel masks")
    digest = verify_scanout_ppm(ppm_bytes,w,h)
    _match(rows[1], "SCANOUT", f"pattern_writes={w*h+555} readback_ok=1 legacy_user_ok=1 app_root_created=0 grant_state=NONE")
    drained, = _match(rows[2],"INPUT_PRE","startup_drained="+dec+" empty_poll=EMPTY")
    require(int(drained) <= 64, "unbounded startup drain")
    for i in range(steps):
        phase = ("SCANOUT_AND_KEY1","KEY2")[i]
        _match(rows[3+i*2],"READY",f"step={i+1} phase={phase}")
        if i < len(expected_keys):
            key = expected_keys[i]
            make,brk = KEYS[key]
            event = f"make={make} break={brk} key={key} timed_out=0 post_empty=1"
        else:
            event = "make=0x00 break=0x00 key=NONE timed_out=1 post_empty=0"
        _match(rows[4+i*2],"EVENT",f"step={i+1} "+event)
    k1,k2 = (*expected_keys,*(["NONE"]*(2-len(expected_keys))))
    _match(rows[-1],"SUMMARY",f"fb_status=OK scanout_ok=1 events={len(expected_keys)} key1={k1} key2={k2} "
           "final_empty=1 fb_unmapped=1 hhdm_ptrs_zero=1 legacy_user_ok=1 app_root_created=0 grant_state=NONE")
    return dict(fb_pa=pa,width=w,height=h,pitch=pitch,rgb_sha256=digest,keys=list(expected_keys))

"""Independent full-screen Gate 2 oracle; no guest field supplies an expectation."""
G2_PREFIX = "KOZO_P3A_G2_"
BG = bytes((0x10,0x20,0x30))


def predicted_frame(width,height,step):
    require(width >= 96 and height >= 80 and width*height*4 <= 4*1024*1024,"screen geometry")
    pixels = bytearray(BG*(width*height))
    if step in (1,2,3):
        for y in range(4,16):
            for x in range(4,20):
                at=3*((y+48)*width+x+64)
                pixels[at:at+3]=bytes((0xf0,0x40,0x20))
        at=3*((31+48)*width+31+64)
        pixels[at:at+3]=bytes((0x10,0xc0,0xf0))
    return bytes(pixels)


def verify_frames(ppms, counters, surface, arena):
    require(len(ppms)==5 and len(counters)==5,"five captures required")
    dims=None
    digests=[]
    for step,blob in enumerate(ppms):
        width,height,rgb=parse_ppm_p6(blob)
        require(dims is None or dims==(width,height),"screen changed geometry")
        dims=(width,height)
        expected=predicted_frame(width,height,step)
        if rgb!=expected:
            pos=next(i for i,(a,b) in enumerate(zip(rgb,expected)) if a!=b)//3
            raise OracleError(f"frame {step} pixel mismatch at ({pos%width}, {pos//width})")
        digests.append(hashlib.sha256(rgb).hexdigest())
    require(digests[0]==digests[4] and digests[1]==digests[2]==digests[3]
            and digests[0]!=digests[1],"display transition identity")
    require([c["client"] for c in counters]==[0,193,193,193,193],"client write counts")
    require([c["clear"] for c in counters]==[0,0,0,0,1024],"supervisor clear counts")
    require([c["reject"] for c in counters]==[0,0,2,3,3],"rejection counts")
    require(len(surface)==4096 and not any(surface),"surface PFN was not scrubbed")
    require(len(arena)==7*4096 and not any(arena),"arena was not scrubbed")
    return dict(width=dims[0],height=dims[1],rgb_sha256=digests,
                ram_surface_scrub_or=0,arena_qwords=3584,arena_or=0)


def verify_serial(serial):
    lines=[line.removesuffix("\r") for line in serial.split("\n")]
    bounds=("KOZO_POST_SESSION_TIMER_SCRUBBED","KOZO_CAPABILITY_DISPATCH_ENTER","KOZO_RUNTIME_RETURN_OK")
    require(all(lines.count(v)==1 for v in bounds),"missing boot marker")
    a,b,c=map(lines.index,bounds)
    require(a<b<c,"bad boot order")
    records=[v for v in lines if v.startswith(G2_PREFIX)]
    expected=[
        "KOZO_P3A_G2_READY step=0 phase=BASELINE client_fb_writes=0",
        "KOZO_P3A_G2_READY step=1 phase=VALID client_fb_writes=193",
        "KOZO_P3A_G2_READY step=2 phase=OOB client_fb_writes=193 aperture_pte=0x0",
        "KOZO_P3A_G2_READY step=3 phase=RETIRED client_fb_writes=193 aperture_pte=0x0",
        "KOZO_P3A_G2_READY step=4 phase=CLEARED client_fb_writes=193 supervisor_clear_writes=1024 ram_surface_scrub_or=0x0",
        "KOZO_P3A_G2_SUMMARY client_fb_writes=193 supervisor_clear_writes=1024 fb_rejects=3 fb_unmapped=1 aperture_pte=0x0 grant_state=REVOKED",
    ]
    require(records==expected and all(v in lines[a+1:b] for v in records),"Gate 2 records or order")
    require(lines.index(expected[2])==lines.index(expected[1])+1,
            "unexpected record between valid presentation and OOB refusal")
