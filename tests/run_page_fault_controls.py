"""Qualify only the ADR 0024 fixture and its terminal fallback."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from harness.fixed_rust_user import read_sections, read_symbols, require
from harness.runtime_evidence_taxonomy import get_smoke_marker_order
from harness.validators_impl.schema import validate_named_document
from tests.run_user_exception_controls import boot_image, build_image, reusable_state_issue, write_fixture_checksums

CONTRACT = json.loads((ROOT / 'contracts/bounded_page_fault_contract.v0.json').read_bytes())
CASES = CONTRACT['control_expectations']


def inspect_linked_image(folder, case):
    elf = folder / 'boot_image/image-root/boot/kozo/kozo-kernel.elf'
    sections = read_sections(elf.read_bytes())
    symbols = {s['name']: s['value'] for s in read_symbols(sections)}
    anchor = symbols['pf_authorized_probe_rip']
    page = next(s for s in sections if s['name'] == '.user_probe_code')
    offset = anchor - page['address']
    rip = 0x400000000000 + offset
    require(0 <= offset <= 4093 and symbols['__kozo_authorized_pf_rip'] ==
            (0 if case == 'DISABLED' else rip), 'Incorrect linked PF authorization')
    require(symbols['__kozo_authorized_ud2_rip'] == 0, 'Unexpected enabled UD site')
    if not case:
        require(page['data'][offset-13:offset+3] == bytes.fromhex('48b800400000004000006a029d488b00'),
                'Qualified clean probe changed')
        start, end = symbols['bounded_pf_verify'], symbols['bounded_pf_reject']
        dis = subprocess.check_output(['objdump', '-d', f'--start-address={start:#x}',
                                       f'--stop-address={end:#x}', str(elf)], text=True)
        (folder / 'pf-verifier.disassembly.txt').write_text(dis)
        from scripts.kernel_elf_report import parse_disassembly_instructions, normalize_instruction_operands, instruction_target
        ops = [(a,m,normalize_instruction_operands(o),o) for a,m,o in parse_disassembly_instructions(dis)]
        slot = [i for i,(_,m,o,_) in enumerate(ops) if m.startswith('mov') and o=='0x18(rsp),rdx']
        require(len(slot)==1, 'Missing unique saved flags load')
        window = ops[slot[0]+1:slot[0]+6]
        a,b,c,d,e = window
        require(a[1].startswith('cmp') and a[2]=='0x2,rdx' and b[1]=='je' and
                instruction_target(b[3])==e[0] and c[1].startswith('cmp') and c[2]=='0x10002,rdx' and
                d[1]=='jne' and instruction_target(d[3])==end, 'Not an exact two-value flags predicate')
    return rip


def inspect_capture(record, session, case, rip, folder):
    disposition, reason = CASES[record['control']][1:]
    memory = record['memory']
    frame = memory['pf_frame']
    require(frame == memory['pf_frame_physical'] and len(frame)==12, 'Virtual/physical PF frame mismatch')
    ec, ip, cs, flags, sp, ss = [a | b << 32 for a,b in zip(frame[::2],frame[1::2])]
    regs = (folder/'registers.txt').read_text()
    reg = lambda name: int(re.search(rf'\b{name}=([0-9a-fA-F]+)', regs)[1],16)
    cr2 = reg('CR2')
    expected_va = int(CONTRACT['fault_site']['probe_va'],16)
    expected_ec = {'WRITE':6, 'PRESENT':7, 'FETCH':0x14}.get(case,4)
    require(ec==expected_ec and (cs,ss,sp)==(35,27,int(CONTRACT['fault_site']['rsp'],16)), 'Unexpected real frame')
    require(ip==(expected_va if case=='FETCH' else rip), 'Unexpected hardware RIP')
    require(cr2=={'CR2':expected_va+8,'PRESENT':0x400000000fff}.get(case,expected_va), 'Unexpected hardware CR2')
    faults = [s for s in record['trace_events'] if 'v=0e ' in s]
    require(len(faults)==1 and faults==record['trace_events'][-1:] and
            f'e={ec:04x} i=0 cpl=3 IP={cs:04x}:{ip:016x}' in faults[0] and
            f'SP={ss:04x}:{sp:016x} CR2={cr2:016x}' in faults[0], 'Ambiguous real PF')
    trace = (folder/'qemu-int.log').read_text()
    require('CPU Reset' not in trace.split(faults[0],1)[1], 'Reset after PF')
    expected_version = '8.2.2' if os.environ.get('KOZO_HOSTED_UBUNTU_24_04') else '11.1.2'
    require(record['qemu_upstream_version']==expected_version and
            (expected_version!='11.1.2' or record['qemu_package_string']==''), 'Unqualified QMP profile')
    expected_flags = int(CONTRACT['qemu_profiles'][expected_version],16)
    require(flags==(expected_flags + 16 if case=='FLAGS_AF' else expected_flags), 'PF saved flags profile mismatch')
    require(memory['probe_leaf'][0]&1==0 and record['terminal_halted'], 'Missing terminal or probe evidence')
    markers = [line for line in record['serial'].splitlines() if line.startswith('KOZO_')]
    require(markers==list(get_smoke_marker_order())[:24+(session-1)*11], 'Wrong session prefix or later success')
    complete = record['serial'].splitlines().count('USER_PAGE_FAULT_RECOVERED=0e')
    require(memory['record']==[1,64]+[0]*14 and 'USER_EXCEPTION_RECOVERED=' not in record['serial'], 'UD recovery touched')
    record.update(pf_saved_flags=hex(flags), pf_cr2=hex(cr2), pf_observed_rip=hex(ip))
    require(memory['pf_record'][2:]==[0,0], 'CR2 shadow not scrubbed')
    if disposition=='RECOVERY_COMPLETE':
        require(complete==1 and record['cleanup_disposition'] is None and memory['pf_record']==[3,session,0,0],
                'Missing independent Odin observation')
        require(memory['session_coordinator'][3]==0 and memory['runtime_snapshot']==[0]*16,
                'Odin did not unwind the failed session')
    else:
        require(complete==0 and record['cleanup_disposition']==disposition, 'Wrong terminal disposition')
        if reason:
            require(reg('R15')==reason, 'Wrong primary rejection predicate')
        if disposition=='UNSAFE_SKIPPED':
            require(memory['context'][4]==2 and memory['user_data'][78]==1 and memory['pf_record']==[0]*4,
                    'Unsafe path claimed cleanup')
            return
        if disposition=='READBACK_FAILED':
            require(memory['pf_record']==[1,session,0,0] and memory['context'][4]==4, 'Stage advanced after failure')
            if case=='CLEANUP':
                require(memory['user_data'][0]==1, 'Missing cleanup mismatch')
                return
        else:
            require(memory['pf_record']==[0]*4, 'Rejection advanced the PF stage')
    require(memory['context']==[1,128,0,0,4]+[0]*27 and not reusable_state_issue(memory), 'Unverified revocation')


def execute(folder, name):
    folder.mkdir()
    case = CASES[name][0]
    session = 2 if name=='pf_session_2' else 1
    env = os.environ | dict(KOZO_RUNTIME_OUTPUT=str(folder.resolve()), KOZO_FAULT_MODE='37',
                            KOZO_FAULT_SESSION=str(session), KOZO_PF_CONTROL=case)
    build_image(folder.resolve(), env)
    rip = inspect_linked_image(folder,case)
    record = boot_image(folder.resolve())
    record['control'] = name
    inspect_capture(record,session,case,rip,folder)
    record['result'] = 'PASS'
    record['pf_mechanism'] = ('real' if case in ('', 'CR2', 'WRITE', 'PRESENT', 'FETCH', 'FLAGS_AF')
                              else 'disabled site' if case == 'DISABLED' else 'synthetic')
    record['pf_primary'] = ('RECOVERY_COMPLETE' if 'USER_PAGE_FAULT_RECOVERED=0e' in record['serial']
                            else CONTRACT['terminal_primary'])
    (folder/'control.json').write_text(json.dumps(record,indent=2)+'\n')
    write_fixture_checksums(folder)
    return dict(control=name, result='PASS', mechanism=record['pf_mechanism'], primary=record['pf_primary'],
                disposition=record['cleanup_disposition'] or 'RECOVERY_COMPLETE', pf_saved_flags=record['pf_saved_flags'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--control', choices=CASES, action='append')
    opts = parser.parse_args()
    validate_named_document('bounded_page_fault_contract',CONTRACT)
    opts.output.mkdir(parents=True,exist_ok=False)
    results=[]
    for name in opts.control or CASES:
        try:
            result=execute(opts.output/name,name)
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
            result=dict(control=name,result='FAIL',detail=str(exc))
        results.append(result)
        print(json.dumps(result),flush=True)
    if not opts.control:
        folder=(opts.output/'mutual-exclusion').resolve()
        folder.mkdir()
        env=os.environ | dict(KOZO_RUNTIME_OUTPUT=str(folder),KOZO_FAULT_SESSION='1',KOZO_FAULT_MODE='37',KOZO_PF_CONTROL='BOTH')
        code=subprocess.run(['bash','scripts/build_boot_image.sh'],cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        (folder/'build.log').write_text(code.stdout)
        ok=code.returncode!=0 and 'PF and UD recovery sites cannot both be armed' in code.stdout and not (folder/'boot_image/kozo.iso').exists()
        results.append(dict(control='mutual_exclusion_link_gate',result='PASS' if ok else 'FAIL'))
    (opts.output/'results.json').write_text(json.dumps(results,indent=2)+'\n')
    write_fixture_checksums(opts.output)
    return int(any(r['result']!='PASS' for r in results))


if __name__=='__main__':
    sys.exit(main())
