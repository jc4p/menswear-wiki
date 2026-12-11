"""Midtone darken inside the garment, limited to one hue band (keeps shading/highlights, not a flat tint).
usage: python curves.py <id> <hue_lo> <hue_hi> <min_sat> <gamma>   (hue in degrees; gamma>1 darkens midtones)"""
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

from cutout import cutout

HERE = Path(__file__).parent / "work"
gid, lo, hi, min_sat, gamma = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]), float(sys.argv[5])
src = HERE / "colour" / f"{gid}.png"
keep = HERE / "history" / f"colour--{gid}--precurves.png"
if not keep.exists():
    shutil.copy(src, keep)
rgb = np.asarray(Image.open(keep).convert("RGB")).astype(np.float32) / 255
alpha = np.asarray(cutout(keep))[..., 3] / 255
hsv = np.asarray(Image.open(keep).convert("HSV")).astype(np.float32) / 255
hue, sat, val = hsv[..., 0] * 360, hsv[..., 1], hsv[..., 2]
sel = (alpha > 0.99) & (sat >= min_sat) & (((hue >= lo) & (hue <= hi)) if lo <= hi else ((hue >= lo) | (hue <= hi)))
w = ndimage.gaussian_filter(sel.astype(np.float32), 1.5)          # soft edge so no hard seams
new_val = val ** gamma                                             # midtones drop most, black/white stay put
scale = np.where(val > 1e-3, new_val / np.maximum(val, 1e-3), 1)
out = rgb * (1 - w[..., None]) + np.clip(rgb * scale[..., None], 0, 1) * w[..., None]
Image.fromarray((out * 255).round().astype(np.uint8)).save(src)
print(gid, f"{sel.mean():.1%} of pixels adjusted")
