#!/usr/bin/env python3
"""Perceptual distance between a concept picture and a render (LPIPS, AlexNet; BSD-2). Lower = closer.

Both images: find the case (pixels unlike the border colour), crop to its bounding box, resize to 256 x 512,
greyscale (the concepts are neon green, our renders neutral: we compare form and shading, not paint colour).
The score is only trusted when the controls pass: the matched concept must be closer than every mismatched one.

  ../../.venv/bin/python compare.py RENDER.png CONCEPT.png [MISMATCH.png ...]
"""
import json, sys
import numpy as np
import torch, lpips
from PIL import Image
from scipy import ndimage as ndi

SIZE = (256, 512)
_net = None


def crop(path):
    im = np.asarray(Image.open(path).convert("RGB")).astype(np.float32)
    b = np.concatenate([im[:8].reshape(-1, 3), im[-8:].reshape(-1, 3), im[:, :8].reshape(-1, 3), im[:, -8:].reshape(-1, 3)])
    m = ndi.binary_opening(np.abs(im - np.median(b, 0)).sum(2) > 30, np.ones((5, 5)))
    lab, n = ndi.label(m)
    k = 1 + int(np.argmax(ndi.sum(m, lab, range(1, n + 1))))
    ys, xs = np.where(lab == k)
    g = Image.fromarray(im[ys.min():ys.max() + 1, xs.min():xs.max() + 1].astype(np.uint8)).convert("L").resize(SIZE, Image.Resampling.LANCZOS)
    a = np.asarray(g).astype(np.float32)
    a = (a - a.mean()) / (a.std() + 1e-6) * 0.25 + 0.5          # match brightness and contrast before comparing
    return torch.tensor(np.clip(a, 0, 1) * 2 - 1).expand(3, -1, -1)[None]


def dist(a, b):
    global _net
    if _net is None:
        _net = lpips.LPIPS(net="alex", verbose=False)
    with torch.no_grad():
        return float(_net(crop(a), crop(b)))


def main():
    render, concept, others = sys.argv[1], sys.argv[2], sys.argv[3:]
    d = dist(render, concept)
    ctrl = {o: dist(render, o) for o in others}
    ok = all(d < v for v in ctrl.values()) if ctrl else None
    print(json.dumps({"render": render, "concept": concept, "lpips": round(d, 4),
                      "mismatched": {k.split("/")[-1]: round(v, 4) for k, v in ctrl.items()}, "control_passed": ok}))


if __name__ == "__main__":
    main()
