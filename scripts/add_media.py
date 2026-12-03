#!/usr/bin/env python3
"""Add real print photos and short clips to media/ (one-off per print; the outputs are committed, the sources are not).

  python3 scripts/add_media.py photo SRC media/prints/NAME        -> NAME.webp (1200 px), NAME-800.webp, NAME-600.webp
  python3 scripts/add_media.py clip  SRC media/clips/NAME START DUR [POSTER_AT] -> NAME.mp4 (muted, 540 px wide, H.264) + NAME.webp poster

Photos: EXIF orientation applied, then re-encoded without any metadata (no GPS, no camera data). HEIC goes through
macOS `sips` first. Clips: audio dropped, metadata stripped, faststart so they begin playing before they finish loading.
"""
from pathlib import Path
import json, subprocess, sys, tempfile
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent


def open_any(src):
    src = Path(src)
    if src.suffix.lower() in (".heic", ".heif"):
        tmp = Path(tempfile.mkdtemp()) / (src.stem + ".jpg")
        subprocess.run(["sips", "-s", "format", "jpeg", str(src), "--out", str(tmp)], check=True, capture_output=True)
        src = tmp
    im = ImageOps.exif_transpose(Image.open(src))
    return im.convert("RGB")


def save(im, dst, px, q):
    im = im.copy()
    im.thumbnail((px, px * 4 // 3 if im.height > im.width else px))
    dst.parent.mkdir(parents=True, exist_ok=True)
    im.save(dst, "WEBP", quality=q, method=6)   # no exif= argument: Pillow writes no metadata
    return list(im.size)


def photo(src, stem):
    im = open_any(src)
    out = ROOT / stem
    sizes = {"1200": save(im, out.with_name(out.name + ".webp"), 1200, 80),
             "800": save(im, out.with_name(out.name + "-800.webp"), 800, 76),
             "600": save(im, out.with_name(out.name + "-600.webp"), 600, 76)}
    return {"photo": stem + ".webp", "sizes": sizes}


def clip(src, stem, start, dur, poster_at=None):
    out = ROOT / (stem + ".mp4")
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(start), "-t", str(dur), "-i", str(src), "-an", "-map_metadata", "-1",
                    "-vf", "scale=540:-2,fps=30", "-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p", "-crf", "30",
                    "-preset", "slow", "-movflags", "+faststart", str(out)], check=True)
    poster = ROOT / (stem + ".webp")
    with tempfile.TemporaryDirectory() as t:
        frame = Path(t) / "f.png"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(poster_at if poster_at is not None else start + min(1.0, dur / 2)), "-i", str(src), "-frames:v", "1",
                        "-vf", "scale=540:-2", str(frame)], check=True)
        Image.open(frame).convert("RGB").save(poster, "WEBP", quality=76, method=6)
    return {"clip": stem + ".mp4", "poster": stem + ".webp", "bytes": out.stat().st_size}


if __name__ == "__main__":
    kind, src, stem, *rest = sys.argv[1:]
    print(json.dumps(photo(src, stem) if kind == "photo" else clip(src, stem, float(rest[0]), float(rest[1]), float(rest[2]) if len(rest) > 2 else None)))
