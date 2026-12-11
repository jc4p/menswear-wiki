"""White background -> transparent PNG. Background = near-white pixels connected to the image border;
the garment's outer edge band gets alpha from darkness (un-multiplied against white) so outlines stay soft.
usage: python cutout.py <in_dir> <out_dir>"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

NEAR_WHITE = 245   # luminance at or above this can be background
INK = 60           # luminance of the outline ink: fully opaque at or below this
BAND = 3           # px of garment edge that gets soft alpha


def cutout(src: Path) -> Image.Image:
    rgb = np.asarray(Image.open(src).convert("RGB")).astype(np.float32)
    lum = rgb @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
    labels, _ = ndimage.label(lum >= NEAR_WHITE)
    edge_labels = np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))
    bg = np.isin(labels, edge_labels[edge_labels > 0])
    near_bg = ndimage.binary_dilation(bg, iterations=BAND)
    soft = np.clip((255 - lum) / (255 - INK), 0, 1)
    soft[lum >= 250] = 0
    alpha = np.where(near_bg, soft, 1.0)
    a = np.maximum(alpha, 1e-3)[..., None]
    color = np.clip((rgb - 255 * (1 - a)) / a, 0, 255)          # un-multiply from white
    out = np.dstack([color, alpha * 255]).round().astype(np.uint8)
    return Image.fromarray(out, "RGBA")


if __name__ == "__main__":
    src_dir, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
    out_dir.mkdir(exist_ok=True)
    for p in sorted(src_dir.glob("*-B.png")):
        cutout(p).save(out_dir / p.name)
        print(out_dir / p.name)
