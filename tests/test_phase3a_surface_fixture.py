"""The visual fixture is an external bounded-profile input, never kernel text."""
import hashlib
from pathlib import Path
import tempfile
import unittest

from harness.fixed_rust_user import read_sections, read_symbols
from harness.phase2_gate3_oracle import BASE, image_spec, instruction
from tests.build_phase3a_surface import SITES, build, inspect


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
