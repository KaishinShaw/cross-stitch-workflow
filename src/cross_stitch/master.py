"""Resolve native editor settings on the in-memory export snapshot only."""

import math
import re
import sys

from .grid import unique_json, validate_rules


def read_settings(data, catalog, use_gui_strands):
    if "source_per_cm" in data:
        cm, exact = data["source_per_cm"], data["ct"]
        if exact is None or not math.isfinite(exact):
            raise ValueError("Invalid /cm density, use a whole CT")
        ct = round(exact)
        # The editor represents per-centimetre density to one decimal place.
        # Do not round a genuine metric value to an unrelated inch count.
        if not 1 <= ct <= 255 or round(ct / 2.54, 1) != cm:
            raise ValueError(
                f"{cm:g}/cm = {exact:g} CT cannot be restored. "
                "Use a whole CT from 1 to 255 or its one-decimal /cm equivalent"
            )
        data["ct"] = ct
        print(f"cross-stitch: {cm:g}/cm = {exact:g} CT, using {ct} CT", file=sys.stderr)

    rules = data["strands"] = unique_json(data["strands"], "strands")
    validate_rules(rules, catalog)
    prefix, suffix = note_parts(data["instructions"], rules, catalog)
    for floss in data["palette"]:
        code = floss["code"]
        if code not in catalog:
            raise ValueError(f"Unknown DMC {code} in KXS palette")
        expected = "#%02x%02x%02x" % catalog[code]
        if floss["hex"].lower() != expected:
            raise ValueError(
                f"DMC {code} RGB conflict: KXS {floss['hex']}, expected {expected}"
            )
    codes = {f["code"] for f in data["palette"]}
    stale = rules.keys() - codes
    if stale:
        used = {row[-1] for key in ("stitches", "lines", "knots") for row in data[key]}
        if stale & used:
            raise ValueError(f"Missing floss for {sorted(stale & used)}")
        for c in sorted(stale):
            del rules[c]
            print(
                f"cross-stitch: ignoring unused strand rules for deleted DMC {c}",
                file=sys.stderr,
            )

    updated = bool(stale)
    for floss in data["palette"]:
        code = floss["code"]
        rule = rules.get(code, {})
        for field, kind in (("strands", "normal"), ("back", "back")):
            gui = floss[field]
            if not 1 <= gui <= 6:
                raise ValueError(f"Invalid GUI strands for {code} {kind}: {gui}")
            if kind in rule and rule[kind] != gui:
                msg = f"Strand conflict for {code} {kind}: rule {rule[kind]}, GUI {gui}"
                if not use_gui_strands:
                    raise ValueError(
                        msg + ". Check the palette or pass --use-gui-strands"
                    )
                print(f"cross-stitch: {msg}, using GUI", file=sys.stderr)
                rule[kind] = gui
                updated = True
    if updated:
        entries = [
            f"{c} {kind}={n}" for c, rule in rules.items() for kind, n in rule.items()
        ]
        data["instructions"] = "\n".join(prefix + entries + suffix)


def note_parts(notes, rules, catalog):
    """Only the contiguous DMC assignments after CSW/1 are managed."""
    lines = notes.split("\n")
    if "CSW/1" not in lines:
        return lines + ["CSW/1"], []
    start = lines.index("CSW/1") + 1
    end = start
    for line in lines[start:]:
        match = re.fullmatch(r"(\S+) (normal|back|half|knot)=(\d+)", line)
        if not match or match[1] not in catalog:
            break
        code, kind, value = match.groups()
        stored = rules.get(code, {}).get(kind)
        if stored != int(value):
            raise ValueError(
                f"Strand conflict for DMC {code} {kind}: CSW/1 says {value}, metadata {stored}"
            )
        end += 1
    return lines[:start], lines[end:]
