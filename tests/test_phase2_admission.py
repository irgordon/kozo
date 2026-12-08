import struct
import unittest

from harness.phase2_gate1_oracle import OracleError, expected_reject_lines, BOUNDS
from tests.run_phase2_admission import BASE, EXPECTED, PAGE, payload, verify


class AdmissionMatrixTests(unittest.TestCase):
    def test_handoff_rejection_summary_is_exact_and_lf_only(self):
        rows=expected_reject_lines('REJECT_NO_RESPONSE',0)
        summary=('KOZO_P2G2_SUMMARY handoff=REJECT_NO_RESPONSE modules=0 admitted=0 rolled_back=0 '
                 'cr3_switches=0 legacy_user_ok=1 alloc_mask=0x00 user_leaves_or=0x0 '
                 'arena_qwords=3584 arena_or=0x0 staging_qwords=8192 staging_or=0x0 '
                 'aperture_pte=0x0 limine_ptrs_zero=1 grant_state=NONE')
        serial='\n'.join([BOUNDS[0], *rows[:-1],summary,rows[-1],*BOUNDS[1:]])+'\n'
        verify('missing',dict(serial=serial))
        for bad in (summary+' ',summary+'\r',summary.replace('0x00','0x0'),
                    summary.replace('modules=0','modules=00'),
                    summary.replace('rolled_back=0','rolled_back=1'),summary+'\n'+summary):
            with self.subTest(bad=bad), self.assertRaises(OracleError):
                verify('missing',dict(serial=serial.replace(summary,bad)))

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
        for first in ([7,1,1,0,1,0]+[pa|5]+[0]*20,
                      [7,1,1,1,0,0]+[pa|5]+[0]*20,
                      [7,1,1,1,1,0]+[pa|7]+[0]*20):
            with self.assertRaises(OracleError):
                verify('wx_and_overlap',dict(pool_pa=pa,snapshots=[first],serial=''))
