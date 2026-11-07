#!/usr/bin/env python3
"""Viewer meshes: decimated, compact, gzipped copies of every mesh the 3D viewers load (plan 2026-10-30, Step 3).

The print files stay at full resolution (downloads, Releases). The viewer only needs enough triangles to look right
on screen, so each part is simplified to at most MAX_TRIANGLES with quadric decimation and written as LSM1, an
indexed binary format with 16-bit quantized positions (0.003 mm over a 195 mm plaque): about a third of a gzipped
STL for the same triangles (measured 2026-10-31). js/viewer.js reads it. Output:

  media/viewer/<id>-<part>.lsm.gz     one per viewer part
  data/viewer-meshes.json             {source path: {gz, bytes, triangles_before, triangles_after}}
  data/anime-plaques.json             the Zoro & Shenron page data (designs, parts, colours, downloads)
  media/anime/cc{n}.webp              640 px stencils for that page

Needs the project venv: trimesh, fast-simplification, numpy, Pillow.  Run after build_catalog.py, before build_pages.py:
  .venv/bin/python3 scripts/viewer_meshes.py [--max 150000] [--force]
"""
from pathlib import Path
import argparse, gzip, hashlib, json, sys

import numpy as np
import trimesh
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "media" / "viewer"
MAP = ROOT / "data" / "viewer-meshes.json"
MAX_TRIANGLES = 60_000   # ~0.6 MB gzipped per part at ~10 B/triangle (measured 2026-10-31)

ANIME = [  # id, name, folder, note
    ("zoro-three-swords", "Zoro · Three Swords", "anime-art/signed-six", "two colours, signed"),
    ("zoro-battle-stance", "Zoro · Battle Stance", "anime-art/signed-six", "two colours, signed"),
    ("zoro-swordsman", "Zoro · Swordsman", "anime-art/signed-six", "two colours, signed"),
    ("shenron-dragon-ball", "Shenron · Dragon Ball", "anime-art/signed-six", "two colours, signed"),
    ("shenron-dragon-portrait", "Shenron · Dragon Portrait", "anime-art/signed-six", "two colours, signed"),
    ("shenron-dragon-balls", "Shenron · Dragon Balls", "anime-art/shenron-signed-custom-frame", "four colours, signed, printed"),
]
SHENRON_PARTS = ["Apple-green dragon", "Yellow belly and mouth", "Red engraving and signature", "Orange balls", "Outer frame"]
SHENRON_COLOURS = ["#71c829", "#f5d959", "#de4343", "#f79424", "#71c829"]
TWO_COLOURS = ["#f7d959", "#de4343"]


def load_stl(path):
    raw = path.read_bytes()
    if path.suffix == ".gz":
        raw = gzip.decompress(raw)
    return trimesh.load(trimesh.util.wrap_as_stream(raw), file_type="stl", force="mesh")


def decimate(mesh, max_tris):
    before = len(mesh.faces)
    if before <= max_tris:
        return mesh, before, before
    try:
        import fast_simplification  # noqa: F401  (trimesh uses it for simplify_quadric_decimation)
    except ImportError:
        sys.exit("fast-simplification is not installed: .venv/bin/pip install fast-simplification")
    out = mesh.simplify_quadric_decimation(face_count=max_tris)
    return out, before, len(out.faces)


def lsm1(mesh):
    """LSM1: magic, counts, bbox, then uint16 positions and uint16/uint32 triangle indices."""
    import struct
    v = np.asarray(mesh.vertices, dtype=np.float64)
    f = np.asarray(mesh.faces, dtype=np.uint32)
    lo, hi = v.min(axis=0), v.max(axis=0)
    span = np.where(hi - lo > 0, hi - lo, 1.0)
    q = np.round((v - lo) / span * 65535).astype(np.uint16)
    wide = len(v) > 65535
    head = struct.pack("<4sIIB3f3f", b"LSM1", len(v), len(f), 4 if wide else 2, *lo.astype(np.float32), *span.astype(np.float32))
    return head + q.tobytes() + (f.astype(np.uint32) if wide else f.astype(np.uint16)).tobytes()


