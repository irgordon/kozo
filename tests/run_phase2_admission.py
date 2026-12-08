"""Gate 2: verify two ordered admissions per ISO and no surviving frames."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from harness.phase2_gate1_oracle import expected_handoff_lines, expected_reject_lines, fnv1a64, require
from tests.run_dependent_service_chain import observe_guest, qmp_command
from tests.run_timer_delivery import qwords
from tests.run_user_exception_controls import parse_memory_words, terminal_registers_match

BASE = 0x400000000000
PAGE = 4096
PAIRS = dict(pos_and_hdr=('valid_multi_seg','early_bad_header'),
             wx_and_overlap=('rb_seg1_wx','rb_seg1_overlap'),
             entry_and_valid=('rb_bad_entry_rw','valid_multi_seg'),
             budget_reclaim=('rb_budget_mid_seg','valid_multi_seg'))
# status, number of image pages, runtime pages, dirty pages
EXPECTED = dict(valid_multi_seg=(0,3,3,3), early_bad_header=(3,0,0,0),
                rb_seg1_wx=(7,1,0,1), rb_seg1_overlap=(12,1,0,1),
                rb_bad_entry_rw=(14,2,3,2), rb_budget_mid_seg=(13,4,0,4))
REJECTIONS = {3: ('EHDR',0,'REJECT_BAD_TYPE'), 7: ('PHDR',1,'REJECT_BAD_FLAGS'),
              12: ('PHDR',1,'REJECT_SEGMENT_OVERLAP'), 14: ('ENTRY',0,'REJECT_BAD_ENTRY'),
              13: ('PHDR',1,'REJECT_FRAME_BUDGET')}


def payload(name):
    segments = [(0,5,1),(2,4,1),(4,6,1)]
    entry = BASE + 7
    if name == 'rb_seg1_wx':
        segments[1] = (2,7,1)
    elif name == 'rb_seg1_overlap':
        segments[1] = (0,4,1)
    elif name == 'rb_bad_entry_rw':
        segments = [(0,5,1),(4,6,1)]
        entry = BASE+4*PAGE
    elif name == 'rb_budget_mid_seg':
        segments = [(0,5,2),(4,6,3)]
    data = bytearray(PAGE)
    struct.pack_into('<16sHHIQQQIHHHHHH',data,0,b'\x7fELF\x02\x01\x01',
                     3 if name=='early_bad_header' else 2,62,1,entry,64,0,0,64,56,len(segments),0,0,0)
    for i,(leaf,flags,pages) in enumerate(segments):
        n = pages*PAGE-41
        struct.pack_into('<IIQQQQQQ',data,64+i*56,1,flags,len(data),BASE+leaf*PAGE,0,n,pages*PAGE,PAGE)
        data.extend(bytes([0x5a+i])*n+bytes(41))
    return bytes(data)


def capture(_,proc,sym):
    def mon(command):
        return qmp_command(proc,'human-monitor-command',{'command-line':command})
    qmp_command(proc,'cont')
    deadline=time.monotonic()+15
    while time.monotonic()<deadline:
        regs=mon('info registers')
        if terminal_registers_match(regs,sym['boot_terminal_halt']):
            break
        time.sleep(.05)
    else:
        raise ValueError('no normal halt: '+regs)
    qmp_command(proc,'stop')
    root=int(mon(f"gva2gpa {sym['governed_pml4']:#x}").strip().removeprefix('gpa: '),16)
    require(int(re.search(r'\bCR3=([0-9a-fA-F]+)',regs)[1],16)==root,'wrong final CR3')
    pa=sym['__phase2_arena_start']+root-sym['governed_pml4']
    for offset in range(0,7*PAGE,128):
        words=parse_memory_words(mon(f'xp /32wx {pa+offset:#x}'))
        require(words==[0]*32,'physical pool read incomplete or nonzero')
    require(qwords(proc,sym['p2_alloc_mask'],1)==(0,), 'allocation leak')
    require(qwords(proc,sym['p2_user_pt'],512)==(0,)*512,'user mapping leak')
    require(qwords(proc,sym['governed_kernel_pt']+510*8,1)==(0,), 'aperture leak')
    return dict(pool_pa=pa,zero_physical_qwords=3584,
                snapshots=[qwords(proc,sym['p2_receipts']+i*27*8,27) for i in range(2)])


def verify(pair,result):
    require(pair in PAIRS or pair=='missing','unknown matrix case')
    names=PAIRS.get(pair,())
    handoff='OK' if names else 'REJECT_NO_RESPONSE'
    lines=(expected_handoff_lines(*(payload(n) for n in names)) if names else
           expected_reject_lines(handoff,0))
    scrub=lines.pop()
    admitted=0
    for slot,name in enumerate(names):
        status,image,runtime,dirty=EXPECTED[name]
        count=image+runtime
        fields=result['snapshots'][slot]
        mask=(1<<image)-1 | (0x70 if runtime else 0)
        require(tuple(fields[:6])==(status,mask,count,dirty,count,0),'rollback accounting: '+name)
        layout=[0]*21
        image_leaves = [(0,5),(2,4),(4,6)] if not status else (
            [(0,5),(4,6)] if status==14 else [(0,5),(1,5),(4,6),(5,6)] if status==13 else [(0,5)])
        for i,(leaf,flags) in enumerate(image_leaves[:image]):
            layout[leaf]=(result['pool_pa']+i*PAGE) | {5:5,4:2**63+5,6:2**63+7}[flags]
        if runtime:
            for i,leaf in enumerate((16,18,20)):
                layout[leaf]=(result['pool_pa']+(4+i)*PAGE) | (2**63+7)
        require(list(fields[6:])==layout,'pre-release mapping mismatch: '+name)
        data=payload(name)
        prefix=f'slot={slot} len={len(data)} digest=0x{fnv1a64(data):016x}'
        if status:
            stage,index,reason=REJECTIONS[status]
            line=f'KOZO_P2G2_ROLLBACK {prefix} stage={stage} phdr={index} reason={reason} acquired_before_fail={count}'
        else:
            admitted+=1
            line=(f'KOZO_P2G2_ADMIT {prefix} phdrs=3 image_frames={image} runtime_frames={runtime} '
                  f'entry=0x{BASE+7:016x} entry_pte=0x{layout[0]:016x} rx_pte=0x{layout[0]:016x} '
                  f'ro_pte=0x{layout[2]:016x} rw_pte=0x{layout[4]:016x} bss_tail_or=0x0 guards_or=0x0')
        lines.append(line+f' reclaimed_frames={count} alloc_mask_after=0x00 user_leaves_or=0x0 scrub_qwords={512*count} scrub_or=0x0 aperture_pte=0x0 executed=0 grant_state=NONE')
    lines.append(f'KOZO_P2G2_SUMMARY handoff={handoff} modules={len(names)} admitted={admitted} rolled_back={len(names)-admitted} cr3_switches=0 legacy_user_ok=1 alloc_mask=0x00 user_leaves_or=0x0 arena_qwords=3584 arena_or=0x0 staging_qwords=8192 staging_or=0x0 aperture_pte=0x0 limine_ptrs_zero=1 grant_state=NONE')
    lines.append(scrub)
    serial=[s if s.startswith('KOZO_P2G') else s.removesuffix('\r') for s in result['serial'].split('\n')]
    bounds=('KOZO_POST_SESSION_TIMER_SCRUBBED','KOZO_CAPABILITY_DISPATCH_ENTER','KOZO_RUNTIME_RETURN_OK')
    require(all(serial.count(x)==1 for x in bounds),'missing or duplicate window boundary')
    start,end,done=map(serial.index,bounds)
    require(start<end<done and serial[start+1:end]==lines and
            [s for s in serial if s.lstrip().startswith('KOZO_P2G')]==lines,'record sequence: '+pair)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--profile',choices=('8.2.2','11.1.2'),required=True)
    parser.add_argument('--replay',type=Path)
    args=parser.parse_args()
    out=args.output.resolve(); out.mkdir(parents=True,exist_ok=True)
    if not args.replay:
        for name in EXPECTED:
            (out/(name+'.elf')).write_bytes(payload(name))
        subprocess.run([ROOT/'scripts/build_boot_image.sh'],env=os.environ | dict(
            KOZO_PHASE2_CONTROL='ADMISSION',KOZO_RUNTIME_OUTPUT=str(out),KOZO_PHASE2_IMAGES=str(out)),check=True)
    results={}
    for pair in (*PAIRS,'missing'):
        iso=((args.replay or out/'boot_image')/f'p2_g2_{pair}.iso').resolve()
        with tempfile.TemporaryDirectory() as tmp:
            tree=Path(tmp); (tree/'kozo.iso').symlink_to(iso)
            elf=tree/'image-root/boot/kozo/kozo-kernel.elf'; elf.parent.mkdir(parents=True)
            subprocess.run(['xorriso','-osirrox','on','-indev',iso,'-extract','/boot/kozo/kozo-kernel.elf',elf],check=True)
            result=observe_guest(tree,capture,use_gdb=False,raw_serial=True)
            require('.'.join(str(result['qmp']['qemu'][k]) for k in ('major','minor','micro'))==args.profile,'wrong QEMU')
            verify(pair,result)
            (out/f'{pair}.serial.log').write_text(result.pop('serial'))
            result.update(kernel=hashlib.sha256(elf.read_bytes()).hexdigest(),iso=hashlib.sha256(iso.read_bytes()).hexdigest())
            results[pair]=result
    require(len({r['kernel'] for r in results.values()})==1,'different kernel bytes')
    (out/'receipt.json').write_text(json.dumps(results,indent=2)+'\n')


if __name__=='__main__':
    main()
