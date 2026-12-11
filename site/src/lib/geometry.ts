// Coordinate maths shared by scripts/derive-images.ts and the data loader.
// Positions are normalised 0-1000 of the line flat (data/illustrations/<id>.png). The colour drawing
// (illustrations/colour/<id>.png) shares that grid unless framing.mapping is "per_view_affine".

export type Box = [number, number, number, number]; // x0, y0, x1, y1
export type Point = [number, number];

export type AffineView = { line_box: Box; colour_box: Box; sx: number; sy: number; tx: number; ty: number };
export type Framing = {
  line_size: [number, number];
  colour_size: [number, number];
  mapping: "identity" | "per_view_affine";
  views?: AffineView[];
};

/** Normalised line-flat point -> normalised colour point, for a point in view `view`. */
export function toColour(framing: Framing, view: number, [x, y]: Point): Point {
  if (framing.mapping === "identity") return [x, y];
  const v = framing.views![view];
  return [v.sx * x + v.tx, v.sy * y + v.ty];
}

export function toColourBox(framing: Framing, view: number, b: Box): Box {
  const [x0, y0] = toColour(framing, view, [b[0], b[1]]);
  const [x1, y1] = toColour(framing, view, [b[2], b[3]]);
  return [x0, y0, x1, y1];
}

/** Normalised box -> pixel box of an image of `size`. */
export function toPx(b: Box, [w, h]: [number, number]): Box {
  return [Math.round((b[0] / 1000) * w), Math.round((b[1] / 1000) * h), Math.round((b[2] / 1000) * w), Math.round((b[3] / 1000) * h)];
}

export function clampBox(b: Box, [w, h]: [number, number]): Box {
  return [Math.max(0, b[0]), Math.max(0, b[1]), Math.min(w, b[2]), Math.min(h, b[3])];
}

export function pad(b: Box, p: number): Box {
  return [b[0] - p, b[1] - p, b[2] + p, b[3] + p];
}

/** Grow a pixel box to `aspect` (w/h) around its centre, then shift it to stay inside the image. */
export function toAspect(b: Box, aspect: number, [W, H]: [number, number], minW = 0): Box {
  let w = Math.max(b[2] - b[0], minW);
  let h = b[3] - b[1];
  if (w / h < aspect) w = h * aspect;
  else h = w / aspect;
  if (w > W) (w = W), (h = w / aspect);
  if (h > H) (h = H), (w = h * aspect);
  const cx = (b[0] + b[2]) / 2, cy = (b[1] + b[3]) / 2;
  let x0 = Math.round(cx - w / 2), y0 = Math.round(cy - h / 2);
  x0 = Math.min(Math.max(0, x0), Math.round(W - w));
  y0 = Math.min(Math.max(0, y0), Math.round(H - h));
  return [x0, y0, x0 + Math.round(w), y0 + Math.round(h)];
}

/** Where a pixel point falls inside a pixel box, as fractions 0-1. */
export function within([x, y]: Point, b: Box): Point {
  return [(x - b[0]) / (b[2] - b[0]), (y - b[1]) / (b[3] - b[1])];
}
