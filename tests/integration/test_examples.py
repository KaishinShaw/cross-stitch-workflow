import subprocess

from PIL import Image

from tests.integration.test_cli import ROOT, Workspace


class Artwork(Workspace):
    def test_public_flower_build(self):
        source = ROOT / "examples/poppies.py"
        subprocess.run(["python3", source], cwd=self.path, check=True)
        self.run_cli(
            "create",
            self.path / "poppies.png",
            "--palette",
            "500,501,503,902,304,350,352,353,728,3822",
            "--preset",
            "ink-wash",
            "--fractionals",
            "--edits",
            self.path / "poppies.json",
            "--output",
            self.file,
        )
        data = self.inspect()
        self.assertEqual((data["width"], data["height"]), (80, 104))
        self.assertTrue(data["lines"] and data["knots"])
        for x, y, u, v, code in data["lines"]:
            if code == "500":
                self.assertGreater(
                    ((u - 119) / 28) ** 2 + ((v - 114) / 23) ** 2,
                    0.80,
                    "Green stem crosses the small flower",
                )
        self.assertTrue(any(s[2:] == [6, "503"] for s in data["stitches"]))
        self.assertLess(len(data["stitches"]), 80 * 104)
        self.run_cli(
            "export", self.file, "--oxs", "--floss", "--out", self.path / "charts"
        )
        self.run_cli(
            "inspect", self.file, "--compare-oxs", self.path / "charts/sample.oxs"
        )

    def test_locale_and_symbol_capacity(self):
        from cross_stitch.cli import palette

        values = list(palette().values())
        im = Image.new("RGB", (140, 1))
        im.putdata(values[:140])
        im.save(self.img)
        patterns = []
        for lc in ["C", "C.UTF-8"]:
            self.env["LC_ALL"] = lc
            self.run_cli("create", self.img, "--exact-palette", "--output", self.file)
            patterns.append(self.inspect())
        self.assertEqual(*patterns)
        self.assertEqual(len({f["symbol"] for f in patterns[0]["palette"]}), 140)
        im = Image.new("RGB", (141, 1))
        im.putdata(values[:141])
        im.save(self.img)
        self.assertIn(
            "capacity",
            self.run_cli(
                "create", self.img, "--exact-palette", "--output", self.file, ok=False
            ),
        )
