#!/usr/bin/env python3
"""Build data + media for the phone-case and bookmark projects from the print archive (archive/ symlink).

Reads only files; writes data/phone-cases.json, data/bookmarks.json and resized, metadata-free JPEGs in media/.
Facts that exist only as prose in a project README are quoted with their source path so they can be checked.

Run with a Python that has Pillow:
  /Library/Frameworks/Python.framework/Versions/3.13/bin/python3.13 scripts/build_projects.py
"""
from pathlib import Path
import hashlib, json, subprocess, sys
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
AR = ROOT / "archive"
PH = AR / "iphone-14-pro-max-tpu-concepts"
BM = AR / "bleach-bookmarks"


def rel(p):
    return str(Path(p).relative_to(ROOT)).replace("\\", "/")


def jpg(src, dst, size, q=80):
    """Resized WebP copy with no EXIF/GPS/ICC (Pillow writes only what we pass). Name kept from the JPEG days."""
    dst = dst.with_suffix(".webp")
    dst.parent.mkdir(parents=True, exist_ok=True)
    im = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
    im.thumbnail((size, size), Image.Resampling.LANCZOS)
    im.save(dst, "WEBP", quality=q, method=6)
    return list(im.size)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


VIEWER = json.loads((ROOT / "data" / "viewer-meshes.json").read_text()) if (ROOT / "data" / "viewer-meshes.json").exists() else {}


def viewer_gz(source_rel, fallback_gz):
    """The decimated viewer copy from scripts/viewer_meshes.py when it exists, else the full-resolution gz."""
    v = VIEWER.get(source_rel)
    return v["gz"] if v else fallback_gz


