"""Gate 3 live proof; inspect each incarnation before entry and again at its first syscall."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from harness.phase2_gate3_oracle import PAIRS, verify_boot, verify_media
from tests.build_phase2_gate3_payloads import build, inspect_payloads
from tests.run_dependent_service_chain import observe_guest, qmp_command, require, stop_at
from tests.run_timer_delivery import qwords
from tests.run_user_exception_controls import parse_memory_words


def observation(names,payloads):
    def inspect(debug,proc,sym):
        def mon(cmd):
            return qmp_command(proc,'human-monitor-command',{'command-line':cmd})
        def base():
            return int(mon(f"gva2gpa {sym['governed_pml4']:#x}").strip().removeprefix('gpa: '),16)
        def phys(pa,size):
            data=bytearray()
            for off in range(0,size,128):
                n=min(128,size-off)//4
                words=parse_memory_words(mon(f'xp /{n}wx {pa+off:#x}'))
                require(len(words)==n,'incomplete physical read')
                data.extend(struct.pack(f'<{n}I',*words))
            return bytes(data)
        snapshots={}
        for slot,name in enumerate(names):
            if name=='bad_elf':
                stop_at(debug,proc,sym['p2_emit_slot'])
                delta=base()-sym['governed_pml4']
                require(phys(sym['__phase2_arena_start']+delta,28672)==bytes(28672),
                        'rollback residue before successor admission')
                continue
            stop_at(debug,proc,sym['g3_launch_trampoline'])
            delta=base()-sym['governed_pml4']
            snapshots[slot]=qwords(proc,sym['p2_user_pt'],512)
            # Inspect the real inactive upper subtree, not just a guest summary bit.
            targets=('p2_client_pml4','g3_kp','g3_kd','g3_kt')
            for parent,child,i in zip(targets,targets[1:],(511,510,1)):
                table=qwords(proc,sym[parent],512)
                require(table[i]&~0x60 == (sym[child]+delta)|3,'transition hierarchy')
                require({k for k,v in enumerate(table) if v} ==
                        ({128,511} if parent==targets[0] else {i}), 'extra parent mapping')
            leaves=qwords(proc,sym['g3_kt'],512)
            roles={'g3_launch_trampoline':1,'g3_transition_data':(1<<63)|3,
                   'g3_transition_stack':(1<<63)|3,'double_fault_stack':(1<<63)|3,
                   'governed_gdt':(1<<63)|1,'governed_tss':(1<<63)|1,'governed_idt':(1<<63)|1}
            expected={sym[k]>>12&511:((sym[k]&~4095)+delta)|flags for k,flags in roles.items()}
            tss_end=sym['governed_tss']+103
            expected[tss_end>>12&511]=((tss_end&~4095)+delta)|(1<<63)|1
            allow=set(expected)
            require({i for i,v in enumerate(leaves) if v}==allow and 7 in allow and
                    510 not in allow and 511 not in allow,'upper leaf inventory')
            require(len(allow)<=7 and all(leaves[i]&~0x60==expected[i] for i in allow),
                    'transition leaf PFN or permission')
            regs=stop_at(debug,proc,int.from_bytes(payloads[name].image[24:32],'little'))
            require(regs['CR3']==sym['p2_client_pml4']+delta and regs['CS']==0x23 and
                    all(regs[s]==0x1b for s in ('SS','DS','ES')) and
                    regs['FS']==regs['GS']==0 and regs['RSP']==0x400000014ff0 and
                    not regs['RFL'] & 0x200 and not regs['CR4'] & (1<<17) and
                    all(regs[k]==0 for k in ('RAX','RBX','RCX','RDX','RSI','RDI','RBP',
                        'R8','R9','R10','R11','R12','R13','R14','R15')), 'hardware user entry')
            regs=stop_at(debug,proc,sym['g3_lstar'])
            require(regs['CR3']==sym['p2_client_pml4']+delta,'syscall did not enter from client root')
            incoming_flags=regs['R11']
            regs=stop_at(debug,proc,payloads[name].calls[0].syscall_va+2)
            # Debugger stops may set RF; PUSHFQ at CPL3 would mask it too.
            require(regs['CR3']==sym['p2_client_pml4']+delta and regs['CS']==0x23 and
                    regs['SS']==regs['DS']==regs['ES']==0x1b and regs['RAX']==0 and
                    regs['RSP']==payloads[name].calls[0].rsp and
                    regs['R11']==(incoming_flags & 0x8d5)|2 and
                    regs['RFL'] & ~0x10000 ==regs['R11'], 'hardware SYSRET flags or selectors')
            if name=='A_fault':
                regs=stop_at(debug,proc,sym['g3_pf'])
                require(regs['CR2']==payloads[name].guard_address and regs['CR3']==sym['p2_client_pml4']+delta,
                        'fault origin')
                frame=qwords(proc,regs['RSP'],6)
                require(frame[:3]==(4,payloads[name].terminal_site,0x23) and frame[5]==0x1b,'hardware fault frame')
            stop_at(debug,proc,sym['p2_emit_slot'])
            require(phys(sym['__phase2_arena_start']+delta,28672)==bytes(28672),'slot-boundary pool residue')
        regs=stop_at(debug,proc,sym['boot_terminal_halt'])
        sup=base()
        delta=sup-sym['governed_pml4']
        require(all(regs[k]==0x10 for k in ('SS','DS','ES')) and regs['FS']==regs['GS']==0 and
                regs['CR3']==sup and qwords(proc,sym['p2_alloc_mask'],1)==(0,) and
                qwords(proc,sym['p2_user_pt'],512)==(0,)*512 and
                qwords(proc,sym['governed_kernel_pt']+510*8,1)==(0,), 'terminal mapping leak')
        arena=sym['__phase2_arena_start']+delta
        return dict(snapshots=snapshots,root=sym['p2_client_pml4']+delta,arena=arena,
                    pool=phys(arena,28672))
    return inspect


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--output',required=True,type=Path)
    ap.add_argument('--profile',required=True,choices=('11.1.2','8.2.2'))
    ap.add_argument('--replay',type=Path)
    args=ap.parse_args()
    out=args.output.resolve(); out.mkdir(parents=True,exist_ok=True)
    payloads=inspect_payloads(args.replay.parent/'modules') if args.replay else build(out/'modules')
    if not args.replay:
        subprocess.run([ROOT/'scripts/build_boot_image.sh'],check=True,env=os.environ|dict(
            KOZO_PHASE2_CONTROL='EXECUTION',KOZO_PHASE2_IMAGES=str(out/'modules'),KOZO_RUNTIME_OUTPUT=str(out)))
    kernels,isos,results={},{},{}
    for case,names in (*PAIRS.items(),('missing',())):
        iso=((args.replay or out/'boot_image')/f'p2_g3_{case}.iso').resolve()
        with tempfile.TemporaryDirectory() as tmp:
            tree=Path(tmp); (tree/'kozo.iso').symlink_to(iso)
            elf=tree/'image-root/boot/kozo/kozo-kernel.elf'
            elf.parent.mkdir(parents=True)
            cmd=['xorriso','-osirrox','on','-indev',iso,'-extract','/boot/kozo/kozo-kernel.elf',elf]
            for letter,name in zip('ab',names):
                cmd.extend(['-extract',f'/boot/kozo/{letter}.elf',tree/letter])
            subprocess.run(cmd,check=True)
            for letter,name in zip('ab',names):
                require((tree/letter).read_bytes()==payloads[name].image,'packaged external image mismatch')
            result=observe_guest(tree,observation(names,payloads),use_gdb=True,raw_serial=True)
            version=result['qmp']['qemu']
            require('.'.join(str(version[k]) for k in ('major','minor','micro'))==args.profile,'profile')
            serial=result.pop('serial')
            (out/f'{case}.serial.log').write_bytes(serial.encode('ascii'))
            pool=result.pop('pool')
            verify_boot(serial,pool,case,payloads,result['root'],result['arena'],
                        (0x33400001,0x33400002),32,result['snapshots'])
            kernels[case]=elf.read_bytes()
            isos[case]=iso.read_bytes()
            result.update(kernel=hashlib.sha256(kernels[case]).hexdigest(),
                          iso=hashlib.sha256(isos[case]).hexdigest(),zero_physical_qwords=len(pool)//8)
            results[case]=result
    verify_media(kernels,isos)
    (out/'receipt.json').write_text(json.dumps(results,indent=2)+'\n')


if __name__=='__main__':
    main()
