"""A4 vector charts. Layout coordinates are tenths of millimetres."""

import math
import os

from PyQt6.QtCore import (
    QByteArray,
    QDataStream,
    QIODevice,
    QMarginsF,
    QPointF,
    QRectF,
    QSaveFile,
    Qt,
)
from PyQt6.QtGui import (
    QColor,
    QFont,
    QGuiApplication,
    QImage,
    QPageLayout,
    QPageSize,
    QPainter,
    QPainterPath,
    QPdfWriter,
    QPen,
)

from .layers import ROWS, overlapping_segments, panel, stitch_name
from .oxs import CORNERS
from .thread import KINDS, which

MID = Qt.AlignmentFlag.AlignCenter
LEFT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
SOLID = Qt.PenStyle.SolidLine
LINES = [
    SOLID,
    Qt.PenStyle.DashLine,
    Qt.PenStyle.DotLine,
    Qt.PenStyle.DashDotLine,
    Qt.PenStyle.DashDotDotLine,
]


def spans(n, count, overlap):
    if not 1 <= count <= n or overlap < 0 or (count > 1 and n < overlap + count):
        raise ValueError("Tiles and overlap do not fit")
    stride = (n - overlap) / count
    return [
        (round(i * stride), round((i + 1) * stride) + overlap) for i in range(count)
    ]


def tile_plan(d, layout, o):
    w, h = d["width"], d["height"]
    if o < 0 or o >= 44:
        raise ValueError("Overlap does not fit the page")
    if layout == "auto":
        nx = max(1, math.ceil((w - o) / (44 - o)))
        ny = max(1, math.ceil((h - o) / (56 - o)))
    else:
        try:
            nx, ny = map(int, layout.lower().split("x"))
        except ValueError:
            raise ValueError("Expected tiles like 3x3") from None
    xs = spans(w, nx, o)
    ys = spans(h, ny, o)
    if any(b - a > 44 for a, b in xs) or any(b - a > 56 for a, b in ys):
        raise ValueError("Grid cannot fit at 4 mm per cell. Increase tiles.")
    return xs, ys


