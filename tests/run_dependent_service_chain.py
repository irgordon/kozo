"""Observe the fixed production chain at instruction boundaries, without guest writes."""
import argparse
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from harness.fixed_rust_user import read_sections, read_symbols
from tests.run_user_exception_controls import boot_image, build_image, parse_memory_words, qmp_command


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def debug_packet(connection, command):
    """Use the TCG gdbstub only for non-patching execution breakpoints and continue."""
    body = command.encode()
    connection.sendall(b'$' + body + b'#' + f'{sum(body) & 255:02x}'.encode())
    require(connection.recv(1) == b'+', 'GDB command was not acknowledged')
    require(connection.recv(1) == b'$', 'Missing GDB response')
    result = bytearray()
    while len(result) < 4096:
        byte = connection.recv(1)
        if byte == b'#':
            break
        require(byte, 'GDB connection closed')
        result.extend(byte)
    checksum = connection.recv(2, socket.MSG_WAITALL)
    require(checksum == f'{sum(result) & 255:02x}'.encode(), 'Invalid GDB response checksum')
    connection.sendall(b'+')
    return result.decode()


def stop_at(connection, process, address):
    require(debug_packet(connection, f'Z1,{address:x},1') == 'OK', 'Cannot set execution breakpoint')
    reply = debug_packet(connection, 'c')
    require(reply.startswith(('T05', 'S05')), f'Unexpected guest stop: {reply}')
    require(debug_packet(connection, f'z1,{address:x},1') == 'OK', 'Cannot remove execution breakpoint')
    registers = qmp_command(process, 'human-monitor-command', {'command-line': 'info registers'})
    values = {k: int(v, 16) for k, v in re.findall(r'\b([A-Z][A-Z0-9]*)\s*=([0-9a-fA-F]+)', registers)}
    require(values.get('RIP') == address, f'QMP stop RIP differs from {address:#x}')
    return values


def memory(process, address, size):
    output = qmp_command(process, 'human-monitor-command', {'command-line': f'x /{size // 4}wx {address:#x}'})
    words = parse_memory_words(output)
    require(len(words) * 4 == size, f'Incomplete QMP memory read at {address:#x}')
    return struct.pack(f'<{len(words)}I', *words)


