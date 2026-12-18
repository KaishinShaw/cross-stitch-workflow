import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "cross-stitch"


class Workspace(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)
        self.img = self.path / "chart.png"
        self.file = self.path / "sample.kxs"
        self.env = dict(os.environ, HOME=folder.name, QT_QPA_PLATFORM="offscreen")

    def run_cli(self, *args, ok=True):
        r = subprocess.run(
            [CLI, *args],
            env=self.env,
            cwd=self.path,
            timeout=12,
            capture_output=True,
            text=True,
        )
        self.stderr = r.stderr
        if ok:
            self.assertEqual(r.returncode, 0, r.stderr)
            return r.stdout
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("Traceback", r.stderr)
        return r.stderr

    def inspect(self):
        return json.loads(self.run_cli("inspect", self.file, "--json"))


class Creation(Workspace):
    def test_reopen_in_stock_reader(self):
        image = Image.new("RGBA", (3, 2))
        image.putpixel((0, 1), (0, 0, 0, 255))
        image.putpixel((1, 1), (255, 255, 255, 255))
        image.putpixel((2, 1), (227, 227, 230, 255))
        image.save(self.img)
        self.run_cli("create", self.img, "--exact-palette", "--output", self.file)
        self.assertEqual(self.file.read_bytes()[:11], b"KXStitchDoc")
        subprocess.run(
            [os.environ["CSW_READER"]],
            cwd=self.path,
            env=self.env,
            check=True,
            timeout=10,
        )
        result = self.inspect()
        self.assertEqual(
            result["stitches"],
            [[0, 1, 15, "310"], [1, 1, 15, "B5200"], [2, 1, 15, "01"]],
        )

    def test_bad_symbols_do_not_fall_back_to_system(self):
        share = self.path / "share/kxstitch"
        share.mkdir(parents=True)
        build = Path(os.environ["CSW_BUILD"])
        (share / "schemes").symlink_to(build / "share/kxstitch/schemes")
        (self.path / "bin").symlink_to(build / "bin")
        self.env["CSW_BUILD"] = str(self.path)
        Image.new("RGB", (1, 2)).save(self.img)
        error = self.run_cli(
            "create", self.img, "--exact-palette", "--output", self.file, ok=False
        )
        self.assertIn("kxstitch.sym", error)
        self.assertFalse(self.file.exists())

    def test_rejects_half_alpha_in_exact_mode(self):
        Image.new("RGBA", (1, 1), (0, 0, 0, 128)).save(self.img)
        error = self.run_cli(
            "create", self.img, "--exact-palette", "--output", self.file, ok=False
        )
        self.assertIn("alpha", error)

    def test_release_version(self):
        import tomllib

        project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
        self.assertEqual(self.run_cli("--version").strip(), "cross-stitch 0.1.0")
        self.assertEqual(project["version"], "0.1.0")
