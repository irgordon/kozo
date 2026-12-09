import unittest
from harness.phase3a_gate1_oracle import OracleError
from harness.phase3a_gate3_oracle import raster,records,verify


class KeyOrderTests(unittest.TestCase):
    def setUp(self):
        self.serial="\n".join(["KOZO_POST_SESSION_TIMER_SCRUBBED",
            *records("AB",4096,8192),"KOZO_CAPABILITY_DISPATCH_ENTER","KOZO_RUNTIME_RETURN_OK",""])
        self.frames=[b"P6\n640 480\n255\n"+raster(k) for k in
                     (None,"INIT","A","B",None,None,"CLIENT2",None)]

    def test_expected_rasters(self):
        hashes=verify(self.serial,self.frames,"AB",4096,8192)
        self.assertEqual(len(set(hashes)),5)
        ba=list(self.frames)
        ba[2],ba[3]=ba[3],ba[2]
        serial="\n".join(["KOZO_POST_SESSION_TIMER_SCRUBBED",*records("BA",4096,8192),
                          "KOZO_CAPABILITY_DISPATCH_ENTER","KOZO_RUNTIME_RETURN_OK",""])
        verify(serial,ba,"BA",4096,8192)
        with self.assertRaises(OracleError):
            verify(serial,self.frames,"BA",4096,8192)

    def test_rejects_false_isolation_evidence(self):
        for old,new in (("drained_bytes=2","drained_bytes=0"),("opens_after=3","opens_after=4"),
                        ("gen=2 next_event=0 result=EMPTY","gen=2 next_event=0 result=A"),
                        ("surface_pa=0x0000000000002000","surface_pa=0x0000000000003000"),
                        ("supervisor_clear_writes=2048","supervisor_clear_writes=1024")):
            with self.subTest(old=old),self.assertRaises(OracleError):
                verify(self.serial.replace(old,new),self.frames,"AB",4096,8192)
        with self.assertRaises(OracleError):
            verify(self.serial,self.frames[:4]+[self.frames[3]]+self.frames[5:],"AB",4096,8192)
