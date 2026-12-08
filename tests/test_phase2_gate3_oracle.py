"""Synthetic protocol checks; these fixtures are not guest execution evidence."""
import struct
import unittest

from harness.phase2_gate1_oracle import OracleError, BOUNDS
from harness import phase2_gate3_oracle as g


def fixture(b=False, fault=False, invalid=False):
    flags=(4,5,6) if b else (5,6) if invalid else (5,)
    entry=g.BASE+(0x1040 if b else 0)
    result=bytearray((len(flags)+1)*g.PAGE)
    struct.pack_into('<16sHHIQQQIHHHHHH',result,0,b'\x7fELF\x02\x01\x01',2,62,1,
                     g.BASE+g.PAGE if invalid else entry,64,0,0,64,56,len(flags),0,0,0)
    for i,f in enumerate(flags):
        struct.pack_into('<IIQQQQQQ',result,64+i*56,1,f,(1+i)*g.PAGE,
                         g.BASE+i*g.PAGE,0,256,512,g.PAGE)
    site=g.PAGE+entry-g.BASE+1
    result[site:site+2]=b'\x0f\x05'
    terminal=b'\x48\x8b\x07' if fault else b'\x0f\x05'
    result[site+8:site+8+len(terminal)]=terminal
    call=g.Call(1,10+int(b),11+int(b),entry+1,g.STACK+0xfe8)
    return g.Payload(bytes(result),(call,),entry+9,g.STACK+0xff0,0 if fault else call.response,
                     terminal if fault else b'',g.BASE+21*g.PAGE if fault else 0)


class Gate3OracleTests(unittest.TestCase):
    def setUp(self):
        self.images=dict(A=fixture(),B=fixture(b=True),A_fault=fixture(fault=True),bad_elf=fixture(invalid=True))

    def inputs(self,case):
        arena=0x100000
        snapshots={slot:g.live_leaves(g.image_spec(self.images[name].image)[2],arena)
                   for slot,name in enumerate(g.PAIRS[case]) if name!='bad_elf'}
        return case,self.images,0x200000,arena,(11,12),32,snapshots

    def test_sequences_and_mutations(self):
        for case in g.PAIRS:
            inputs=self.inputs(case)
            lines=list(g.expected(*inputs))
            log='\n'.join([BOUNDS[0],*lines,*BOUNDS[1:]])+'\n'
            pool=bytes(3584*8)
            g.verify_boot(log,pool,*inputs)
            tags=[line.split()[0].removeprefix('KOZO_P2G3_') for line in lines]
            self.assertEqual(tags.count('STALE_DENY'),int(case!='rollback_then_launch'))
            self.assertEqual(tags.count('RECLAIM'),tags.count('LAUNCH'))
            self.assertEqual(tags[-1],'SUMMARY')
            for old,new in [('scrub_or=0x0','scrub_or=0x00'),('pre_walk_ok=1','pre_walk_ok=0'),
                            (' active_gen=2',' active_gen=1'),('pf_ec=0x04','pf_ec=0x00'),
                            ('gen_minted=0','gen_minted=1'),('KOZO_P2G3_SVC','extra\nKOZO_P2G3_SVC')]:
                if old in log:
                    with self.subTest(case=case,old=old),self.assertRaises(OracleError):
                        g.verify_boot(log.replace(old,new,1),pool,*inputs)
            with self.assertRaises(OracleError):
                g.verify_boot(log,pool[:-8],*inputs)

    def test_reuse_is_pfn_not_role(self):
        a,b=(self.inputs('ab_reuse')[-1][i] for i in (0,1))
        self.assertEqual(a[0],0x100005)
        self.assertEqual(b[0],g.NX|0x100005)
        self.assertEqual(b[1],0x101005)
        self.assertEqual(a[18],b[18])
        inputs=self.inputs('ba_reuse')
        inputs[-1][1]=inputs[-1][0]
        with self.assertRaises(OracleError):
            list(g.expected(*inputs))

    def test_media(self):
        kernels=dict.fromkeys(g.PAIRS,b'kernel')
        isos={k:k.encode() for k in g.PAIRS}
        g.verify_media(kernels,isos)
        with self.assertRaises(OracleError):
            g.verify_media(dict(kernels,ba_reuse=b'other'),isos)
