"""Stack flat / graphite / colour vertically (labelled) for vision checks. usage: python triples.py [ids...]"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).parent / "work"
FLATS = Path(__file__).resolve().parents[2] / "data" / "illustrations"
OUT = HERE / "checks" / "triples"
W = 1200
font = ImageFont.load_default(size=30)


def triple(gid: str) -> Path:
    parts = [("1 APPROVED FLAT (reference)", FLATS / f"{gid}.png"), ("2 GRAPHITE", HERE / "graphite" / f"{gid}.png"), ("3 COLOUR", HERE / "colour" / f"{gid}.png")]
    ims = []
    for label, p in parts:
        im = Image.open(p).convert("RGB")
        ims.append((label, im.resize((W, round(im.height * W / im.width)), Image.LANCZOS)))
    lab = 44
    s = Image.new("RGB", (W, sum(i.height + lab for _, i in ims)), "#999999")
    dr = ImageDraw.Draw(s)
    y = 0
    for label, im in ims:
        dr.text((10, y + 6), f"{gid}   {label}", fill="black", font=font)
        s.paste(im, (0, y + lab))
        y += im.height + lab
    out = OUT / f"{gid}.png"
    s.save(out)
    return out


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    ids = sys.argv[1:] or [p.stem for p in (HERE / "colour").glob("*.png")]
    for gid in ids:
        triple(gid)
    print(len(ids), "triples")
