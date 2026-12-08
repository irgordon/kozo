"""Build external Gate 3 fixtures and independent service-model inputs, not a kernel."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from harness.fixed_rust_user import read_sections, read_symbols
from harness.phase1_layer_c_oracle import vectors, A, B, E1
from harness.phase2_gate3_oracle import BASE, STACK, Call, Payload, verify_payloads, image_spec, instruction
from tests.run_phase2_admission import payload as gate2_payload


def build(out):
    out.mkdir(parents=True, exist_ok=True)
    for name in ('A', 'A_fault', 'B'):
        b, fault = name == 'B', name == 'A_fault'
        # Explicit PHDRs place B's RO page first in allocation order.
        headers = ('ro PT_LOAD FLAGS(4); ' if b else '') + 'rx PT_LOAD FLAGS(5);'
        sections = f'. = {BASE:#x}; '
        if b:
            headers += ' rw PT_LOAD FLAGS(6);'
            sections += '.rodata : { *(.rodata) } :ro . = ALIGN(4096); '
        sections += '.text : { *(.text) } :rx '
        if b:
            sections += '. = ALIGN(4096); .data : { *(.data) } :rw .bss : { *(.bss) } :rw'
        path = out / f'payload_{name.lower()}.elf'
        with tempfile.TemporaryDirectory() as tmp:
            wd = Path(tmp)
            (wd/'layout.ld').write_text(f'ENTRY(client_entry)\nPHDRS {{ {headers} }}\nSECTIONS {{ {sections} }}\n')
            flags = ['-DCLIENT_B'] if b else ['-DCLIENT_FAULT'] if fault else []
            subprocess.run(['nasm', *flags, '-f', 'elf64', '-o', wd/'client.o',
                            'tests/fixtures/phase2/client.asm'], cwd=ROOT, check=True)
            subprocess.run(['lld', '-flavor', 'gnu', '-m', 'elf_x86_64', '--build-id=none',
                            '-z', 'max-page-size=4096', '-T', 'layout.ld', '-o', path.resolve(),
                            'client.o'], cwd=wd, check=True)
    (out/'bad_entry_rw.elf').write_bytes(gate2_payload('rb_bad_entry_rw'))
    return inspect_payloads(out)


def inspect_payloads(out):
    """Read exact artifact bytes and linked symbols, including during cross-host replay."""
    specs, manifest = {}, {}
    for name in ('A', 'A_fault', 'B'):
        b, fault = name=='B', name=='A_fault'
        data=(out/f'payload_{name.lower()}.elf').read_bytes()
        syms = {s['name']: s['value'] for s in read_symbols(read_sections(data))}
        entry, segs, pages = image_spec(data)
        if entry != BASE+(0x1040 if b else 0) or len(pages) != (3 if b else 1):
            raise ValueError(f'{name}: unexpected linked entry or page budget')
        req, first, _, second, last = vectors(B if b else A, E1)
        site = syms['service_site']
        calls = [Call(1,req,first,site,STACK+0xfe8)]
        if b:
            calls.append(Call(2,second,last,site,STACK+0xfe8))
        opcode = bytes.fromhex('48 8b 07') if fault else bytes.fromhex('0f 05')
        instruction(segs, site, bytes.fromhex('0f 05'))
        instruction(segs, syms['terminal_site'], opcode)
        specs[name] = Payload(data,tuple(calls),syms['terminal_site'],STACK+0xff0,
                              0 if fault else first+last if b else first,
                              opcode if fault else b'',BASE+21*4096 if fault else 0)
        manifest[name] = dict(sha256=hashlib.sha256(data).hexdigest(), entry=hex(entry),
                              service_site=hex(site), terminal_site=hex(syms['terminal_site']),
                              frames=len(pages), result=hex(specs[name].result),
                              calls=[dict(op=c.op,request=hex(c.request),response=hex(c.response),
                                          ret_rip=hex(c.syscall_va+2),ret_rsp=hex(c.rsp)) for c in calls])
    bad = (out/'bad_entry_rw.elf').read_bytes()
    if bad != gate2_payload('rb_bad_entry_rw'):
        raise ValueError('unexpected rollback input')
    specs['bad_elf'] = Payload(bad,(),0,0,0)
    manifest['bad_elf'] = dict(sha256=hashlib.sha256(bad).hexdigest(), expected='REJECT_BAD_ENTRY')
    verify_payloads(specs)
    manifest_path=out/'manifest.json'
    if manifest_path.exists():
        if json.loads(manifest_path.read_text())!=manifest:
            raise ValueError('external payload manifest mismatch')
    else:
        manifest_path.write_text(json.dumps(manifest,indent=2)+'\n')
    return specs


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    build(parser.parse_args().output)
