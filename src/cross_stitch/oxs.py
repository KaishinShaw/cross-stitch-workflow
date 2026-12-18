"""OXS 1.0 exchange subset, following Embroiderly 0.8's writer."""

import re
from collections import Counter
from pathlib import Path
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


def _dimensions(d):
    if not (1 <= d["width"] <= 65535 and 1 <= d["height"] <= 65535):
        raise ValueError(
            "Unsupported OXS dimensions: each side must be 1..65535 for Embroiderly"
        )


def write(d, path):
    _dimensions(d)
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
        return str(n // 2) + (".5" if n % 2 else "")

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


def _sections(root):
    # Embroiderly consumes the palette before the stitches. Never search for
    # palindex recursively: an object under a misspelled section is ignored.
    children = {
        "format": None,
        "properties": None,
        "palette": "palette_item",
        "fullstitches": "stitch",
        "backstitches": "backstitch",
        "ornaments_inc_knots_and_beads": "object",
        "partstitches": None,
        "special_stitch_models": None,
    }
    if root.tag != "chart":
        raise ValueError("Expected OXS chart")
    sections = {}
    for node in root:
        name = node.tag
        if name not in children or name in sections or "palindex" in node.attrib:
            raise ValueError(f"Unsupported or duplicate OXS section {name}")
        if (
            children[name] in ("stitch", "object", "backstitch")
            and "palette" not in sections
        ):
            raise ValueError(f"OXS palette must precede {name}")
        for row in node:
            if row.tag != children[name] or len(row):
                raise ValueError(f"Unsupported OXS entry {row.tag} in {name}")
        sections[name] = node
    for name in (
        "properties",
        "palette",
        "fullstitches",
        "backstitches",
        "ornaments_inc_knots_and_beads",
    ):
        if name not in sections:
            raise ValueError(f"Missing OXS section {name}")
    return sections


def _palette(d, sections):
    palette = sections["palette"]
    expected = {f["code"]: f["hex"][1:].upper() for f in d["palette"]}
    if len(palette) != len(expected) + 1 or sections["properties"].get(
        "palettecount"
    ) != str(len(expected)):
        raise ValueError("OXS palette size mismatch")
    codes = {}
    for pos, item in enumerate(palette):
        if item.get("index") != str(pos) or "palindex" in item.attrib:
            raise ValueError(f"OXS palette index mismatch at {pos}")
        if pos == 0:
            continue
        number = item.get("number", "")
        if (
            not number.startswith("DMC ")
            or "blendcolor" in item.attrib
            or "[+]" in item.get("name", "")
        ):
            raise ValueError(
                f"Unsupported OXS palette entry {pos}: expected one DMC thread"
            )
        code = number.removeprefix("DMC ")
        if code not in expected or expected.pop(code) != item.get("color", "").upper():
            raise ValueError(f"OXS floss mismatch at palette index {pos}: {code}")
        codes[str(pos)] = code
    return codes


def _line(x, y, u, v, c):
    return ("line", *sorted(((x, y), (u, v))), c)


def _decode(el, codes):
    index = el.get("palindex")
    if index not in codes:
        raise ValueError(f"OXS {el.tag} has invalid palette index {index}")
    code = codes[index]

    def pos(attr):
        raw = el.get(attr, "")
        if not re.fullmatch(r"(?:0|[1-9][0-9]{0,4})(?:\.5)?", raw):
            raise ValueError(f"Unsupported OXS coordinate for {el.tag} {attr}={raw}")
        whole, _, half = raw.partition(".")
        return 2 * int(whole) + bool(half)

    kind = el.get("objecttype")
    if el.tag == "stitch" and kind is None:
        x, y, mask = pos("x"), pos("y"), 15
    else:
        x, y = pos("x1"), pos("y1")
        if el.tag == "backstitch" and kind == "backstitch":
            return _line(x, y, pos("x2"), pos("y2"), code)
        if el.tag != "object":
            raise ValueError(f"Unsupported OXS {el.tag} at {(x, y)}")
        if kind == "knot":
            return ("knot", x, y, code)
        if kind == "tent" and el.get("direction") in ("1", "2"):
            mask = 6 if el.get("direction") == "2" else 9
        elif kind == "quarter" and el.get("petit") == "false":
            mask = 1 << ((y % 2) * 2 + x % 2)
            x -= x % 2
            y -= y % 2
        else:
            raise ValueError(f"OXS unsupported object {kind} at {(x, y)}")
    if x % 2 or y % 2:
        raise ValueError(f"OXS offset mismatch at {(x, y)}")
    return ("stitch", x // 2, y // 2, mask, code)


# The target reader consumes raw bytes for numeric attributes. ElementTree
# expands references before we can distinguish e.g. a literal 2 from &#50;.
_ATTRIBUTE = re.compile(r"""\s([\w:.-]+)\s*=\s*("[^"]*"|'[^']*')""")
_LITERAL = {
    "index",
    "palindex",
    "x",
    "y",
    "x1",
    "y1",
    "x2",
    "y2",
    "direction",
    "objecttype",
    "petit",
    "number",
    "color",
    "palettecount",
    "chartwidth",
    "chartheight",
    "stitchesperinch",
    "stitchesperinch_y",
    "oxsversion",
}


def _read_chart(path):
    data = path.read() if hasattr(path, "read") else Path(path).read_bytes()
    text = data.decode("utf-8-sig") if isinstance(data, bytes) else data
    if "<!DOCTYPE" in text or "\x00" in text:
        raise ValueError("Unsupported OXS encoding or DTD. Use UTF-8 without a DTD")
    if "&" in text:
        for name, quoted in _ATTRIBUTE.findall(text):
            if name in _LITERAL and "&" in quoted:
                raise ValueError(f"Unsupported OXS reference in {name}={quoted}")
    return ET.fromstring(text)


def compare(d, path):
    _dimensions(d)
    sections = _sections(_read_chart(path))
    prop = sections["properties"]
    if prop.get("oxsversion") != "1.0":
        raise ValueError("Expected OXS 1.0")
    for key, value in (
        ("chartwidth", d["width"]),
        ("chartheight", d["height"]),
        ("stitchesperinch", int(d["ct"])),
    ):
        if prop.get(key) != str(value):
            raise ValueError(f"OXS size mismatch for {key}")
    if prop.get("stitchesperinch_y", prop.get("stitchesperinch")) != str(int(d["ct"])):
        raise ValueError("OXS vertical count mismatch")
    codes = _palette(d, sections)
    # OXS encodes a three-quarter stitch as a half plus one quarter.
    # All other physical stitches must stay distinct, including opposite quarters.
    wanted = Counter(
        ("stitch", x, y, part, c)
        for x, y, m, c in d["stitches"]
        for part in THREE.get(m, (m,))
    )
    wanted.update(_line(*r) for r in d["lines"])
    wanted.update(("knot", *r) for r in d["knots"])
    found = Counter(
        _decode(el, codes)
        for name in ("fullstitches", "backstitches", "ornaments_inc_knots_and_beads")
        for el in sections[name]
    )
    if found != wanted:
        raise ValueError(
            f"OXS mismatch: missing {list(wanted - found)[:3]}, extra {list(found - wanted)[:3]}"
        )
