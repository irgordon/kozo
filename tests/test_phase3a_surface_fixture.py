"""The visual fixture is an external bounded-profile input, never kernel text."""
from pathlib import Path
import tempfile
import unittest

from tests.build_phase3a_surface import SITES, inspect
from tests.run_phase2_admission import payload as gate2_payload
from harness.phase3a_gate1_oracle import OracleError, predicted_frame, verify_frames, verify_serial


class SurfaceFixtureTest(unittest.TestCase):
    def test_source_contract(self):
        source = (Path(__file__).parent/"fixtures/phase3a/surface.asm").read_text()
        self.assertIn("surface_page: resb 4096",source)
        self.assertIn("align 4096",source)
        self.assertEqual(source.count("    syscall"),5)
        for site in SITES:
            self.assertIn(site+":\n    syscall",source)

    def test_rejects_corrupt_image(self):
        with tempfile.TemporaryDirectory() as directory:
            image = Path(directory)/"surface.elf"
            raw = bytearray(gate2_payload("rb_bad_entry_rw"))
            raw[4] = 1
            image.write_bytes(raw)
            with self.assertRaises(ValueError):
                inspect(image)


class SurfaceOracleTest(unittest.TestCase):
    def test_pixels_counters_and_scrub(self):
        w,h=96,80
        ppms=[f"P6\n{w} {h}\n255\n".encode()+predicted_frame(w,h,i) for i in range(5)]
        counters=[dict(client=a,clear=b,reject=c) for a,b,c in
                  ((0,0,0),(193,0,0),(193,0,2),(193,0,3),(193,1024,3))]
        zero=bytes(7*4096)
        self.assertEqual(verify_frames(ppms,counters,zero[:4096],zero)["arena_qwords"],3584)
        for position in (1,2,3,4):
            changed=list(ppms)
            raster=bytearray(changed[position])
            raster[-3] ^= 1
            changed[position]=bytes(raster)
            with self.subTest(position=position),self.assertRaises(OracleError):
                verify_frames(changed,counters,zero[:4096],zero)
        for index,key,value in ((1,"client",192),(2,"client",194),(3,"reject",2),(4,"clear",0)):
            changed=[dict(c) for c in counters]
            changed[index][key]=value
            with self.subTest(index=index),self.assertRaises(OracleError):
                verify_frames(ppms,changed,zero[:4096],zero)
        for surface,arena in ((b"\x01"+zero[:4095],zero),(zero[:4096],zero[:-1]+b"\x01")):
            with self.assertRaises(OracleError):
                verify_frames(ppms,counters,surface,arena)

    def test_wire_tamper(self):
        rows=(
            "KOZO_POST_SESSION_TIMER_SCRUBBED",
            "KOZO_P3A_G2_READY step=0 phase=BASELINE client_fb_writes=0",
            "KOZO_P3A_G2_READY step=1 phase=VALID client_fb_writes=193",
            "KOZO_P3A_G2_READY step=2 phase=OOB client_fb_writes=193 aperture_pte=0x0",
            "KOZO_P3A_G2_READY step=3 phase=RETIRED client_fb_writes=193 aperture_pte=0x0",
            "KOZO_P3A_G2_READY step=4 phase=CLEARED client_fb_writes=193 supervisor_clear_writes=1024 ram_surface_scrub_or=0x0",
            "KOZO_P3A_G2_SUMMARY client_fb_writes=193 supervisor_clear_writes=1024 fb_rejects=3 fb_unmapped=1 aperture_pte=0x0 grant_state=REVOKED",
            "KOZO_CAPABILITY_DISPATCH_ENTER","KOZO_RUNTIME_RETURN_OK","")
        serial="\n".join(rows)
        verify_serial(serial)
        for old,new in (("aperture_pte=0x0","aperture_pte=0x1"),
                        ("fb_rejects=3","fb_rejects=2"),
                        ("READY step=2","READY step=4"),
                        ("phase=VALID client_fb_writes=193\n",
                         "phase=VALID client_fb_writes=193\nUNRELATED\n")):
            with self.subTest(new=new),self.assertRaises(OracleError):
                verify_serial(serial.replace(old,new))
