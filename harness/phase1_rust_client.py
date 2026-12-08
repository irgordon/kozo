"""Closed two-object build and admission checks for the unlaunched Phase 1 client."""
from pathlib import Path
import hashlib
import re
import shutil
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from harness.fixed_rust_user import object_command, pinned_rustc, read_sections, read_symbols, require
from scripts.kernel_elf_report import read_elf_header, read_program_headers

SOURCE = ROOT / 'userspace/phase1_rust_client'
HELPERS = {'p1_client_syscall', 'p1_client_exit', 'p1_client_trigger_guard_fault'}
PAGE = '.user_client_code'
FAULT = bytes.fromhex('48 8b 07 0f 0b')
CLIENT_SHA256 = 'e23b702c01d3924703dbabf79de65e6277b3ce4072574450ae177b07cbe0502c'


def inspect_object(image, kind):
    require(image[:6] == b'\x7fELF\x02\x01' and struct.unpack_from('<HH', image, 16) == (1, 62),
            'expected x86-64 relocatable object')
    sections = read_sections(image)
    symbols = read_symbols(sections)
    check_object_tables(sections, symbols, kind)


def check_object_tables(sections, symbols, kind):
    for s in sections:
        require(not s['size'] or not re.match(r'^\.(?:data|bss|got|plt|tdata|tbss)(?:\.|$)', s['name']),
                'unexpected storage: ' + s['name'])
    allocated = {s['index']: s for s in sections if s['flags'] & 2 and s['size']}
    allowed = {'rust': HELPERS, 'shim': {'p1_client_main'}, 'bundle': set()}[kind]
    undefined = {s['name'] for s in symbols if not s['section'] and s['name']}
    require(undefined <= allowed and (kind != 'shim' or undefined == allowed), 'unexpected UND')
    for s in allocated.values():
        name = s['name']
        good = (name == PAGE if kind == 'bundle' else name == '.user_client_entry'
                if kind == 'shim' else re.fullmatch(r'\.(text|rodata)(\..+)?', name))
        require(good and s['type'] == 1 and s['flags'] & (1 | 1024) == 0, 'unexpected storage: ' + name)
    require(0 < sum(s['size'] for s in allocated.values()) <= 4096, 'object size')
    for s in sections:
        if s['type'] not in (4, 9) or s['info'] not in allocated:
            continue
        require(s['type'] == 4 and s['entry_size'] == 24, 'unexpected relocation table')
        for pos, info, addend in struct.iter_unpack('<QQq', s['data']):
            target = symbols[info >> 32]
            require((info & 0xffffffff) in (2, 4) and pos+4 <= allocated[s['info']]['size'],
                    'non-PC32/PLT32 relocation')
            require(target['section'] in allocated or
                    (not target['section'] and target['name'] in allowed), 'external relocation')
            if kind == 'bundle':
                require(0 <= target['value'] + addend + 4 < allocated[target['section']]['size'],
                        'relocation target outside bundle')
    if kind != 'rust':
        entries = {s['name']: s for s in symbols}
        entry = entries['p1_client_entry']
        require(entry['section'] in allocated and entry['value'] == 0, 'entry offset')
        sec = allocated[entry['section']]
        fault = entries['p1_client_fault_load']
        require(fault['section'] == sec['index'] and sec['data'][fault['value']:][:5] == FAULT,
                'fault load opcode')
        if kind == 'bundle':
            require(len(allocated) == 1 and sec['flags'] == 6, 'bundle geometry')


def verify_instructions(path, section, body_end):
    # Decode every byte before padding; reject unknown/indirect transfers.
    tool = shutil.which('llvm-objdump') or shutil.which('objdump')
    listing = subprocess.check_output([tool, '-d', '-j', PAGE, '--x86-asm-syntax=intel',
                                       '--print-imm-hex', str(path)], text=True)
    cursor = section['address']
    starts, targets = set(), set()
    for line in listing.splitlines():
        match = re.match(r'^\s*([\da-f]+):\s+((?:[\da-f]{2}\s+)+)\s*(\S+)\s*(.*)$', line)
        if not match:
            continue
        pc, raw, op, args = match.groups()
        pc = int(pc, 16)
        if pc >= body_end:
            break
        require(pc == cursor, 'undecoded client bytes')
        starts.add(pc)
        cursor += len(bytes.fromhex(raw))
        require(op in {'call','ret','ud2','syscall','mov','movabs','push','pop','cmp','test','xor',
                       'add','sub','and','or','inc','dec','lea','nop','int3','je','jne','ja',
                       'jb','jae','jbe','jmp'} and not re.search(
                           r'\b(?:[xyz]mm\d+|mm\d+|[cd]r\d+|[cdefgs]s)\b', args), 'forbidden instruction: '+line)
        if op == 'call' or op.startswith('j'):
            dest = re.match(r'0x([\da-f]+)\b', args)
            require(dest is not None, 'indirect client transfer')
            targets.add(int(dest[1],16))
        if 'rip' in args:
            disp = re.search(r'\[rip(?:\s*([+-])\s*(0x[\da-f]+|\d+))?\]', args)
            require(disp is not None, 'unknown RIP-relative operand')
            offset = int(disp[2] or '0', 0) * (-1 if disp[1] == '-' else 1)
            require(section['address'] <= cursor+offset < body_end, 'external RIP-relative reference')
    require(cursor == body_end and targets <= starts, 'invalid client instruction boundary or target')


