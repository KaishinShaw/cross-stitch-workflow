"""Use real filesystem failures in isolated child processes on Linux."""

import resource
import shutil
import signal
import subprocess
from pathlib import Path

from PIL import Image

from tests.integration.test_cli import CLI, ROOT, Workspace


class Delivery(Workspace):
    def limited(self, size, *args):
        def quota():
            signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
            resource.setrlimit(resource.RLIMIT_FSIZE, (size, size))

        return subprocess.run(
            [CLI, *args],
            cwd=self.path,
            env=self.env,
            preexec_fn=quota,
            capture_output=True,
            text=True,
            timeout=20,
        )

    def test_truncated_pdf_cancels_whole_export(self):
        self.run_cli(
            "create",
            ROOT / "examples/tiny.ppm",
            "--edits",
            ROOT / "examples/tiny-edits.json",
            "--exact-palette",
            "--output",
            self.file,
        )
        before = self.file.read_bytes()
        for mode in ("bw", "color", "both"):
            with self.subTest(mode=mode):
                out = self.path / mode
                r = self.limited(
                    4096, "export", self.file, "--floss", "--pdf", mode, "--out", out
                )
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("PDF", r.stderr)
                self.assertFalse(out.exists())
                self.assertEqual(before, self.file.read_bytes())

    def test_failed_prepare_preserves_previous_output(self):
        Image.new("RGB", (1, 1), "white").save(self.img)
        previous = self.img.read_bytes()
        args = [
            "prepare",
            ROOT / "examples/tiny.ppm",
            "--width",
            "115",
            "--height",
            "115",
            "--output",
            self.img,
        ]
        self.assertNotEqual(self.limited(80, *args).returncode, 0)
        self.assertEqual(self.img.read_bytes(), previous)
        self.assertEqual(list(self.path.glob("*.png")), [self.img])
        self.run_cli(*args)
        with Image.open(self.img) as result:
            self.assertEqual(result.size, (115, 115))

    def test_repeat_demo_uses_distinct_directories(self):
        # Isolate even a regressed script from the user's actual build tree.
        shutil.copytree(ROOT / "examples", self.path / "examples")
        (self.path / "cross-stitch").symlink_to(CLI)
        build = self.path / "build"
        build.mkdir()
        edited = build / "poppies.kxs"
        edited.write_bytes(b"editor changes")
        seen = set()
        for locale in ("zh-CN", "zh-CN", "en"):
            result = subprocess.run(
                [self.path / "examples/render", locale],
                cwd=self.path,
                env=self.env,
                text=True,
                capture_output=True,
                timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(edited.read_bytes(), b"editor changes")
            generated = Path(result.stdout.strip().splitlines()[-1])
            self.assertTrue(generated.is_relative_to(build))
            self.assertNotIn(generated, seen)
            seen.add(generated)
            for path in seen:
                self.assertTrue((path / "poppies.kxs").exists())
                self.assertEqual(len(list(path.rglob("*.pdf"))), 4)
