"""Check xorriso's mkisofs date, identity and hybrid GPT behavior, before bios-install."""
import os
import shutil
import struct
import subprocess
import tempfile
import time
import unittest
import uuid
from pathlib import Path


@unittest.skipUnless(shutil.which("xorriso"), "requires ISO mastering tool")
class IsoMasteringTests(unittest.TestCase):
    def test_fixed_epoch_and_gpt_on_independent_trees(self):
        stamp = "2026120500000000"
        guid = uuid.uuid5(uuid.NAMESPACE_URL, "kozo-iso-gpt:1796428800")
        env = os.environ | {"TZ": "UTC", "LC_ALL": "C", "SOURCE_DATE_EPOCH": "1796428800"}
        with tempfile.TemporaryDirectory() as tmp:
            images = []
            for directory in ("build-a", "renamed build-b"):
                root = Path(tmp) / directory
                root.mkdir()
                # EFI System Partition payload stands in for the static Limine blob.
                (root / "efi.img").write_bytes(bytes(32768))
                path = root.with_suffix(".iso")
                subprocess.run(["xorriso", "-as", "mkisofs", "-R", "-J", "-uid", "0", "-gid", "0",
                                "-V", "KOZO", "-p", "KOZO", "-publisher", "KOZO", "-A", "KOZO",
                                "--modification-date=" + stamp, "--set_all_file_dates", stamp,
                                "--gpt_disk_guid", str(guid), "--efi-boot", "efi.img", "-no-emul-boot",
                                "-efi-boot-part", "--efi-boot-image", "--protective-msdos-label",
                                "-o", str(path), str(root)], env=env, check=True, capture_output=True)
                images.append(path.read_bytes())
                if len(images) == 1:
                    time.sleep(2)
            self.assertTrue(images[0] == images[1], "mastered image differs")
            image = images[0]
            self.assertEqual(image[512:520], b"EFI PART")
            self.assertEqual(image[568:584], guid.bytes_le)
            table, count, size = struct.unpack_from("<QII", image, 512 + 72)
            ids = [image[512*table+i*size+16:512*table+i*size+32] for i in range(count)
                   if any(image[512*table+i*size:512*table+i*size+16])]
            self.assertTrue(ids and all(any(i) for i in ids))
            pvd = image[32768:34816]
            for start, width in ((40,32),(318,128),(446,128),(574,128)):
                self.assertEqual(pvd[start:start+width].rstrip(), b"KOZO")
            self.assertEqual(pvd[813:830], stamp.encode() + b"\0")
            self.assertEqual(pvd[830:847], stamp.encode() + b"\0")
