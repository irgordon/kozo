"""Generate exact Gate 3 wire expectations from native results and hardware stops."""
import hashlib

PREFIX="KOZO_P3B_G3_"
PIN="7494fc2896b3c2718414d92bf93ce755e80b7536c7cae07494c663919098cd65"


class OracleError(ValueError):
    pass


def require(cond,msg):
    if not cond: raise OracleError(msg)


def validate_native(ref):
    require(ref["module"]==PIN and ref["argv"]==["echo","hello"] and ref["envp"]==[],"native provenance")
    for mode in ("WR","RO"):
        r=ref["modes"][mode];wr=mode=="WR"
        out=b"hello\n" if wr else b""
        err=b"" if wr else b"echo: ferror <stdout>: Bad file descriptor\n"
        for k,data in (("stdout",out),("stderr",err)):
            require(r[k]==data.hex() and r[k+"_sha256"]==hashlib.sha256(data).hexdigest(),"native "+k)
        require(r["exit"]==int(not wr),"native exit")
        calls=r["calls"]
        seq=[158,218,16]+[20]*(1 if wr else 6)+[3,231]
        require([n for n,_ in calls]==seq and calls[1][1]>0,"native sequence or TID")
        require([v for _,v in calls][2:]==([-25,6,0,None] if wr else [-25,-9,6,16,1,19,1,0,None]),"native results")
        require(calls[0][1]==0,"native SET_FS")


def check_capture(raw,reference):
    for key in ("stdout","stderr"):
        data=bytes.fromhex(reference[key])
        require(raw[key]==data.ljust(256,b"\0") and raw[key+"_len"]==len(data),"capture "+key)


def check_clean(pool,tables,stage,module,final):
    require(pool==bytes(6144*8) and tables==bytes(4096*8),"pool or table residue")
    require(stage==(bytes(65536) if final else module.ljust(65536,b"\0")),"staging lifetime")


def rows(order,ref,slots,root,orig):
    validate_native(ref)
    require(order in ("WR_RO","RO_WR") and len(slots)==2,"slot order")
    result=[f"ORDER order={order} mod_bytes=34496 staging_pages=16 pool_frames=12 pt_pages=8 seed=SEED0 orig_fs_base={orig:#018x}"]
    summary=[]
    for i,(mode,calls) in enumerate(zip(order.split("_"),slots)):
        gen=i+1;identity=f"slot={i} gen={gen}";r=ref["modes"][mode]
        result.append(f"LAUNCH {identity} fd1_mode={mode} entry=0x00000000004010d5 rsp=0x0000000000602f30 cr3={root:#018x} fs_base_init=0x0 image_frames=10 stack_frames=2 pt_pages=8 client_pt510=0x0")
        require(len(calls)==len(r["calls"]),"hardware syscall count")
        totals=[0,0]
        for seq,((nr,rc),hw) in enumerate(zip(r["calls"],calls),1):
            n,a,b,c,delta=hw
            require(n==nr,"hardware syscall order")
            if nr==231:
                require(a==r["exit"],"hardware exit_group")
                break
            if nr==158: require((a,b)==(0x1002,0x4097b8),"SET_FS arguments")
            if nr==218: rc=1
            if nr==20:
                require(a in (1,2) and c==2 and 0x601000<=b<=0x603000-32,"writev arguments")
                if rc<0: require(a==1 and mode=="RO" and delta==0,"aperture on EBADF")
                else: totals[a-1]+=rc
            else: require(delta==0,"unexpected aperture open")
            result.append(f"CALL {identity} seq={seq} nr={nr} a0={a:#018x} a1={b:#018x} a2={c:#018x} ret={rc} apt_opens_delta={delta} fs_base=0x00000000004097b8 stdout_len={totals[0]} stderr_len={totals[1]}")
        out,err=totals
        require([out*2,err*2]==[len(r["stdout"]),len(r["stderr"])],"capture counts")
        result += [f"TERM {identity} reason=EXIT_GROUP nr=231 raw_status={r['exit']} exit_code={r['exit']} calls={len(calls)-1} client_fs_base=0x00000000004097b8 sup_fs_restored=1 cr3_restored=1 pt510=0x0 stdout_len={out} stderr_len={err}",
            f"CAPTURE {identity} stdout_len={out} stdout_hex={r['stdout'] or 'NONE'} stderr_len={err} stderr_hex={r['stderr'] or 'NONE'}",
            f"STOP stop={1+2*i} phase=SLOT{i}_DIRTY {identity} pt510=0x0",
            f"RECLAIM {identity} revoked=1 pool_scrub_or=0x0 pt_scrub_or=0x0 capture_scrub_or=0x0 staging_scrubbed={i} staging_scrub_or={'0x0' if i else 'NA'} fs_base_restored=1 fd_table_reset=1 pt510=0x0",
            f"STOP stop={2+2*i} phase={'FINAL_CLEAN' if i else 'INTER_SLOT_CLEAN'} {identity} pt510=0x0"]
        summary.append(f"gen{gen}_mode={mode} gen{gen}_exit={r['exit']} gen{gen}_stdout_len={out} gen{gen}_stderr_len={err}")
    result.append(f"SUMMARY order={order} slots=2 "+" ".join(summary)+" inter_slot_clean=1 final_clean=1 staging_scrubbed=1 pt510=0x0 fs_base_restored=1 legacy_user_ok=1")
    return [PREFIX+r for r in result]


def verify_wire(serial,want):
    raw=serial.split("\n");names=[x.removesuffix("\r") for x in raw]
    bounds=("KOZO_POST_SESSION_TIMER_SCRUBBED","KOZO_CAPABILITY_DISPATCH_ENTER","KOZO_RUNTIME_RETURN_OK")
    require(all(names.count(b)==1 for b in bounds),"boot boundary")
    a,b,c=map(names.index,bounds)
    require(a<b<c and raw[a+1:b]==want and [s for s in raw if PREFIX in s]==want,"differential wire mismatch")
