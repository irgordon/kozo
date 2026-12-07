import unittest

from tests.run_isolated_syscall import CONTRACT, check_path, validate_named_document


class IsolatedSyscallTests(unittest.TestCase):
    def test_dispositions_and_forbidden_continuations(self):
        for i,marker in enumerate(CONTRACT["markers"]):
            trace="v=81 i=1 cpl=3\nv=20 i=0 cpl=3\n"
            trace+={0:"v=81 i=1 cpl=3",4:"v=06 i=0 cpl=3"}.get(i,"")
            check_path(marker,trace,i)
            for other in CONTRACT["markers"]:
                if other!=marker:
                    with self.subTest(i=i,other=other), self.assertRaises(ValueError):
                        check_path(other,trace,i)
            with self.assertRaises(ValueError):
                check_path(marker,trace+"\nv=81 i=1 cpl=3",i)

    def test_profile_spin_difference_cannot_be_normalized(self):
        pins=CONTRACT["profile_flags"]
        with self.assertRaises(ValueError):
            validate_named_document("bounded_isolated_syscall",CONTRACT | {
                "profile_flags":dict.fromkeys(pins,pins["8.2.2"])})
