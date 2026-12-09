import unittest
from harness.linux_mechanics_oracle import expected,verify,check_return,GPRS,RSP,FS_BASE


class LinuxMechanicsTests(unittest.TestCase):
    def test_register_and_fs_corruption(self):
        before={k:i+1 for i,k in enumerate(GPRS)}|{"RSP":RSP}
        after=before|dict(RIP=0x401002,RCX=0x401002,RAX=(1<<64)-38,CS=35,CR3=4096,RFL=2)
        args=(-38,0x401000,4096,FS_BASE)
        check_return(before,after,*args,FS_BASE)
        for k in GPRS:
            with self.subTest(k=k),self.assertRaises(ValueError):
                check_return(before,after|{k:0},*args,FS_BASE)
        with self.assertRaises(ValueError):
            check_return(before,after,*args,0)

    def test_atomic_refusal_fault_and_reclamation(self):
        for case,n in (("RETURN",18),("GUARD",1)):
            rows=expected(case,list(range(0x401100,0x401100+n)),0x401500,4096,0)
            def stream(records):
                return "\n".join(["KOZO_POST_SESSION_TIMER_SCRUBBED",*records,
                                  "KOZO_CAPABILITY_DISPATCH_ENTER","KOZO_RUNTIME_RETURN_OK",""])
            data=stream(rows)
            verify(data,rows)
            for old,new in (("tables_or=0x0","tables_or=0x1"),("stderr_bytes=0","stderr_bytes=1"),
                            ("kernel_fs_base=0x0000000000000000","kernel_fs_base=0x00000000004097b8")):
                with self.assertRaises(ValueError):
                    verify(data.replace(old,new),rows)
            with self.assertRaises(ValueError):
                verify(stream([rows[0],*reversed(rows[1:])]),rows)
            if case=="GUARD":
                with self.assertRaises(ValueError):
                    verify(stream(rows[:-2]+[rows[1]]+rows[-2:]),rows)
