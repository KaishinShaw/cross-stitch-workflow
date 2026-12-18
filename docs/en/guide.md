# From an image to cloth

[中文](../zh-CN/guide.md) · [Build](../../README.md) · [Format and verification](verification.md)

Use a Linux x86-64 machine and a trusted local input. Run the examples at the repository root after `docker/check`. The helper uses its own temporary editor settings. No display server, account or network is needed for conversion. Set `CSW_BUILD` to the absolute build directory if you built outside `build/`.

## Stitch the poppies

```sh
examples/render en
./cross-stitch inspect build/poppies.kxs
```

The script generates the original art and the editable plan in `build/`. Open **poppies.kxs** with KXStitch 3.0.0. The `poppies-en` subdirectory holds two six-page A4 charts, an OXS file, a simulated preview and the thread lists. Use a new output directory for each revision. Use `examples/render zh-CN` for Chinese charts.

The 80 × 104 design uses 10 thread colors. At 14 stitches per inch it measures 14.5 × 18.9 cm before mounting. Use the cover to orient the cloth. Mark the center, then identify the four chart tiles. The coordinates in each header count cells from 1. The numbers beside grid lines count completed cells from 0. Overlap is three cells. Stitch each shared section once.

Read the chart key before starting. A large glyph is a full cross. Small copies occupy corners. Two of the same symbol on a diagonal form one half, three form a three-quarter. Two adjacent copies remain separate quarters. Backstitch styles identify the outline colors. A circled symbol marks a French knot. Work outlines and knots after the base layer.

## Prepare an image

```sh
./cross-stitch prepare photo.jpg --width 120 --height 160 --colors 12 \
  --fractionals --output build/review.png
./cross-stitch create build/review.png --exact-palette --fractionals \
  --ct 14 --output build/design.kxs
```

With fractional stitches, the review image has twice the dimensions of the grid on each axis. Omitting both dimensions keeps the pixel dimensions. Supply one dimension to retain the aspect ratio. Supplying both resizes to that exact rectangle. Use an even canvas for fractional input. Work in sRGB.

| Selection | Behavior |
| --- | --- |
| `--colors N` | Median-cut RGB clusters matched to DMC, up to N distinct colors. Default 12, maximum 140. |
| `--palette 310,01,B5200` | Restrict nearest-color mapping to a case-sensitive list. Keep leading zeroes. |
| `--exact-palette` | Read the original DMC RGB values. Any other opaque color, partial alpha or resize is an error. |

For ordinary input, alpha below 128 is blank. Opaque white is a color. Add `--preset ink-wash` only for light paper backgrounds. It removes pale low-saturation pixels, deepens dark neutrals and removes isolated specks. Inspect fine lines and white highlights. CIEDE2000 is the default for pixel matching. `--metric cie76` uses Euclidean Lab for that step, including comparisons with earlier designs. Use the same palette for a controlled comparison.

## Rebuild and edit

```sh
./cross-stitch create examples/tiny.ppm --exact-palette \
  --edits examples/tiny-edits.json --title Diamond --output build/edited.kxs
./cross-stitch inspect build/edited.kxs --json
```

See [the version 1 schema](../../schemas/edits-v1.json). Size is in cells. Coordinate origin is the upper left, x to the right and y downwards. Every coordinate is an integer in **half cells**. One regular cell measures two units on each axis.

| Field | Meaning |
| --- | --- |
| size | Required [width,height] in cells. Also set version to 1. |
| protect | Rectangles [left,top,right,bottom] exclude the right and bottom edges. Protects against cell simplification and manual half replacement. |
| halves | [x,y,direction,code] at an even top-left cell coordinate. Use "/" or a JSON-escaped backslash. Only single-color occupied cells can be replaced. |
| lines | [x1,y1,x2,y2,code] for one straight segment. Join segments at common endpoints. |
| knots | [x,y,code] for each French knot. |
| strands | For each DMC string, set normal, half, back or knot to 1–6 strands. Defaults are two for regular stitches, one for outlines. |

Optional `--simplify` merges close colors within fully occupied mixed cells. Protection applies after preprocessing. Keep the original input and save manual revisions under a new KXS name. Running create again replaces the target, including manual edits. Export reads the saved KXS every time.

## Print and exchange

```sh
./cross-stitch export build/design.kxs --pdf both --paper A4 --tiles 3x3 \
  --overlap 3 --lang en --oxs --preview --floss --out build/edition-1
./cross-stitch inspect build/design.kxs --compare-oxs build/edition-1/design.oxs
```

Select one or more formats. Use `--pdf color`, `--pdf bw` or both. The default tile count adapts to the grid. Print at 100% and check the 20 mm bar. A 120 × 160 design on 28-count fabric over two threads uses effective 14 CT and measures 21.8 × 29.0 cm. The page size is independent of the frame opening.

The CSV and JSON totals include 20% allowance. Meters are single-strand lengths. One 8 m six-strand skein supplies 48 m. Check supplies and allow for individual carrying and finishing habits. For per-stitch strand instructions keep the KXS, PDF and thread list. OXS readers may omit that metadata.

The CLI reports errors on stderr with a nonzero exit. Export stages all requested formats and refuses a nonempty destination. Check for a missing resource, invalid edit location or unsupported object before retrying. The build supports the bundled upstream DMC scheme and kxstitch symbols. Limits include four million prepared pixels, a 48 MP preview, equal integral counts per inch, and five distinct backstitch styles on paper.