class Chart:
    def __init__(self, d, mat, image, plan, zh, bw):
        self.d = d
        self.material = mat
        self.pal = {f["code"]: f for f in d["palette"]}
        self.glyphs = {}
        for c, f in self.pal.items():
            ds = QDataStream(QByteArray.fromBase64(f["path"].encode()))
            ds.setVersion(QDataStream.Version.Qt_6_0)
            path = QPainterPath()
            ds >> path
            if path.isEmpty():
                raise ValueError(f"Missing symbol for {c}")
            self.glyphs[c] = path
        self.zh, self.bw = zh, bw
        self.image = QImage(
            image.tobytes(), *image.size, image.width * 3, QImage.Format.Format_RGB888
        ).copy()
        if bw:
            self.image = self.image.convertToFormat(QImage.Format.Format_Grayscale8)
        self.xs, self.ys = plan
        self.plies = {c["code"]: c["strands"] for c in mat["colors"]}
        self.panels = {}
        self.layers = []
        self.ranges = {}
        for row, ys in enumerate(self.ys):
            for col, xs in enumerate(self.xs):
                sheet = panel(d, xs, ys)
                self.panels[col, row] = sheet
                first = len(self.layers) + 1
                self.layers.extend(
                    (col, row, kind, code) for kind, code in sheet.sheets()
                )
                if first <= len(self.layers):
                    self.ranges[col, row] = (first, len(self.layers))
        # Append a global index only after assigning every original sheet number.
        pairs = overlapping_segments(d["lines"])
        self.pair_pages = {
            line: len(self.layers) + 1 + i // ROWS for i, line in enumerate(pairs)
        }
        self.pair_rows = list(enumerate(pairs, 1))
        self.line_ids = list(dict.fromkeys(r[-1] for r in d["lines"]))
        if len(self.line_ids) > len(LINES):
            raise ValueError("Too many backstitch colors to distinguish on paper")
        self.key_pages = max(1, math.ceil(len(self.pal) / 12))
        self.total = 1 + self.key_pages + len(self.xs) * len(self.ys)
        self.ink = "#1b1b1b" if bw else "#183f3c"
        self.accent = "#4a4a4a" if bw else "#995333"
        self.muted = "#606060" if bw else "#526967"
        self.light = "#f0f0f0" if bw else "#edf3ee"
        self.rule = "#bbbbbb" if bw else "#b8c8c1"

    def t(self, en, zh):
        return zh if self.zh else en

    def fill(self, x, y, w, h, col):
        self.p.fillRect(QRectF(x, y, w, h), QColor(col))

    def line(self, x, y, u, v, col, width=1, style=SOLID):
        self.p.setPen(QPen(QColor(col), width, style, Qt.PenCapStyle.RoundCap))
        self.p.drawLine(QPointF(x, y), QPointF(u, v))

    def label(self, x, y, w, h, s, size=32, color=None, bold=False, align=LEFT):
        # Keep the digits of mixed labels searchable in Qt PDF font subsets.
        font = QFont()
        font.setFamilies(["DejaVu Sans", "Noto Sans CJK SC"])
        font.setPixelSize(size)
        font.setBold(bold)
        self.p.setFont(font)
        self.p.setPen(QColor(color or self.ink))
        if self.p.fontMetrics().horizontalAdvance(str(s)) > w:
            font.setPixelSize(
                max(
                    9,
                    math.floor(
                        size * w / self.p.fontMetrics().horizontalAdvance(str(s))
                    ),
                )
            )
            self.p.setFont(font)
        self.p.drawText(QRectF(x, y, w, h), align, str(s))

    def glyph(self, c, x, y, sz, col):
        p = self.p
        p.save()
        p.translate(x - sz / 2, y - sz / 2)
        p.scale(sz, sz)
        f = self.pal[c]
        if f["fill"]:
            p.fillPath(self.glyphs[c], QColor(col))
        else:
            p.strokePath(self.glyphs[c], QPen(QColor(col), max(0.065, f["line_width"])))
        p.restore()

    def page(self, n, section, *, pairs=False):
        if n > 1 and not self.writer.newPage():
            raise OSError("Cannot add page")
        # Thread-cross mark
        for dx, dy in [(0, 0), (23, 23), (0, 23)]:
            for s in (-1, 1):
                self.line(
                    142 + dx,
                    126 + dy - 8 * s,
                    158 + dx,
                    126 + dy + 8 * s,
                    self.accent,
                    4,
                )
        self.label(
            218, 100, 1130, 61, "CROSS STITCH   /   " + section, 32, self.ink, True
        )
        mode = self.t("MONO", "黑白符号") if self.bw else self.t("COLOR", "彩色符号")
        self.label(
            1335,
            100,
            635,
            60,
            f"{mode}     {n:02}  /  {self.total:02}",
            32,
            self.accent,
            True,
            RIGHT,
        )
        self.line(130, 187, 1970, 187, self.rule, 2)
        self.line(130, 2740, 1970, 2740, self.rule, 2)
        self.label(
            130,
            2760,
            1300,
            68,
            self.t(
                "Print at 100%  ·  A4  ·  Use the listed coordinates",
                "A4 原尺寸打印  ·  缩放 100%  ·  按表中坐标绣制",
            )
            if pairs
            else self.t(
                "Print at 100%  ·  A4  ·  4 mm per cell",
                "A4 原尺寸打印  ·  缩放 100%  ·  每格 4 毫米",
            ),
            29,
            self.muted,
        )
        self.label(1460, 2760, 240, 68, "20 mm", 27, self.muted, False, RIGHT)
        self.line(1750, 2794, 1950, 2794, self.ink, 3)
        for x in (1750, 1850, 1950):
            self.line(x, 2779, x, 2809, self.ink, 3)

    def cover(self):
        self.page(1, self.t("PATTERN", "绣图"))
        d = self.d
        title = d["title"] or self.t("Counted cross stitch", "手工十字绣图纸")
        self.label(125, 235, 1840, 136, title[:64], 84, self.ink, True)
        self.label(
            130,
            392,
            1830,
            55,
            self.t(
                "STITCH PREVIEW    /    Thread colors vary with cloth and lighting.",
                "绣迹预览    /    实物颜色随绣布与光线变化。",
            ),
            31,
            self.muted,
        )
        k = min(1830 / d["width"], 1840 / d["height"])
        w, h = d["width"] * k, d["height"] * k
        self.fill(130, 510, 1840, 1840, "#f7f7f7" if self.bw else "#f7f5ef")
        self.p.drawImage(QRectF((2100 - w) / 2, 510 + (1840 - h) / 2, w, h), self.image)
        facts = [
            (self.t("Grid", "网格"), f"{d['width']} × {d['height']}"),
            (
                self.t("Finished", "成品尺寸"),
                f"{d['width'] * 2.54 / d['ct']:.1f} × {d['height'] * 2.54 / d['ct']:.1f} cm",
            ),
            (self.t("Density", "有效布目"), f"{d['ct']} CT"),
            (self.t("Floss", "绣线"), f"DMC  /  {len(self.pal)}"),
        ]
        for x, width, (name, value) in zip(
            [130, 585, 1215, 1620], [410, 595, 375, 360], facts
        ):
            self.label(x, 2440, width, 60, name, 31, self.muted)
            self.label(x, 2510, width, 90, value, 48, self.ink, True)
        self.label(
            130,
            2635,
            1840,
            55,
            self.t(
                "Follow the tile numbers. Use the scale bar below to check your print.",
                "请按分图编号拼接。用下方标尺检查打印尺寸，成品尺寸不含装框余量。",
            ),
            29,
            self.accent,
        )

    def key(self, i):
        self.page(2 + i, self.t("FLOSS KEY", "符号与用线"))
        self.label(
            130,
            220,
            1600,
            100,
            self.t("Floss & stitch key", "绣线与针法"),
            58,
            self.ink,
            True,
        )
        self.label(
            130,
            330,
            1830,
            58,
            self.t(
                "Counts by stitch type. Each pair is count / strands.",
                "各针法按「数量 / 股数」列出。斜线左侧是针数或段数，右侧是股数。",
            ),
            31,
            self.muted,
        )
        self.fill(130, 440, 1840, 93, self.ink)
        heads = self.t(
            ["Key", "DMC", "Full", "3/4", "Half", "1/4", "Back", "Knot", "m", "Skeins"],
            [
                "符号",
                "色号",
                "全针",
                "3/4 针",
                "半针",
                "1/4 针",
                "回针",
                "结粒",
                "米",
                "绞",
            ],
        )
        xs = [209, 380, 593, 799, 992, 1182, 1370, 1547, 1720, 1887]
        for x, label in zip(xs, heads):
            self.label(x - 76, 440, 152, 93, label, 30, "#ffffff", True, MID)
        for j, row in enumerate(self.material["colors"][i * 12 : i * 12 + 12]):
            y = 535 + 110 * j
            if not j % 2:
                self.fill(130, y, 1840, 110, self.light)
            c = row["code"]
            if not self.bw:
                self.fill(137, y + 17, 19, 75, row["hex"])
            self.glyph(c, xs[0], y + 55, 68, "#191919")
            entries = [c] + [
                f"{row['counts'][k]} / {row['strands'][k]}"
                if k in row["counts"]
                else "-"
                for k in KINDS
            ]
            entries += [
                "<0.01" if 0 < row["meters"] < 0.01 else f"{row['meters']:.2f}",
                row["skeins"],
            ]
            for n, (x, label) in enumerate(zip(xs[1:], entries)):
                self.label(x - 87, y, 174, 110, label, 30, self.ink, n == 0, MID)
        self.line(130, 1870, 1970, 1870, self.rule, 2)
        self.label(
            130,
            1905,
            1840,
            70,
            self.t("Reading the chart", "读图说明"),
            40,
            self.ink,
            True,
        )
        rows = self.t(
            [
                "Large symbol = full cross. Small symbols show occupied corners of the cell.",
                "Two diagonally opposite corners of the same color make a half. Three corners make a 3/4.",
                "Adjacent corners are separate quarters. A ring marks a French knot. Lines show backstitch.",
                "Shaded strips repeat the previous panel. Stitch them once. Bold lines mark groups of ten.",
                "Thread length includes 20% extra. One 8 m skein contains 48 m of single strands.",
            ],
            [
                "大符号是全针。小符号标记该色占用的角，从该角向格心落针。",
                "同色对角两个小符号合成半针，方向随对角线。同色三个角合成 3/4 针。",
                "同色相邻两角分绣两针 1/4。带圈符号是法式结，下方线型对应回针。",
                "加粗线每十格一条。浅灰条带与前页重复，重叠部分只绣一次。",
                "米数按单股累计，含 20% 余量。每绞 8 米、6 股，可用单股总长为 48 米。",
            ],
        )
        for j, line in enumerate(rows):
            self.label(130, 1990 + j * 92, 1840, 78, line, 32, self.ink)
        if self.layers:
            self.label(
                130,
                2448,
                1840,
                74,
                self.t(
                    "See Layers for unobstructed base stitches and E references. Light lines are darkened for contrast.",
                    "分层附件列出无遮挡底针及 E 编号明细。浅色回针已加深，实绣按线号。",
                ),
                29,
                self.accent,
                True,
            )
        for j, c in enumerate(self.line_ids):
            x = 140 + j * 364
            col = self.back_ink(c)
            self.line(x, 2570, x + 140, 2570, col, 6, LINES[j])
            self.label(x + 155, 2535, 180, 70, c, 32, self.ink, True)

    def back_ink(self, c):
        if self.bw:
            return "#111111"
        color = QColor(self.pal[c]["hex"])
        # Darken light guides on white paper, not the floss swatch or simulation.
        while max(color.red(), color.green(), color.blue()) > 110:
            color = color.darker(125)
        return color.name()

    def count_label(self, c, kind):
        count = self.plies[c][kind]
        return self.t(f"{count} strand" + ("s" if count != 1 else ""), f"{count} 股")

    def detail_page(self, n, col, row, records):
        self.page(n, self.t("STITCH DETAILS", "特殊针法"))
        tile = self.tile_id(col, row)
        self.label(
            130,
            222,
            1840,
            98,
            self.t(
                f"{tile}  /  Work each entry separately",
                f"{tile}  /  逐条绣制，不合并同色针",
            ),
            48,
            bold=True,
        )
        self.label(
            130,
            337,
            1840,
            60,
            self.t(
                "Cell numbers start at 1. TL / TR / BL / BR identify the four corners in reading order.",
                "格号从 1 开始。每行对应一针，角位相对格心。按主图中的 E 编号定位。",
            ),
            30,
            self.muted,
        )
        heads = self.t(
            ["Ref", "Column", "Row", "Thread", "Stitch and corners", "Strands"],
            ["索引", "列", "行", "线号", "针法与角位", "股数"],
        )
        self.fill(130, 440, 1840, 90, self.ink)
        for j, values in enumerate(
            [heads]
            + [
                [
                    self.panels[col, row].marks[x, y],
                    x + 1,
                    y + 1,
                    "DMC " + c,
                    stitch_name(m, self.zh),
                    self.count_label(c, which(m)),
                ]
                for x, y, m, c in records
            ]
        ):
            y = 440 + j * 101
            if j % 2:
                self.fill(130, y, 1840, 90, self.light)
            for x, width, value in zip(
                [165, 380, 605, 790, 1120, 1690], [195, 195, 160, 300, 540, 250], values
            ):
                self.label(
                    x,
                    y,
                    width,
                    90,
                    value,
                    32,
                    "#ffffff" if j == 0 else self.ink,
                    j == 0,
                )

    def pair_page(self, n, records):
        self.page(n, self.t("BACKSTITCH PAIRS", "重叠回针明细"), pairs=True)
        self.label(
            130,
            222,
            1840,
            98,
            self.t("Work each segment once", "按起终点配对，每段各绣一次"),
            46,
            bold=True,
        )
        self.label(
            130,
            337,
            1840,
            60,
            self.t(
                "Absolute (x, y) from grid line 0. Shared paths belong to both segments.",
                "全图坐标从左上角网格线 0 起算，先横后纵。两段共用的部分按各段分别绣制。",
            ),
            30,
            self.muted,
        )
        rows = [
            self.t(
                ["Ref", "Thread", "Start (x, y)", "End (x, y)", "Strands"],
                ["索引", "线号", "起点 (x, y)", "终点 (x, y)", "股数"],
            )
        ]
        for ref, (x, y, u, v, c) in records:
            rows.append(
                [
                    f"L{ref}",
                    f"DMC {c}",
                    f"({x / 2:g}, {y / 2:g})",
                    f"({u / 2:g}, {v / 2:g})",
                    self.count_label(c, "back"),
                ]
            )
        for j, values in enumerate(rows):
            y = 440 + j * 101
            if j == 0 or j % 2:
                self.fill(130, y, 1840, 90, self.ink if not j else self.light)
            for x, w, value in zip(
                [165, 390, 725, 1190, 1660], [205, 320, 445, 445, 280], values
            ):
                self.label(
                    x, y, w, 90, value, 33, "#ffffff" if not j else self.ink, not j
                )

        if len(self.pair_rows) == 2:
            self.pair_diagram(records)

    def pair_diagram(self, records):
        """For a single ambiguous pair, show both paths on identical axes."""
        xs = [v for _, r in records for v in (r[0], r[2])]
        ys = [v for _, r in records for v in (r[1], r[3])]
        span = max(max(xs) - min(xs), max(ys) - min(ys))
        if span > 30:
            return
        unit = min(100, 750 / span)
        mx, my = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        for left, (ref, (x, y, u, v, c)) in zip((130, 1070), records):
            self.fill(left, 940, 900, 900, self.light)
            self.label(
                left, 840, 900, 80, f"L{ref}   /   DMC {c}", 38, self.ink, True, MID
            )
            px, py = left + 450 - mx * unit, 1390 - my * unit
            for a in range(
                math.ceil((left - px) / unit), math.floor((left + 900 - px) / unit) + 1
            ):
                offset = px + a * unit
                self.line(
                    offset,
                    940,
                    offset,
                    1840,
                    self.rule,
                    1.5,
                    SOLID if a % 2 == 0 else Qt.PenStyle.DotLine,
                )
            for b in range(
                math.ceil((940 - py) / unit), math.floor((1840 - py) / unit) + 1
            ):
                offset = py + b * unit
                self.line(
                    left,
                    offset,
                    left + 900,
                    offset,
                    self.rule,
                    1.5,
                    SOLID if b % 2 == 0 else Qt.PenStyle.DotLine,
                )
            start = QPointF(px + x * unit, py + y * unit)
            end = QPointF(px + u * unit, py + v * unit)
            self.line(start.x(), start.y(), end.x(), end.y(), self.ink, 10)
            self.p.setPen(QPen(QColor(self.ink), 4))
            for point, fill in ((start, "#ffffff"), (end, self.ink)):
                self.p.setBrush(QColor(fill))
                self.p.drawEllipse(point, 12, 12)
        self.label(
            130,
            1910,
            1840,
            78,
            self.t(
                "Enlarged views at the same scale. Open circle = start. Filled circle = end.",
                "同尺度放大图。空心圆为起点，实心圆为终点。",
            ),
            36,
            self.ink,
            True,
        )
        self.label(
            130,
            2020,
            1840,
            78,
            self.t(
                "Solid grid lines mark whole cells. Dotted lines mark half cells. Follow the coordinates above.",
                "实线为整格网格，点线为半格。按上表的全图坐标落针。",
            ),
            32,
            self.muted,
        )

    def tile_id(self, col, row):
        letters = ""
        index = row + 1
        while index:
            index, i = divmod(index - 1, 26)
            letters = chr(65 + i) + letters
        return f"{letters}{col + 1}"

    def tile(self, col, row, o, n, layer="main", code=None):
        sheet = self.panels[col, row]
        x0, x1 = self.xs[col]
        y0, y1 = self.ys[row]
        if layer == "details":
            self.detail_page(n, col, row, code)
            return
        title = {
            "main": self.t("CHART", "分图"),
            "base": self.t("BASE", "底针"),
            "back": self.t("BACKSTITCH", "回针"),
            "knot": self.t("KNOT", "法式结"),
        }[layer]
        if code:
            title += f"    DMC {code}  /  {self.count_label(code, layer)}"
        self.page(n, title)
        self.label(
            130,
            211,
            660,
            76,
            f"{self.tile_id(col, row)}   /   {len(self.xs)} × {len(self.ys)}",
            44,
            self.ink,
            True,
        )
        extent = self.t(
            f"COL   {x0 + 1}-{x1}       ROW   {y0 + 1}-{y1}",
            f"列   {x0 + 1}-{x1}       行   {y0 + 1}-{y1}",
        )
        self.label(805, 211, 1160, 76, extent, 36, self.ink, True, RIGHT)
        w, h = 40 * (x1 - x0), 40 * (y1 - y0)
        p = self.p
        p.save()
        p.translate((2100 - w) / 2, 360)
        # Solid fills can obscure the gray underlay. Keep a margin marker.
        if row:
            self.fill(-9, 0, 6, 40 * o, self.accent)
            self.fill(0, 0, w, 40 * o, "#e2e2e2")
        if col:
            self.fill(0, -9, 40 * o, 6, self.accent)
            self.fill(0, 0, 40 * o, h, "#e2e2e2")
        cells = sheet.cells if layer in ("base", "main") else ()
        for x, y, m, c in cells:
            posx, posy = 40 * (x - x0), 40 * (y - y0)
            color = QColor(self.pal[c]["hex"])
            fg = "#121212"
            if not self.bw:
                if color.lightnessF() < 0.48:
                    fg = "#ffffff"
                if m == 15:
                    self.fill(posx, posy, 40, 40, color)
                else:
                    for bit, (a, b) in CORNERS.items():
                        if bit & m:
                            self.fill(posx + a * 20, posy + b * 20, 20, 20, color)
            if m == 15:
                self.glyph(c, posx + 20, posy + 20, 32, fg)
            else:
                for bit, (a, b) in CORNERS.items():
                    if bit & m:
                        self.glyph(c, posx + a * 20 + 10, posy + b * 20 + 10, 19, fg)
        for vert, lo, hi in ((True, x0, x1), (False, y0, y1)):
            for k in range(lo, hi + 1):
                v = 40 * (k - lo)
                thick = k % 10 == 0 or k in (lo, hi)
                line_col = "#434343" if thick else "#9d9d9d"
                self.line(
                    v if vert else 0,
                    0 if vert else v,
                    v if vert else w,
                    h if vert else v,
                    line_col,
                    2.7 if thick else 1,
                )
                if k % 10 == 0:
                    for pos in [-40, h + 40] if vert else [-55, w + 55]:
                        self.label(
                            (v if vert else pos) - 51,
                            (pos if vert else v) - 21,
                            102,
                            42,
                            str(k),
                            25,
                            self.muted,
                            True,
                            MID,
                        )
        if o:
            for incoming, outer in ((col, True), (row, False)):
                if incoming:
                    a = o * 40
                    self.line(
                        a if outer else 0,
                        0 if outer else a,
                        a if outer else w,
                        h if outer else a,
                        self.accent,
                        3,
                        Qt.PenStyle.DashLine,
                    )
        p.setClipRect(QRectF(-10, -10, w + 20, h + 20))
        ends = set()
        if layer in ("main", "back"):
            for x, y, u, v, c in sheet.lines:
                if code and c != code:
                    continue
                a, b = (x - 2 * x0) * 20, (y - 2 * y0) * 20
                i, j = (u - 2 * x0) * 20, (v - 2 * y0) * 20
                style = SOLID if layer == "back" else LINES[self.line_ids.index(c)]
                self.line(a, b, i, j, "#ffffff", 7)
                self.line(a, b, i, j, self.back_ink(c), 4, style)
                if layer == "back":
                    ends.update(((a, b), (i, j)))
        for a, b in sorted(ends):
            if 0 <= a <= w and 0 <= b <= h:
                p.setPen(QPen(QColor("#ffffff"), 1.6))
                p.setBrush(QColor(self.back_ink(code)))
                p.drawEllipse(QPointF(a, b), 6, 6)
        if layer in ("main", "knot"):
            for x, y, c in sheet.knots:
                if code and c != code:
                    continue
                u, v = (x - 2 * x0) * 20, (y - 2 * y0) * 20
                p.setPen(QPen(QColor("#111111"), 2.5))
                if layer == "knot":
                    p.setBrush(QColor("#ffffff"))
                    p.drawEllipse(QPointF(u, v), 8, 8)
                    p.setBrush(QColor("#111111"))
                    p.drawEllipse(QPointF(u, v), 2, 2)
                else:
                    p.setBrush(QColor("#ffffff" if self.bw else self.pal[c]["hex"]))
                    p.drawEllipse(QPointF(u, v), 16, 16)
                    self.glyph(
                        c,
                        u,
                        v,
                        22,
                        "#181818"
                        if self.bw or QColor(self.pal[c]["hex"]).lightnessF() > 0.48
                        else "#ffffff",
                    )
        if layer == "main":
            for (x, y), ref in sheet.marks.items():
                a, b = (x - x0) * 40, (y - y0) * 40
                self.fill(a + 1, b + 1, 38, 38, self.ink)
                self.label(a, b, 40, 40, ref, 21, "#ffffff", True, MID)
        p.restore()
        note = self.t(
            f"Overlap {o} cells. Count grid lines from zero.",
            f"接图重叠 {o} 格，网格线从 0 起算。",
        )
        if layer == "back":
            note += self.t(
                "  Dots mark endpoints. Follow the DMC number.",
                "  圆点为真实端点。浅色线已加深，按 DMC 色号绣制。",
            )
        elif layer == "knot":
            coords = [f"({x / 2:g}, {y / 2:g})" for x, y, c in sheet.knots if c == code]
            if len(coords) <= 3:
                note = (
                    self.t(
                        "Grid lines from 0. Stitch shared knots once.",
                        "网格线从 0 起算，重叠处只绣一次。",
                    )
                    + "   "
                    + "   ".join(coords)
                )
            else:
                note += self.t(
                    "  One knot at each ring. Work shared knots once.",
                    "  每个圆心绣一颗法式结，重叠处只绣一次。",
                )
        elif sheet.marks:
            note += self.t(
                "  See E references in the stitch details.",
                "  特殊格以分层附件的 E 编号明细为准。",
            )
        if layer in ("main", "back") and self.pair_pages:
            refs = {
                self.pair_pages[tuple(line)]
                for line in sheet.lines
                if (not code or line[-1] == code) and tuple(line) in self.pair_pages
            }
            if refs:
                pages = str(min(refs)) if len(refs) == 1 else f"{min(refs)}-{max(refs)}"
                note += self.t(
                    f"  Pairs p. {pages} (Layers)",
                    f"  重叠回针见分层附件第 {pages} 页。",
                )
        self.label(130, 2660, 1380, 58, note, 28, self.muted)
        if layer == "main" and (col, row) in self.ranges:
            first, last = self.ranges[col, row]
            self.label(
                1510,
                2660,
                460,
                58,
                self.t(f"Layers  {first}-{last}", f"分层附件  {first}-{last} 页"),
                30,
                self.accent,
                True,
                RIGHT,
            )
        elif layer != "main":
            self.label(
                1510, 2660, 460, 58, self.d["title"][:25], 26, self.muted, False, RIGHT
            )

    def write(self, path, o, layers=False):
        target = QSaveFile(str(path))
        if not target.open(QIODevice.OpenModeFlag.WriteOnly):
            raise OSError(f"Cannot open PDF {path.name}: {target.errorString()}")
        self.writer = QPdfWriter(target)
        self.writer.setResolution(254)
        self.writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        self.writer.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Unit.Millimeter)
        self.writer.setTitle(self.d["title"] or "Cross Stitch Workflow")
        self.writer.setCreator("Cross Stitch Workflow")
        self.p = QPainter(self.writer)
        if not self.p.isActive():
            raise OSError("Cannot write chart")
        try:
            self.p.setRenderHint(QPainter.RenderHint.Antialiasing)
            self.p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            if layers:
                self.total = len(self.layers) + math.ceil(len(self.pair_rows) / ROWS)
                for n, (col, row, kind, code) in enumerate(self.layers, 1):
                    self.tile(col, row, o, n, kind, code)
                for start in range(0, len(self.pair_rows), ROWS):
                    self.pair_page(
                        len(self.layers) + 1 + start // ROWS,
                        self.pair_rows[start : start + ROWS],
                    )
            else:
                self.cover()
                for k in range(self.key_pages):
                    self.key(k)
                for n, (col, row) in enumerate(self.panels, 2 + self.key_pages):
                    self.tile(col, row, o, n)
        finally:
            finished = self.p.end()
            # Release the writer before asking the device to commit its trailer.
            del self.p, self.writer
        if not finished or not target.commit():
            raise OSError(f"Cannot finish PDF {path.name}: {target.errorString()}")


def charts(a, d, material, image, directory):
    plan = tile_plan(d, a.tiles, a.overlap)
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    app = QGuiApplication.instance() or QGuiApplication(["cross-stitch"])
    for kind in ("color", "bw") if a.pdf == "both" else [a.pdf]:
        chart = Chart(d, material, image, plan, a.lang == "zh-CN", kind == "bw")
        stem = a.kxs.stem + "-" + kind
        chart.write(directory / (stem + ".pdf"), a.overlap)
        if chart.layers:
            chart.write(directory / (stem + "-layers.pdf"), a.overlap, layers=True)
        del chart
    del app
