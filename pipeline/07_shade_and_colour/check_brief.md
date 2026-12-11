# Vision check brief (colour illustrations)

For each garment id in your list, Read ONE image: pipeline/07_shade_and_colour/work/checks/triples/<id>.png
It stacks three versions of the same drawing: (1) the APPROVED technical flat = ground truth for construction,
(2) GRAPHITE = a shaded pencil redraw of it, (3) COLOUR = the graphite coloured in.
Also read the garment's colour spec: key <id> in pipeline/07_shade_and_colour/COLOUR_SPECS_ALL.json
(fields "spec" and "lettering"). Read that JSON once with a short python one-liner printing only your ids' spec+lettering.

Judge image 3 (COLOUR), using 1 and 2 to locate where a problem came from:
A. Details vs the flat: any construction feature dropped, added, moved or miscounted (pockets, flaps, buttons count,
   straps, epaulets, belts, seams/yokes, collar type, cuffs, vents, eyelets, broguing, sole/heel shape, closures),
   wrong views/layout, garment length or proportions clearly changed. Ignore soft folds, shading and slight wobble.
B. Colour vs the spec: right colour in the right region; two-tone panels in the right places; patterns (stripes,
   checks, plaids, prints) present, regular and following the drawing; lining colour only inside (never on the
   outside); nothing coloured that the spec says to leave uncoloured; overall colour clearly matches (e.g. "dark brown"
   must not be mid/tan brown; "navy" must not be royal blue; "olive" must not be bright green).
C. Text: no letters, numbers, logos, labels or brand marks unless the flat shows them AND the spec's lettering note
   allows them (if the data says to skip a letter, a letter drawn in the flat is still acceptable only if it is plain
   and uncoloured beyond the spec; flag it as "lettering" so a human decides).
D. Style: still a hand-drawn pencil + wash illustration on a plain white background (not a photo / 3D render),
   no cast shadow, nothing cropped.

Be strict but fair: only fail on something a careful reader would notice at normal viewing size.

Write ONE JSON file at the output path you were given:
{
  "<id>": {
    "pass": true | false,
    "issues": ["<short, specific: what, where, which image it starts in>", ...],
    "origin": "graphite" | "colour" | "",          // where the worst issue starts: already in image 2 -> "graphite"
    "fix": "<one or two sentences telling the image model exactly what to correct, empty if pass>"
  }
}
Validate it parses (python3 -m json.tool). Final message: counts pass/fail and the failing ids, under 60 words.
Do not edit any other file.

## Addendum: "tonal-gaps" specs (entries with "render": "tonal-gaps")
For these, parts whose colour the data doesn't name must be TONAL: the same hue as the main fabric they attach to,
told apart only by texture/shading (or a slightly deeper/lighter value of the same hue where the spec asks for
legibility). FAIL if any such part shows a new hue (e.g. a red tipping stripe, a gold badge, a coloured print motif),
or if a part the spec says must stay legible (gussets, webbing, cord collar, elbow patches, tipping) has vanished.
varsity-jacket: the chest letter must be gone (painted over as plain body cloth); that is intended, not a dropped detail.
