"""Explicit sRGB / Lab conversions. Little CMS implements CIEDE2000."""

import ctypes as ct
import math
from collections import Counter
from functools import lru_cache

from PIL import Image, ImageOps


class Lab(ct.Structure):
    _fields_ = [(k, ct.c_double) for k in "Lab"]


@lru_cache(maxsize=1)
def _ciede2000():
    try:
        fn = ct.CDLL("liblcms2.so.2").cmsCIE2000DeltaE
    except (OSError, AttributeError) as e:
        raise ValueError(
            "CIEDE2000 requires Little CMS 2 (liblcms2.so.2). Install liblcms2-2"
        ) from e
    fn.argtypes = [ct.POINTER(Lab)] * 2 + [ct.c_double] * 3
    fn.restype = ct.c_double
    return fn


def delta(a, b):
    return _ciede2000()(Lab(*a), Lab(*b), 1, 1, 1)


@lru_cache(maxsize=65536)
def lab(rgb):
    def linear(t):
        return t / 12.92 if t <= 0.04045 else ((t + 0.055) / 1.055) ** 2.4

    def f(t):
        return t ** (1 / 3) if t > (6 / 29) ** 3 else t * 841 / 108 + 4 / 29

    r, g, b = [linear(t / 255) for t in rgb]
    x = f((0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047)
    y = f(0.2126729 * r + 0.7151522 * g + 0.0721750 * b)
    z = f((0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883)
    return 116 * y - 16, 500 * (x - y), 200 * (y - z)


def choose(catalog, samples, n):
    # Cluster a bounded sRGB histogram, then match each center to a distinct DMC.
    freq = Counter(p for p in samples if p is not None)
    if not freq:
        return []
    if len(freq) <= n:
        centers = list(freq)
    else:
        pixels = [p for p in samples if p is not None]
        strip = Image.new("RGB", (len(pixels), 1))
        strip.putdata(pixels)
        indexed = strip.quantize(n, method=Image.Quantize.MEDIANCUT)
        flat = indexed.getpalette()
        centers = [
            tuple(flat[i * 3 : i * 3 + 3])
            for count, i in sorted(indexed.getcolors(), reverse=True)
        ]
    distance = _ciede2000()
    pool = {key: Lab(*lab(p)) for key, p in catalog.items()}
    result = []
    for rgb in centers:
        target = Lab(*lab(rgb))
        key = min(pool, key=lambda k: distance(target, pool[k], 1, 1, 1))
        result.append(key)
        del pool[key]
    return result


def sample(p, exact, ink):
    r, g, b, a = p
    if exact and a not in (0, 255):
        raise ValueError("Expected binary alpha in exact mode")
    if a < 128:
        return None
    if ink:
        light = 0.299 * r + 0.587 * g + 0.114 * b
        sat = (max(r, g, b) - min(r, g, b)) / max(r, g, b, 1)
        if (light > 178 and sat < 0.115) or (light > 248 and sat < 0.15):
            return None
        if light < 55 and sat < 0.35:
            return (0, 0, 0)
    return r, g, b


def clean(grid, w, h):
    result = grid.copy()
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            i = y * w + x
            if grid[i] is None:
                continue
            neighbors = [
                grid[i + j]
                for j in (-w - 1, -w, -w + 1, -1, 1, w - 1, w, w + 1)
                if grid[i + j]
            ]
            if not neighbors:
                result[i] = None
            elif len(neighbors) >= 5 and grid[i] not in neighbors:
                result[i] = Counter(neighbors).most_common(1)[0][0]
    return result


def prepare(a, catalog):
    # Pillow may already advertise RGBA for 16-bit PNGs. Read the original
    # sample depth from IHDR before converting to the eight-bit DMC space.
    with open(a.image, "rb") as stream:
        header = stream.read(25)
        stream.seek(0)
        with Image.open(stream) as src:
            if (
                (src.format == "PNG" and header[24] == 16)
                or (src.format == "TIFF" and max(src.tag_v2.get(258, (8,))) == 16)
                or src.mode.startswith("I;16")
            ):
                raise ValueError(
                    f"{a.image}: 16-bit {src.format} requires explicit conversion to 8-bit sRGB"
                )
            image = ImageOps.exif_transpose(src).convert("RGBA")
    scale = 2 if getattr(a, "fractionals", False) else 1
    w, h = image.size
    if a.width is not None or a.height is not None:
        w = a.width * scale if a.width is not None else round(w * a.height / h) * scale
        h = (
            a.height * scale
            if a.height is not None
            else round(h * a.width / image.width) * scale
        )
    if w < 1 or h < 1 or w * h > 4000000 or w % scale or h % scale:
        raise ValueError("Invalid dimensions for grid")
    if a.exact_palette and ((w, h) != image.size or a.preset):
        raise ValueError("Cannot resize or remove paper in exact mode")
    if (w, h) != image.size:
        # Remove discarded samples before Lanczos can spread them into ink.
        image.putalpha(
            image.getchannel("A").point(lambda alpha: 0 if alpha < 128 else alpha)
        )
        image = image.resize((w, h), Image.Resampling.LANCZOS)
    ink = a.preset == "ink-wash"
    pixels = (
        image.get_flattened_data()
        if hasattr(image, "get_flattened_data")
        else image.getdata()
    )
    src = [sample(p, a.exact_palette, ink) for p in pixels]
    choices = a.palette.split(",") if a.palette is not None else None
    if choices is not None:
        for c in choices:
            if c not in catalog:
                raise ValueError(f"Unknown DMC code {c}")
    elif not a.exact_palette:
        n = 12 if a.colors is None else a.colors
        if not 1 <= n <= 140:
            raise ValueError("colors must be in 1..140")
        choices = choose(catalog, src, n)
    if not any(src):
        raise ValueError("Image is empty")
    if a.exact_palette:
        lookup = {v: k for k, v in catalog.items()}
    else:
        if a.metric != "cie76":
            distance = _ciede2000()
        labs = {c: Lab(*lab(catalog[c])) for c in choices}
        lookup = {}
        for p in set(src) - {None}:
            val = Lab(*lab(p))
            if a.metric == "cie76":
                lookup[p] = min(
                    choices, key=lambda c: math.dist(lab(p), lab(catalog[c]))
                )
            else:
                lookup[p] = min(choices, key=lambda c: distance(val, labs[c], 1, 1, 1))
    lookup[None] = None
    for i, p in enumerate(src):
        if p not in lookup:
            raise ValueError(f"Not an exact DMC color at ({i % w},{i // w})")
    grid = [lookup[p] for p in src]
    if ink:
        grid = clean(grid, w, h)
        if not any(grid):
            raise ValueError("Image is empty after ink-wash cleanup. Check the preset")
    return w, h, grid
