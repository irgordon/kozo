import copy
import unittest

from harness.validators_impl.schema import validate_named_document
from tests.run_context_switch import CONTRACT


class ContextSwitchContractTests(unittest.TestCase):
    def test_exact_geometry_and_profiles(self):
        validate_named_document("bounded_context_switch_contract_v0", CONTRACT)
        self.assertEqual(len(CONTRACT["controls"]), 5)
        self.assertEqual(CONTRACT["frame_bytes"], 20 * 8)
        self.assertEqual(CONTRACT["capture_bytes"], 17 * 8)
        for key in ("profiles", "capture_b", "controls", "production_elf_sha256"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                changed = copy.deepcopy(CONTRACT)
                changed[key] = [] if key != "production_elf_sha256" else "0" * 64
                validate_named_document("bounded_context_switch_contract_v0", changed)
