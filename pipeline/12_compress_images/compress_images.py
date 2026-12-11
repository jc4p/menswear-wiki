"""Compress the published drawings in place, keeping each file's mtime (the site's upscale cache keys on it).
flats: <id>.png (mostly JPEG bytes) -> real PNG, greyscale when the image has no colour, then oxipng.
colour/, shaded/: pngquant (visually lossless) then oxipng; plain oxipng if pngquant can't meet quality.
usage (from the repo root): uv run --with pyoxipng --with numpy python pipeline/12_compress_images/compress_images.py data/illustrations [--dry-run]"""
import os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, oxipng
from PIL import Image

ILL = Path(sys.argv[1])
dry = "--dry-run" in sys.argv

def keep_times(f, fn):
    st = f.stat(); before = st.st_size; fn(); os.utime(f, (st.st_atime, st.st_mtime)); return before, f.stat().st_size

def flat(f):
    def go():
        im = Image.open(f); im.load()
        rgb = np.asarray(im.convert("RGB")).astype(int)
        spread = np.percentile(np.abs(rgb - rgb.mean(axis=2, keepdims=True)).max(axis=2), 99.9)
        out = im.convert("L") if spread <= 4 else im.convert("RGB")
        tmp = f.with_suffix(".tmp.png"); out.save(tmp); oxipng.optimize(tmp, level=4, strip=oxipng.StripChunks.all()); tmp.replace(f)
    return keep_times(f, go)

def quant(f):
    def go():
        tmp = f.with_suffix(".q.png")
        r = subprocess.run(["pngquant", "--quality=80-98", "--speed", "1", "--strip", "--output", str(tmp), "--", str(f)])
        if r.returncode == 0: tmp.replace(f)
        else: print("pngquant skipped", f, r.returncode, flush=True)
        oxipng.optimize(f, level=4, strip=oxipng.StripChunks.all())
    return keep_times(f, go)

jobs = [(flat, f) for f in sorted(ILL.glob("*.png")) if f.name.count(".") == 1] + [(quant, f) for d in ("colour", "shaded") for f in sorted((ILL / d).glob("*.png")) if f.name.count(".") == 1]
print(len(jobs), "files")
if dry: sys.exit()
with ThreadPoolExecutor(12) as ex:
    res = list(ex.map(lambda j: (j[1], *j[0](j[1])), jobs))
for d in ("", "colour", "shaded"):
    r = [(b, a) for f, b, a in res if f.parent.name == (d or ILL.name)]
    print(d or "flats", len(r), f"{sum(b for b,_ in r)/1e6:.0f} MB -> {sum(a for _,a in r)/1e6:.0f} MB")
