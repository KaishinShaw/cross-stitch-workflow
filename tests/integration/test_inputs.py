import json
import struct
import zlib

from PIL import Image

from tests.integration.test_cli import Workspace


class Inputs(Workspace):
    def test_high_depth_png_is_never_silently_reduced(self):
        def chunk(tag, data):
            return (
                struct.pack(">I", len(data))
                + tag
                + data
                + struct.pack(">I", zlib.crc32(tag + data))
            )

        for kind, values in (
            (0, [0, 255, 32768, 65535]),
            (6, [0, 0, 0, 1, 65535, 65535, 65535, 65534]),
        ):
            width = len(values) if kind == 0 else 2
            header = struct.pack(">IIBBBBB", width, 1, 16, kind, 0, 0, 0)
            row = b"\x00" + struct.pack(">" + str(len(values)) + "H", *values)
            self.img.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + chunk(b"IHDR", header)
                + chunk(b"IDAT", zlib.compress(row))
                + chunk(b"IEND", b"")
            )
            for verb, opts in (("prepare", []), ("create", ["--exact-palette"])):
                with self.subTest(kind=kind, verb=verb):
                    error = self.run_cli(
                        verb, self.img, *opts, "--output", self.file, ok=False
                    )
                    self.assertIn("16", error)
                    self.assertFalse(self.file.exists())

    def test_resampling_cannot_revive_transparent_pixels(self):
        im = Image.new("RGBA", (4, 1))
        im.putdata([(0, 0, 0, n) for n in (0, 127, 127, 0)])
        im.save(self.img)
        self.run_cli(
            "create", self.img, "--width", "8", "--output", self.file, ok=False
        )
        im.putdata([(0, 0, 0, n) for n in (0, 128, 128, 0)])
        im.save(self.img)
        self.run_cli("create", self.img, "--width", "8", "--output", self.file)
        self.assertEqual(
            self.inspect()["stitches"],
            [
                [3, 0, 15, "310"],
                [4, 0, 15, "310"],
                [3, 1, 15, "310"],
                [4, 1, 15, "310"],
            ],
        )

    def test_cleanup_cannot_leave_an_empty_chart(self):
        im = Image.new("RGB", (3, 3), "white")
        im.putpixel((1, 1), (0, 0, 0))
        im.save(self.img)
        for verb in ("create", "prepare"):
            with self.subTest(verb=verb):
                err = self.run_cli(
                    verb,
                    self.img,
                    "--preset",
                    "ink-wash",
                    "--output",
                    self.file,
                    ok=False,
                )
                self.assertIn("empty", err)
                self.assertFalse(self.file.exists())

    def test_half_must_already_be_single_color_before_simplifying(self):
        im = Image.new("RGB", (2, 2), "black")
        im.putpixel((1, 1), (30, 17, 8))
        im.save(self.img)
        edits = self.path / "edits.json"
        edits.write_text(
            json.dumps(dict(version=1, size=[1, 1], halves=[[0, 0, "/", "310"]]))
        )
        error = self.run_cli(
            "create",
            self.img,
            "--edits",
            edits,
            "--fractionals",
            "--exact-palette",
            "--simplify",
            "--output",
            self.file,
            ok=False,
        )
        self.assertIn("(0, 0)", error)

    def test_bad_edit_keys_and_boolean_dimensions_never_replace_a_master(self):
        Image.new("RGB", (1, 1), "black").save(self.img)
        edits = self.path / "edits.json"
        self.file.write_bytes(b"previous")
        for value, location in [
            ('{"version":true,"size":[1,1]}', "version"),
            ('{"version":1,"size":[true,1]}', "size"),
            (
                '{"version":1,"size":[1,1],"lines":[[0,0,2,2,"310"]],"lines":[]}',
                "lines",
            ),
            (
                '{"version":1,"size":[1,1],"strands":{"310":{"normal":4,"normal":1}}}',
                "strands.310.normal",
            ),
        ]:
            with self.subTest(location=location):
                edits.write_text(value)
                error = self.run_cli(
                    "create",
                    self.img,
                    "--edits",
                    edits,
                    "--output",
                    self.file,
                    ok=False,
                )
                self.assertIn(location, error)
                self.assertEqual(self.file.read_bytes(), b"previous")

    def test_grayscale_tiff_cannot_drop_high_bits(self):
        Image.new("I;16", (1, 1), 32768).save(self.img, format="TIFF")
        error = self.run_cli(
            "create", self.img, "--exact-palette", "--output", self.file, ok=False
        )
        self.assertIn("16", error)
