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

    def test_replace_clear_unused(self):
        self.edit("replace", "310", "01", "clear")
        before = self.edited.read_bytes()
        res = self.run_cli("inspect", self.edited, "--json")
        self.assertIn("310", self.stderr)
        d = json.loads(res)
        self.assertEqual(d["strands"], {"B5200": {"half": 1, "knot": 1}})
        self.assertNotIn("310", d["instructions"])
        self.assertEqual(d["lines"], [[1, 3, 10, 10, "01"]])
        self.assertEqual(before, self.edited.read_bytes())

    def test_gui_strands_are_opt_in(self):
        self.edit("strands", "310", "3", "1")
        before = self.edited.read_bytes()
        err = self.run_cli("inspect", self.edited, ok=False)
        for s in ("310", "back", "2", "1", "--use-gui-strands"):
            self.assertIn(s, err)
        out = self.path / "out"
        self.run_cli("export", self.edited, "--floss", "--out", out, ok=False)
        self.assertFalse(out.exists())
        d = json.loads(
            self.run_cli("inspect", self.edited, "--json", "--use-gui-strands")
        )
        self.assertEqual(d["strands"]["310"]["back"], 1)
        self.assertEqual(d["strands"]["B5200"], {"half": 1, "knot": 1})
        self.run_cli(
            "export", self.edited, "--use-gui-strands", "--floss", "--oxs", "--out", out
        )
        info = ET.parse(out / "edited.oxs").find("properties").get("instructions")
        self.assertIn("310 back=1", info)
        self.assertNotIn("310 back=2", info)
        rows = {
            f["code"]: f["strands"]
            for f in json.loads((out / "edited-floss.json").read_text())["colors"]
        }
        self.assertEqual(rows["310"], {"back": 1, "full": 3})
        self.assertEqual(rows["B5200"], {"full": 2, "half": 1, "knot": 1})
        self.assertEqual(before, self.edited.read_bytes())

    def test_normal_update_preserves_user_notes(self):
        self.edit(
            "metadata", '{"310":{"back":2},"B5200":{"normal":2,"half":1,"knot":1}}'
        )
        self.edited.replace(self.file)
        self.edit("notes", "User notes\nCSW/1\nB5200 normal=2\nKeep this line")
        self.edited.replace(self.file)
        self.edit("strands", "B5200", "3", "1")
        self.assertIn("normal", self.run_cli("inspect", self.edited, ok=False))
        d = json.loads(
            self.run_cli("inspect", self.edited, "--json", "--use-gui-strands")
        )
        self.assertEqual(d["strands"]["B5200"], {"normal": 3, "half": 1, "knot": 1})
        for msg in ("User notes", "Keep this line", "B5200 normal=3", "B5200 half=1"):
            self.assertIn(msg, d["instructions"])
        self.assertNotIn("B5200 normal=2", d["instructions"])

    def test_invalid_rule_metadata(self):
        for raw in (
            "[]",
            "[1]",
            "not-json",
            "null",
            "",
            '{"310":{"back":0}}',
            '{"677":{"normal":7}}',
        ):
            with self.subTest(raw=raw):
                self.edit("metadata", raw)
                self.assertIn(
                    "strand", self.run_cli("inspect", self.edited, ok=False).lower()
                )

    def test_override_never_sanitizes_bad_data(self):
        self.edit("strands", "310", "0", "1")
        err = self.run_cli("inspect", self.edited, "--use-gui-strands", ok=False)
        self.assertIn("310", err)

    def test_notes_disagree_with_incomplete_or_changed_rules(self):
        for raw in ("{}", '{"B5200":{"half":2,"knot":1},"310":{"back":2}}'):
            with self.subTest(raw=raw):
                self.edit("metadata", raw)
                out = self.path / ("missing" if raw == "{}" else "changed")
                msg = self.run_cli(
                    "export",
                    self.edited,
                    "--use-gui-strands",
                    "--floss",
                    "--oxs",
                    "--out",
                    out,
                    ok=False,
                )
                self.assertIn("B5200", msg)
                self.assertIn("half", msg)
                self.assertIn("CSW/1", msg)
                self.assertFalse(out.exists())

    def test_duplicate_hidden_rule_is_not_silently_replaced(self):
        self.edit("metadata", '{"B5200":{"half":4,"half":1,"knot":1},"310":{"back":2}}')
        msg = self.run_cli("inspect", self.edited, "--use-gui-strands", ok=False)
        self.assertIn("B5200.half", msg)

    def test_only_regenerate_managed_block(self):
        suffix = "\n\nBorder back=3\nred knot=4\n请保留\n310 back=5\n"
        self.edit("notes", self.inspect()["instructions"] + suffix)
        self.edited.replace(self.file)
        self.edit("strands", "310", "3", "1")
        before = self.edited.read_bytes()
        out = self.path / "custom"
        self.run_cli("export", self.edited, "--use-gui-strands", "--oxs", "--out", out)
        notes = ET.parse(out / "edited.oxs").find("properties").get("instructions")
        self.assertTrue(notes.endswith(suffix), notes)
        self.assertIn("310 back=1", notes)
        self.assertEqual(before, self.edited.read_bytes())

    def test_dmc_code_and_rgb_checked_even_without_explicit_rules(self):
        for code in ("XX", "02"):
            with self.subTest(code=code):
                self.edit("rename", "01", code)
                out = self.path / code
                msg = self.run_cli(
                    "export",
                    self.edited,
                    "--use-gui-strands",
                    "--floss",
                    "--out",
                    out,
                    ok=False,
                )
                self.assertIn("DMC", msg)
                self.assertIn(code, msg)
                self.assertFalse(out.exists())
