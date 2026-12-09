"""The visual fixture is an external bounded-profile input, never kernel text."""
import hashlib
from pathlib import Path
import tempfile
import unittest

from harness.fixed_rust_user import read_sections, read_symbols
from harness.phase2_gate3_oracle import BASE, image_spec, instruction
from tests.build_phase3a_surface import SITES, build, inspect
from harness.phase3a_gate1_oracle import OracleError, predicted_frame, verify_frames, verify_serial


class SurfaceFixtureTest(unittest.TestCase):
    def test_visual_image_geometry_and_sites(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            spec = build(path)
            image = (path/"surface.elf").read_bytes()
            entry,segments,pages = image_spec(image)
            self.assertEqual(spec["entry"],entry)
            self.assertEqual(spec["sha256"],hashlib.sha256(image).hexdigest())
            self.assertEqual(sorted(s.flags for s in segments),[5,6])
            self.assertEqual(len(pages),2)
            self.assertEqual(spec["surface_va"],BASE+4096)
            self.assertEqual(spec["surface_va"]%4096,0)
            for site in SITES:
                instruction(segments,spec["sites"][site],b"\x0f\x05")
            symbols = {s["name"]:s["value"] for s in read_symbols(read_sections(image))}
            self.assertEqual(spec["sites"],{k:symbols[k] for k in SITES})
            self.assertEqual(inspect(path/"surface.elf"),spec)

    def test_rejects_corrupt_image(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            build(path)
            image = path/"surface.elf"
            raw = bytearray(image.read_bytes())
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
