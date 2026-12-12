"""Offline PDF page geometry checks. All reported distances are millimetres."""
import argparse
import json
import logging
import math
import sys

from pypdf import PdfReader

VERSION = "0.1.0rc1"


def number(value):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("non-finite number")
    return result


def rectangle(values, scale):
    x, y, right, top = (number(number(v) * scale) for v in values)
    if right <= x or top <= y:
        raise ValueError("invalid rectangle")
    return x, y, right, top


def margins(inner, outer):
    return (inner[0] - outer[0], inner[1] - outer[1],
            outer[2] - inner[2], outer[3] - inner[3])


def inspect_page(page, index, target, bleed, tolerance):
    unit = number(page.get("/UserUnit", 1))
    rotation = number(page.get("/Rotate", 0))
    if not 0 < unit <= 75000 or rotation % 90:
        raise ValueError("invalid scale or rotation")
    rotation = int(rotation % 360)
    scale = unit * 25.4 / 72
    media = rectangle(page["/MediaBox"], scale)
    crop = rectangle(page["/CropBox"], scale) if "/CropBox" in page else media
    trim = rectangle(page["/TrimBox"], scale) if "/TrimBox" in page else crop
    area = rectangle(page["/BleedBox"], scale) if "/BleedBox" in page else crop
    size = (number(trim[2] - trim[0]), number(trim[3] - trim[1]))
    if rotation in (90, 270):
        size = size[::-1]
    issues = []
    for label, box in (("crop", crop), ("trim", trim), ("bleed", area)):
        if min(margins(box, media)) < -tolerance:
            issues.append(label + "_outside_media")
    if min(margins(trim, crop)) < -tolerance:
        issues.append("trim_outside_crop")
    if target and any(abs(a - b) > tolerance for a, b in zip(size, target)):
        issues.append("size_mismatch")
    # Limit declared bleed to the physical sheet. Crop controls display separately.
    edges = {}
    for side, declared, available in zip(("left", "bottom", "right", "top"),
                                         margins(trim, area), margins(trim, media)):
        gap = number(min(declared, available))
        edges[side] = round(gap, 4)
        if gap < -tolerance:
            issues.append("trim_outside_bleed_" + side)
        elif gap + tolerance < bleed:
            issues.append("short_bleed_" + side)
    return dict(page=index, size_mm=[round(x, 4) for x in size], rotation=rotation,
                trim_source="TrimBox" if "/TrimBox" in page else
                "CropBox" if "/CropBox" in page else "MediaBox",
                bleed_mm=edges, issues=issues), size


def check(path, target, bleed, tolerance):
    with open(path, "rb") as source:
        reader = PdfReader(source, strict=True)
        if reader.is_encrypted:
            return {"error": "encrypted"}
        rows = []
        for i, page in enumerate(reader.pages, 1):
            row, size = inspect_page(page, i, target, bleed, tolerance)
            rows.append(row)
            if target is None:
                target = size
        if not rows:
            return {"error": "no_pages"}
        return dict(target_mm=[round(v, 4) for v in target], pages=rows,
                    failed_pages=sum(bool(row["issues"]) for row in rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf")
    parser.add_argument("--size", nargs=2, type=number, metavar=("WIDTH", "HEIGHT"))
    parser.add_argument("--bleed", type=number, default=0)
    parser.add_argument("--tolerance", type=number, default=0.1)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--version", action="version", version=VERSION)
    args = parser.parse_args()
    if args.bleed < 0 or args.tolerance < 0 or (args.size and min(args.size) <= 0):
        parser.error("require positive dimensions and nonnegative bleed and tolerance")
    logging.getLogger("pypdf").disabled = True
    logging.getLogger("pypdf").addHandler(logging.NullHandler())
    logging.getLogger("pypdf").propagate = False
    try:
        report = check(args.pdf, args.size, args.bleed, args.tolerance)
    except OSError:
        report = {"error": "cannot_open_or_read"}
    except Exception:
        # Parser exceptions may contain document bytes or local paths.
        report = {"error": "invalid_pdf_or_geometry"}
    if args.json:
        print(json.dumps(report, allow_nan=False))
    elif "error" in report:
        print(report["error"], file=sys.stderr)
    else:
        print("Target", *report["target_mm"], "mm")
        for row in report["pages"]:
            if row["issues"]:
                print("Page", row["page"], row["size_mm"], row["trim_source"],
                      ", ".join(row["issues"]), row["bleed_mm"])
        print(report["failed_pages"], "of", len(report["pages"]), "pages flagged")
    return 2 if "error" in report else int(bool(report["failed_pages"]))


if __name__ == "__main__":
    sys.exit(main())
