"""Expected Layer C serial protocol. No guest fields supply oracle inputs."""
import re

from harness.phase1_rust_client import CLIENT_SHA256

A, B, E1, E2 = 0x10203040, 0x20406080, 0x10003, 0x20005
CASES = dict(seed_a_e1=(A,E1,0), seed_b_e1=(B,E1,0), seed_a_e2=(A,E2,0),
             exit_after_call1=(A,E1,1), fault_after_call1=(A,E1,2),
             neg_allowlist_control=(A,E1,0))
U64 = (1 << 64)-1
CODE = 0x400000000000
PREFIX = 'KOZO_P1C_'


class OracleError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise OracleError(message)


def vectors(seed, salt):
    first = ((seed ^ salt)+0x100) & U64
    state = ((seed+first) & U64) ^ 0xf0f
    second = (state+0x10000) & U64
    return seed, first, state, second, ((second ^ 0x10003)+0x200) & U64


def expected(case, owner, root, priv, supervisor):
    seed,salt,mode = CASES[case]
    neg = case == 'neg_allowlist_control'
    src = 'SUPERVISOR_GATE_CONTROL' if neg else 'CPL3_RUST_CLIENT'
    req1,resp1,state,req2,resp2 = vectors(seed,salt)
    def h(n):
        return f'0x{n:016x}'
    def gate(source,op,x,res,rc,response,count):
        return dict(source=source,owner=h(owner),gen=1,op=op,seq=op,operand=h(x),reserved=h(res),
                    rc=rc,resp=h(response),odin_calls=count,copyout=count)
    yield 'LAUNCH', dict(source=src,gen=1,owner=h(owner),seed=h(seed),salt=h(salt),mode=mode,
                         cr3=h(root),priv_pa=h(priv))
    if neg:
        for probe,operand,res in [('N1',0xdeadbeef,0),('N2',A,1)]:
            yield 'GATE', gate(src,1,operand,res,'REJECT_INVALID_OPERAND',0,0)
            yield 'NEG_SENTINEL', dict(probe=probe,before=h(0xa5a55a5aa5a55a5a),after=h(0xa5a55a5aa5a55a5a))
    else:
        yield 'GATE', gate(src,1,req1,0,'OK',resp1,1)
        yield 'WITNESS', dict(trigger=['CALL2_SYSCALL','EXIT_SYSCALL','PF_FAULT'][mode],
                              cr0_wp=1,aperture_va=h(0xffffffff803fe008),pte=h((1<<63)|priv|1),
                              priv_state_after_1=h(state),unmapped_pte=h(0))
        if mode == 0:
            yield 'GATE', gate(src,2,req2,0,'OK',resp2,2)
    kind = 'CONTROL_DONE' if neg else 'FAULTED' if mode==2 else 'EXITED'
    count = 0 if neg else 1 if mode else 2
    yield 'TERM', dict(kind=kind,code=hex(int(mode==1)),vector='0x0e' if mode==2 else '0x00',
                       ec=hex(4 if mode==2 else 0),cr2=h(CODE+0x4000 if mode==2 else 0),
                       rip=h(0 if neg else CODE+(0x1a if mode==2 else 0x18)),
                       incoming_cr3=h(supervisor if neg else root))
    yield 'TEARDOWN', dict(grant_state='REVOKED',user_leaves_or='0x0',scrub_qwords=1536,
                           scrub_or='0x0',aperture_pte='0x0',shadow_or='0x0',idt14_restored=1,msrs_restored=1)
    yield 'GATE', gate('POST_REVOKE_GATE_PROBE',2,0x20426e8c,0,'REJECT_REVOKED_GRANT',0,count)
    yield 'CONTINUATION', dict(fn='complete_phase1_client_lifecycle',count=1,source=src,
                               term=kind,odin_calls=count,copyout=count,scrub_verified=1,
                               revoked_probe='REJECT_REVOKED_GRANT')


def verify_case(case, serial, root, priv, supervisor):
    lines = serial.splitlines()
    bounds = ['KOZO_POST_SESSION_TIMER_SCRUBBED','KOZO_CAPABILITY_DISPATCH_ENTER','KOZO_RUNTIME_RETURN_OK']
    require(all(lines.count(b)==1 for b in bounds),'missing or duplicate boundary')
    start,end,done = map(lines.index,bounds)
    require(start < end < done, 'boot ordering')
    actual = [line for line in lines if line.startswith(PREFIX)]
    require(actual == lines[start+1:end] and actual, 'window')
    m = re.search(r' owner=0x([0-9a-f]{16}) ',actual[0])
    require(m and int(m[1],16)!=0 and root and priv and not ((root|priv|supervisor)&4095), 'launch identity')
    rows = list(expected(case,int(m[1],16),root,priv,supervisor))
    require(len(rows)==len(actual),'record count')
    for line,(tag,fields) in zip(actual,rows):
        # Canonical rendering enforces the exact schema, encoding and values even under -O.
        want = PREFIX+tag+' '+' '.join(f'{k}={v}' for k,v in fields.items())
        require(line==want,f'{case}: expected {want!r}, received {line!r}')


def verify_cross_boot_suite(digests):
    require(set(digests)==set(CASES),'incomplete six-case digest set')
    require(all(v==CLIENT_SHA256 for v in digests.values()),'qualified client digest drift')
