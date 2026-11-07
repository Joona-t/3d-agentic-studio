#!/usr/bin/env python3
"""Concept-to-print fidelity score: how much of a concept's visible structure survives in the printable version.

Method (a proxy, not a perceptual truth):
  1. Find the object in each image (pixels that differ from the image's border colour), crop to its bounding box and
     resize both to the same frame, so position and scale match.
  2. Edge map = top 12 % of Sobel gradient magnitude inside the object (lighting-independent shape outlines).
  3. Precision = share of print edges within TOL px of a concept edge; recall = share of concept edges within TOL px
     of a print edge; score = F1 (0..1).
Controls: every pair is also scored against a *mismatched* concept (another design of the same kind). A useful metric
must score matched pairs clearly above mismatched ones; the report states whether it does.

Run:  python3.13 scripts/fidelity.py   (needs Pillow, numpy, scipy)  -> data/fidelity.json
"""
from pathlib import Path
import json
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parent.parent
W, H, TOL, EDGE_Q = 256, 512, 4, 88


def load_obj(path, size):
    im = np.asarray(Image.open(path).convert("RGB")).astype(np.float32)
    border = np.concatenate([im[:6].reshape(-1, 3), im[-6:].reshape(-1, 3), im[:, :6].reshape(-1, 3), im[:, -6:].reshape(-1, 3)])
    bg = np.median(border, axis=0)
    mask = np.abs(im - bg).sum(axis=2) > 45
    mask = ndi.binary_opening(mask, np.ones((5, 5)))
    lab, n = ndi.label(mask)
    if n == 0:
        raise ValueError(f"no object found in {path}")
    big = 1 + int(np.argmax(ndi.sum(mask, lab, range(1, n + 1))))
    ys, xs = np.where(lab == big)
    crop = im[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    m = (lab == big)[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    g = Image.fromarray(crop.mean(axis=2).astype(np.uint8)).resize(size, Image.Resampling.LANCZOS)
    mm = Image.fromarray((m * 255).astype(np.uint8)).resize(size, Image.Resampling.NEAREST)
    return np.asarray(g).astype(np.float32), np.asarray(mm) > 127


def edges(gray, mask):
    g = ndi.gaussian_filter(gray, 1.2)
    mag = np.hypot(ndi.sobel(g, 0), ndi.sobel(g, 1))
    inner = ndi.binary_erosion(mask, np.ones((9, 9)))  # ignore the object's own outline
    v = mag[inner]
    if v.size == 0:
        return np.zeros_like(mask)
    return (mag >= np.percentile(v, EDGE_Q)) & inner


def f1(concept, printed, size):
    gc, mc = load_obj(concept, size)
    gp, mp = load_obj(printed, size)
    ec, ep = edges(gc, mc), edges(gp, mp)
    dc, dp = ndi.distance_transform_edt(~ec), ndi.distance_transform_edt(~ep)
    prec = float((dc[ep] <= TOL).mean()) if ep.any() else 0.0
    rec = float((dp[ec] <= TOL).mean()) if ec.any() else 0.0
    return round(2 * prec * rec / (prec + rec), 3) if prec + rec else 0.0, round(prec, 3), round(rec, 3)


def main():
    cases = []
    ph = json.loads((ROOT / "data/phone-cases.json").read_text())
    for s in ph["selected"]:
        cases.append(("phone", s["name"], s["concept"], s["actual_mesh"], (W, H)))
    anime_concepts = {i["name"].split(" ·")[0].split()[0].lower(): i["image"] for i in ph["sets"][2]["items"]}
    for a in ph["anime_engraved"]:
        key = a["name"].lower().replace("c.c.", "c.c.").split("-")[0]
        k = {"c.c.": "c.c.", "eva": "eva"}.get(key, key)
        match = next((v for n, v in anime_concepts.items() if n.startswith(k.replace(".", "")[:3]) or n.startswith(k[:3])), None)
        if match:
            cases.append(("phone-anime", a["name"], match, a["image"], (W, H)))
    cat = json.loads((ROOT / "data/catalog.json").read_text())
    for d in cat["designs"]:
        cases.append(("plaque", f"Concept {d['number']}", d["concept"]["crop"], d["source"]["thumb"], (384, 384)))

    rows = []
    for kind, name, c, p, size in cases:
        same = [x for x in cases if x[0] == kind and x[1] != name]
        # mismatched control: the next design of the same kind (deterministic)
        other = same[(len(rows)) % len(same)] if same else None
        score, prec, rec = f1(ROOT / c, ROOT / p, size)
        ctrl = f1(ROOT / other[2], ROOT / p, size)[0] if other else None
        rows.append({"kind": kind, "name": name, "concept": c, "print": p, "f1": score, "precision": prec, "recall": rec,
                     "mismatched_control_f1": ctrl, "control_concept": other[2] if other else None})
    summary = {}
    for kind in sorted({r["kind"] for r in rows}):
        rs = [r for r in rows if r["kind"] == kind]
        m = float(np.mean([r["f1"] for r in rs])); c = float(np.mean([r["mismatched_control_f1"] for r in rs if r["mismatched_control_f1"] is not None]))
        wins = sum(r["f1"] > r["mismatched_control_f1"] for r in rs if r["mismatched_control_f1"] is not None)
        summary[kind] = {"n": len(rs), "mean_f1": round(m, 3), "mean_mismatched_f1": round(c, 3), "matched_beats_control": f"{wins}/{len(rs)}"}
    out = {"method": __doc__.split("Run:")[0].strip(), "tolerance_px": TOL, "edge_percentile": EDGE_Q, "summary": summary, "rows": rows}
    (ROOT / "data/fidelity.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(summary, indent=1))
    for r in sorted(rows, key=lambda r: r["f1"])[:6]:
        print("lowest:", r["kind"], r["name"], r["f1"], "control", r["mismatched_control_f1"])


if __name__ == "__main__":
    main()
