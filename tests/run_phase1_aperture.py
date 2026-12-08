"""Inspect the Layer A boot self-test without switching to the client root."""
import json
from pathlib import Path
import re
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tests.run_dependent_service_chain import observe_guest, qmp_command, require
from tests.run_timer_delivery import qwords
from tests.run_user_exception_controls import terminal_registers_match


def inspect(_, proc, symbols):
    def monitor(command):
        return qmp_command(proc, 'human-monitor-command', {'command-line': command})

    def page(name):
        return qwords(proc, symbols[name], 512)

    qmp_command(proc, 'cont')
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        registers = monitor('info registers')
        if terminal_registers_match(registers, symbols['boot_terminal_halt']):
            break
        time.sleep(.05)
    else:
        raise ValueError('Did not reach terminal halt: ' + registers)
    qmp_command(proc, 'stop')
    wp = int(re.search(r'\bCR0=([0-9a-fA-F]+)', registers)[1], 16) & 0x10000
    require(wp, 'CR0.WP clear')
    root = int(re.search(r'\bCR3=([0-9a-fA-F]+)', registers)[1], 16)
    delta = root - symbols['governed_pml4']
    require(root == qwords(proc, symbols['p1_supervisor_root'], 1)[0], 'live root')
    mask = 0x000ffffffffff000
    roots = [('governed_pml4', 'governed_kernel_pdpt', 'governed_kernel_pd', 'governed_kernel_pt',
              'governed_user_pdpt', 'governed_user_pd', 'governed_user_pt'),
             ('p1_client_pml4', 'p1_kern_pdpt', 'p1_kern_pd', 'p1_kern_pt',
              'p1_user_pdpt', 'p1_user_pd', 'p1_user_pt')]
    arena = set(range(symbols['__phase1_arena_start'] + delta,
                      symbols['__phase1_arena_end'] + delta, 4096))
    for top, kp, kd, kt, up, ud, ut in roots:
        for table, edges in [(top, {511: (kp, 3), 128: (up, 7)}),
                             (kp, {510: (kd, 3)}), (kd, {1: (kt, 3)}),
                             (up, {0: (ud, 7)}), (ud, {0: (ut, 7)})]:
            entries = page(table)
            require({i for i, x in enumerate(entries) if x} == set(edges), table)
            for i, (child, flags) in edges.items():
                require(entries[i] & ~0x20 == (symbols[child] + delta) | flags, child)
        for table in (kt, ut):
            require(not any(x & 1 and (x & mask) in arena for x in page(table)), 'arena PFN alias')

    src, dst = page('governed_kernel_pt'), page('p1_kern_pt')
    inventory = ('p1_restore_supervisor_root', 'p1_supervisor_root', 'governed_gdt',
                 'governed_tss', 'governed_idt', 'privilege_return_stack', 'double_fault_stack')
    slots = {symbols[name] >> 12 & 511 for name in inventory}
    require({i for i, x in enumerate(dst) if x} == slots and not any(dst[510:]), 'allowlist')
    for i in slots:
        require(dst[i] & ~0x60 == src[i] & ~0x60 and dst[i] & 5 == 1, 'leaf clone')
    pair = qwords(proc, symbols['p1_live_leaf_pair'], 2)
    require(pair == (min(arena) | (1 << 63) | 1, 0) and src[510] == 0, 'aperture lifecycle')
    return dict(root=hex(root), arena=list(map(hex, sorted(arena))), live=list(map(hex, pair)),
                client_slots=sorted(slots), wp=True, image_end=hex(symbols['__kernel_loaded_image_end']))


if __name__ == '__main__':
    receipt = observe_guest(Path(sys.argv[1]), inspect, use_gdb=False)
    lines = receipt['serial'].splitlines()
    require(lines.count('KOZO_PHASE1_APERTURE_OK') == 1 and
            lines[-1] == 'KOZO_RUNTIME_RETURN_OK', 'incomplete observation')
    version = receipt['qmp']['qemu']
    require('.'.join(str(version[k]) for k in ('major', 'minor', 'micro')) == sys.argv[2], 'wrong profile')
    print(json.dumps(receipt, indent=2))
