#!/usr/bin/env python3
"""Build a self-contained, publishable copy of 3D Agentic Studio in dist/. Publishes nothing.

  dist/                 the static site (no symlinks, no files outside it): code, vendor, fonts, media, catalog
  dist/models/          viewer meshes as gzipped STL (lossless; the viewer inflates them with DecompressionStream)
  dist/release/         download files with unique names, as links to the originals (no copies), plus SHA256SUMS.txt
                        — upload these as GitHub Release assets when publishing
Downloads in dist/data/catalog.json point at RELEASE_BASE + name. Default "release/" so dist/ works locally;
for publishing pass --release-base https://github.com/Joona-t/cc-shelf-art-studio/releases/download/v0.1.0/

Run:  python3 scripts/build_catalog.py && python3 scripts/build_site.py [--release-base URL]
"""
from pathlib import Path
import argparse, gzip, hashlib, json, os, shutil, sys

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
MAX_FILE = 95e6
MAX_SITE = 60e6    # plan 2026-10-30: viewer meshes are decimated copies; print files live in Releases


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def release_name(f, version):
    """Unique, readable names: the GitHub Release namespace is flat."""
    name = Path(f["path"]).name
    if version["signed"] and f["kind"] == "stl":
        return name.replace("CC_", "signed_195_CC_", 1)   # every concept has a signed 195 mm body and floor
    if f.get("restored_from"):
        return name  # the recommended unmodified file keeps the canonical name
    if version["id"] == "cc11-225" and f["kind"] == "3mf" and f.get("colorway") == "yellow_red":
        return "CC_11_yellow_red_RESAVED_tower_conflict.3mf"
    return name


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--release-base", default="release/")
    ap.add_argument("--site-url", default="https://lovespark.love/3d-agentic-studio/")
    ap.add_argument("--check-links", action="store_true", help="fail the build if any external link is dead")
    args = ap.parse_args()
    base = args.release_base

    if DIST.exists():
        shutil.rmtree(DIST)
    (DIST / "release").mkdir(parents=True)
    for item in ("favicon.png", "favicon.ico", "og.png", "LICENSE", "ARTWORK-LICENSE.md", "css", "js", "fonts"):
        src = ROOT / item
        (shutil.copytree if src.is_dir() else shutil.copy2)(src, DIST / item)
    (DIST / "vendor").mkdir()   # only the bundle ships; the three.js sources stay in the repo (scripts/bundle_three.sh)
    for name in ("three.bundle.js", "THREE-LICENSE.txt", "THREE-VERSION.txt"):
        shutil.copy2(ROOT / "vendor" / name, DIST / "vendor" / name)
    (DIST / "media").mkdir()
    # web media only: WebP pictures and the decimated viewer meshes (media/viewer); never raw STL, JPEG originals or reports
    for sub in ("thumbs", "concepts", "plates", "prints", "phone", "viewer", "anime", "clips"):
        if (ROOT / "media" / sub).exists():
            shutil.copytree(ROOT / "media" / sub, DIST / "media" / sub, ignore=shutil.ignore_patterns("*.jpg", "*.jpeg", "*.png", "meshes", "*.json"))
    (DIST / "media/bookmarks").mkdir(parents=True)
    if (ROOT / "media/bookmarks/concept-board.webp").exists():
        shutil.copy2(ROOT / "media/bookmarks/concept-board.webp", DIST / "media/bookmarks/concept-board.webp")
    (DIST / "data").mkdir()
    for name in ("bookmarks.json", "prints.json", "resources.json"):
        shutil.copy2(ROOT / "data" / name, DIST / "data" / name)
    phone_data = json.loads((ROOT / "data" / "phone-cases.json").read_text())  # IH1 downloads are staged below

    cat = json.loads((ROOT / "data" / "catalog.json").read_text())
    release, seen = {}, {}
    # Pages not listed (data/listing.json: their designs were never printed) are not built, so their files are not
    # staged for the release either; their data still ships because the pages' builders read it.
    unlisted = set(json.loads((ROOT / "data" / "listing.json").read_text())["unlisted_pages"])

    def stage(src_rel, name):
        src = (ROOT / src_rel).resolve()
        if name in seen and seen[name] != src:
            raise SystemExit(f"release name collision: {name} for {src} and {seen[name]}")
        seen[name] = src
        dst = DIST / "release" / name
        if not dst.exists():
            os.symlink(src, dst)
            release[name] = {"bytes": src.stat().st_size, "sha256": sha(src)}
        return base + name

    for d in cat["designs"]:
        for v in d["versions"]:
            for part in ("body", "floor", "stars"):
                m = v["meshes"].get(part)
                if m and not m.startswith("media/viewer/"):
                    if v.get("signed"):
                        raise SystemExit(f"{v['id']} {part} has no viewer mesh ({m}): run scripts/viewer_meshes.py, then build_catalog.py")
                    v["meshes"][f"{part}_source"] = m     # download-only version: no 3D preview, no path into assets/
                    v["meshes"][part] = None
            for f in v["files"]:
                if f["exists"] and "plaques.html" not in unlisted:
                    f["source_path"] = f["path"]
                    f["path"] = stage(f["path"], release_name(f, v))
            if v.get("signature", {}).get("image"):
                shutil.copy2(ROOT / v["signature"]["image"], DIST / "media" / "signature.png")
                v["signature"]["image"] = "media/signature.png"
    for f in ([] if "phone-cases.html" in unlisted else phone_data.get("ih1", {}).get("files", [])):
        f["source_path"] = f["path"]
        f["path"] = stage(f["path"], Path(f["path"]).name)
    (DIST / "data" / "phone-cases.json").write_text(json.dumps(phone_data, indent=1, ensure_ascii=False))
    sculptures = json.loads((ROOT / "data" / "sculptures.json").read_text())
    for p in sculptures["pieces"]:
        for f in p["files"]:
            src = ROOT / f["path"]
            if not src.is_file():
                raise SystemExit(f"sculptures: missing download {f['path']} (the 3d-prints worktrees sit beside this repo)")
            f["bytes"] = src.stat().st_size
            f["path"] = stage(f["path"], f["name"])
    (DIST / "data" / "sculptures.json").write_text(json.dumps(sculptures, indent=1, ensure_ascii=False))
    x = cat["extras"]
    if x["stand"]["exists"] and not x["stand"]["mesh"].startswith("media/viewer/"):
        raise SystemExit("the stand has no viewer mesh: run scripts/viewer_meshes.py, then build_catalog.py")
    anime = json.loads((ROOT / "data" / "anime-plaques.json").read_text())
    printed = set(json.loads((ROOT / "data" / "listing.json").read_text())["printed_anime"])
    anime["items"] = [it for it in anime["items"] if it["id"] in printed]   # only printed plaques ship (data/listing.json)
    for it in anime["items"]:
        if it.get("download_exists"):
            it["download"] = stage(it["download"], f"anime-plaque-{it['id']}{Path(it['download']).suffix}")   # the archive reuses CC_n names
    (DIST / "data" / "anime-plaques.json").write_text(json.dumps(anime, indent=1))
    for k in ("stand", "zip"):
        if x[k]["exists"] and "plaques.html" not in unlisted:
            x[k]["path"] = stage(x[k]["path"], Path(x[k]["path"]).name)
    (DIST / "docs").mkdir()
    for k, p in x["docs"].items():
        shutil.copy2(ROOT / p, DIST / "docs" / Path(p).name)
        x["docs"][k] = f"docs/{Path(p).name}"
    cat["summary"]["release_base"] = base
    (DIST / "data" / "catalog.json").write_text(json.dumps(cat, indent=1))
    # pages, generated with the final address so canonical links, robots.txt and the sitemap are right
    import subprocess
    subprocess.run([sys.executable, str(ROOT / "scripts/build_pages.py"), "--out", str(DIST), "--data", str(DIST / "data"), "--base-url", args.site_url],
                   check=True, cwd=ROOT, capture_output=True)
    if args.check_links:
        subprocess.run([sys.executable, str(ROOT / "scripts/check_links.py"), str(DIST)], check=True, cwd=ROOT)
    (DIST / "release" / "SHA256SUMS.txt").write_text("".join(f"{v['sha256']}  {k}\n" for k, v in sorted(release.items())))

    # gates
    site_bytes, big = 0, []
    for p in DIST.rglob("*"):
        if p.is_file() and not p.is_symlink() and "release" not in p.relative_to(DIST).parts:
            site_bytes += p.stat().st_size
            if p.stat().st_size > MAX_FILE:
                big.append(p)
    rel_big = [k for k, v in release.items() if v["bytes"] > 2e9]
    if big or rel_big or site_bytes > MAX_SITE:
        raise SystemExit(f"gate failed: site {site_bytes/1e6:.1f} MB, big files {big}, oversized release {rel_big}")
    home = [str(p) for p in DIST.rglob("*") if p.is_file() and not p.is_symlink() and p.suffix in (".html", ".js", ".css", ".json", ".md", ".txt")
            and any(s in p.read_text(errors="ignore") for s in ("/Users/", "/home/"))]
    if home:
        raise SystemExit(f"gate failed: home paths in {home}")
    print(json.dumps({"site_mb": round(site_bytes / 1e6, 1), "viewer_meshes": len(list((DIST / 'media/viewer').glob('*.gz'))),
                      "release_files": len(release), "release_mb": round(sum(v['bytes'] for v in release.values()) / 1e6, 1),
                      "release_base": base}))


if __name__ == "__main__":
    main()
