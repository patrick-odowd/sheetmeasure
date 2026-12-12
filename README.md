# Sheetmeasure 0.1.0rc1

Check a PDF export for unexpected finished dimensions and insufficient declared bleed before sending it to print. Runs locally and opens the input read-only. Use trusted PDFs. This tool does not sandbox the parser.

## Try it

Use Python 3.10 with the dependency in requirements.txt. If needed, install it inside a virtual environment with `python3 -m pip install -r requirements.txt`. The checks run offline once installed.

```sh
python3 sheetmeasure.py fixtures/pass.pdf --size 215.9 279.4 --bleed 3
python3 sheetmeasure.py fixtures/defects.pdf --bleed 3 --json
python3 -m unittest -v
```

The first example passes. The second exits 1. Page 2 has only 1.0583 mm on the right. Page 3 measures 211.6667 mm wide instead of 215.9. In the source layout, check the page 2 bleed settings and page 3 paper dimensions, then export again. Inspect the actual artwork separately.

## Reading the report

- All inputs are in mm. Use `--size WIDTH HEIGHT` to catch consistently wrong exports. Otherwise page 1 sets the target. A mixed-format document may intentionally trigger warnings.
- Finished size uses TrimBox, falling back to CropBox then MediaBox. Rotation affects reported dimensions. Edges refer to the unrotated PDF. UserUnit scales coordinates.
- BleedBox defaults to CropBox. Each measured margin stops at the media boundary. Negative values mean trim extends beyond that boundary or the bleed box. A narrower display crop can hide bleed. Check the printer's workflow.
- Minimum bleed defaults to zero. Absolute tolerance defaults to 0.1 mm for dimensions, containment and bleed. Set `--tolerance 0` for strict floating-point comparisons. Values round only for display.
- Exit 0 means no findings, 1 means review flagged pages, 2 means invalid arguments or an incomplete check. Strict parsing may reject files a viewer repairs. JSON includes all pages or an error field for document failures. Argument errors use standard CLI diagnostics.
- This checks declared page boxes only. It cannot verify ink coverage, resolution, fonts, colour, content clipping or compliance with a printer's full specification.

## Development

Run `python3 fixtures.py` to rebuild both synthetic files. For a bug report, provide the command options, version and a synthetic reproduction. Keep private documents and paths out of reports. See PROVENANCE.md for project origins. Sheetmeasure is MIT licensed.
