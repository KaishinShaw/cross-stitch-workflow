"""Red poppies. The artwork and generated stitch plan are CC0-1.0."""

# SPDX-License-Identifier: GPL-2.0-or-later
import json
from math import cos, hypot, sin, tau

from PIL import Image, ImageColor, ImageDraw

paper = "#faf7ec"
botanic = ["#034a36", "#357051", "#7cb093"]
petals = ["#872439", "#c41a32", "#e44448", "#ffa49d", "#fed9c8"]
gold, lemon = "#edb450", "#f6dd97"
im = Image.new("RGB", (160, 208), paper)
draw = ImageDraw.Draw(im)
lines, knots = [], []


def vein(*points, code="500"):
    for (x, y), (u, v) in zip(points, points[1:]):
        if (x, y) != (u, v):
            lines.append([x, y, u, v, code])


def leaf(a, b, width):
    x, y = a
    u, v = b
    r = hypot(u - x, v - y)
    dx, dy = (y - v) / r, (u - x) / r

    def point(t, n):
        return (round(x + (u - x) * t + dx * n), round(y + (v - y) * t + dy * n))

    base = [
        a,
        point(0.28, -width * 0.65),
        point(0.66, -width),
        point(0.85, -width * 0.56),
        b,
    ]
    fore = [a, point(0.32, width * 0.72), point(0.61, width * 0.48), b]
    draw.polygon(base + fore[::-1], botanic[1])
    draw.polygon(base + [point(0.6, -width * 0.20), a], botanic[2])
    vein(a, point(0.52, -width * 0.12), point(0.87, -width * 0.11))


def stem(*pts):
    draw.line(pts, botanic[1], 3, joint="curve")
    vein(*pts)


stem((94, 196), (87, 171), (82, 139), (80, 113), (73, 85))
stem(
    (80, 123),
    (93, 100),
    (103, 78),
    (110, 48),
    (115, 27),
    (122, 19),
    (132, 17),
    (140, 23),
    (142, 33),
)
stem((86, 160), (102, 139), (105, 135))
stem((88, 174), (63, 153), (54, 134), (39, 119), (22, 113))
leaf((83, 144), (48, 91), 11)
leaf((59, 146), (14, 150), 9)
leaf((90, 181), (136, 144), 10)
leaf((92, 190), (53, 178), 7)
leaf((67, 158), (35, 169), 6)
leaf((100, 85), (87, 47), 6)
leaf((103, 77), (127, 59), 5)
leaf((49, 129), (21, 127), 6)
leaf((81, 121), (109, 92), 5)
leaf((90, 177), (115, 148), 6)

# Drooping bud and sepal
draw.polygon(
    [(141, 30), (150, 41), (146, 53), (135, 53), (130, 46), (134, 38)], petals[1]
)
draw.polygon([(141, 33), (147, 39), (144, 52), (139, 51)], petals[2])
draw.polygon(
    [(140, 30), (149, 34), (152, 44), (143, 40), (137, 45), (130, 47), (132, 37)],
    botanic[1],
)
draw.polygon([(139, 32), (136, 40), (131, 44), (134, 36)], botanic[2])
vein((142, 31), (138, 36), (136, 42))
draw.ellipse((12, 103, 31, 117), botanic[1])
draw.polygon([(14, 107), (20, 103), (28, 109), (19, 109)], botanic[2])
vein((12, 112), (21, 112), (30, 115))


def poppy(cx, cy, r, rotation):
    def pt(a, d, t=0):
        return round(cx + r * (d * cos(a) - t * sin(a))), round(
            cy + r * (d * sin(a) + t * cos(a)) * 0.84
        )

    for j in range(5):
        a = rotation + tau * j / 5

        def shape(pairs, c):
            draw.polygon([pt(a, d, t) for d, t in pairs], c)

        shape(
            [
                (0.12, -0.09),
                (0.51, -0.44),
                (0.76, -0.49),
                (0.93, -0.38),
                (1, -0.19),
                (0.96, -0.06),
                (1.01, 0.13),
                (0.88, 0.43),
                (0.67, 0.51),
                (0.43, 0.38),
                (0.12, 0.15),
            ],
            petals[1],
        )
        shape(
            [
                (0.19, 0.04),
                (0.69, -0.4),
                (0.86, -0.32),
                (0.95, -0.16),
                (0.92, -0.03),
                (0.97, 0.13),
                (0.85, 0.39),
                (0.64, 0.46),
                (0.46, 0.3),
            ],
            petals[2],
        )
        shape([(0.56, -0.09), (0.88, -0.26), (0.95, -0.17), (0.92, -0.04)], petals[3])
        shape(
            [(0.44, 0.04), (0.87, 0.15), (0.79, 0.31)],
            petals[3] if j % 2 else petals[1],
        )
        shape([(0.67, 0.33), (0.83, 0.37), (0.89, 0.24), (0.81, 0.29)], petals[4])
        shape(
            [(0.06, -0.18), (0.43, -0.16), (0.27, 0), (0.37, 0.13), (0.15, 0.24)],
            petals[0],
        )
        vein(pt(a, 0.20, -0.06), pt(a, 0.48, -0.23), pt(a, 0.72, -0.3), code="902")
    center = pt(0, 0)
    for j in range(11):
        a = rotation + tau * j / 11
        x, y = pt(a, 0.28 + 0.05 * (j % 2))
        vein(center, (x, y), code="902")
        draw.ellipse((x - 2, y - 2, x + 2, y + 2), gold)
        knots.append([x, y, "3822"])
    z = round(0.18 * r)
    draw.ellipse((cx - z, cy - z, cx + z, cy + z), petals[0])
    draw.ellipse((cx - z + 2, cy - z + 2, cx + z - 2, cy + z - 2), gold)
    for j in range(5):
        x, y = pt(j * tau / 5, 0.088)
        draw.point((x, y), lemon)
        knots.append([x, y, "902"])


poppy(53, 55, 45, -1.25)
poppy(119, 114, 30, -0.48)
halves = []
for y in range(0, 208, 2):
    for x in range(0, 160, 2):
        if all(
            im.getpixel((x + i, y + j)) == ImageColor.getrgb(botanic[2])
            for i in range(2)
            for j in range(2)
        ):
            halves.append([x, y, "/", "503"])
im.save("poppies.png")
plan = dict(
    version=1,
    size=[80, 104],
    lines=lines,
    knots=knots,
    halves=halves,
    strands={
        "503": {"half": 1},
        "500": {"back": 1},
        "902": {"back": 1, "knot": 1},
        "3822": {"knot": 1},
    },
)
with open("poppies.json", "w", encoding="utf-8") as out:
    json.dump(plan, out, indent=2)
