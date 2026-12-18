import json
from xml.etree import ElementTree as ET

from PIL import Image

from tests.integration.test_cli import Workspace


class Formats(Workspace):
    def setUp(self):
        super().setUp()
        pic = Image.new("RGBA", (10, 2))
        # Full, forward half, backward half, 3/4 with a contrasting quarter, blank.
        for x, y in (
            (0, 0),
            (1, 0),
            (0, 1),
            (1, 1),
            (3, 0),
            (2, 1),
            (4, 0),
            (5, 1),
            (6, 0),
            (7, 0),
            (6, 1),
        ):
            pic.putpixel((x, y), (0, 0, 0, 255))
        pic.putpixel((7, 1), (255, 255, 255, 255))
        pic.save(self.img)
        spec = self.path / "e.json"
        spec.write_text(
            json.dumps(
                dict(
                    version=1,
                    size=[5, 1],
                    lines=[[0, 0, 7, 2, "310"]],
                    knots=[[9, 1, "B5200"]],
                    strands={"310": {"half": 1}, "B5200": {"knot": 1}},
                )
            )
        )
        self.run_cli(
            "create",
            self.img,
            "--edits",
            spec,
            "--fractionals",
            "--exact-palette",
            "--title",
            "Ink & chalk",
            "--output",
            self.file,
        )
        self.out = self.path / "export"

    def test_oxs_uses_embroidery_coordinates(self):
        self.run_cli("export", self.file, "--oxs", "--out", self.out)
        oxs = self.out / "sample.oxs"
        chart = ET.parse(oxs)
        self.assertEqual(chart.find("properties").get("charttitle"), "Ink & chalk")
        self.assertEqual(chart.find("palette/palette_item").get("index"), "0")
        self.assertEqual(len(chart.findall("fullstitches/stitch")), 1)
        self.assertEqual(chart.find("backstitches/backstitch").get("x2"), "3.5")
        observed = [
            (
                r.get("objecttype"),
                float(r.get("x1")),
                float(r.get("y1")),
                r.get("direction"),
                r.get("petit"),
                r.get("palindex"),
            )
            for r in chart.findall(".//object")
        ]
        self.assertCountEqual(
            observed,
            [
                ("tent", 1, 0, "2", None, "1"),
                ("tent", 2, 0, "1", None, "1"),
                ("tent", 3, 0, "2", None, "1"),
                ("quarter", 3, 0, None, "false", "1"),
                ("quarter", 3.5, 0.5, None, "false", "2"),
                ("knot", 4.5, 0.5, None, None, "2"),
            ],
        )
        self.run_cli("inspect", self.file, "--compare-oxs", oxs)
        chart.find(".//object[@objecttype='tent']").set("direction", "1")
        chart.write(oxs)
        err = self.run_cli("inspect", self.file, "--compare-oxs", oxs, ok=False)
        self.assertIn("mismatch", err)

    def test_invalid_mini_full_stitch(self):
        from cross_stitch import cli

        self.assertTrue(hasattr(cli, "validate_pattern"))
        data = self.inspect()
        data["stitches"][0][2] = 129
        with self.assertRaisesRegex(ValueError, "0, 0"):
            cli.validate_pattern(data)