def convert(src_rel, out_name, max_tris, force, table):
    src = ROOT / src_rel
    dst = OUT / f"{out_name}.lsm.gz"
    key = str(src_rel)
    if not src.exists():
        print(f"missing source {src_rel}", file=sys.stderr)
        return None
    digest = hashlib.sha256(src.read_bytes()).hexdigest()[:16]
    prev = convert.old.get(key)
    if prev and prev.get("source_sha") == digest and prev.get("max") == max_tris and (ROOT / prev["gz"]).exists() and not force:
        table[key] = prev
        return prev
    mesh = load_stl(src)
    small, before, after = decimate(mesh, max_tris)
    small.merge_vertices()
    small.update_faces(small.nondegenerate_faces())
    after = len(small.faces)
    dst.write_bytes(gzip.compress(lsm1(small), 9, mtime=0))
    rec = {"gz": f"media/viewer/{dst.name}", "bytes": dst.stat().st_size, "triangles_before": before, "triangles_after": after,
           "source_sha": digest, "max": max_tris}
    table[key] = rec
    print(f"{out_name:34s} {before:8d} -> {after:7d} tris  {rec['bytes']/1e6:5.2f} MB")
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=MAX_TRIANGLES)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    old = json.loads(MAP.read_text()) if MAP.exists() else {}
    table = {}   # only what this run touches survives; stale entries and their files are removed at the end
    convert.old = old


    # 1. plaque versions from the catalog (body, floor, stars) and the stand
    cat = json.loads((ROOT / "data" / "catalog.json").read_text())
    for d in cat["designs"]:
        for v in d["versions"]:
            if not v.get("signed"):
                continue   # the 225 mm originals are downloads only: same artwork as the signed 195 mm version (plan Step 3)
            for part in ("body", "floor", "stars"):
                src = v["meshes"].get(f"{part}_source") or v["meshes"].get(part)
                if src and not str(src).startswith("media/viewer/"):
                    convert(src, f"{v['id']}-{part}", a.max, a.force, table)
    stand = cat["extras"]["stand"]
    if stand.get("exists"):
        convert(stand.get("mesh_source") or stand["mesh"], "stand", a.max, a.force, table)

    # 2. phone case: frame + three plates (already gz in media/phone/ih1/meshes)
    ph = json.loads((ROOT / "data" / "phone-cases.json").read_text())["ih1"]
    convert(ph["frame_mesh"].get("source", ph["frame_mesh"]["gz"]), "ih1-frame", a.max, a.force, table)
    for dsg in ph["designs"]:
        convert(dsg["plate_mesh"].get("source", dsg["plate_mesh"]["gz"]), f"ih1-{dsg['key']}-plate", a.max, a.force, table)

    # 3. bookmarks (small already; still go through the same path so one rule holds)
    bm = json.loads((ROOT / "data" / "bookmarks.json").read_text())
    for it in bm["items"]:
        for i, part in enumerate(it["parts"]):
            convert(part.get("source") or part.get("url") or part["gz"], f"{it['id']}-{'base' if i == 0 else 'art'}", a.max, a.force, table)

    # 4. Zoro & Shenron plaques
    (ROOT / "media" / "anime").mkdir(parents=True, exist_ok=True)
    items = []
    for n, (aid, name, folder, note) in enumerate(ANIME, 1):
        art = ROOT / "anime-art" / f"cc{n}-artwork.png"
        thumb = ROOT / "media" / "anime" / f"cc{n}.webp"
        if art.exists() and (a.force or not thumb.exists()):
            im = ImageOps.exif_transpose(Image.open(art)).convert("RGB")
            im.thumbnail((640, 640), Image.Resampling.LANCZOS)
            im.save(thumb, "WEBP", quality=80, method=6)
        if n == 6:
            parts = [{"label": lbl, "source": f"{folder}/part-{i + 1}.stl"} for i, lbl in enumerate(SHENRON_PARTS)]
            colours, download = SHENRON_COLOURS, f"{folder}/Shenron06_signed_frame_DRAFT.3mf"
        else:
            parts = [{"label": "Plaque body", "source": f"{folder}/CC_{n}_plaque_body.stl"}, {"label": "Recessed floor", "source": f"{folder}/CC_{n}_red_floor.stl"}]
            colours, download = TWO_COLOURS, f"{folder}/CC_{n}_yellow_red_PROTOTYPE.3mf"
        for i, part in enumerate(parts):
            rec = convert(part["source"], f"{aid}-{i + 1}", a.max, a.force, table)
            part["gz"] = rec["gz"] if rec else None
        items.append({"id": aid, "name": name, "note": note, "thumb": f"media/anime/cc{n}.webp", "parts": parts, "colours": colours,
                      "download": download, "download_exists": (ROOT / download).exists()})
    (ROOT / "data" / "anime-plaques.json").write_text(json.dumps({
        "_how_to": "Generated by scripts/viewer_meshes.py from anime-art/. Edit the ANIME table there, not this file.",
        "size_mm": [195, 195, 4], "items": items,
        "note": "195 × 195 × 4 mm, 1 mm recessed artwork, 0.4 mm nozzle assumed. Prototype files: check every filament profile in Bambu Studio before printing. The Shenron file is the one that was printed.",
    }, indent=1))

    keep = {ROOT / r["gz"] for r in table.values()}
    stale = [f for f in OUT.glob("*.gz") if f not in keep]
    for f in stale:
        f.unlink()
    MAP.write_text(json.dumps(table, indent=1))
    total = sum(r["bytes"] for r in table.values())
    if stale:
        print(f"removed {len(stale)} stale viewer meshes")
    print(f"{len(table)} viewer meshes, {total/1e6:.1f} MB gzipped")


if __name__ == "__main__":
    main()
