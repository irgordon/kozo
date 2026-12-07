import unittest

from tests.run_owned_syscall_service import SPEC, check_disposition, check_page


class OwnedServiceTests(unittest.TestCase):
    def test_rejections_are_not_interchangeable(self):
        trace="v=81 i=1 cpl=3\nv=20 i=0 cpl=3"
        for i,(n,s,y) in enumerate(((0,0,0),(1,0,1730),(1,1,0)),1):
            args=[i,SPEC["markers"][i],trace,(1,n),(0,s),(42,y)]
            check_disposition(*args)
            for k,v in ((1,SPEC["markers"][0]),(2,trace+"\nv=81 i=1 cpl=3"),
                        (3,(1,1-n)),(4,(0,1-s)),(5,(42,y+1))):
                with self.subTest(mode=i,field=k),self.assertRaises(ValueError):
                    check_disposition(*(args[:k]+[v]+args[k+1:]))

    def test_every_byte_after_rejected_request_stays_zero(self):
        request=(0x000200014b5a3332,1729,0,0)
        page=bytearray(b"".join(x.to_bytes(8,"little") for x in request)+bytes(4064))
        slots=((0,request),)
        check_page(page,slots)
        for off in (32,128,152,255,256,287,4095):
            page[off]=1
            with self.subTest(offset=off),self.assertRaises(ValueError):
                check_page(page,slots)
            page[off]=0
