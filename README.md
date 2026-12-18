# Cross Stitch Workflow

[简体中文](README.zh-CN.md) · Linux x86-64 · v0.2.1

[Complete guide](docs/en/guide.md) · [Formats and tests](docs/en/verification.md) · [Example generator](examples/poppies.py)

Create editable hand cross-stitch patterns offline with a small companion built from KXStitch 3.0.0 sources. Independent project, unaffiliated with KDE. Start with a tiny diamond to verify native KXS reading and exact DMC colors.

The [editing guide](docs/en/guide.md#read-a-project-saved-by-the-editor) covers reversible metric counts, optional GUI strand reconciliation, strict stitch comparison and printable layers. Use the layer sheets for base symbols covered by outlines or knots.

## Run from source

Install the build packages listed in [docker/Dockerfile](docker/Dockerfile). Use the system Python. This source release requires the native build and its resources in addition to the Python dependencies. From the repository root run the following commands.

```sh
docker/check
./cross-stitch create examples/tiny.ppm --exact-palette --output build/sample.kxs
./cross-stitch inspect build/sample.kxs --json
```

The first build fetches and verifies the pinned upstream archive. Open the resulting file with KXStitch 3.0.0. Exact mode preserves original pixels, including opaque white. Only fully transparent pixels are blank. Supply trusted local files.

## Clean build

```sh
docker build -t csw-test:26.04 - < docker/Dockerfile
docker/verify
```

The container records installed package versions in /packages.tsv. The Ubuntu package mirror can deliver newer security updates. The build is intended to reproduce behavior, not binary hashes.

[Contribute](CONTRIBUTING.md) · [Dependencies](THIRD_PARTY.md) · [GPL-2.0-or-later](LICENSE) · [CC0 examples](LICENSES/CC0-1.0.txt)

The same container commands work in an extracted source release without Git metadata. In a checkout they verify HEAD. In an extracted directory only the files in `docker/source-files` are included. With a cached image and upstream tarball, point `CSW_KXS_ARCHIVE` to the tarball to rerun the checks offline.
