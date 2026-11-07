#!/usr/bin/env python3
"""Derive web media from the prototype assets (never edits the originals).

Outputs (all inside this project):
  media/thumbs/cc{n}.webp       640 px engraving-source thumbnails (from assets/cc{n}-artwork.png)
  media/concepts/cc{n}.webp     per-concept crops detected on the concept sheets
  media/sheets/*.jpg            1200 px copies of the concept sheets and stencil reviews
  media/plates/*.png            slicer plate thumbnails extracted from Bambu-saved 3MFs
  media/concept-crops.json      bounding boxes found on each sheet (for the audit)

Run with a Python that has Pillow + numpy:
  /Library/Frameworks/Python.framework/Versions/3.13/bin/python3.13 scripts/make_media.py
"""
from pathlib import Path
import json, zipfile, sys
import numpy as np
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets"
OUT = ROOT / "media"
for d in ("thumbs", "concepts", "sheets", "plates"):
    (OUT / d).mkdir(parents=True, exist_ok=True)

SHEETS = {  # sheet file -> concept numbers in reading order (top row left→right, then next row)
    "CC_concepts_1-5.png": [1, 2, 3, 4, 5],
    "CC_concepts_6-10.png": [6, 7, 8, 9, 10],
    "CC_concepts_11-15.png": [11, 12, 13, 14, 15],
    "CC_concepts_16-20.png": [16, 17, 18, 19, 20],
    "CC_concepts_21-25.png": [21, 22, 23, 24, 25],
}


def save_jpg(im, path, size, q=84):
    im = ImageOps.exif_transpose(im).convert("RGB")
    im.thumbnail((size, size), Image.Resampling.LANCZOS)
    im.save(path, "JPEG", quality=q, optimize=True, progressive=True)
    return im.size


def save_webp(im, path, size, q=80):
    """WebP at ~a quarter of the JPEG bytes for the same look (2026-10-31: 640 px thumb 130 KB -> ~35 KB)."""
    im = ImageOps.exif_transpose(im).convert("RGB")
    im.thumbnail((size, size), Image.Resampling.LANCZOS)
    im.save(path, "WEBP", quality=q, method=6)
    return im.size


def find_plaques(im, expected):
    """Find the plaque rectangles on a concept sheet.

    The sheets are rendered plaques on a neutral grey studio background. A plaque is where the
    pixel differs strongly from the background colour (sampled at the sheet corners). Connected
    components of that mask, filtered by size, are the plaques. Returns boxes in reading order.
    """
    rgb = np.asarray(im.convert("RGB")).astype(np.float32)
    h, w, _ = rgb.shape
    # The backdrop is a neutral grey gradient (with grey shadows and black numerals); the plaques are
    # coloured (green or cream) so colour saturation separates them regardless of brightness.
    mx, mn = rgb.max(axis=2), rgb.min(axis=2)
    sat = (mx - mn) / np.maximum(mx, 1)
    p10, p50 = np.percentile(sat, [10, 50])
    mask = sat > (p10 + p50) / 2  # sheets differ: grey/green/cream (~0.10 vs ~0.23) and grey/yellow (~0.02 vs ~0.8)

    def runs(profile, thresh, min_len):
        on = profile > thresh
        out, start = [], None
        for i, v in enumerate(list(on) + [False]):
            if v and start is None:
                start = i
            elif not v and start is not None:
                if i - start >= min_len:
                    out.append((start, i - 1))
                start = None
        return out

    # 1. row bands: rows where a good share of pixels are plaque (number labels are too thin)
    bands = runs(mask.mean(axis=1), 0.25, int(h * 0.2))
    ordered = []
    for y0, y1 in bands:
        band = mask[y0:y1 + 1]
        # 2. within a band, plaques are column runs separated by background gaps
        for x0, x1 in runs(band.mean(axis=0), 0.3, int(w * 0.12)):
            sub = band[:, x0:x1 + 1]
            ys = np.where(sub.any(axis=1))[0]
            ordered.append((x0, y0 + int(ys.min()), x1, y0 + int(ys.max())))
    if len(ordered) != expected:
        raise SystemExit(f"expected {expected} plaques, found {len(ordered)}: {ordered}")
    return ordered


def main():
    report = {"thumbs": {}, "concepts": {}, "sheets": {}, "plates": {}}
    for n in range(1, 26):
        src = SRC / f"cc{n}-artwork.png"
        if not src.exists():
            print("missing", src); continue
        report["thumbs"][n] = save_webp(Image.open(src), OUT / "thumbs" / f"cc{n}.webp", 640)
    for sheet, nums in SHEETS.items():
        src = SRC / "concepts" / sheet
        im = Image.open(src)
        boxes = find_plaques(im, len(nums))
        for n, (x0, y0, x1, y1) in zip(nums, boxes):
            # include the plaque's bottom stand lip, trim a few px of shadow
            crop = im.crop((x0, y0, x1 + 1, y1 + 1))
            report["concepts"][n] = {"sheet": sheet, "box": [x0, y0, x1, y1],
                                     "size": save_webp(crop, OUT / "concepts" / f"cc{n}.webp", 640)}
        report["sheets"][sheet] = save_jpg(im, OUT / "sheets" / (Path(sheet).stem + ".jpg"), 1400)
    for review in ("stencil-review-1-10.jpg", "stencil-review-11-25.jpg"):
        report["sheets"][review] = save_jpg(Image.open(SRC / "concepts" / review), OUT / "sheets" / review, 1400)
    for label, path in {"cc11-signed-195": SRC / "signature-prototype" / "CC11_artist_195_FINAL.3mf",
                        "cc11-resaved-225": SRC / "print-prototypes" / "CC_11_yellow_red_PROTOTYPE.3mf"}.items():
        try:
            with zipfile.ZipFile(path) as z:
                (OUT / "plates" / f"{label}.png").write_bytes(z.read("Metadata/plate_1.png"))
                report["plates"][label] = str(path.relative_to(ROOT))
        except (KeyError, FileNotFoundError) as e:
            print("no plate thumbnail for", label, e)
    (OUT / "concept-crops.json").write_text(json.dumps(report, indent=1))
    print(json.dumps({k: len(v) for k, v in report.items()}))


if __name__ == "__main__":
    main()
