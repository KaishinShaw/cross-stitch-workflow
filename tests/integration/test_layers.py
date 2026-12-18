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
