# Engineering and acceptance

[中文](../zh-CN/verification.md) · [User guide](guide.md)

Python prepares pixels and produces a transient stitch list. The native Qt helper links a subset of [KXStitch 3.0.0](https://github.com/KDE/kxstitch/tree/v3.0.0/src) without a separate copy of the editor in this repository. It calls Document::write and Document::readKXStitch. The build stages the pinned DMC and symbol files. The launcher checks both hashes and isolates HOME and XDG settings. The helper is an internal interface.

KXS is the master. The native palette stores normal and backstitch counts. Extra rules are stored as JSON text in the csw.strands.v1 document property with a CSW/1 note in instructions. A subsequent export reads the latest KXS. A changed default that contradicts an explicit rule is an error. A regular KXS without the property uses editor defaults. Leave the generated instructions intact.

## Run the tests

```sh
docker/check
ctest --test-dir build -V
docker build -t csw-test:26.04 - < docker/Dockerfile
docker/verify
```

The final command verifies the source archive hash on the host, pipes the committed tree to a clean Ubuntu 26.04 container and disables container networking. Record installed dependencies with `docker run --rm csw-test:26.04 cat /packages.tsv`. A build needs a C++20 compiler, CMake 3.24+, Qt 6, KF6 and Magick++. Dependencies for the reference build are in the Dockerfile. The test driver uses system Python, Pillow, PyQt6, Little CMS 2 and Poppler. CTest launches unittest, including the Qt Test reader in another process.

## Interchange profile

The [OXS](https://www.ursasoftware.com/OXSFormat/) writer follows the exchange subset in [Embroiderly 0.8.0](https://github.com/embroidery-space/embroiderly/blob/v0.8.0/crates/embroiderly-parsers/src/oxs.rs). Palette index zero denotes cloth. Masks use bits 1, 2, 4, 8 from top left, top right, bottom left to bottom right. A half is mask 6 or 9. A three-quarter becomes a half plus the remaining same-color quarter. Quarters are regular partial stitches, with petit set to false. Line and knot coordinates are divided by two. Comparison checks dimensions, density, DMC identifiers, occupied corners with multiplicity, line segments and knot locations. Compare files written with this profile. Other OXS dialects and mini stitches can be rejected. Symbols, page layouts and strand rules are outside this OXS guarantee.

## Reproduce a release check

1. Run the [diamond edit example](guide.md). Open the file in the original editor. Erase just the full stitch in the first cell, save under a new name and reopen. Compare the output from `inspect --json` with the original. Expect 24 stitch entries, identical half direction, backstitch, knot, symbols and strands.
2. Generate the all-mask fixture and OXS as below. Open it in [Embroiderly](https://docs.embroiderly.niusia.me/reference/pattern-formats), export to a second OXS and reopen that file. Compare using the command below. Repeat for the poppies. Use public artwork or an offline isolated application.
3. Check the A4 pages in print preview at 100%. Check the symbol key, joins, overlaid lines, and threads against the original grid. The test suite also renders a 120 × 160 case to two sets of 11 pages. Meter estimates follow the KXStitch stitch weights and use half-grid Manhattan length for backstitches. Branching or long thread carries affect actual usage.
4. Before tagging, review all commits for private paths, assets and credentials. Require a clean local and container run, successful CI, both application checks, a new review of printable results, and maintainer approval of the separate local project. Never upload local acceptance files.

```sh
python3 examples/masks.py
./cross-stitch create build/masks.png --exact-palette --fractionals --edits examples/masks.json --output build/masks.kxs
./cross-stitch export build/masks.kxs --oxs --out build/check-oxs
# Save the re-export as build/returned.oxs
./cross-stitch inspect build/masks.kxs --compare-oxs build/returned.oxs
```

The initial Linux checks used the original KXStitch 3.0.0 executable with an isolated offscreen clipboard and Embroiderly 0.8.0 in an offline browser after loading. The diamond edit retained all other fields. The 16 × 2 fixture and 80 × 104 flower both passed the OXS position comparison. Repeat with each release candidate.
