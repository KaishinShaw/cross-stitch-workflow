"""Resolve native editor settings on the in-memory export snapshot only."""

import math
import re
import sys

from .grid import validate_rules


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

    rules = data["strands"]
    validate_rules(rules, catalog)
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
        data["instructions"] = updated_notes(data["instructions"], rules)


def updated_notes(notes, rules):
    # Regenerate the machine-owned lines only. Keep any free-form editor notes.
    lines = notes.split("\n")
    marker = "CSW/1"
    if marker not in lines:
        lines.append(marker)
    start = lines.index(marker) + 1
    rest = [
        line
        for line in lines[start:]
        if not re.fullmatch(r"\S+ (?:normal|back|half|knot)=\d+", line)
    ]
    entries = [
        f"{c} {kind}={n}" for c, rule in rules.items() for kind, n in rule.items()
    ]
    return "\n".join(lines[:start] + entries + rest)
