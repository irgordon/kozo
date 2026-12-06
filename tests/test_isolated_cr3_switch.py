import unittest

from tests.run_isolated_cr3_switch import CONTRACT, validate_named_document


class IsolatedRootContractTests(unittest.TestCase):
    def test_root_and_frame_bounds_are_closed(self):
        self.assertEqual(CONTRACT["tcb_bytes"], CONTRACT["frame_bytes"] + 8)
        for key, value in (("user_global", True), ("shared_supervisor_pml4", 128),
                           ("root_sequence", ["A"]), ("profiles", {})):
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_named_document("bounded_isolated_cr3_switch_contract", CONTRACT | {key:value})
