"""Exact expectations for the non-executing Linux reference selector."""
import struct

PAGE=4096
NX=1<<63
FAIL={"oversized":("HANDOFF","OVERSIZE",0,0),"interp":("EHDR","INTERP",0,0),
      "overlap":("PHDR","OVERLAP",1,1),"wx":("PHDR","WX",1,1),"budget":("PHDR","IMAGE_BUDGET",3,10)}


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def expected_pool(blob,count):
    data=bytearray(12*PAGE)
    for i in range(4):
        if i and count<=1: break
        _,_,off,va,_,size,_,_=struct.unpack_from("<IIQQQQQQ",blob,64+56*i)
        if not count: break
        start=va-0x400000
        data[start:start+size]=blob[off:off+size]
    if count==12:
        base=12*PAGE-208
        struct.pack_into("<21Q",data,base,2,0x602ff0,0x602ff5,0,0,
                          3,0x400040,4,56,5,9,6,4096,9,0x4010d5,23,0,25,0x602fe0,0,0)
        data[base+176:base+192]=bytes(range(16))
        data[base+192:base+203]=b"echo\0hello\0"
    return bytes(data)


def verify_memory(blob,count,memory):
    require(memory==expected_pool(blob,count),"wrong physical image, startup bytes or padding")
    dirty=sum(any(memory[i*PAGE:(i+1)*PAGE]) for i in range(min(10,count)))
    require(dirty==min(10,count),"rollback/admission did not acquire dirty image frames")
    return dirty


def records(case,size,root,pool):
    ok=case=="echo"
    n=12 if ok else FAIL[case][3]
    staged=size if case!="oversized" else 0
    rows=[f"HANDOFF status={'OK' if staged else 'OVERSIZE'} modules=1 module_bytes={size} staged_bytes={staged} limine_ptrs_zero=1"]
    if ok:
        rows.extend([f"ADMIT phdrs=9 image_frames=10 stack_frames=2 alloc_mask=0xfff root_pa={root:#018x} pool_pa={pool:#018x} entry=0x00000000004010d5 entry_pte={(pool+PAGE)|5:#018x} rsp=0x0000000000602f30 guard_lo_pte=0x0000000000000000 guard_hi_pte=0x0000000000000000 wx_ok=1 transition_ok=1 app_aperture_absent=1",
                     "STACK argc=2 envc=0 aux_pairs=8 stack_bytes=208 argv_ok=1 auxv_ok=1 seed_ok=1 padding_or=0x0"])
    else:
        stage,reason,index,_=FAIL[case]
        rows.append(f"REJECT stage={stage} reason={reason} phdr={index} acquired_before_fail={n}")
    rows.append(f"RECLAIM acquired={n} reclaimed={n} scrub_qwords={n*512} scrub_or=0x0 alloc_mask_after=0x000 user_leaves_or=0x0 aperture_pte=0x0")
    rows.append(f"SUMMARY admitted={int(ok)} rejected={int(not ok)} gens_minted=0 cr3_activations=0 executed=0 pool_qwords=6144 pool_or=0x0 staging_qwords=8192 staging_or=0x0 grant_state=NONE")
    return ["KOZO_P3B_G1_"+r for r in rows]


def verify_serial(serial,expected):
    lines=serial.split("\n")
    names=[s.removesuffix("\r") for s in lines]
    bounds=("KOZO_POST_SESSION_TIMER_SCRUBBED","KOZO_CAPABILITY_DISPATCH_ENTER","KOZO_RUNTIME_RETURN_OK")
    require(all(names.count(s)==1 for s in bounds),"boot boundary")
    a,b,c=map(names.index,bounds)
    require(a<b<c and lines[a+1:b]==expected and
            [s for s in lines if "KOZO_P3B_G1_" in s]==expected,"admission record mismatch")
