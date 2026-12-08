import unittest
from harness.phase1_layer_c_oracle import (A,B,E1,E2,CASES,CLIENT_SHA256,OracleError,
                                         expected,require,verify_case,verify_cross_boot_suite,vectors)


class LifecycleOracleTests(unittest.TestCase):
    def log(self,case):
        rows = expected(case, 1, 4096, 8192, 12288)
        lines = ['KOZO_POST_SESSION_TIMER_SCRUBBED']
        lines += ['KOZO_P1C_'+t+' '+' '.join(f'{k}={v}' for k,v in row.items()) for t,row in rows]
        return '\n'.join(lines+['KOZO_CAPABILITY_DISPATCH_ENTER','KOZO_RUNTIME_RETURN_OK'])

    def test_cases(self):
        for case in CASES:
            verify_case(case,self.log(case),4096,8192,12288)
        for seed,salt,state,last in [(A,E1,0x20416e8c,0x2043708f),(B,E1,0x4081cd0c,0x4083cf0f),
                                     (A,E2,0x20426e8a,0x20427089)]:
            self.assertEqual(vectors(seed,salt)[2::2],(state,last))

    def test_wire_and_evidence_mutations(self):
        for case,a,b in [
            ('fault_after_call1','001a incoming','001d incoming'),
            ('fault_after_call1','vector=0x0e','vector=0x06'),
            ('seed_a_e2','20426e8a','20416e8c'),
            ('seed_a_e1','8000000000002001','8000000000002003'),
            ('seed_a_e1','scrub_or=0x0','scrub_or=0x1'),
            ('seed_a_e1','msrs_restored=1','msrs_restored=0'),
            ('seed_a_e1','count=1','count=1 extra=1'),
            ('seed_a_e1','owner=0x0000000000000001','owner=0x1'),
            ('neg_allowlist_control','SUPERVISOR_GATE_CONTROL','CPL3_RUST_CLIENT')]:
            with self.subTest(case=case,mutation=b):
                original=self.log(case)
                self.assertIn(a,original)
                with self.assertRaises(OracleError):
                    verify_case(case,original.replace(a,b,1),4096,8192,12288)

    def test_digests_and_optimized_guards(self):
        pins=dict.fromkeys(CASES,CLIENT_SHA256)
        verify_cross_boot_suite(pins)
        for bad in [dict(pins,seed_b_e1='0'*64), {k:v for k,v in pins.items() if k!='seed_a_e2'}]:
            with self.assertRaises(OracleError):
                verify_cross_boot_suite(bad)
        with self.assertRaises(OracleError):
            require(False,'active even under -O')
