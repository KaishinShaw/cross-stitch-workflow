import json
import os
import subprocess
from pathlib import Path
from xml.etree import ElementTree as ET

from tests.integration.test_cli import ROOT, Workspace


class Edits(Workspace):
    def setUp(self):
        super().setUp()
        self.run_cli(
            "create",
            ROOT / "examples/tiny.ppm",
            "--exact-palette",
            "--edits",
            ROOT / "examples/tiny-edits.json",
            "--output",
            self.file,
        )
        self.edited = self.path / "edited.kxs"

    def edit(self, *args):
        subprocess.run(
            [
                Path(os.environ["CSW_READER"]).with_name("stock-edit"),
                self.file,
                self.edited,
                *args,
            ],
            cwd=self.path,
            env=self.env,
            check=True,
            timeout=10,
        )

    def test_metric_reversible(self):
        for cm, ct in [("5.5", 14), ("6.3", 16), ("7.1", 18)]:
            with self.subTest(cm=cm):
                self.edit("metric", cm, cm)
                res = self.run_cli("inspect", self.edited, "--json")
                data = json.loads(res)
                self.assertEqual(data["ct"], ct)
                self.assertEqual(data["source_per_cm"], float(cm))
                target = self.path / cm
                self.run_cli("export", self.edited, "--oxs", "--floss", "--out", target)
                prop = ET.parse(target / "edited.oxs").find("properties")
                self.assertEqual(prop.get("stitchesperinch"), str(ct))
                self.assertEqual(
                    json.loads((target / "edited-floss.json").read_text())["ct"], ct
                )

    def test_metric_non_reversible(self):
        for cm in ["5.4", "5.51", "16.0", "0.0", "101.0"]:
            self.edit("metric", cm, cm)
            error = self.run_cli("inspect", self.edited, ok=False)
            self.assertIn("/cm", error)
            self.assertIn("CT", error)
        self.edit("metric", "5.5", "6.3")
        self.assertIn("unequal", self.run_cli("inspect", self.edited, ok=False))
