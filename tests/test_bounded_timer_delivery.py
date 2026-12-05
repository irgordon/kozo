import copy
import unittest

from harness.validators_impl.schema import validate_named_document
from tests.run_timer_delivery import CANARIES, CONTRACT, REGS, SEED


class TimerContractTests(unittest.TestCase):
    def test_geometry_and_canaries(self):
        self.assertEqual(set(REGS), set("rax rbx rcx rdx rbp rsi rdi r8 r9 r10 r11 r12 r13 r14 r15".split()))
        self.assertEqual(len(set(CANARIES)), 15)
        self.assertNotIn(0, CANARIES)
        self.assertEqual(CONTRACT["frame_bytes"], (5 + len(REGS)) * 8)
        self.assertEqual(CONTRACT["frame_bytes"] % 16, 0)
        self.assertEqual(SEED & 0x10202, 0x202)

    def test_timer_policy_cannot_expand_silently(self):
        for key, value in (("required_entries", 2), ("scope", "production"), ("vector", 0x81),
                           ("gate", {"type": 15, "dpl": 3, "ist": 0}),
                           ("register_push_order", list(reversed(REGS)))):
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_named_document("bounded_timer_delivery_contract", CONTRACT | {key: value})
        swapped = copy.deepcopy(CONTRACT)
        swapped["profiles"]["8.2.2"] = swapped["profiles"]["11.1.2"]
        with self.assertRaises(ValueError):
            validate_named_document("bounded_timer_delivery_contract", swapped)
