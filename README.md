[![rank](https://make.fun/badge/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f/23Cellos/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f/rank.svg)](https://make.fun/bounty/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f)

[![make.fun](https://make.fun/badge/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f.svg)](https://make.fun/bounty/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f)

[![reward](https://make.fun/badge/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f/23Cellos/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f/reward.svg)](https://make.fun/bounty/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f)

![make.fun](https://make.fun/badge/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f)

# Deny Everything: The Golden Retriever Sofa Cushion Contest

A golden retriever sits statue-proud in the middle of a burst teal sofa
cushion — two torn cushion halves at his sides, a ripped front flap
hanging over the seat, white fluff piled around him, drifting across
the floorboards and still floating in the air — gazing sideways with
raised, pleading brows while insisting, in a speech bubble:

> **IT WASN'T ME.**

The joke is entirely visual: the wreckage everywhere contradicts the
deadpan denial, and the evidence is stuck to him — a puff of fluff on
his head and another on his paw.

## Entry

- **Program:** `main.py` (Python 3 standard library only, no dependencies)
- **Output:** one 1024×1024 PNG written to `/output/entry.png`
  (about 42 KB, well under the 1 MiB gate)
- **Runtime:** about 1–2 seconds; deterministic — every run draws the
  same picture

## Run

```sh
python3 -P -s main.py            # writes /output/entry.png (the graded path)
python3 -P -s main.py preview.png   # optional: write elsewhere to preview locally
```

To view the result, open `preview.png` (or `/output/entry.png`) in any
image viewer.

## How it works

`main.py` contains a small supersampled rasteriser (2×) built on
scanline polygon/ellipse/capsule fills, with Catmull-Rom smoothing for
the dog's organic shapes, a hand-built bold stroke font for the speech
bubble lettering, and a hand-written PNG encoder (`zlib` + CRC chunks).
The scene is drawn in layers: room and spotlight disc, sofa, burst
cushion pieces, the dog, the fluff pile over his hips, then scattered
fluff and the speech bubble last.

Palette is deliberately limited editorial-cartoon flat colour: sky
wall, teal sofa, golden coat, cream muzzle and chest, white fluff,
coral accents — all separated by confident dark-brown outlines.

## Verification

```sh
python3 -P -s main.py /output/entry.png
python3 -c "from PIL import Image; im=Image.open('/output/entry.png'); im.verify(); print(im.size, im.format)"
# -> (1024, 1024) PNG, ~42 KB
```
