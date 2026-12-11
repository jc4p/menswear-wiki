# 12 Compress images

What: `compress_images.py` shrinks the published drawings in place and keeps each file's mtime, because the
site's upscale cache keys on it. Line flats (mostly JPEG bytes saved as .png) become real PNGs, greyscale when
they have no colour, then go through oxipng. `colour/` and `shaded/` go through pngquant (quality 80-98), then oxipng.
Run once, after every drawing was final; rerun it only after drawings change.

- Inputs and outputs: `data/illustrations/*.png`, `data/illustrations/colour/*.png`, `data/illustrations/shaded/*.png`, rewritten in place.
- External services: none. Needs the `pngquant` binary and the `pyoxipng` Python package (imported as `oxipng`).

`uv run --with pyoxipng --with numpy python pipeline/12_compress_images/compress_images.py data/illustrations [--dry-run]`
