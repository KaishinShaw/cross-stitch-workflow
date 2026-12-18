"""Thread estimates are per physical stitch, including positions repeated on paper."""

import csv
import json
import math
from collections import Counter

from PIL import Image, ImageColor, ImageDraw

from .oxs import CORNERS, THREE

KINDS = ("full", "three_quarter", "half", "quarter", "back", "knot")


def which(m):
    if m == 15:
        return "full"
    if m in THREE:
        return "three_quarter"
    return "quarter" if m in CORNERS else "half"


def material(d):
    counts = {f["code"]: Counter() for f in d["palette"]}
    lengths = {c: Counter() for c in counts}
    for _, _, m, c in d["stitches"]:
        kind = which(m)
        counts[c][kind] += 1
        lengths[c][kind] += m.bit_count() * (math.sqrt(2) + 1) / 2
    for x, y, u, v, c in d["lines"]:
        counts[c]["back"] += 1
        # KXStitch measures Manhattan length in half-cell units.
        lengths[c]["back"] += abs(x - u) + abs(y - v)
    for x, y, c in d["knots"]:
        counts[c]["knot"] += 1
        lengths[c]["knot"] += 2
    colors = []
    for f in d["palette"]:
        c = f["code"]
        rules = d["strands"].get(c, {})
        strands = {
            k: rules.get(k, f["back"] if k == "back" else f["strands"])
            for k in counts[c]
        }
        meters = (
            sum(lengths[c][k] * n for k, n in strands.items()) * 0.0254 / d["ct"] * 1.2
        )
        colors.append(
            dict(
                code=c,
                hex=f["hex"],
                symbol=f["symbol"],
                counts=dict(counts[c]),
                strands=strands,
                meters=round(meters, 5),
                skeins=math.ceil(meters / 48),
            )
        )
    return dict(
        ct=d["ct"],
        width=d["width"],
        height=d["height"],
        allowance=0.2,
        skein_m=8,
        plies=6,
        colors=colors,
    )


def lists(data, folder, stem):
    (folder / (stem + "-floss.json")).write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf-8"
    )
    with (folder / (stem + "-floss.csv")).open(
        "w", newline="", encoding="utf-8"
    ) as out:
        writer = csv.writer(out)
        writer.writerow(
            [
                "DMC",
                "RGB",
                "symbol",
                *KINDS,
                *(k + "_plies" for k in KINDS),
                "strand_m_incl_20pct",
                "skeins",
            ]
        )
        for row in data["colors"]:
            writer.writerow(
                [
                    row["code"],
                    row["hex"],
                    row["symbol"],
                    *(row["counts"].get(k, 0) for k in KINDS),
                    *(row["strands"].get(k, 0) for k in KINDS),
                    row["meters"],
                    row["skeins"],
                ]
            )


def segments(m):
    # Local coordinates in half-cells, lower layer first.
    for part in THREE.get(m, (m,)):
        if part in (6, 15):
            yield 0, 2, 2, 0
        if part in (9, 15):
            yield 0, 0, 2, 2
        if part in CORNERS:
            dx, dy = CORNERS[part]
            yield 2 * dx, 2 * dy, 1, 1


def shade(rgb, factor, add=0):
    return tuple(min(255, max(0, round(n * factor + add))) for n in rgb)


def preview(d, material, scale=12):
    """Build the cloth and stitch geometry procedurally. Each thread has a twist highlight."""
    w, h = d["width"], d["height"]
    if w * h * scale * scale > 48000000:
        raise ValueError("Preview too large, reduce grid size")
    unit = scale * 2
    width, height = w * unit, h * unit
    cloth = Image.new("RGB", (width, height), (245, 241, 231))
    pen = ImageDraw.Draw(cloth)
    for axis in range(2):
        for pos in range(0, (width, height)[axis], unit // 2):
            for offset, color in [(1, "#fdfbf5"), (0, "#e3ddcf")]:
                p = pos + offset
                pen.line(
                    (p, 0, p, height) if axis == 0 else (0, p, width, p),
                    fill=color,
                    width=max(1, unit // 24),
                )
    for y in range(0, height, unit):
        for x in range(0, width, unit):
            pen.ellipse((x - 1, y - 1, x + 1, y + 1), fill="#bcb3a2")
    rgb = {f["code"]: ImageColor.getrgb(f["hex"]) for f in material["colors"]}
    plies = {f["code"]: f["strands"] for f in material["colors"]}

    def sew(x, y, u, v, code, k):
        col = rgb[code]
        strands = plies[code][k]
        size = max(
            2, round(unit * (0.045 + 0.073 * strands) * (0.79 if k == "back" else 1))
        )
        x, y, u, v = [q * scale for q in (x, y, u, v)]
        length = math.hypot(v - y, u - x)
        if not length:
            return
        dx, dy = (y - v) / length, (u - x) / length
        pen.line((x + 1, y + 1, u + 1, v + 1), shade(col, 0.55, 10), size + 1)
        pen.line((x, y, u, v), shade(col, 0.86), size)
        for index in range(strands):
            off = (index - (strands - 1) / 2) * size / strands
            start = (x + off * dx, y + off * dy)
            end = (u + off * dx, v + off * dy)
            pen.line((*start, *end), col, max(1, round(size / strands * 0.85)))
            off -= size / strands * 0.25
            pen.line(
                (x + dx * off, y + dy * off, u + dx * off, v + dy * off),
                shade(col, 1.08, 22),
                max(1, size // 8),
            )

    for x, y, m, c in d["stitches"]:
        for dx, dy, du, dv in segments(m):
            sew(2 * x + dx, 2 * y + dy, 2 * x + du, 2 * y + dv, c, which(m))
    for x, y, u, v, c in d["lines"]:
        sew(x, y, u, v, c, "back")
    for x, y, c in d["knots"]:
        r = unit * (0.17 + 0.05 * plies[c]["knot"])
        for delta, tint, factor in [
            (1, shade(rgb[c], 0.53), 1.14),
            (0, rgb[c], 1),
            (-r * 0.23, shade(rgb[c], 1.1, 25), 0.52),
        ]:
            a, b = x * scale + delta, y * scale + delta
            pen.ellipse(
                (a - r * factor, b - r * factor, a + r * factor, b + r * factor),
                fill=tint,
            )
    return cloth.resize((w * scale, h * scale), Image.Resampling.LANCZOS)