def observe(connection, process, symbols):
    code, data, stack = 0x400000000000, 0x400000001000, 0x400000002ff0
    user = lambda name: code + symbols[name] - symbols['user_probe_code_start']
    targets = ['user_privilege_probe_start', 'user_response_consumer_start', 'user_final_consumer_start']
    returns = ['user_privilege_probe_after_interrupt', 'user_response_consumer_interrupt_return',
               'user_final_consumer_interrupt_return']
    gprs = 'RAX RBX RCX RDX RSI RDI RBP R8 R9 R10 R11 R12 R13 R14 R15'.split()
    evidence = []
    for ordinal, operand in ((1, 7), (2, 8)):
        result, selector = operand + 1, (operand + 1) & 1
        value = (4096, 2)[selector]
        for count, phase in enumerate((0, 3, 4)):
            regs = stop_at(connection, process, user(targets[count]))
            saved = {reg: regs[reg] for reg in gprs}
            require(not any(saved.values()), f'Nonzero GPR at {targets[count]}: {saved}')
            require((regs['CS'], regs['SS'], regs['RSP'], regs['RFL']) == (0x23, 0x1b, stack, 2),
                    'Invalid outgoing user frame')
            regs = stop_at(connection, process, symbols['privilege_return_handler'])
            require(regs['RSP'] == symbols['privilege_return_stack_top'] - 40, 'Incorrect interrupt stack')
            frame = struct.unpack('<5Q', memory(process, regs['RSP'], 40))
            require(frame == (user(returns[count]), 0x23, 2, stack, 0x1b), 'Incorrect phase-specific interrupt frame')
            context = struct.unpack('<32I', memory(process, symbols['fixed_user_context'], 128))
            require((context[4], *context[27:31]) == (2, 3, count, phase, 2), 'Incorrect ACTIVE context')
            page = memory(process, data, 0x240)
            require(struct.unpack_from('<Q', page, 0x130)[0] == operand, 'Incorrect public seed')
            if count == 0:
                require(struct.unpack_from('<Q', page, 24)[0] == operand and not any(page[0x180:]),
                        'Initial request or initial query storage invalid')
            else:
                response = struct.unpack_from('<12Q', page, 0x80)
                parent = 0
                for word in response:
                    parent ^= word
                header = 3 | (3 << 32)
                require(response[-1] == result, 'Wrong Step-1 result')
                require(struct.unpack_from('<8Q', page, 0x180) == (
                    header, selector, result, parent, header ^ selector ^ result ^ parent, 0, 0, 0),
                    'Dependent query does not bind Step 1')
                if count == 1:
                    require(not any(page[0x1c0:]), 'Dependent response live too early')
                else:
                    response = (header, selector << 32, value, parent, 0, 0)
                    require(struct.unpack_from('<6Q', page, 0x1c0) == response, 'Wrong config response')
                    require(struct.unpack_from('<6Q', page, 0x200) == (
                        header, selector | 1 << 32, result, value, header ^ selector << 32 ^ value ^ parent,
                        parent ^ selector ^ value), 'Wrong final chain record')
            evidence.append(dict(session=ordinal, prior_count=count, phase=phase, gprs=saved,
                                 frame=frame, wire_slots=page.hex()))
        stop_at(connection, process, symbols['privilege_ring0_continuation'])
        context = struct.unpack('<32I', memory(process, symbols['fixed_user_context'], 128))
        require(context[28:30] == (3, 2), 'Missing terminal count and phase')
        for address, size in ((data, 4096), (data + 4096, 4096),
                              (symbols['fixed_user_request_shadow'],
                               symbols['chain_shadows_end'] - symbols['fixed_user_request_shadow'])):
            require(not any(memory(process, address, size)), f'Cleanup readback failed at {address:#x}')
    from tests.run_timer_delivery import capture
    stop_at(connection, process, symbols['execute_post_session_timer'])
    terminal = (1, 32, 2, 0, 2, 6, 0, 0)
    require(struct.unpack('<8I', memory(process, symbols['repeated_user_session_coordinator'], 32)) == terminal,
            'Timer started before session finalization')
    timer = capture("POST_SESSION",connection,process,symbols)
    stop_at(connection, process, symbols['boot_terminal_halt'])
    final = struct.unpack('<8I', memory(process, symbols['repeated_user_session_coordinator'], 32))
    require(final == (1, 32, 2, 0, 2, 6, 0, 0), 'Invalid terminal coordinator')
    return dict(entries=evidence, coordinator=final, post_session_timer=timer)


def negative_controls(output):
    cases = [('SELECTOR', 0), ('PARENT', 0), ('GAP', 0), ('TAIL', 0), ('FOURTH', 0)]
    cases += [(phase, mode) for phase in ('LATE_QUERY', 'LATE_FINAL') for mode in (0, 37)]
    output.mkdir(parents=True, exist_ok=False)
    for case, mode in cases:
        directory = output / f'{case.lower()}-{mode}'
        directory.mkdir()
        environment = os.environ | {'KOZO_CHAIN_CONTROL': case, 'KOZO_FAULT_SESSION': '1',
                                    'KOZO_FAULT_MODE': str(mode), 'KOZO_RUNTIME_OUTPUT': str(directory.resolve())}
        build_image(directory, environment)
        evidence = boot_image(directory)
        serial, state = evidence['serial'], evidence['memory']
        require(not evidence['evidence_blocker'] and evidence['terminal_halted'], f'{case}: not qualified at halt')
        require('KOZO_RUNTIME_RETURN_OK' not in serial and 'RECOVERED=' not in serial, f'{case}: unsafe continuation')
        cleared = [1, 128, 0, 0, 4] + [0] * 27
        if case.startswith('LATE'):
            require(state['context'] == cleared, f'{case}: fault did not halt at CLEARED')
        else:
            captured = observe_guest(directory / 'boot_image', before_failure_reset)
            require(captured['context'] == cleared, f'{case}: transaction failed without verified CLEARED')
            require(state['context'] == [0] * 32, f'{case}: coordinator left live context data')
            evidence['before_coordinator_reset'] = captured
        for name, count in [('chain_shadows', 50), ('user_data', 1024), ('user_stack', 1024),
                            ('request_shadow', 10), ('response_shadow', 24), ('consumption_shadow', 12),
                            ('response_verify', 24), ('saved_continuation', 2)]:
            require(state[name] == [0] * count, f'{case}: incomplete revocation of {name}')
        calls = int(case in ('LATE_FINAL', 'FOURTH'))
        require(state['chain_service_calls'] == [calls, 0], f'{case}: unexpected dependent service count')
        ints = [e for e in evidence['trace_events'] if 'v=81' in e and 'i=1 cpl=3' in e]
        if case.startswith('LATE'):
            require(len(ints) == (1 if case == 'LATE_QUERY' else 2), f'{case}: wrong phase')
            if mode == 0:
                require(evidence['profile_match'] and 'USER_EXCEPTION_REJECT=09' in serial, 'Missing BAD_PHASE')
            else:
                require(evidence['cleanup_disposition'] == 'CLEANED_VERIFIED' and
                        any('v=0e' in e and 'i=0 cpl=3' in e for e in evidence['trace_events']),
                        'Missing verified terminal page fault')
        else:
            require(len(ints) == (4 if case == 'FOURTH' else 2), f'{case}: unexpected interrupt count')
            status = 25 + 8 if case == 'FOURTH' else 21
            require(f'USER_BOUNDARY_FAILURE={status:08X}' in serial.upper(), f'{case}: wrong transaction failure')
        (directory / 'control.json').write_text(json.dumps(evidence, indent=2) + '\n')
        print(f'{case}/{mode}: PASS; entries={len(ints)}, dependent calls={calls}', flush=True)


