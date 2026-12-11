// Responsive webp for drawings the browser places itself (search results), at 1x and 2x.
import type { ImageMetadata } from "astro";
import { getImage } from "astro:assets";
import type { Pic } from "./match";

export async function pic(image: ImageMetadata, display: number): Promise<Pic> {
  const widths = [...new Set([1, 2].map((k) => Math.min(image.width, Math.round(display * k))))].sort((a, b) => a - b);
  const r = await getImage({ src: image, widths, format: "webp", quality: 82 });
  const w = Math.min(display, image.width);
  return { src: r.src, srcset: r.srcSet.attribute, w, h: Math.round((w * image.height) / image.width) };
}
