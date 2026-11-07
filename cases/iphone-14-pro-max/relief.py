#!/usr/bin/env python3
"""Concept picture -> printable relief height map for the IH1 case back.

Pipeline (all local, licences allow free and commercial sharing):
  1. Rectify: find the case in the concept (saturated colour), crop to its outline, resample to the IH1 back
     (mm grid, back view).
  2. Depth: Depth Anything V2 Small (Apache-2.0, depth-anything/Depth-Anything-V2-Small-hf) on the crop.
  3. Relief: remove the case's own curvature (large-scale blur), keep the sculpted detail, compress it in the
     gradient domain (Weyrich et al. 2007 style: attenuate large gradients, Poisson re-integration), scale to the
     printable depth.
  4. Printability: depth limited to DEPTH mm (back stays >= BACK - DEPTH thick), features below the nozzle smoothed.

Run:  ../../.venv/bin/python relief.py CONCEPT.png NAME     -> build/NAME_height.npy, build/NAME_*.png, build/NAME_relief.json
"""
from pathlib import Path
import json, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.fft import dctn, idctn

HERE = Path(__file__).resolve().parent
OUT = HERE / "build"
GRID = 0.25        # mm per height-map pixel
import os
DEPTH = float(os.environ.get("RELIEF_DEPTH", 1.1))     # mm; 2.0 mm back keeps >= 0.8 mm floor up to 1.2 (Apple back limit 2.1 mm)
BASE_MM = float(os.environ.get("RELIEF_BASE_MM", 20))  # large-scale shape removed (case curvature, perspective tilt)
EQ = float(os.environ.get("RELIEF_EQ", 0.5))           # share of histogram equalisation in the height mapping
SHARP = float(os.environ.get("RELIEF_SHARP", 0.0))     # petal-edge emphasis (unsharp amount at 1 mm)
CREASE = float(os.environ.get("RELIEF_CREASE", 0.0))   # extra carve along petal boundaries (share of DEPTH)
FEATHER_MM = 2.0                                        # soft blend from the design into the plain rim
assert DEPTH <= 1.2, "floor under the deepest carve must stay >= 0.8 mm"
OUTER = (81.08, 164.21)  # IH1 outer envelope, mm (from shell.py report)


def case_mask(rgb):
    mx, mn = rgb.max(2), rgb.min(2)
    sat = (mx - mn) / np.maximum(mx, 1)
    m = ndi.binary_opening(sat > 0.35, np.ones((5, 5)))
    lab, n = ndi.label(m)
    big = 1 + int(np.argmax(ndi.sum(m, lab, range(1, n + 1))))
    return ndi.binary_fill_holes(lab == big), lab == big


def depth_map(img):
    import torch
    from transformers import pipeline
    dev = "mps" if torch.backends.mps.is_available() else "cpu"
    pipe = pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf", device=dev)
    d = pipe(img)["predicted_depth"]
    d = d.squeeze().float().cpu().numpy()
    return np.asarray(Image.fromarray(d).resize(img.size, Image.Resampling.BICUBIC))


def poisson(gx, gy):
    """Integrate a gradient field (Neumann boundaries) with a DCT Poisson solver."""
    div = np.zeros_like(gx)
    div[:, 1:] += gx[:, 1:] - gx[:, :-1]; div[:, 0] += gx[:, 0]
    div[1:, :] += gy[1:, :] - gy[:-1, :]; div[0, :] += gy[0, :]
    h, w = div.shape
    f = dctn(div, norm="ortho")
    yy, xx = np.meshgrid(np.arange(h), np.arange(w), indexing="ij")
    den = (2 * np.cos(np.pi * xx / w) - 2) + (2 * np.cos(np.pi * yy / h) - 2)
    den[0, 0] = 1
    f /= den; f[0, 0] = 0
    return idctn(f, norm="ortho")


def compress(h, alpha=0.08, beta=0.85):
    """Gradient-domain compression: shrink large gradients more than small ones (keeps detail, limits depth)."""
    gy, gx = np.gradient(h)
    mag = np.hypot(gx, gy) + 1e-9
    a = alpha * np.mean(mag)
    s = (a / mag) ** (1 - beta)
    s = np.minimum(s, 1.0)
    return poisson(gx * s, gy * s)


