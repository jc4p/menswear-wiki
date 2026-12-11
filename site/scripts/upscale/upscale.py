"""Upscale the colour drawings 4x for site/scripts/derive-images.ts.

realesr-animevideov3 (Real-ESRGAN, line-art weights) on RGB and on alpha (as grey), then two steps of
back-projection: the 4x image is corrected until its 4x4 box average equals the source pixel for pixel.
That keeps the source's colours and its pencil/paper grain (the model alone smooths grain and shifts
colour a little) while keeping the model's crisp edges.
Writes lossless WebP (a third the size of PNG at 4608x3456).

Weights (not committed): curl -L --create-dirs -o weights/realesr-animevideov3.pth \
  https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesr-animevideov3.pth
Needs a CUDA GPU. Skips drawings whose upscale is newer than the drawing.
Usage (from this folder): uv run upscale.py --src ../../../data/illustrations/colour --out ../../derived-src/colour
                          [--only id,id] [--force] [--sample N]
"""
import argparse
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image
from spandrel import ModelLoader

WEIGHTS = Path(__file__).parent / "weights/realesr-animevideov3.pth"
SCALE = 4
BP_STEPS = 2


def save(arr: np.ndarray, dst: Path) -> None:
    tmp = dst.with_suffix(".tmp.webp")
    Image.fromarray(arr, "RGBA").save(tmp, lossless=True, method=4)
    tmp.rename(dst)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--only")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--sample", type=int)
    a = ap.parse_args()

    model = ModelLoader().load_from_file(WEIGHTS).cuda().eval().half()
    assert model.scale == SCALE

    @torch.inference_mode()
    def upscale(im: np.ndarray) -> np.ndarray:
        """HxWx4 uint8 -> 4Hx4Wx4 uint8"""
        src = torch.from_numpy(im).permute(2, 0, 1)[None].cuda().float() / 255  # 1x4xHxW
        rgb = model(src[:, :3].half()).float()
        alpha = model(src[:, 3:].expand(-1, 3, -1, -1).half()).float().mean(1, keepdim=True)
        up = torch.cat([rgb, alpha], 1).clamp(0, 1)
        for _ in range(BP_STEPS):
            residual = src - F.avg_pool2d(up, SCALE)
            up = (up + F.interpolate(residual, scale_factor=SCALE, mode="bicubic", align_corners=False)).clamp(0, 1)
        return (up[0].permute(1, 2, 0) * 255).round().byte().cpu().numpy()

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    files = sorted(Path(a.src).glob("*.png"))
    if a.only:
        files = [f for f in files if f.stem in a.only.split(",")]
    files = [f for f in files if a.force or not (out / f"{f.stem}.webp").exists() or (out / f"{f.stem}.webp").stat().st_mtime < f.stat().st_mtime]
    if a.sample:
        files = files[: a.sample]

    t0 = time.time()
    with ProcessPoolExecutor(8) as pool:
        jobs = []
        for i, f in enumerate(files):
            im = np.array(Image.open(f).convert("RGBA"))
            up = upscale(im)
            assert up.shape == (im.shape[0] * SCALE, im.shape[1] * SCALE, 4)
            jobs.append(pool.submit(save, up, out / f"{f.stem}.webp"))
            if len(jobs) >= 12:  # each 4x image is 64 MB raw: keep the queue short
                jobs.pop(0).result()
            print(f"{i + 1}/{len(files)} {f.stem} {time.time() - t0:.0f}s", flush=True)
        for j in jobs:
            j.result()
    print(f"done {len(files)} in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