def before_failure_reset(connection, process, symbols):
    stop_at(connection, process, symbols['invalidate_fixed_user_session_state'])
    return dict(context=list(struct.unpack('<32I', memory(process, symbols['fixed_user_context'], 128))))


def observe_guest(image, probe, trace=None, *, use_gdb=True, raw_serial=False):
    elf = image / 'image-root/boot/kozo/kozo-kernel.elf'
    symbols = {s['name']: s['value'] for s in read_symbols(read_sections(elf.read_bytes()))}
    with tempfile.TemporaryDirectory(prefix='kozo-chain-', dir='/tmp') as directory:
        endpoint = str(Path(directory) / 'debug')
        serial = Path(directory) / 'serial.log'
        cmd = [os.environ.get('KOZO_QEMU_BIN') or shutil.which('qemu-system-x86_64'), '-S',
               '-qmp', 'stdio', '-monitor', 'none',
               '-display', 'none', '-accel', 'tcg', '-machine', 'q35', '-cpu', 'qemu64',
               '-m', '256M', '-no-reboot', '-no-shutdown', '-serial', 'file:' + str(serial),
               '-cdrom', str(image / 'kozo.iso')]
        if use_gdb:
            cmd.extend(['-gdb', f'unix:{endpoint},server=on,wait=off'])
        if trace is not None:
            cmd.extend(['-d', 'int,cpu_reset', '-D', str(trace)])
        with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as process:
            try:
                greeting = json.loads(process.stdout.readline())
                qmp_command(process, 'qmp_capabilities')
                if use_gdb:
                    with socket.socket(socket.AF_UNIX) as debug:
                        debug.settimeout(20)
                        debug.connect(endpoint)
                        result = probe(debug, process, symbols)
                else:
                    result = probe(None, process, symbols)
                qmp_command(process, 'quit')
                process.wait(timeout=5)
            finally:
                if process.poll() is None:
                    process.kill()
            result['qmp'] = greeting['QMP']['version']
            result['serial'] = serial.read_bytes().decode('ascii') if raw_serial else serial.read_text()
            return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--boot-image', type=Path)
    mode.add_argument('--negatives', action='store_true')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.negatives:
        negative_controls(args.output)
        return
    result = observe_guest(args.boot_image, observe)
    from harness.validators_impl.schema import validate_named_document
    contract = json.loads((ROOT / 'contracts/bounded_timer_delivery_contract.v1.json').read_bytes())
    validate_named_document('bounded_timer_delivery_contract_v1', contract)
    profile = ".".join(str(result["qmp"]["qemu"][k]) for k in ("major","minor","micro"))
    expected = contract["profiles"][profile]
    timer = result["post_session_timer"]
    for frame, rule in (("timer_frame","timer_flags"),("completion_frame","completion_flags")):
        require(timer[frame][2] == int(expected[rule],16), f"Incorrect {profile} {frame} flags")
    for frame, offset in (("timer_frame","entry_page_offset"),("completion_frame","completion_page_offset")):
        require(timer[frame][0] == 0x400000000000 + contract["post_session"][offset], "Unexpected timer code offset")
    require(result['serial'].splitlines()[-1] == 'KOZO_RUNTIME_RETURN_OK', 'Missing final marker')
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print('Verified six wire-3 frames, post-session timer delivery, completion and scrub.')


if __name__ == '__main__':
    main()
