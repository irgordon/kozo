import struct
import unittest

from harness.phase2_gate1_oracle import OracleError
from tests.run_phase2_admission import BASE, EXPECTED, PAGE, payload, verify


class AdmissionMatrixTests(unittest.TestCase):
    def test_images_fit_transport_and_include_dirty_pages(self):
        for name in EXPECTED:
            image = payload(name)
            self.assertLessEqual(len(image), 32768)
            self.assertEqual(image[PAGE:PAGE+32], b'\x5a'*32)
        image = payload('rb_budget_mid_seg')
        self.assertEqual([struct.unpack_from('<Q',image,64+56*i+40)[0] for i in range(2)],
                         [2*PAGE,3*PAGE])

    def test_entry_rejection_is_inside_admitted_rw(self):
        image = payload('rb_bad_entry_rw')
        entry, = struct.unpack_from('<Q',image,24)
        self.assertEqual(entry, BASE+4*PAGE)
        _, flags, _, va, *_ = struct.unpack_from('<IIQQQQQQ',image,120)
        self.assertEqual((flags,va),(6,entry))

    def test_rollback_counts_and_pre_scrub_permissions_are_required(self):
        pa = 0x100000
        for first in ([3,1,1,0,1,0]+[pa|5]+[0]*20,
                      [3,1,1,1,0,0]+[pa|5]+[0]*20,
                      [3,1,1,1,1,0]+[pa|7]+[0]*20):
            with self.assertRaises(OracleError):
                verify('wx_and_overlap',dict(pool_pa=pa,snapshots=[first],serial=''))
