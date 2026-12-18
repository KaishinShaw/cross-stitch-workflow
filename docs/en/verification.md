# Engineering and acceptance

[中文](../zh-CN/verification.md) · [User guide](guide.md)

Python prepares pixels and produces a transient stitch list. The native Qt helper links a subset of [KXStitch 3.0.0](https://github.com/KDE/kxstitch/tree/v3.0.0/src) without a separate copy of the editor in this repository. It calls Document::write and Document::readKXStitch. The build stages the pinned DMC and symbol files. The launcher checks both hashes and isolates HOME and XDG settings. The helper is an internal interface.

KXS is the master. The native palette stores normal and backstitch counts. Extra rules are stored as JSON text in the csw.strands.v1 document property with a CSW/1 note in instructions. A subsequent export reads the latest KXS. A changed default that contradicts an explicit rule stops processing unless you explicitly adopt valid GUI counts for this run. A regular KXS without the property uses editor defaults. Leave the generated instructions intact.

## Run the tests

```sh
docker/check
ctest --test-dir build -V
docker build -t csw-test:26.04 - < docker/Dockerfile
docker/verify
```

The final command verifies the source archive hash on the host, sends the listed source files to a clean Ubuntu 26.04 container and disables container networking. Record installed dependencies with `docker run --rm csw-test:26.04 cat /packages.tsv`. A build needs a C++20 compiler, CMake 3.24+, Qt 6, KF6 and Magick++. Dependencies for the reference build are in the Dockerfile. The test driver uses system Python, Pillow, PyQt6, Little CMS 2 and Poppler. CTest launches unittest, including the Qt Test reader in another process.

## Interchange profile

The [OXS](https://www.ursasoftware.com/OXSFormat/) writer follows the exchange subset in [Embroiderly 0.8.0](https://github.com/embroidery-space/embroiderly/blob/v0.8.0/crates/embroiderly-parsers/src/oxs.rs). Palette index zero denotes cloth. Masks use bits 1, 2, 4, 8 from top left, top right, bottom left to bottom right. A half is mask 6 or 9. A three-quarter becomes a half plus the remaining same-color quarter. Quarters are regular partial stitches, with petit set to false. Line and knot coordinates are divided by two. Comparison checks required sections, ordered palette indices, DMC identifiers and RGB, dimensions, density, physical stitches with multiplicity, line endpoints in either order and knot locations. Opposite quarter stitches remain separate from a single half. Compare files written with this profile. Other OXS dialects and mini stitches can be rejected. Symbols, page layouts and strand rules are outside this OXS guarantee.

## Reproduce a release check

1. Run the [diamond edit example](guide.md). Open the file in the original editor. Erase just the full stitch in the first cell, save under a new name and reopen. Compare the output from `inspect --json` with the original. Expect 24 stitch entries, identical half direction, backstitch, knot, symbols and strands.
2. Generate the all-mask fixture and OXS as below. Open it in [Embroiderly](https://docs.embroiderly.niusia.me/reference/pattern-formats), export to a second OXS and reopen that file. Compare using the command below. Repeat for the poppies. Use public artwork or an offline isolated application.
3. Check the A4 pages in print preview at 100%. Check the symbol key, joins, overlaid lines, and threads against the original grid. The test suite also renders a 120 × 160 case to two sets of 11 pages. Meter estimates follow the KXStitch stitch weights and use half-grid Manhattan length for backstitches. Branching or long thread carries affect actual usage.
4. Before tagging, review all commits for private paths, assets and credentials. Require a clean local and container run, successful CI, both application checks, a new review of printable results, and a private local regression check. Record whether physical proofing was performed. Never upload local acceptance files.

```sh
python3 examples/masks.py
./cross-stitch create build/masks.png --exact-palette --fractionals --edits examples/masks.json --output build/masks.kxs
./cross-stitch export build/masks.kxs --oxs --out build/check-oxs
# Save the re-export as build/returned.oxs
./cross-stitch inspect build/masks.kxs --compare-oxs build/returned.oxs
```

The initial Linux checks used the original KXStitch 3.0.0 executable with an isolated offscreen clipboard and Embroiderly 0.8.0 in an offline browser after loading. The diamond edit retained all other fields. The 16 × 2 fixture and 80 × 104 flower both passed the OXS position comparison. Repeat with each release candidate.

## 0.2 release checklist

* The test-only stock editor writes synthetic KXS variants with KXStitch's native API. Check 5.5/cm and 6.3/cm against 14 and 16 CT. Reject 5.4/cm, unequal axes and damaged rules. Check that a conflict override preserves explicit half and knot counts. Compare input bytes before and after.
* In separate copies of the diamond, change the 310 outline from two strands to one in Palette Manager, and replace 310 with 01 before clearing unused colors. Save and reopen. Check the conflict warning, the opt-in export, and omission of the deleted rule. Keep original masters.
* Compare exported OXS with both re-exports from the reader. Check failure on misfiled objects, wrong indices, missing or repeated stitches and changed types. Use literal exchange examples independent of the writer.
* Render both print styles. Verify the scale bar, repeated grid coordinates, true segment endpoints, legibility of white lines, unoccluded base symbols, knot centers, per-tile E references and thread totals. Layer sheets cover affected tiles only. A separate check simulates missing CMS and missing build resources.

### OXS input limits

The default profile follows the tested Embroiderly 0.8.0 representation. Use UTF-8 without a DTD, individual DMC threads, integer or .5 grid coordinates and dimensions up to 65535 per axis. Blends, missing DMC prefixes and character references in numerical attributes are unsupported. Normal text escaping in titles and notes is fine. Unsupported representations are reported separately from differences in decoded stitches. Check actual reader behavior by round-tripping the files.

In the edited diamond, replace the first full-stitch palindex="2" with `palindex="&#50;"`. Expect an unsupported representation diagnostic. Removing a normal stitch instead should identify a missing stitch. Also check a blend with `[+]` in the name.

## 0.2.1 acceptance

1. Run `docker/verify` against committed HEAD. It checks the tracked file list against `docker/source-files`. Verify SHA-256 of the downloaded archive, extract it outside a Git checkout and repeat in the clean source tree. To reuse a local copy of the pinned upstream archive, set `CSW_KXS_ARCHIVE` to its absolute path. Its digest is still verified.
2. Exercise file limits in a Linux child process, preserving previous PNG data and withholding incomplete PDF sets. Repeat the sample workflow without changing earlier masters. Check alpha at both sampling stages, empty cleanup, high-depth images, original half-stitch cells and duplicate edit keys.
3. Repeat the stock editor and interchange checks above. Keep negative cases for corrupt and conflicting metadata. Compare overlap endpoints, chart references, colors and strand counts. Revalidate independent work locally, outside the repository.
4. Check the Node 24 checkout job annotations. Tag only after digital acceptance and verify the published downloads against the local digests.
