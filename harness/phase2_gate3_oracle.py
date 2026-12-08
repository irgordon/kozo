"""Proposed Gate 3 wire oracle. All inputs except serial are host-side evidence."""
from dataclasses import dataclass
import hashlib
import struct

from harness.phase2_gate1_oracle import BOUNDS, fnv1a64, require

BASE = 0x400000000000
PAGE = 4096
STACK = BASE + 20*PAGE
NX = 1 << 63
PAIRS = {
    'ab_reuse': ('A', 'B'), 'ba_reuse': ('B', 'A'),
    'fault_then_relaunch': ('A_fault', 'B'), 'rollback_then_launch': ('bad_elf', 'B'),
}


def h(value):
    require(type(value) is int and 0 <= value < 1 << 64, 'invalid u64')
    return f'0x{value:016x}'


@dataclass(frozen=True)
class Segment:
    flags: int
    va: int
    memory_size: int
    file_bytes: bytes


def image_spec(data):
    """Parse the bounded native profile independently of Odin. Leave entry admission to the caller."""
    require(64 <= len(data) <= 32768, 'host image size')
    ident,typ,mach,ver,entry,off,_,_,eh,ph,count,*_ = struct.unpack_from('<16sHHIQQQIHHHHHH',data)
    require(ident[:7] == b'\x7fELF\x02\x01\x01' and (typ,mach,ver,eh,ph)==(2,62,1,64,56),
            'host ELF header')
    require(1 <= count <= 4 and 64 <= off <= len(data)-56*count,'host phdr table')
    segments, pages = [], {}
    for i in range(count):
        kind,flags,pos,va,_,fs,ms,align = struct.unpack_from('<IIQQQQQQ',data,off+i*56)
        require(kind==1 and flags in (4,5,6) and fs <= ms and pos+fs <= len(data),'host PT_LOAD')
        require(BASE <= va < va+ms <= BASE+8*PAGE and
                (align<=1 or (align & (align-1)==0 and va%align==pos%align)), 'host segment geometry')
        segments.append(Segment(flags,va,ms,data[pos:pos+fs]))
        for leaf in range((va-BASE)//PAGE,(va+ms-1-BASE)//PAGE+1):
            require(leaf not in pages and len(pages)<4,'host overlap or budget')
            pages[leaf]=(len(pages),{4:NX|5,5:5,6:NX|7}[flags])
    return entry,segments,pages


@dataclass(frozen=True)
class Call:
    op: int
    request: int
    response: int
    syscall_va: int
    rsp: int


@dataclass(frozen=True)
class Payload:
    # Supplied by the fixture builder/service model, never from guest output.
    image: bytes
    calls: tuple[Call, ...]
    terminal_site: int
    terminal_rsp: int
    result: int
    fault_opcode: bytes = b''
    guard_address: int = 0


def instruction(segments,va,opcode):
    require(opcode and any(s.flags==5 and 0 <= va-s.va <= len(s.file_bytes)-len(opcode)
            and s.file_bytes[va-s.va:va-s.va+len(opcode)]==opcode for s in segments),
            'site does not match external RX bytes')


def live_leaves(pages,arena):
    leaves=[0]*512
    for i,(frame,flags) in pages.items():
        leaves[i]=(arena+frame*PAGE)|flags
    for leaf,frame in ((16,4),(18,5),(20,6)):
        leaves[leaf]=(arena+frame*PAGE)|NX|7
    return tuple(leaves)


def record(tag, **fields):
    return 'KOZO_P2G3_'+tag+' '+' '.join(f'{k}={v}' for k,v in fields.items())


def verify_payloads(payloads):
    require(set(payloads)=={'A','B','A_fault','bad_elf'},'payload set')
    a,b=payloads['A'],payloads['B']
    ae,asegs,apages=image_spec(a.image)
    be,bsegs,bpages=image_spec(b.image)
    require(a.calls and b.calls and ae!=be and len(asegs)!=len(bsegs) and
            len(apages)!=len(bpages) and a.result!=b.result and
            a.calls[0].syscall_va!=b.calls[0].syscall_va and
            fnv1a64(a.image)!=fnv1a64(b.image),'indistinguishable payloads')
    require(any(c.syscall_va%8 and (c.syscall_va+2)%8 for p in (a,b) for c in p.calls),
            'missing unaligned return test')
    require(len(payloads['A_fault'].calls)==1,'fault must follow one genuine service')


def expected(case, payloads, root, arena, owners, response_slice_len, live_pt_snapshots):
    """Supply root/arena from ELF+QMP, live PT snapshots from QMP, and an independent owner sequence."""
    verify_payloads(payloads)
    require((case in PAIRS or case=='missing') and root > 0 and arena > 0 and not arena<=root<arena+7*PAGE
            and not ((root|arena)&4095),'case or PA')
    require(0 < response_slice_len <= PAGE and len(owners)==len(set(owners)) and all(owners),'identity')
    gen=calls=rolled=exited=faulted=denied=0
    names=PAIRS.get(case,())
    for slot,name in enumerate(names):
        p=payloads[name]
        entry,segs,pages=image_spec(p.image)
        rx=[s for s in segs if s.flags==5]
        executable=lambda addr: any(s.va <= addr < s.va+s.memory_size for s in rx)
        frames=len(pages)+3
        if name=='bad_elf':
            require(not executable(entry) and frames==5,'not the entry rollback fixture')
            rolled+=1
            yield record('ROLLBACK',slot=slot,len=len(p.image),digest=h(fnv1a64(p.image)),stage='ENTRY',
                         phdr=0,reason='REJECT_BAD_ENTRY',acquired_before_fail=frames,reclaimed_frames=frames,
                         alloc_mask_after='0x00',user_leaves_or='0x0',scrub_qwords=frames*512,scrub_or='0x0',
                         aperture_pte='0x0',executed=0,grant_state='REVOKED' if gen else 'NONE',gen_minted=0)
            continue
        require(executable(entry) and 1<=len(p.calls)<=2,'invalid launch manifest')
        require(slot in live_pt_snapshots and tuple(live_pt_snapshots[slot])==live_leaves(pages,arena),
                'live leaf PFN or permission mismatch')
        gen+=1
        require(gen<=len(owners),'missing owner')
        yield record('LAUNCH',slot=slot,gen=gen,owner=h(owners[gen-1]),digest=h(fnv1a64(p.image)),
                     phdrs=len(segs),rx_intervals=len(rx),image_frames=len(pages),runtime_frames=3,
                     alloc_mask=f'0x{0x70|((1<<len(pages))-1):02x}',root_pa=h(root),entry=h(entry),
                     init_rsp=h(STACK+0xff0),exch_pa=h(arena+5*PAGE),transition_ok=1,
                     app_aperture_absent=1,grant_state='ACTIVE')
        if gen==2:
            denied+=1
            digest=h(fnv1a64(bytes(response_slice_len)))
            yield record('STALE_DENY',active_slot=slot,active_gen=gen,probe_owner=h(owners[0]),
                         probe_gen=1,decision='REJECT_REVOKED_GRANT',odin_before=calls,odin_after=calls,
                         copyout_before=calls,copyout_after=calls,resp_fnv_before=digest,
                         resp_fnv_after=digest,active_grant_state='ACTIVE')
        for idx,c in enumerate(p.calls,1):
            instruction(rx,c.syscall_va,b'\x0f\x05')
            ret=c.syscall_va+2
            require(executable(ret) and STACK<=c.rsp<=STACK+0xff8 and c.rsp%8==0,'return authority')
            calls+=1
            yield record('SVC',slot=slot,gen=gen,call_idx=idx,op=c.op,req_val=h(c.request),
                         resp_val=h(c.response),pre_walk_ok=1,post_walk_ok=1,ret_rip=h(ret),
                         ret_rsp=h(c.rsp),odin_calls=calls,copyout_stores=calls)
        fault=name=='A_fault'
        instruction(rx,p.terminal_site,p.fault_opcode if fault else b'\x0f\x05')
        rip=p.terminal_site+(0 if fault else 2)
        require(executable(rip) and STACK<=p.terminal_rsp<STACK+PAGE,'terminal frame')
        require(not fault or (p.guard_address==BASE+21*PAGE and p.result==0),'fault manifest')
        faulted+=int(fault)
        exited+=int(not fault)
        yield record('TERM',slot=slot,gen=gen,kind='FAULT_PF' if fault else 'EXIT',result=h(p.result),
                     term_rip=h(rip),term_rsp=h(p.terminal_rsp),pf_ec='0x04' if fault else '0x00',
                     pf_cr2=h(p.guard_address if fault else 0),cr3_restored=1,grant_state='REVOKED')
        yield record('RECLAIM',slot=slot,gen=gen,reclaimed_frames=frames,rx_intervals_after=0,
                     alloc_mask_after='0x00',user_leaves_or='0x0',scrub_qwords=512*frames,
                     scrub_or='0x0',aperture_pte='0x0',grant_state='REVOKED')
    yield record('SUMMARY',handoff='OK' if names else 'REJECT_NO_RESPONSE',modules=len(names),launched=gen,rolled_back=rolled,exited=exited,
                 faulted=faulted,gens_minted=gen,stale_denials=denied,odin_calls=calls,copyout_stores=calls,
                 legacy_user_ok=1,alloc_mask='0x00',user_leaves_or='0x0',arena_qwords=3584,arena_or='0x0',
                 staging_qwords=8192,staging_or='0x0',aperture_pte='0x0',limine_ptrs_zero=1,
                 final_grant_state='REVOKED' if gen else 'NONE')


def verify_boot(serial, physical_pool, *inputs):
    lines=serial.split('\n')
    boundaries=[line.removesuffix('\r') for line in lines]
    require(all(boundaries.count(b)==1 for b in BOUNDS),'missing or duplicate boundary')
    start,end,done=map(boundaries.index,BOUNDS)
    want=list(expected(*inputs))
    require(start<end<done and lines[start+1:end]==want and
            [s for s in lines if s.lstrip().startswith('KOZO_P2G3_')]==want,'record mismatch')
    require(physical_pool==bytes(3584*8),'physical pool not fully reclaimed')


def verify_media(kernels, isos):
    require(set(kernels)==set(isos) and set(kernels) in (set(PAIRS),set(PAIRS)|{'missing'}),'incomplete ISO matrix')
    kernel_hashes={hashlib.sha256(b).hexdigest() for b in kernels.values() if b}
    iso_hashes={hashlib.sha256(b).hexdigest() for b in isos.values() if b}
    require(all(kernels.values()) and len(kernel_hashes)==1 and len(iso_hashes)==len(isos),'media identity')
