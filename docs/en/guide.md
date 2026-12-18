# From an image to cloth

[中文](../zh-CN/guide.md) · [Build](../../README.md) · [Format and verification](verification.md)

Use a Linux x86-64 machine and a trusted local input. Run the examples at the repository root after `docker/check`. The helper uses its own temporary editor settings. No display server, account or network is needed for conversion. Set `CSW_BUILD` to the absolute build directory if you built outside `build/`.

## Stitch the poppies

```sh
demo=$(examples/render en)
printf '%s\n' "$demo"
./cross-stitch inspect "$demo/poppies.kxs"
```

Each run creates a separate directory under `build/` and prints its path. The build checks use disposable samples. Open **poppies.kxs** with KXStitch 3.0.0. The `poppies-en` subdirectory holds two six-page A4 charts, an OXS file, a simulated preview and the thread lists. Use a new output directory for each revision. Use `examples/render zh-CN` for Chinese charts.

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

Before resizing, samples below alpha 128 become transparent. The cutoff applies again after resampling. Convert 16-bit PNG or TIFF input explicitly to 8-bit sRGB before import. Both commands reject an empty base after cleanup. A requested half must match a single color before simplification. Protected cells stay unchanged. Edit files reject duplicate keys and Boolean dimensions.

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

## Read a project saved by the editor

The CLI creates documents in stitches per inch (CT). Both axes must match. For a metric document, it restores the nearest whole count in 1–255 only if converting that count back to one decimal place gives the **original** stitches per cm. Thus 5.5/cm becomes 14 CT and 6.3/cm becomes 16 CT. A value such as 5.4/cm has no reversible match and stops export. Check the fabric before using this conversion. The CLI writes the conversion to stderr. JSON inspection includes the original `source_per_cm` alongside the restored `ct`. All dimensions, OXS counts and estimates use the restored count.

If the palette manager changes an explicitly specified regular or backstitch count, the default check stops and shows the code and both counts. After checking the edit, pass the same option to both commands.

```sh
./cross-stitch inspect build/edited.kxs --json --use-gui-strands
./cross-stitch export build/edited.kxs --use-gui-strands --pdf both --oxs --floss --out build/reconciled
```

Only conflicting regular and backstitch counts follow the GUI. Explicit half-stitch and knot rules remain in place. The option changes the in-memory instructions and exports for that run. The master remains unchanged. Rules for a deleted color with no remaining stitches, outlines or knots are ignored with a warning. Invalid rules or missing colors in live stitches still stop processing.

## Use the layer sheets

The complete chart retains its page numbering. For each printed style with backstitches, knots or ambiguous cells, a separate `-color-layers.pdf` or `-bw-layers.pdf` covers just the affected tiles. Use the **Layers** page range at the bottom of a main tile. The attachment has its own page numbers and uses the same grid and overlap. Print only the sheets you need.

1. Use **BASE** to see the underlying stitches without overlays. A main-chart label such as E1 refers to the matching tile's **STITCH DETAILS**. Work each listed entry separately, even for opposite quarters of one color. Columns and rows start at 1. TL, TR, BL and BR mean top left, top right, bottom left and bottom right.
2. Use each **BACKSTITCH** sheet for its named floss and strand count. Dots mark actual segment endpoints. A line cut off by a page edge can continue onto another tile. Pale guides are darkened on paper. Use the DMC code for the real thread.
3. Add **KNOT** stitches last. The ring center gives the location. Coordinates start at grid line 0. A mark in an overlap is the same stitch. The extra pages do not increase the shopping totals.

## Runtime and compatibility

This is a source distribution. Installing only the Python package leaves the native program and its data unbuilt. Use `docker/check` or point `CSW_BUILD` to an existing build containing `bin/csw-native` and `share/kxstitch`. Little CMS 2 is loaded on demand for CIEDE2000. The native binary can also require it through ImageMagick. Version queries and exact PNG preparation avoid the Python CMS binding.

Automatic selection still uses CIEDE2000 to choose DMC candidates. The metric option controls the final pixel assignment. Use an explicit palette to compare metrics. The OXS comparison now checks separate stitch types, required sections and ordered palette indices, including RGB values. Files that passed an older corner-only comparison may fail. A three-quarter and its documented half-plus-quarter representation are equivalent in this exchange profile.

### Strand notes and thread identifiers

Each read checks DMC numbers and RGB values against the pinned chart. Review conflicts in the editor. The contiguous DMC assignments directly below CSW/1 are generated text. Put personal notes before the marker or after a blank line. Conflicting assignments and duplicate metadata keys stop the operation even with `--use-gui-strands`.

### Overlapping outlines

A short margin bar marks repeated rows and columns even over solid colors. If same-color segments overlap along a line, the relevant main tiles and outline layers refer to **Pairs** pages at the end of the layer PDF. Match the listed start and end coordinates, measured from the top left grid line (0, 0). Work each listed segment once. The shared part receives both passes. Merely touching or crossing does not create a pair. For a single local pair, enlarged diagrams distinguish starts (open circles) from ends (filled circles). The main tiles remain at 4 mm per cell. Enlargements are for reading the paths only.
