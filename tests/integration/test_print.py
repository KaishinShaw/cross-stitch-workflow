import csv
import json
import subprocess

from PIL import Image

from tests.integration.test_cli import Workspace


class Print(Workspace):
    def setUp(self):
        super().setUp()
        im = Image.new("RGBA", (120, 160))
        for p in [(39, 52), (40, 53), (119, 159)]:
            im.putpixel(p, (0, 0, 0, 255))
        im.save(self.img)
        self.out = self.path / "out"
        edit = self.path / "params.json"
        edit.write_text(
            json.dumps(
                {
                    "version": 1,
                    "size": [120, 160],
                    "lines": [[0, 107, 240, 107, "3371"]],
                    "halves": [[80, 106, "/", "310"]],
                    "knots": [[79, 105, "B5200"]],
                    "strands": {"310": {"half": 1}, "B5200": {"knot": 1}},
                }
            )
        )
        self.run_cli(
            "create",
            self.img,
            "--exact-palette",
            "--edits",
            edit,
            "--output",
            self.file,
        )

    def test_two_charts(self):
        self.run_cli(
            "export",
            self.file,
            "--pdf",
            "both",
            "--paper",
            "A4",
            "--tiles",
            "3x3",
            "--overlap",
            "3",
            "--lang",
            "zh-CN",
            "--out",
            self.out,
        )
        for kind in ["color", "bw"]:
            path = self.out / f"sample-{kind}.pdf"
            info = subprocess.check_output(["pdfinfo", path], text=True)
            self.assertRegex(info, r"Pages:\s+11\b")
            self.assertIn("A4", info)
            text = subprocess.check_output(
                ["pdftotext", "-layout", path, "-"], text=True
            )
            self.assertIn("310", text)
            self.assertIn("3371", text)
            cover, key = text.split("\f")[:2]
            self.assertIn("B5200", key)
            self.assertIn("21.8", cover)
            self.assertIn("29.0", cover)
            for token in ["1-42", "40-81", "79-120", "1-55", "53-108", "106-160"]:
                self.assertIn(token, text)
            # Cross-page line should leave ink inside the first panel.
            prefix = self.path / "raster"
            subprocess.run(
                [
                    "pdftoppm",
                    "-f",
                    "3",
                    "-singlefile",
                    "-r",
                    "127",
                    "-png",
                    path,
                    prefix,
                ],
                check=True,
            )
            with Image.open(prefix.with_suffix(".png")) as page:
                self.assertGreater(page.width, 1000)
                self.assertLess(
                    page.convert("L").crop((250, 1247, 550, 1254)).getextrema()[0], 100
                )

    def test_shopping_once(self):
        self.run_cli("export", self.file, "--floss", "--preview", "--out", self.out)
        data = json.loads((self.out / "sample-floss.json").read_text())
        with (self.out / "sample-floss.csv").open() as src:
            self.assertEqual(len(list(csv.DictReader(src))), 3)
        colors = {c["code"]: c for c in data["colors"]}
        self.assertEqual(colors["310"]["counts"], {"full": 2, "half": 1})
        self.assertEqual(colors["310"]["strands"]["half"], 1)
        self.assertEqual(colors["310"]["skeins"], 1)
        self.assertAlmostEqual(colors["310"]["meters"], 0.0473, places=4)
        self.assertEqual(colors["3371"]["counts"], {"back": 1})
        self.assertEqual(colors["B5200"]["counts"], {"knot": 1})
        with Image.open(self.out / "sample.png") as im:
            self.assertEqual(im.size, (1440, 1920))
            self.assertLess(
                im.crop((470, 628, 486, 648)).convert("L").getextrema()[0], 90
            )

    def test_symbol_and_tile_breaks(self):
        data = self.inspect()
        self.assertIn("path", data["palette"][0])
        from cross_stitch.printing import spans

        self.assertEqual(spans(120, 3, 3), [(0, 42), (39, 81), (78, 120)])
        self.assertEqual(spans(160, 3, 3), [(0, 55), (52, 108), (105, 160)])

    def test_failure_rolls_back_oxs(self):
        err = self.run_cli(
            "export",
            self.file,
            "--oxs",
            "--pdf",
            "bw",
            "--tiles",
            "1x1",
            "--out",
            self.out,
            ok=False,
        )
        self.assertIn("fit", err)
        self.assertFalse(self.out.exists())
