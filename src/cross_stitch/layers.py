"""Select the stitches and supplemental sheets for each physical tile."""

from collections import defaultdict
from dataclasses import dataclass
from itertools import groupby
from math import gcd

from .oxs import CORNERS, THREE

ROWS = 20


def intersects(line, xs, ys):
    """Clip a half-grid segment to both page axes. A lone corner touch is empty."""
    start, end = 0.0, 1.0
    for a, b, (lo, hi) in ((line[0], line[2], xs), (line[1], line[3], ys)):
        if a == b:
            if not 2 * lo <= a <= 2 * hi:
                return False
        else:
            t, u = sorted(((2 * lo - a) / (b - a), (2 * hi - a) / (b - a)))
            start, end = max(start, t), min(end, u)
    return start < end


def _exceptions(cells):
    """Index only cells where combining same-color corners would change the stitch."""
    grouped = defaultdict(list)
    for x, y, m, c in cells:
        grouped[x, y, c].append(m)
    points = sorted(
        {
            (x, y)
            for (x, y, c), masks in grouped.items()
            if len(masks) > 1 and sum(masks) in (6, 9, 15, *THREE)
        },
        key=lambda p: (p[1], p[0]),
    )
    return {p: f"E{i}" for i, p in enumerate(points, 1)}


def stitch_name(m, zh):
    if m == 15:
        return "全针" if zh else "Full"
    if m in (6, 9):
        return "1/2 " + ("/" if m == 6 else "\\")
    names = ("左上", "右上", "左下", "右下") if zh else ("TL", "TR", "BL", "BR")
    corners = " ".join(v for b, v in zip(CORNERS, names) if m & b)
    return ("3/4 " if m in THREE else "1/4 ") + corners


@dataclass
class Panel:
    cells: list
    lines: list
    knots: list
    marks: dict
    details: list

    def sheets(self):
        if self.lines or self.knots or self.marks:
            yield "base", None
            for kind, rows in (("back", self.lines), ("knot", self.knots)):
                for c in dict.fromkeys(r[-1] for r in rows):
                    yield kind, c
            page = []
            for _, group in groupby(self.details, key=lambda item: item[:2]):
                rows = list(group)
                if len(page) + len(rows) > ROWS:
                    yield "details", page
                    page = []
                page.extend(rows)
            if page:
                yield "details", page


def panel(d, xs, ys):
    x0, x1 = xs
    y0, y1 = ys
    cells = [r for r in d["stitches"] if x0 <= r[0] < x1 and y0 <= r[1] < y1]
    lines = [r for r in d["lines"] if intersects(r, xs, ys)]
    knots = [
        r for r in d["knots"] if 2 * x0 <= r[0] <= 2 * x1 and 2 * y0 <= r[1] <= 2 * y1
    ]
    marks = _exceptions(cells)
    details = sorted(
        (r for r in cells if (r[0], r[1]) in marks), key=lambda r: (r[1], r[0])
    )
    return Panel(cells, lines, knots, marks, details)


def overlapping_segments(lines):
    """Identify nonzero same-thread overlaps, keeping original direction and order."""
    groups = defaultdict(list)
    for i, (x, y, u, v, code) in enumerate(lines):
        dx, dy = u - x, v - y
        length = gcd(dx, dy)
        if dx < 0 or (not dx and dy < 0):
            length = -length
        dx, dy = dx // length, dy // length
        # Same primitive direction and signed offset identify one infinite line.
        start, end = sorted((x, u) if dx else (y, v))
        groups[code, dx, dy, dx * y - dy * x].append((start, end, i))
    flagged = set()
    for intervals in groups.values():
        reach = None
        for left, right, i in sorted(intervals):
            if reach is not None and left < reach[0]:
                flagged.update((i, reach[1]))
            if reach is None or right > reach[0]:
                reach = (right, i)
    return [tuple(lines[i]) for i in sorted(flagged)]
