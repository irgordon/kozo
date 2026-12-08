import struct
import sys
import tempfile
import unittest
from pathlib import Path

from harness import phase1_rust_client as client
from scripts.check_phase1_layout import check_reservation, check_legacy_page
from scripts.kernel_elf_report import ProgramHeader


class Phase1ClientTests(unittest.TestCase):
    def setUp(self):
        self.text = dict(index=1, name='.text', size=8, type=1, flags=6, data=bytes(8))
        self.symbols = [dict(name='p1_client_main', section=1, value=0)]

    def test_rust_undefined(self):
        helpers = [dict(name=n, section=0, value=0) for n in client.HELPERS]
        client.check_object_tables([self.text], self.symbols + helpers, 'rust')
        with self.assertRaisesRegex(ValueError, 'unexpected UND'):
            client.check_object_tables([self.text], self.symbols + helpers +
                                       [dict(name='odin_service_dispatch', section=0)], 'rust')

    def test_writable_section(self):
        for name in ('.data', '.bss.client'):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'storage'):
                client.check_object_tables([self.text, dict(self.text, name=name, flags=3)], self.symbols, 'rust')

    def test_relocation_kind(self):
        for kind in (1, 9):
            reloc = dict(index=2, name='.rela.text', type=4, flags=0, size=24, info=1,
                         entry_size=24, data=struct.pack('<QQq', 0, kind, -4))
            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, 'PC32/PLT32'):
                client.check_object_tables([self.text, reloc], self.symbols, 'rust')

    def test_closed_bundle(self):
        page = dict(self.text, name=client.PAGE, data=b'\xcc'*3 + client.FAULT)
        symbols = [dict(name='p1_client_entry', section=1, value=0),
                   dict(name='p1_client_fault_load', section=1, value=3)]
        client.check_object_tables([page], symbols, 'bundle')
        with self.assertRaisesRegex(ValueError, 'unexpected UND'):
            client.check_object_tables([page], symbols + [dict(name='p1_client_exit', section=0)], 'bundle')
        with self.assertRaisesRegex(ValueError, 'fault load opcode'):
            client.check_object_tables([dict(page, data=b'\xcc'*3+b'\x0f\x0b'*3)], symbols, 'bundle')

    def test_final_page(self):
        start = 0xffffffff8021e000
        data = client.FAULT + b'\xcc' * (4096-len(client.FAULT))
        page = dict(address=start, flags=6, size=4096, offset=4096, data=data)
        symbols = dict(__phase1_client_code_start=start, __phase1_client_code_end=start+4096,
                       __phase1_client_body_end=start+5, p1_client_entry=start, p1_client_fault_load=start,
                       p1_client_fault_load_offset=0, KERNEL_VMA=start, KERNEL_LMA=0x200000,
                       __kernel_bss_end=start, user_probe_data_start=start+4096)
        segment = ProgramHeader(1, 5, 4096, start, 0x200000, 4096, 4096, 4096)
        client.check_linked_page(page, symbols, [segment])
        with self.assertRaisesRegex(ValueError, 'page span'):
            client.check_linked_page(dict(page, size=8192), dict(symbols, __phase1_client_code_end=start+8192), [segment])

    def test_short_load_reservation(self):
        segment = ProgramHeader(1, 6, 0, 0x1000, 0x1000, 0, 12288, 4096)
        check_reservation([segment], 0x1000, 0x4000)
        with self.assertRaisesRegex(ValueError, 'PT_LOAD'):
            check_reservation([segment], 0x1000, 0x4001)

    def test_corrupt_legacy_probe(self):
        with self.assertRaisesRegex(ValueError, 'probe page drift'):
            check_legacy_page(dict(size=4096, data=bytes(4095)+b'\x01'))


def verify_linked_mutations(path):
    """Run against a real build as well as the portable unit fixtures above."""
    from scripts.kernel_elf_report import read_elf_header, read_program_headers
    original = path.read_bytes()
    sections = client.read_sections(original)
    symbols = {s['name']: s['value'] for s in client.read_symbols(sections)}
    section = next(s for s in sections if s['name'] == client.PAGE)
    legacy = next(s for s in sections if s['name'] == '.user_probe_code')
    h = read_elf_header(original)
    end = symbols['__phase1_arena_end']
    i, segment = next((i,p) for i,p in enumerate(read_program_headers(original,h))
                      if p.header_type == 1 and p.virtual_address < end <= p.virtual_address+p.memory_size)
    cases = [
        (legacy['offset'], bytes([original[legacy['offset']] ^ 1]), 'legacy user probe page drift'),
        (h.program_header_offset+i*h.program_header_entry_size+40,
         struct.pack('<Q', end-segment.virtual_address-1), 'PT_LOAD'),
        (section['offset']+symbols['p1_client_fault_load_offset'], b'\x0f\x0b', 'fault load opcode'),
        (section['offset']+1, struct.pack('<i',4096), 'boundary or target'),
        (section['offset'], b'\x0f\x28\xc0', 'forbidden instruction'),
        (section['offset'], b'\xfa', 'forbidden instruction'),
    ]
    with tempfile.TemporaryDirectory() as tmp:
        mutant = Path(tmp)/'client.elf'
        for pos, replacement, diagnostic in cases:
            modified = bytearray(original)
            modified[pos:pos+len(replacement)] = replacement
            mutant.write_bytes(modified)
            with unittest.TestCase().assertRaisesRegex(ValueError, diagnostic):
                client.verify_elf(mutant)


if __name__ == '__main__':
    verify_linked_mutations(Path(sys.argv[1]))
