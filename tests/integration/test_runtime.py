"""Exercise startup in a fresh interpreter without removing system packages."""

import os
import subprocess
import sys
from pathlib import Path

from tests.integration.test_cli import ROOT, Workspace

NO_CMS = """
import ctypes, sys
loader = ctypes.CDLL
def load(name, *args, **kwargs):
    if name == "liblcms2.so.2":
        raise OSError("missing test dependency")
    return loader(name, *args, **kwargs)
ctypes.CDLL = load
from cross_stitch.cli import main
sys.exit(main())
"""


class Runtime(Workspace):
    def no_cms(self, *args):
        return subprocess.run(
            [sys.executable, "-c", NO_CMS, *args],
            env=self.env,
            cwd=self.path,
            timeout=10,
            text=True,
            capture_output=True,
        )

    def test_version_without_cms_or_native_resources(self):
        self.env["CSW_BUILD"] = str(self.path / "absent")
        result = self.no_cms("--version")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.startswith("cross-stitch "))
        self.assertEqual(result.stderr, "")

    def test_missing_cms_diagnostic(self):
        result = self.no_cms(
            "prepare", ROOT / "examples/tiny.ppm", "--output", self.img
        )
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("Traceback", result.stderr)
        self.assertIn("liblcms2.so.2", result.stderr)
        self.assertIn("CIEDE2000", result.stderr)
        self.assertFalse(self.img.exists())

    def test_exact_pixel_path_without_cms(self):
        result = self.no_cms(
            "prepare",
            ROOT / "examples/tiny.ppm",
            "--exact-palette",
            "--output",
            self.img,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.img.exists())

    def test_build_path_diagnostic(self):
        self.env["CSW_BUILD"] = str(self.path / "unbuilt")
        err = self.run_cli("inspect", self.file, ok=False)
        self.assertIn("CSW_BUILD", err)
        self.assertIn("docker/check", err)

    def test_missing_helper(self):
        (self.path / "share").symlink_to(Path(os.environ["CSW_BUILD"]) / "share")
        self.env["CSW_BUILD"] = str(self.path)
        err = self.run_cli("inspect", self.file, ok=False)
        self.assertIn("csw-native", err)
        self.assertIn("CSW_BUILD", err)
