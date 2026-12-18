import json

from PIL import Image

from tests.integration.test_cli import Workspace


class Fractionals(Workspace):
    def make(self, image, edits=None, ok=True, opts=()):
        image.save(self.img)
        extra = []
        if edits is not None:
            path = self.path / "edits.json"
            path.write_text(json.dumps(edits))
            extra = ["--edits", path]
        result = self.run_cli(
            "create",
            self.img,
            "--fractionals",
            "--exact-palette",
            "--output",
            self.file,
            *extra,
            *opts,
            ok=ok,
        )
        return self.inspect() if ok else result

    def test_all_masks(self):
        im = Image.new("RGBA", (32, 2))
        for m in range(16):
            for b, dx, dy in [(1, 0, 0), (2, 1, 0), (4, 0, 1), (8, 1, 1)]:
                if m & b:
                    im.putpixel((2 * m + dx, dy), (0, 0, 0, 255))
        data = self.make(im)
        self.assertEqual((data["width"], data["height"]), (16, 1))
        expected = [
            [],
            [1],
            [2],
            [1, 2],
            [4],
            [1, 4],
            [6],
            [7],
            [8],
            [9],
            [2, 8],
            [11],
            [4, 8],
            [13],
            [14],
            [15],
        ]
        for x, want in enumerate(expected):
            self.assertEqual(sorted(s[2] for s in data["stitches"] if s[0] == x), want)

    def test_four_flosses_and_opposed_halves(self):
        im = Image.new("RGB", (4, 2))
        b, w = (0, 0, 0), (255, 255, 255)
        im.putdata([b, w, b, w, (227, 227, 230), (252, 251, 248), w, b])
        self.assertCountEqual(
            self.make(im)["stitches"],
            [
                [0, 0, 1, "310"],
                [0, 0, 2, "B5200"],
                [0, 0, 4, "01"],
                [0, 0, 8, "Blanc"],
                [1, 0, 6, "B5200"],
                [1, 0, 9, "310"],
            ],
        )

    def test_protection_preserves_detail(self):
        im = Image.new("RGB", (4, 2))
        for x in [0, 2]:
            im.putpixel((x, 0), (30, 17, 8))
        data = self.make(
            im,
            dict(version=1, size=[2, 1], protect=[[0, 0, 2, 2]]),
            opts=["--simplify"],
        )
        self.assertCountEqual(
            data["stitches"], [[0, 0, 1, "3371"], [0, 0, 14, "310"], [1, 0, 15, "310"]]
        )

    def test_edits_and_strands(self):
        edits = dict(
            version=1,
            size=[2, 1],
            halves=[[2, 0, "/", "310"]],
            lines=[[0, 0, 3, 2, "3371"]],
            knots=[[1, 1, "B5200"]],
            strands={"310": {"half": 1}, "3371": {"back": 2}, "B5200": {"knot": 1}},
        )
        data = self.make(Image.new("RGB", (4, 2)), edits)
        self.assertEqual(data["stitches"], [[0, 0, 15, "310"], [1, 0, 6, "310"]])
        for k in ("lines", "knots", "strands"):
            self.assertEqual(data[k], edits[k])
        self.assertIn("310 half=1", data["instructions"])
        self.assertEqual(data["palette"][0]["strands"], 2)
        self.assertEqual(data["palette"][1]["back"], 2)

    def test_invalid_edits_preserve_original(self):
        im = Image.new("RGB", (4, 2))
        self.make(im)
        before = self.file.read_bytes()
        for edit in [
            dict(size=[1, 2]),
            dict(lines=[[0, 0, 5, 0, "310"]]),
            dict(halves=[[1, 0, "/", "310"]]),
            dict(knots=[[1, 1, "fake"]]),
            dict(strands={"310": {"half": 0}}),
            dict(misspelled=[]),
        ]:
            rule = dict(version=1, size=[2, 1])
            rule.update(edit)
            self.make(im, rule, ok=False)
            self.assertEqual(self.file.read_bytes(), before)
