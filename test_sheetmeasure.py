import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from pypdf import PdfWriter
from fixtures import GOOD, TURNED, SHORT, MIXED, pdf
from sheetmeasure import check

ROOT = Path(__file__).resolve().parent


class Geometry(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "private-name.pdf"

    def read(self, *pages, bleed=0, tolerance=0.1):
        self.path.write_bytes(pdf(*pages))
        return check(self.path, None, bleed, tolerance)["pages"]

    def cli(self, code, *args):
        proc = subprocess.run([sys.executable, "-B", str(ROOT / "sheetmeasure.py"),
                               str(self.path), "--json", *args], capture_output=True)
        self.assertEqual(code, proc.returncode, proc.stderr)
        self.assertNotIn(b"private-name", proc.stdout + proc.stderr)
        self.assertNotIn(b"secret-content", proc.stdout + proc.stderr)
        return json.loads(proc.stdout)

    def test_fixtures(self):
        for name, pages in [("pass", (GOOD, TURNED)), ("defects", (GOOD, SHORT, MIXED))]:
            self.assertEqual((ROOT / "fixtures" / (name + ".pdf")).read_bytes(), pdf(*pages))

    def test_shift_and_rotation(self):
        rows = self.read(GOOD, TURNED, bleed=3.175)
        for row in rows:
            self.assertEqual(row["size_mm"], [215.9, 279.4])
            self.assertEqual(row["issues"], [])

    def test_edges_and_baseline(self):
        rows = self.read(GOOD, SHORT, MIXED, bleed=3)
        self.assertEqual(rows[1]["issues"], ["short_bleed_right"])
        self.assertEqual(rows[1]["bleed_mm"]["right"], 1.0583)
        self.assertEqual(rows[2]["issues"], ["size_mismatch"])

    def test_scaled_units(self):
        self.assertEqual(self.read(GOOD, "/MediaBox [1 1 307 397] /UserUnit 2")[1]["issues"], [])

    def test_crop_default(self):
        row = self.read("/MediaBox [0 0 500 500] /CropBox [10 10 410 410]", bleed=1)[0]
        self.assertEqual(row["trim_source"], "CropBox")
        self.assertEqual(len(row["issues"]), 4)

    def test_overflow(self):
        row = self.read(GOOD + " /CropBox [2 0 612 792] /BleedBox [-20 -9 610 801]")[0]
        self.assertEqual(row["issues"], ["bleed_outside_media", "trim_outside_crop",
                                         "trim_outside_bleed_right"])
        self.assertEqual(row["bleed_mm"]["left"], 3.175)

    def test_tolerance(self):
        self.assertFalse(self.read(GOOD, bleed=3.2)[0]["issues"])
        self.assertEqual(len(self.read(GOOD, bleed=3.2, tolerance=0.01)[0]["issues"]), 4)

    def test_cli_and_input_preservation(self):
        data = pdf(GOOD)
        self.path.write_bytes(data)
        self.assertEqual(self.cli(0, "--size", "215.9", "279.4")["failed_pages"], 0)
        self.assertEqual(self.cli(1, "--size", "210", "297")["failed_pages"], 1)
        self.assertEqual(self.path.read_bytes(), data)

    def test_missing(self):
        self.assertEqual(self.cli(2)["error"], "cannot_open_or_read")

    def test_broken(self):
        self.path.write_bytes(b"secret-content")
        self.assertEqual(self.cli(2)["error"], "invalid_pdf_or_geometry")

    def test_bad_rotation(self):
        self.path.write_bytes(pdf(GOOD + " /Rotate 45"))
        self.assertIn("error", self.cli(2))

    def test_no_pages(self):
        self.path.write_bytes(pdf())
        self.assertEqual(self.cli(2)["error"], "no_pages")

    def test_locked(self):
        writer = PdfWriter()
        writer.add_blank_page(width=100, height=100)
        writer.encrypt("fixture-only")
        writer.write(str(self.path))
        self.assertEqual(self.cli(2)["error"], "encrypted")
