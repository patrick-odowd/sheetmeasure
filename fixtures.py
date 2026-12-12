"""Generate deterministic blank PDFs with independently specified page dictionaries."""
from pathlib import Path


def pdf(*pages):
    kids = " ".join(f"{i} 0 R" for i in range(3, len(pages) + 3))
    objects = ["<< /Type /Catalog /Pages 2 0 R >>",
               f"<< /Type /Pages /Count {len(pages)} /Kids [{kids}] >>"]
    objects.extend(f"<< /Type /Page /Parent 2 0 R /Resources << >> {p} >>"
                   for p in pages)
    output = bytearray(b"%PDF-1.7\n")
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(output))
        output.extend(f"{i} 0 obj\n{obj}\nendobj\n".encode())
    start = len(output)
    count = len(objects) + 1
    output.extend(f"xref\n0 {count}\n0000000000 65535 f \n".encode())
    for pos in offsets:
        output.extend(f"{pos:010d} 00000 n \n".encode())
    output.extend(f"trailer\n<< /Size {count} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode())
    return bytes(output)


GOOD = "/MediaBox [-9 -9 621 801] /TrimBox [0 0 612 792]"
TURNED = "/MediaBox [-9 -9 801 621] /TrimBox [0 0 792 612] /Rotate 90"
SHORT = GOOD + " /BleedBox [-9 -9 615 801]"
MIXED = "/MediaBox [-9 -9 609 801] /TrimBox [0 0 600 792]"

if __name__ == "__main__":
    directory = Path(__file__).parent / "fixtures"
    directory.mkdir(exist_ok=True)
    (directory / "pass.pdf").write_bytes(pdf(GOOD, TURNED))
    (directory / "defects.pdf").write_bytes(pdf(GOOD, SHORT, MIXED))