def phone():
    out = {"id": "phone-cases", "title": "Phone cases", "device": "iPhone 14 Pro Max", "material": "Bambu TPU for AMS, neon green (68D)",
           "printer": "Bambu Lab A1, 0.4 mm nozzle", "sets": [], "selected": [], "anime_engraved": [], "timeline": [],
           "history_note": "V1 to V6 were built on a third-party case shell (Sakkez Games, Standard Digital File License). We kept what they taught us, not their geometry: IH1 is designed from scratch, so its files are ours to share.",
           "generated_with": "ChatGPT image generation (concept-briefs.json: \"Visual concept studies only, generated with built-in image_gen. Not CAD, dimensional drawings, or validated printable models.\")"}
    sets = [("original-10", "Original concepts", "my_design", PH / "concepts/original-10/concept-briefs.json"),
            ("neon-green-10", "Neon-green TPU concepts", "my_design", PH / "concepts/neon-green-10/concept-briefs.json"),
            ("anime-neon-10", "Anime neon concepts", "fan_art", PH / "anime-neon-10/concepts.json")]
    for sid, title, owner, brief in sets:
        j = json.loads(brief.read_text())
        items = j["concepts"] if isinstance(j, dict) else j
        s = {"id": sid, "title": title, "owner": owner, "ai_generated": True, "items": []}
        for c in items:
            if sid == "anime-neon-10":
                img = PH / "anime-neon-10" / c["image"]
                name, desc, cid = c["title"], c["description"], f"{c['id']}-{c['slug']}"
            else:
                cid = c["id"]
                img = brief.parent / f"{cid}.png"
                name, desc = c["name"].title(), c["description"]
            if not img.exists():
                print("missing", img); continue
            dims = jpg(img, ROOT / "media/phone" / sid / f"{cid}.jpg", 900)
            s["items"].append({"id": cid, "name": name, "description": desc, "image": f"media/phone/{sid}/{cid}.webp", "size": dims})
        out["sets"].append(s)

    out["ih1"] = ih1()
    # Timeline: each line quotes its source README so it can be checked.
    out["timeline"] = [
        {"version": "V1 engraved", "stage": "printed", "result": "issues",
         "text": "Three engraved cases sliced clean, then one was printed: too tight, the phone does not seat fully and an upper corner sits proud of the rim.",
         "source": rel(PH / "revisions/v2-fit-trial/README.md") + ":5"},
        {"version": "V2 fit trial", "stage": "sliced",
         "text": "Scaled about 0.5 % wider and 0.6 % longer around the centre as a controlled starting trial; Apple's body size (77.6 × 160.7 × 7.85 mm) showed V1 relied on stretch.",
         "source": rel(PH / "revisions/v2-fit-trial/README.md") + ":19-21"},
        {"version": "V3 length and relief", "stage": "sliced",
         "text": "Bottom-only length correction, deeper 1.2 mm channels and small detail samples to print first. No V3 physical print reported.",
         "source": rel(PH / "revisions/v3-length-and-relief/README.md") + ":29"},
        {"version": "V4 open buttons", "stage": "sliced",
         "text": "2 mm extension, corrected corners and exposed buttons, checked in a rigid 3D fit simulation. Physical fit pending.",
         "source": rel(PH / "README.md") + ":3"},
        {"version": "V5 open bottom", "stage": "sliced", "text": "Opened the bottom edge while keeping V4's fit and corner catches.",
         "source": "git log of the print archive: “Open TPU case bottoms while retaining V4 fit and corner catches”"},
        {"version": "V6 rounded bumpers", "stage": "sliced",
         "text": "Softly rounded lower corner pads; all meshes watertight and all projects slice without warnings or supports.",
         "source": rel(PH / "revisions/v6-rounded-bumpers/FIT_V6.md") + ":3-7"},
        {"version": "Anime engraved V6", "stage": "sliced",
         "text": "The ten anime concepts redrawn as 1.0 mm-deep line engravings on the V6 case, plus 40 × 40 mm detail tests; all 20 projects slice without warnings.",
         "source": rel(PH / "revisions/anime-engraved-v6/README.md") + ":5-11"},
        {"version": "IH1, our own case", "stage": "sliced", "result": "new",
         "text": "A new shell designed from scratch from Apple's published dimensions (0.25 mm clearance, 2.0 mm back), with sculpted relief plates made from the concepts. Frame and plates slice clean with no supports. Not printed yet.",
         "source": "cases/iphone-14-pro-max/README.md"},
    ]
    (ROOT / "data/phone-cases.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    return out


CASE = ROOT / "cases/iphone-14-pro-max"


def ih1():
    """Our own case: renders, scores and slice evidence produced by cases/iphone-14-pro-max/build_all.sh."""
    sett = json.loads((CASE / "settings.json").read_text())
    shell = json.loads((CASE / "build/IH1_report.json").read_text())
    def ev(n):
        return json.loads((CASE / "evidence" / f"{n}_slice.json").read_text())
    designs = []
    for key, d in sett.items():
        t = d["title"].replace(" ", "_")
        sc = json.loads((CASE / "evidence" / f"{key}_score.json").read_text())
        designs.append({"key": key, "title": d["title"],
                        "concept": f"media/phone/neon-green-10/{Path(d['concept']).stem}.webp",
                        "render": f"media/phone/ih1/{key}_assembled.webp", "plate": f"media/phone/ih1/{key}_plate.webp",
                        "lpips": sc["lpips"], "margin": sc["margin"], "control_passed": sc["control_passed"],
                        "plate_file": ev(f"IH1_{t}_plate")})
        jpg(CASE / "build" / f"IH1_{key}_assembled_green.png", ROOT / "media/phone/ih1" / f"{key}_assembled.jpg", 900)
        jpg(CASE / "build" / f"IH1_{key}_plate_top.png", ROOT / "media/phone/ih1" / f"{key}_plate.jpg", 900)
    old = {"fibonacci": 0.6438, "labyrinth": 0.6172, "scarab": 0.6504}  # same renderer and metric, old engraved V1 (see case README)
    for x in designs:
        x["old_v1_lpips"] = old.get(x["key"])
    files = [("Frame (fits every design)", "IH1_frame"), ("Fibonacci Blossom plate", "IH1_Fibonacci_Blossom_plate"),
             ("Neon Labyrinth plate", "IH1_Neon_Labyrinth_plate"), ("Cyber Scarab plate", "IH1_Cyber_Scarab_plate"),
             ("Test coupon A: relief up (recommended)", "IH1_Fibonacci_coupon_A_relief_up"),
             ("Test coupon B: carved face-down (slicer warns)", "IH1_Fibonacci_coupon_B_face_down")]
    fl = []
    for label, n in files:
        e = ev(n)
        f3 = CASE / "exports" / f"{n}_A1_TPU.3mf"
        fl.append({"label": label, "path": rel(f3), "bytes": f3.stat().st_size, "sha256": e["sha256"], "hours": e["hours"], "grams": e["grams"],
                   "slice_ok": e["ok"], "warning": e["warning"], "kind": "3mf"})
    jpg(CASE / "build" / "IH1_frame_top.png", ROOT / "media/phone/ih1" / "frame.jpg", 900)
    # gzipped meshes for the 3D viewer, in assembled positions (frame + plate), with their sha256
    md = ROOT / "media/phone/ih1/meshes"; md.mkdir(parents=True, exist_ok=True)
    def gz(src, name):
        raw = src.read_bytes(); (md / name).write_bytes(__import__("gzip").compress(raw, 9, mtime=0))
        return {"gz": viewer_gz(rel(src), rel(md / name)), "full_gz": rel(md / name), "source": rel(src), "sha256": hashlib.sha256(raw).hexdigest()}
    frame_mesh = gz(CASE / "build" / "IH1_fibonacci_frame.stl", "frame.stl.gz")
    for d in designs:
        d["plate_mesh"] = gz(CASE / "build" / f"IH1_{d['key']}_plate_assembled.stl", f"{d['key']}_plate.stl.gz")
    return {"name": "IH1", "frame_image": "media/phone/ih1/frame.webp", "frame_mesh": frame_mesh,
            "size_mm": shell["envelope_mm"], "default_colour": "#90FF1A", "layer_height_mm": 0.16, "shell": {k: shell[k] for k in ("inner_length_mm", "inner_width_mm", "back_thickness_mm", "apple_back_limit_mm", "envelope_mm", "phone_body_overlap_mm3")},
            "clearance_mm": shell["parameters"]["clearance"], "designs": designs, "files": fl,
            "licence": "CC BY 4.0 (models), MIT (code)", "readme": "cases/iphone-14-pro-max/README.md",
            "apple_drawing": "https://developer.apple.com/download/files/accessories/dimensional-drawings/iphone-14-pro-max.pdf"}


def bookmarks():
    mw = BM / "makerworld-first-trio"
    pkg = json.loads((mw / "evidence/package-manifest.json").read_text())
    out = {"id": "bookmarks", "title": "Bleach bookmarks", "owner": "fan_art",
           "makerworld": "https://makerworld.com/en/models/3373993-bleach-bookmarks-ichigo-hollow-byakuya",
           "makerworld_source": rel(mw / "STATUS.md"),
           "size_mm": [40.11, 150.19, 1.6], "printer": "Bambu Lab A1, 0.4 mm nozzle, 0.16 mm layers",
           "construction": "A 1.28 mm base in one colour (eight 0.16 mm layers) with the artwork raised 0.32 mm on top in the second colour (two layers). One filament change, a 3 mm tassel hole and a small LoveSpark maker mark.",
           "construction_source": rel(BM / "README.md") + ", " + rel(BM / "HOLLOW.md"),
           "items": [], "concept_board": None}
    import tempfile, zipfile
    meshes = ROOT / "media/bookmarks/meshes"
    meshes.mkdir(parents=True, exist_ok=True)
    tmp = tempfile.TemporaryDirectory()
    zipfile.ZipFile(mw / "LoveSpark_Bleach_First_Three_Bookmarks.zip").extractall(tmp.name)
    for name in ("Ichigo", "Hollow", "Byakuya"):
        src3 = Path(tmp.name) / f"{name}.3mf"
        if sha(src3) != pkg["source_files"][f"{name}.3mf"]["sha256"]:
            raise SystemExit(f"{name}.3mf in the MakerWorld zip does not match the published hash")
        res = subprocess.run([sys.executable, str(ROOT / "scripts/extract_3mf_parts.py"), str(src3), str(meshes / name.lower())],
                             check=True, capture_output=True, text=True, cwd=ROOT)
        rep = json.loads(res.stdout)
        for q in rep["parts"]:
            q["file"] = rel(Path(q["file"]).resolve())
        parts = []
        for p in rep["parts"]:
            src = ROOT / p["file"]
            gz = src.with_suffix(".stl.gz")
            subprocess.run(["gzip", "-kf9n", str(src)], check=True)
            parts.append({"url": rel(src), "gz": viewer_gz(rel(src), rel(gz)), "full_gz": rel(gz), "sha256": sha(src), "colour": (p["colour"] or "#cccccc")[:7],
                          "triangles": p["triangles"], "bbox_mm": p["bbox_mm"], "z_range": p["z_range"]})
        parts.sort(key=lambda x: x["z_range"][0])
        out["items"].append({"id": f"bookmark-{name.lower()}", "name": name, "parts": parts,
                             "source_3mf": f"{name}.3mf in {rel(mw / 'LoveSpark_Bleach_First_Three_Bookmarks.zip')}",
                             "source_sha256": pkg["source_files"][f"{name}.3mf"]["sha256"],
                             "colour_changes": rep["colour_changes"]})
    board = BM / "mockups/LoveSpark_Bleach_Two_Color_Concepts_v1.png"
    if board.exists():
        out["concept_board"] = {"image": "media/bookmarks/concept-board.webp", "ai_generated": True,
                                "size": jpg(board, ROOT / "media/bookmarks/concept-board.webp", 1400)}
    (ROOT / "data/bookmarks.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    return out


def print_photos():
    """Resized copies of real print photos (sources already metadata-free; re-encoded again here)."""
    m = BM / "makerworld-first-trio/media"
    pairs = [(m / f"PHOTO_IMG_{n}.jpg", f"media/prints/bleach-{n}.webp") for n in (9760, 9765, 9771, 9773)]
    h = AR / "harribel-silhouette/upload-prep/photos-20260929"
    pairs += [(h / f"Harribel_Physical_Print_0{i}.jpg", f"media/prints/harribel-0{i}.webp") for i in (1, 3, 4, 5, 6)]  # 02: window view, left out
    # photos supplied by Joona without an archive folder of their own live in anime-plaques/photos (IMG_1072.HEIC export)
    for extra in sorted((AR / "anime-plaques/photos").glob("*.jpg")):
        pairs.append((extra, f"media/prints/{extra.stem}.webp"))
    made = {}
    for src, dst in pairs:
        made[dst] = jpg(src, ROOT / dst, 1200, 80)   # 1200 px WebP: ~150 KB where the 1600 px JPEG was ~500 KB
        stem = dst[:-5]
        jpg(src, ROOT / f"{stem}-800.webp", 800, 76)  # hero (Lighthouse mobile LCP: 1200 px was 2.1 s, over the 2.0 s line)
        jpg(src, ROOT / f"{stem}-600.webp", 600, 76)  # grids: a card is 140-300 px wide, 1200 px photos were the LCP on Projects (5 s)
    # prints.json records photos by path: point it at the WebP copies
    pj = ROOT / "data/prints.json"
    data = json.loads(pj.read_text())
    for pr in data["prints"]:
        pr["photos"] = [ph[:-4] + ".webp" if ph.endswith(".jpg") and (ROOT / (ph[:-4] + ".webp")).exists() else ph for ph in pr["photos"]]
    pj.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return made


if __name__ == "__main__":
    p, b, ph = phone(), bookmarks(), print_photos()
    print(json.dumps({"phone_sets": [len(s["items"]) for s in p["sets"]], "ih1_designs": len(p["ih1"]["designs"]), "ih1_files": len(p["ih1"]["files"]),
                      "bookmarks": [(i["name"], len(i["parts"])) for i in b["items"]], "board": bool(b["concept_board"]), "print_photos": len(ph)}))
