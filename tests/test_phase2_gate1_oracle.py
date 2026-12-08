import unittest
from harness import phase2_gate1_oracle as o


def log(rows):
    return '\n'.join([o.BOUNDS[0], *rows, *o.BOUNDS[1:]]) + '\n'


class ModuleOracleTests(unittest.TestCase):
    def test_fnv(self):
        self.assertEqual(o.fnv1a64(b''), 0xcbf29ce484222325)
        self.assertEqual(o.fnv1a64(b'a'), 0xaf63dc4c8601ec8c)

    def test_pair(self):
        ab, ba = (log(o.expected_handoff_lines(*s)) for s in [(b'a',b'b'),(b'b',b'a')])
        args = [b'a',b'b',ab,ba,'a'*64,'a'*64,'b'*64,'c'*64]
        o.verify_gate1_pair(*args)
        for i,v in [(3,ab),(5,'d'*64),(7,'b'*64),(4,'a'*64+'\n')]:
            with self.subTest(i=i), self.assertRaises(o.OracleError):
                o.verify_gate1_pair(*args[:i],v,*args[i+1:])

    def test_isolation_and_encoding(self):
        serial = log(o.expected_handoff_lines(b'a',b'b'))
        for a,b in [('leaf_count=0','leaf_count=1'),('legacy_user_ok=1','legacy_user_ok=0'),
                    ('created=0','created=1'),('NONE','ACTIVE'),('or=0x0','or=0x1'),
                    ('ptrs_zero=1','ptrs_zero=0'),('digest=0xaf','digest=0xAF'),
                    ('slot=1','slot=1 '),('OK module','OK\nextra module'),('NONE\n','NONE\r\n')]:
            self.assertIn(a,serial)
            with self.assertRaises(o.OracleError):
                o.verify_gate1_boot('ab',serial.replace(a,b),b'a',b'b')
        rows = o.expected_handoff_lines(b'a',b'b')
        with self.assertRaises(o.OracleError):
            o.verify_gate1_boot('ab',log(rows[:-1])+rows[-1]+'\n',b'a',b'b')

    def test_reject(self):
        rows = o.expected_reject_lines('REJECT_OVERSIZED_MODULE',2)
        o.verify_gate1_reject('large',log(rows),'REJECT_OVERSIZED_MODULE',2)
        for serial in (log(rows).replace('staged_bytes=0','staged_bytes=1'),
                       log([rows[0],o.expected_handoff_lines(b'a',b'b')[1],*rows[1:]])):
            with self.assertRaises(o.OracleError):
                o.verify_gate1_reject('large',serial,'REJECT_OVERSIZED_MODULE',2)
