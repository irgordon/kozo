import unittest
from tests.run_bounded_syscall import MARKERS,check_path


class SyscallDispositionTests(unittest.TestCase):
    def test_dispositions_cannot_substitute_for_one_another(self):
        for i, marker in enumerate(MARKERS):
            trace = {0:"v=81 e=0000 i=1 cpl=3",5:"v=06 e=0000 i=0 cpl=3"}.get(i,"")
            check_path(i, marker, trace)
            for wrong in ("", MARKERS[(i+1)%len(MARKERS)], marker+"\n"+marker):
                with self.subTest(i=i,wrong=wrong), self.assertRaises(ValueError):
                    check_path(i, wrong, trace)
            with self.assertRaises(ValueError):
                check_path(i, marker, trace+"\nv=0d e=0000 i=0 cpl=0")
