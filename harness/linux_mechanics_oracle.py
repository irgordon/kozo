"""Expected Linux probe results. No guest receipt supplies an expectation."""
from harness.linux_admission_oracle import require

GPRS = "RDI RSI RDX R10 R8 R9 RBX RBP R12 R13 R14 R15 RSP".split()
FS_BASE = 0x4097b8
RSP = 0x602f30
MASK = (1<<64)-1
CALLS = ((65535,-38,0),(158,0,0),(158,-22,0),(158,-22,0),(158,-22,0),
         (218,1,0),(16,-25,0),(20,-9,0),(20,-22,0),(20,-22,2),
         (20,-22,2),(20,-14,0),(20,-14,2),(20,6,5),(3,0,0),
         (3,-9,0),(16,-9,0),(20,-9,0))


def check_return(before,after,rc,site,root,fs,live_fs):
    require(all(before[k]==after[k] for k in GPRS),"Linux GPR drift")
    require(after["CS"]==0x23 and after["CR3"]==root and after["RSP"]==RSP and
            after["RCX"]==after["RIP"]==site+2 and after["RAX"]==rc&MASK,
            "wrong hardware return")
    require(fs==live_fs and not (after["RFL"]&0x200),"FS restore or IF")


def expected(case,sites,term,root,orig):
    fault=case=="GUARD"
    calls=CALLS[1:2] if fault else CALLS
    require(len(sites)==len(calls),"site count")
    rows=[f"LAUNCH gen=1 owner=0x0000000033600001 personality=LINUX root_pa={root:#018x} entry=0x00000000004010d5 rsp={RSP:#018x} orig_fs_base={orig:#018x} client_fs_base=0x0000000000000000 grant_state=ACTIVE"]
    opens=13 # 10 image copies, two stack clears, one stack readback
    count=fs=0
    for seq,((nr,rc,delta),site) in enumerate(zip(calls,sites),1):
        if nr==158 and rc==0: fs=FS_BASE
        if nr==20 and rc>0: count+=rc
        rows.append(f"CALL seq={seq} nr={nr} rc={rc} ret_rip={site+2:#018x} ret_rsp={RSP:#018x} client_fs_base={fs:#018x} kernel_fs_base={orig:#018x} opens_before={opens} opens_after={opens+delta} stdout_bytes=0 stderr_bytes={count} aperture_pte=0x0")
        opens+=delta
    kind="FAULT_PF" if fault else "EXIT"
    rows.append(f"TERM gen=1 kind={kind} status={int(not fault)} vector={14 if fault else 0} ec={4 if fault else 0} cr2={0x600000 if fault else 0:#018x} rip={term if fault else term+2:#018x} rsp={RSP:#018x} incoming_cr3={root:#018x} kernel_fs_base={orig:#018x} grant_state=REVOKED")
    rows.append("RECLAIM frames=12 scrub_qwords=6144 scrub_or=0x0 user_leaves_or=0x0 tables_or=0x0 aperture_pte=0x0 capture_or=0x0 client_fs_base=0x0000000000000000 fs_restored=1")
    rows.append(f"SUMMARY launched=1 exited={int(not fault)} faulted={int(fault)} syscall_entries={1 if fault else 19} native_dispatches=0 pool_qwords=6144 pool_or=0x0 staging_qwords=8192 staging_or=0x0 grant_state=REVOKED")
    return ["KOZO_P3B_G2_"+row for row in rows]


def verify(serial,rows):
    raw=serial.split("\n"); names=[s.removesuffix("\r") for s in raw]
    bounds=("KOZO_POST_SESSION_TIMER_SCRUBBED","KOZO_CAPABILITY_DISPATCH_ENTER","KOZO_RUNTIME_RETURN_OK")
    require(all(names.count(b)==1 for b in bounds),"boot markers")
    a,b,c=map(names.index,bounds)
    require(a<b<c and raw[a+1:b]==rows and [s for s in raw if "KOZO_P3B_G2_" in s]==rows,
            "wrong mechanics receipts")
