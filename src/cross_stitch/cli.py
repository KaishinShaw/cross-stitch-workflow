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

from . import colors
from .grid import pattern

BUILD = Path(
    os.environ.get("CSW_BUILD", Path(__file__).resolve().parents[2] / "build")
).resolve()
SHARE = BUILD / "share"


def check_resources():
    resources = {
        "symbols/kxstitch.sym": "4f48290242045d9942f203238f0c086939e5aa32a209da633edceaa9dc813fb8",
        "schemes/dmc.xml": "c733f9efd791b78264d64229ab4a944ee72745340cc0d094023fc149e2555311",
    }
    for name, digest in resources.items():
        path = SHARE / "kxstitch" / name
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
            [BUILD / "bin/csw-native", command, path],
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
    catalog = palette()
    w, h, grid = colors.prepare(a, catalog)
    if a.verb == "prepare":
        result = Image.new("RGBA", (w, h))
        result.putdata([(*catalog[c], 255) if c else (0, 0, 0, 0) for c in grid])
        result.save(a.output, format="PNG")
        return
    if not 1 <= a.ct <= 255:
        raise ValueError("Invalid cloth count")
    native("create", a.output, pattern(a, w, h, grid, catalog))


def main():
    parser = argparse.ArgumentParser(prog="cross-stitch")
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
    a = parser.parse_args()
    try:
        check_resources()
        if a.verb in ("create", "prepare"):
            create(a)
        else:
            data = native("inspect", a.kxs)
            print(
                json.dumps(data)
                if a.json
                else f"{data['width']} x {data['height']} | {len(data['stitches'])} stitches"
            )
    except (ValueError, OSError, ET.ParseError, subprocess.TimeoutExpired) as e:
        print(f"cross-stitch: {e}", file=sys.stderr)
        return 1
    return 0
