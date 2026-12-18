"""Cell masks use TL=1, TR=2, BL=4, BR=8. Edit positions are half-grid integers."""

import json
from collections import Counter
from math import dist

from .colors import lab


def unique_json(text, root):
    # Retain member pairs until the parent names are available for diagnostics.
    class Members(list):
        pass

    def unpack(value, prefix):
        if isinstance(value, Members):
            result = {}
            for name, child in value:
                key = f"{prefix}.{name}"
                if name in result:
                    raise ValueError(f"Duplicate JSON key at {key}")
                result[name] = unpack(child, key)
            return result
        if isinstance(value, list):
            return [unpack(item, f"{prefix}[{i}]") for i, item in enumerate(value)]
        return value

    return unpack(json.loads(text, object_pairs_hook=Members), root)


def validate(edits, w, h, catalog):
    if (
        not isinstance(edits, dict)
        or type(edits.get("version")) is not int
        or edits.get("version") != 1
        or edits.get("size") != [w, h]
        or any(type(n) is not int for n in edits["size"])
    ):
        raise ValueError(f"Expected edit version 1 and size [{w},{h}]")
    shapes = {"protect": 4, "halves": 4, "lines": 5, "knots": 3}
    extra = edits.keys() - shapes.keys() - {"version", "size", "strands"}
    if extra:
        raise ValueError(f"Unexpected edits {extra}")
    for key, n in shapes.items():
        rows = edits.get(key, [])
        if not isinstance(rows, list):
            raise ValueError(f"Expected array for {key}")
        for row in rows:
            error = f"Invalid {key} at {row}"
            if not isinstance(row, list) or len(row) != n:
                raise ValueError(error)
            coords = row[: 4 if key in ("protect", "lines") else 2]
            if any(
                type(v) != int or not 0 <= v <= limit
                for v, limit in zip(coords, [2 * w, 2 * h] * 2)
            ):
                raise ValueError(error)
            x, y = row[:2]
            if key == "protect":
                if x >= row[2] or y >= row[3]:
                    raise ValueError(error)
                continue
            if not isinstance(row[-1], str) or row[-1] not in catalog:
                raise ValueError(error)
            if key == "halves" and (
                x % 2 or y % 2 or x == 2 * w or y == 2 * h or row[2] not in ("/", "\\")
            ):
                raise ValueError(error)
            if key == "lines" and row[:2] == row[2:4]:
                raise ValueError(error)
    seen = set()
    for x, y, c in edits.get("knots", []):
        if (x, y) in seen:
            raise ValueError(f"Duplicate knot at {(x, y)}")
        seen.add((x, y))
    seen.clear()
    for x, y, u, v, c in edits.get("lines", []):
        key = tuple(sorted(((x, y), (u, v))))
        if key in seen:
            raise ValueError(f"Duplicate line at {key}")
        seen.add(key)
    validate_rules(edits.get("strands", {}), catalog)


def validate_rules(rules, catalog):
    if not isinstance(rules, dict):
        raise ValueError("Expected strands object")
    for code, overrides in rules.items():
        if code not in catalog or not isinstance(overrides, dict):
            raise ValueError(f"Invalid strand entry {code}")
        for kind, count in overrides.items():
            if (
                kind not in ("normal", "half", "back", "knot")
                or type(count) != int
                or not 1 <= count <= 6
            ):
                raise ValueError(f"Invalid strands {code} {kind}")


def masks(cell):
    result = {}
    for bit, c in zip((1, 2, 4, 8), cell):
        if c:
            result[c] = result.get(c, 0) | bit
    return result


def simplify(cell, catalog):
    counts = Counter(cell)
    if None in counts or len(counts) < 2:
        return cell
    main, n = counts.most_common(1)[0]
    # Keep the silhouette and sharp changes in lightness.
    if n >= 2 and all(dist(lab(catalog[c]), lab(catalog[main])) <= 24 for c in counts):
        return [main] * 4
    return cell


def pattern(a, w, h, grid, catalog):
    step = 2 if a.fractionals else 1
    width, height = w // step, h // step
    edits = (
        unique_json(a.edits.read_text(encoding="utf-8"), "edits")
        if a.edits
        else dict(version=1, size=[width, height])
    )
    validate(edits, width, height, catalog)
    selected = {}
    for x, y, d, c in edits.get("halves", []):
        if (x, y) in selected:
            raise ValueError(f"Duplicate half at {(x, y)}")
        selected[x, y] = (d, c)
    rows = []
    for j in range(height):
        for i in range(width):
            x, y = 2 * i, 2 * j
            k = j * step * w + i * step
            cell = (
                [grid[k], grid[k + 1], grid[k + w], grid[k + w + 1]]
                if step == 2
                else [grid[k]] * 4
            )
            protected = any(
                x < r and y < b and x + 2 > l and y + 2 > t
                for l, t, r, b in edits.get("protect", [])
            )
            if a.simplify and not protected and (x, y) not in selected:
                cell = simplify(cell, catalog)
            parts = masks(cell)
            if (x, y) in selected:
                d, c = selected[x, y]
                if protected or set(parts) != {c}:
                    raise ValueError(
                        f"Half conflicts with protected, mixed or empty cell at {(x, y)}"
                    )
                parts[c] = 6 if d == "/" else 9
            rows.extend([i, j, mask, c] for c, mask in parts.items())
    lines, knots = edits.get("lines", []), edits.get("knots", [])
    palette = list(dict.fromkeys(a[-1] for seq in (rows, lines, knots) for a in seq))
    rules = edits.get("strands", {})
    if rules.keys() - set(palette):
        raise ValueError("Strand rules refer to missing floss")
    notes = ["CSW/1"] + [
        f"{code} {kind}={n}" for code, rule in rules.items() for kind, n in rule.items()
    ]
    return dict(
        width=width,
        height=height,
        ct=a.ct,
        title=a.title,
        palette=palette,
        stitches=rows,
        lines=lines,
        knots=knots,
        strands=rules,
        instructions="\n".join(notes),
    )
