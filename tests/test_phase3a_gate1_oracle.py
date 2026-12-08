import unittest

from harness.phase3a_gate1_oracle import (
    OracleError, expected_ppm_rgb, parse_ppm_p6, verify_gate1_boot, verify_scanout_ppm,
)


class DeviceEvidence(unittest.TestCase):
    width, height = 64, 48
    header = b"P6\n# QEMU screendump\n64 48\n255\n"
    serial = """KOZO_POST_SESSION_TIMER_SCRUBBED\r
KOZO_P3A_G1_FB status=OK fb_pa=0x00000000fd000000 width=64 height=48 pitch=256 bpp=32 r_shift=16 g_shift=8 b_shift=0 fb_pages=3 uc_sup_ok=1 hhdm_ptrs_zero=1 aperture_pte=0x0
KOZO_P3A_G1_SCANOUT pattern_writes=3627 readback_ok=1 legacy_user_ok=1 app_root_created=0 grant_state=NONE
KOZO_P3A_G1_INPUT_PRE startup_drained=0 empty_poll=EMPTY
KOZO_P3A_G1_READY step=1 phase=SCANOUT_AND_KEY1
KOZO_P3A_G1_EVENT step=1 make=0x1e break=0x9e key=A timed_out=0 post_empty=1
KOZO_P3A_G1_READY step=2 phase=KEY2
KOZO_P3A_G1_EVENT step=2 make=0x30 break=0xb0 key=B timed_out=0 post_empty=1
KOZO_P3A_G1_SUMMARY fb_status=OK scanout_ok=1 events=2 key1=A key2=B final_empty=1 fb_unmapped=1 hhdm_ptrs_zero=1 legacy_user_ok=1 app_root_created=0 grant_state=NONE
KOZO_CAPABILITY_DISPATCH_ENTER\r
KOZO_RUNTIME_RETURN_OK\r
"""

    def setUp(self):
        self.rgb = expected_ppm_rgb(self.width, self.height)
        self.ppm = self.header + self.rgb

    def test_comments_and_geometry(self):
        self.assertEqual(parse_ppm_p6(self.ppm), (64, 48, self.rgb))
        self.assertEqual(verify_gate1_boot(self.serial,self.ppm)["keys"], ["A","B"])
        ppm = b"P6\n640 480\n255\n" + expected_ppm_rgb(640,480)
        with self.assertRaisesRegex(OracleError,"dimensions differ"):
            verify_scanout_ppm(ppm,800,600)

    def test_pixel_diagnostics(self):
        swapped = bytearray(self.rgb)
        swapped[0::3],swapped[2::3] = self.rgb[2::3],self.rgb[0::3]
        with self.assertRaisesRegex(OracleError,r"\(0, 0\)"):
            verify_scanout_ppm(self.header+swapped,64,48)
        for x,y in ((13,23),(59,45)):
            pixels = bytearray(self.rgb)
            pixels[3*(64*y+x)] ^= 1
            with self.assertRaisesRegex(OracleError,rf"\({x}, {y}\)"):
                verify_scanout_ppm(self.header+pixels,64,48)

    def test_invalid_evidence(self):
        for old,new in (
            ("hhdm_ptrs_zero=1","hhdm_ptrs_zero=0"), ("uc_sup_ok=1","uc_sup_ok=0"),
            ("aperture_pte=0x0","aperture_pte=0x1"), ("app_root_created=0","app_root_created=1"),
            ("grant_state=NONE","grant_state=ACTIVE"), ("fb_unmapped=1","fb_unmapped=0"),
            ("break=0x9e","break=0x00"), ("post_empty=1","post_empty=0"),
            ("pattern_writes=3627","pattern_writes=3072"), ("key=A","key=B"),
            ("phase=KEY2\n","phase=KEY2\r\n"), ("startup_drained=0","startup_drained=65"),
            ("SCANOUT_AND_KEY1\n","SCANOUT_AND_KEY1\nstray\n"),
        ):
            with self.subTest(new=new), self.assertRaises(OracleError):
                verify_gate1_boot(self.serial.replace(old,new),self.ppm)
        with self.assertRaises(OracleError):
            verify_gate1_boot(self.serial,self.ppm,("B","A"))
        lines = self.serial.split("\n")
        lines[8],lines[9] = lines[9],lines[8]
        with self.assertRaises(OracleError):
            verify_gate1_boot("\n".join(lines),self.ppm)

    def test_missing_or_oversized_raster(self):
        for ppm in (self.header+self.rgb[:-1], self.ppm+b"\x00", b"P6\n999999 999999\n255\n"):
            with self.subTest(header=ppm[:20]), self.assertRaises(OracleError):
                parse_ppm_p6(ppm)
