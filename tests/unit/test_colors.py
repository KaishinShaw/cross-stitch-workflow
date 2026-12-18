from PIL import Image

from tests.integration.test_cli import Workspace


class Colors(Workspace):
    def test_ciede(self):
        from cross_stitch import cli

        self.assertTrue(hasattr(cli, "colors"), "missing perceptual matching")
        self.assertAlmostEqual(
            cli.colors.delta((50, 2.6772, -79.7751), (50, 0, -82.7485)),
            2.0425,
            places=4,
        )

    def test_paper_is_optional_and_dark_ink_survives(self):
        pic = Image.new("RGB", (4, 2), (248, 245, 241))
        pic.putpixel((0, 0), (10, 10, 10))
        pic.save(self.img)
        for preset, n in [([], 8), (["--preset", "ink-wash"], 1)]:
            self.run_cli(
                "create",
                self.img,
                *preset,
                "--palette",
                "310,B5200",
                "--ct",
                "16",
                "--output",
                self.file,
            )
            data = self.inspect()
            self.assertEqual(data["ct"], 16)
            self.assertEqual(len(data["stitches"]), n)
            self.assertEqual(data["stitches"][0][3], "310")

    def test_prepare_and_auto_limit(self):
        image = Image.new("RGBA", (4, 1))
        image.putdata(
            [(250, 250, 250, 255), (0, 0, 0, 255), (9, 9, 9, 255), (0, 0, 0, 0)]
        )
        image.save(self.img)
        target = self.path / "converted.png"
        self.run_cli(
            "prepare", self.img, "--colors", "2", "--width", "4", "--output", target
        )
        with Image.open(target) as p:
            self.assertEqual(p.size, (4, 1))
            self.assertEqual(p.getpixel((3, 0))[3], 0)
            self.assertEqual(len(p.getcolors()), 3)
        self.run_cli("create", target, "--exact-palette", "--output", self.file)
        self.assertEqual(len(self.inspect()["palette"]), 2)

    def test_no_silent_resize_or_invalid_codes(self):
        Image.new("RGB", (2, 2)).save(self.img)
        for flags, msg in [
            (["--exact-palette", "--width", "8"], "resize"),
            (["--palette", "310,unknown"], "unknown"),
            (["--colors", "0"], "colors"),
        ]:
            self.assertIn(
                msg,
                self.run_cli(
                    "create", self.img, *flags, "--output", self.file, ok=False
                ),
            )
