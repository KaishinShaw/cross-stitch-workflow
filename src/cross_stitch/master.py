"""Resolve native editor settings on the in-memory export snapshot only."""

import math
import sys


def read_settings(data):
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
