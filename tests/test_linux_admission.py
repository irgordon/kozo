import struct
import unittest

from harness.linux_admission_oracle import expected_pool,records,verify_memory,verify_serial
from tests.linux_admission_inputs import modules


class InactiveLinuxEvidence(unittest.TestCase):
    def test_reference_must_be_pinned(self):
        with self.assertRaises(ValueError):
            modules(bytes(34496))

    def test_post_acquisition_requires_file_data(self):
        b=bytearray(4096)
        struct.pack_into("<IIQQQQQQ",b,64,1,4,0,0x400000,0,512,512,4096)
        expected=expected_pool(b,1)
        self.assertEqual(verify_memory(b,1,expected),1)
        with self.assertRaises(ValueError):
            verify_memory(b,1,bytes(49152))

    def test_exact_receipts(self):
        want=records("budget",34496,4096,8192)
        wire="\n".join(["KOZO_POST_SESSION_TIMER_SCRUBBED",*want,
                        "KOZO_CAPABILITY_DISPATCH_ENTER","KOZO_RUNTIME_RETURN_OK",""])
        verify_serial(wire,want)
        for old,new in (("before_fail=10","before_fail=0"),("scrub_qwords=5120","scrub_qwords=0"),
                        ("executed=0","executed=1"),("pool_or=0x0","pool_or=0x1"),
                        ("grant_state=NONE\n","grant_state=NONE\r\n")):
            with self.subTest(old=old), self.assertRaises(ValueError):
                verify_serial(wire.replace(old,new),want)
