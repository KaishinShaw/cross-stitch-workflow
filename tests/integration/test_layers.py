import json
import os
import subprocess
from pathlib import Path

from PIL import Image

from tests.integration.test_cli import ROOT, Workspace


def pages(pdf):
    return (
        subprocess.check_output(["pdftotext", "-layout", pdf, "-"], text=True)
        .strip()
        .split("\f")
    )


class Layers(Workspace):
    def export(self, target, tiles="1x1"):
        self.run_cli(
            "export",
            self.file,
            "--pdf",
            "both",
            "--floss",
            "--tiles",
            tiles,
            "--out",
            target,
        )
        return target

    def make(self, image, **edits):
        image.save(self.img)
        f = self.path / "edit.json"
        f.write_text(json.dumps(dict(version=1, size=list(image.size), **edits)))
        self.run_cli(
            "create", self.img, "--exact-palette", "--edits", f, "--output", self.file
        )

    def raster(self, pdf, page, box):
        prefix = self.path / "screen"
        subprocess.run(
            [
                "pdftoppm",
                "-singlefile",
                "-f",
                str(page),
                "-r",
                "254",
                "-png",
                pdf,
                prefix,
            ],
            check=True,
            timeout=12,
        )
        with Image.open(prefix.with_suffix(".png")) as im:
            return im.convert("L").crop(box)

    def test_knot_cannot_hide_base(self):
        self.run_cli(
            "create",
            ROOT / "examples/tiny.ppm",
            "--exact-palette",
            "--edits",
            ROOT / "examples/tiny-edits.json",
            "--output",
            self.file,
        )
        out = self.export(self.path / "layered")
        for mode in ("color", "bw"):
            main = out / f"sample-{mode}.pdf"
            extra = out / f"sample-{mode}-layers.pdf"
            self.assertTrue(extra.exists())
            main_pages = pages(main)
            self.assertEqual(len(main_pages), 3)
            self.assertIn("Layers", main_pages[2])
            layers = pages(extra)
            self.assertEqual(len(layers), 3)
            for p, title in zip(layers, ["BASE", "BACKSTITCH", "KNOT"]):
                self.assertIn(title, p)
                self.assertIn("A1", p)
            self.assertIn("310", layers[1])
            self.assertIn("2 strands", layers[1])
            self.assertIn("B5200", layers[2])
            self.assertIn("1 strand", layers[2])
        # Compare against a clean chart of the same base, without overlays.
        self.make(Image.open(ROOT / "examples/tiny.ppm"), halves=[[0, 2, "/", "B5200"]])
        plain = self.export(self.path / "plain")
        self.assertFalse(list(plain.glob("*layers*")))
        box = (1073, 483, 1106, 516)
        ref = self.raster(plain / "sample-bw.pdf", 3, box)
        self.assertLess(ref.getextrema()[0], 80)
        self.assertEqual(ref.tobytes(), self.raster(extra, 1, box).tobytes())
        self.assertNotEqual(ref.tobytes(), self.raster(main, 3, box).tobytes())

    def test_short_white_line_and_sparse_pages(self):
        # A white half-cell line on blank cloth. Only the left panel needs layers.
        im = Image.new("RGBA", (80, 16))
        im.putpixel((0, 0), (0, 0, 0, 255))
        self.make(im, lines=[[4, 5, 5, 5, "B5200"], [8, 5, 9, 5, "310"]])
        out = self.export(self.path / "out", "2x1")
        for mode in ("color", "bw"):
            pdf = out / f"sample-{mode}-layers.pdf"
            self.assertTrue(pdf.exists())
            text = pages(pdf)
            self.assertEqual(len(text), 3)
            self.assertTrue(all("A1" in p and "A2" not in p for p in text))
            self.assertIn("B5200", text[1])
            self.assertIn("310", text[2])
            # First tile is 41 columns, starts at x=230, y=360 (in 0.1 mm).
            stroke = self.raster(pdf, 2, (315, 455, 326, 466))
            self.assertLess(stroke.getextrema()[0], 120)
            self.assertGreater(
                self.raster(pdf, 3, (315, 455, 326, 466)).getextrema()[0], 200
            )
            self.assertIn("<0.01", pages(out / f"sample-{mode}.pdf")[1])

    def test_gui_distinct_quarters_retain_separate_instructions(self):
        im = Image.new("RGBA", (2, 2))
        im.putpixel((0, 0), (0, 0, 0, 255))
        im.putpixel((1, 1), (255, 255, 255, 255))
        im.save(self.img)
        self.run_cli(
            "create",
            self.img,
            "--fractionals",
            "--exact-palette",
            "--output",
            self.file,
        )
        new = self.path / "exchanged.kxs"
        subprocess.run(
            [
                Path(os.environ["CSW_READER"]).with_name("stock-edit"),
                self.file,
                new,
                "replace",
                "B5200",
                "310",
                "clear",
            ],
            check=True,
            timeout=12,
            env=self.env,
        )
        self.file = new
        self.assertCountEqual(
            self.inspect()["stitches"], [[0, 0, 1, "310"], [0, 0, 8, "310"]]
        )
        out = self.export(self.path / "out")
        for mode in ("color", "bw"):
            main = pages(out / f"exchanged-{mode}.pdf")
            self.assertIn("E1", main[2])
            key = pages(out / f"exchanged-{mode}-layers.pdf")
            self.assertEqual(len(key), 2)
            for token in ["E1", "310", "1/4 TL", "1/4 BR", "2 strands"]:
                self.assertIn(token, key[-1])
        self.assertEqual(
            json.loads((out / "exchanged-floss.json").read_text())["colors"][0][
                "counts"
            ],
            {"quarter": 2},
        )

    def test_crossing_not_bounding_box(self):
        im = Image.new("RGBA", (80, 100))
        im.putpixel((0, 0), (0, 0, 0, 255))
        self.make(im, lines=[[0, 20, 158, 130, "310"]])
        out = self.export(self.path / "out", "2x2")
        for mode in ("color", "bw"):
            pdf = out / f"sample-{mode}-layers.pdf"
            self.assertTrue(pdf.exists())
            text = pages(pdf)
            self.assertEqual(len(text), 6)
            self.assertEqual(
                [next(t for t in ("A1", "A2", "B1", "B2") if t in p) for p in text],
                ["A1", "A1", "A2", "A2", "B2", "B2"],
            )

    def test_shared_knots_show_absolute_grid_coordinates(self):
        im = Image.new("RGBA", (80, 16))
        im.putpixel((0, 0), (0, 0, 0, 255))
        self.make(im, knots=[[80, 11, "B5200"]])
        out = self.export(self.path / "knots", "2x1")
        text = pages(out / "sample-bw-layers.pdf")
        self.assertEqual(len(text), 4)
        for i in (1, 3):
            self.assertIn("(40, 5.5)", text[i])
        floss = json.loads((out / "sample-floss.json").read_text())
        self.assertEqual(floss["colors"][1]["counts"], {"knot": 1})

    def test_details_keep_one_cell_on_one_sheet(self):
        from cross_stitch.layers import panel

        # Nineteen records, then two more belonging to the last cell.
        cells = [[x, 0, m, "310"] for x in range(8) for m in [2, 4]]
        cells += [[8, 0, m, "310"] for m in [1, 2, 4]]
        cells += [[9, 0, m, "310"] for m in [1, 8]]
        p = panel(dict(stitches=cells, lines=[], knots=[]), (0, 10), (0, 1))
        self.assertEqual([len(v) for k, v in p.sheets() if k == "details"], [19, 2])

    def test_overlaps_append_unique_pairs_after_existing_sheets(self):
        image = Image.new("RGB", (80, 12), "white")
        self.make(
            image,
            lines=[[70, 9, 80, 9, "310"], [85, 9, 79, 9, "310"], [42, 9, 70, 9, "310"]],
            strands={"310": {"back": 2}},
        )
        out = self.export(self.path / "paired", "2x1")
        for mode in ("color", "bw"):
            main = pages(out / f"sample-{mode}.pdf")
            layers = pages(out / f"sample-{mode}-layers.pdf")
            self.assertEqual(len(main), 4)
            self.assertEqual(len(layers), 5)
            self.assertIn("BASE", layers[0])
            self.assertIn("BACKSTITCH", layers[1])
            self.assertIn("BASE", layers[2])
            self.assertIn("BACKSTITCH", layers[3])
            for text in (main[2], main[3], layers[1], layers[3]):
                self.assertIn("Pairs p. 5", " ".join(text.split()))
            details = " ".join(layers[4].split())
            self.assertNotIn("4 mm per cell", details)
            self.assertIn("L1 DMC 310 (35, 4.5) (40, 4.5) 2 strands", details)
            self.assertIn("L2 DMC 310 (42.5, 4.5) (39.5, 4.5) 2 strands", details)
            self.assertNotIn("L3", details)
            self.assertNotIn("(21, 4.5)", details)
            # Verify table ink at the first record and a blank, unused third row.
            extra = out / f"sample-{mode}-layers.pdf"
            self.assertLess(
                self.raster(extra, 5, (155, 542, 340, 630)).getextrema()[0], 125
            )
            self.assertGreater(
                self.raster(extra, 5, (155, 748, 340, 825)).getextrema()[0], 200
            )
        mat = json.loads((out / "sample-floss.json").read_text())
        self.assertEqual(mat["colors"][1]["counts"], {"back": 3})

    def test_shared_ends_and_crossings_are_not_repeated_segments(self):
        self.make(
            Image.new("RGB", (10, 10), "white"),
            lines=[
                [0, 0, 5, 5, "310"],
                [5, 5, 10, 10, "310"],
                [10, 0, 0, 10, "310"],
                [0, 0, 8, 8, "01"],
                [0, 10, 8, 18, "310"],
                [14, 1, 14, 14, "310"],
                [14, 20, 14, 14, "310"],
            ],
        )
        out = self.export(self.path / "no-pairs")
        self.assertEqual(len(pages(out / "sample-bw-layers.pdf")), 3)

    def test_reversed_vertical_and_diagonal_pairs_paginate_once(self):
        lines = [[0, 0, 10, 10, "310"], [12, 12, 9, 9, "310"]]
        for x in range(1, 11):
            lines.extend([[x, 0, x, 8, "310"], [x, 12, x, 1, "310"]])
        self.make(Image.new("RGB", (10, 10), "white"), lines=lines)
        out = self.export(self.path / "many-pairs")
        sheets = pages(out / "sample-bw-layers.pdf")
        self.assertEqual(len(sheets), 4)
        self.assertIn("L20", sheets[2])
        self.assertNotIn("L21", sheets[2])
        self.assertIn("L22", sheets[3])
        self.assertIn("Pairs p. 3-4", " ".join(sheets[1].split()))

    def test_full_color_repeat_has_a_margin_marker(self):
        self.make(Image.new("RGB", (80, 4), (0, 0, 0)))
        main = self.export(self.path / "repeat", "2x1") / "sample-color.pdf"
        # The second grid starts at (210,360), with three repeated 40-unit cells.
        for x, marked in [(260, True), (375, False)]:
            box = (x, 352, x + 10, 356)
            minimum = self.raster(main, 4, box).getextrema()[0]
            self.assertEqual(minimum < 150, marked)

    def test_pair_diagram_preserves_each_direction_on_one_scale(self):
        self.make(
            Image.new("RGB", (12, 6), "white"),
            lines=[[2, 5, 12, 5, "310"], [17, 5, 11, 5, "310"]],
        )
        page = self.export(self.path / "zoom") / "sample-bw-layers.pdf"
        # Span 15 half cells, centered at 9.5. Left segment runs from
        # x=205 to 705, right segment from 1895 back to 1595.
        for x, visible in [(305, True), (845, False), (1305, False), (1795, True)]:
            crop = self.raster(page, 3, (x, 1387, x + 10, 1393))
            self.assertEqual(crop.getextrema()[0] < 115, visible)
