"""Qualify external module capture without admitting or launching an image."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from harness.phase2_gate1_oracle import require, verify_gate1_pair, verify_gate1_reject


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def boot(iso, serial, qemu):
    cmd = [qemu, '-machine','q35','-accel','tcg','-m','256M','-cpu','qemu64',
           '-display','none','-monitor','none','-serial','file:'+str(serial),
           '-no-reboot','-no-shutdown','-cdrom',str(iso)]
    with subprocess.Popen(cmd) as proc:
        try:
            deadline = time.monotonic()+20
            while time.monotonic() < deadline and proc.poll() is None:
                if serial.exists() and b'KOZO_RUNTIME_RETURN_OK' in serial.read_bytes().splitlines():
                    return serial.read_bytes().decode('ascii')
                time.sleep(.05)
            raise ValueError(f"boot did not finish; see {serial}")
        finally:
            proc.terminate()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--profile', required=True, choices=('11.1.2','8.2.2'))
    parser.add_argument('--replay', type=Path, help='Previously packaged ISO directory')
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True,exist_ok=True)
    a, b = bytes(range(256))*128, b'\x00KOZO\xffgate1\x00'
    qemu = os.environ.get('KOZO_QEMU_BIN','qemu-system-x86_64')
    version = subprocess.check_output([qemu,'--version'],text=True).splitlines()[0].split()
    require(version[3] == args.profile,'unexpected emulator version')
    if not args.replay:
        (out/'a.bin').write_bytes(a)
        (out/'b.bin').write_bytes(b)
        env = os.environ | dict(KOZO_PHASE2_CONTROL='HANDOFF', KOZO_RUNTIME_OUTPUT=str(out),
                                KOZO_MODULE_A=str(out/'a.bin'),KOZO_MODULE_B=str(out/'b.bin'))
        subprocess.run([ROOT/'scripts/build_boot_image.sh'],env=env,check=True)
    images = args.replay or out/'boot_image'
    receipts, logs = {}, {}
    errors = dict(missing=('REJECT_NO_RESPONSE',0),single=('REJECT_BAD_COUNT',1),
                  empty=('REJECT_EMPTY_MODULE',2), oversized=('REJECT_OVERSIZED_MODULE',2))
    with tempfile.TemporaryDirectory() as tmp:
        for case in ('ab','ba',*errors):
            iso = images/f'p2_g1_{case}.iso'
            elf = Path(tmp)/f'{case}.elf'
            subprocess.run(['xorriso','-osirrox','on','-indev',iso,'-extract',
                            '/boot/kozo/kozo-kernel.elf',elf],check=True)
            logs[case] = boot(iso,out/f'{case}.serial.log',qemu)
            if case in errors:
                verify_gate1_reject(case,logs[case],*errors[case])
            receipts[case] = dict(iso=sha(iso), kernel=sha(elf),
                                  records=[l for l in logs[case].splitlines() if l.startswith('KOZO_P2G1_')])
    require(len({r['kernel'] for r in receipts.values()}) == 1,'kernel drift')
    verify_gate1_pair(a,b,logs['ab'],logs['ba'],receipts['ab']['kernel'],receipts['ba']['kernel'],
                      receipts['ab']['iso'],receipts['ba']['iso'])
    (out/'receipt.json').write_text(json.dumps(dict(profile=args.profile,cases=receipts),indent=2)+'\n')


if __name__ == '__main__':
    main()
