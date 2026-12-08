"""Admit the real Gate 3 payload fixtures with the unchanged, non-executing Gate 2 kernel."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from harness.phase2_gate1_oracle import fnv1a64, require
from harness.phase2_gate3_oracle import PAIRS, image_spec, live_leaves, verify_media
from tests.build_phase2_gate3_payloads import build
from tests.run_dependent_service_chain import observe_guest
from tests.run_phase2_admission import capture


def run(out, profile):
    out.mkdir(parents=True, exist_ok=True)
    payloads = build(out)
    subprocess.run([ROOT/'scripts/build_boot_image.sh'], check=True, env=os.environ | dict(
        KOZO_PHASE2_CONTROL='ADMISSION', KOZO_RUNTIME_OUTPUT=str(out),
        KOZO_PHASE2_IMAGES=str(out), KOZO_PHASE2_INPUT_SET='external'))
    kernels, isos, receipts = {}, {}, {}
    for case, pair in PAIRS.items():
        iso = out/'boot_image'/f'p2_g2_{case}.iso'
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp)
            (tree/'kozo.iso').symlink_to(iso)
            elf = tree/'image-root/boot/kozo/kozo-kernel.elf'
            elf.parent.mkdir(parents=True)
            cmd = ['xorriso','-osirrox','on','-indev',iso]
            for name,dest in [('kozo-kernel.elf',elf),('a.elf',tree/'a'),('b.elf',tree/'b')]:
                cmd.extend(['-extract','/boot/kozo/'+name,dest])
            subprocess.run(cmd, check=True)
            require([(tree/n).read_bytes() for n in ('a','b')] ==
                    [payloads[n].image for n in pair], 'external module provenance')
            kernels[case],isos[case] = elf.read_bytes(),iso.read_bytes()
            result = observe_guest(tree,capture,use_gdb=False)
        require('.'.join(str(result['qmp']['qemu'][k]) for k in ('major','minor','micro')) == profile,
                'unexpected QEMU profile')
        serial = result.pop('serial')
        (out/f'{case}.serial.log').write_text(serial)
        records = [line.split() for line in serial.splitlines()
                   if line.startswith(('KOZO_P2G2_ADMIT ', 'KOZO_P2G2_ROLLBACK '))]
        require(len(records)==2 and serial.splitlines()[-1]=='KOZO_RUNTIME_RETURN_OK','incomplete boot')
        for slot,name in enumerate(pair):
            data = payloads[name].image
            entry,_,pages = image_spec(data)
            fields = dict(field.split('=',1) for field in records[slot][1:])
            count = len(pages)+3
            require(fields['slot']==str(slot) and fields['digest']==f'0x{fnv1a64(data):016x}'
                    and fields['executed']=='0' and fields['grant_state']=='NONE'
                    and fields['reclaimed_frames']==str(count), 'incorrect admission trace')
            if name=='bad_elf':
                require(fields.get('reason')=='REJECT_BAD_ENTRY' and fields.get('stage')=='ENTRY',
                        'rollback was not after runtime allocation')
            else:
                require(records[slot][0]=='KOZO_P2G2_ADMIT' and int(fields['entry'],16)==entry,
                        'external entry not admitted')
            require(tuple(result['snapshots'][slot][6:])==live_leaves(pages,result['pool_pa'])[:21],
                    'saved pre-reclaim PTEs')
        receipts[case] = dict(result, modules=pair, iso=hashlib.sha256(isos[case]).hexdigest(),
                              kernel=hashlib.sha256(kernels[case]).hexdigest(),executed=False)
    verify_media(kernels,isos)
    (out/'admission.json').write_text(json.dumps(receipts,indent=2)+'\n')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True,type=Path)
    parser.add_argument('--profile', required=True,choices=('8.2.2','11.1.2'))
    args=parser.parse_args()
    run(args.output.resolve(),args.profile)