def main():
    src, name = Path(sys.argv[1]), sys.argv[2]
    rgb_full = np.asarray(Image.open(src).convert("RGB")).astype(np.float32)
    filled, solid = case_mask(rgb_full)
    ys, xs = np.where(filled)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    crop = Image.fromarray(rgb_full[y0:y1, x0:x1].astype(np.uint8))
    d = depth_map(crop)
    m = filled[y0:y1, x0:x1]
    hole = (filled & ~solid)[y0:y1, x0:x1]   # the concept's camera opening: no design there
    # resample to the mm grid of the case back (back view: concept left = case top-left in back view)
    gw, gh = int(round(OUTER[0] / GRID)), int(round(OUTER[1] / GRID))
    D = np.asarray(Image.fromarray(d.astype(np.float32)).resize((gw, gh), Image.Resampling.BICUBIC))
    M = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).resize((gw, gh), Image.Resampling.NEAREST)) > 127
    G = np.asarray(crop.convert("L").resize((gw, gh), Image.Resampling.LANCZOS)).astype(np.float32) / 255
    Hh = np.asarray(Image.fromarray((hole * 255).astype(np.uint8)).resize((gw, gh), Image.Resampling.NEAREST)) > 127
    inner = ndi.binary_erosion(M, iterations=int(4.0 / GRID)) & ~ndi.binary_dilation(Hh, iterations=int(3.0 / GRID))
    # 1. remove large-scale shape (case curvature, perspective tilt): subtract a 12 mm blur, normalise inside
    Dn = (D - D[inner].mean()) / (D[inner].std() + 1e-6)
    fill = np.where(inner, Dn, 0)
    w = ndi.gaussian_filter(inner.astype(float), 12 / GRID)
    base = ndi.gaussian_filter(fill, BASE_MM / GRID) / np.maximum(w, 1e-3)
    detail = np.where(inner, Dn - base, 0)
    # 2. gradient-domain compression and smoothing below nozzle scale (0.5 mm)
    comp = compress(ndi.gaussian_filter(detail, 0.5 / GRID))
    if SHARP:
        comp = comp + SHARP * (comp - ndi.gaussian_filter(comp, 1.0 / GRID))
    comp = np.where(inner, comp, np.nan)
    # use the whole depth range: half linear stretch, half rank (histogram) equalisation inside the design area
    v = comp[inner]
    lo, hi = np.percentile(v, 1), np.percentile(v, 99.5)
    lin = np.clip((comp - lo) / (hi - lo), 0, 1)
    ranks = np.zeros_like(comp); ranks[inner] = (np.argsort(np.argsort(v)) + 0.5) / v.size
    h01 = np.clip(EQ * ranks + (1 - EQ) * lin, 0, 1)                     # 1 = highest petal surface
    if CREASE:
        # petal boundaries = depth discontinuities: carve a narrow groove there (>= ~0.6 mm wide after smoothing)
        gy, gx = np.gradient(ndi.gaussian_filter(Dn, 0.3 / GRID))
        edge = np.hypot(gx, gy)
        edge = np.clip(edge / (np.percentile(edge[inner], 97) + 1e-9), 0, 1)
        edge = ndi.gaussian_filter(ndi.grey_dilation(edge, size=3), 0.3 / GRID)
        h01 = np.clip(h01 - CREASE * edge, 0, 1)
    h01 = np.where(inner & np.isfinite(h01), h01, 1.0)                 # outside the design area: never carved
    # feather into the rim: distance (mm) from the edge of the design area, 0..FEATHER_MM -> blend to full height
    dist = ndi.distance_transform_edt(inner) * GRID
    k = np.clip(dist / FEATHER_MM, 0, 1)
    h01 = k * h01 + (1 - k) * 1.0                                        # rim stays at full height (no carving)
    # 3. carve depth (mm) for the face-down back: highest surface -> 0, deepest -> DEPTH
    carve = (1 - h01) * DEPTH
    assert np.isfinite(carve).all() and carve.max() <= DEPTH + 1e-6
    OUT.mkdir(exist_ok=True)
    np.save(OUT / f"{name}_carve_mm.npy", carve.astype(np.float32))
    Image.fromarray((h01 * 255).astype(np.uint8)).save(OUT / f"{name}_height.png")
    Image.fromarray(((Dn - Dn.min()) / (np.ptp(Dn) + 1e-9) * 255).astype(np.uint8)).save(OUT / f"{name}_depth_raw.png")
    Image.fromarray((G * 255).astype(np.uint8)).save(OUT / f"{name}_concept_grid.png")
    rep = {"concept": str(src), "grid_mm": GRID, "size_px": [gw, gh], "depth_mm": DEPTH, "base_mm": BASE_MM, "eq": EQ, "sharp": SHARP, "crease": CREASE,
           "concept_crop_px": [int(x0), int(y0), int(x1), int(y1)], "model": "depth-anything/Depth-Anything-V2-Small-hf (Apache-2.0)",
           "carved_area_mm2": float((carve > 0.05).sum() * GRID * GRID), "mean_carve_mm": float(carve[inner].mean())}
    (OUT / f"{name}_relief.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