def verify_elf(path):
    from scripts.check_phase1_layout import check
    image = path.read_bytes()
    check(image, True)
    sections = read_sections(image)
    syms = {s['name']: s['value'] for s in read_symbols(sections)}
    s = next(s for s in sections if s['name'] == PAGE)
    segments = read_program_headers(image, read_elf_header(image))
    bss = next(s for s in sections if s['name'] == '.bss')
    require(bss['type'] == 8 and not any(p.header_type == 1 and p.file_size and
            p.virtual_address < bss['address'] + bss['size'] and
            bss['address'] < p.virtual_address + p.file_size for p in segments),
            'BSS is file backed')
    check_linked_page(s, syms, segments)
    verify_instructions(path, s, syms['__phase1_client_body_end'])
    require(s['data'][0x0e:0x11] == bytes.fromhex('0f 05 c3') and
            syms['p1_client_fault_load_offset'] == 0x1a, 'service return or fault site drift')
    require(hashlib.sha256(s['data']).hexdigest() == CLIENT_SHA256, 'qualified client digest drift')


def check_linked_page(s, syms, segments):
    start, end, body = (syms[k] for k in ('__phase1_client_code_start','__phase1_client_code_end',
                                           '__phase1_client_body_end'))
    require(s['flags'] == 6 and s['size'] == end-start == 4096 and s['address'] == start
            and start % 4096 == 0 and start < body <= end and syms['p1_client_entry'] == start
            and syms['__kernel_bss_end'] <= start and end <= syms['user_probe_data_start'], 'final page span')
    off = syms['p1_client_fault_load']-start
    require(off == syms['p1_client_fault_load_offset'] and 0 <= off <= body-start-len(FAULT)
            and s['data'][off:off+5] == FAULT, 'final fault load opcode')
    require(any((p.header_type,p.flags,p.virtual_address,p.file_size,p.memory_size,p.offset) ==
                (1,5,start,4096,4096,s['offset']) and p.physical_address ==
                start-syms['KERNEL_VMA']+syms['KERNEL_LMA'] for p in segments), 'client RX PT_LOAD')
    require(s['data'][body-start:] == b'\xcc'*(end-body), 'unexpected client padding')


def build(out):
    shim, rust, bundle = (out / f'phase1_client_{n}.o' for n in ('shim','rust','bundle'))
    subprocess.run(['nasm','-f','elf64',str(SOURCE.relative_to(ROOT)/'shim.asm'),'-o',shim],
                   cwd=ROOT, check=True)
    subprocess.run(object_command(pinned_rustc(ROOT), ROOT, rust, crate='phase1_client',
                                  source='userspace/phase1_rust_client/client.rs'), check=True)
    inspect_object(rust.read_bytes(), 'rust')
    inspect_object(shim.read_bytes(), 'shim')
    subprocess.run(['lld','-flavor','gnu','-r','-T',SOURCE/'bundle.ld','-o',bundle,shim,rust],check=True)
    inspect_object(bundle.read_bytes(), 'bundle')


if __name__ == '__main__':
    cmd, *paths = sys.argv[1:]
    if cmd == 'build':
        build(Path(paths[0]))
    elif cmd == 'validate-elf':
        verify_elf(Path(paths[0]))
    elif cmd == 'validate-objects':
        rust, shim = paths
        inspect_object(Path(rust).read_bytes(), 'rust')
        inspect_object(Path(shim).read_bytes(), 'shim')
    elif cmd == 'validate-bundle':
        inspect_object(Path(paths[0]).read_bytes(), 'bundle')
    else:
        raise SystemExit('unknown client validator command')
