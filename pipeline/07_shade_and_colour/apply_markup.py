"""Apply red markups on an image via Nano Banana edit (used for the few drawings fixed after the colour run).
Needs GEMINI_API_KEY in the environment.
uv run python pipeline/07_shade_and_colour/apply_markup.py <marked.png> <outdir> <prefix> <n> <kind: flat|graphite|colour> "<what the marks ask for>" """
import os
import sys
from pathlib import Path
from google import genai
from google.genai import types
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "06_draw_flats"))
import draw_flats as df  # noqa: E402

src, outdir, prefix, n, kind, ask = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], int(sys.argv[4]), sys.argv[5], sys.argv[6]
STYLE = {"flat": "a black-and-white technical fashion flat (clean black lines on pure white)",
         "graphite": "a shaded graphite-pencil fashion drawing on pure white",
         "colour": "a coloured-pencil fashion drawing on pure white"}[kind]
PROMPT = (f"This is {STYLE} of a garment, front and back views, with RED correction markups drawn on it. Apply the red "
          f"markups: {ask} Then remove ALL red marks, lines, boxes, arrows and red text, so no red remains anywhere. "
          "Keep everything else pixel-identical: same garment shape, position, size, framing, line style, shading, "
          "colours and background. Do not add or remove any other details.")
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
img = types.Part.from_bytes(data=src.read_bytes(), mime_type="image/png")
w, h = __import__("PIL.Image", fromlist=["Image"]).open(src).size
aspect = min(["16:9", "4:3", "3:2", "3:4", "1:1"], key=lambda r: abs(w / h - eval(r.replace(":", "/"))))
for k in range(n):
    out = outdir / f"{prefix}-{k}.png"
    out.write_bytes(df.call(client, [img, PROMPT], aspect=aspect))
    print(out)
