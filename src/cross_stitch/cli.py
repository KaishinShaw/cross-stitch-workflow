"""Cross Stitch Workflow command line."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from xml.etree import ElementTree as ET

from PIL import Image


BUILD = Path(os.environ.get("CSW_BUILD", Path(__file__).resolve().parents[2] / "build")).resolve()
SHARE = BUILD / "share"


def check_resources():
    resources = {
        "symbols/kxstitch.sym": "4f48290242045d9942f203238f0c086939e5aa32a209da633edceaa9dc813fb8",
        "schemes/dmc.xml": "c733f9efd791b78264d64229ab4a944ee72745340cc0d094023fc149e2555311",
    }
    for name, digest in resources.items():
        path = SHARE / "kxstitch" / name
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unexpected resource {name}, rebuild with the pinned upstream")
        if len(list(path.parent.glob("*" + path.suffix))) != 1:
            raise ValueError(f"Unexpected additional files in {path.parent}")


def palette():
    xml = ET.parse(SHARE / "kxstitch/schemes/dmc.xml")
    return {f.findtext("name"): tuple(int(f.findtext("color/" + c)) for c in ("red","green","blue"))
            for f in xml.findall("floss")}


def native(command, path, data=None):
    with tempfile.TemporaryDirectory() as home:
        env = dict(os.environ, HOME=home, XDG_CONFIG_HOME=home, XDG_DATA_HOME=str(SHARE),
                   XDG_DATA_DIRS=home, XDG_CONFIG_DIRS=home, QT_QPA_PLATFORM="offscreen")
        result = subprocess.run([BUILD / "bin/csw-native", command, path],
                                input=json.dumps(data), capture_output=True, text=True,
                                env=env, timeout=20)
        if result.returncode:
            raise ValueError(result.stderr.strip() or "KXS operation failed")
        return json.loads(result.stdout) if result.stdout else None


def create(a):
    image = Image.open(a.image).convert("RGBA")
    codes = {rgb:c for c,rgb in palette().items()}
    rows = []
    for y in range(image.height):
        for x in range(image.width):
            *rgb, alpha = image.getpixel((x,y))
            if alpha not in (0,255):
                raise ValueError(f"Expected binary alpha at ({x},{y})")
            if alpha:
                if tuple(rgb) not in codes:
                    raise ValueError(f"Not an exact DMC color at ({x},{y})")
                rows.append([x,y,15,codes[tuple(rgb)]])
    if not rows:
        raise ValueError("Image is empty")
    native("create", a.output, dict(width=image.width, height=image.height, ct=14,
                                   palette=list(dict.fromkeys(s[-1] for s in rows)), stitches=rows))


def main():
    parser = argparse.ArgumentParser(prog="cross-stitch")
    verbs = parser.add_subparsers(dest="verb", required=True)
    make = verbs.add_parser("create")
    make.add_argument("image", type=Path)
    make.add_argument("--exact-palette", action="store_true", required=True)
    make.add_argument("--output", type=Path, required=True)
    check = verbs.add_parser("inspect")
    check.add_argument("kxs", type=Path)
    check.add_argument("--json", action="store_true")
    a = parser.parse_args()
    try:
        check_resources()
        if a.verb == "create":
            create(a)
        else:
            data = native("inspect", a.kxs)
            print(json.dumps(data) if a.json else
                  f"{data['width']} x {data['height']} | {len(data['stitches'])} stitches")
    except (ValueError, OSError, ET.ParseError, subprocess.TimeoutExpired) as e:
        print(f"cross-stitch: {e}", file=sys.stderr)
        return 1
    return 0
