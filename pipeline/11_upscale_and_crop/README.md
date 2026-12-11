# 11 Upscale and crop

What: turns the drawings into the images the site uses. Both scripts live with the site:
- `site/scripts/upscale/upscale.py`: upscales each colour drawing 4x with Real-ESRGAN (realesr-animevideov3
  line-art weights) plus back-projection, so colours and pencil grain match the source. Needs a CUDA GPU.
- `site/scripts/derive-images.ts`: cuts hero, top-view, line and close-up images, using the boxes and crops
  from stage 08, and writes a manifest of pixel boxes for the markers. Runs as part of `bun run build`.

- Inputs: `data/illustrations/*.png`, `data/illustrations/colour/*.png`, `data/illustrations/<id>.json`.
- Outputs: `site/derived-src/colour/<id>.webp` (upscaled), `site/derived/` (cut images and `manifest.json`).
- External services: none at run time; the model weights are downloaded once from GitHub (see upscale.py).
