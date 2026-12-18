import json

from PIL import Image

from tests.integration.test_cli import Workspace


class Guard(Workspace):
    def test_do_not_replace_input(self):
        Image.new("RGB", (4, 4)).save(self.img)
        before = self.img.read_bytes()
        self.run_cli("create", self.img, "--output", self.img, ok=False)
        self.assertEqual(self.img.read_bytes(), before)

    def test_no_duplicate_nodes_or_zero_size(self):
        Image.new("RGB", (8, 8)).save(self.img)
        edits = self.path / "edits.json"
        edits.write_text(
            json.dumps(
                dict(version=1, size=[8, 8], knots=[[1, 1, "310"], [1, 1, "310"]])
            )
        )
        self.assertIn(
            "Duplicate",
            self.run_cli(
                "create", self.img, "--edits", edits, "--output", self.file, ok=False
            ),
        )
        self.assertFalse(self.file.exists())

    def test_reject_extra_objects_in_roundtrip(self):
        Image.new("RGB", (1, 1)).save(self.img)
        self.run_cli("create", self.img, "--output", self.file)
        self.run_cli("export", self.file, "--oxs", "--out", self.path / "a")
        path = self.path / "a/sample.oxs"
        path.write_text(
            path.read_text().replace(
                "</chart>",
                '<partstitches><partstitch x="0" y="0" palindex1="1" direction="3"/></partstitches></chart>',
            )
        )
        self.run_cli("inspect", self.file, "--compare-oxs", path, ok=False)
