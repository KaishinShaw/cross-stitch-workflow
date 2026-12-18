"""OXS 1.0 exchange subset, following Embroiderly 0.8's writer."""

from collections import Counter
from xml.etree import ElementTree as ET

from .grid import validate

THREE = {7: (6, 1), 11: (9, 2), 13: (9, 4), 14: (6, 8)}
CORNERS = {1: (0, 0), 2: (1, 0), 4: (0, 1), 8: (1, 1)}


def validate_pattern(d):
    codes = {f["code"] for f in d["palette"]}
    if len(codes) != len(d["palette"]):
        raise ValueError("Duplicate floss identifiers")
    w, h = d["width"], d["height"]
    validate(
        dict(
            version=1,
            size=[w, h],
            knots=d["knots"],
            lines=d["lines"],
            strands=d["strands"],
        ),
        w,
        h,
        codes,
    )
    if not 0 < d["ct"] <= 255 or d["ct"] != int(d["ct"]):
        raise ValueError("Expected whole stitches per inch")
    for f in d["palette"]:
        rule = d["strands"].get(f["code"], {})
        for field, key in (("strands", "normal"), ("back", "back")):
            if not 1 <= f[field] <= 6 or rule.get(key, f[field]) != f[field]:
                raise ValueError(f"Strand conflict for {f['code']} {key}")
    occupied = {}
    for x, y, m, c in d["stitches"]:
        bits = occupied.get((x, y), 0)
        if (
            m not in (*CORNERS, 6, 9, 15, *THREE)
            or m & bits
            or c not in codes
            or not (0 <= x < w and 0 <= y < h)
        ):
            raise ValueError(f"Unsupported stitch {m} at ({x}, {y})")
        occupied[x, y] = bits | m


def write(d, path):
    root = ET.Element("chart")
    ET.SubElement(root, "format")
    ct = str(int(d["ct"]))
    ET.SubElement(
        root,
        "properties",
        oxsversion="1.0",
        software="Cross Stitch Workflow",
        chartwidth=str(d["width"]),
        chartheight=str(d["height"]),
        charttitle=d["title"] or path.stem,
        instructions=d["instructions"],
        stitchesperinch=ct,
        stitchesperinch_y=ct,
        palettecount=str(len(d["palette"])),
    )
    palette = ET.SubElement(root, "palette")
    ET.SubElement(
        palette,
        "palette_item",
        index="0",
        name="White",
        color="FFFFFF",
        kind="Evenweave",
    )
    indices = {}
    for i, f in enumerate(d["palette"], 1):
        c = f["code"]
        indices[c] = str(i)
        ET.SubElement(
            palette,
            "palette_item",
            index=str(i),
            number="DMC " + c,
            name=c,
            color=f["hex"][1:].upper(),
        )
    full = ET.SubElement(root, "fullstitches")
    back = ET.SubElement(root, "backstitches")
    obj = ET.SubElement(root, "ornaments_inc_knots_and_beads")

    def coord(n):
        return f"{n / 2:g}"

    for x, y, m, c in d["stitches"]:
        for part in THREE.get(m, (m,)):
            idx = indices[c]
            if part == 15:
                ET.SubElement(full, "stitch", x=str(x), y=str(y), palindex=idx)
            elif part in CORNERS:
                dx, dy = CORNERS[part]
                ET.SubElement(
                    obj,
                    "object",
                    objecttype="quarter",
                    petit="false",
                    x1=coord(2 * x + dx),
                    y1=coord(2 * y + dy),
                    palindex=idx,
                )
            else:
                ET.SubElement(
                    obj,
                    "object",
                    objecttype="tent",
                    direction="2" if part == 6 else "1",
                    x1=str(x),
                    y1=str(y),
                    palindex=idx,
                )
    for x, y, u, v, c in d["lines"]:
        ET.SubElement(
            back,
            "backstitch",
            objecttype="backstitch",
            x1=coord(x),
            y1=coord(y),
            x2=coord(u),
            y2=coord(v),
            palindex=indices[c],
        )
    for x, y, c in d["knots"]:
        ET.SubElement(
            obj,
            "object",
            objecttype="knot",
            x1=coord(x),
            y1=coord(y),
            palindex=indices[c],
            rotated="false",
        )
    ET.ElementTree(root).write(path, encoding="UTF-8", xml_declaration=True)


def compare(d, path):
    # Independent decoder: compare multisets of colored corners, including duplicates.
    root = ET.parse(path).getroot()
    if (
        root.tag != "chart"
        or root.find("partstitches/*") is not None
        or root.find("special_stitch_models/*") is not None
    ):
        raise ValueError("Unsupported OXS variant")
    for section, tag in (
        ("fullstitches", "stitch"),
        ("backstitches", "backstitch"),
        ("ornaments_inc_knots_and_beads", "object"),
    ):
        for node in root.findall(section + "/*"):
            if node.tag != tag or "palindex" not in node.attrib:
                raise ValueError(f"Unrecognized OXS entry in {section}")
    prop = root.find("properties")
    if prop is None or any(
        prop.get(k) != str(n)
        for k, n in (
            ("chartwidth", d["width"]),
            ("chartheight", d["height"]),
            ("stitchesperinch", int(d["ct"])),
        )
    ):
        raise ValueError("OXS size mismatch")
    if prop.get("stitchesperinch_y", prop.get("stitchesperinch")) != str(int(d["ct"])):
        raise ValueError("OXS vertical count mismatch")
    codes = {
        i.get("index"): i.get("number", "").removeprefix("DMC ")
        for i in root.findall("palette/palette_item")
        if i.get("index") != "0"
    }
    if Counter(codes.values()) != Counter(f["code"] for f in d["palette"]):
        raise ValueError("OXS floss mismatch")

    def line(x, y, u, v, c):
        return ("line", *sorted(((x, y), (u, v))), c)

    wanted = Counter(
        ("cell", x, y, b, c)
        for x, y, m, c in d["stitches"]
        for b in (1, 2, 4, 8)
        if b & m
    )
    wanted.update(line(*r) for r in d["lines"])
    wanted.update(("knot", *r) for r in d["knots"])
    found = Counter()
    for el in root.findall(".//*[@palindex]"):
        c = codes.get(el.get("palindex"))

        def pos(attr):
            n = 2 * float(el.get(attr, "nan"))
            if not n.is_integer():
                raise ValueError(f"OXS coordinate mismatch {attr}")
            return int(n)

        if el.tag == "stitch":
            x, y = pos("x"), pos("y")
            bits = (1, 2, 4, 8)
        else:
            x, y = pos("x1"), pos("y1")
            kind = el.get("objecttype")
            if kind == "backstitch":
                found[line(x, y, pos("x2"), pos("y2"), c)] += 1
                continue
            if kind == "knot":
                found["knot", x, y, c] += 1
                continue
            if kind == "tent" and el.get("direction") in ("1", "2"):
                bits = (2, 4) if el.get("direction") == "2" else (1, 8)
            elif kind == "quarter" and el.get("petit") == "false":
                bits = (1 << ((y % 2) * 2 + x % 2),)
                x -= x % 2
                y -= y % 2
            else:
                raise ValueError(f"OXS unsupported object at {(x, y)}")
        if x % 2 or y % 2:
            raise ValueError(f"OXS offset mismatch at {(x, y)}")
        found.update(("cell", x // 2, y // 2, b, c) for b in bits)
    if found != wanted:
        raise ValueError(
            f"OXS mismatch: missing {list(wanted - found)[:3]}, extra {list(found - wanted)[:3]}"
        )
