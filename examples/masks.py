"""Generate CC0 calibration artwork. Run from the project root after building."""

# SPDX-License-Identifier: GPL-2.0-or-later
from PIL import Image, ImageColor

colors = {
    ".": "#00000000",
    "k": "#000000ff",
    "w": "#ffffffff",
    "a": "#e3e3e6ff",
    "g": "#1e1108ff",
}
rows = [
    "..k..kkk..k..kkk..k..kkk..k..kkk",
    "........k.k.k.k..k.k.k.kkkkkkkkk",
    "kwkw.k..........................",
    "agwk............................",
]

im = Image.new("RGBA", (32, 4))
im.putdata([ImageColor.getcolor(colors[c], "RGBA") for row in rows for c in row])
im.save("build/masks.png")
