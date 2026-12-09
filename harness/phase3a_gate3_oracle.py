"""Host predictions for the ADR 0035 eight-stop, two-order observation."""
import hashlib
from harness.phase3a_gate1_oracle import parse_ppm_p6, require

COLORS = {"INIT": ("505050","707070"), "A": ("e41820","f4c018"),
          "B": ("1434f0","14d82c"), "CLIENT2": ("f0f0f0","381048")}
PHASES = ("BASELINE","INIT","EVENT1","EVENT2","CLEAR1","STALE","CLIENT2","CLEAR2")
WRITES = (0,1024,2048,3072,3072,3072,4096,4096)
CLEARS = (0,0,0,0,1024,1024,1024,2048)
PREFIX = "KOZO_P3A_G3_"


def raster(image):
    buf=bytearray(bytes.fromhex("102030")*(640*480))
    if image:
        row=b"".join(bytes.fromhex(color)*16 for color in COLORS[image])
        for y in range(48,80):
            offset=3*(640*y+64)
            buf[offset:offset+len(row)]=row
    return bytes(buf)


def records(order,root,surface):
    def ready(i,gen):
        return f"READY stop={i} phase={PHASES[i]} gen={gen} client_fb_writes={WRITES[i]} supervisor_clear_writes={CLEARS[i]} aperture_pte=0x0"
    def launch(gen):
        return f"LAUNCH slot={gen-1} gen={gen} owner={0x33400000+gen:#018x} root_pa={root:#018x} surface_va=0x0000400000001000 surface_pa={surface:#018x}"
    def key(i):
        k=order[i-1]
        m={"A":0x1e,"B":0x30}[k]
        return f"KEY slot=0 gen=1 event={i} make={m:#04x} break={m+128:#04x} key={k}"
    def reclaim(gen):
        return f"RECLAIM slot={gen-1} gen={gen} reclaimed_frames=5 scrub_qwords=2560 ram_surface_scrub_or=0x0 scrub_or=0x0 user_leaves_or=0x0 grant_state=REVOKED"
    return [PREFIX+s for s in (
        ready(0,0),launch(1),"EMPTY slot=0 gen=1 next_event=1 result=EMPTY",ready(1,1),
        key(1),"EMPTY slot=0 gen=1 next_event=2 result=EMPTY",ready(2,1),key(2),ready(3,1),
        reclaim(1),ready(4,1),"DRAIN retired_gen=1 drained_bytes=2 make=0x1e break=0x9e result=EMPTY",
        launch(2),"EMPTY slot=1 gen=2 next_event=0 result=EMPTY",
        "STALE_DENY active_gen=2 probe_owner=0x0000000033400001 probe_gen=1 decision=REJECT_REVOKED_GRANT opens_before=3 opens_after=3 writes_before=3072 writes_after=3072 active_grant_state=ACTIVE",
        ready(5,2),ready(6,2),reclaim(2),ready(7,2),
        "SUMMARY launched=2 exited=2 delivered=2 stale_denials=1 client_fb_writes=4096 supervisor_clear_writes=2048 arena_qwords=3584 arena_or=0x0 staging_qwords=8192 staging_or=0x0 fb_unmapped=1 aperture_pte=0x0 final_grant_state=REVOKED")]


def verify(serial,ppms,order,root,surface):
    require(order in ("AB","BA") and len(ppms)==8,"two inputs, eight captures")
    raw=serial.split("\n")
    lines=[x.removesuffix("\r") for x in raw]
    bounds=("KOZO_POST_SESSION_TIMER_SCRUBBED","KOZO_CAPABILITY_DISPATCH_ENTER","KOZO_RUNTIME_RETURN_OK")
    require(all(lines.count(b)==1 for b in bounds),"boundary count")
    a,b,c=map(lines.index,bounds)
    want=records(order,root,surface)
    require(a<b<c and [s for s in raw if PREFIX in s]==want and
            [s for s in raw[a+1:b] if PREFIX in s]==want,"Gate 3 wire records")
    hashes=[]
    for i,(data,image) in enumerate(zip(ppms,(None,"INIT",*order,None,None,"CLIENT2",None))):
        w,h,pixels=parse_ppm_p6(data)
        require((w,h)==(640,480) and pixels==raster(image),f"wrong displayed raster at stop {i}")
        hashes.append(hashlib.sha256(pixels).hexdigest())
    return hashes
