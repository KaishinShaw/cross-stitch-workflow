"""Cross Stitch Workflow command line."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET

from PIL import Image

from . import __version__, colors, oxs, thread
from .grid import pattern
from .master import read_settings
from .oxs import validate_pattern

BUILD = Path(
    os.environ.get("CSW_BUILD", Path(__file__).resolve().parents[2] / "build")
).resolve()
SHARE = BUILD / "share"


def require_build_file(path):
    if not path.is_file():
        raise ValueError(
            f"Missing {path.name}. Run docker/check in the source tree or set CSW_BUILD to the built directory"
        )
    return path


def check_resources():
    resources = {
        "symbols/kxstitch.sym": "4f48290242045d9942f203238f0c086939e5aa32a209da633edceaa9dc813fb8",
        "schemes/dmc.xml": "c733f9efd791b78264d64229ab4a944ee72745340cc0d094023fc149e2555311",
    }
    for name, digest in resources.items():
        path = require_build_file(SHARE / "kxstitch" / name)
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(
                f"Unexpected resource {name}, rebuild with the pinned upstream"
            )
        if len(list(path.parent.glob("*" + path.suffix))) != 1:
            raise ValueError(f"Unexpected additional files in {path.parent}")


def palette():
    xml = ET.parse(SHARE / "kxstitch/schemes/dmc.xml")
    return {
        f.findtext("name"): tuple(
            int(f.findtext("color/" + c)) for c in ("red", "green", "blue")
        )
        for f in xml.findall("floss")
    }


def native(command, path, data=None):
    with tempfile.TemporaryDirectory() as home:
        env = dict(
            os.environ,
            HOME=home,
            XDG_CONFIG_HOME=home,
            XDG_DATA_HOME=str(SHARE),
            XDG_DATA_DIRS=home,
            XDG_CONFIG_DIRS=home,
            QT_QPA_PLATFORM="offscreen",
        )
        result = subprocess.run(
            [require_build_file(BUILD / "bin/csw-native"), command, path],
            input=json.dumps(data),
            capture_output=True,
            text=True,
            env=env,
            timeout=20,
        )
        if result.returncode:
            raise ValueError(result.stderr.strip() or "KXS operation failed")
        return json.loads(result.stdout) if result.stdout else None


def create(a):
    for source in (a.image, getattr(a, "edits", None)):
        if source and (
            source.resolve() == a.output.resolve()
            or (a.output.exists() and source.samefile(a.output))
        ):
            raise ValueError("Output would overwrite input")
    catalog = palette()
    w, h, grid = colors.prepare(a, catalog)
    if a.verb == "prepare":
        result = Image.new("RGBA", (w, h))
        result.putdata([(*catalog[c], 255) if c else (0, 0, 0, 0) for c in grid])
        with tempfile.TemporaryDirectory(dir=a.output.parent) as work:
            staged = Path(work) / "prepared.png"
            result.save(staged, format="PNG")
            with Image.open(staged) as png:
                png.verify()
            staged.replace(a.output)
        return
    if not 1 <= a.ct <= 255:
        raise ValueError("Invalid cloth count")
    native("create", a.output, pattern(a, w, h, grid, catalog))


def export(a, d):
    if not (a.oxs or a.floss or a.preview or a.pdf):
        raise ValueError("Choose an export format")
    if a.out.exists() and (not a.out.is_dir() or any(a.out.iterdir())):
        raise ValueError("Use a new or empty output directory")
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.out.parent) as folder:
        directory = Path(folder)
        if a.oxs:
            path = directory / (a.kxs.stem + ".oxs")
            oxs.write(d, path)
            oxs.compare(d, path)
        material = thread.material(d)
        stem = a.kxs.stem
        if a.floss:
            thread.lists(material, directory, stem)
        if a.pdf or a.preview:
            image = thread.preview(d, material)
            if a.preview:
                image.save(directory / (stem + ".png"))
            if a.pdf:
                from .printing import charts

                charts(a, d, material, image, directory)
        directory.replace(a.out)


def main():
    parser = argparse.ArgumentParser(prog="cross-stitch")
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    verbs = parser.add_subparsers(dest="verb", required=True)
    for name in ("create", "prepare"):
        make = verbs.add_parser(name)
        make.add_argument("image", type=Path)
        group = make.add_mutually_exclusive_group()
        group.add_argument("--exact-palette", action="store_true")
        group.add_argument("--palette")
        group.add_argument("--colors", type=int)
        make.add_argument("--width", type=int)
        make.add_argument("--height", type=int)
        make.add_argument("--preset", choices=["ink-wash"])
        make.add_argument(
            "--metric", choices=["cie76", "ciede2000"], default="ciede2000"
        )
        make.add_argument("--output", type=Path, required=True)
        make.add_argument("--fractionals", action="store_true")
        if name == "create":
            make.add_argument("--edits", type=Path)
            make.add_argument("--simplify", action="store_true")
            make.add_argument("--ct", type=int, default=14)
            make.add_argument("--title", default="")
    check = verbs.add_parser("inspect")
    check.add_argument("kxs", type=Path)
    check.add_argument("--json", action="store_true")
    check.add_argument("--compare-oxs", type=Path)
    save = verbs.add_parser("export")
    save.add_argument("kxs", type=Path)
    save.add_argument("--oxs", action="store_true")
    save.add_argument("--floss", action="store_true")
    save.add_argument("--preview", action="store_true")
    save.add_argument("--pdf", choices=["both", "bw", "color"])
    save.add_argument("--paper", choices=["A4"], default="A4")
    save.add_argument("--lang", choices=["en", "zh-CN"], default="en")
    save.add_argument("--tiles", default="auto")
    save.add_argument("--overlap", type=int, default=3)
    save.add_argument("--out", type=Path, required=True)
    for command in (check, save):
        command.add_argument(
            "--use-gui-strands",
            action="store_true",
            help="Resolve normal and backstitch conflicts from the GUI palette in memory",
        )
    a = parser.parse_args()
    try:
        check_resources()
        if a.verb in ("create", "prepare"):
            create(a)
        else:
            data = native("inspect", a.kxs)
            read_settings(data, palette(), a.use_gui_strands)
            validate_pattern(data)
            if a.verb == "export":
                return export(a, data)
            if a.compare_oxs:
                oxs.compare(data, a.compare_oxs)
            print(
                json.dumps(data)
                if a.json
                else f"{data['width']} x {data['height']} | {len(data['stitches'])} stitches"
            )
    except (ValueError, OSError, ET.ParseError, subprocess.TimeoutExpired) as e:
        print(f"cross-stitch: {e}", file=sys.stderr)
        return 1
    return 0
