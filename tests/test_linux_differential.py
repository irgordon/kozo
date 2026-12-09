import hashlib
import unittest
from harness.phase3b_gate3_oracle import PIN,OracleError,check_capture,check_clean,rows,verify_wire


def sample():
    ref=dict(module=PIN,argv=["echo","hello"],envp=[],modes={})
    hardware=[]
    for mode in ("WR","RO"):
        out,err=(b"hello\n",b"") if mode=="WR" else (b"",b"echo: ferror <stdout>: Bad file descriptor\n")
        calls=[(158,0),(218,345),(16,-25),(20,6 if out else -9)]
        if err: calls.extend((20,n) for n in (6,16,1,19,1))
        calls.extend([(3,0),(231,None)])
        ref["modes"][mode]=dict(stdout=out.hex(),stderr=err.hex(),exit=int(bool(err)),calls=calls,
            stdout_sha256=hashlib.sha256(out).hexdigest(),stderr_sha256=hashlib.sha256(err).hexdigest())
        hw=[]
        for i,(n,rc) in enumerate(calls):
            a,b,c=(0x1002,0x4097b8,0) if n==158 else (0,0,0)
            if n==20:a,b,c=(1 if i==3 else 2,0x602000,2)
            if n==231:a=int(bool(err))
            hw.append((n,a,b,c,1 if n==20 and rc>0 else 0))
        hardware.append(hw)
    return ref,hardware


class LinuxDifferentialTests(unittest.TestCase):
    def test_wire_and_order(self):
        ref,hw=sample()
        expected=rows("WR_RO",ref,hw,4096,0)
        wire="\n".join(["KOZO_POST_SESSION_TIMER_SCRUBBED",*expected,
                        "KOZO_CAPABILITY_DISPATCH_ENTER","KOZO_RUNTIME_RETURN_OK",""])
        verify_wire(wire,expected)
        for old,new in (("fd1_mode=WR","fd1_mode=RO"),("fs_base_init=0x0","fs_base_init=0x1"),
                        ("stdout_hex=6865","stdout_hex=6965"),("stop=3","stop=4"),("seq=2","seq=1"),
                        ("staging_scrub_or=NA","staging_scrub_or=0x0"),("pt510=0x0\n","pt510=0x0\r\n")):
            with self.subTest(old=old),self.assertRaises(OracleError):
                verify_wire(wire.replace(old,new),expected)
        with self.assertRaises(OracleError):rows("RO_WR",ref,hw,4096,0)
        n,a,b,c,_=hw[1][3];hw[1][3]=(n,a,b,c,1)
        with self.assertRaises(OracleError):rows("WR_RO",ref,hw,4096,0)
        ref["modes"]["WR"]["calls"][0]=(999,0)
        with self.assertRaises(OracleError):rows("WR_RO",ref,hw,4096,0)

    def test_physical_checks(self):
        module=b"abc";pool=bytes(49152);tables=bytes(32768);stage=module.ljust(65536,b"\0")
        check_clean(pool,tables,stage,module,False)
        for p,t,s,final in ((pool[:-1]+b"X",tables,stage,False),(pool,tables[:-1]+b"X",stage,False),
                            (pool,tables,stage[:-1]+b"X",False),(pool,tables,stage,True)):
            with self.assertRaises(OracleError):check_clean(p,t,s,module,final)
        with self.assertRaises(OracleError):
            check_capture(dict(stdout=bytes(256),stderr=bytes(255)+b"X",stdout_len=0,stderr_len=0),
                          dict(stdout="",stderr=""))
